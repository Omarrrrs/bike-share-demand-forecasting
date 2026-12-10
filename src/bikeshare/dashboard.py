"""Phase 10: a single self-contained interactive HTML dashboard (plotly.js embedded, works offline).

Design contract: docs/dashboard_spec.md. Every figure reads the validated outputs in results/ (and the
cleaned daily table), so the dashboard and the report always show the same numbers.
"""
import html

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from plotly.offline import get_plotlyjs

from . import config

R = config.RESULTS_DIR
FONT = "Helvetica Neue, Arial, sans-serif"
PLOT_CONFIG = {"displaylogo": False, "responsive": True,
               "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"]}
FAMILY_COLOURS = {"Benchmark": config.GREY, "Calendar-only": config.TEAL,
                  "Observed-weather upper bound": config.ORANGE}


def _layout(fig: go.Figure, title: str, height: int, **kw) -> go.Figure:
    fig.update_layout(template="plotly_white", height=height, font={"family": FONT, "size": 12, "color": "#1f2933"},
                      title={"text": f"<b>{html.escape(title)}</b>", "x": 0.01, "xanchor": "left",
                             "font": {"size": 15, "color": config.NAVY}},
                      margin={"l": 60, "r": 20, "t": 80, "b": 50}, hovermode="x unified",
                      legend={"orientation": "h", "yanchor": "bottom", "y": 1.0, "x": 0.0, "font": {"size": 11}},
                      **kw)
    return fig


def _div(fig: go.Figure, div_id: str) -> str:
    return pio.to_html(fig, full_html=False, include_plotlyjs=False, config=PLOT_CONFIG, div_id=div_id)


# ----------------------------------------------------------------------------- data
def load() -> dict:
    sel = pd.read_csv(R / "bq3_selected_model.csv").iloc[0]
    return {
        "yearly": pd.read_csv(R / "bq1_yearly_totals.csv").set_index("year"),
        "yoy": pd.read_csv(R / "bq1_yoy_growth.csv").set_index("segment"),
        "dow": pd.read_csv(R / "bq1_dow_profile.csv"),
        "hourly": pd.read_csv(R / "bq1_hourly_profile.csv"),
        "curve": pd.read_csv(R / "bq2_temperature_curve.csv"),
        "coefs": pd.read_csv(R / "bq2_coefficients.csv"),
        "peaks": pd.read_csv(R / "bq2_temperature_peak.csv").set_index("model"),
        "metrics": pd.read_csv(R / "bq3_backtest_metrics.csv"),
        "bt": pd.read_csv(R / "bq3_backtest_forecasts.csv", parse_dates=["date", "origin"]),
        "fwd": pd.read_csv(R / "bq3_forward_forecast_2013.csv", parse_dates=["date"]),
        "calib": pd.read_csv(R / "bq3_interval_calibration.csv"),
        "windows": pd.read_csv(R / "bq4_peak_windows.csv"),
        "heat": pd.read_csv(R / "bq4_hour_dow_heatmap_2012.csv", index_col="dow"),
        "chosen": sel["selected_model"], "chosen_label": sel["selected_label"], "bench": sel["best_benchmark"],
        "n_origins": int(sel["n_origins"]), "first_origin": pd.Timestamp(sel["first_origin"]),
        "n_anomalies": len(pd.read_csv(R / "dq_anomaly_days.csv")),
        "jan2012_per_day": float(pd.read_csv(R / "bq1_monthly.csv").set_index("month").loc[1, "cnt_2012"]) / 31,
    }


