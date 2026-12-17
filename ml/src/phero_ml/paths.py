"""Where the scripts find their settings and put the data."""

from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CONFIGS = REPO / "ml" / "configs"
REPORTS = REPO / "ml" / "reports"
RAW = REPO / "data" / "raw"
PROCESSED = REPO / "data" / "processed"
