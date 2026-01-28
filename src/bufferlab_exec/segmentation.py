"""
Segmentation engine for BufferLab Exec.

Implements item segmentation logic based on risk attributes.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional

import polars as pl

from .buffer_models import BufferEngine
from .data_loader import DataLoader


@dataclass
class SegmentationThresholds:
    """Thresholds for segment assignment."""
    # Lead time thresholds (weeks)
    low_lead_time_max: int = 6
    medium_lead_time_max: int = 16

    # Fungibility thresholds
    high_fungibility_min: float = 0.7
    medium_fungibility_min: float = 0.3

    # Cost thresholds
    low_cost_max: float = 500.0
    medium_cost_max: float = 5000.0


class SegmentationEngine:
    """Assigns risk segments to items based on decision tree logic."""

    def __init__(self, loader: DataLoader, thresholds: Optional[SegmentationThresholds] = None):
        self.loader = loader
        self.thresholds = thresholds or SegmentationThresholds()

    def get_segmented_items(
        self,
        category: Optional[str] = None,
        segment: Optional[str] = None,
        region: Optional[str] = None,
        bucket_type: str = "month",
        bucket_start: Optional[str] = None,
        bucket_end: Optional[str] = None,
        policy_id: str = "balanced",
        scenario_id: str = "baseline",
        include_transition: bool = True,
    ) -> pl.DataFrame:
        """Get items with segment assignments."""
        item_master = self.loader.get_table("item_master")
        if item_master is None:
            return pl.DataFrame()

        buffer_engine = BufferEngine(self.loader)
        rec_df = buffer_engine.get_recommendations_summary(
            region=region,
            bucket_type=bucket_type,
            policy_id=policy_id,
            scenario_id=scenario_id,
            bucket_start=bucket_start,
            bucket_end=bucket_end,
            include_transition_overlay=include_transition,
        )

        if rec_df.is_empty():
            df = item_master.with_columns([
                pl.lit(0).alias("recommended_virtual_qty"),
                pl.lit(0).alias("recommended_physical_qty"),
                pl.lit(0).alias("transition_active"),
            ])
        else:
            df = rec_df

        if category and category != "All":
            df = df.filter(pl.col("category") == category)

        df = self._assign_segments(df)

        if segment and segment != "All":
            df = df.filter(pl.col("segment") == segment)

        return df

    def get_segment_counts(
        self,
        category: Optional[str] = None,
        region: Optional[str] = None,
        bucket_type: str = "month",
        bucket_start: Optional[str] = None,
        bucket_end: Optional[str] = None,
        policy_id: str = "balanced",
        scenario_id: str = "baseline",
        include_transition: bool = True,
    ) -> Dict[str, int]:
        """Get count of items in each segment."""
        items = self.get_segmented_items(
            category=category,
            region=region,
            bucket_type=bucket_type,
            bucket_start=bucket_start,
            bucket_end=bucket_end,
            policy_id=policy_id,
            scenario_id=scenario_id,
            include_transition=include_transition,
        )

        if len(items) == 0:
            return {"low": 0, "medium": 0, "high": 0, "transition": 0}

        counts = items.group_by("segment").count().to_dicts()
        result = {"low": 0, "medium": 0, "high": 0}
        for row in counts:
            result[row["segment"]] = row["count"]

        if "transition_active" in items.columns:
            result["transition"] = int(items.filter(pl.col("transition_active") == 1).height)
        else:
            result["transition"] = 0

        return result

    def get_segment_value_distribution(
        self,
        category: Optional[str] = None,
        region: Optional[str] = None,
        bucket_type: str = "month",
        bucket_start: Optional[str] = None,
        bucket_end: Optional[str] = None,
        policy_id: str = "balanced",
        scenario_id: str = "baseline",
        include_transition: bool = True,
    ) -> Dict[str, float]:
        """Get percentage of portfolio value in each segment."""
        items = self.get_segmented_items(
            category=category,
            region=region,
            bucket_type=bucket_type,
            bucket_start=bucket_start,
            bucket_end=bucket_end,
            policy_id=policy_id,
            scenario_id=scenario_id,
            include_transition=include_transition,
        )

        if len(items) == 0:
            return {"low": 0.0, "medium": 0.0, "high": 0.0}

        items = items.with_columns(
            (pl.col("unit_cost_usd") * 100).alias("proxy_value")
        )

        total_value = items["proxy_value"].sum()
        if total_value == 0:
            return {"low": 0.0, "medium": 0.0, "high": 0.0}

        values = items.group_by("segment").agg(
            pl.col("proxy_value").sum().alias("segment_value")
        ).to_dicts()

        result = {}
        for row in values:
            result[row["segment"]] = round(row["segment_value"] / total_value * 100, 1)

        return result

    def get_buffer_totals_by_type(
        self,
        policy_id: str = "balanced",
        region: Optional[str] = None,
        bucket_type: str = "month",
        bucket_start: Optional[str] = None,
        bucket_end: Optional[str] = None,
        scenario_id: str = "baseline",
        include_transition: bool = True,
    ) -> Dict[str, float]:
        """Get total virtual and physical buffer values."""
        items = self.get_segmented_items(
            region=region,
            bucket_type=bucket_type,
            bucket_start=bucket_start,
            bucket_end=bucket_end,
            policy_id=policy_id,
            scenario_id=scenario_id,
            include_transition=include_transition,
        )
        if len(items) == 0:
            return {"virtual_usd": 0.0, "physical_usd": 0.0}

        virtual_total = float((items["recommended_virtual_qty"] * items["unit_cost_usd"]).sum())
        physical_total = float((items["recommended_physical_qty"] * items["unit_cost_usd"]).sum())

        return {
            "virtual_usd": round(virtual_total, 2),
            "physical_usd": round(physical_total, 2),
        }

    def get_segment_by_category_chart(
        self,
        category: Optional[str] = None,
        region: Optional[str] = None,
        bucket_type: str = "month",
        bucket_start: Optional[str] = None,
        bucket_end: Optional[str] = None,
        policy_id: str = "balanced",
        scenario_id: str = "baseline",
        include_transition: bool = True,
    ) -> List[Dict]:
        """Get segment counts by category for bar chart."""
        items = self.get_segmented_items(
            category=category,
            region=region,
            bucket_type=bucket_type,
            bucket_start=bucket_start,
            bucket_end=bucket_end,
            policy_id=policy_id,
            scenario_id=scenario_id,
            include_transition=include_transition,
        )

        if len(items) == 0:
            return []

        result = (
            items.group_by(["category", "segment"])
            .count()
            .pivot(index="category", on="segment", values="count")
            .fill_null(0)
        )

        return result.to_dicts()

    def get_buffer_lever_heatmap(self) -> List[Dict]:
        """Get recommended buffer lever by segment and scenario."""
        scenarios = ["baseline", "power_up", "constraint_tightened", "transition_shift"]
        segments = ["low", "medium", "high"]

        lever_map = {
            ("low", "baseline"): "physical",
            ("low", "power_up"): "physical",
            ("low", "constraint_tightened"): "balanced",
            ("low", "transition_shift"): "physical",
            ("medium", "baseline"): "balanced",
            ("medium", "power_up"): "virtual",
            ("medium", "constraint_tightened"): "virtual",
            ("medium", "transition_shift"): "balanced",
            ("high", "baseline"): "virtual",
            ("high", "power_up"): "virtual",
            ("high", "constraint_tightened"): "virtual",
            ("high", "transition_shift"): "virtual",
        }

        result = []
        for segment in segments:
            row = {"segment": segment}
            for scenario in scenarios:
                row[scenario] = lever_map.get((segment, scenario), "balanced")
            result.append(row)

        return result

    def get_model_descriptions(self) -> List[Dict]:
        """Get buffer model descriptions for each segment."""
        return [
            {
                "segment": "Low Risk",
                "segment_id": "low",
                "model": "Service-Level Safety Stock",
                "description": "Standard safety stock model based on demand variability and service level targets.",
                "equation": "SS = z * sigma_d * sqrt(LT)",
                "controls": ["Service level (z)", "Demand std dev (sigma_d)", "Lead time (LT)"],
                "lever": "Physical buffer preferred",
            },
            {
                "segment": "Medium Risk",
                "segment_id": "medium",
                "model": "Safety Stock + Square-Set Guardrail",
                "description": "Safety stock with additional guardrail for square-set availability.",
                "equation": "Buffer = max(SS, Guardrail_qty)",
                "controls": ["SS threshold", "Square-set min coverage", "Fungibility cap"],
                "lever": "Balanced virtual + physical",
            },
            {
                "segment": "High Risk",
                "segment_id": "high",
                "model": "Exposure-Managed, Commit-Gated",
                "description": "Virtual-first approach with physical only within commit gate. Exposure capped by policy.",
                "equation": "Virtual_qty = Upside * Policy_factor * (1 - PBC)",
                "controls": ["Exposure cap ($)", "Commit gate (weeks)", "PBC threshold"],
                "lever": "Virtual buffer preferred",
            },
        ]

    def _assign_segments(self, df: pl.DataFrame) -> pl.DataFrame:
        """Assign segments using LTCR -> UVR -> Fungibility -> Square-set logic."""
        df = df.with_columns([
            pl.when(pl.col("lead_time_weeks") <= self.thresholds.low_lead_time_max)
            .then(pl.lit("low"))
            .when(pl.col("lead_time_weeks") <= self.thresholds.medium_lead_time_max)
            .then(pl.lit("medium"))
            .otherwise(pl.lit("high"))
            .alias("ltcr_band"),
            pl.when((pl.col("unit_cost_usd") <= self.thresholds.low_cost_max) &
                    (pl.col("constrained_flag") == 0))
            .then(pl.lit("low"))
            .when(pl.col("unit_cost_usd") <= self.thresholds.medium_cost_max)
            .then(pl.lit("medium"))
            .otherwise(pl.lit("high"))
            .alias("uvr_band"),
            pl.when(pl.col("fungibility_score") >= self.thresholds.high_fungibility_min)
            .then(pl.lit("high"))
            .when(pl.col("fungibility_score") >= self.thresholds.medium_fungibility_min)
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
