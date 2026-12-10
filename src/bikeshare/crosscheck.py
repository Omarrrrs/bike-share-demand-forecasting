"""Independent re-computation of the headline numbers with different tools.

* SQL (sqlite3, in memory) on the RAW csv files read with the csv module (no pandas, no cleaning code).
* NumPy re-scoring of the saved backtest forecasts (no metrics module).
* NumPy least squares for the main regression coefficients (no statsmodels).
"""
import csv
import sqlite3

import numpy as np
import pandas as pd

from . import config


def _load_sqlite() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    for table in ("day", "hour"):
        with open(config.RAW_FILES[table], newline="") as fh:
            rows = list(csv.reader(fh))
        header, data = rows[0], rows[1:]
        con.execute(f"CREATE TABLE {table} ({', '.join(header)})")
        con.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' * len(header))})", data)
    return con


SQL_YEARLY = """
SELECT CAST(yr AS INT) + 2011 AS year, SUM(CAST(cnt AS INT)) AS cnt, SUM(CAST(casual AS INT)) AS casual
FROM day GROUP BY yr ORDER BY yr
"""

SQL_HOURLY_SHARE = """
WITH by_hour AS (
    SELECT CAST(hr AS INT) AS hr, SUM(CAST(cnt AS INT)) AS cnt
    FROM hour WHERE CAST(workingday AS INT) = :wd GROUP BY CAST(hr AS INT)
), total AS (SELECT SUM(cnt) AS cnt FROM by_hour)
SELECT b.hr, 1.0 * b.cnt / t.cnt AS share FROM by_hour b CROSS JOIN total t ORDER BY b.hr
"""


def sql_checks() -> dict:
    con = _load_sqlite()
    yr = {r[0]: (r[1], r[2]) for r in con.execute(SQL_YEARLY)}
    out = {
        "Total rentals 2011": yr[2011][0],
        "Total rentals 2012": yr[2012][0],
        "YoY growth 2012 vs 2011 (%)": 100 * (yr[2012][0] / yr[2011][0] - 1),
        "Casual share of rentals 2012 (%)": 100 * yr[2012][1] / yr[2012][0],
        "Casual share of rentals 2011-2012 (%)": 100 * (yr[2011][1] + yr[2012][1]) / (yr[2011][0] + yr[2012][0]),
    }
    for wd, name in ((1, "Working day"), (0, "Non-working day")):
        shares = con.execute(SQL_HOURLY_SHARE, {"wd": wd}).fetchall()
        threshold = config.PEAK_MULTIPLIER / 24
        out[f"{name}: share of rentals in peak hours (%)"] = 100 * sum(s for _, s in shares if s >= threshold)
        out[f"{name}: busiest-hour share (%)"] = 100 * max(s for _, s in shares)
    mismatch = con.execute("""
        SELECT COUNT(*) FROM day d LEFT JOIN (
            SELECT dteday, SUM(CAST(cnt AS INT)) AS cnt FROM hour GROUP BY dteday) h ON d.dteday = h.dteday
        WHERE h.cnt IS NULL OR h.cnt <> CAST(d.cnt AS INT)""").fetchone()[0]
    out["Days where daily total differs from hourly sum"] = mismatch
    out["Rows in hour table"] = con.execute("SELECT COUNT(*) FROM hour").fetchone()[0]
    con.close()
    return out


def numpy_rescore(chosen: str) -> dict:
    raw = np.genfromtxt(config.RESULTS_DIR / "bq3_backtest_forecasts.csv", delimiter=",", names=True,
                        dtype=None, encoding="utf-8")
    out = {}
    for window in ("holdout", "full_2012"):
        for lo, hi in ((1, 14), (15, 28)):
            m = (raw["model"] == chosen) & (raw["h"] >= lo) & (raw["h"] <= hi)
            if window == "holdout":
                m &= raw["window"] == "holdout"
            e = raw["yhat"][m] - raw["y"][m]
            out[f"{chosen} {window} days {lo}-{hi}: MAE"] = np.abs(e).mean()
            out[f"{chosen} {window} days {lo}-{hi}: WAPE (%)"] = 100 * np.abs(e).sum() / raw["y"][m].sum()
            out[f"{chosen} {window} days {lo}-{hi}: bias (%)"] = 100 * e.sum() / raw["y"][m].sum()
    return out


