# Bike-Share Demand: Patterns, Weather Sensitivity and Forecasting

Daily demand forecasts 2 to 4 weeks ahead, hourly rebalancing profiles and an offline interactive dashboard, built on two years of Capital Bikeshare (Washington, D.C.) data.

![Dashboard overview](visuals/dashboard_overview.png)

**Interactive dashboard:** [`dashboards/bike_demand_dashboard.html`](dashboards/bike_demand_dashboard.html) is a single self-contained file (plotly.js embedded, works offline). Download it and open it in a browser, or serve it with GitHub Pages. Design brief: [`docs/dashboard_spec.md`](docs/dashboard_spec.md).

**Full report:** [`reports/final_report.pdf`](reports/final_report.pdf)

## At a glance

| | |
|---|---|
| **Business problem** | An operations-planning team needs daily demand forecasts 1 to 4 weeks ahead (staffing, maintenance windows, fleet availability) and hourly demand profiles (rebalancing). |
| **Scenario** | Independently formulated on a public dataset. No organisation commissioned this work. |
| **Tools** | Python 3.12, pandas, statsmodels (decomposition, ETS, SARIMA, OLS), scikit-learn, plotly, pytest |
| **Dataset** | UCI Bike Sharing: 731 days and 17,379 hours of Capital Bikeshare rentals, 2011-2012, with weather and calendar fields (CC BY 4.0) |
| **Top recommendation** | Plan staffing and maintenance on the calendar-only ETS forecast with calibrated intervals; treat weather as a short-notice adjustment, not a planning input. |

### Key findings

1. **Strong growth.** Total rentals rose from 1,243,103 (2011) to 2,049,576 (2012), +64.88%. Registered rentals grew +68.38% and casual +50.76%. Growth is system-level and is not separated from weather by this data alone.
2. **Two different weekly rhythms.** Casual riders made 30.6% of rentals on non-working days in 2012 against 12.9% on working days (2011: 33.3% and 13.8%).
3. **Temperature has an interior optimum.** In a log-linear regression with calendar and trend controls (n = 716 days), the fitted daily demand peaks at about 21.5 C (95% CI 19.8 to 23.3 C). Light rain or snow is associated with roughly 55.5% lower demand than clear days at the same temperature and calendar position (model-based estimate, association not causation).
4. **Forecast accuracy.** On a rolling-origin backtest over 2012 (hold-out origins only), the selected calendar-only ETS model has a WAPE of 14.46% for days 1-14 (MAE 924 rentals) and 17.53% for days 15-28. Using observed weather as an upper bound lowers 1-14 day WAPE to 10.62% (regression), which is not available at decision time.
5. **No clear winner among simple models.** A 28-day moving average scores 14.07% WAPE for days 1-14, and the bootstrap difference to ETS (mean MAE difference 25.0, 95% CI -41.9 to 100.4) includes zero. ETS was chosen by a pre-declared rule on the earlier selection window, not because it beat every alternative on the hold-out.
6. **Rebalancing windows are concentrated.** On working days, 52.7% of rentals fall in six peak hours (07:00-08:59 and 16:00-19:59), 90.5% of them registered users; the busiest hour is 17:00 (11.43% of daily rentals). On non-working days, 63.1% fall in 11:00-18:59.

Headline numbers are re-computed independently (SQL via sqlite3 and NumPy least squares) in [`results/cross_validation.csv`](results/cross_validation.csv) and [`docs/validation.md`](docs/validation.md).

## Business problem and objectives

A city bike-share operator must staff depots, schedule maintenance and keep bikes available where demand occurs. Demand swings with season, weekday, time of day and weather, and grew sharply across the two years observed.

Objectives:

- Quantify growth, weekly and intraday patterns, and differences between casual and registered users.
- Estimate how strongly daily demand is associated with weather and calendar conditions.
- Build and honestly evaluate forecasts at 14 and 28 days, with prediction intervals.
- Define peak windows and their share of daily demand to inform rebalancing capacity.

Stakeholders: operations manager, fleet and rebalancing lead, finance (revenue planning).

## Business questions

