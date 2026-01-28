#!/usr/bin/env python3
"""
Synthetic Data Generator for BufferLab Exec

Generates realistic synthetic data to demonstrate all dashboard features.

Usage:
    python scripts/generate_synth_data.py --out data/synth --seed 42
"""

import argparse
import os
from datetime import date, timedelta
from pathlib import Path
from typing import List, Tuple

import numpy as np
import polars as pl


# ============================================================================
# Constants
# ============================================================================

REGIONS = ["East US", "West US", "Central US", "North Europe", "UK South", "APAC"]
SCENARIOS = ["baseline", "power_up", "constraint_tightened", "transition_shift"]
POLICIES = ["conservative", "balanced", "aggressive"]
SEGMENTS = ["low", "medium", "high"]
CATEGORIES = ["GPU", "Callan", "FEN"]


def get_time_buckets(start_date: date, months: int = 18) -> Tuple[List[dict], List[dict]]:
    """Generate monthly and quarterly time buckets."""
    monthly = []
    quarterly = []
    
    current = start_date.replace(day=1)
    quarter_start = current
    
    for i in range(months):
        monthly.append({
            "bucket_type": "month",
            "bucket_start_date": current,
        })
        
        # Track quarters
        if (i + 1) % 3 == 0 or i == months - 1:
            quarterly.append({
                "bucket_type": "quarter",
                "bucket_start_date": quarter_start,
            })
            quarter_start = current + timedelta(days=32)
            quarter_start = quarter_start.replace(day=1)
        
        # Advance to next month
        if current.month == 12:
            current = current.replace(year=current.year + 1, month=1)
        else:
            current = current.replace(month=current.month + 1)
    
    return monthly, quarterly


def generate_capacity_demand(rng: np.random.Generator, start_date: date) -> pl.DataFrame:
    """Generate capacity demand by region and time bucket."""
    monthly, quarterly = get_time_buckets(start_date)
    
    rows = []
    for region in REGIONS:
        # Base demand varies by region
        base_committed = rng.integers(250, 900)
        growth_rate = rng.uniform(0.01, 0.03)
        shock_indices = set(rng.choice(np.arange(3, 15), size=2, replace=False).tolist())
        
        # Monthly buckets
        for i, bucket in enumerate(monthly):
            # Apply growth trend
            committed = int(base_committed * (1 + growth_rate) ** i)
            expected = int(committed * rng.uniform(1.05, 1.15))
            upside = int(committed * rng.uniform(0.10, 0.25))
            
            # Add shock events (2 random months with +40% upside)
            if i in shock_indices:
                upside = int(upside * 1.4)
            
            rows.append({
                "region": region,
                "bucket_type": "month",
                "bucket_start_date": bucket["bucket_start_date"],
                "committed_units": committed,
                "expected_units": expected,
                "upside_units": upside,
            })
        
        # Quarterly buckets (aggregate)
        for i, bucket in enumerate(quarterly):
            committed = int(base_committed * 3 * (1 + growth_rate) ** (i * 3))
            expected = int(committed * rng.uniform(1.05, 1.15))
            upside = int(committed * rng.uniform(0.10, 0.25))
            
            rows.append({
                "region": region,
                "bucket_type": "quarter",
                "bucket_start_date": bucket["bucket_start_date"],
                "committed_units": committed,
                "expected_units": expected,
                "upside_units": upside,
            })
    
    return pl.DataFrame(rows)


def generate_constraints(rng: np.random.Generator, start_date: date) -> pl.DataFrame:
    """Generate scenario constraint modifiers."""
    monthly, quarterly = get_time_buckets(start_date)
    all_buckets = monthly + quarterly
    
    # Scenario definitions
    scenario_defs = {
        "baseline": {"power": 0, "supply": 0, "demand": 0},
        "power_up": {"power": 0.20, "supply": 0.10, "demand": 0},
        "constraint_tightened": {"power": -0.20, "supply": -0.20, "demand": 0.20},
        "transition_shift": {"power": 0, "supply": -0.10, "demand": 0},
    }
    
    rows = []
    for scenario_id, deltas in scenario_defs.items():
        for region in REGIONS:
            for bucket in all_buckets:
                # Add some regional variation
                power_delta = deltas["power"] * rng.uniform(0.8, 1.2)
                supply_delta = deltas["supply"] * rng.uniform(0.8, 1.2)
                demand_delta = deltas["demand"] * rng.uniform(0.8, 1.2)
                
                rows.append({
                    "scenario_id": scenario_id,
                    "region": region,
                    "bucket_type": bucket["bucket_type"],
                    "bucket_start_date": bucket["bucket_start_date"],
                    "power_mw_delta_pct": round(power_delta, 3),
                    "supply_delta_pct": round(supply_delta, 3),
                    "demand_delta_pct": round(demand_delta, 3),
                })
    
    return pl.DataFrame(rows)


