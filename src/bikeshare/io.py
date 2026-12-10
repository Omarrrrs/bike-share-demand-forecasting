"""Loading the raw files and checking their integrity."""
import hashlib

import pandas as pd

from . import config


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_checksums() -> pd.DataFrame:
    """Compare each raw file with data/raw/SHA256SUMS.txt; raise if any file differs."""
    expected = {}
    for line in config.CHECKSUM_FILE.read_text().splitlines():
        if line.strip():
            digest, name = line.split()
            expected[name] = digest
    rows = []
    for name, digest in expected.items():
        actual = sha256(config.RAW_DIR / name)
        rows.append({"file": name, "expected_sha256": digest, "actual_sha256": actual,
                     "match": actual == digest})
    out = pd.DataFrame(rows)
    if not out["match"].all():
        bad = out.loc[~out["match"], "file"].tolist()
        raise ValueError(f"Raw data checksum mismatch: {bad}. Re-download with scripts/download_data.py")
    return out


def load_raw_day() -> pd.DataFrame:
    return pd.read_csv(config.RAW_FILES["day"], parse_dates=["dteday"])


def load_raw_hour() -> pd.DataFrame:
    return pd.read_csv(config.RAW_FILES["hour"], parse_dates=["dteday"])


def write_sample(day: pd.DataFrame, hour: pd.DataFrame) -> list:
    """Small unmodified extract (first two weeks of 2012) for a quick look without loading the full files."""
    config.SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    lo, hi = pd.Timestamp("2012-01-01"), pd.Timestamp("2012-01-14")
    paths = []
    for name, df in (("day", day), ("hour", hour)):
        path = config.SAMPLE_DIR / f"{name}_sample_2012-01-01_to_2012-01-14.csv"
        df[df["dteday"].between(lo, hi)].to_csv(path, index=False, date_format="%Y-%m-%d")
        paths.append(path)
    return paths
