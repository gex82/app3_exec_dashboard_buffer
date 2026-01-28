"""
Policy engine for BufferLab Exec.

Evaluates buffer policy frontier and candidates.
"""

from typing import Dict, List, Optional

import polars as pl

from .data_loader import DataLoader
from .metrics import MetricsEngine


class PolicyEngine:
    """Evaluates and compares buffer policies."""
    
    def __init__(self, loader: DataLoader):
        self.loader = loader
        self.metrics_engine = MetricsEngine(loader)
        
    def evaluate_policies(
        self,
        region: Optional[str] = None,
        bucket_type: str = "month",
        scenario_id: str = "baseline",
        exposure_objective: str = "p95",
        include_transition_penalty: bool = True,
    ) -> List[Dict]:
        """Evaluate all available policies against current scenario."""
        policies_df = self.loader.get_table("policies")
        if policies_df is None:
            return []
            
        policy_ids = policies_df["policy_id"].unique().to_list()
        results = []
        
        for p_id in policy_ids:
            metrics = self.metrics_engine.calculate_metrics(
                region=region,
                bucket_type=bucket_type,
                scenario_id=scenario_id,
                policy_id=p_id,
                exposure_objective=exposure_objective,
                include_transition_penalty=include_transition_penalty,
            )
            
            res = metrics.to_dict()
            res["policy_id"] = p_id
            
            # Add policy parameters for the table
            p_data = policies_df.filter(pl.col("policy_id") == p_id)
            res["posture"] = p_id
            res["virtual_qty_factor"] = float(p_data["virtual_qty_factor"].mean())
            res["physical_qty_factor"] = float(p_data["physical_qty_factor"].mean())
            res["commit_gate_weeks"] = int(p_data["commit_gate_weeks"].mean())
            res["exposure_cap_usd"] = float(p_data["exposure_cap_usd"].sum())
            res["coverage_pct"] = res.get("committed_coverage_pct", 0.0)
            res["upside_pct"] = res.get("upside_capture_pct", 0.0)
            
            results.append(res)
            
        recommended_policy = self.recommend_policy(results, exposure_objective)
        for res in results:
            res["recommended"] = (res["policy_id"] == recommended_policy)
            
        return results

    def get_frontier_data(
        self,
        region: Optional[str] = None,
        bucket_type: str = "month",
        scenario_id: str = "baseline",
        exposure_objective: str = "p95",
        include_transition_penalty: bool = True,
    ) -> List[Dict]:
        """Get scatter plot data for policy frontier."""
        results = self.evaluate_policies(
            region=region,
            bucket_type=bucket_type,
            scenario_id=scenario_id,
            exposure_objective=exposure_objective,
            include_transition_penalty=include_transition_penalty,
        )
        
        frontier = []
        for r in results:
            frontier.append({
                "x": r["buffer_total_cost_usd"],
                "y": r["upside_capture_pct"],
                "r": max(5, min(20, r["max_exposure_usd"] / 1_000_000)),
                "label": r["policy_id"],
                "exposure": r["max_exposure_usd"],
                "status": r["exposure_status"]
            })
            
        return frontier

    def recommend_policy(self, results: List[Dict], exposure_objective: str) -> str:
        """Select a recommended policy based on objective and exposure status."""
        if not results:
            return "balanced"
        
        eligible = [r for r in results if r.get("exposure_status") != "red"]
        if not eligible:
            eligible = results
        
        if exposure_objective == "worst_case":
            best = min(
                eligible,
                key=lambda r: (r.get("max_exposure_usd", 0.0), -r.get("upside_capture_pct", 0.0))
            )
        else:
            best = max(
                eligible,
                key=lambda r: (r.get("upside_capture_pct", 0.0), -r.get("buffer_total_cost_usd", 0.0))
            )
        
        return best.get("policy_id", "balanced")
