"""Business question 2: association of daily demand with weather and calendar, with controls.

Log-linear OLS on daily rentals with HAC (Newey-West) standard errors:

    log(y) = year + month + day type + temp + temp^2 + humidity + wind + weather situation

Coefficients are associations in observational data, not causal effects.
"""
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
from statsmodels.stats.diagnostic import acorr_ljungbox, het_breuschpagan
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.stattools import durbin_watson, jarque_bera

from . import config
from .plotting import finish, plt

T_REF = 20.0  # temperature centring point (C)
COLD_C = 5.0  # cold-day comparison point used in headlines (C)
HAC_LAGS = 7
TARGETS = {"total": "cnt", "casual": "casual", "registered": "registered"}

RHS = {
    "main": "yr2012 + C(month) + C(day_type, Treatment('Working day')) + tc + I(tc**2) + hum10 + wind10"
            " + C(weathersit)",
    "season_controls": "yr2012 + C(season) + C(day_type, Treatment('Working day')) + tc + I(tc**2) + hum10"
                       " + wind10 + C(weathersit)",
    "linear_temp": "yr2012 + C(month) + C(day_type, Treatment('Working day')) + tc + hum10 + wind10"
                   " + C(weathersit)",
    "no_weather": "yr2012 + C(month) + C(day_type, Treatment('Working day'))",
}
LABELS = {
    "yr2012": "Year 2012 vs 2011",
    "C(day_type, Treatment('Working day'))[T.Weekend]": "Weekend vs working day",
    "C(day_type, Treatment('Working day'))[T.Holiday]": "Public holiday vs working day",
    "C(weathersit)[T.2]": "Mist / cloudy vs clear",
    "C(weathersit)[T.3]": "Light rain or snow vs clear",
    "hum10": "+10 percentage points humidity",
    "wind10": "+10 units wind speed",
    "tc": "Temperature slope at 20 C (per 1 C)",
    "I(tc ** 2)": "Temperature squared (curvature)",
}


def prepare(daily: pd.DataFrame) -> pd.DataFrame:
    d = daily.copy()
    d["yr2012"] = (d["year"] == 2012).astype(int)
    d["tc"] = d["temp_c"] - T_REF
    d["hum10"] = d["hum_pct"] / 10
    d["wind10"] = d["wind"] / 10
    return d


def fit(d: pd.DataFrame, target: str, rhs: str):
    formula = f"np.log({target}) ~ {rhs}"
    return smf.ols(formula, data=d).fit(cov_type="HAC", cov_kwds={"maxlags": HAC_LAGS})


def coef_table(res, model: str, spec: str) -> pd.DataFrame:
    ci = res.conf_int()
    t = pd.DataFrame({"model": model, "spec": spec, "term": res.params.index, "coef": res.params.values,
                      "se_hac": res.bse.values, "p_value": res.pvalues.values,
                      "ci_low": ci[0].values, "ci_high": ci[1].values, "n": int(res.nobs)})
    t["label"] = t["term"].map(LABELS)
    pct = lambda x: 100 * (np.exp(x) - 1)  # noqa: E731
    t["pct_effect"], t["pct_ci_low"], t["pct_ci_high"] = pct(t["coef"]), pct(t["ci_low"]), pct(t["ci_high"])
    return t


def diagnostics(res, model: str, spec: str, d: pd.DataFrame) -> dict:
    resid = res.resid
    bp = het_breuschpagan(resid, res.model.exog)
    jb = jarque_bera(resid)
    lb = acorr_ljungbox(resid, lags=[7], return_df=True)
    return {"model": model, "spec": spec, "n": int(res.nobs), "r2": round(res.rsquared, 4),
            "adj_r2": round(res.rsquared_adj, 4), "aic": round(res.aic, 1),
            "durbin_watson": round(durbin_watson(resid), 3), "ljung_box_p_lag7": float(lb["lb_pvalue"].iloc[0]),
            "breusch_pagan_p": float(bp[1]), "jarque_bera_p": float(jb[1]),
            "residual_sd_log": round(float(np.std(resid, ddof=res.df_model + 1)), 4)}


