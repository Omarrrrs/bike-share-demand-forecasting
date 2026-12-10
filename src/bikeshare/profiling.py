"""Phase 3: profile the raw files and record every data-quality check with its evidence.

Nothing is modified here. Outputs (results/dq_*.csv) feed docs/data_quality_report.md and the
cleaning plan in docs/cleaning_log.md.
"""
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from pandas.tseries.holiday import USFederalHolidayCalendar
from statsmodels.tsa.seasonal import STL

from . import config
from .plotting import finish, plt


def column_profile(df: pd.DataFrame, table: str) -> pd.DataFrame:
    rows = []
    for col in df.columns:
        s = df[col]
        numeric = pd.api.types.is_numeric_dtype(s)
        rows.append({
            "table": table,
            "column": col,
            "dtype": str(s.dtype),
            "n_rows": len(s),
            "n_missing": int(s.isna().sum()),
            "n_unique": int(s.nunique()),
            "min": s.min(),
            "max": s.max(),
            "mean": round(float(s.mean()), 4) if numeric else np.nan,
            "example": s.iloc[len(s) // 2],
        })
    return pd.DataFrame(rows)


def missing_hours(hour: pd.DataFrame) -> pd.DataFrame:
    """Date-hours absent from hour.csv relative to the full 731 x 24 grid."""
    grid = pd.MultiIndex.from_product(
        [pd.date_range(config.START_DATE, config.END_DATE, freq="D"), range(24)], names=["date", "hr"])
    present = pd.MultiIndex.from_arrays([hour["dteday"], hour["hr"]], names=["date", "hr"])
    return grid.difference(present).to_frame(index=False)


def denormalisation_test(hour: pd.DataFrame) -> pd.DataFrame:
    """Which documented formula turns the normalised values back into whole-number readings?

    Weather sources usually report whole degrees, whole km/h and whole percentages. If a formula
    is right, rescaled values should sit on whole numbers (temp is rounded to 0.02 in the file, so
    the test is uninformative for temp and the atemp/temp comparison below is used instead).
    """
    candidates = [
        ("temp", "UCI page: 47*x - 8", hour["temp"] * config.TEMP_SCALE + config.TEMP_OFFSET),
        ("temp", "Readme.txt: 41*x", hour["temp"] * config.README_TEMP_SCALE),
        ("atemp", "UCI page: 66*x - 16", hour["atemp"] * config.ATEMP_SCALE + config.ATEMP_OFFSET),
        ("atemp", "Readme.txt: 50*x", hour["atemp"] * config.README_ATEMP_SCALE),
        ("hum", "both: 100*x", hour["hum"] * config.HUM_SCALE),
        ("windspeed", "both: 67*x", hour["windspeed"] * config.WIND_SCALE),
    ]
    rows = []
    for var, formula, v in candidates:
        whole = (np.abs(v - np.round(v)) < 0.05).mean()
        rows.append({"variable": var, "formula": formula, "share_within_0.05_of_whole_number": round(whole, 4),
                     "min": round(v.min(), 2), "max": round(v.max(), 2), "distinct_values": v.round(4).nunique()})
    return pd.DataFrame(rows)


def apparent_vs_air_temperature(hour: pd.DataFrame) -> pd.DataFrame:
    """In mild, calm conditions 'feels-like' temperature should be close to air temperature.

    Compare atemp - temp under each pair of formulas for hours with apparent temperature
    12-22 C (UCI scale) and wind <= 10 units.
    """
    a_uci = hour["atemp"] * config.ATEMP_SCALE + config.ATEMP_OFFSET
    mild = a_uci.between(12, 22) & (hour["windspeed"] * config.WIND_SCALE <= 10)
    pairs = {
        "UCI page formulas": (hour["temp"] * config.TEMP_SCALE + config.TEMP_OFFSET, a_uci),
        "Readme.txt formulas": (hour["temp"] * config.README_TEMP_SCALE, hour["atemp"] * config.README_ATEMP_SCALE),
    }
    rows = []
    for name, (t, a) in pairs.items():
        diff = (a - t)[mild]
        rows.append({"formula_pair": name, "n_mild_calm_hours": int(mild.sum()),
                     "median_atemp_minus_temp_C": round(diff.median(), 2),
                     "mean_atemp_minus_temp_C": round(diff.mean(), 2)})
    return pd.DataFrame(rows)


def stl_screen(day: pd.DataFrame) -> pd.DataFrame:
    """Why a pure time-series screen is not used: count STL-residual outliers at several thresholds.

    Weather makes daily rentals heavy-tailed around the trend and weekly cycle, so an STL screen
    flags a large share of ordinary rainy days. The comparison is kept as evidence for the choice.
    """
    s = day.set_index("dteday")["cnt"].astype(float).asfreq("D")
    resid = STL(s, period=config.SEASONAL_PERIOD, robust=True).fit().resid
    z = (resid - np.median(resid)) / (1.4826 * np.median(np.abs(resid - np.median(resid))))
    return pd.DataFrame([{"method": "STL residual (trend + weekly), robust z", "threshold": t,
                          "days_flagged": int((z.abs() > t).sum())} for t in (3.5, config.ANOMALY_Z)])


def anomaly_days(day: pd.DataFrame, n_missing_by_day: pd.Series, hour: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Flag days that calendar and weather together cannot explain.

    A screening regression of log daily rentals on year, month, day type, temperature (quadratic),
    humidity, wind and weather situation is fitted to all 731 days; residuals are scored with a
    robust z (median, 1.4826 x MAD). |z| > ANOMALY_Z marks a day for investigation. Flagged days are
    kept in the data; the main weather-sensitivity model excludes them and a sensitivity run keeps them.
    """
    d = day.rename(columns={"dteday": "date"}).copy()
    d["tc"] = d["temp"] * config.TEMP_SCALE + config.TEMP_OFFSET - 20
    d["hum_pct"] = (d["hum"] * config.HUM_SCALE).replace(0, np.nan).interpolate()
    d["wind"] = d["windspeed"] * config.WIND_SCALE
    d["day_type"] = np.select([d["holiday"] == 1, d["workingday"] == 1], ["Holiday", "Working day"], "Weekend")
    fit = smf.ols("np.log(cnt) ~ C(yr) + C(mnth) + C(day_type) + tc + I(tc**2) + hum_pct + wind + C(weathersit)",
                  data=d).fit()
    resid = fit.resid
    z = (resid - np.median(resid)) / (1.4826 * np.median(np.abs(resid - np.median(resid))))
    out = pd.DataFrame({"date": d["date"], "cnt": d["cnt"], "expected_from_screening_model": np.exp(fit.fittedvalues).round(0),
                        "log_residual": resid.round(3), "robust_z": z.round(2), "holiday": d["holiday"],
                        "workingday": d["workingday"], "weathersit": d["weathersit"]})
    out["absent_hours_in_hour_csv"] = out["date"].map(n_missing_by_day).fillna(0).astype(int)
    wet = hour.assign(wet=hour["weathersit"] >= 3).groupby("dteday")["wet"].sum()
    out["hours_rain_or_snow"] = out["date"].map(wet).fillna(0).astype(int)
    daytime = hour[hour["hr"].between(7, 20)].assign(wet=lambda x: x["weathersit"] >= 3).groupby("dteday")["wet"].sum()
    out["daytime_hours_rain_or_snow_07_20"] = out["date"].map(daytime).fillna(0).astype(int)
    flagged = out.loc[out["robust_z"].abs() > config.ANOMALY_Z].sort_values("robust_z").reset_index(drop=True)
    screen = pd.concat([stl_screen(day), pd.DataFrame([
        {"method": "Calendar + weather regression residual, robust z", "threshold": t,
         "days_flagged": int((z.abs() > t).sum())} for t in (3.5, config.ANOMALY_Z)])], ignore_index=True)
    return flagged, screen


def run_checks(day: pd.DataFrame, hour: pd.DataFrame, miss: pd.DataFrame) -> pd.DataFrame:
    checks = []

    def add(check, table, value, passed, detail=""):
        checks.append({"check": check, "table": table, "result": value, "passed": bool(passed), "detail": detail})

    add("Row count", "day", len(day), len(day) == config.EXPECTED_DAYS, "Readme.txt states 731 days")
    add("Row count", "hour", len(hour), len(hour) == config.EXPECTED_HOURLY_ROWS, "Readme.txt states 17,379 hours")
    add("Date range", "day", f"{day.dteday.min().date()} to {day.dteday.max().date()}",
        day.dteday.min() == config.START_DATE and day.dteday.max() == config.END_DATE)
    add("Missing cells (NaN)", "day", int(day.isna().sum().sum()), day.isna().sum().sum() == 0)
    add("Missing cells (NaN)", "hour", int(hour.isna().sum().sum()), hour.isna().sum().sum() == 0)
    add("Duplicate keys (dteday)", "day", int(day.dteday.duplicated().sum()), not day.dteday.duplicated().any())
    add("Duplicate keys (dteday, hr)", "hour", int(hour.duplicated(["dteday", "hr"]).sum()),
        not hour.duplicated(["dteday", "hr"]).any())
    add("instant is a 1..n row index", "both",
        bool((day.instant.values == np.arange(1, len(day) + 1)).all()
             and (hour.instant.values == np.arange(1, len(hour) + 1)).all()), True)
    for name, df in (("day", day), ("hour", hour)):
        bad = int((df.cnt != df.casual + df.registered).sum())
        add("cnt == casual + registered (violations)", name, bad, bad == 0)
        neg = int((df[["casual", "registered", "cnt"]] < 0).sum().sum())
        add("Negative counts", name, neg, neg == 0)
        out_of_range = int(((df[["temp", "atemp", "hum", "windspeed"]] < 0) |
                            (df[["temp", "atemp", "hum", "windspeed"]] > 1)).sum().sum())
        add("Normalised weather outside [0, 1]", name, out_of_range, out_of_range == 0)
        bad_year = int(((df.dteday.dt.year - 2011) != df.yr).sum() + (df.dteday.dt.month != df.mnth).sum())
        add("yr / mnth consistent with date (violations)", name, bad_year, bad_year == 0)

    hsum = hour.groupby("dteday")[["cnt", "casual", "registered"]].sum()
    dd = day.set_index("dteday")[["cnt", "casual", "registered"]]
    bad = int((hsum.reindex(dd.index).fillna(-1) != dd).any(axis=1).sum())
    add("Daily totals == sum of hourly rows (days that differ)", "day vs hour", bad, bad == 0,
        "cnt, casual and registered compared for all 731 days")

    hw = hour.groupby("dteday")[["temp", "atemp", "hum", "windspeed"]].mean()
    max_diff = float((hw.reindex(dd.index) - day.set_index("dteday")[["temp", "atemp", "hum", "windspeed"]])
                     .abs().max().max())
    add("Daily weather == mean of hourly weather (max abs diff, normalised)", "day vs hour",
        f"{max_diff:.1e}", max_diff < 1e-5, "Daily weather values are averages of hourly values")
    ws_mean = hour.groupby("dteday")["weathersit"].mean().round()
    share = float((ws_mean.reindex(dd.index) == day.set_index("dteday")["weathersit"]).mean())
    add("Daily weathersit == rounded mean of hourly weathersit (share of days)", "day vs hour",
        round(share, 4), share > 0.99, "Derivation not documented; inferred from the data")

    py_weekday = (day.dteday.dt.dayofweek + 1) % 7   # pandas Monday=0 -> source Sunday=0
    bad = int((py_weekday != day.weekday).sum())
    add("weekday coding is 0 = Sunday (violations)", "day", bad, bad == 0, "2011-01-01 (a Saturday) is coded 6")
    rule = ((~day.weekday.isin([0, 6])) & (day.holiday == 0)).astype(int)
    bad = int((rule != day.workingday).sum())
    add("workingday == weekday and not holiday (violations)", "day", bad, bad == 0)
    add("Holidays falling on a weekend", "day", int(((day.holiday == 1) & day.weekday.isin([0, 6])).sum()),
        True, "Observed holidays are flagged on the weekday they were observed")
    fed = set(USFederalHolidayCalendar().holidays(config.START_DATE, config.END_DATE))
    flagged = set(day.loc[day.holiday == 1, "dteday"])
    not_fed = sorted(d.date().isoformat() for d in flagged - fed)
    fed_missing = sorted(d.date().isoformat() for d in fed - flagged)
    add("Holiday flags vs US federal holiday calendar (pandas)", "day",
        f"{len(flagged)} flagged; {len(not_fed)} not federal; {len(fed_missing)} federal not flagged", True,
        f"Flagged but not federal: {', '.join(not_fed) or 'none'}; federal but not flagged: "
        f"{', '.join(fed_missing) or 'none'}")
    m = hour.merge(day[["dteday", "season", "holiday", "weekday", "workingday"]], on="dteday", suffixes=("", "_d"))
    bad = int(sum((m[c] != m[c + "_d"]).sum() for c in ["season", "holiday", "weekday", "workingday"]))
    add("Hourly calendar fields match daily file (violations)", "hour", bad, bad == 0)

    first_day = day.groupby((day.season != day.season.shift()).cumsum()).agg(
        season=("season", "first"), start=("dteday", "first"))
    starts = "; ".join(f"{config.SEASON_NAMES[r.season]} from {r.start.date()}" for r in first_day.itertuples())
    winter_months = sorted(day.loc[day.season == 1, "mnth"].unique().tolist())
    add("Season coding: months in season 1", "day", str(winter_months), set(winter_months) == {1, 2, 3, 12},
        "Season 1 = winter (UCI page); Readme.txt says 1 = spring. Season changes: " + starts)

    add("Absent date-hours in hour.csv", "hour", len(miss), True,
        f"{config.FULL_HOURLY_GRID} possible; {miss['date'].nunique()} days affected")
    add("Absent date-hours falling between 02:00 and 05:59", "hour", int(miss["hr"].between(2, 5).sum()), True,
        "The lowest-demand hours of the day")
    add("Absent date-hours by year", "hour",
        "; ".join(f"{y}: {n}" for y, n in miss.groupby(miss["date"].dt.year).size().items()), True)
    add("Hours with 0 rentals among rows present", "hour", int((hour["cnt"] == 0).sum()), True,
        f"Minimum hourly cnt is {int(hour['cnt'].min())}; {int((hour['cnt'] <= 3).sum())} present hours have 1-3 "
        "rentals. Zero-rental hours appear to be omitted rather than recorded as 0 (inference)")
    add("Humidity recorded as 0 %", "hour", int((hour.hum == 0).sum()), True,
        "All on " + ", ".join(sorted(hour.loc[hour.hum == 0, "dteday"].dt.date.astype(str).unique())))
    add("Humidity recorded as 0 %", "day", int((day.hum == 0).sum()), True, "Physically implausible daily mean")
    add("Wind speed recorded as 0", "hour", int((hour.windspeed == 0).sum()), True,
        "Calm or a missing-value code: cannot be distinguished")
    t_c = hour.temp * config.TEMP_SCALE + config.TEMP_OFFSET
    gap = (hour.atemp * config.ATEMP_SCALE + config.ATEMP_OFFSET) - t_c
    low = hour.loc[(t_c > 15) & (gap < -5)]
    add("Apparent temp > 5 C below air temp while air temp > 15 C (hours)", "hour", len(low), True,
        "Not physically plausible (no wind chill when warm): "
        + "; ".join(f"{d.date()}: {n} h" for d, n in low.groupby("dteday").size().items()))
    high = hour.loc[gap > 10]
    add("Apparent temp > 10 C above air temp (hours)", "hour", len(high), True,
        "Hot, humid hours; plausible heat-index effect: "
        + "; ".join(f"{d.date()}: {n} h" for d, n in high.groupby("dteday").size().items()))
    add("weathersit = 4 (heavy rain/snow)", "hour", int((hour.weathersit == 4).sum()), True,
        f"day file: {int((day.weathersit == 4).sum())} days")
    return pd.DataFrame(checks)


def chart_missing_hours(miss: pd.DataFrame, path):
    by_hr = miss["hr"].value_counts().reindex(range(24), fill_value=0)
    fig, ax = plt.subplots(figsize=(10, 5.0))
    ax.bar(by_hr.index, by_hr.values, color=config.NAVY, width=0.75)
    night = int(by_hr.loc[2:5].sum())
    ax.set_title(f"{night} of the {len(miss)} absent hours fall between 02:00 and 05:59, "
                 "when rentals are lowest")
    ax.set_xlabel("Hour of day (start of hour)")
    ax.set_ylabel("Absent date-hours in hour.csv (count)")
    ax.set_xticks(range(24))
    ax.set_ylim(0, by_hr.max() * 1.15)
    finish(fig, path, extra_note="Absent = date-hour missing from hour.csv out of 731 days x 24 hours. "
                                 "Daily totals in day.csv equal the sum of the hours present.")


def chart_anomalies(day: pd.DataFrame, anomalies: pd.DataFrame, path):
    d = day.set_index("dteday")["cnt"]
    a = anomalies.set_index("date")
    a.index = pd.to_datetime(a.index)
    fig, ax = plt.subplots()
    ax.plot(d.index, d.values, color=config.GREY, lw=0.8, label="Daily rentals")
    low, high = a[a["robust_z"] < 0], a[a["robust_z"] > 0]
    ax.scatter(low.index, low["cnt"], color=config.ORANGE, s=34, zorder=3, label="Far below calendar + weather expectation")
    ax.scatter(high.index, high["cnt"], color=config.NAVY, s=34, zorder=3, label="Far above calendar + weather expectation")
    worst = a["robust_z"].idxmin()
    ax.annotate(f"{worst.date()}: {int(a.loc[worst, 'cnt'])} rentals", xy=(worst, a.loc[worst, "cnt"]),
                xytext=(-170, 25), textcoords="offset points", fontsize=8.5,
                arrowprops={"arrowstyle": "->", "color": "#52606d"})
    n_dec = int((a.index.month == 12).sum())
    ax.set_title(f"{len(a)} of 731 days are not explained by calendar and weather; {n_dec} of them fall in December")
    ax.set_ylabel("Rentals per day")
    ax.set_xlabel("Date")
    ax.set_ylim(0, None)
    ax.legend(loc="upper left", fontsize=8.5)
    finish(fig, path, extra_note=f"Flag: |robust z| > {config.ANOMALY_Z} for the residual of a log-linear screening "
                                 "regression (year, month, day type, temperature, humidity, wind, weather situation).")


def run(day: pd.DataFrame, hour: pd.DataFrame) -> dict:
    miss = missing_hours(hour)
    n_by_day = miss.groupby("date").size()
    miss_days = (n_by_day.rename("absent_hours").to_frame()
                 .join(day.set_index("dteday")[["cnt", "workingday", "weathersit"]])
                 .sort_values("absent_hours", ascending=False).reset_index())
    checks = run_checks(day, hour, miss)
    profile = pd.concat([column_profile(day, "day"), column_profile(hour, "hour")], ignore_index=True)
    anomalies, screen = anomaly_days(day, n_by_day, hour)

    out = config.RESULTS_DIR
    checks.to_csv(out / "dq_checks.csv", index=False)
    profile.to_csv(out / "dq_column_profile.csv", index=False)
    miss.to_csv(out / "dq_missing_hours.csv", index=False, date_format="%Y-%m-%d")
    miss_days.to_csv(out / "dq_missing_hours_by_day.csv", index=False, date_format="%Y-%m-%d")
    denormalisation_test(hour).to_csv(out / "dq_denormalisation_test.csv", index=False)
    apparent_vs_air_temperature(hour).to_csv(out / "dq_apparent_vs_air_temperature.csv", index=False)
    anomalies.to_csv(out / "dq_anomaly_days.csv", index=False, date_format="%Y-%m-%d")
    screen.to_csv(out / "dq_anomaly_screen_comparison.csv", index=False)
    chart_anomalies(day, anomalies, config.VISUALS_DIR / "dq_anomaly_days.png")
    chart_missing_hours(miss, config.VISUALS_DIR / "dq_absent_hours_by_hour.png")
    return {"checks": checks, "missing": miss, "anomalies": anomalies}
