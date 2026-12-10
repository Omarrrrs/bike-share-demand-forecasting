# Phase 1 — Business understanding

## Scenario statement

**The business scenario is simulated.** It was formulated independently to give a public dataset a realistic
decision context. No organisation commissioned this work, and nothing here implies any engagement with,
affiliation with or endorsement by Capital Bikeshare, Lyft or any public authority.

> The operations-planning team of a city bike-share operator wants to plan staff, van routes, maintenance
> windows and fleet availability from data rather than from last year's calendar. It asks three things:
> what drives daily demand, how far ahead demand can be forecast reliably, and when in the day the fleet is
> under most pressure.

## Business context

A docked bike-share system rents bikes from automated stations for short trips. Demand varies strongly with
the season, the day of the week, the hour of the day and the weather. Bike-share research describes this
variation and the operational problem it causes: bikes pile up at some stations and run out at others, so
operators move bikes by van ("rebalancing") and must plan capacity ahead of demand (Vogel, Greiser and
Mattfeld, 2011; Fishman, Washington and Haworth, 2013). Rebalancing is a well-studied operations-research
problem in its own right (Schuijbroek, Hampshire and van Hoeve, 2017). Weather is a known driver of use:
on the Washington, D.C. system, cold temperatures, rain and high humidity are associated with fewer and
shorter trips (Gebhart and Noland, 2014).

Two user groups behave differently. **Registered** rentals are made by members with longer-term passes;
**casual** rentals by short-term pass holders (Capital Bikeshare, 2016; these are the operator's current
definitions, and how 2011–2012 products mapped to the two groups is not documented). They matter to different teams:
operations care about total volume and peaks; finance cares about the mix, because the groups buy different
products.

## Business problem

Planning is reactive. Without a forecast with a known error, the team cannot size staff rosters and
maintenance windows two to four weeks ahead, and cannot say how much buffer capacity to hold for bad
forecasts. Without hourly profiles, rebalancing crews are not scheduled around the hours when bikes are
most likely to run out.

| Type | Example in this project |
|---|---|
| Business problem | Capacity is planned without a reliable view of future demand or of when peaks occur |
| Business question | How accurately can daily rentals be forecast 14 and 28 days ahead? |
| Technical task | Build a rolling-origin backtest of seven forecasting methods |
| Analytical finding | In the hold-out period the selected calendar-only model is no more accurate than a 28-day moving average; models given the actual weather are clearly more accurate |

## Objectives

1. Describe how demand grew between 2011 and 2012 and its weekly and intraday seasonality, separately for
   casual and registered users.
2. Quantify how daily demand is associated with temperature, humidity, wind, weather situation, holidays
   and working days, holding trend and season constant.
3. Measure how accurately daily demand can be forecast 1–28 days ahead with methods that could actually be
   deployed, against simple benchmarks, and how much better a forecast could be with weather information.
4. Identify peak hours by day type and season, and the share of the day's demand they carry.
5. Deliver the results as a report, an interactive dashboard and a reproducible pipeline.

## Stakeholders and decisions

| Stakeholder (simulated) | Decision supported | What they need from this project |
|---|---|---|
| Operations manager | Staff rosters, van shifts and maintenance windows 2–4 weeks ahead | Daily forecast with an honest error range |
| Fleet / rebalancing lead | When to schedule rebalancing and how many bikes must be available at the busiest hour | Peak-hour windows and peak-hour loads by day type and season |
| Finance (revenue planning) | Volume and mix assumptions for the revenue plan | Growth by user type, casual share, weather sensitivity of casual demand |

## Business questions