def generate_translation_factors(rng: np.random.Generator) -> pl.DataFrame:
    """Generate capacity to equipment translation factors."""
    rows = []
    for idx, region in enumerate(REGIONS):
        cap_per_rack = rng.uniform(1.5, 3.0)
        mor_per_rack = 0.05 if idx == 0 else rng.uniform(0.04, 0.06)
        rows.append({
            "region": region,
            "capacity_unit_name": "standard_rack",
            "cap_per_rack": round(cap_per_rack, 3),
            "mw_per_rack": round(rng.uniform(0.015, 0.025), 4),
            "mor_per_rack": round(mor_per_rack, 4),
            "callan_per_rack": round(rng.uniform(1.5, 2.5), 2),
            "fen_per_rack": round(rng.uniform(2.0, 4.0), 2),
        })
    
    return pl.DataFrame(rows)


def generate_item_master(rng: np.random.Generator) -> pl.DataFrame:
    """Generate ~250 component items with risk attributes."""
    rows = []
    item_num = 1
    
    # Distribution: 90 GPU, 80 Callan, 80 FEN
    category_counts = {"GPU": 90, "Callan": 80, "FEN": 80}
    
    for category, count in category_counts.items():
        for i in range(count):
            # Determine risk tier based on random assignment
            tier = rng.choice(["low", "medium", "high"], p=[0.35, 0.40, 0.25])
            
            # Set attributes based on tier
            if tier == "low":
                lead_time = rng.integers(2, 7)
                unit_cost = rng.uniform(50, 500)
                fungibility = rng.uniform(0.7, 1.0)
                constrained = 0 if rng.random() > 0.05 else 1
                salvage = rng.uniform(0.7, 0.95)
                square_set_critical = 0 if rng.random() > 0.2 else 1
            elif tier == "medium":
                lead_time = rng.integers(6, 17)
                unit_cost = rng.uniform(500, 5000)
                fungibility = rng.uniform(0.3, 0.7)
                constrained = 0 if rng.random() > 0.20 else 1
                salvage = rng.uniform(0.4, 0.7)
                square_set_critical = 0 if rng.random() > 0.4 else 1
            else:  # high
                lead_time = rng.integers(16, 41)
                unit_cost = rng.uniform(5000, 150000)
                fungibility = rng.uniform(0.0, 0.3)
                constrained = 0 if rng.random() > 0.50 else 1
                salvage = rng.uniform(0.05, 0.4)
                square_set_critical = 0 if rng.random() > 0.6 else 1
            
            subcategory = f"{category}_{tier[:3].upper()}_{i // 10 + 1:02d}"
            
            # Base usage per rack by category
            if category == "GPU":
                base_qty = rng.uniform(0.8, 2.6)
            elif category == "Callan":
                base_qty = rng.uniform(0.5, 1.8)
            else:
                base_qty = rng.uniform(0.6, 2.2)
            
            critical_multiplier = 1.0 + (0.8 * square_set_critical) + (0.4 * constrained)
            risk_multiplier = 1.0 + (lead_time / 40.0) * 0.6
            qty_per_rack = base_qty * critical_multiplier * risk_multiplier
            
            rows.append({
                "item_id": f"ITEM_{category[:3]}_{item_num:04d}",
                "category": category,
                "subcategory": subcategory,
                "unit_cost_usd": round(unit_cost, 2),
                "lead_time_weeks": int(lead_time),
                "fungibility_score": round(fungibility, 3),
                "constrained_flag": int(constrained),
                "square_set_critical": int(square_set_critical),
                "salvage_rate": round(salvage, 3),
                "qty_per_rack": round(qty_per_rack, 3),
                "shared_component": 0,
            })
            item_num += 1
    
    df = pl.DataFrame(rows)
    
    # Tag a subset of items as shared components (at least 3 per category)
    shared_ids = []
    for category in CATEGORIES:
        cat_ids = df.filter(pl.col("category") == category)["item_id"].to_list()
        take_count = max(3, int(len(cat_ids) * 0.08))
        shared_ids.extend(rng.choice(cat_ids, size=take_count, replace=False).tolist())
    
    df = df.with_columns([
        pl.col("item_id").is_in(shared_ids).cast(pl.Int8).alias("shared_component"),
        pl.when(pl.col("item_id").is_in(shared_ids))
        .then(pl.col("qty_per_rack") * 1.35)
        .otherwise(pl.col("qty_per_rack"))
        .alias("qty_per_rack"),
    ])
    
    return df


