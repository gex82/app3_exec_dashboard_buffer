"""
Scenario engine for BufferLab Exec.

Compares metrics across different scenarios.
"""

from typing import Dict, List, Optional

import polars as pl

from .data_loader import DataLoader
from .metrics import MetricsEngine, MetricResult


class ScenarioEngine:
    """Compares and analyzes metrics across scenarios."""
    
    def __init__(self, loader: DataLoader):
        self.loader = loader
        self.metrics_engine = MetricsEngine(loader)
        
    def compare_scenarios(
        self,
        scenarios: List[str],
        region: Optional[str] = None,
        bucket_type: str = "month",
        policy_id: str = "balanced",
        exposure_objective: str = "p95",
        include_transition_penalty: bool = True,
    ) -> List[Dict]:
        """Compare core metrics across multiple scenarios."""
        results = []
        
        for scenario_id in scenarios:
            metrics = self.metrics_engine.calculate_metrics(
                region=region,
                bucket_type=bucket_type,
                scenario_id=scenario_id,
                policy_id=policy_id,
                exposure_objective=exposure_objective,
                include_transition_penalty=include_transition_penalty,
            )
            
            res_dict = metrics.to_dict()
            res_dict["scenario_id"] = scenario_id
            results.append(res_dict)
            
        return results

    def get_waterfall_data(
        self,
        region: Optional[str] = None,
        bucket_type: str = "month",
        scenario_id: str = "baseline",
        policy_id: str = "balanced",
        exposure_objective: str = "p95",
        include_transition_penalty: bool = True,
    ) -> List[Dict]:
        """Get data for exposure waterfall chart."""
        metrics = self.metrics_engine.calculate_metrics(
            region=region,
            bucket_type=bucket_type,
            scenario_id=scenario_id,
            policy_id=policy_id,
            exposure_objective=exposure_objective,
            include_transition_penalty=include_transition_penalty,
        )
        
        # Breakdown exposure into components
        total = metrics.exposure_usd
        salvage = metrics.exposure_usd - metrics.write_down_usd
        net = metrics.write_down_usd
        
        return [
            {"label": "Gross Exposure", "value": total, "type": "total"},
            {"label": "Salvage Offset", "value": -salvage, "type": "negative"},
            {"label": "Net Exposure (Write-down)", "value": net, "type": "subtotal"},
        ]
