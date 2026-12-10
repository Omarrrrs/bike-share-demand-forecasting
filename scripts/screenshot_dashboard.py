"""Save PNG screenshots of the interactive dashboard for the README and the report.

Usage: python scripts/screenshot_dashboard.py
Requires Google Chrome (macOS default path, or set the CHROME environment variable).
Writes visuals/dashboard_overview.png (header, KPI cards, trend) and visuals/dashboard_full.png.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "dashboards" / "bike_demand_dashboard.html"
CHROME_DEFAULT = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SHOTS = {"dashboard_overview.png": "1600,820", "dashboard_full.png": "1600,2980"}


def main() -> None:
    chrome = os.environ.get("CHROME", CHROME_DEFAULT)
    if not Path(chrome).exists():
        sys.exit(f"Chrome not found at {chrome}; set the CHROME environment variable.")
    if not PAGE.exists():
        sys.exit("Dashboard not found: run `python run_all.py` first.")
    with tempfile.TemporaryDirectory() as tmp:
        for name, size in SHOTS.items():
            out = ROOT / "visuals" / name
            cmd = [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                   "--hide-scrollbars", f"--user-data-dir={Path(tmp) / 'profile'}", "--virtual-time-budget=15000",
                   f"--screenshot={out}", f"--window-size={size}", PAGE.as_uri()]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if result.returncode != 0 or not out.exists():
                sys.exit(f"Chrome failed ({result.returncode}): {result.stderr[-500:]}")
            print(f"Wrote visuals/{name} ({out.stat().st_size / 1024:.0f} KB)")
        shutil.rmtree(Path(tmp) / "profile", ignore_errors=True)


if __name__ == "__main__":
    main()
