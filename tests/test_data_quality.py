"""Data-quality rules for the raw files and the cleaned analysis tables (Phases 3-5)."""
import numpy as np
import pandas as pd

from bikeshare import config, io


def test_raw_checksums_match():
    assert io.verify_checksums()["match"].all()


def test_row_counts_and_date_range(raw_day, raw_hour):
    assert len(raw_day) == 731
    assert len(raw_hour) == 17_379
    assert raw_day["dteday"].min() == pd.Timestamp("2011-01-01")
    assert raw_day["dteday"].max() == pd.Timestamp("2012-12-31")


def test_no_duplicate_keys_or_nan(raw_day, raw_hour):
    assert not raw_day["dteday"].duplicated().any()
    assert not raw_hour.duplicated(["dteday", "hr"]).any()
    assert raw_day.isna().sum().sum() == 0 and raw_hour.isna().sum().sum() == 0


def test_total_equals_casual_plus_registered(raw_day, raw_hour):
    for df in (raw_day, raw_hour):
        assert (df["cnt"] == df["casual"] + df["registered"]).all()


def test_daily_totals_reconcile_with_hourly(raw_day, raw_hour):
    h = raw_hour.groupby("dteday")[["cnt", "casual", "registered"]].sum()
    d = raw_day.set_index("dteday")[["cnt", "casual", "registered"]]
    pd.testing.assert_frame_equal(h.loc[d.index], d, check_dtype=False)


def test_absent_hours_quantified(raw_hour, results):
    miss = results("dq_missing_hours.csv")
    assert len(miss) == 731 * 24 - len(raw_hour) == 165
    assert miss["date"].nunique() == 76


def test_calendar_coding(raw_day):
    # weekday: 0 = Sunday (2011-01-01 was a Saturday and is coded 6)
    assert ((raw_day["dteday"].dt.dayofweek + 1) % 7 == raw_day["weekday"]).all()
    rule = ((~raw_day["weekday"].isin([0, 6])) & (raw_day["holiday"] == 0)).astype(int)
    assert (rule == raw_day["workingday"]).all()
    # season 1 = winter (UCI page coding), not spring as Readme.txt says
    assert set(raw_day.loc[raw_day["season"] == 1, "mnth"]) == {12, 1, 2, 3}


def test_uci_denormalisation_recovers_whole_numbers(raw_hour):
    atemp = raw_hour["atemp"] * config.ATEMP_SCALE + config.ATEMP_OFFSET
    assert (np.abs(atemp - atemp.round()) < 0.05).mean() > 0.999
    readme = raw_hour["atemp"] * config.README_ATEMP_SCALE
    assert (np.abs(readme - readme.round()) < 0.05).mean() < 0.2


def test_cleaning_preserves_rows_and_totals(raw_day, raw_hour, daily, hourly):
    assert len(daily) == 731
    assert len(hourly) == 731 * 24
    for c in ("cnt", "casual", "registered"):
        assert daily[c].sum() == raw_day[c].sum() == hourly[c].sum() == raw_hour[c].sum()
    assert hourly["flag_hour_imputed"].sum() == 165
    assert (hourly.loc[hourly["flag_hour_imputed"] == 1, "cnt"] == 0).all()


def test_daily_model_inputs_complete(daily):
    cols = ["temp_c", "hum_pct", "wind", "weathersit", "day_type", "cnt"]
    assert daily[cols].isna().sum().sum() == 0
    assert daily["flag_hum_interpolated"].sum() == 1
    assert daily["temp_c"].between(-10, 40).all()
    assert daily["hum_pct"].between(1, 100).all()


def test_cleaning_audit_has_no_row_deletions(results):
    audit = results("cleaning_audit.csv")
    assert (audit["rows_after"] >= audit["rows_before"]).all()
    ba = results("cleaning_before_after.csv")
    assert (ba.loc[ba["measure"].str.startswith("sum of"), "difference"] == 0).all()


def test_all_profiling_checks_pass(results):
    assert results("dq_checks.csv")["passed"].all()
