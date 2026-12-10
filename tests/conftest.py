"""Shared fixtures. Run the pipeline first (`python run_all.py`); the tests read data/raw, data/processed
and results/."""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bikeshare import config  # noqa: E402


@pytest.fixture(scope="session")
def raw_day():
    return pd.read_csv(config.RAW_FILES["day"], parse_dates=["dteday"])


@pytest.fixture(scope="session")
def raw_hour():
    return pd.read_csv(config.RAW_FILES["hour"], parse_dates=["dteday"])


@pytest.fixture(scope="session")
def daily():
    return pd.read_csv(config.PROCESSED_DIR / "daily_clean.csv", parse_dates=["date"])


@pytest.fixture(scope="session")
def hourly():
    return pd.read_csv(config.PROCESSED_DIR / "hourly_clean.csv", parse_dates=["date", "datetime"])


@pytest.fixture(scope="session")
def results():
    def read(name, **kw):
        return pd.read_csv(config.RESULTS_DIR / name, **kw)
    return read
