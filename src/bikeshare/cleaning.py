"""Phase 4-5: apply the cleaning plan (docs/cleaning_log.md) and build analysis-ready tables.

Raw files are never modified. Every operation is logged with rows before/after and the number of
records affected (results/cleaning_audit.csv). No rows are deleted.
"""
import numpy as np
import pandas as pd

from . import config


class Audit:
    def __init__(self):
        self.rows = []

    def log(self, step, table, operation, rows_before, rows_after, affected, note=""):
        self.rows.append({"step": step, "table": table, "operation": operation, "rows_before": rows_before,
                          "rows_after": rows_after, "records_affected": int(affected), "note": note})

    def frame(self):
        return pd.DataFrame(self.rows)


def _decode_calendar(df: pd.DataFrame) -> pd.DataFrame:
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df["season_name"] = df["season"].map(config.SEASON_NAMES)
    df["dow"] = df["weekday"].map(config.WEEKDAY_NAMES)
    df["day_type"] = np.select([df["holiday"] == 1, df["workingday"] == 1], ["Holiday", "Working day"], "Weekend")
    return df


def _denormalise(df: pd.DataFrame) -> pd.DataFrame:
    df["temp_c"] = df["temp"] * config.TEMP_SCALE + config.TEMP_OFFSET
    df["atemp_c"] = df["atemp"] * config.ATEMP_SCALE + config.ATEMP_OFFSET
    df["hum_pct"] = df["hum"] * config.HUM_SCALE
    df["wind"] = df["windspeed"] * config.WIND_SCALE
    return df


def clean_daily(day: pd.DataFrame, missing: pd.DataFrame, anomalies: pd.DataFrame, audit: Audit) -> pd.DataFrame:
    n = len(day)
    df = day.rename(columns={"dteday": "date"}).copy()
    audit.log(1, "daily", "Load day.csv; parse dteday as date", n, len(df), 0, "No rows removed")

    df = _denormalise(df)
    audit.log(2, "daily", "Convert normalised weather to physical units (UCI formulas)", n, len(df), n,
              "temp_c = 47*temp - 8; atemp_c = 66*atemp - 16; hum_pct = 100*hum; wind = 67*windspeed")

    zero_hum = df["hum_pct"] == 0
    df["flag_hum_interpolated"] = zero_hum.astype(int)
    df.loc[zero_hum, "hum_pct"] = np.nan
    df["hum_pct"] = df["hum_pct"].interpolate(method="linear")
    audit.log(3, "daily", "Humidity 0 % set to missing, then linearly interpolated from adjacent days",
              n, len(df), zero_hum.sum(), "2011-03-10; flagged in flag_hum_interpolated")

    # Wind chill cannot push "feels-like" far below air temperature on a warm day.
    suspect = (df["temp_c"] > 15) & (df["atemp_c"] < df["temp_c"] - 5)
    df["flag_atemp_suspect"] = suspect.astype(int)
    audit.log(4, "daily", "Flag apparent temperature > 5 C below air temperature on days above 15 C",
              n, len(df), suspect.sum(), "Flag only; atemp is not used in any model")

    df = _decode_calendar(df)
    audit.log(5, "daily", "Decode season (1 = winter), weekday (0 = Sunday), weather labels, day type",
              n, len(df), 0, "Labels added; codes kept")
    df["weather_label"] = df["weathersit"].map(config.WEATHER_NAMES)

    absent = missing.groupby("date").size()
    df["absent_hours"] = df["date"].map(absent).fillna(0).astype(int)
    df["flag_anomaly"] = df["date"].isin(anomalies["date"]).astype(int)
    audit.log(6, "daily", "Flag days unexplained by calendar and weather (|robust z| > 5); retained", n, len(df),
              df["flag_anomaly"].sum(), "Used for sensitivity analysis, not deleted")
    df["day_index"] = (df["date"] - config.START_DATE).dt.days

    cols = ["date", "year", "month", "season", "season_name", "weekday", "dow", "holiday", "workingday",
            "day_type", "weathersit", "weather_label", "temp_c", "atemp_c", "hum_pct", "wind",
            "casual", "registered", "cnt", "absent_hours", "flag_hum_interpolated", "flag_atemp_suspect",
            "flag_anomaly", "day_index"]
    return df[cols]


