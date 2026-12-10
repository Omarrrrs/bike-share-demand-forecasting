"""Rebuild every result, chart and the dashboard from data/raw in one command.

    python run_all.py                 # analysis pipeline (about 2 minutes)
    python run_all.py --screenshots   # ... then PNG screenshots of the dashboard (needs Google Chrome)
    python run_all.py --report        # ... then screenshots and reports/final_report.pdf (needs Google Chrome)

Steps: checksums -> sample extract -> profiling -> cleaning -> BQ1 patterns -> BQ2 weather/calendar
sensitivity -> BQ3 forecast backtest -> BQ4 rebalancing profile -> cross-tool validation -> dashboard.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from bikeshare import (cleaning, config, crosscheck, dashboard, forecasting, io, patterns,  # noqa: E402
                       profiling, rebalancing, sensitivity)


def step(name, fn, *args):
    t0 = time.time()
    print(f"-> {name} ...", flush=True)
    out = fn(*args)
    print(f"   done in {time.time() - t0:.1f}s", flush=True)
    return out


def run_script(script: str, *args: str) -> None:
    """Run a helper script with the current interpreter from the repository root; stop on failure."""
    subprocess.run([sys.executable, str(ROOT / script), *args], cwd=ROOT, check=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--screenshots", action="store_true",
                    help="also save PNG screenshots of the dashboard in visuals/ (needs Google Chrome)")
    ap.add_argument("--report", action="store_true",
                    help="also save dashboard screenshots and build reports/final_report.pdf")
    args = ap.parse_args()

    for d in (config.RESULTS_DIR, config.VISUALS_DIR, config.DASHBOARD_DIR, config.PROCESSED_DIR):
        d.mkdir(parents=True, exist_ok=True)

    step("Verify raw-data checksums", io.verify_checksums)
    day, hour = io.load_raw_day(), io.load_raw_hour()
    step("Write data/sample extract", io.write_sample, day, hour)
    prof = step("Profile raw data (Phase 3)", profiling.run, day, hour)
    clean = step("Clean and build analysis tables (Phases 4-5)", cleaning.run, day, hour, prof["missing"],
                 prof["anomalies"])
    daily, hourly = clean["daily"], clean["hourly"]
    step("BQ1 demand patterns", patterns.run, daily, hourly)
    step("BQ2 weather and calendar sensitivity", sensitivity.run, daily)
    fc = step("BQ3 forecasting backtest", forecasting.run, daily)
    step("BQ4 rebalancing profile", rebalancing.run, hourly)
    cv = step("Cross-tool validation", crosscheck.run, fc["chosen"])
    print(f"   {int(cv['match'].sum())}/{len(cv)} headline numbers reproduced independently")
    step("Interactive dashboard", dashboard.run, daily)

    if args.screenshots or args.report:
        step("Dashboard screenshots", run_script, "scripts/screenshot_dashboard.py")
    if args.report:
        step("Report PDF", run_script, "scripts/build_report_pdf.py", "reports/report.md", "reports/final_report.pdf",
             "--title", "Bike-share demand: patterns, weather sensitivity and forecasting")
    print("Pipeline complete.")


if __name__ == "__main__":
    main()