def vif_table(res) -> pd.DataFrame:
    X = pd.DataFrame(res.model.exog, columns=res.model.exog_names)
    keep = [c for c in X.columns if c in ("yr2012", "tc", "I(tc ** 2)", "hum10", "wind10")
            or c.startswith("C(weathersit)") or c.startswith("C(day_type")]
    rows = [{"term": c, "label": LABELS.get(c, c), "vif": round(variance_inflation_factor(X.values, X.columns.get_loc(c)), 2)}
            for c in keep]
    return pd.DataFrame(rows)


def temperature_curve(res, model: str, grid: np.ndarray) -> pd.DataFrame:
    b = res.params[["tc", "I(tc ** 2)"]].values
    V = res.cov_params().loc[["tc", "I(tc ** 2)"], ["tc", "I(tc ** 2)"]].values
    x = grid - T_REF
    G = np.column_stack([x, x ** 2])
    est = G @ b
    se = np.sqrt(np.einsum("ij,jk,ik->i", G, V, G))
    z = stats.norm.ppf(0.975)
    return pd.DataFrame({"model": model, "temp_c": grid, "multiplier_vs_20c": np.exp(est),
                         "ci_low": np.exp(est - z * se), "ci_high": np.exp(est + z * se)})


def temperature_peak(res, model: str) -> dict:
    b1, b2 = res.params["tc"], res.params["I(tc ** 2)"]
    V = res.cov_params().loc[["tc", "I(tc ** 2)"], ["tc", "I(tc ** 2)"]].values
    vertex = T_REF - b1 / (2 * b2)
    grad = np.array([-1 / (2 * b2), b1 / (2 * b2 ** 2)])
    se = float(np.sqrt(grad @ V @ grad))
    return {"model": model, "curvature_coef": b2, "curvature_p": float(res.pvalues["I(tc ** 2)"]),
            "peak_temp_c": round(vertex, 1), "peak_ci_low": round(vertex - 1.96 * se, 1),
            "peak_ci_high": round(vertex + 1.96 * se, 1)}


def chart_temperature(curves, peaks, daily, path):
    fig, ax = plt.subplots()
    colours = {"casual": config.ORANGE, "registered": config.NAVY}
    for m, c in colours.items():
        q = curves[curves["model"] == m]
        ax.fill_between(q["temp_c"], q["ci_low"], q["ci_high"], color=c, alpha=0.15, lw=0)
        ax.plot(q["temp_c"], q["multiplier_vs_20c"], color=c, lw=2.2, label=f"{m.capitalize()} (95% CI shaded)")
    ax.axhline(1, color=config.GREY, lw=1, ls="--")
    ax.axvline(T_REF, color=config.GREY, lw=0.8, ls=":")
    lo = curves[(curves["model"] == "casual") & (curves["temp_c"] == COLD_C)].iloc[0]
    reg_lo = curves[(curves["model"] == "registered") & (curves["temp_c"] == COLD_C)].iloc[0]
    pk = peaks.set_index("model")
    ax.set_title(f"At {lo['temp_c']:.0f} C casual rentals are {100 * (1 - lo['multiplier_vs_20c']):.0f}% below a "
                 f"20 C day and registered {100 * (1 - reg_lo['multiplier_vs_20c']):.0f}% below; total demand peaks "
                 f"near {pk.loc['total', 'peak_temp_c']:.1f} C")
    ax.set_xlabel("Daily mean air temperature (C, de-normalised with UCI formula)")
    ax.set_ylabel("Rentals relative to a 20 C day (multiplier)")
    ax.set_ylim(0, None)
    ax.legend(loc="lower right")
    rug = daily["temp_c"].values
    ax.plot(rug, np.full_like(rug, 0.02), "|", color=config.GREY, alpha=0.4, ms=6)
    finish(fig, path, extra_note="Log-linear OLS with year, month, day type, humidity, wind and weather-situation "
                                 "controls; HAC standard errors. Ticks at the bottom = observed days. "
                                 "Associations, not causal effects.")


