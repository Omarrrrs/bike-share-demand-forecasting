# Methodology

## 1. Approach and tools

| Stage | What is done | Code |
|---|---|---|
| Integrity | SHA-256 of raw files checked against `data/raw/SHA256SUMS.txt` | `io.py` |
| Profiling (Phase 3) | 35 rule checks, column profiles, absent-hour grid, de-normalisation tests, anomaly screen | `profiling.py` |
| Cleaning (Phase 4) | Plan in `docs/cleaning_log.md`; audited operations, no deletions | `cleaning.py` |
| Modelling (Phase 5) | Two analysis tables: daily (731 rows, grain = day) and hourly (17,544 rows, grain = date-hour, complete grid). Calendar attributes are columns of these tables; a separate calendar dimension or star schema would add complexity without benefit at this size | `cleaning.py` |
| BQ1 patterns | Aggregations, growth, STL decomposition | `patterns.py` |
| BQ2 sensitivity | Log-linear regression with HAC standard errors | `sensitivity.py` |
| BQ3 forecasting | Rolling-origin backtest of 7 methods | `forecasting.py`, `metrics.py` |
| BQ4 rebalancing | Hourly shares, peak windows, busiest-hour percentiles | `rebalancing.py` |
| Validation | SQL (sqlite3) and NumPy re-computation; pytest | `crosscheck.py`, `tests/` |
| Dashboard | Self-contained plotly HTML | `dashboard.py` |

Python 3.12 with pandas, NumPy, SciPy, statsmodels, scikit-learn, matplotlib and plotly (exact versions in
`requirements.txt`). One command rebuilds every result, chart and the dashboard from `data/raw/`:
`python run_all.py` (about 2 minutes, most of it the forecasting backtest). `--screenshots` also saves PNG
screenshots of the dashboard and `--report` also builds the report PDF; both need Google Chrome.

## 2. BQ1 — Demand patterns

- **Growth:** annual, half-year and monthly year-on-year growth of rentals, by user type.
- **Weekly and intraday profiles:** mean rentals per day by weekday and year; mean rentals per hour by
  hour, day class (working / non-working) and year. Absent hours count as 0 (cleaning step 10).
- **Casual share:** ratio of sums (Σ casual / Σ cnt), not a mean of daily ratios, so busy days weigh more.
- **Seasonal strength:** STL decomposition (period 7, robust) of each daily series; weekly seasonal
  strength = max(0, 1 − Var(remainder) / Var(seasonal + remainder)) and the analogous trend strength
  (0 = no visible weekly cycle, 1 = cycle dominates the noise). This shows whether the weekly cycle is visible in the *total*, which
  matters for forecasting.

## 3. BQ2 — Weather and calendar sensitivity

**Model (main specification):**

    log(rentals) = year + month + day type + T + T^2 + humidity + wind + weather situation + error

- `T` = daily mean air temperature − 20 C, so the `T` coefficient is the slope at 20 C and `T²` captures
  curvature (H3). Humidity per 10 percentage points; wind per 10 dataset units.
- Day type: working day (reference), weekend, public holiday. Weather situation: clear (reference),
  mist/cloudy, light rain or snow.
- Fitted separately for total, casual and registered rentals (H2: are casual users more weather-sensitive?).
- The log link makes coefficients multiplicative: % effect = 100 × (exp(b) − 1). Effects are therefore
  relative to the level of demand and comparable between user types of very different size.
- **Year and month controls** absorb growth and the seasonal cycle, so weather terms are compared *within*
  month and year. This is conservative: some genuine weather effect is absorbed by the month terms.
- **Standard errors:** HAC (Newey–West, 7 lags), because residuals are autocorrelated (Durbin–Watson 1.30,
  Ljung–Box p < 0.001 at lag 7) and heteroscedastic (Breusch–Pagan p < 0.001). OLS point estimates remain
  unbiased under these conditions; HAC corrects the uncertainty.
- **Temperature peak:** vertex of the quadratic, T* = 20 − b₁ / (2 b₂), with a delta-method 95% CI.
- **Sample:** 716 days (15 flagged days excluded); a run with all 731 days is reported.
- **Sensitivity specifications:** season instead of month controls; linear instead of quadratic
  temperature; calendar only (no weather). Results: `results/bq2_sensitivity_total.csv`.
- **Diagnostics:** R², AIC, Durbin–Watson, Ljung–Box, Breusch–Pagan, Jarque–Bera
  (`results/bq2_model_fit.csv`); variance inflation factors (`results/bq2_vif.csv`). The VIF of the
  temperature term (about 12) reflects its overlap with the month terms; the coefficient's CI is reported
  accordingly.
- **Interpretation rule:** coefficients are *associations* in observational data. Weather is not randomly
  assigned; it correlates with unobserved factors (events, tourism, daylight). No causal language.

## 4. BQ3 — Forecasting backtest

### Design (rolling origin, expanding window; Hyndman and Athanasopoulos, 2021, sec. 5.10)

