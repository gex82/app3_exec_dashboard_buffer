"""
Data contract validation for BufferLab Exec.

Validates that loaded data matches expected schema.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Set

import polars as pl

from .data_loader import DataLoader


@dataclass
class ContractError:
    """A single contract validation error."""
    table: str
    error_type: str
    message: str


@dataclass
class ContractResult:
    """Result of contract validation."""
    errors: List[ContractError] = field(default_factory=list)
    warnings: List[ContractError] = field(default_factory=list)
    validated_tables: Set[str] = field(default_factory=set)
    
    @property
    def passed(self) -> bool:
        return len(self.errors) == 0
    
    def add_error(self, table: str, error_type: str, message: str) -> None:
        self.errors.append(ContractError(table, error_type, message))
    
    def add_warning(self, table: str, error_type: str, message: str) -> None:
        self.warnings.append(ContractError(table, error_type, message))


# Schema definitions: table -> required columns
SCHEMA = {
    "capacity_demand": {
        "required": ["region", "bucket_type", "bucket_start_date", 
                     "committed_units", "expected_units", "upside_units"],
    },
    "constraints": {
        "required": ["scenario_id", "region", "bucket_type", "bucket_start_date",
                     "power_mw_delta_pct", "supply_delta_pct", "demand_delta_pct"],
    },
    "translation_factors": {
        "required": [
            "region",
            "capacity_unit_name",
            "cap_per_rack",
            "mw_per_rack",
            "mor_per_rack",
            "callan_per_rack",
            "fen_per_rack",
        ],
    },
    "item_master": {
        "required": [
            "item_id",
            "category",
            "subcategory",
            "unit_cost_usd",
            "lead_time_weeks",
            "fungibility_score",
            "constrained_flag",
            "square_set_critical",
            "salvage_rate",
            "qty_per_rack",
            "shared_component",
        ],
    },
    "lifecycle": {
        "required": ["item_id", "transition_start_date", "lscd_date"],
    },
    "requirements": {
        "required": ["region", "bucket_type", "bucket_start_date", "item_id",
                     "required_qty_committed", "required_qty_upside"],
    },
    "policies": {
        "required": ["policy_id", "segment", "virtual_qty_factor", "physical_qty_factor",
                     "commit_gate_weeks", "pbc_threshold", "exposure_cap_usd"],
    },
    "pbc": {
        "required": ["region", "bucket_type", "bucket_start_date", 
                     "pbc_committed", "pbc_upside"],
    },
    "virtual_pricing": {
        "required": ["item_id", "option_premium_pct", "reservation_fee_usd_per_unit"],
    },
}


def validate_data_contract(loader: DataLoader) -> ContractResult:
    """Validate all loaded data against the contract schema."""
    result = ContractResult()
    
    for table_name, schema in SCHEMA.items():
        df = loader.get_table(table_name)
        
        if df is None:
            result.add_error(table_name, "missing_table", f"Table '{table_name}' not loaded")
            continue
        
        # Check required columns
        required = set(schema["required"])
        actual = set(df.columns)
        missing = required - actual
        
        if missing:
            result.add_error(
                table_name, "missing_columns",
                f"Missing columns: {', '.join(sorted(missing))}"
            )
            continue
        
        # Check for empty table
        if len(df) == 0:
            result.add_warning(table_name, "empty_table", "Table is empty")
        
        result.validated_tables.add(table_name)
    
    return result
