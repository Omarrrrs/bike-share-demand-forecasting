"""Re-download the raw data from the UCI Machine Learning Repository and verify it.

The three raw files are already committed in data/raw/ (CC BY 4.0, see data/README.md), so this script
is only needed if they are deleted or fail the checksum check in run_all.py.

Usage: python scripts/download_data.py [--force]

Source: Fanaee-T, H. (2013) Bike Sharing [Dataset]. UCI Machine Learning Repository.
https://doi.org/10.24432/C5W894 (CC BY 4.0).
"""
import argparse
import hashlib
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip"
ZIP_SHA256 = "b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401"
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
FILES = ("day.csv", "hour.csv", "Readme.txt")


def expected_file_hashes() -> dict:
    out = {}
    for line in (RAW_DIR / "SHA256SUMS.txt").read_text().splitlines():
        if line.strip():
            digest, name = line.split()
            out[name] = digest
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true", help="overwrite existing files")
    args = ap.parse_args()
    if all((RAW_DIR / f).exists() for f in FILES) and not args.force:
        print("Raw files already present in data/raw/; use --force to download again.")
        return

    print(f"Downloading {URL} (the UCI server can be slow) ...")
    with urllib.request.urlopen(URL, timeout=300) as resp:
        payload = resp.read()
    digest = hashlib.sha256(payload).hexdigest()
    if digest != ZIP_SHA256:
        sys.exit(f"Checksum mismatch for the zip: expected {ZIP_SHA256}, got {digest}. Not extracting.")

    expected = expected_file_hashes()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(payload)) as zf:
        for name in FILES:
            data = zf.read(name)
            if hashlib.sha256(data).hexdigest() != expected[name]:
                sys.exit(f"Checksum mismatch for {name}; not written.")
            (RAW_DIR / name).write_bytes(data)
            print(f"  wrote data/raw/{name} ({len(data):,} bytes, checksum ok)")


if __name__ == "__main__":
    main()
