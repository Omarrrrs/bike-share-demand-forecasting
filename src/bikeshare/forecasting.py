"""Business question 3: how accurately can daily demand be forecast 1-28 days ahead?

Design
------
* Rolling-origin backtest over 2012 with an expanding training window: an origin every 7 days
  from 2011-12-31; each origin forecasts the next 28 days using only data up to the origin.
* Candidate models fixed in advance: two benchmarks, three calendar-only models (deployable,
  because calendars are known in advance) and two models that use the *observed* weather of the
  target days (an upper bound: in operation only weather forecasts would be available).
* Model specifications (ETS form, SARIMA orders) are chosen by AIC on 2011 data only.
* The deployable model is selected on the first half of 2012 (forecast targets up to 30 June) and
  judged on the second half (origins from 30 June), so the reported accuracy is not tuned on itself.
"""
import itertools
import warnings

import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar
from sklearn.linear_model import LinearRegression
from statsmodels.tools.sm_exceptions import ConvergenceWarning
from statsmodels.tsa.exponential_smoothing.ets import ETSModel
from statsmodels.tsa.statespace.sarimax import SARIMAX

from . import config
from .metrics import summarise
from .plotting import finish, plt

Z80, Z95 = 1.2815515655446004, 1.959963984540054
FOURIER_K = 2

MODELS = {
    "snaive7": ("Seasonal naive (repeat last week)", "Benchmark"),
    "ma28": ("28-day moving average", "Benchmark"),
    "ets": ("ETS with weekly seasonality", "Calendar-only"),
    "sarima": ("SARIMA (log) + holiday flag", "Calendar-only"),
    "reg_cal": ("Regression: trend, annual cycle, weekday, holiday", "Calendar-only"),
    "sarimax_wx": ("SARIMA (log) + holiday + observed weather", "Observed-weather upper bound"),
    "reg_wx": ("Regression + observed weather", "Observed-weather upper bound"),
}
DEPLOYABLE = [m for m, (_, fam) in MODELS.items() if fam != "Observed-weather upper bound"]
BENCHMARKS = [m for m, (_, fam) in MODELS.items() if fam == "Benchmark"]
BUCKETS = {"1-7": (1, 7), "8-14": (8, 14), "1-14": (1, 14), "15-28": (15, 28), "1-28": (1, 28)}


# ------------------------------------------------------------------ features
def holiday_flags(dates: pd.DatetimeIndex, daily: pd.DataFrame) -> np.ndarray:
    """Holiday flag from the dataset where available; US federal calendar for future dates."""
    known = daily.set_index("date")["holiday"]
    fed = USFederalHolidayCalendar().holidays(dates.min(), dates.max())
    return np.array([known.get(d, int(d in fed)) for d in dates], dtype=float)


def calendar_matrix(dates: pd.DatetimeIndex, daily: pd.DataFrame) -> pd.DataFrame:
    X = pd.DataFrame(index=dates)
    X["trend_years"] = (dates - config.START_DATE).days / 365.25
    doy = dates.dayofyear.values
    for k in range(1, FOURIER_K + 1):
        X[f"sin{k}"] = np.sin(2 * np.pi * k * doy / 365.25)
        X[f"cos{k}"] = np.cos(2 * np.pi * k * doy / 365.25)
    for w in range(1, 7):  # Monday is the reference day
        X[f"dow{w}"] = (dates.dayofweek == w).astype(float)
    X["holiday"] = holiday_flags(dates, daily)
    return X


def weather_matrix(dates: pd.DatetimeIndex, daily: pd.DataFrame) -> pd.DataFrame:
    d = daily.set_index("date").loc[dates]
    X = pd.DataFrame(index=dates)
    X["tc"] = d["temp_c"].values - 20
    X["tc2"] = X["tc"] ** 2 / 100
    X["hum10"] = d["hum_pct"].values / 10
    X["wind10"] = d["wind"].values / 10
    X["ws2"] = (d["weathersit"] == 2).astype(float).values
    X["ws3"] = (d["weathersit"] >= 3).astype(float).values
    return X


