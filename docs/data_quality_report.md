# Phase 3 — Data quality report

All checks are computed by `src/bikeshare/profiling.py` on the unmodified raw files and saved to
`results/dq_checks.csv` (35 checks), `results/dq_column_profile.csv`, `results/dq_missing_hours*.csv`,
`results/dq_denormalisation_test.csv`, `results/dq_apparent_vs_air_temperature.csv`,
`results/dq_anomaly_days.csv` and `results/dq_anomaly_screen_comparison.csv`. Key rules are re-asserted in
`tests/test_data_quality.py`.

## 1. Summary

| Area | Result | Verdict |
|---|---|---|
| Row counts | 731 days; 17,379 hours (as documented in Readme.txt) | OK |
| Date range | 2011-01-01 to 2012-12-31, no duplicate dates or date-hours | OK |
| Missing cells | 0 NaN in either file | OK, but missingness is hidden in other forms (below) |
| `cnt = casual + registered` | 0 violations in both files | OK |
| Daily totals vs hourly sums | equal on all 731 days for `cnt`, `casual` and `registered` | OK |
| Daily weather vs hourly weather | daily values are the mean of hourly values (max difference 5.2e-07) | OK; documents how daily weather was built |
| Calendar fields | `yr`, `mnth` consistent with dates; `workingday` = weekday and not holiday on all days; hourly calendar fields match daily | OK |
| Undocumented codings | `weekday` 0 = Sunday; `season` 1 = winter (Readme.txt is wrong) | Resolved from the data |
| Absent hours | 165 of 17,544 date-hours absent, on 76 days | Treated (cleaning step 10) |
| Impossible values | humidity 0% (22 hours, all 2011-03-10); apparent temperature implausibly low on 2012-08-17 (24 hours) | Treated / flagged |
| Ambiguous zeros | wind speed 0 in 2,180 hours | Kept; cannot be resolved |
| Rare categories | weather situation 4 in 3 hourly rows, never in the daily file | Kept; merged with 3 where needed |
| Unexplained days | 15 days that calendar and weather cannot explain | Flagged, kept; investigated below |
| Normalisation | two conflicting documented formulas | UCI formula chosen on evidence |

## 2. Hidden missingness: 165 absent date-hours

`hour.csv` should have 731 × 24 = 17,544 rows; it has 17,379. The 165 absent date-hours fall on 76 days
(`results/dq_missing_hours_by_day.csv`): 115 in 2011 and 50 in 2012. Eight days account for 91 of them
(2012-10-29: 23 hours; 2011-01-27: 16; 2012-10-30: 13; 2011-01-18: 12; 2011-01-26: 8; 2011-08-28: 7;
2011-02-22 and 2011-08-27: 6 each); 62 days miss a single hour. 98 of the 165 fall between 02:00 and 05:59
(`visuals/dq_absent_hours_by_hour.png`).

**Anomaly or error?** Three pieces of evidence point to "hours in which no rental started" rather than lost
data:

1. No hour in the file has `cnt = 0` (the minimum is 1), although 590 present hours have only 1–3 rentals.
   A system with that many near-empty hours would be expected to have some empty ones; they appear to have
   been omitted by the aggregation rather than written as 0.
2. Absent hours cluster in the lowest-demand hours of the night.
3. Daily totals in `day.csv` equal the sum of the hours present on every day, so nothing is "missing" from the
   daily counts.

The days with many absent hours are different: they coincide with demand collapses (2012-10-29: 22 rentals
all day) and may reflect a system shutdown or data loss. The cause is not documented; it is not asserted here.

**Treatment:** complete the hourly grid with 0 rentals and flag the rows (`flag_hour_imputed`). This is an
assumption labelled as such; it changes no total.

## 3. Impossible or implausible values

| Issue | Evidence | Error or genuine? | Treatment |
|---|---|---|---|
| Humidity exactly 0% | 22 hours, all on 2011-03-10; daily mean 0% that day | **Error.** 0% relative humidity does not occur in outdoor air in this climate; a whole day at 0% indicates a sensor or feed fault | Daily: set to missing, then linearly interpolated (1 day). Hourly: set to missing (hourly weather is not modelled) |
| Apparent temperature > 5 C below air temperature while air temperature > 15 C | 24 hours, all on 2012-08-17 | **Error.** Wind chill does not apply on warm days | Flagged (`flag_atemp_suspect`); `atemp` is not used in any model |
| Apparent temperature > 10 C above air temperature | 13 hours on 2011-07-21/22 | **Plausibly genuine.** Hot, humid hours (heat-index effect) | Kept |
| Wind speed 0 | 2,180 hours | **Ambiguous.** Calm or a missing-value code; cannot be told apart | Kept; limitation noted |
| Weather situation 4 | 3 hours; never in the daily file | **Genuine but rare** | Kept; in daily models code 3 is the worst category |

