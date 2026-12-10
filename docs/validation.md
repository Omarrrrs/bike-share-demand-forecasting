# Phase 9 — Validation and quality assurance

Three layers of validation:

1. **Rule checks inside the pipeline** — `results/dq_checks.csv` (35 checks), the cleaning audit, and the
   cross-tool comparison, which raises an error and stops the build if any headline number does not match.
2. **Independent re-computation** with different tools — `results/cross_validation.csv` (35 numbers).
3. **Automated tests** — `pytest tests/` (25 tests) re-assert data rules, headline metrics and the
   backtest design from the saved outputs.

## 1. Checklist

| Check | What was verified | Result | Evidence |
|---|---|---|---|
| Row counts | 731 days; 17,379 hourly rows; clean hourly grid 17,544 = 731 × 24 | Pass | `dq_checks.csv`, `cleaning_audit.csv`, `test_row_counts_and_date_range` |
| Aggregated totals | Σ cnt, Σ casual, Σ registered identical in raw daily, raw hourly, clean daily and clean hourly (3,292,679 / 620,017 / 2,672,662) | Pass | `cleaning_before_after.csv`, `test_cleaning_preserves_rows_and_totals` |
| Reconciliation | Daily totals equal the sum of hourly rows on all 731 days (pandas and SQL) | Pass | `dq_checks.csv`, `cross_validation.csv` |
| Join cardinality | Hourly → daily calendar join validated `many_to_one`; row count unchanged (17,544 before and after) | Pass | `cleaning.py` step 11 |
| Duplicates | 0 duplicate dates, 0 duplicate date-hours | Pass | `test_no_duplicate_keys_or_nan` |
| Missing values | 0 NaN; hidden missingness found and treated: 165 absent hours, 1 day / 22 hours with 0% humidity; model inputs complete | Pass | `test_daily_model_inputs_complete` |
| Metric definitions | Casual share and hourly share are ratios of sums; WAPE and bias use Σ actual over the same rows as the errors; MAE / WAPE / bias / coverage unit-tested on toy data | Pass | `metrics.py`, `test_metrics.py` |
| Date boundaries | Data 2011-01-01 to 2012-12-31; 49 origins from 2011-12-31 to 2012-12-01; no forecast target after 2012-12-31; selection targets ≤ 2012-06-30; hold-out origins ≥ 2012-06-30 | Pass | `test_backtest_design` |
| Look-ahead leakage | For every backtest row: training ends at the origin, target date > origin, h = target − origin | Pass | `test_backtest_has_no_look_ahead` |
| Selection leakage | ETS / SARIMA specifications chosen on 2011 only; model chosen on the selection window only; observed-weather models excluded from selection | Pass | `bq3_spec_selection_2011.csv`, `test_selection_used_only_the_selection_window` |
| Filtering logic | Only filter in the analysis: 15 flagged days excluded from the main BQ2 regression (716 = 731 − 15), with an all-days run reported | Pass | `test_regression_sample_excludes_flagged_days`, `bq2_sensitivity_total.csv` |
| Units | Temperature in C via the UCI formula (evidence-based); humidity in %; wind in dataset units (unit undocumented, stated wherever used); counts are rentals, not riders | Pass, with stated limitation | `docs/data_dictionary.md` |
| Denominators | YoY growth uses full-year totals (365 vs 366 days: per-day averages also reported); peak share uses all rentals of the day type; WAPE uses Σ actual of the evaluated rows | Pass | `bq1_yearly_totals.csv` |
| Statistical assumptions | Residual autocorrelation (Durbin–Watson 1.30; Ljung–Box p < 0.001) and heteroscedasticity (Breusch–Pagan p < 0.001) → HAC standard errors; non-normal residuals (Jarque–Bera p < 0.001) → CIs rely on large-sample theory (n = 716); collinearity of temperature with month (VIF about 12) noted; sensitivity specifications agree on direction and approximate size | Addressed, limitations stated | `bq2_model_fit.csv`, `bq2_vif.csv` |
| Forecast intervals | Selected model's 80% interval covers 77.6% of hold-out days (1–14 days ahead), slightly under the nominal level; calibrated empirical interval covers 84.8% | Reported | `bq3_interval_calibration.csv` |
| Reproducibility | Whole pipeline rebuilt from an empty `results/`, `visuals/`, `dashboards/` and `data/processed/`; all result CSVs byte-identical between two clean runs (SHA-256) | Pass | see section 3 |

## 2. Independent cross-tool re-computation (`results/cross_validation.csv`)

The primary values come from the pandas / statsmodels pipeline. The independent values are computed by
`src/bikeshare/crosscheck.py`, which does **not** use the cleaning, metrics or forecasting code:

- **SQL** (sqlite3, in memory) on the raw CSV files loaded with the `csv` module;
- **NumPy re-implementation** of the backtest windows and the two benchmark forecasts from the raw CSV;
- **NumPy re-scoring** of the saved forecasts of the selected model;
- **NumPy least squares** on a regression design matrix rebuilt by hand from the raw CSV.