# ----------------------------------------------------------------------------- figures
def fig_trend(daily: pd.DataFrame, d: dict) -> go.Figure:
    s = daily.set_index("date")["cnt"]
    roll = s.rolling(28, center=True, min_periods=14).mean()
    bt = d["bt"][(d["bt"]["model"] == d["chosen"]) & d["bt"]["h"].between(8, 14)].sort_values("date")
    fwd = d["fwd"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=s.index, y=s.values, name="Actual rentals per day", mode="lines",
                             line={"color": "#9aa5b1", "width": 1}))
    fig.add_trace(go.Scatter(x=roll.index, y=roll.round(0), name="28-day centred average", mode="lines",
                             line={"color": config.NAVY, "width": 2.5}))
    fig.add_trace(go.Scatter(x=bt["date"], y=bt["yhat"].round(0), name="Backtest: forecast made 8-14 days earlier",
                             mode="lines", line={"color": config.TEAL, "width": 1.6, "dash": "dot"}))
    for lo, hi, name, alpha in (("cal_lo95", "cal_hi95", "2013 forecast, 95% interval", 0.15),
                                ("cal_lo80", "cal_hi80", "2013 forecast, 80% interval", 0.30)):
        fig.add_trace(go.Scatter(x=pd.concat([fwd["date"], fwd["date"][::-1]]),
                                 y=pd.concat([fwd[hi], fwd[lo][::-1]]).round(0), fill="toself", name=name,
                                 fillcolor=f"rgba(42,157,143,{alpha})", line={"width": 0}, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=fwd["date"], y=fwd["yhat"].round(0), name="2013 forecast (illustrative)",
                             mode="lines", line={"color": config.TEAL, "width": 2.5},
                             customdata=np.column_stack([fwd["cal_lo80"].round(0), fwd["cal_hi80"].round(0)]),
                             hovertemplate="%{y:,.0f} (80%%: %{customdata[0]:,.0f}-%{customdata[1]:,.0f})"))
    g = d["yoy"].loc["total", "growth_pct"]
    _layout(fig, f"Daily rentals grew {g:.0f}% in 2012; the next 28 days are forecast with a calibrated interval",
            470, yaxis={"title": "Rentals per day", "rangemode": "tozero", "tickformat": ","})
    fig.update_xaxes(rangeslider={"visible": True, "thickness": 0.06},
                     rangeselector={"buttons": [{"count": 3, "label": "3 months", "step": "month", "stepmode": "backward"},
                                                {"count": 6, "label": "6 months", "step": "month", "stepmode": "backward"},
                                                {"step": "all", "label": "All"}], "x": 0.0, "y": -0.27})
    fig.update_layout(margin={"b": 90}, legend={"y": 1.02})
    fig.update_xaxes(ticklabelstandoff=6)
    return fig


def fig_weekly(d: dict) -> go.Figure:
    dow = d["dow"]
    fig = go.Figure()
    for year in (2011, 2012):
        q = dow[dow["year"] == year].set_index("dow").reindex(config.DOW_ORDER)
        for col, colour, name in (("registered", config.NAVY, "Registered"), ("casual", config.ORANGE, "Casual")):
            fig.add_trace(go.Bar(x=config.DOW_ORDER, y=q[col].round(0), name=name, marker_color=colour,
                                 visible=year == 2012, hovertemplate="%{y:,.0f} per day"))
    buttons = [{"label": str(y), "method": "update",
                "args": [{"visible": [yy == y for yy in (2011, 2012) for _ in range(2)]}]} for y in (2012, 2011)]
    q12 = dow[dow["year"] == 2012].set_index("dow")["casual"]
    ratio = q12[["Sat", "Sun"]].mean() / q12[["Mon", "Tue", "Wed", "Thu", "Fri"]].mean()
    _layout(fig, f"Registered riders dominate weekdays; casual rentals are {ratio:.1f}x higher at weekends (2012)", 400,
            barmode="group", yaxis={"title": "Average rentals per day", "rangemode": "tozero", "tickformat": ","},
            updatemenus=[{"buttons": buttons, "x": 1.0, "xanchor": "right", "y": 1.01, "yanchor": "bottom",
                          "bgcolor": "white", "bordercolor": "#cbd2d9"}])
    fig.update_layout(hovermode="x unified")
    return fig