def generate_lifecycle(
    rng: np.random.Generator,
    item_master: pl.DataFrame,
    start_date: date
) -> pl.DataFrame:
    """Generate lifecycle/transition data for ~15% of items."""
    items = item_master.to_dicts()
    high_risk_items = [item for item in items if item["lead_time_weeks"] > 16]
    
    forced_count = min(10, len(high_risk_items))
    forced_ids = set(rng.choice([i["item_id"] for i in high_risk_items], size=forced_count, replace=False))
    
    target_total = max(int(len(items) * 0.15), forced_count)
    remaining_pool = [i["item_id"] for i in items if i["item_id"] not in forced_ids]
    remaining_count = max(0, target_total - forced_count)
    remaining_ids = set(rng.choice(remaining_pool, size=remaining_count, replace=False)) if remaining_count else set()
    
    transition_ids = forced_ids.union(remaining_ids)
    
    rows = []
    for item in items:
        if item["item_id"] not in transition_ids:
            continue
        # Transition starts 3-12 months from now
        trans_start_offset = int(rng.integers(60, 300))
        trans_start = start_date + timedelta(days=trans_start_offset)
        
        # LSCD is 2-6 months after transition start
        lscd_offset = int(rng.integers(60, 150))
        lscd = trans_start + timedelta(days=lscd_offset)
        
        # Transition ends 1-3 months after LSCD
        trans_end_offset = int(rng.integers(30, 90))
        trans_end = lscd + timedelta(days=trans_end_offset)
        
        # EOL is 3-6 months after transition end
        eol_offset = int(rng.integers(90, 180))
        eol = trans_end + timedelta(days=eol_offset)
        
        rows.append({
            "item_id": item["item_id"],
            "transition_start_date": trans_start,
            "transition_end_date": trans_end,
            "lscd_date": lscd,
            "eol_date": eol,
        })
    
    return pl.DataFrame(rows)


def generate_requirements(rng: np.random.Generator, item_master: pl.DataFrame,
                          capacity_demand: pl.DataFrame,
                          translation_factors: pl.DataFrame) -> pl.DataFrame:
    """Generate demand-to-item quantity requirements."""
    items = item_master.to_dicts()
    demand_rows = capacity_demand.to_dicts()
    cap_map = {
        row["region"]: float(row["cap_per_rack"])
        for row in translation_factors.select(["region", "cap_per_rack"]).to_dicts()
    }
    
    rows = []
    for demand in demand_rows:
        region = demand["region"]
        cap_per_rack = cap_map.get(region, 2.0)
        racks_committed = float(demand["committed_units"]) / cap_per_rack
        racks_upside = float(demand["upside_units"]) / cap_per_rack
        
        for item in items:
            qty_per_rack = float(item.get("qty_per_rack", 1.0))
            shared_multiplier = 1.15 if item.get("shared_component", 0) == 1 else 1.0
            
            committed_qty = int(racks_committed * qty_per_rack * shared_multiplier * rng.uniform(0.9, 1.1))
            upside_qty = int(racks_upside * qty_per_rack * shared_multiplier * rng.uniform(0.6, 1.0))
            
            rows.append({
                "region": region,
                "bucket_type": demand["bucket_type"],
                "bucket_start_date": demand["bucket_start_date"],
                "item_id": item["item_id"],
                "required_qty_committed": max(0, committed_qty),
                "required_qty_upside": max(0, upside_qty),
            })
    
    return pl.DataFrame(rows)


def generate_policies(rng: np.random.Generator) -> pl.DataFrame:
    """Generate policy configurations (3 policies x 3 segments)."""
    rows = []
    
    policy_defs = {
        "conservative": {
            "low": {"virtual": 0.3, "physical": 0.1, "gate": 4, "pbc": 0.9, "cap": 5_000_000},
            "medium": {"virtual": 0.5, "physical": 0.2, "gate": 6, "pbc": 0.85, "cap": 10_000_000},
            "high": {"virtual": 0.8, "physical": 0.1, "gate": 12, "pbc": 0.8, "cap": 20_000_000},
        },
        "balanced": {
            "low": {"virtual": 0.2, "physical": 0.2, "gate": 3, "pbc": 0.85, "cap": 8_000_000},
            "medium": {"virtual": 0.4, "physical": 0.3, "gate": 5, "pbc": 0.8, "cap": 15_000_000},
            "high": {"virtual": 0.6, "physical": 0.2, "gate": 10, "pbc": 0.75, "cap": 30_000_000},
        },
        "aggressive": {
            "low": {"virtual": 0.1, "physical": 0.3, "gate": 2, "pbc": 0.8, "cap": 12_000_000},
            "medium": {"virtual": 0.3, "physical": 0.4, "gate": 4, "pbc": 0.75, "cap": 25_000_000},
            "high": {"virtual": 0.4, "physical": 0.3, "gate": 8, "pbc": 0.7, "cap": 50_000_000},
        },
    }
    
    for policy_id, segments in policy_defs.items():
        for segment, params in segments.items():
            rows.append({
                "policy_id": policy_id,
                "segment": segment,
                "virtual_qty_factor": params["virtual"],
                "physical_qty_factor": params["physical"],
                "commit_gate_weeks": params["gate"],
                "pbc_threshold": params["pbc"],
                "exposure_cap_usd": params["cap"],
            })
    
    return pl.DataFrame(rows)