def chart_forest(coefs, path):
    terms = ["Light rain or snow vs clear", "Mist / cloudy vs clear", "+10 percentage points humidity",
             "+10 units wind speed", "Weekend vs working day", "Public holiday vs working day"]
    fig, ax = plt.subplots()
    y = np.arange(len(terms))
    for off, (m, c) in zip((-0.15, 0.15), (("registered", config.NAVY), ("casual", config.ORANGE))):
        q = coefs[(coefs["model"] == m) & (coefs["spec"] == "main") & coefs["label"].notna()].set_index("label").reindex(terms)
        ax.errorbar(q["pct_effect"], y + off, xerr=[q["pct_effect"] - q["pct_ci_low"], q["pct_ci_high"] - q["pct_effect"]],
                    fmt="o", color=c, ecolor=c, capsize=3, label=m.capitalize())
    ax.axvline(0, color=config.GREY, lw=1)
    ax.set_yticks(y, terms)
    ax.invert_yaxis()
    ax.set_xlabel("Associated change in daily rentals (%), 95% CI")
    rain = coefs[(coefs["spec"] == "main") & (coefs["label"] == "Light rain or snow vs clear")].set_index("model")
    ax.set_title(f"Rain or snow days are associated with {abs(rain.loc['casual', 'pct_effect']):.0f}% fewer casual "
                 f"and {abs(rain.loc['registered', 'pct_effect']):.0f}% fewer registered rentals")
    ax.legend(loc="upper right")
    finish(fig, path, extra_note="Each estimate holds year, month, temperature and the other terms constant "
                                 "(log-linear OLS, HAC SEs). Wind speed: 67 x normalised value; unit not documented.")


def run(daily: pd.DataFrame) -> dict:
    d = prepare(daily)
    main_rows = d["flag_anomaly"] == 0
    coefs, fits, curves, peaks = [], [], [], []
    grid = np.round(np.arange(np.floor(d["temp_c"].min()), np.ceil(d["temp_c"].max()) + 0.01, 0.5), 2)
    vif = None
    for name, target in TARGETS.items():
        for spec, rhs in RHS.items():
            res = fit(d[main_rows], target, rhs)
            coefs.append(coef_table(res, name, spec))
            fits.append(diagnostics(res, name, spec, d[main_rows]))
            if spec == "main":
                curves.append(temperature_curve(res, name, grid))
                peaks.append(temperature_peak(res, name))
                if name == "total":
                    vif = vif_table(res)
        res_all = fit(d, target, RHS["main"])
        coefs.append(coef_table(res_all, name, "main_all_days"))
        fits.append(diagnostics(res_all, name, "main_all_days", d))
    coefs = pd.concat(coefs, ignore_index=True)
    fits = pd.DataFrame(fits)
    curves = pd.concat(curves, ignore_index=True)
    peaks = pd.DataFrame(peaks)

    out = config.RESULTS_DIR
    coefs.round(6).to_csv(out / "bq2_coefficients.csv", index=False)
    fits.to_csv(out / "bq2_model_fit.csv", index=False)
    curves.round(4).to_csv(out / "bq2_temperature_curve.csv", index=False)
    peaks.round(4).to_csv(out / "bq2_temperature_peak.csv", index=False)
    vif.to_csv(out / "bq2_vif.csv", index=False)

    key = coefs[coefs["label"].notna() & (coefs["model"] == "total")]
    sens = key.pivot_table(index="label", columns="spec", values="pct_effect").round(1)
    sens.to_csv(out / "bq2_sensitivity_total.csv")

    v = config.VISUALS_DIR
    chart_temperature(curves, peaks, d, v / "bq2_temperature_effect.png")
    chart_forest(coefs, v / "bq2_weather_calendar_effects.png")
    return {"coefs": coefs, "fits": fits, "curves": curves, "peaks": peaks}