| # | Question | Why it matters | Who needs it | Decision it could influence | KPI / measure | Data required | Method | Answerable with this data? |
|---|---|---|---|---|---|---|---|---|
| BQ1 | How did demand grow 2011→2012, and what weekly and intraday seasonality exists? How do casual and registered users differ? | Planning baselines must reflect growth and user mix | Operations, finance | Baseline volume and mix assumptions; when to staff | YoY growth %, casual share %, average rentals by weekday and hour | `day.csv`, `hour.csv` (casual, registered, date, hour) | Aggregation, growth rates, STL decomposition (weekly seasonal strength) | **Yes** for patterns. The *cause* of growth cannot be identified: there is no fleet, station or membership data |
| BQ2 | How strongly is daily demand associated with temperature, humidity, wind, weather situation, holidays and working days? | Weather risk explains volatility; casual demand may be more weather-sensitive | Operations, finance | Weather-contingent staffing; how much to discount casual revenue in bad weather | % change in daily rentals per unit change, with 95% CI | `day.csv` weather and calendar fields | Log-linear regression with year and month controls, quadratic temperature, HAC standard errors; sensitivity specifications | **Partly.** Associations only: observational data, one city, weather from one unspecified station |
| BQ3 | How accurately can daily demand be forecast 14 and 28 days ahead? | Rosters and maintenance are set 2–4 weeks ahead | Operations manager | Whether to adopt a forecast, and how much buffer to hold | MAE, WAPE, bias, MASE, interval coverage | `day.csv` (2011 for specification, 2012 for evaluation) | Rolling-origin backtest: benchmarks, ETS, SARIMA, regression; calendar-only (deployable) vs observed-weather (upper bound) | **Yes**, with the caveat that only one year (2012) is available for evaluation |
| BQ4 | What are the peak hours by day type and season, and what share of daily demand falls in them? | Rebalancing crews and bike availability must match peaks | Fleet / rebalancing lead | Crew shift timing; target bike availability before peaks | Peak-hour share %, busiest-hour rentals (median, 90th percentile) | `hour.csv` | Ratio-of-sums hourly shares, peak threshold rule, percentiles of daily busiest hour | **Partly.** System-wide only: *when*, not *where* (no station data) |

## Hypotheses (stated before analysis)

- H1: Registered rentals peak at commuting hours on working days; casual rentals peak at midday on
  non-working days.
- H2: Casual demand is more sensitive to weather than registered demand.
- H3: The temperature–demand relationship is non-linear (demand stops rising, or falls, at high temperatures).
- H4: A model using calendar information beats naive benchmarks 1–14 days ahead.
- H5: Knowing the weather of the target days would materially improve forecast accuracy.

Each hypothesis is tested in the report (Chapter 6) and the outcome is stated, including where it is not
supported.

## KPIs and definitions

| KPI | Definition |
|---|---|
| Rentals | Trips started in the system (`cnt` = casual + registered). Not unique riders |
| Year-on-year growth | Rentals in 2012 / rentals in 2011 − 1 |
| Casual share | Casual rentals / all rentals (ratio of sums) |
| Peak-hour share | Rentals in peak hours / all rentals of that day type; a peak hour has an average share of the day ≥ 1.5 × 1/24 |
| MAE | Mean absolute error of daily forecasts (rentals per day) |
| WAPE | Σ\|forecast − actual\| / Σ actual. Chosen over MAPE because it is not distorted by very low days |
| Bias | Σ(forecast − actual) / Σ actual (positive = over-forecast) |
| MASE | MAE scaled by the in-sample MAE of the weekly seasonal-naive method (Hyndman and Koehler, 2006) |
| Interval coverage | Share of actual values inside the forecast interval (target: 80% for an 80% interval) |

## Definition of success

- Every business question is answered with evidence, or the limitation that prevents an answer is stated.
- Forecast accuracy is reported on data not used to choose the model, against at least two benchmarks.
- Headline numbers are reproduced with an independent tool (SQL and NumPy), and pytest checks pass.
- A stakeholder can read the dashboard and the executive summary in five minutes and know what to do.

## Scope and exclusions

**In scope:** system-wide daily and hourly rentals, 1 January 2011 – 31 December 2012; weather and calendar
fields supplied with the dataset; descriptive analysis, regression, forecasting backtest, interactive
dashboard.

**Out of scope:** station-level rebalancing routes (no station data); pricing and revenue (no price or
revenue data); causal effects of weather or policy (observational data); trip durations and origins
(not in the aggregated files); data after 2012.

## Deliverables

| Deliverable | Location |
|---|---|
| Reproducible pipeline | `run_all.py`, `src/bikeshare/` |
| Data documentation | `docs/data_provenance.md`, `docs/data_dictionary.md`, `docs/data_quality_report.md`, `docs/cleaning_log.md` |
| Methodology and validation | `docs/methodology.md`, `docs/validation.md`, `tests/` |
| Interactive dashboard | `dashboards/bike_demand_dashboard.html` (spec: `docs/dashboard_spec.md`) |
| Report | `reports/report.md`, `reports/final_report.pdf` |
| Result tables and charts | `results/`, `visuals/` |
