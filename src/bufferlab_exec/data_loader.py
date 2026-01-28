"""
Data loader module for BufferLab Exec.

Loads and manages synthetic data from CSV files.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import polars as pl


@dataclass
class LoaderErrors:
    """Container for data loading errors."""
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    
    def add_error(self, msg: str) -> None:
        self.errors.append(msg)
    
    def add_warning(self, msg: str) -> None:
        self.warnings.append(msg)
    
    def get_user_messages(self) -> List[str]:
        """Get formatted messages for display."""
        return self.errors + self.warnings
    
    @property
    def has_errors(self) -> bool:
        return len(self.errors) > 0


class DataLoader:
    """Loads and manages synthetic data from CSV files."""
    
    REQUIRED_FILES = [
        "capacity_demand.csv",
        "constraints.csv",
        "translation_factors.csv",
        "item_master.csv",
        "lifecycle.csv",
        "requirements.csv",
        "policies.csv",
        "pbc.csv",
        "virtual_pricing.csv",
    ]
    
    def __init__(self, data_path: Path):
        self.data_path = Path(data_path)
        self.tables: Dict[str, pl.DataFrame] = {}
        self.table_stats: Dict[str, dict] = {}
        self.errors = LoaderErrors()
        self._loaded = False
    
    def load_all_tables(self) -> bool:
        """Load all CSV files into memory."""
        if not self.data_path.exists():
            self.errors.add_error(f"Data directory not found: {self.data_path}")
            return False
        
        for filename in self.REQUIRED_FILES:
            filepath = self.data_path / filename
            table_name = filename.replace(".csv", "")
            
            if not filepath.exists():
                self.errors.add_warning(f"File not found: {filename}")
                continue
            
            try:
                df = pl.read_csv(filepath, try_parse_dates=True)
                self.tables[table_name] = df
                self.table_stats[table_name] = {
                    "row_count": len(df),
                    "columns": df.columns,
                }
            except Exception as e:
                self.errors.add_error(f"Error loading {filename}: {str(e)}")
        
        self._loaded = True
        return not self.errors.has_errors
    
    def get_table(self, name: str) -> Optional[pl.DataFrame]:
        """Get a loaded table by name."""
        return self.tables.get(name)
    
    def is_loaded(self, name: str) -> bool:
        """Check if a table is loaded."""
        return name in self.tables
    
    @property
    def loaded_tables(self) -> Dict[str, bool]:
        """Get dict of table names to loaded status."""
        return {name.replace(".csv", ""): name.replace(".csv", "") in self.tables 
                for name in self.REQUIRED_FILES}
    
    def get_regions(self) -> List[str]:
        """Get list of available regions."""
        if "capacity_demand" not in self.tables:
            return []
        return sorted(self.tables["capacity_demand"]["region"].unique().to_list())
    
    def get_scenarios(self) -> List[str]:
        """Get list of available scenarios."""
        if "constraints" not in self.tables:
            return []
        return sorted(self.tables["constraints"]["scenario_id"].unique().to_list())
    
    def get_policies(self) -> List[str]:
        """Get list of available policies."""
        if "policies" not in self.tables:
            return []
        return sorted(self.tables["policies"]["policy_id"].unique().to_list())
    
    def get_categories(self) -> List[str]:
        """Get list of item categories."""
        if "item_master" not in self.tables:
            return []
        return sorted(self.tables["item_master"]["category"].unique().to_list())
    
    def get_time_buckets(self, bucket_type: str = "month") -> List[str]:
        """Get list of time bucket dates."""
        if "capacity_demand" not in self.tables:
            return []
        df = self.tables["capacity_demand"].filter(pl.col("bucket_type") == bucket_type)
        dates = df["bucket_start_date"].unique().sort().to_list()
        return [str(d) for d in dates]


# Global loader instance
_loader: Optional[DataLoader] = None


def get_loader() -> Optional[DataLoader]:
    """Get the current data loader."""
    return _loader


def set_loader(loader: DataLoader) -> None:
    """Set the data loader."""
    global _loader
    _loader = loader


def reset_loader() -> None:
    """Reset the data loader."""
    global _loader
    _loader = None