def clean_hourly(hour: pd.DataFrame, daily: pd.DataFrame, audit: Audit) -> pd.DataFrame:
    n = len(hour)
    df = hour.rename(columns={"dteday": "date"}).copy()
    audit.log(7, "hourly", "Load hour.csv; parse dteday as date", n, len(df), 0, "No rows removed")
    df = _denormalise(df)
    audit.log(8, "hourly", "Convert normalised weather to physical units (UCI formulas)", n, len(df), n)

    zero_hum = df["hum_pct"] == 0
    df["flag_hum_zero"] = zero_hum.astype(int)
    df.loc[zero_hum, "hum_pct"] = np.nan
    audit.log(9, "hourly", "Humidity 0 % set to missing (not imputed: hourly weather is not modelled)",
              n, len(df), zero_hum.sum())

    grid = pd.MultiIndex.from_product([daily["date"], range(24)], names=["date", "hr"]).to_frame(index=False)
    full = grid.merge(df, on=["date", "hr"], how="left", indicator=True)
    imputed = full["_merge"] == "left_only"
    full["flag_hour_imputed"] = imputed.astype(int)
    for c in ("casual", "registered", "cnt"):
        full[c] = full[c].fillna(0).astype(int)
    full["flag_hum_zero"] = full["flag_hum_zero"].fillna(0).astype(int)
    audit.log(10, "hourly", "Complete the 731 x 24 date-hour grid; absent hours get 0 rentals", n, len(full),
              imputed.sum(), "Consistent with day.csv totals (absent hours contribute 0); weather left missing")

    cal = daily[["date", "season", "holiday", "weekday", "workingday"]]
    full = full.drop(columns=["season", "holiday", "weekday", "workingday", "yr", "mnth", "instant", "_merge"])
    full = full.merge(cal, on="date", how="left", validate="many_to_one")
    full = _decode_calendar(full)
    full["weather_label"] = full["weathersit"].map(config.WEATHER_NAMES)
    full["datetime"] = full["date"] + pd.to_timedelta(full["hr"], unit="h")
    audit.log(11, "hourly", "Attach calendar fields from the daily table (many-to-one join)", len(full),
              len(full), 0, "Join validated many_to_one; row count unchanged")
    cols = ["datetime", "date", "hr", "year", "month", "season", "season_name", "weekday", "dow", "holiday",
            "workingday", "day_type", "weathersit", "weather_label", "temp_c", "atemp_c", "hum_pct", "wind",
            "casual", "registered", "cnt", "flag_hour_imputed", "flag_hum_zero"]
    return full[cols].sort_values("datetime").reset_index(drop=True)


def before_after(day: pd.DataFrame, hour: pd.DataFrame, daily: pd.DataFrame, hourly: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, raw, clean in (("daily", day, daily), ("hourly", hour, hourly)):
        rows.append({"table": name, "measure": "rows", "raw": len(raw), "clean": len(clean)})
        for c in ("cnt", "casual", "registered"):
            rows.append({"table": name, "measure": f"sum of {c}", "raw": int(raw[c].sum()), "clean": int(clean[c].sum())})
        rows.append({"table": name, "measure": "missing humidity values",
                     "raw": int((raw["hum"] == 0).sum()), "clean": int(clean["hum_pct"].isna().sum())})
    out = pd.DataFrame(rows)
    out["difference"] = out["clean"] - out["raw"]
    return out


def run(day: pd.DataFrame, hour: pd.DataFrame, missing: pd.DataFrame, anomalies: pd.DataFrame) -> dict:
    audit = Audit()
    daily = clean_daily(day, missing, anomalies, audit)
    hourly = clean_hourly(hour, daily, audit)
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    daily.to_csv(config.PROCESSED_DIR / "daily_clean.csv", index=False, date_format="%Y-%m-%d")
    hourly.to_csv(config.PROCESSED_DIR / "hourly_clean.csv", index=False)
    audit.frame().to_csv(config.RESULTS_DIR / "cleaning_audit.csv", index=False)
    before_after(day, hour, daily, hourly).to_csv(config.RESULTS_DIR / "cleaning_before_after.csv", index=False)
    return {"daily": daily, "hourly": hourly}