Tolerance: exact for counts; 0.05 percentage points for values published rounded to 1–2 decimals; 1e-6 for
regression coefficients.

| Headline number | Primary | Independent | Method | Match |
|---|---|---|---|---|
| Total rentals 2011 | 1,243,103 | 1,243,103 | SQL | yes |
| Total rentals 2012 | 2,049,576 | 2,049,576 | SQL | yes |
| YoY growth 2012 vs 2011 | 64.88% | 64.876% | SQL | yes |
| Casual share of rentals 2012 | 18.19% | 18.187% | SQL | yes |
| Casual share of rentals 2011–2012 | 18.830% | 18.830% | SQL | yes |
| Days where daily total ≠ hourly sum | 0 | 0 | SQL | yes |
| Rows in hourly table | 17,379 | 17,379 | SQL | yes |
| Working days: share of rentals in peak hours | 52.7% | 52.685% | SQL | yes |
| Working days: busiest-hour share | 11.43% | 11.434% | SQL | yes |
| Non-working days: share of rentals in peak hours | 63.1% | 63.136% | SQL | yes |
| Non-working days: busiest-hour share | 8.61% | 8.608% | SQL | yes |
| Regression (total): year-2012 coefficient | 0.458912 | 0.458912 | NumPy lstsq | yes |
| Regression (total): temperature slope at 20 C | 0.006276 | 0.006276 | NumPy lstsq | yes |
| Regression (total): rain/snow coefficient | −0.810495 | −0.810495 | NumPy lstsq | yes |
| Regression (total): observations | 716 | 716 | NumPy lstsq | yes |
| Seasonal naive, hold-out, days 1–14: MAE / WAPE | 1,061.19 / 16.61% | 1,061.19 / 16.61% | NumPy re-implementation | yes |
| Seasonal naive, hold-out, days 15–28: MAE / WAPE | 1,211.36 / 19.68% | 1,211.36 / 19.68% | NumPy re-implementation | yes |
| 28-day average, hold-out, days 1–14: MAE / WAPE | 899.12 / 14.07% | 899.12 / 14.07% | NumPy re-implementation | yes |
| 28-day average, hold-out, days 15–28: MAE / WAPE | 1,090.49 / 17.72% | 1,090.49 / 17.72% | NumPy re-implementation | yes |
| Selected model (ETS), hold-out, days 1–14: MAE / WAPE / bias | 924.15 / 14.46% / +1.53% | 924.15 / 14.46% / +1.53% | NumPy re-scoring | yes |
| Selected model (ETS), hold-out, days 15–28: MAE / WAPE / bias | 1,079.08 / 17.53% / +5.39% | 1,079.08 / 17.53% / +5.39% | NumPy re-scoring | yes |
| Selected model (ETS), all 2012, days 1–14: MAE / WAPE / bias | 912.88 / 15.83% / −0.44% | 912.88 / 15.83% / −0.44% | NumPy re-scoring | yes |
| Selected model (ETS), all 2012, days 15–28: MAE / WAPE / bias | 1,057.47 / 18.24% / −0.97% | 1,057.47 / 18.24% / −0.97% | NumPy re-scoring | yes |

**35 of 35 numbers match.** The build fails if any does not.

What this does and does not prove: the SQL and NumPy checks confirm the aggregations, the regression
estimates, the backtest windows and the accuracy metrics. The ETS and SARIMA forecasts themselves come from
statsmodels and are re-scored, not re-fitted with a second library; their correctness rests on the
leakage tests, the benchmark re-implementation (which shares the same windows) and the plausibility of
their errors relative to the benchmarks.

## 3. Reproducibility record

| Step | Command | Outcome |
|---|---|---|
| Clean rebuild 1 | delete `results/ visuals/ dashboards/ data/processed/ data/sample/`; `python run_all.py --screenshots` | completed; 35/35 cross-checks matched |
| Clean rebuild 2 | same again | completed; every file in `results/`, `data/processed/` and `data/sample/`, every matplotlib chart in `visuals/` and the dashboard HTML byte-identical to rebuild 1 (SHA-256) |
| Tests | `pytest tests/` after rebuild 2 | 25 passed |

The two dashboard screenshots (`visuals/dashboard_*.png`) are taken by headless Chrome and are not compared
byte for byte (browser rendering is not guaranteed to be bit-stable); they were inspected visually.

Random elements are seeded (block bootstrap: seed 42). statsmodels optimisers are deterministic for a given
input and library version; results may differ in the last decimals with other library versions, which is why
`requirements.txt` pins exact versions.

## 4. Errors caught by validation during the project

- **Readme season coding.** The documented coding (1 = spring) contradicted the calendar; caught by the
  season-month check and corrected to the UCI coding before any seasonal chart was drawn.
- **Hidden missing hours.** "No missing values" (UCI page) was true only for cells; the grid check found
  165 absent date-hours, which would otherwise have inflated hourly averages.
- **Weekday confounding in horizon accuracy.** All origins are Saturdays, so accuracy by single horizon day
  mixed horizon and weekday effects; accuracy by horizon is therefore reported by forecast week.
