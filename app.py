"""
BufferLab Exec - Executive Dashboard for Buffer Strategy

Flask application entry point.
"""

import os
import sys
from datetime import datetime
from pathlib import Path
from io import StringIO
from urllib.parse import urlencode
import csv

from flask import Flask, render_template, jsonify, request, send_file, Response
import polars as pl

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from bufferlab_exec.config import get_config, load_config
from bufferlab_exec.data_loader import DataLoader, get_loader, set_loader
from bufferlab_exec.data_contract import validate_data_contract
from bufferlab_exec.metrics import MetricsEngine
from bufferlab_exec.segmentation import SegmentationEngine
from bufferlab_exec.scenario_engine import ScenarioEngine
from bufferlab_exec.policy_engine import PolicyEngine
from bufferlab_exec.buffer_models import BufferEngine


app = Flask(__name__)
app.secret_key = 'bufferlab-exec-secret-key-2024'


@app.template_filter("currency")
def format_currency(value) -> str:
    """Format a numeric value as USD."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return "$0"
    if abs(value) >= 1000:
        return f"${value:,.0f}"
    return f"${value:,.2f}"


@app.template_filter("percent")
def format_percent(value) -> str:
    """Format a numeric value as percent."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return "0.0%"
    return f"{value:.1f}%"


# =============================================================================
# Global State Management
# =============================================================================

class AppState:
    """Global application state."""
    loader: DataLoader = None
    contract_result = None
    
    @classmethod
    def initialize(cls):
        """Initialize the application state (load data)."""
        config = get_config()
        cls.loader = DataLoader(config.data_path)
        cls.loader.load_all_tables()
        cls.contract_result = validate_data_contract(cls.loader)
        set_loader(cls.loader)

    @classmethod
    def get_stats(cls) -> dict:
        """Get current loading statistics."""
        if not cls.loader:
            return {"tables_loaded": 0, "contract_passed": False}
        
        return {
            "tables_loaded": sum(1 for v in cls.loader.loaded_tables.values() if v),
            "contract_passed": cls.contract_result.passed if cls.contract_result else False,
            "contract_errors": len(cls.contract_result.errors) if cls.contract_result else 0,
        }


@app.context_processor
def inject_globals():
    """Inject global variables into templates."""
    return {
        "stats": AppState.get_stats(),
        "now": datetime.now(),
        "config": get_config(),
    }


@app.before_request
def ensure_initialized():
    """Ensure data is loaded before handling requests."""
    if AppState.loader is None:
        try:
            AppState.initialize()
        except Exception:
            # Allow page to render with empty state if data is missing
            pass


# =============================================================================
# Helper Functions
# =============================================================================

def parse_bool(value: str, default: bool = True) -> bool:
    if value is None:
        return default
    return str(value).lower() in ("1", "true", "yes", "on")


def get_filter_params():
    """Extract filter parameters from request args."""
    def clean(value: str):
        if value in (None, "", "All"):
            return None
        return value
    
    return {
        "region": request.args.get("region", "All"),
        "bucket_type": request.args.get("bucket_type", "month"),
        "bucket_start": clean(request.args.get("bucket_start")),
        "bucket_end": clean(request.args.get("bucket_end")),
        "scenario_id": request.args.get("scenario_id", "baseline"),
        "policy_id": request.args.get("policy_id", "balanced"),
        "exposure_objective": request.args.get("exposure_objective", "p95"),
        "include_transition_penalty": parse_bool(
            request.args.get("include_transition_penalty"), True
        ),
    }


def build_query(params: dict) -> str:
    """Build a query string from params dict."""
    filtered = {k: v for k, v in params.items() if v is not None}
    return urlencode(filtered)


# =============================================================================
# Routes
# =============================================================================

