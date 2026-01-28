"""
Configuration module for BufferLab Exec.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml


@dataclass
class AnalysisConfig:
    """Analysis configuration settings."""
    default_scenario: str = "baseline"
    default_policy: str = "balanced"
    default_region: str = "All"
    default_bucket_type: str = "month"


@dataclass
class BufferPolicyConfig:
    """Buffer policy thresholds."""
    exposure_cap_warning_pct: float = 0.80  # Yellow at 80%
    exposure_cap_critical_pct: float = 1.00  # Red at 100%
    commit_gate_default_weeks: int = 8
    pbc_threshold_default: float = 0.80


@dataclass
class AppConfig:
    """Main application configuration."""
    data_path: Path = field(default_factory=lambda: Path("data/synth"))
    analysis: AnalysisConfig = field(default_factory=AnalysisConfig)
    buffer_policy: BufferPolicyConfig = field(default_factory=BufferPolicyConfig)
    
    @classmethod
    def from_yaml(cls, path: Path) -> "AppConfig":
        """Load configuration from YAML file."""
        if not path.exists():
            return cls()
        
        with open(path) as f:
            data = yaml.safe_load(f) or {}
        
        return cls(
            data_path=Path(data.get("data_path", "data/synth")),
            analysis=AnalysisConfig(**data.get("analysis", {})),
            buffer_policy=BufferPolicyConfig(**data.get("buffer_policy", {})),
        )


# Global config instance
_config: Optional[AppConfig] = None


def get_config() -> AppConfig:
    """Get the current configuration."""
    global _config
    if _config is None:
        _config = AppConfig()
    return _config


def set_config(config: AppConfig) -> None:
    """Set the configuration."""
    global _config
    _config = config


def load_config(path: Optional[Path] = None) -> AppConfig:
    """Load configuration from file or use defaults."""
    global _config
    if path:
        _config = AppConfig.from_yaml(path)
    else:
        _config = AppConfig()
    return _config