def numpy_benchmarks() -> dict:
    """Re-implement the backtest windows and the two benchmark forecasts from the raw CSV with NumPy only.

    Independent of forecasting.py: origins, horizons, windows and forecasts are rebuilt from scratch.
    """
    with open(config.RAW_FILES["day"], newline="") as fh:
        rows = list(csv.DictReader(fh))
    dates = np.array([np.datetime64(r["dteday"]) for r in rows])
    y = np.array([float(r["cnt"]) for r in rows])
    first = int(np.where(dates == np.datetime64(config.FIRST_ORIGIN.date()))[0][0])
    split = np.datetime64(config.SELECTION_END.date())
    out = {}
    for name in ("snaive7", "ma28"):
        abs_err, actual = {(1, 14): [], (15, 28): []}, {(1, 14): [], (15, 28): []}
        for t in range(first, len(y) - config.HORIZON, config.ORIGIN_STEP_DAYS):
            if dates[t] < split:
                continue
            hist = y[: t + 1]
            fc = np.tile(hist[-7:], 4) if name == "snaive7" else np.repeat(hist[-28:].mean(), 28)
            for (lo, hi) in abs_err:
                h = np.arange(lo, hi + 1)
                abs_err[(lo, hi)].append(np.abs(fc[h - 1] - y[t + h]))
                actual[(lo, hi)].append(y[t + h])
        for (lo, hi), e in abs_err.items():
            e, a = np.concatenate(e), np.concatenate(actual[(lo, hi)])
            out[f"{name} holdout days {lo}-{hi}: MAE"] = e.mean()
            out[f"{name} holdout days {lo}-{hi}: WAPE (%)"] = 100 * e.sum() / a.sum()
    return out


def numpy_regression() -> dict:
    """Rebuild the main total-demand regression design by hand and solve with lstsq."""
    with open(config.RAW_FILES["day"], newline="") as fh:
        rows = list(csv.DictReader(fh))
    anomalies = set(pd.read_csv(config.RESULTS_DIR / "dq_anomaly_days.csv")["date"])
    hum = np.array([float(r["hum"]) * 100 for r in rows])
    zero = np.where(hum == 0)[0]
    hum[zero] = (hum[zero - 1] + hum[zero + 1]) / 2  # single missing day: linear interpolation = neighbour mean
    X, y = [], []
    for i, r in enumerate(rows):
        if r["dteday"] in anomalies:
            continue
        tc = float(r["temp"]) * 47 - 8 - 20
        weekend = int(r["workingday"]) == 0 and int(r["holiday"]) == 0
        row = [1.0, float(r["yr"])]
        row += [float(int(r["mnth"]) == m) for m in range(2, 13)]
        row += [float(weekend), float(int(r["holiday"]))]
        row += [tc, tc ** 2, hum[i] / 10, float(r["windspeed"]) * 67 / 10]
        row += [float(int(r["weathersit"]) == 2), float(int(r["weathersit"]) == 3)]
        X.append(row)
        y.append(np.log(float(r["cnt"])))
    beta, *_ = np.linalg.lstsq(np.array(X), np.array(y), rcond=None)
    names = ["const", "yr2012"] + [f"m{m}" for m in range(2, 13)] + ["weekend", "holiday", "tc", "tc2", "hum10",
                                                                      "wind10", "ws2", "ws3"]
    b = dict(zip(names, beta))
    return {"Regression (total, main): year 2012 coefficient": b["yr2012"],
            "Regression (total, main): temperature slope at 20 C": b["tc"],
            "Regression (total, main): light rain/snow coefficient": b["ws3"],
            "Regression (total, main): n observations": len(y)}