@app.route("/")
def index():
    """Tab 1: Decision Pack."""
    params = get_filter_params()
    loader = AppState.loader
    
    if not loader or not loader.is_loaded("capacity_demand"):
        return render_template(
            "index.html",
            params=params,
            regions=[],
            scenarios=[],
            policies=[],
            buckets=[],
            metrics=None,
            coverage_chart=[],
            frontier_chart=[],
            loss_profile=[],
            governance_exceptions=[],
            export_query=build_query(params),
        )

    metrics_engine = MetricsEngine(loader)
    metrics = metrics_engine.calculate_metrics(**params)
    
    # Chart Data
    coverage_chart = metrics_engine.get_coverage_by_bucket(
        region=params["region"], 
        bucket_type=params["bucket_type"],
        scenario_id=params["scenario_id"],
        bucket_start=params["bucket_start"],
        bucket_end=params["bucket_end"],
    )
    
    policy_engine = PolicyEngine(loader)
    frontier_chart = policy_engine.get_frontier_data(
        region=params["region"],
        bucket_type=params["bucket_type"],
        scenario_id=params["scenario_id"],
        exposure_objective=params["exposure_objective"],
        include_transition_penalty=params["include_transition_penalty"],
    )
    
    # Table Data
    loss_profile = metrics_engine.get_loss_profile(
        region=params["region"],
        bucket_type=params["bucket_type"],
        policy_id=params["policy_id"]
    )
    
    governance_exceptions = []
    if metrics.exposure_status == "red":
        governance_exceptions.append("Exposure exceeds cap for current policy.")
    if metrics.ori_flag:
        governance_exceptions.append("ORI flagged: high-risk physical outside commit gate.")
    if metrics.lscd_violation_flag:
        governance_exceptions.append("LSCD compliance risk in selected horizon.")
    
    return render_template(
        "index.html",
        params=params,
        metrics=metrics.to_dict(),
        regions=loader.get_regions(),
        scenarios=loader.get_scenarios(),
        policies=loader.get_policies(),
        buckets=loader.get_time_buckets(params["bucket_type"]),
        coverage_chart=coverage_chart,
        frontier_chart=frontier_chart,
        loss_profile=loss_profile,
        governance_exceptions=governance_exceptions,
        export_query=build_query(params),
    )


@app.route("/segments")
def segments():
    """Tab 2: Segments & Models."""
    params = get_filter_params()
    loader = AppState.loader
    if not loader: return "Loader not initialized", 500
    
    category = request.args.get("category", "All")
    seg_filter = request.args.get("segment", "All")
    transition_overlay = parse_bool(request.args.get("transition_overlay"), True)
    show_virtual = parse_bool(request.args.get("show_virtual"), True)
    show_physical = parse_bool(request.args.get("show_physical"), True)
    
    seg_engine = SegmentationEngine(loader)
    
    # KPI metrics
    counts = seg_engine.get_segment_counts(
        category=category,
        region=params["region"],
        bucket_type=params["bucket_type"],
        bucket_start=params["bucket_start"],
        bucket_end=params["bucket_end"],
        policy_id=params["policy_id"],
        scenario_id=params["scenario_id"],
        include_transition=transition_overlay,
    )
    value_dist = seg_engine.get_segment_value_distribution(
        category=category,
        region=params["region"],
        bucket_type=params["bucket_type"],
        bucket_start=params["bucket_start"],
        bucket_end=params["bucket_end"],
        policy_id=params["policy_id"],
        scenario_id=params["scenario_id"],
        include_transition=transition_overlay,
    )
    buffer_totals = seg_engine.get_buffer_totals_by_type(
        policy_id=params["policy_id"],
        region=params["region"],
        bucket_type=params["bucket_type"],
        bucket_start=params["bucket_start"],
        bucket_end=params["bucket_end"],
        scenario_id=params["scenario_id"],
        include_transition=transition_overlay,
    )
    
    # Table Data
    items_df = seg_engine.get_segmented_items(
        category=category,
        segment=seg_filter,
        region=params["region"],
        bucket_type=params["bucket_type"],
        bucket_start=params["bucket_start"],
        bucket_end=params["bucket_end"],
        policy_id=params["policy_id"],
        scenario_id=params["scenario_id"],
        include_transition=transition_overlay,
    )
    total_items = items_df.height if not items_df.is_empty() else 0
    items = items_df.head(200).to_dicts() if total_items > 0 else []
    
    # Chart Data
    cat_chart = seg_engine.get_segment_by_category_chart(
        region=params["region"],
        bucket_type=params["bucket_type"],
        bucket_start=params["bucket_start"],
        bucket_end=params["bucket_end"],
        policy_id=params["policy_id"],
        scenario_id=params["scenario_id"],
        include_transition=transition_overlay,
    )
    lever_heatmap = seg_engine.get_buffer_lever_heatmap()
    
    return render_template(
        "segments.html",
        params=params,
        category=category,
        segment_filter=seg_filter,
        categories=loader.get_categories(),
        regions=loader.get_regions(),
        buckets=loader.get_time_buckets(params["bucket_type"]),
        policies=loader.get_policies(),
        counts=counts,
        value_dist=value_dist,
        buffer_totals=buffer_totals,
        items=items,
        total_items=total_items,
        cat_chart=cat_chart,
        lever_heatmap=lever_heatmap,
        models=seg_engine.get_model_descriptions(),
        transition_overlay=transition_overlay,
        show_virtual=show_virtual,
        show_physical=show_physical,
        export_query=build_query({
            "category": category if category != "All" else None,
            "segment": seg_filter if seg_filter != "All" else None,
            "region": params["region"] if params["region"] != "All" else None,
            "bucket_type": params["bucket_type"],
            "bucket_start": params["bucket_start"],
            "bucket_end": params["bucket_end"],
            "policy_id": params["policy_id"],
            "scenario_id": params["scenario_id"],
            "transition_overlay": "1" if transition_overlay else "0",
        }),
    )