def fig_hourly(d: dict) -> go.Figure:
    h = d["hourly"]
    combos = [(y, c) for y in (2012, 2011) for c in ("Working day", "Non-working day")]
    fig = go.Figure()
    for y, c in combos:
        q = h[(h["year"] == y) & (h["day_class"] == c)]
        for col, colour, name in (("registered", config.NAVY, "Registered"), ("casual", config.ORANGE, "Casual")):
            fig.add_trace(go.Scatter(x=q["hr"], y=q[col].round(0), name=name, mode="lines+markers",
                                     line={"color": colour, "width": 2.5}, marker={"size": 5},
                                     visible=(y, c) == combos[0], hovertemplate="%{y:,.0f} per hour"))
    buttons = [{"label": f"{c}, {y}", "method": "update",
                "args": [{"visible": [cc == (y, c) for cc in combos for _ in range(2)]}]} for y, c in combos]
    _layout(fig, "Two commute peaks on working days; one midday plateau otherwise", 400,
            xaxis={"title": "Hour of day (start of hour)", "dtick": 2},
            yaxis={"title": "Average rentals per hour", "rangemode": "tozero", "tickformat": ","},
            updatemenus=[{"buttons": buttons, "x": 1.0, "xanchor": "right", "y": 1.01, "yanchor": "bottom",
                          "bgcolor": "white", "bordercolor": "#cbd2d9"}])
    return fig


def fig_heatmap(d: dict) -> go.Figure:
    t = d["heat"].reindex(config.DOW_ORDER)
    fig = go.Figure(go.Heatmap(z=t.values, x=[f"{int(c):02d}:00" for c in t.columns], y=t.index,
                               colorscale="Blues", colorbar={"title": {"text": "Rentals<br>per hour"}},
                               hovertemplate="%{y} %{x}: %{z:,.0f} rentals/hour<extra></extra>"))
    w = d["windows"]
    wk = w[(w["day_class"] == "Working day") & (w["period"] == "2011-2012")].iloc[0]
    _layout(fig, f"Six working-day peak hours ({wk['peak_hours']}) carry "
                 f"{wk['share_of_daily_rentals_in_peak_pct']:.0f}% of the day's rentals", 400,
            yaxis={"autorange": "reversed"}, xaxis={"title": "Hour of day (2012 averages)", "dtick": 2})
    fig.update_layout(hovermode="closest")
    return fig


def fig_temperature(d: dict) -> go.Figure:
    c = d["curve"]
    fig = go.Figure()
    for m, colour, rgba in (("casual", config.ORANGE, "231,111,81"), ("registered", config.NAVY, "31,58,95"),
                            ("total", config.TEAL, "42,157,143")):
        q = c[c["model"] == m]
        fig.add_trace(go.Scatter(x=pd.concat([q["temp_c"], q["temp_c"][::-1]]),
                                 y=pd.concat([q["ci_high"], q["ci_low"][::-1]]), fill="toself",
                                 fillcolor=f"rgba({rgba},0.15)", line={"width": 0}, hoverinfo="skip",
                                 showlegend=False, legendgroup=m))
        fig.add_trace(go.Scatter(x=q["temp_c"], y=q["multiplier_vs_20c"].round(3), name=m.capitalize(),
                                 mode="lines", line={"color": colour, "width": 2.5}, legendgroup=m,
                                 hovertemplate="x%{y:.2f}"))
    pk = d["peaks"].loc["total"]
    _layout(fig, f"Demand rises with temperature and levels off near {pk['peak_temp_c']:.1f} C "
                 f"(95% CI {pk['peak_ci_low']:.1f}-{pk['peak_ci_high']:.1f} C)", 400,
            xaxis={"title": "Daily mean air temperature (C)"},
            yaxis={"title": "Rentals relative to a 20 C day", "rangemode": "tozero"})
    fig.add_hline(y=1, line={"color": config.GREY, "dash": "dash", "width": 1})
    return fig


def fig_effects(d: dict) -> go.Figure:
    terms = ["Light rain or snow vs clear", "Mist / cloudy vs clear", "+10 percentage points humidity",
             "+10 units wind speed", "Weekend vs working day", "Public holiday vs working day"]
    co = d["coefs"]
    fig = go.Figure()
    for m, colour in (("registered", config.NAVY), ("casual", config.ORANGE)):
        q = co[(co["model"] == m) & (co["spec"] == "main") & co["label"].notna()].set_index("label").reindex(terms)
        fig.add_trace(go.Scatter(x=q["pct_effect"].round(1), y=terms, mode="markers", name=m.capitalize(),
                                 marker={"color": colour, "size": 10},
                                 error_x={"type": "data", "symmetric": False,
                                          "array": (q["pct_ci_high"] - q["pct_effect"]).round(1),
                                          "arrayminus": (q["pct_effect"] - q["pct_ci_low"]).round(1),
                                          "color": colour, "thickness": 1.5},
                                 hovertemplate="%{x:+.0f}%"))
    rain = co[(co["spec"] == "main") & (co["label"] == "Light rain or snow vs clear")].set_index("model")
    _layout(fig, f"Rain or snow days: {abs(rain.loc['casual', 'pct_effect']):.0f}% fewer casual and "
                 f"{abs(rain.loc['registered', 'pct_effect']):.0f}% fewer registered rentals (associations)", 400,
            xaxis={"title": "Associated change in daily rentals (%), 95% CI", "zeroline": True,
                   "zerolinecolor": config.GREY},
            yaxis={"autorange": "reversed"})
    fig.update_layout(hovermode="y unified", margin={"l": 210})
    return fig