## 4. Undocumented or conflicting codings

| Field | Finding | Evidence |
|---|---|---|
| `season` | 1 = winter, 2 = spring, 3 = summer, 4 = fall (UCI page), **not** the Readme.txt coding | Season 1 covers Dec–Mar; season starts on 21 Mar, 21 Jun, 23 Sep, 21 Dec in both years |
| `weekday` | 0 = Sunday | 2011-01-01 (a Saturday) is coded 6; holds on all 731 days |
| `holiday` | 21 flagged days; all US federal holidays in the period are flagged; 2 flagged days are not federal (2011-04-15, 2012-04-16) | Consistent with the DC-specific holiday schedule cited in the Readme (DC Emancipation Day falls on 16 April); not independently verified |
| `weathersit` (daily) | equals the rounded mean of the hourly grades on 99.7% of days | Rule not documented; inferred |
| `temp`, `atemp` | Readme ×41 / ×50 vs UCI 47x − 8 / 66x − 16 | UCI formula makes `atemp` whole degrees in 100% of hours (Readme: 7%); in mild, calm hours apparent − air temperature is 0.5 C with UCI formulas vs 3.7 C with Readme formulas |

## 5. Outlier days: genuine business anomalies or data errors?

**Method.** A pure time-series screen (STL with a weekly period, robust z-score of the remainder) flags
85 days at |z| > 5 — weather makes daily rentals heavy-tailed, so it mostly flags ordinary rainy days. The
screen used instead asks *which days calendar and weather together cannot explain*: a log-linear regression
of daily rentals on year, month, day type, temperature (quadratic), humidity, wind and weather situation,
fitted to all 731 days, with residuals scored by a robust z (median and 1.4826 × MAD). |z| > 5 flags
**15 days** (`results/dq_anomaly_screen_comparison.csv`, `results/dq_anomaly_days.csv`,
`visuals/dq_anomaly_days.png`). Hourly weather on each flagged day was then inspected.

| Group | Days (rentals; expected) | Evidence in the data | Classification |
|---|---|---|---|
| System-wide collapse with many absent hours | 2012-10-29 (22; 1,734), 2012-10-30 (1,096; 3,523), 2011-01-27 (431; 1,463) | 23, 13 and 16 absent hours. The dataset authors labelled 2012-10-30 "Sandy" after a web search (Fanaee-T and Gama, 2014); 2011-01-27 is recorded as *clear* weather all day | **Genuine disruption (external event or shutdown)**, cause not verified in this project; the weather record for 2011-01-27 does not reflect it |
| Christmas and New Year period | 2011-12-24, 2011-12-25, 2012-12-24, 2012-12-25, 2012-12-26, 2012-12-29, 2011-01-02 | Holiday-period days; the model has one generic holiday flag and no "holiday week" effect | **Genuine calendar effect** the model does not capture |
| Daily weather grade understates the rain | 2011-03-06 (605; 1,664), 2011-08-27 (1,115; 2,745) | Graded 2 (mist) for the day, but 8 and 7 daytime hours (07:00–20:59) of rain or snow in the hourly data | **Measurement granularity**: averaging hides a wet day. Counts are genuine |
| Daily weather grade overstates the rain | 2011-12-06, 2011-03-31, 2012-02-11 (higher than expected) | Graded 3 (rain/snow) for the day, but only 6–9 of 14 daytime hours wet | **Measurement granularity**, counts genuine |

**Treatment.** No day is deleted: these are real rentals and an operator faces such days. The days are
flagged (`flag_anomaly`). The main weather-sensitivity model (BQ2) excludes them, because they would bias the
weather coefficients for reasons unrelated to weather, and a sensitivity run with all 731 days is reported
beside it. The forecasting backtest (BQ3) keeps all days, because a forecast used in operations has to live
with them.

## 6. Structural issues (not errors, but they limit conclusions)

- **Growth.** 2012 rentals are far above 2011 in every month (BQ1). A year term in the regression absorbs it;
  its cause (stations, fleet, membership) is not in the data.
- **Two years only.** Annual seasonality is seen twice; the forecasting models are specified on 2011 alone and
  evaluated on 2012.
- **Censored demand.** Rentals are the demand that was served, not the demand that existed.
- **Day-type balance.** 500 working days, 210 weekend days and 21 holidays (`daily_clean.csv`); holiday
  estimates therefore have wide confidence intervals.

## 7. Data-quality checks carried into tests

`tests/test_data_quality.py` fails the build if any of these change: checksums, row counts, date range, keys,
`cnt` identity, daily/hourly reconciliation, number of absent hours and days, weekday/season codings, the
UCI de-normalisation test, row and total preservation through cleaning, and complete model inputs.
