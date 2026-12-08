"""Paths and configuration loading."""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"
CLEAN = DATA / "clean"
REPORTS = ROOT / "reports"


def load_config(name: str = "slice_weather") -> dict:
    with open(ROOT / "configs" / f"{name}.yaml") as f:
        return yaml.safe_load(f)


def unix_s(s):
    """Unix seconds from any datetime-like Series, independent of its storage unit (ns/us/s)."""
    import pandas as pd
    s = pd.to_datetime(s, utc=True)
    return (s - pd.Timestamp("1970-01-01", tz="UTC")) / pd.Timedelta(seconds=1)