def sarima_exog(dates, daily, weather: bool) -> pd.DataFrame:
    X = pd.DataFrame({"holiday": holiday_flags(dates, daily)}, index=dates)
    return pd.concat([X, weather_matrix(dates, daily)], axis=1) if weather else X


# ------------------------------------------------------------------ specification search (2011 only)
def select_ets(train: pd.Series) -> tuple[pd.DataFrame, dict]:
    rows = []
    for trend, damped in ((None, False), ("add", False), ("add", True)):
        res = ETSModel(train, error="add", trend=trend, damped_trend=damped, seasonal="add",
                       seasonal_periods=config.SEASONAL_PERIOD).fit(disp=False)
        rows.append({"family": "ETS", "spec": f"ETS(A,{'N' if trend is None else ('Ad' if damped else 'A')},A)",
                     "trend": trend, "damped": damped, "aic": res.aic})
    tab = pd.DataFrame(rows).sort_values("aic").reset_index(drop=True)
    best = tab.iloc[0]
    return tab, {"trend": best["trend"], "damped": bool(best["damped"])}


def select_sarima(train: pd.Series, daily: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    rows = []
    ex = sarima_exog(train.index, daily, weather=False)
    for p, q, (P, Q) in itertools.product((0, 1, 2), (0, 1, 2), ((0, 1), (1, 1))):
        res = SARIMAX(np.log(train), exog=ex, order=(p, 1, q),
                      seasonal_order=(P, 1, Q, config.SEASONAL_PERIOD)).fit(disp=False)
        rows.append({"family": "SARIMA", "spec": f"({p},1,{q})({P},1,{Q})7", "order": (p, 1, q),
                     "seasonal_order": (P, 1, Q, config.SEASONAL_PERIOD), "aic": res.aic})
    tab = pd.DataFrame(rows).sort_values("aic").reset_index(drop=True)
    best = tab.iloc[0]
    return tab, {"order": best["order"], "seasonal_order": best["seasonal_order"]}


# ------------------------------------------------------------------ forecasters
def _normal(mean, sd):
    return {"yhat": mean, "lo80": mean - Z80 * sd, "hi80": mean + Z80 * sd,
            "lo95": mean - Z95 * sd, "hi95": mean + Z95 * sd}


def f_snaive7(train, fidx, daily, spec):
    m = config.SEASONAL_PERIOD
    mean = np.tile(train.values[-m:], int(np.ceil(len(fidx) / m)))[: len(fidx)]
    resid = (train - train.shift(m)).dropna()
    sigma = np.sqrt(np.mean(resid ** 2))
    k = np.floor((np.arange(1, len(fidx) + 1) - 1) / m)
    return _normal(mean, sigma * np.sqrt(k + 1))


def f_ma28(train, fidx, daily, spec):
    mean = np.repeat(train.values[-28:].mean(), len(fidx))
    past = train.rolling(28).mean().shift(1)
    sigma = (train - past).dropna().std()
    return _normal(mean, np.repeat(sigma, len(fidx)))


def f_ets(train, fidx, daily, spec):
    res = ETSModel(train, error="add", trend=spec["ets"]["trend"], damped_trend=spec["ets"]["damped"],
                   seasonal="add", seasonal_periods=config.SEASONAL_PERIOD).fit(disp=False)
    pred = res.get_prediction(start=fidx[0], end=fidx[-1])
    s80, s95 = pred.summary_frame(alpha=0.20), pred.summary_frame(alpha=0.05)
    return {"yhat": s80["mean"].values, "lo80": s80["pi_lower"].values, "hi80": s80["pi_upper"].values,
            "lo95": s95["pi_lower"].values, "hi95": s95["pi_upper"].values}


def _sarima(train, fidx, daily, spec, weather):
    res = SARIMAX(np.log(train), exog=sarima_exog(train.index, daily, weather), order=spec["sarima"]["order"],
                  seasonal_order=spec["sarima"]["seasonal_order"]).fit(disp=False)
    fc = res.get_forecast(len(fidx), exog=sarima_exog(fidx, daily, weather))
    s80, s95 = fc.summary_frame(alpha=0.20), fc.summary_frame(alpha=0.05)
    # Back-transformed mean of the log forecast = median forecast on the count scale.
    return {"yhat": np.exp(s80["mean"].values), "lo80": np.exp(s80["mean_ci_lower"].values),
            "hi80": np.exp(s80["mean_ci_upper"].values), "lo95": np.exp(s95["mean_ci_lower"].values),
            "hi95": np.exp(s95["mean_ci_upper"].values)}


def f_sarima(train, fidx, daily, spec):
    return _sarima(train, fidx, daily, spec, weather=False)


def f_sarimax_wx(train, fidx, daily, spec):
    return _sarima(train, fidx, daily, spec, weather=True)


def _regression(train, fidx, daily, weather):
    def X(dates):
        Xc = calendar_matrix(dates, daily)
        return pd.concat([Xc, weather_matrix(dates, daily)], axis=1) if weather else Xc
    Xtr, ytr = X(train.index), np.log(train.values)
    model = LinearRegression().fit(Xtr.values, ytr)
    resid = ytr - model.predict(Xtr.values)
    q = np.quantile(resid, [0.10, 0.90, 0.025, 0.975])  # empirical residual quantiles (log scale)
    pred = model.predict(X(fidx).values)
    return {"yhat": np.exp(pred), "lo80": np.exp(pred + q[0]), "hi80": np.exp(pred + q[1]),
            "lo95": np.exp(pred + q[2]), "hi95": np.exp(pred + q[3])}


def f_reg_cal(train, fidx, daily, spec):
    return _regression(train, fidx, daily, weather=False)


def f_reg_wx(train, fidx, daily, spec):
    return _regression(train, fidx, daily, weather=True)


FORECASTERS = {"snaive7": f_snaive7, "ma28": f_ma28, "ets": f_ets, "sarima": f_sarima, "reg_cal": f_reg_cal,
               "sarimax_wx": f_sarimax_wx, "reg_wx": f_reg_wx}


# ------------------------------------------------------------------ backtest
def origins(series: pd.Series) -> pd.DatetimeIndex:
    last = series.index[-1] - pd.Timedelta(days=config.HORIZON)
    return pd.date_range(config.FIRST_ORIGIN, last, freq=f"{config.ORIGIN_STEP_DAYS}D")


def window_of(origin: pd.Timestamp) -> str:
    if origin + pd.Timedelta(days=config.HORIZON) <= config.SELECTION_END:
        return "selection"
    if origin >= config.SELECTION_END:
        return "holdout"
    return "transition"


def backtest(y: pd.Series, daily: pd.DataFrame, spec: dict) -> pd.DataFrame:
    rows = []
    for T in origins(y):
        train = y.loc[:T]
        fidx = pd.date_range(T + pd.Timedelta(days=1), periods=config.HORIZON, freq="D")
        scale = float(np.mean(np.abs((train - train.shift(config.SEASONAL_PERIOD)).dropna())))
        for name, fn in FORECASTERS.items():
            fc = fn(train, fidx, daily, spec)
            rows.append(pd.DataFrame({"origin": T, "train_end": train.index[-1], "model": name,
                                      "h": np.arange(1, config.HORIZON + 1), "date": fidx, "y": y.loc[fidx].values,
                                      **{k: np.asarray(v, float) for k, v in fc.items()}, "scale": scale}))
    bt = pd.concat(rows, ignore_index=True)
    bt["window"] = bt["origin"].map(window_of)
    return bt


def metric_table(bt: pd.DataFrame) -> pd.DataFrame:
    rows = []
    windows = {"selection": bt["window"] == "selection", "holdout": bt["window"] == "holdout",
               "full_2012": pd.Series(True, index=bt.index)}
    for wname, wmask in windows.items():
        for bname, (lo, hi) in BUCKETS.items():
            sub = bt[wmask & bt["h"].between(lo, hi)]
            for model, g in sub.groupby("model", sort=False):
                rows.append({"window": wname, "horizon": bname, "model": model, "label": MODELS[model][0],
                             "family": MODELS[model][1], **summarise(g)})
    return pd.DataFrame(rows)


def by_horizon(bt: pd.DataFrame) -> pd.DataFrame:
    rows = [{"model": m, "h": h, **summarise(g)} for (m, h), g in bt.groupby(["model", "h"])]
    return pd.DataFrame(rows)


def per_origin_mae(bt, model, lo=1, hi=14):
    g = bt[(bt["model"] == model) & bt["h"].between(lo, hi)]
    return g.assign(ae=(g["yhat"] - g["y"]).abs()).groupby("origin")["ae"].mean()


def block_bootstrap_diff(diff: pd.Series, block: int = 2, reps: int = 5000, seed: int = 42) -> tuple:
    """Moving-block bootstrap CI for the mean per-origin MAE difference (origins overlap in time)."""
    rng = np.random.default_rng(seed)
    v = diff.values
    n = len(v)
    starts = np.arange(n - block + 1)
    n_blocks = int(np.ceil(n / block))
    means = np.empty(reps)
    for r in range(reps):
        idx = np.concatenate([np.arange(s, s + block) for s in rng.choice(starts, n_blocks)])[:n]
        means[r] = v[idx].mean()
    return float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def calibrate_intervals(bt: pd.DataFrame, model: str, fit_mask, apply_mask) -> pd.DataFrame:
    """Empirical intervals: quantiles of log(actual / forecast) by horizon week from past backtest errors."""
    b = bt[bt["model"] == model].copy()
    b["week"] = (b["h"] - 1) // 7 + 1
    b["log_ratio"] = np.log(b["y"] / b["yhat"])
    q = b[fit_mask.loc[b.index]].groupby("week")["log_ratio"].quantile([0.10, 0.90, 0.025, 0.975]).unstack()
    q.columns = ["q10", "q90", "q025", "q975"]
    a = b[apply_mask.loc[b.index]].join(q, on="week")
    for lo, hi, ql, qh in (("cal_lo80", "cal_hi80", "q10", "q90"), ("cal_lo95", "cal_hi95", "q025", "q975")):
        a[lo], a[hi] = a["yhat"] * np.exp(a[ql]), a["yhat"] * np.exp(a[qh])
    return a, q.reset_index()


# ------------------------------------------------------------------ charts
FAMILY_COLOURS = {"Benchmark": config.GREY, "Calendar-only": config.TEAL, "Observed-weather upper bound": config.ORANGE}


def chart_accuracy(metrics, chosen, path):
    m = metrics[(metrics["window"] == "holdout")]
    a = m[m["horizon"] == "1-14"].set_index("model")
    b = m[m["horizon"] == "15-28"].set_index("model")
    order = list(MODELS)
    fig, ax = plt.subplots()
    y = np.arange(len(order))
    ax.barh(y - 0.2, 100 * a.loc[order, "WAPE"], 0.38, color=[FAMILY_COLOURS[MODELS[o][1]] for o in order],
            label="Days 1-14 ahead")
    ax.barh(y + 0.2, 100 * b.loc[order, "WAPE"], 0.38, color=[FAMILY_COLOURS[MODELS[o][1]] for o in order],
            alpha=0.45, label="Days 15-28 ahead (lighter)")
    for i, o in enumerate(order):
        ax.text(100 * a.loc[o, "WAPE"] + 0.3, i - 0.2, f"{100 * a.loc[o, 'WAPE']:.1f}%", va="center", fontsize=8)
        ax.text(100 * b.loc[o, "WAPE"] + 0.3, i + 0.2, f"{100 * b.loc[o, 'WAPE']:.1f}%", va="center", fontsize=8,
                color="#52606d")
    labels = [f"{MODELS[o][0]}{'  [selected]' if o == chosen else ''}" for o in order]
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.set_xlabel("WAPE, Jul-Dec 2012 hold-out origins (%; lower is better)")
    ax.set_xlim(0, 100 * max(a["WAPE"].max(), b["WAPE"].max()) * 1.18)
    wx = a.loc[["sarimax_wx", "reg_wx"], "WAPE"]
    fig.suptitle(f"1-14 days ahead the selected model ({100 * a.loc[chosen, 'WAPE']:.1f}% WAPE) does not beat a 28-day "
                 f"average ({100 * a.loc['ma28', 'WAPE']:.1f}%); known weather would cut error to "
                 f"{100 * wx.min():.1f}-{100 * wx.max():.1f}%", x=0.01, ha="left", fontsize=12.5, fontweight="bold")
    from matplotlib.patches import Patch
    handles = [Patch(color=c, label=f) for f, c in FAMILY_COLOURS.items()]
    ax.legend(handles=handles, loc="lower right", fontsize=8.5)
    finish(fig, path, extra_note="Dark bars: days 1-14 ahead; light bars: days 15-28 ahead. WAPE = sum of absolute "
                                 "errors / sum of actual rentals. Upper-bound models use observed weather.")


def chart_forecast(bt, chosen, path):
    q = bt[(bt["model"] == chosen) & bt["h"].between(8, 14)].set_index("date").sort_index()
    w = bt[(bt["model"] == "sarimax_wx") & bt["h"].between(8, 14)].set_index("date").sort_index()
    fig, ax = plt.subplots()
    ax.fill_between(q.index, q["lo80"], q["hi80"], color=config.TEAL, alpha=0.18, lw=0,
                    label="Selected model, 80% interval")
    ax.plot(q.index, q["y"], color="#3e4c59", lw=0.9, label="Actual rentals")
    ax.plot(q.index, q["yhat"], color=config.TEAL, lw=2, label=f"Selected model: {MODELS[chosen][0]}")
    ax.plot(w.index, w["yhat"], color=config.ORANGE, lw=1.1, ls="--", label="Upper bound with observed weather")
    cov = ((q["y"] >= q["lo80"]) & (q["y"] <= q["hi80"])).mean()
    ax.set_title(f"Forecasts made 8-14 days ahead track the seasonal level but miss weather-driven dips; "
                 f"{100 * cov:.0f}% of days fall inside the 80% interval")
    ax.set_ylabel("Rentals per day")
    ax.set_xlabel("Forecast target date (2012)")
    ax.set_ylim(0, None)
    ax.legend(loc="upper left", fontsize=8.5, ncol=2)
    finish(fig, path, extra_note="Each date shows the forecast from the weekly origin 8-14 days earlier "
                                 "(expanding-window backtest).")


def by_horizon_week(bt: pd.DataFrame) -> pd.DataFrame:
    """Accuracy by forecast week (days 1-7, 8-14, 15-21, 22-28).

    Every origin is a Saturday, so a single horizon day always targets the same weekday; grouping
    by week averages over all seven weekdays and isolates the effect of forecasting further ahead.
    """
    b = bt.assign(horizon_week=(bt["h"] - 1) // 7 + 1)
    rows = [{"model": m, "label": MODELS[m][0], "window": w, "horizon_week": hw,
             "days_ahead": f"{7 * hw - 6}-{7 * hw}", **summarise(g)}
            for w, mask in (("holdout", b["window"].eq("holdout")), ("full_2012", pd.Series(True, index=b.index)))
            for (m, hw), g in b[mask].groupby(["model", "horizon_week"], sort=False)]
    return pd.DataFrame(rows)


def chart_horizon(hw, chosen, best_bench, path):
    q = hw[hw["window"] == "full_2012"]
    fig, ax = plt.subplots()
    styles = {chosen: (config.TEAL, "-", 2.6), best_bench: (config.GREY, "-", 2.0), "snaive7": (config.GREY, ":", 1.8),
              "sarimax_wx": (config.ORANGE, "--", 2.0), "reg_wx": (config.ORANGE, ":", 2.0)}
    for m, (c, ls, lw) in styles.items():
        r = q[q["model"] == m].sort_values("horizon_week")
        ax.plot(r["horizon_week"], 100 * r["WAPE"], color=c, ls=ls, lw=lw, marker="o", ms=5, label=MODELS[m][0])
    sel = q[q["model"] == chosen].set_index("horizon_week")["WAPE"]
    ax.set_title(f"For the selected model, error rises from {100 * sel.loc[1]:.0f}% in the first forecast week to "
                 f"{100 * sel.loc[4]:.0f}% in the fourth")
    ax.set_xlabel("Forecast week (days ahead)")
    n_orig = int(q.loc[q["model"] == chosen, "n_forecasts"].iloc[0] / 7)
    ax.set_ylabel(f"WAPE across {n_orig} weekly origins in 2012 (%)")
    ax.set_ylim(0, 100 * q["WAPE"].max() * 1.15)
    ax.set_xticks([1, 2, 3, 4], ["1-7", "8-14", "15-21", "22-28"])
    ax.legend(loc="lower right", fontsize=8.5, ncol=2)
    finish(fig, path, extra_note="WAPE = sum of absolute errors / sum of actual rentals. Orange lines use observed "
                                 "weather of the target days (upper bound, not deployable).")


# ------------------------------------------------------------------ run
def run(daily: pd.DataFrame) -> dict:
    warnings.simplefilter("ignore", ConvergenceWarning)
    warnings.filterwarnings("ignore", message=".*frequency information.*")
    warnings.filterwarnings("ignore", message=".*Non-invertible.*")
    warnings.filterwarnings("ignore", message=".*Non-stationary.*")
    y = daily.set_index("date")["cnt"].astype(float).asfreq("D")
    train2011 = y.loc[:config.FIRST_ORIGIN]
    ets_tab, ets_spec = select_ets(train2011)
    sar_tab, sar_spec = select_sarima(train2011, daily)
    spec = {"ets": ets_spec, "sarima": sar_spec}
    spec_tab = pd.concat([ets_tab[["family", "spec", "aic"]], sar_tab[["family", "spec", "aic"]]], ignore_index=True)
    spec_tab["selected"] = spec_tab.groupby("family")["aic"].transform("min") == spec_tab["aic"]

    bt = backtest(y, daily, spec)
    metrics = metric_table(bt)
    hz = by_horizon(bt)
    hw = by_horizon_week(bt)

    sel = metrics[(metrics["window"] == "selection") & (metrics["horizon"] == "1-14") & metrics["model"].isin(DEPLOYABLE)]
    chosen = sel.sort_values("WAPE").iloc[0]["model"]
    bench = sel[sel["model"].isin(BENCHMARKS)].sort_values("WAPE").iloc[0]["model"]

    comp_rows = []
    for wname in ("holdout", "full_2012"):
        mask = bt["window"].eq("holdout") if wname == "holdout" else pd.Series(True, index=bt.index)
        sub = bt[mask]
        for other in (bench, "sarimax_wx", "reg_wx"):
            d = per_origin_mae(sub, chosen) - per_origin_mae(sub, other)
            lo, hi = block_bootstrap_diff(d)
            comp_rows.append({"window": wname, "comparison": f"{chosen} minus {other}", "horizon": "1-14",
                              "n_origins": len(d), "mean_mae_difference": d.mean(), "ci95_low": lo, "ci95_high": hi,
                              "share_origins_chosen_better": float((d < 0).mean())})
    comparison = pd.DataFrame(comp_rows)

    cal_hold, q_sel = calibrate_intervals(bt, chosen, bt["window"].eq("selection"), bt["window"].eq("holdout"))
    calib = []
    for hb, (lo, hi) in {"1-14": (1, 14), "15-28": (15, 28), "1-28": (1, 28)}.items():
        g = cal_hold[cal_hold["h"].between(lo, hi)]
        calib.append({"model": chosen, "window": "holdout", "horizon": hb,
                      "model_coverage80": ((g.y >= g.lo80) & (g.y <= g.hi80)).mean(),
                      "calibrated_coverage80": ((g.y >= g.cal_lo80) & (g.y <= g.cal_hi80)).mean(),
                      "model_coverage95": ((g.y >= g.lo95) & (g.y <= g.hi95)).mean(),
                      "calibrated_coverage95": ((g.y >= g.cal_lo95) & (g.y <= g.cal_hi95)).mean(),
                      "model_width80": (g.hi80 - g.lo80).mean(), "calibrated_width80": (g.cal_hi80 - g.cal_lo80).mean()})
    calib = pd.DataFrame(calib)

    # Forward (illustrative) forecast for the 28 days after the data ends, trained on all 731 days.
    fidx = pd.date_range(y.index[-1] + pd.Timedelta(days=1), periods=config.HORIZON, freq="D")
    fwd = pd.DataFrame({"date": fidx, "h": np.arange(1, config.HORIZON + 1),
                        **FORECASTERS[chosen](y, fidx, daily, spec)})
    allb = bt[bt["model"] == chosen].assign(week=lambda x: (x["h"] - 1) // 7 + 1,
                                            lr=lambda x: np.log(x["y"] / x["yhat"]))
    qa = allb.groupby("week")["lr"].quantile([0.10, 0.90, 0.025, 0.975]).unstack()
    fwd["week"] = (fwd["h"] - 1) // 7 + 1
    fwd["cal_lo80"] = fwd["yhat"] * np.exp(fwd["week"].map(qa[0.10]))
    fwd["cal_hi80"] = fwd["yhat"] * np.exp(fwd["week"].map(qa[0.90]))
    fwd["cal_lo95"] = fwd["yhat"] * np.exp(fwd["week"].map(qa[0.025]))
    fwd["cal_hi95"] = fwd["yhat"] * np.exp(fwd["week"].map(qa[0.975]))
    fwd["holiday_assumed"] = holiday_flags(fidx, daily).astype(int)

    summary = pd.DataFrame([{
        "selected_model": chosen, "selected_label": MODELS[chosen][0], "best_benchmark": bench,
        "selection_rule": "lowest WAPE, days 1-14, calendar-only and benchmark models, selection window "
                          "(origins whose 28-day horizon ends by 2012-06-30)",
        "ets_spec": ets_tab.iloc[0]["spec"], "sarima_spec": sar_tab.iloc[0]["spec"],
        "n_origins": bt["origin"].nunique(), "first_origin": bt["origin"].min().date(),
        "last_origin": bt["origin"].max().date(),
        "n_selection_origins": bt.loc[bt.window == "selection", "origin"].nunique(),
        "n_holdout_origins": bt.loc[bt.window == "holdout", "origin"].nunique()}])

    out = config.RESULTS_DIR
    spec_tab.round(2).to_csv(out / "bq3_spec_selection_2011.csv", index=False)
    bt.round(3).to_csv(out / "bq3_backtest_forecasts.csv", index=False, date_format="%Y-%m-%d")
    metrics.round(5).to_csv(out / "bq3_backtest_metrics.csv", index=False)
    hz.round(5).to_csv(out / "bq3_error_by_horizon.csv", index=False)
    hw.round(5).to_csv(out / "bq3_error_by_horizon_week.csv", index=False)
    comparison.round(3).to_csv(out / "bq3_model_comparison_bootstrap.csv", index=False)
    calib.round(4).to_csv(out / "bq3_interval_calibration.csv", index=False)
    q_sel.round(4).to_csv(out / "bq3_calibration_quantiles_selection.csv", index=False)
    fwd.round(1).to_csv(out / "bq3_forward_forecast_2013.csv", index=False, date_format="%Y-%m-%d")
    summary.to_csv(out / "bq3_selected_model.csv", index=False)

    v = config.VISUALS_DIR
    chart_accuracy(metrics, chosen, v / "bq3_backtest_accuracy.png")
    chart_forecast(bt, chosen, v / "bq3_forecast_vs_actual_2012.png")
    chart_horizon(hw, chosen, bench, v / "bq3_error_by_horizon.png")
    return {"bt": bt, "metrics": metrics, "chosen": chosen, "bench": bench, "fwd": fwd, "summary": summary,
            "calib": calib, "comparison": comparison}