| Element | Choice | Reason |
|---|---|---|
| Forecast target | Daily total rentals | Staffing and maintenance plans are daily |
| Horizon | 1–28 days (reported as 1–14 and 15–28) | Business asks for 2 and 4 weeks ahead |
| Origins | Every 7 days from 2011-12-31 to 2012-12-01 (49 origins), all Saturdays | Weekly planning cycle; whole 2012 evaluated |
| Training window | Expanding: all days up to and including the origin | Uses all available history, as in operation |
| Specification search | ETS form and SARIMA orders chosen by AIC on 2011 only | Keeps 2012 untouched for evaluation |
| Model selection | Lowest WAPE (days 1–14) among deployable models, on the 23 origins whose horizon ends by 2012-06-30 | Selection window |
| Reported accuracy | The 23 origins from 2012-06-30 (hold-out); full 2012 also shown | Accuracy is not measured on the data used to choose the model |

Because every origin is a Saturday, a given horizon day always falls on the same weekday. Accuracy by single
horizon day therefore mixes horizon and weekday effects; it is summarised by forecast week instead
(`results/bq3_error_by_horizon_week.csv`).

### Candidate models (fixed in advance)

| Model | Family | Description | Intervals |
|---|---|---|---|
| Seasonal naive | Benchmark | Repeat the last observed week | Normal, σ from weekly differences, widening by week |
| 28-day moving average | Benchmark | Mean of the last 28 days, flat | Normal, σ of one-step errors |
| ETS | Calendar-only | Exponential smoothing with additive error and weekly seasonality; form ETS(A,N,A) chosen by AIC among (A,N,A), (A,A,A), (A,Ad,A) | Model-based |
| SARIMA | Calendar-only | On log rentals, (1,1,1)(1,1,1)₇ chosen by AIC among 18 candidates, with a holiday regressor | Model-based on log scale, back-transformed (median forecast) |
| Regression (calendar) | Calendar-only | OLS on log rentals: linear trend, annual Fourier terms (K = 2), weekday dummies, holiday flag | Empirical residual quantiles |
| SARIMA + weather | Upper bound | SARIMA plus *observed* temperature, temperature², humidity, wind and weather situation of the target days | Model-based |
| Regression + weather | Upper bound | Calendar regression plus the same observed weather terms | Empirical residual quantiles |

Calendar-only models are **deployable**: holidays and weekdays are known in advance (future holidays come from
the US federal calendar when beyond the data). Weather models use the weather that actually occurred, which is
never known 1–4 weeks ahead; they show the best accuracy that perfect weather forecasts could deliver and are
labelled "upper bound" everywhere.

### Accuracy measures (`metrics.py`; Hyndman and Athanasopoulos, 2021, sec. 5.8–5.9)

- **MAE** (rentals per day) — scale-dependent, easy to explain.
- **WAPE** = Σ|e| / Σ y — the headline: a share of volume, robust to low days, unlike MAPE. sMAPE is avoided
  (Hyndman and Koehler, 2006).
- **Bias** = Σ e / Σ y — systematic over- (+) or under- (−) forecasting.
- **MASE** — MAE divided by the in-sample MAE of the weekly seasonal-naive method (Hyndman and Koehler, 2006).
- **Coverage** of 80% and 95% intervals and mean 80% interval width.

### Comparing models

Per-origin MAE (days 1–14) differences between the selected model and (a) the best benchmark and (b) the two
weather upper bounds, with a moving-block bootstrap 95% CI (block length 2, 5,000 resamples) because
overlapping origins are correlated (`results/bq3_model_comparison_bootstrap.csv`).

### Interval calibration

The selected model's own intervals are checked for coverage. Empirical intervals are also built: quantiles of
log(actual / forecast) by forecast week, estimated on the selection window and applied to the hold-out
(`results/bq3_interval_calibration.csv`). The forward forecast for January 2013 uses quantiles from all 2012
backtest errors.

## 5. BQ4 — Rebalancing profile

- **Hourly share** of a day type's rentals = Σ rentals in hour h / Σ rentals of that day type (2011–2012,
  ratio of sums).
- **Peak hour:** share ≥ 1.5 × 1/24 (1.5 times a flat profile). The threshold is a transparent planning rule,
  not a statistical estimate; the results show the share of demand it captures.
- **Peak-hour load:** for each 2012 day, the rentals in its busiest hour; median, 90th percentile and maximum by
  season and day class. The 90th percentile is a planning level that is exceeded on about 1 day in 10.
- Limitation: system-wide data identifies *when* pressure peaks, not *where*; station-level imbalance cannot be
  measured.

## 6. Assumptions (all labelled where used)

1. UCI de-normalisation formulas are correct (evidence in `docs/data_dictionary.md`).
2. Absent hours had zero rentals.
3. Weather recorded by one third-party source represents the city.
4. Rentals approximate demand (censoring at empty/full stations is ignored).
5. The 2012 pattern is representative of future years for forecasting purposes.
6. US federal holidays plus DC-specific dates approximate the future holiday calendar.

## 7. Validation strategy

See `docs/validation.md`: rule-based checks, reconciliation of totals, join cardinality, metric
definitions, leakage checks on the backtest, independent re-computation of headline numbers in SQL and NumPy,
and pytest.

## References

- Hyndman, R.J. and Athanasopoulos, G. (2021) *Forecasting: principles and practice*. 3rd edn. OTexts. Available at: https://otexts.com/fpp3/ (Accessed: 10 December 2026).
- Hyndman, R.J. and Koehler, A.B. (2006) 'Another look at measures of forecast accuracy', *International Journal of Forecasting*, 22(4), pp. 679-688. Available at: https://doi.org/10.1016/j.ijforecast.2006.03.001.