def fig_accuracy(d: dict) -> go.Figure:
    from .forecasting import MODELS
    met = d["metrics"]
    order = list(MODELS)
    windows = [("holdout", "Hold-out: Jul-Dec 2012"), ("full_2012", "All 2012 origins"),
               ("selection", "Selection window: Jan-Jun 2012")]
    fig = go.Figure()
    for w, _ in windows:
        for hb, opacity in (("1-14", 1.0), ("15-28", 0.45)):
            q = met[(met["window"] == w) & (met["horizon"] == hb)].set_index("model").reindex(order)
            labels = [MODELS[o][0] + ("  [selected]" if o == d["chosen"] else "") for o in order]
            fig.add_trace(go.Bar(y=labels, x=(100 * q["WAPE"]).round(1), orientation="h",
                                 name=f"Days {hb} ahead", opacity=opacity, visible=w == "holdout",
                                 marker_color=[FAMILY_COLOURS[MODELS[o][1]] for o in order],
                                 text=[f"{v:.1f}%" for v in 100 * q["WAPE"]], textposition="outside",
                                 customdata=np.column_stack([q["MAE"].round(0), (100 * q["bias_pct"]).round(1)]),
                                 hovertemplate="WAPE %{x:.1f}% | MAE %{customdata[0]:,.0f} | bias %{customdata[1]:+.1f}%"))
    def title(w, lab):
        q = met[(met["window"] == w) & (met["horizon"] == "1-14")].set_index("model")["WAPE"] * 100
        return (f"{lab}, days 1-14: selected model {q[d['chosen']]:.1f}% WAPE, {MODELS[d['bench']][0]} "
                f"{q[d['bench']]:.1f}%, with known weather {q[['sarimax_wx', 'reg_wx']].min():.1f}%")
    buttons = [{"label": lab, "method": "update",
                "args": [{"visible": [ww == w for ww, _ in windows for _ in range(2)]},
                         {"title.text": f"<b>{html.escape(title(w, lab))}</b>"}]} for w, lab in windows]
    _layout(fig, title(*windows[0]), 450,
            barmode="group", xaxis={"title": "WAPE (%), lower is better", "rangemode": "tozero"},
            yaxis={"autorange": "reversed"},
            updatemenus=[{"buttons": buttons, "x": 1.0, "xanchor": "right", "y": 1.01, "yanchor": "bottom",
                          "bgcolor": "white", "bordercolor": "#cbd2d9"}])
    fig.update_layout(hovermode="y unified", margin={"l": 330, "r": 40})
    return fig