1. **Patterns:** How did demand grow, and what weekly and hourly seasonality exists for casual versus registered users?
2. **Sensitivity:** How strongly is daily demand associated with temperature, humidity, wind, weather situation, holidays and working days, controlling for trend and season?
3. **Forecasting:** How accurately can daily demand be forecast 14 and 28 days ahead, given that weather is not known that far in advance (calendar-only is the deployable model; observed weather is an upper bound)?
4. **Rebalancing:** What are the peak hours by day type and season, and what share of daily demand do they carry?

## Data and source

- **Dataset:** Fanaee-T, H. (2013) *Bike Sharing* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5W894
- **Content:** Hourly and daily rental counts (casual, registered, total) for the Capital Bikeshare system, Washington, D.C., 1 January 2011 to 31 December 2012, aggregated by the dataset authors from trip records, with weather (Freemeteo) and holiday (DC government schedule) fields. Rows are rentals aggregated by hour or day, not people.
- **Licence:** CC BY 4.0. The upstream trip data is subject to the Capital Bikeshare Data License Agreement; this project is not affiliated with or endorsed by Capital Bikeshare or Lyft. See [`data/README.md`](data/README.md) for provenance, licence interpretation and attribution, and [`docs/data_provenance.md`](docs/data_provenance.md).
- **Known limits:** only two years (yearly seasonality rests on two cycles); 165 of 17,544 possible date-hours are absent from `hour.csv`; weather is normalised and from a single unspecified station.

## Methodology (short)

Full detail in [`docs/methodology.md`](docs/methodology.md).

1. Profile the raw data and write a cleaning plan before changing anything; keep an audit trail ([`docs/data_quality_report.md`](docs/data_quality_report.md), [`docs/cleaning_log.md`](docs/cleaning_log.md)).
2. Reverse the weather normalisation and test the alternative formulas documented for the dataset ([`results/dq_denormalisation_test.csv`](results/dq_denormalisation_test.csv)).
3. Describe patterns (yearly totals, day-of-week and hourly profiles, seasonal strength).
4. Fit log-linear OLS models for weather and calendar sensitivity, with a quadratic temperature term, diagnostics and robustness specifications.
5. Backtest forecasts with a rolling origin: seasonal-naive and moving-average benchmarks, ETS, SARIMA, and calendar regression; weather-aware variants are reported only as an upper bound. Model choice uses an earlier selection window; the 2012 second half is held out. Intervals are checked for coverage and recalibrated.
6. Derive hourly peak windows by day type and season.
7. Cross-check headline numbers with independent implementations; run pytest tests on data-quality rules and metrics.

## Key charts

| | |
|---|---|
| ![Daily trend](visuals/bq1_daily_trend.png) | ![Hourly profile](visuals/bq1_hourly_profile.png) |
| Daily demand and growth, 2011-2012 | Hourly profile by user type and day type |
| ![Temperature effect](visuals/bq2_temperature_effect.png) | ![Backtest accuracy](visuals/bq3_backtest_accuracy.png) |
| Temperature response and fitted optimum | Backtest accuracy by model |
| ![Forecast vs actual](visuals/bq3_forecast_vs_actual_2012.png) | ![Hour by weekday heatmap](visuals/bq4_hour_dow_heatmap.png) |
| Forecast against actual, 2012 | Demand by hour and weekday |

## Recommendations

Estimates below are findings from this dataset only; no cost or revenue impact is claimed.

| Priority | Action | Evidence |
|---|---|---|
| Short term | Use the calendar-only ETS forecast with the calibrated 80% and 95% intervals for 2 to 4 week staffing and maintenance planning. Schedule maintenance in the lowest-demand windows. | Backtest metrics; interval calibration (hold-out 80% coverage 0.7717 uncalibrated, 0.8183 calibrated for days 1-28) |
| Short term | Align rebalancing crews with working-day peak windows (07:00-08:59, 16:00-19:59) and the 11:00-18:59 non-working-day window. | `results/bq4_peak_windows.csv` |
| Medium term | Add an external weather forecast feed and test whether it closes part of the gap between calendar-only and observed-weather accuracy. | Upper-bound results, days 1-14: WAPE 10.62% versus 14.46% |
| Medium term | Re-benchmark against a 28-day moving average each quarter; the difference is not statistically distinguishable. | Bootstrap comparison |
| Long term | Collect more history (at least three full years) and station-level data before relying on yearly seasonality or location-specific rebalancing. | Limitations below |