@app.route("/scenarios")
def scenarios():
    """Tab 3: Scenarios & Frontier."""
    params = get_filter_params()
    loader = AppState.loader
    if not loader: return "Loader not initialized", 500
    
    scenario_engine = ScenarioEngine(loader)
    policy_engine = PolicyEngine(loader)
    metrics_engine = MetricsEngine(loader)
    
    scenario_ids = request.args.getlist("scenario_ids")
    available = loader.get_scenarios()
    if not scenario_ids:
        scenario_ids = [params["scenario_id"]]
    scenario_ids = [s for s in scenario_ids if s in available]
    if not scenario_ids:
        scenario_ids = [params["scenario_id"]]
    scenarios_to_compare = scenario_ids[:3]
    if scenarios_to_compare:
        params["scenario_id"] = scenarios_to_compare[0]
    
    comparison = scenario_engine.compare_scenarios(
        scenarios_to_compare,
        region=params["region"],
        bucket_type=params["bucket_type"],
        policy_id=params["policy_id"],
        exposure_objective=params["exposure_objective"],
        include_transition_penalty=params["include_transition_penalty"],
    )
    
    # Frontier data
    frontier_chart = policy_engine.get_frontier_data(
        region=params["region"],
        bucket_type=params["bucket_type"],
        scenario_id=params["scenario_id"],
        exposure_objective=params["exposure_objective"],
        include_transition_penalty=params["include_transition_penalty"],
    )
    
    # Waterfall data
    waterfall = scenario_engine.get_waterfall_data(
        region=params["region"],
        bucket_type=params["bucket_type"],
        scenario_id=params["scenario_id"],
        policy_id=params["policy_id"],
        exposure_objective=params["exposure_objective"],
        include_transition_penalty=params["include_transition_penalty"],
    )
    
    # Policy evaluation table
    policy_eval = policy_engine.evaluate_policies(
        region=params["region"],
        bucket_type=params["bucket_type"],
        scenario_id=params["scenario_id"],
        exposure_objective=params["exposure_objective"],
        include_transition_penalty=params["include_transition_penalty"],
    )
    
    focus_scenario = scenarios_to_compare[0] if scenarios_to_compare else params["scenario_id"]
    baseline_metrics = metrics_engine.calculate_metrics(
        region=params["region"],
        bucket_type=params["bucket_type"],
        scenario_id="baseline",
        policy_id=params["policy_id"],
        exposure_objective=params["exposure_objective"],
        include_transition_penalty=params["include_transition_penalty"],
    )
    focus_metrics = metrics_engine.calculate_metrics(
        region=params["region"],
        bucket_type=params["bucket_type"],
        scenario_id=focus_scenario,
        policy_id=params["policy_id"],
        exposure_objective=params["exposure_objective"],
        include_transition_penalty=params["include_transition_penalty"],
    )
    
    delta_metrics = {
        "delta_upside": focus_metrics.upside_capture_pct - baseline_metrics.upside_capture_pct,
        "delta_buffer": focus_metrics.buffer_total_cost_usd - baseline_metrics.buffer_total_cost_usd,
        "delta_exposure": focus_metrics.max_exposure_usd - baseline_metrics.max_exposure_usd,
        "focus_scenario": focus_scenario,
    }
    
    recommended_policy = policy_engine.recommend_policy(
        policy_eval, params["exposure_objective"]
    )
    
    return render_template(
        "scenarios.html",
        params=params,
        regions=loader.get_regions(),
        scenarios=loader.get_scenarios(),
        policies=loader.get_policies(),
        comparison=comparison,
        frontier_chart=frontier_chart,
        waterfall=waterfall,
        policy_eval=policy_eval,
        scenario_ids=scenarios_to_compare,
        delta_metrics=delta_metrics,
        recommended_policy=recommended_policy,
        export_query=build_query({
            "region": params["region"] if params["region"] != "All" else None,
            "bucket_type": params["bucket_type"],
            "scenario_id": params["scenario_id"],
            "exposure_objective": params["exposure_objective"],
            "include_transition_penalty": "1" if params["include_transition_penalty"] else "0",
        }),
    )