# ----------------------------------------------------------------------------- page
CSS = f"""
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: #f5f7fa; font-family: {FONT}; color: #1f2933; }}
header {{ background: {config.NAVY}; color: #fff; padding: 22px 32px 18px; }}
header h1 {{ margin: 0 0 6px; font-size: 26px; font-weight: 600; }}
header p {{ margin: 2px 0; font-size: 13.5px; color: #d9e2ec; max-width: 1200px; }}
main {{ max-width: 1520px; margin: 0 auto; padding: 18px 24px 30px; }}
.kpis {{ display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; margin-bottom: 16px; }}
.kpi {{ background: #fff; border-radius: 6px; padding: 14px 16px; border-top: 4px solid {config.TEAL};
        box-shadow: 0 1px 2px rgba(0,0,0,.06); }}
.kpi .label {{ font-size: 12px; text-transform: uppercase; letter-spacing: .04em; color: #52606d; }}
.kpi .value {{ font-size: 28px; font-weight: 600; color: {config.NAVY}; margin: 6px 0 2px; }}
.kpi .sub {{ font-size: 12.5px; color: #3e4c59; }}
.grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 16px; }}
.card {{ background: #fff; border-radius: 6px; padding: 6px 8px; box-shadow: 0 1px 2px rgba(0,0,0,.06);
         margin-bottom: 16px; }}
.grid2 .card {{ margin-bottom: 0; }}
.note {{ font-size: 12.5px; color: #3e4c59; padding: 2px 12px 10px; line-height: 1.45; }}
h2 {{ font-size: 17px; color: {config.NAVY}; margin: 22px 0 10px; }}
footer {{ font-size: 12px; color: #52606d; line-height: 1.5; max-width: 1520px; margin: 0 auto; padding: 0 24px 30px; }}
@media (max-width: 1100px) {{ .kpis {{ grid-template-columns: repeat(3, 1fr); }} .grid2 {{ grid-template-columns: 1fr; }} }}
"""


def kpi_cards(d: dict) -> str:
    y, yoy, w = d["yearly"], d["yoy"], d["windows"]
    met = d["metrics"]
    hold = met[(met["window"] == "holdout") & (met["horizon"] == "1-14")].set_index("model")
    cal = d["calib"].set_index("horizon").loc["1-14"]
    wk = w[(w["day_class"] == "Working day") & (w["period"] == "2011-2012")].iloc[0]
    wx = hold.loc[["sarimax_wx", "reg_wx"], "WAPE"].min()
    cards = [
        ("Rentals in 2012", f"{y.loc[2012, 'cnt'] / 1e6:.2f} M",
         f"+{yoy.loc['total', 'growth_pct']:.1f}% vs 2011 ({y.loc[2011, 'cnt'] / 1e6:.2f} M)"),
        ("Average per day, 2012", f"{y.loc[2012, 'mean_daily_rentals']:,.0f}",
         f"2011: {y.loc[2011, 'mean_daily_rentals']:,.0f} per day"),
        ("Casual share, 2012", f"{y.loc[2012, 'casual_share_pct']:.1f}%",
         f"2011: {y.loc[2011, 'casual_share_pct']:.1f}%; registered growth +{yoy.loc['registered', 'growth_pct']:.0f}%"),
        ("Working-day peak share", f"{wk['share_of_daily_rentals_in_peak_pct']:.1f}%",
         f"of rentals in {wk['n_peak_hours']} hours ({wk['peak_hours']})"),
        ("Forecast error, 1-14 days", f"{100 * hold.loc[d['chosen'], 'WAPE']:.1f}%",
         f"WAPE, Jul-Dec 2012; 28-day average {100 * hold.loc[d['bench'], 'WAPE']:.1f}%; "
         f"with known weather {100 * wx:.1f}%"),
        ("80% interval coverage", f"{100 * cal['calibrated_coverage80']:.0f}%",
         f"calibrated interval, hold-out (model's own: {100 * cal['model_coverage80']:.0f}%)"),
    ]
    return "".join(f"<div class='kpi'><div class='label'>{html.escape(a)}</div><div class='value'>{html.escape(b)}"
                   f"</div><div class='sub'>{html.escape(c)}</div></div>" for a, b, c in cards)