## Limitations

- Observational data: associations with weather and holidays are not causal effects. Growth over 2011-2012 is confounded with system expansion, which the dataset does not record.
- Two years of history: yearly seasonality and holiday effects rest on two observations each.
- System-wide totals only: no station, trip or rider data, so rebalancing guidance is time-of-day only, not spatial.
- Normalised, single-station weather; the dataset documentation gives conflicting normalisation formulas (tested in the pipeline).
- Model residuals show autocorrelation and non-constant variance ([`results/bq2_model_fit.csv`](results/bq2_model_fit.csv)); coefficient intervals are model-based and should be read cautiously.
- Backtest has 49 origins; differences between close models are within sampling noise.
- Extreme-weather days appear as outliers; causes are not asserted beyond what the data shows.

## Repository structure

```text
bike-share-demand-forecasting/
├── README.md
├── LICENSE
├── requirements.txt
├── run_all.py            # one-command pipeline
├── dashboards/           # bike_demand_dashboard.html (self-contained)
├── data/                 # README.md, raw/ (CC BY 4.0 files), sample/, processed/
├── docs/                 # business_understanding, data_provenance, data_dictionary, data_quality_report,
│                         # cleaning_log, methodology, validation, dashboard_spec
├── reports/              # final_report.pdf
├── results/              # every number quoted here, as CSV
├── scripts/              # download_data.py, screenshot_dashboard.py, build_report_pdf.py
├── src/bikeshare/        # cleaning, patterns, sensitivity, forecasting, rebalancing, dashboard, crosscheck
├── tests/                # pytest checks on data quality, metrics, results, repository hygiene
└── visuals/              # charts and dashboard screenshots
```

## How to reproduce

Requires Python 3.12. Google Chrome is needed only for screenshots and the PDF report.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python run_all.py                 # full pipeline, about 2 minutes: checksums, cleaning, BQ1-BQ4, cross-validation, dashboard
python run_all.py --screenshots   # also dashboard PNG screenshots (Chrome)
python run_all.py --report        # also screenshots and reports/final_report.pdf (Chrome)

pytest                            # data-quality, metric and repository tests
```

Raw files are in `data/raw/` with SHA-256 checksums. If they are missing, `python scripts/download_data.py` fetches them from the original source and verifies the checksums.

## Documentation

- [`reports/final_report.pdf`](reports/final_report.pdf): full analytical report
- [`docs/business_understanding.md`](docs/business_understanding.md), [`docs/methodology.md`](docs/methodology.md), [`docs/validation.md`](docs/validation.md)
- [`docs/data_provenance.md`](docs/data_provenance.md), [`docs/data_dictionary.md`](docs/data_dictionary.md), [`docs/data_quality_report.md`](docs/data_quality_report.md), [`docs/cleaning_log.md`](docs/cleaning_log.md)
- [`docs/dashboard_spec.md`](docs/dashboard_spec.md): audience, decisions, KPI definitions and filters for the dashboard

## References and acknowledgements

- Fanaee-T, H. (2013) *Bike Sharing* [Dataset]. UCI Machine Learning Repository. Available at: https://doi.org/10.24432/C5W894 (Accessed: 10 December 2026). Licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).
- Fanaee-T, H. and Gama, J. (2014) 'Event labeling combining ensemble detectors and background knowledge', *Progress in Artificial Intelligence*, 2(2-3), pp. 113-127. Available at: https://doi.org/10.1007/s13748-013-0040-3.

Derived from Capital Bikeshare system trip-history data (https://capitalbikeshare.com/system-data), provided under the Capital Bikeshare Data License Agreement. Weather values originate from Freemeteo and holidays from the DC government holiday schedule, as documented by the dataset authors. This project is not affiliated with, or endorsed by, Capital Bikeshare or Lyft. The data was aggregated and normalised by the dataset authors and further transformed in this project.

Code: MIT licence (see `LICENSE`), copyright Omarrrrs. Data licences are stated in `data/README.md`.
