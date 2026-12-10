"""Project-wide constants: paths, coding schemes, unit conversions and analysis settings.

Every path is relative to the repository root so the pipeline runs on any machine.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
SAMPLE_DIR = ROOT / "data" / "sample"
RESULTS_DIR = ROOT / "results"
VISUALS_DIR = ROOT / "visuals"
DASHBOARD_DIR = ROOT / "dashboards"

RAW_FILES = {"day": RAW_DIR / "day.csv", "hour": RAW_DIR / "hour.csv", "readme": RAW_DIR / "Readme.txt"}
CHECKSUM_FILE = RAW_DIR / "SHA256SUMS.txt"

# Coverage of the source data
START_DATE = pd.Timestamp("2011-01-01")
END_DATE = pd.Timestamp("2012-12-31")
EXPECTED_DAYS = 731
EXPECTED_HOURLY_ROWS = 17_379           # rows actually present in hour.csv (Readme.txt)
FULL_HOURLY_GRID = EXPECTED_DAYS * 24   # 17,544 possible date-hours

# De-normalisation (UCI dataset page formulas; chosen over the Readme.txt formulas
# because they recover whole-number readings, see docs/data_dictionary.md).
#   temp  = (t - t_min) / (t_max - t_min), t_min = -8,  t_max = 39  ->  t = 47 * temp - 8
#   atemp = (t - t_min) / (t_max - t_min), t_min = -16, t_max = 50  ->  t = 66 * atemp - 16
#   hum   = humidity / 100
#   windspeed = wind / 67
TEMP_SCALE, TEMP_OFFSET = 47.0, -8.0
ATEMP_SCALE, ATEMP_OFFSET = 66.0, -16.0
HUM_SCALE = 100.0
WIND_SCALE = 67.0
# Readme.txt alternative (documented, not used): temp * 41, atemp * 50
README_TEMP_SCALE, README_ATEMP_SCALE = 41.0, 50.0

# Code tables. Season coding verified against the calendar (season 1 = 21 Dec - 20 Mar).
SEASON_NAMES = {1: "Winter", 2: "Spring", 3: "Summer", 4: "Fall"}
WEATHER_NAMES = {
    1: "Clear / partly cloudy",
    2: "Mist / cloudy",
    3: "Light rain or snow",
    4: "Heavy rain, snow or fog",
}
# Source weekday coding: 0 = Sunday ... 6 = Saturday (2011-01-01 was a Saturday and is coded 6).
WEEKDAY_NAMES = {0: "Sun", 1: "Mon", 2: "Tue", 3: "Wed", 4: "Thu", 5: "Fri", 6: "Sat"}
DOW_ORDER = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

# Anomaly screening: robust z-score of residuals from a calendar + weather screening regression
ANOMALY_Z = 5.0

# Forecast backtest design (rolling origin, expanding window)
FIRST_ORIGIN = pd.Timestamp("2011-12-31")   # last day of training for the first forecast
ORIGIN_STEP_DAYS = 7
HORIZON = 28
SELECTION_END = pd.Timestamp("2012-06-30")  # selection: horizons ending by this date; hold-out: origins from it
SEASONAL_PERIOD = 7
INTERVAL_LEVELS = (0.80, 0.95)

# Peak-window rule for rebalancing: an hour is "peak" when its average share of daily
# rentals is at least PEAK_MULTIPLIER times a flat 1/24 share.
PEAK_MULTIPLIER = 1.5

# Chart palette (colour-blind-safe)
NAVY, TEAL, ORANGE, GREY, LIGHT = "#1f3a5f", "#2a9d8f", "#e76f51", "#8d99ae", "#d9e2ec"
USER_COLOURS = {"registered": NAVY, "casual": ORANGE, "cnt": TEAL}
SOURCE_NOTE = ("Source: Fanaee-T (2013), UCI Bike Sharing dataset (CC BY 4.0), "
               "derived from Capital Bikeshare trip history, Washington D.C., 2011-2012.")