# =============================================================================
# Export Routes
# =============================================================================

@app.route("/export/finance-pack.json")
def export_finance_json():
    params = get_filter_params()
    metrics = MetricsEngine(AppState.loader).calculate_metrics(**params)
    data = {
        "filters": params,
        "metrics": metrics.to_dict(),
        "timestamp": datetime.now().isoformat()
    }
    return jsonify(data)


@app.route("/export/finance-pack.csv")
def export_finance_csv():
    params = get_filter_params()
    metrics = MetricsEngine(AppState.loader).calculate_metrics(**params)
    m_dict = metrics.to_dict()
    
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=m_dict.keys())
    writer.writeheader()
    writer.writerow(m_dict)
    
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-disposition": "attachment; filename=finance-pack.csv"}
    )


@app.route("/export/policy-eval.csv")
def export_policy_eval():
    params = get_filter_params()
    eval_data = PolicyEngine(AppState.loader).evaluate_policies(
        region=params["region"],
        bucket_type=params["bucket_type"],
        scenario_id=params["scenario_id"],
        exposure_objective=params["exposure_objective"],
        include_transition_penalty=params["include_transition_penalty"],
    )
    
    if not eval_data: return "No data", 404
    
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=eval_data[0].keys())
    writer.writeheader()
    writer.writerows(eval_data)
    
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-disposition": "attachment; filename=policy-eval.csv"}
    )


@app.route("/export/segmentation.csv")
def export_segmentation():
    category = request.args.get("category", "All")
    segment = request.args.get("segment", "All")
    region = request.args.get("region", "All")
    bucket_type = request.args.get("bucket_type", "month")
    bucket_start = request.args.get("bucket_start")
    bucket_end = request.args.get("bucket_end")
    policy_id = request.args.get("policy_id", "balanced")
    scenario_id = request.args.get("scenario_id", "baseline")
    transition_overlay = parse_bool(request.args.get("transition_overlay"), True)
    seg_engine = SegmentationEngine(AppState.loader)
    df = seg_engine.get_segmented_items(
        category=category,
        segment=segment,
        region=region,
        bucket_type=bucket_type,
        bucket_start=bucket_start,
        bucket_end=bucket_end,
        policy_id=policy_id,
        scenario_id=scenario_id,
        include_transition=transition_overlay,
    )
    
    if df.is_empty(): return "No data", 404
    
    output = StringIO()
    df.write_csv(output)
    
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-disposition": "attachment; filename=segmentation.csv"}
    )


@app.route("/diagnostics")
def diagnostics():
    """Diagnostics page."""
    return render_template(
        "diagnostics.html",
        contract_result=AppState.contract_result,
        loader=AppState.loader
    )


@app.route("/load-data", methods=["POST"])
def load_data():
    """Trigger data regeneration and loading."""
    try:
        import subprocess
        # Run generator
        script_path = Path(__file__).parent / "scripts" / "generate_synth_data.py"
        data_path = Path(__file__).parent / "data" / "synth"
        subprocess.run([sys.executable, str(script_path), "--out", str(data_path)], check=True)
        
        # Reload
        AppState.initialize()
        return jsonify({"success": True, "message": "Synthetic data loaded successfully"})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


# =============================================================================
# Initialization
# =============================================================================

if __name__ == "__main__":
    AppState.initialize()
    # Ensure synth data exists before running if possible
    if not AppState.loader.is_loaded("capacity_demand"):
        print("Initial data missing. Please run scripts/generate_synth_data.py")
        
    app.run(port=5003, debug=True)