def primary_values(chosen: str) -> dict:
    r = config.RESULTS_DIR
    yearly = pd.read_csv(r / "bq1_yearly_totals.csv").set_index("year")
    yoy = pd.read_csv(r / "bq1_yoy_growth.csv").set_index("segment")
    win = pd.read_csv(r / "bq4_peak_windows.csv")
    win = win[win["period"] == "2011-2012"].set_index("day_class")
    met = pd.read_csv(r / "bq3_backtest_metrics.csv")
    coefs = pd.read_csv(r / "bq2_coefficients.csv")
    main = coefs[(coefs["model"] == "total") & (coefs["spec"] == "main")].set_index("term")
    checks = pd.read_csv(r / "dq_checks.csv")
    out = {
        "Total rentals 2011": yearly.loc[2011, "cnt"],
        "Total rentals 2012": yearly.loc[2012, "cnt"],
        "YoY growth 2012 vs 2011 (%)": yoy.loc["total", "growth_pct"],
        "Casual share of rentals 2012 (%)": yearly.loc[2012, "casual_share_pct"],
        "Casual share of rentals 2011-2012 (%)": 100 * yearly["casual"].sum() / yearly["cnt"].sum(),
        "Days where daily total differs from hourly sum": int(checks.loc[checks["check"].str.startswith(
            "Daily totals == sum"), "result"].iloc[0]),
        "Rows in hour table": config.EXPECTED_HOURLY_ROWS,
        "Regression (total, main): year 2012 coefficient": main.loc["yr2012", "coef"],
        "Regression (total, main): temperature slope at 20 C": main.loc["tc", "coef"],
        "Regression (total, main): light rain/snow coefficient": main.loc["C(weathersit)[T.3]", "coef"],
        "Regression (total, main): n observations": main.loc["yr2012", "n"],
    }
    for cls in ("Working day", "Non-working day"):
        out[f"{cls}: share of rentals in peak hours (%)"] = win.loc[cls, "share_of_daily_rentals_in_peak_pct"]
        out[f"{cls}: busiest-hour share (%)"] = win.loc[cls, "busiest_hour_share_pct"]
    for bench in ("snaive7", "ma28"):
        for hb in ("1-14", "15-28"):
            g = met[(met["model"] == bench) & (met["window"] == "holdout") & (met["horizon"] == hb)].iloc[0]
            lo, hi = hb.split("-")
            out[f"{bench} holdout days {lo}-{hi}: MAE"] = g["MAE"]
            out[f"{bench} holdout days {lo}-{hi}: WAPE (%)"] = 100 * g["WAPE"]
    for window in ("holdout", "full_2012"):
        for hb in ("1-14", "15-28"):
            g = met[(met["model"] == chosen) & (met["window"] == window) & (met["horizon"] == hb)].iloc[0]
            lo, hi = hb.split("-")
            out[f"{chosen} {window} days {lo}-{hi}: MAE"] = g["MAE"]
            out[f"{chosen} {window} days {lo}-{hi}: WAPE (%)"] = 100 * g["WAPE"]
            out[f"{chosen} {window} days {lo}-{hi}: bias (%)"] = 100 * g["bias_pct"]
    return out


def run(chosen: str) -> pd.DataFrame:
    independent = {}
    method = {}
    for k, v in sql_checks().items():
        independent[k], method[k] = v, "SQL (sqlite3) on raw CSV"
    for k, v in numpy_rescore(chosen).items():
        independent[k], method[k] = v, "NumPy re-scoring of saved forecasts"
    for k, v in numpy_benchmarks().items():
        independent[k], method[k] = v, "NumPy re-implementation of backtest on raw CSV"
    for k, v in numpy_regression().items():
        independent[k], method[k] = v, "NumPy least squares on raw CSV"
    primary = primary_values(chosen)
    rows = []
    for k, v in primary.items():
        iv = float(independent[k])
        pv = float(v)
        # Published values are rounded (1-2 dp) in some result files; allow for that rounding.
        tol = 0.051 if ("(%)" in k and abs(pv - round(pv, 2)) < 1e-9) else 1e-3 * max(1.0, abs(pv))
        if k.endswith("coefficient") or "slope" in k:
            tol = 1e-6
        rows.append({"metric": k, "primary_value": pv, "independent_value": iv, "independent_method": method[k],
                     "abs_difference": abs(pv - iv), "tolerance": tol, "match": abs(pv - iv) <= tol})
    out = pd.DataFrame(rows)
    out.to_csv(config.RESULTS_DIR / "cross_validation.csv", index=False)
    if not out["match"].all():
        raise AssertionError("Cross-validation mismatch:\n" + out.loc[~out["match"]].to_string())
    return out
