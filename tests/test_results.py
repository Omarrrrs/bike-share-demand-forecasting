"""Headline numbers and forecasting design: recomputed independently and checked for leakage."""
import numpy as np
import pandas as pd
import pytest

from bikeshare import config


def test_yoy_growth_and_casual_share(raw_day, results):
    tot = raw_day.groupby("yr")[["cnt", "casual"]].sum()
    growth = 100 * (tot.loc[1, "cnt"] / tot.loc[0, "cnt"] - 1)
    yoy = results("bq1_yoy_growth.csv").set_index("segment")
    assert yoy.loc["total", "growth_pct"] == pytest.approx(growth, abs=0.01)
    yearly = results("bq1_yearly_totals.csv").set_index("year")
    assert yearly.loc[2012, "casual_share_pct"] == pytest.approx(100 * tot.loc[1, "casual"] / tot.loc[1, "cnt"], abs=0.01)


def test_peak_hour_share(raw_hour, results):
    win = results("bq4_peak_windows.csv")
    win = win[win["period"] == "2011-2012"].set_index("day_class")
    for wd, cls in ((1, "Working day"), (0, "Non-working day")):
        s = raw_hour[raw_hour["workingday"] == wd].groupby("hr")["cnt"].sum()
        share = s / s.sum()
        peak = share[share >= config.PEAK_MULTIPLIER / 24]
        assert win.loc[cls, "share_of_daily_rentals_in_peak_pct"] == pytest.approx(100 * peak.sum(), abs=0.05)
        assert win.loc[cls, "n_peak_hours"] == len(peak)


def test_backtest_has_no_look_ahead(results):
    bt = results("bq3_backtest_forecasts.csv", parse_dates=["origin", "train_end", "date"])
    assert (bt["train_end"] == bt["origin"]).all()
    assert (bt["date"] > bt["train_end"]).all()
    assert ((bt["date"] - bt["origin"]).dt.days == bt["h"]).all()
    assert bt["h"].between(1, config.HORIZON).all()


def test_backtest_design(results):
    bt = results("bq3_backtest_forecasts.csv", parse_dates=["origin", "date"])
    sel = results("bq3_selected_model.csv").iloc[0]
    assert bt["origin"].nunique() == sel["n_origins"] == 49
    assert bt["date"].max() <= pd.Timestamp("2012-12-31")
    hold = bt[bt["window"] == "holdout"]
    assert (hold["origin"] >= config.SELECTION_END).all()
    selection = bt[bt["window"] == "selection"]
    assert (selection["date"] <= config.SELECTION_END).all()
    # every model forecasts the same origin-days, so comparisons are like for like
    counts = bt.groupby("model").size()
    assert counts.nunique() == 1


def test_selected_model_rescored_with_numpy(results):
    sel = results("bq3_selected_model.csv").iloc[0]["selected_model"]
    bt = results("bq3_backtest_forecasts.csv")
    g = bt[(bt["model"] == sel) & (bt["window"] == "holdout") & bt["h"].between(1, 14)]
    e = g["yhat"].to_numpy() - g["y"].to_numpy()
    met = results("bq3_backtest_metrics.csv")
    row = met[(met["model"] == sel) & (met["window"] == "holdout") & (met["horizon"] == "1-14")].iloc[0]
    assert row["MAE"] == pytest.approx(np.abs(e).mean(), rel=1e-6)
    assert row["WAPE"] == pytest.approx(np.abs(e).sum() / g["y"].sum(), abs=1e-5)


def test_selection_used_only_the_selection_window(results):
    met = results("bq3_backtest_metrics.csv")
    sel = results("bq3_selected_model.csv").iloc[0]
    cand = met[(met["window"] == "selection") & (met["horizon"] == "1-14")
               & (met["family"] != "Observed-weather upper bound")]
    assert cand.sort_values("WAPE").iloc[0]["model"] == sel["selected_model"]


def test_regression_sample_excludes_flagged_days(results):
    n_flagged = len(results("dq_anomaly_days.csv"))
    fit = results("bq2_model_fit.csv").set_index(["model", "spec"])
    assert fit.loc[("total", "main"), "n"] == 731 - n_flagged
    assert fit.loc[("total", "main_all_days"), "n"] == 731


def test_cross_tool_validation_all_match(results):
    cv = results("cross_validation.csv")
    assert len(cv) >= 20
    assert cv["match"].all()


def test_dashboard_is_self_contained_and_small():
    path = config.DASHBOARD_DIR / "bike_demand_dashboard.html"
    text = path.read_text(encoding="utf-8")
    assert path.stat().st_size < 10 * 1024 * 1024
    assert "<script src=" not in text.replace(" ", "")  # plotly.js embedded inline, works offline
    assert "Plotly.newPlot" in text
