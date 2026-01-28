"""
Core metrics calculation for BufferLab Exec.

Implements canonical metric definitions used across all dashboards.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple

import polars as pl

from .data_loader import DataLoader


@dataclass 
class MetricResult:
    """Container for calculated metrics."""
    # Coverage metrics
    committed_demand_units: float = 0.0
    expected_demand_units: float = 0.0
    upside_demand_units: float = 0.0
    committed_supply_units: float = 0.0
    upside_supply_units: float = 0.0
    committed_coverage_pct: float = 0.0
    upside_capture_pct: float = 0.0
    
    # Cost metrics
    buffer_virtual_cost_usd: float = 0.0
    buffer_physical_cost_usd: float = 0.0
    buffer_total_cost_usd: float = 0.0
    
    # Exposure metrics
    exposure_usd: float = 0.0
    max_exposure_usd: float = 0.0
    write_down_usd: float = 0.0
    exposure_cap_usd: float = 0.0
    exposure_status: str = "green"  # green/yellow/red
    
    # Flags
    ori_flag: bool = False
    lscd_violation_flag: bool = False
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "committed_demand_units": self.committed_demand_units,
            "expected_demand_units": self.expected_demand_units,
            "upside_demand_units": self.upside_demand_units,
            "committed_supply_units": self.committed_supply_units,
            "upside_supply_units": self.upside_supply_units,
            "committed_coverage_pct": round(self.committed_coverage_pct, 1),
            "upside_capture_pct": round(self.upside_capture_pct, 1),
            "buffer_virtual_cost_usd": round(self.buffer_virtual_cost_usd, 2),
            "buffer_physical_cost_usd": round(self.buffer_physical_cost_usd, 2),
            "buffer_total_cost_usd": round(self.buffer_total_cost_usd, 2),
            "exposure_usd": round(self.exposure_usd, 2),
            "max_exposure_usd": round(self.max_exposure_usd, 2),
            "write_down_usd": round(self.write_down_usd, 2),
            "exposure_cap_usd": round(self.exposure_cap_usd, 2),
            "exposure_status": self.exposure_status,
            "ori_flag": self.ori_flag,
            "lscd_violation_flag": self.lscd_violation_flag,
        }


class MetricsEngine:
    """Calculates core metrics from loaded data."""
    
    def __init__(self, loader: DataLoader):
        self.loader = loader
    
    def calculate_metrics(
        self,
        region: Optional[str] = None,
        bucket_type: str = "month",
        bucket_start: Optional[str] = None,
        bucket_end: Optional[str] = None,
        scenario_id: str = "baseline",
        policy_id: str = "balanced",
        exposure_objective: str = "p95",
        include_transition_penalty: bool = True,
    ) -> MetricResult:
        """Calculate all metrics for given filters."""
        result = MetricResult()
        
        # Get capacity demand
        demand_df = self.loader.get_table("capacity_demand")
        if demand_df is None:
            return result
        
        start_date = self._parse_date(bucket_start)
        end_date = self._parse_date(bucket_end)
        
        # Apply filters
        demand_df = demand_df.filter(pl.col("bucket_type") == bucket_type)
        if region and region != "All":
            demand_df = demand_df.filter(pl.col("region") == region)
        if start_date:
            demand_df = demand_df.filter(pl.col("bucket_start_date") >= start_date)
        if end_date:
            demand_df = demand_df.filter(pl.col("bucket_start_date") <= end_date)
        
        if len(demand_df) == 0:
            return result
        
        if not end_date:
            end_date = demand_df["bucket_start_date"].max()
        
        # Calculate demand totals
        result.committed_demand_units = float(demand_df["committed_units"].sum())
        result.expected_demand_units = float(demand_df["expected_units"].sum())
        result.upside_demand_units = float(demand_df["upside_units"].sum())
        
        # Get scenario constraints
        supply_multiplier, demand_multiplier = self._get_scenario_multipliers(
            scenario_id=scenario_id,
            region=region,
            bucket_type=bucket_type,
            bucket_start=start_date,
            bucket_end=end_date,
        )
        
        # Calculate supply (simplified: supply = demand * scenario_factor)
        result.committed_supply_units = result.committed_demand_units * supply_multiplier
        result.upside_supply_units = result.upside_demand_units * supply_multiplier * 0.7
        
        # Calculate coverage percentages
        if result.committed_demand_units > 0:
            result.committed_coverage_pct = min(100.0,
                (result.committed_supply_units / result.committed_demand_units) * 100
            )
        if result.upside_demand_units > 0:
            result.upside_capture_pct = min(100.0,
                (result.upside_supply_units / result.upside_demand_units) * 100
            )
        
        # Calculate buffer costs
        result.buffer_virtual_cost_usd, result.buffer_physical_cost_usd = \
            self._calculate_buffer_costs(region, bucket_type, policy_id, start_date, end_date)
        result.buffer_total_cost_usd = result.buffer_virtual_cost_usd + result.buffer_physical_cost_usd
        
        # Calculate exposure
        result.exposure_usd, result.write_down_usd = \
            self._calculate_exposure(
                region,
                bucket_type,
                scenario_id,
                policy_id,
                start_date,
                end_date,
                include_transition_penalty,
                demand_multiplier,
            )
        
        if exposure_objective == "worst_case":
            result.max_exposure_usd = self._get_max_exposure_across_scenarios(
                region=region,
                bucket_type=bucket_type,
                policy_id=policy_id,
                bucket_start=start_date,
                bucket_end=end_date,
                include_transition_penalty=include_transition_penalty,
            )
        else:
            result.max_exposure_usd = result.exposure_usd * 1.2  # P95 estimate
        
        # Get exposure cap from policy
        policies_df = self.loader.get_table("policies")
        if policies_df is not None:
            policy_caps = policies_df.filter(pl.col("policy_id") == policy_id)
            if len(policy_caps) > 0:
                result.exposure_cap_usd = float(policy_caps["exposure_cap_usd"].sum())
        
        # Determine exposure status
        if result.exposure_cap_usd > 0:
            base_exposure = result.max_exposure_usd if exposure_objective == "worst_case" else result.exposure_usd
            ratio = base_exposure / result.exposure_cap_usd
            if ratio > 1.0:
                result.exposure_status = "red"
            elif ratio > 0.8:
                result.exposure_status = "yellow"
            else:
                result.exposure_status = "green"
        
        # Check ORI and LSCD flags
        result.ori_flag = self._check_ori_flag(region, bucket_type, start_date, end_date, policy_id)
        result.lscd_violation_flag = self._check_lscd_violation(
            region, bucket_type, end_date, scenario_id
        )
        
        return result

    def _parse_date(self, value: Optional[str]) -> Optional[date]:
        """Parse date string to date object."""
        if not value:
            return None
        try:
            return datetime.fromisoformat(value).date()
        except ValueError:
            return None
    
    def _get_scenario_multipliers(
        self,
        scenario_id: str,
        region: Optional[str],
        bucket_type: str,
        bucket_start: Optional[date],
        bucket_end: Optional[date],
    ) -> Tuple[float, float]:
        """Get average supply and demand multipliers for a scenario."""
        constraints_df = self.loader.get_table("constraints")
        if constraints_df is None:
            return 1.0, 1.0
        
        scenario_df = constraints_df.filter(pl.col("scenario_id") == scenario_id)
        scenario_df = scenario_df.filter(pl.col("bucket_type") == bucket_type)
        if region and region != "All":
            scenario_df = scenario_df.filter(pl.col("region") == region)
        if bucket_start:
            scenario_df = scenario_df.filter(pl.col("bucket_start_date") >= bucket_start)
        if bucket_end:
            scenario_df = scenario_df.filter(pl.col("bucket_start_date") <= bucket_end)
        
        if len(scenario_df) == 0:
            return 1.0, 1.0
        
        avg_supply_delta = float(scenario_df["supply_delta_pct"].mean() or 0)
        avg_demand_delta = float(scenario_df["demand_delta_pct"].mean() or 0)
        return 1.0 + avg_supply_delta, 1.0 + avg_demand_delta
    
    def _calculate_buffer_costs(
        self,
        region: Optional[str],
        bucket_type: str,
        policy_id: str,
        bucket_start: Optional[date] = None,
        bucket_end: Optional[date] = None,
    ) -> Tuple[float, float]:
        """Calculate virtual and physical buffer costs."""
        virtual_cost = 0.0
        physical_cost = 0.0
        
        requirements = self.loader.get_table("requirements")
        item_master = self.loader.get_table("item_master")
        virtual_pricing = self.loader.get_table("virtual_pricing")
        policies = self.loader.get_table("policies")
        
        if any(df is None for df in [requirements, item_master, virtual_pricing, policies]):
            return virtual_cost, physical_cost
        
        # Filter requirements
        req_df = requirements.filter(pl.col("bucket_type") == bucket_type)
        if region and region != "All":
            req_df = req_df.filter(pl.col("region") == region)
        if bucket_start:
            req_df = req_df.filter(pl.col("bucket_start_date") >= bucket_start)
        if bucket_end:
            req_df = req_df.filter(pl.col("bucket_start_date") <= bucket_end)
        
        # Join with item master and pricing
        req_df = req_df.join(item_master.select(["item_id", "unit_cost_usd", "lead_time_weeks"]),
                             on="item_id", how="left")
        req_df = req_df.join(virtual_pricing, on="item_id", how="left")
        
        if len(req_df) == 0:
            return virtual_cost, physical_cost
        
        # Get policy factors
        policy_df = policies.filter(pl.col("policy_id") == policy_id)
        
        for segment in ["low", "medium", "high"]:
            seg_policy = policy_df.filter(pl.col("segment") == segment)
            if len(seg_policy) == 0:
                continue
            
            virtual_factor = float(seg_policy["virtual_qty_factor"][0])
            physical_factor = float(seg_policy["physical_qty_factor"][0])
            
            # Assign segment based on lead time
            if segment == "low":
                seg_items = req_df.filter(pl.col("lead_time_weeks") <= 6)
            elif segment == "medium":
                seg_items = req_df.filter(
                    (pl.col("lead_time_weeks") > 6) & (pl.col("lead_time_weeks") <= 16)
                )
            else:
                seg_items = req_df.filter(pl.col("lead_time_weeks") > 16)
            
            if len(seg_items) == 0:
                continue
            
            # Calculate costs
            seg_items = seg_items.with_columns([
                (pl.col("required_qty_upside") * virtual_factor * 
                 (pl.col("unit_cost_usd") * pl.col("option_premium_pct").fill_null(0.02) +
                  pl.col("reservation_fee_usd_per_unit").fill_null(25.0)))
                .alias("virtual_cost"),
                (pl.col("required_qty_committed") * physical_factor * 
                 pl.col("unit_cost_usd"))
                .alias("physical_cost"),
            ])
            
            virtual_cost += float(seg_items["virtual_cost"].sum())
            physical_cost += float(seg_items["physical_cost"].sum())
        
        return virtual_cost, physical_cost
    
    def _calculate_exposure(
        self,
        region: Optional[str],
        bucket_type: str,
        scenario_id: str,
        policy_id: str,
        bucket_start: Optional[date],
        bucket_end: Optional[date],
        include_transition_penalty: bool,
        demand_multiplier: float,
    ) -> Tuple[float, float]:
        """Calculate exposure and write-down amounts."""
        exposure = 0.0
        write_down = 0.0
        
        requirements = self.loader.get_table("requirements")
        item_master = self.loader.get_table("item_master")
        policies = self.loader.get_table("policies")
        lifecycle = self.loader.get_table("lifecycle")
        
        if requirements is None or item_master is None or policies is None:
            return exposure, write_down
        
        # Filter requirements
        req_df = requirements.filter(pl.col("bucket_type") == bucket_type)
        if region and region != "All":
            req_df = req_df.filter(pl.col("region") == region)
        if bucket_start:
            req_df = req_df.filter(pl.col("bucket_start_date") >= bucket_start)
        if bucket_end:
            req_df = req_df.filter(pl.col("bucket_start_date") <= bucket_end)
        
        # Join with item master
        req_df = req_df.join(
            item_master.select(["item_id", "unit_cost_usd", "salvage_rate", "lead_time_weeks"]),
            on="item_id", how="left"
        )
        
        if len(req_df) == 0:
            return exposure, write_down
        
        # Policy parameters for high segment
        high_policy = policies.filter(
            (pl.col("policy_id") == policy_id) & (pl.col("segment") == "high")
        )
        if len(high_policy) == 0:
            return exposure, write_down
        
        virtual_factor = float(high_policy["virtual_qty_factor"][0])
        physical_factor = float(high_policy["physical_qty_factor"][0])
        commit_gate = int(high_policy["commit_gate_weeks"][0])
        
        # Focus on high-risk items for exposure calculation
        high_risk = req_df.filter(pl.col("lead_time_weeks") > 16)
        
        if len(high_risk) > 0:
            high_risk = high_risk.with_columns([
                pl.when(pl.col("lead_time_weeks") <= commit_gate)
                .then(pl.col("required_qty_committed") * physical_factor)
                .otherwise(pl.lit(0.0))
                .alias("physical_component"),
                (pl.col("required_qty_upside") * virtual_factor).alias("virtual_component"),
            ])
            
            exposure_factor = 0.45 + (physical_factor * 0.6)
            
            high_risk = high_risk.with_columns([
                ((pl.col("physical_component") + pl.col("virtual_component")) *
                 pl.col("unit_cost_usd") * exposure_factor * demand_multiplier)
                .alias("base_exposure"),
            ])
            
            if include_transition_penalty and lifecycle is not None and bucket_end:
                lscd_df = self._get_effective_lscd(lifecycle, scenario_id, bucket_type)
                high_risk = high_risk.join(lscd_df, on="item_id", how="left")
                high_risk = high_risk.with_columns([
                    pl.when(
                        pl.col("lscd_date_effective").is_not_null() &
                        (pl.col("lscd_date_effective") <= pl.lit(bucket_end))
                    )
                    .then(pl.lit(1.35))
                    .otherwise(pl.lit(1.0))
                    .alias("transition_penalty"),
                ])
            else:
                high_risk = high_risk.with_columns(pl.lit(1.0).alias("transition_penalty"))
            
            high_risk = high_risk.with_columns([
                (pl.col("base_exposure") * pl.col("transition_penalty")).alias("exposure"),
                (pl.col("base_exposure") * pl.col("transition_penalty") *
                 (1 - pl.col("salvage_rate").fill_null(0.2)))
                .alias("write_down"),
            ])
            
            exposure = float(high_risk["exposure"].sum())
            write_down = float(high_risk["write_down"].sum())
        
        return exposure, write_down
    
    def _check_ori_flag(
        self,
        region: Optional[str],
        bucket_type: str,
        bucket_start: Optional[date],
        bucket_end: Optional[date],
        policy_id: str
    ) -> bool:
        """Check Orphan Risk Indicator flag."""
        # ORI = true if high-risk physical qty exists without commit gate satisfaction
        item_master = self.loader.get_table("item_master")
        policies = self.loader.get_table("policies")
        requirements = self.loader.get_table("requirements")
        
        if item_master is None or policies is None or requirements is None:
            return False
        
        # Get high-risk items
        high_risk = item_master.filter(pl.col("lead_time_weeks") > 16).select(
            ["item_id", "lead_time_weeks"]
        )
        if len(high_risk) == 0:
            return False
        
        # Get commit gate for high segment
        policy_high = policies.filter(
            (pl.col("policy_id") == policy_id) & (pl.col("segment") == "high")
        )
        if len(policy_high) == 0:
            return False
        
        commit_gate = int(policy_high["commit_gate_weeks"][0])
        physical_factor = float(policy_high["physical_qty_factor"][0])
        if physical_factor <= 0:
            return False
        
        req_df = requirements.filter(pl.col("bucket_type") == bucket_type)
        if region and region != "All":
            req_df = req_df.filter(pl.col("region") == region)
        if bucket_start:
            req_df = req_df.filter(pl.col("bucket_start_date") >= bucket_start)
        if bucket_end:
            req_df = req_df.filter(pl.col("bucket_start_date") <= bucket_end)
        
        if len(req_df) == 0:
            return False
        
        req_df = req_df.join(high_risk, on="item_id", how="inner")
        if len(req_df) == 0:
            return False
        
        # If any high-risk item has lead time beyond commit gate with committed qty > 0
        orphans = req_df.filter(
            (pl.col("lead_time_weeks") > commit_gate) & (pl.col("required_qty_committed") > 0)
        )
        return len(orphans) > 0
    
    def _check_lscd_violation(
        self,
        region: Optional[str],
        bucket_type: str,
        bucket_end: Optional[date],
        scenario_id: str,
    ) -> bool:
        """Check for LSCD compliance violations."""
        lifecycle = self.loader.get_table("lifecycle")
        if lifecycle is None:
            return False
        
        # Check if bucket_end is past any LSCD dates for required items
        if not bucket_end:
            return False
        
        requirements = self.loader.get_table("requirements")
        if requirements is None:
            return False
        
        lscd_items = self._get_effective_lscd(lifecycle, scenario_id, bucket_type)
        if len(lscd_items) == 0:
            return False
        
        # Check if any required items have LSCD before bucket_end
        req_items = requirements["item_id"].unique().to_list()
        at_risk = lscd_items.filter(
            (pl.col("item_id").is_in(req_items)) & 
            (pl.col("lscd_date_effective") <= pl.lit(bucket_end))
        )
        
        return len(at_risk) > 0
    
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
            # Deterministic 1-2 bucket shift based on item_id suffix
            suffix = "".join(ch for ch in row["item_id"] if ch.isdigit())
            suffix_val = int(suffix[-1]) if suffix else 0
            shift_buckets = 1 if suffix_val % 2 == 0 else 2
            adjusted_rows.append({
                "item_id": row["item_id"],
                "lscd_date_effective": lscd_date - timedelta(days=days_per_bucket * shift_buckets)
            })
        
        return pl.DataFrame(adjusted_rows)
    
    def _get_max_exposure_across_scenarios(
        self,
        region: Optional[str],
        bucket_type: str,
        policy_id: str,
        bucket_start: Optional[date],
        bucket_end: Optional[date],
        include_transition_penalty: bool,
    ) -> float:
        """Return worst-case exposure across scenarios."""
        scenarios = ["baseline", "power_up", "constraint_tightened", "transition_shift"]
        max_exposure = 0.0
        for scenario_id in scenarios:
            supply_mult, demand_mult = self._get_scenario_multipliers(
                scenario_id, region, bucket_type, bucket_start, bucket_end
            )
            exposure, _ = self._calculate_exposure(
                region,
                bucket_type,
                scenario_id,
                policy_id,
                bucket_start,
                bucket_end,
                include_transition_penalty,
                demand_mult,
            )
            max_exposure = max(max_exposure, exposure)
        return max_exposure
    
    def get_coverage_by_bucket(
        self,
        region: Optional[str] = None,
        bucket_type: str = "month",
        scenario_id: str = "baseline",
        bucket_start: Optional[str] = None,
        bucket_end: Optional[str] = None,
    ) -> List[Dict]:
        """Get coverage breakdown by time bucket for charts."""
        demand_df = self.loader.get_table("capacity_demand")
        if demand_df is None:
            return []
        
        # Apply filters
        df = demand_df.filter(pl.col("bucket_type") == bucket_type)
        if region and region != "All":
            df = df.filter(pl.col("region") == region)
        start_date = self._parse_date(bucket_start)
        end_date = self._parse_date(bucket_end)
        if start_date:
            df = df.filter(pl.col("bucket_start_date") >= start_date)
        if end_date:
            df = df.filter(pl.col("bucket_start_date") <= end_date)
        
        # Group by bucket
        result = (
            df.group_by("bucket_start_date")
            .agg([
                pl.col("committed_units").sum().alias("committed"),
                pl.col("expected_units").sum().alias("expected"),
                pl.col("upside_units").sum().alias("upside"),
            ])
            .sort("bucket_start_date")
        )
        
        return [
            {
                "bucket": str(row["bucket_start_date"]),
                "committed": int(row["committed"]),
                "expected": int(row["expected"]),
                "upside": int(row["upside"]),
            }
            for row in result.to_dicts()
        ]
    
    def get_loss_profile(
        self,
        region: Optional[str] = None,
        bucket_type: str = "month",
        policy_id: str = "balanced",
    ) -> List[Dict]:
        """Get loss profile table (Best/Base/Worst cases)."""
        scenarios = ["baseline", "power_up", "constraint_tightened", "transition_shift"]
        case_map = []
        demand_df = self.loader.get_table("capacity_demand")
        end_date = None
        if demand_df is not None:
            df = demand_df.filter(pl.col("bucket_type") == bucket_type)
            if region and region != "All":
                df = df.filter(pl.col("region") == region)
            if len(df) > 0:
                end_date = df["bucket_start_date"].max()
        
        for scenario in scenarios:
            _, demand_mult = self._get_scenario_multipliers(
                scenario, region, bucket_type, None, None
            )
            exposure, write_down = self._calculate_exposure(
                region, bucket_type, scenario, policy_id, None, end_date, True, demand_mult
            )
            case_map.append((scenario, exposure, write_down))
        
        # Determine best/base/worst based on write-down
        best = min(case_map, key=lambda x: x[2])
        worst = max(case_map, key=lambda x: x[2])
        base = next((c for c in case_map if c[0] == "baseline"), best)
        
        item_master = self.loader.get_table("item_master")
        salvage_rate = 0.5
        if item_master is not None:
            salvage_rate = float(item_master["salvage_rate"].mean() or 0.5)
        
        profiles = []
        for label, case in [("Best", best), ("Base", base), ("Worst", worst)]:
            scenario, exposure, write_down = case
            profiles.append({
                "case": label,
                "scenario": scenario,
                "exposure_usd": round(exposure, 2),
                "salvage_rate": round(salvage_rate, 3),
                "write_down_usd": round(write_down, 2),
                "notes": self._get_scenario_notes(scenario),
            })
        
        return profiles
    
    def _get_scenario_notes(self, scenario: str) -> str:
        """Get human-readable notes for scenario."""
        notes = {
            "baseline": "Current state baseline",
            "power_up": "Power capacity expansion (+20% power)",
            "constraint_tightened": "Supply constrained, demand surge",
            "transition_shift": "Accelerated transitions, earlier LSCD",
        }
        return notes.get(scenario, "")