def build(daily: pd.DataFrame) -> str:
    d = load()
    fwd = d["fwd"]
    start, end = fwd["date"].min().strftime("%d %b %Y"), fwd["date"].max().strftime("%d %b %Y")
    parts = {k: _div(f, k) for k, f in (("trend", fig_trend(daily, d)), ("weekly", fig_weekly(d)),
                                        ("hourly", fig_hourly(d)), ("heatmap", fig_heatmap(d)),
                                        ("temperature", fig_temperature(d)), ("effects", fig_effects(d)),
                                        ("accuracy", fig_accuracy(d)))}
    body = f"""
<header>
  <h1>Bike-share demand: patterns, weather sensitivity and 28-day forecast</h1>
  <p>Simulated planning scenario for a city bike-share operator, built on public data: system-wide rentals in
  Washington, D.C., 1 Jan 2011 - 31 Dec 2012. No organisation commissioned this analysis.</p>
  <p>Audience: operations manager, fleet / rebalancing lead, finance. All counts are rentals (trips), not unique riders.</p>
</header>
<main>
  <div class="kpis">{kpi_cards(d)}</div>
  <div class="card">{parts['trend']}
    <div class="note"><b>How to use the forecast.</b> The teal line from {start} to {end} is the selected
    calendar-only model ({html.escape(d['chosen_label'])}) refitted on all 731 days. Shaded bands are empirical
    80% and 95% intervals calibrated on the 2012 backtest errors. Plan staffing on the central line and size
    buffers to the 80% band. The data ends in December 2012, so this forward forecast is illustrative and cannot
    be checked against actual rentals. It starts from the low holiday-season level of late December and averages
    {fwd['yhat'].mean():,.0f} rentals per day, below January 2012's {d['jan2012_per_day']:,.0f}: the model has no
    annual cycle, so treat it as a cautious baseline and override it for known events. Dotted line: what the
    model forecast 8-14 days earlier during 2012.</div></div>
  <h2>When demand happens</h2>
  <div class="grid2"><div class="card">{parts['weekly']}</div><div class="card">{parts['hourly']}</div></div>
  <div class="card">{parts['heatmap']}
    <div class="note">Peak hours = hours whose average share of the day's rentals is at least 1.5 times a flat
    1/24 share. The data is system-wide, so it shows <i>when</i> pressure peaks, not <i>where</i>.</div></div>
  <h2>Weather and calendar sensitivity (associations, not causal effects)</h2>
  <div class="grid2"><div class="card">{parts['temperature']}</div><div class="card">{parts['effects']}</div></div>
  <div class="note">Log-linear regression of daily rentals on year, month, day type, temperature (quadratic),
  humidity, wind and weather situation, with autocorrelation-robust (HAC) standard errors; {d['n_anomalies']} days
  that calendar and weather cannot explain are excluded (results with them are in the report). Temperature is de-normalised
  with the UCI formula (see docs/data_dictionary.md). Wind speed unit is not documented in the source.</div>
  <h2>How accurate is the forecast?</h2>
  <div class="card">{parts['accuracy']}
    <div class="note">Rolling-origin backtest: {d['n_origins']} weekly forecast origins from
    {d['first_origin'].strftime('%d %b %Y')}, each forecasting
    28 days ahead using only data up to the origin. The model was selected on origins whose horizon ends by
    30 Jun 2012 and judged on origins from 30 Jun 2012 (hold-out). Orange models use the <i>observed</i> weather
    of the target days, which is not available in advance: they show how much a weather forecast could help at
    best. Colours: grey = benchmark, teal = calendar-only (deployable), orange = observed-weather upper bound;
    lighter bars = days 15-28 ahead. WAPE = sum of absolute errors / sum of actual rentals.</div></div>
</main>
<footer>
  <b>Data:</b> Fanaee-T, H. (2013) Bike Sharing [Dataset]. UCI Machine Learning Repository.
  https://doi.org/10.24432/C5W894, licensed under CC BY 4.0. Original publication: Fanaee-T, H. and Gama, J.
  (2014) 'Event labeling combining ensemble detectors and background knowledge', Progress in Artificial
  Intelligence, 2(2-3), pp. 113-127. Derived from Capital Bikeshare system trip-history data, provided under the
  Capital Bikeshare Data License Agreement. This project is not affiliated with, or endorsed by, Capital Bikeshare
  or Lyft. The data was aggregated and normalised by the dataset authors and further transformed in this project.
  <br><b>Limitations:</b> realised rentals are a censored measure of demand (empty or full stations are not
  recorded); only two years of history; no station-level data; growth from 2011 to 2012 is not explained by
  weather and may reflect system expansion, which the data cannot measure.
</footer>"""
    return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width, initial-scale=1'>"
            f"<title>Bike-share demand dashboard</title><style>{CSS}</style>"
            f"<script type='text/javascript'>{get_plotlyjs()}</script></head><body>{body}</body></html>")


def run(daily: pd.DataFrame) -> str:
    config.DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
    path = config.DASHBOARD_DIR / "bike_demand_dashboard.html"
    path.write_text(build(daily), encoding="utf-8")
    return str(path)
