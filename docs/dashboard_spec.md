# Dashboard specification

File: `dashboards/bike_demand_dashboard.html` (one self-contained HTML file; plotly.js is embedded, so it
works offline and needs no server). Built by `src/bikeshare/dashboard.py` from the validated CSV files in
`results/` and `data/processed/`, so every number on the page is the same number as in the report.

This specification was written before the dashboard was built. It is the design contract.

## 1. Audience and the decisions it supports

| Audience (simulated scenario) | Decision the dashboard supports | Section that answers it |
|---|---|---|
| Operations manager | How many staff and service vans to plan for the next 2–4 weeks; when to schedule maintenance windows | KPI cards, demand trend with forecast and interval |
| Fleet / rebalancing lead | Which hours and day types put most pressure on bike availability; how this changes by season | Hourly profile, peak-hour heatmap |
| Finance (revenue planning) | Expected volume, growth and mix of casual vs registered rentals (casual and registered riders buy different products) | KPI cards, weekly profile by user type |
| All | How much to trust the forecast, and how much better it would be with weather forecasts | Backtest accuracy, interval coverage |

The business scenario is simulated: no organisation commissioned this dashboard.

## 2. Questions the page must answer (top to bottom)

1. **What happened?** Volume, growth and user mix (KPI cards, trend).
2. **When does it happen?** Weekly and intraday patterns by user type (profiles, heatmap).
3. **How significant is it?** Year-on-year growth, peak-hour share of demand, size of weather associations
   with confidence intervals.
4. **Which factors are associated with it?** Temperature, rain and day type (weather sensitivity panel,
   described as associations, not causes).
5. **What should the business do next?** A forecast for the next 28 days with a calibrated interval,
   with its backtested error shown beside it, and a short "how to use" note.

## 3. KPI definitions

| KPI | Definition | Source file |
|---|---|---|
| Rentals in 2012 | Sum of `cnt` over 2012 days (a rental = one trip; not unique riders) | `results/bq1_yearly_totals.csv` |
| Year-on-year growth | 2012 rentals / 2011 rentals − 1 | `results/bq1_yoy_growth.csv` |
| Average rentals per day | Annual rentals / days in the year | `results/bq1_yearly_totals.csv` |
| Casual share | Casual rentals / all rentals (ratio of sums) | `results/bq1_yearly_totals.csv` |
| Peak-hour share (working days) | Rentals in hours whose average share of the day is ≥ 1.5 × 1/24, divided by all working-day rentals, 2011–2012 | `results/bq4_peak_windows.csv` |
| Forecast error (WAPE) | Σ\|forecast − actual\| / Σ actual for days 1–14 ahead, origins 30 Jun – 1 Dec 2012 (hold-out) | `results/bq3_backtest_metrics.csv` |
| Bias | Σ(forecast − actual) / Σ actual; positive = over-forecast | `results/bq3_backtest_metrics.csv` |
| Interval coverage | Share of actual days inside the calibrated 80% interval, hold-out, days 1–14 ahead | `results/bq3_interval_calibration.csv` |

## 4. Filters and interactions

Static HTML cannot run Python, so interactivity uses plotly's built-in controls:

| Control | Where | Purpose |
|---|---|---|
| Range slider and 3-month / 6-month / all buttons | Demand trend | Zoom from the two-year view to recent weeks |
| Legend toggles | All charts | Show or hide series (e.g. casual vs registered) |
| Year dropdown | Weekly profile | Compare 2011 and 2012 |
| Day-type and year dropdown | Hourly profile | Working vs non-working day, 2011 vs 2012 |
| Evaluation-window dropdown | Backtest accuracy | Hold-out (default), full 2012, or model-selection window; the chart title updates with the window |
| Hover | All charts | Exact values |

Drill-down below system-wide level (station, area) is not possible: the dataset has no location data.

## 5. Information hierarchy and chart choices

1. Header: title, one-line scenario statement, data period, source and licence.
2. KPI row (6 cards): the numbers a manager reads first.
3. Demand trend (line + shaded interval): time is continuous, so a line; the interval is shaded so
   uncertainty is visible, not hidden.
4. Weekly profile (grouped bars, zero-based axis) and hourly profile (lines): comparison of user types.
5. Peak-hour heatmap (day of week × hour): two categorical axes and one intensity measure.
6. Weather sensitivity: temperature curve (line + 95% CI band) and effect sizes (dot + 95% CI bars).
7. Backtest accuracy (horizontal bars, zero-based): model comparison, colour-coded by model family
   (benchmark / calendar-only / observed-weather upper bound).
8. Notes: definitions, limitations, source and attribution.

Design rules: colour-blind-safe palette (navy `#1f3a5f`, teal `#2a9d8f`, orange `#e76f51`, grey `#8d99ae`);
no 3D, no pie charts, no dual axes; bar axes start at zero; every chart title states the takeaway; no
operator branding or logos (the data licence forbids implying endorsement).

## 6. Comparison periods

- 2012 vs 2011 for volume and mix (the only two full years available).
- Forecasts are compared with what actually happened (backtest), and with two simple benchmarks.

## 7. Refresh

The dashboard is a static snapshot of a fixed historical dataset (2011–2012). `python run_all.py`
rebuilds it from `data/raw/` in a few minutes. In a live setting the same pipeline would run weekly after
the new week's trips arrive, re-fit the selected model and re-calibrate the interval from the latest
backtest errors.

## 8. Known limitations shown on the page

- The forecast is calendar-only; actual weather explains much of the remaining error.
- Counts are realised rentals, not demand: when a station is empty or full, lost demand is not recorded.
- The 2013 forward forecast is illustrative: the data ends on 31 December 2012.