def generate_pbc(rng: np.random.Generator, start_date: date) -> pl.DataFrame:
    """Generate probability of build completion by region/time."""
    monthly, quarterly = get_time_buckets(start_date)
    all_buckets = monthly + quarterly
    
    rows = []
    for region in REGIONS:
        for bucket in all_buckets:
            # Base PBC with some variation
            pbc_committed = rng.uniform(0.80, 0.98)
            pbc_upside = rng.uniform(0.30, 0.80)
            
            rows.append({
                "region": region,
                "bucket_type": bucket["bucket_type"],
                "bucket_start_date": bucket["bucket_start_date"],
                "pbc_committed": round(pbc_committed, 3),
                "pbc_upside": round(pbc_upside, 3),
            })
    
    return pl.DataFrame(rows)


def generate_virtual_pricing(rng: np.random.Generator, 
                              item_master: pl.DataFrame) -> pl.DataFrame:
    """Generate virtual buffer pricing for items."""
    rows = []
    
    for item in item_master.to_dicts():
        # High-risk items have higher premiums
        if item["lead_time_weeks"] > 16:
            premium = rng.uniform(0.02, 0.08)
            fee = rng.uniform(50, 500)
        elif item["lead_time_weeks"] > 6:
            premium = rng.uniform(0.01, 0.04)
            fee = rng.uniform(20, 100)
        else:
            premium = rng.uniform(0.00, 0.01)
            fee = rng.uniform(5, 30)
        
        rows.append({
            "item_id": item["item_id"],
            "option_premium_pct": round(premium, 4),
            "reservation_fee_usd_per_unit": round(fee, 2),
        })
    
    return pl.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic data for BufferLab Exec")
    parser.add_argument("--out", type=str, default="data/synth",
                        help="Output directory for CSV files")
    parser.add_argument("--seed", type=int, default=42,
                        help="Random seed for reproducibility")
    args = parser.parse_args()
    
    # Create output directory
    out_path = Path(args.out)
    out_path.mkdir(parents=True, exist_ok=True)
    
    # Initialize RNG
    rng = np.random.default_rng(args.seed)
    
    # Start date is next month
    today = date.today()
    if today.month == 12:
        start_date = date(today.year + 1, 1, 1)
    else:
        start_date = date(today.year, today.month + 1, 1)
    
    print(f"Generating synthetic data with seed={args.seed}...")
    print(f"Start date: {start_date}")
    print(f"Output directory: {out_path}")
    print()
    
    # Generate all datasets
    print("Generating capacity_demand.csv...")
    capacity_demand = generate_capacity_demand(rng, start_date)
    capacity_demand.write_csv(out_path / "capacity_demand.csv")
    print(f"  -> {len(capacity_demand)} rows")
    
    print("Generating constraints.csv...")
    constraints = generate_constraints(rng, start_date)
    constraints.write_csv(out_path / "constraints.csv")
    print(f"  -> {len(constraints)} rows")
    
    print("Generating translation_factors.csv...")
    translation = generate_translation_factors(rng)
    translation.write_csv(out_path / "translation_factors.csv")
    print(f"  -> {len(translation)} rows")
    
    print("Generating item_master.csv...")
    item_master = generate_item_master(rng)
    item_master.write_csv(out_path / "item_master.csv")
    print(f"  -> {len(item_master)} rows")
    
    print("Generating lifecycle.csv...")
    lifecycle = generate_lifecycle(rng, item_master, start_date)
    lifecycle.write_csv(out_path / "lifecycle.csv")
    print(f"  -> {len(lifecycle)} rows")
    
    print("Generating requirements.csv...")
    requirements = generate_requirements(rng, item_master, capacity_demand, translation)
    requirements.write_csv(out_path / "requirements.csv")
    print(f"  -> {len(requirements)} rows")
    
    print("Generating policies.csv...")
    policies = generate_policies(rng)
    policies.write_csv(out_path / "policies.csv")
    print(f"  -> {len(policies)} rows")
    
    print("Generating pbc.csv...")
    pbc = generate_pbc(rng, start_date)
    pbc.write_csv(out_path / "pbc.csv")
    print(f"  -> {len(pbc)} rows")
    
    print("Generating virtual_pricing.csv...")
    virtual_pricing = generate_virtual_pricing(rng, item_master)
    virtual_pricing.write_csv(out_path / "virtual_pricing.csv")
    print(f"  -> {len(virtual_pricing)} rows")
    
    print()
    print("OK - Data generation complete!")
    print(f"  Files written to: {out_path.absolute()}")


if __name__ == "__main__":
    main()
