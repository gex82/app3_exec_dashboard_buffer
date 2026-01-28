"""
Buffer models for BufferLab Exec.

Implements recommended physical and virtual buffer calculations per segment.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional

import polars as pl

from .data_loader import DataLoader


@dataclass
class BufferRecommendation:
    """Container for buffer recommendations."""
    item_id: str
    segment: str
    recommended_virtual_qty: int
    recommended_physical_qty: int
    reasoning: str


class BufferEngine:
    """Calculates buffer recommendations based on segmentation and risk."""
    
    def __init__(self, loader: DataLoader):
        self.loader = loader
    
    def get_recommendations(
        self,
        region: Optional[str] = None,
        bucket_type: str = "month",
        policy_id: str = "balanced",
        scenario_id: str = "baseline",
        bucket_start: Optional[str] = None,
        bucket_end: Optional[str] = None,
        include_transition_overlay: bool = True,
    ) -> pl.DataFrame:
        """Calculate buffer recommendations for all items."""
        requirements = self.loader.get_table("requirements")
        item_master = self.loader.get_table("item_master")
        policies = self.loader.get_table("policies")
        pbc = self.loader.get_table("pbc")
        lifecycle = self.loader.get_table("lifecycle")
        
        if any(df is None for df in [requirements, item_master, policies]):
            return pl.DataFrame()
            
        start_date = self._parse_date(bucket_start)
        end_date = self._parse_date(bucket_end)
        
        # Filter requirements and pbc
        req_df = requirements.filter(pl.col("bucket_type") == bucket_type)
        if region and region != "All":
            req_df = req_df.filter(pl.col("region") == region)
        if start_date:
            req_df = req_df.filter(pl.col("bucket_start_date") >= start_date)
        if end_date:
            req_df = req_df.filter(pl.col("bucket_start_date") <= end_date)
            
        pbc_df = None
        if pbc is not None:
            pbc_df = pbc.filter(pl.col("bucket_type") == bucket_type)
            if region and region != "All":
                pbc_df = pbc_df.filter(pl.col("region") == region)
            if start_date:
                pbc_df = pbc_df.filter(pl.col("bucket_start_date") >= start_date)
            if end_date:
                pbc_df = pbc_df.filter(pl.col("bucket_start_date") <= end_date)
            
        # Join data
        df = req_df.join(item_master, on="item_id", how="left")
        if pbc_df is not None:
            df = df.join(
                pbc_df.select(["region", "bucket_type", "bucket_start_date", "pbc_committed", "pbc_upside"]),
                on=["region", "bucket_type", "bucket_start_date"],
                how="left"
            )
        else:
            df = df.with_columns([
                pl.lit(0.9).alias("pbc_committed"),
                pl.lit(0.6).alias("pbc_upside"),
            ])
        
        # Assign segments (match segmentation decision tree)
        df = self._assign_segments(df)
        
        # Calculate recommendations per segment
        recommendations = []
        schema_cols = None
        
        for segment in ["low", "medium", "high"]:
            seg_policy = policies.filter(
                (pl.col("policy_id") == policy_id) & (pl.col("segment") == segment)
            )
            if len(seg_policy) == 0:
                continue
                
            v_factor = float(seg_policy["virtual_qty_factor"][0])
            p_factor = float(seg_policy["physical_qty_factor"][0])
            gate_weeks = int(seg_policy["commit_gate_weeks"][0])
            
            seg_df = df.filter(pl.col("segment") == segment)
            if len(seg_df) == 0:
                continue
                
            # Model-specific logic
            if segment == "low":
                # Service-level safety stock
                seg_df = seg_df.with_columns([
                    pl.lit(0).cast(pl.Int64).alias("recommended_virtual_qty"),
                    (pl.col("required_qty_committed") * p_factor * 1.4).cast(pl.Int64)
                    .alias("recommended_physical_qty"),
                    pl.lit("Service-level safety stock model").alias("reasoning")
                ])
            elif segment == "medium":
                # Safety stock + Square-set guardrail
                seg_df = seg_df.with_columns([
                    pl.when(pl.col("square_set_critical") == 1)
                    .then(pl.col("required_qty_committed") * 0.18)
                    .otherwise(pl.col("required_qty_committed") * 0.06)
                    .cast(pl.Float64)
                    .alias("guardrail_qty"),
                ])
                seg_df = seg_df.with_columns([
                    (pl.col("required_qty_upside") * v_factor * (1 - pl.col("pbc_upside").fill_null(0.6) * 0.4))
                    .cast(pl.Int64).alias("recommended_virtual_qty"),
                    pl.max_horizontal(
                        pl.col("required_qty_committed") * p_factor * 1.2,
                        pl.col("guardrail_qty")
                    ).cast(pl.Int64).alias("recommended_physical_qty"),
                    pl.lit("Mixed SS + square-set guardrail").alias("reasoning")
                ])
            else:  # high
                # Exposure-managed, commit-gated
                if scenario_id == "constraint_tightened":
                    seg_df = seg_df.with_columns(
                        (pl.col("pbc_upside") * 0.9).alias("pbc_upside_adj")
                    )
                else:
                    seg_df = seg_df.with_columns(
                        pl.col("pbc_upside").alias("pbc_upside_adj")
                    )
                seg_df = seg_df.with_columns([
                    (pl.col("required_qty_upside") * v_factor * (1 - pl.col("pbc_upside_adj").fill_null(0.6)))
                    .cast(pl.Int64).alias("recommended_virtual_qty"),
                    # Physical only if within commit gate
                    pl.when(pl.col("lead_time_weeks") <= gate_weeks)
                    .then((pl.col("required_qty_committed") * p_factor).cast(pl.Int64))
                    .otherwise(pl.lit(0))
                    .cast(pl.Int64)
                    .alias("recommended_physical_qty"),
                    pl.lit("Virtual-first, commit-gated physical").alias("reasoning")
                ])
            
            seg_df = self._align_recommendation_schema(seg_df)
            if schema_cols is None:
                schema_cols = seg_df.columns
            else:
                seg_df = seg_df.select(schema_cols)
            recommendations.append(seg_df)
            
        if not recommendations:
            return pl.DataFrame()
        
        result = pl.concat(recommendations)
        
        if include_transition_overlay and lifecycle is not None:
            lscd_df = self._get_effective_lscd(lifecycle, scenario_id, bucket_type)
            result = result.join(lscd_df, on="item_id", how="left")
            result = result.with_columns([
                pl.when(
                    pl.col("lscd_date_effective").is_not_null() &
                    (pl.col("bucket_start_date") >= pl.col("lscd_date_effective"))
                )
                .then(pl.lit(0))
                .otherwise(pl.col("recommended_physical_qty"))
                .alias("recommended_physical_qty"),
                pl.when(pl.col("lscd_date_effective").is_not_null())
                .then(pl.lit(1))
                .otherwise(pl.lit(0))
                .alias("transition_active"),
            ])
        else:
            result = result.with_columns([
                pl.lit(0).alias("transition_active"),
            ])
        
        return result

    def _align_recommendation_schema(self, df: pl.DataFrame) -> pl.DataFrame:
        """Ensure segment recommendation frames share a common schema."""
        base_casts = {
            "recommended_virtual_qty": pl.Int64,
            "recommended_physical_qty": pl.Int64,
            "guardrail_qty": pl.Float64,
            "pbc_upside_adj": pl.Float64,
        }
        for col_name, dtype in base_casts.items():
            if col_name in df.columns:
                df = df.with_columns(pl.col(col_name).cast(dtype).alias(col_name))
            else:
                df = df.with_columns(pl.lit(None).cast(dtype).alias(col_name))
        return df

    def _assign_segments(self, df: pl.DataFrame) -> pl.DataFrame:
        """Assign segments using LTCR -> UVR -> Fungibility -> Square-set logic."""
        df = df.with_columns([
            pl.when(pl.col("lead_time_weeks") <= 6)
            .then(pl.lit("low"))
            .when(pl.col("lead_time_weeks") <= 16)
            .then(pl.lit("medium"))
            .otherwise(pl.lit("high"))
            .alias("ltcr_band"),
            pl.when((pl.col("unit_cost_usd") <= 500) &
                    (pl.col("constrained_flag") == 0))
            .then(pl.lit("low"))
            .when(pl.col("unit_cost_usd") <= 5000)
            .then(pl.lit("medium"))
            .otherwise(pl.lit("high"))
            .alias("uvr_band"),
            pl.when(pl.col("fungibility_score") >= 0.7)
            .then(pl.lit("high"))
            .when(pl.col("fungibility_score") >= 0.3)
            .then(pl.lit("medium"))
            .otherwise(pl.lit("low"))
            .alias("fungibility_band"),
        ])
        
        df = df.with_columns([
            pl.when(
                (pl.col("ltcr_band") == "low") &
                (pl.col("uvr_band") == "low") &
                (pl.col("fungibility_band") == "high") &
                (pl.col("square_set_critical") == 0)
            )
            .then(pl.lit("low"))
            .when(
                (pl.col("ltcr_band") != "high") &
                (pl.col("uvr_band") != "high") &
                (pl.col("fungibility_band") != "low")
            )
            .then(pl.lit("medium"))
            .otherwise(pl.lit("high"))
            .alias("segment"),
        ])
        
        return df

    def get_recommendations_summary(
        self,
        region: Optional[str] = None,
        bucket_type: str = "month",
        policy_id: str = "balanced",
        scenario_id: str = "baseline",
        bucket_start: Optional[str] = None,
        bucket_end: Optional[str] = None,
        include_transition_overlay: bool = True,
    ) -> pl.DataFrame:
        """Aggregate recommendations at the item level."""
        df = self.get_recommendations(
            region=region,
            bucket_type=bucket_type,
            policy_id=policy_id,
            scenario_id=scenario_id,
            bucket_start=bucket_start,
            bucket_end=bucket_end,
            include_transition_overlay=include_transition_overlay,
        )
        if df.is_empty():
            return df
        
        summary = (
            df.group_by(["item_id", "segment"])
            .agg([
                pl.col("recommended_virtual_qty").sum().alias("recommended_virtual_qty"),
                pl.col("recommended_physical_qty").sum().alias("recommended_physical_qty"),
                pl.col("reasoning").first().alias("reasoning"),
                pl.col("transition_active").max().alias("transition_active"),
            ])
        )
        
        item_master = self.loader.get_table("item_master")
        if item_master is None:
            return summary
        
        return summary.join(item_master, on="item_id", how="left")
    
    def _parse_date(self, value: Optional[str]) -> Optional[date]:
        """Parse date string to date object."""
        if not value:
            return None
        try:
            return datetime.fromisoformat(value).date()
        except ValueError:
            return None
    
    def _get_effective_lscd(
        self,
        lifecycle: pl.DataFrame,
        scenario_id: str,
        bucket_type: str,
    ) -> pl.DataFrame:
        """Return lifecycle with scenario-adjusted LSCD."""
        lscd_rows = lifecycle.select(["item_id", "lscd_date"]).to_dicts()
        if scenario_id != "transition_shift":
            return pl.DataFrame([
                {"item_id": row["item_id"], "lscd_date_effective": row["lscd_date"]}
                for row in lscd_rows
                if row.get("lscd_date") is not None
            ])
        
        days_per_bucket = 30 if bucket_type == "month" else 90
        adjusted_rows = []
        for row in lscd_rows:
            lscd_date = row.get("lscd_date")
            if not lscd_date:
                continue
            suffix = "".join(ch for ch in row["item_id"] if ch.isdigit())
            suffix_val = int(suffix[-1]) if suffix else 0
            shift_buckets = 1 if suffix_val % 2 == 0 else 2
            adjusted_rows.append({
                "item_id": row["item_id"],
                "lscd_date_effective": lscd_date - timedelta(days=days_per_bucket * shift_buckets)
            })
        
        return pl.DataFrame(adjusted_rows)
