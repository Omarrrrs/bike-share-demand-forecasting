# Bike-Share Demand: Patterns, Weather Sensitivity and Forecasting

### Planning capacity for a city bike-share operator with two years of Washington, D.C. data

**Author:** Omarrrrs  
**Date:** December 2026  
**Status:** Independent portfolio project - simulated business scenario on public data

*The business scenario in this report was formulated independently to give a public dataset a realistic decision context. No organisation commissioned this work, and nothing here implies any engagement with, affiliation with or endorsement by Capital Bikeshare, Lyft or any public authority.*

---

## Executive summary

**Problem.** The operations-planning team of a (simulated) city bike-share operator plans staff, service vans, maintenance windows and fleet availability largely from last year's calendar. It needs to know what drives daily demand, how far ahead demand can be forecast and with what error, and in which hours the fleet is under most pressure.

**Data.** Daily and hourly rental counts for the Capital Bikeshare system in Washington, D.C., 1 January 2011 to 31 December 2012 (731 days, 3,292,679 rentals), with weather and calendar fields (Fanaee-T and Gama, 2014; Fanaee-T, 2013).

**Key findings**

1. **Demand grew 64.9% year on year** (1,243,103 rentals in 2011 to 2,049,576 in 2012). Registered rentals grew 68.4% and casual rentals 50.8%. The casual share fell from 19.9% to 18.2%. The weekly cycle is strong for casual users (seasonal strength 0.633) but weak in the total (0.117), which is dominated by growth and the annual cycle.
2. **Two different weekday patterns.** On working days 2012 demand peaks at 07:00-08:59 and 16:00-19:59 (52.7% of the day's rentals in 6 of 24 hours, 90.5% of them registered). On non-working days it is a midday plateau, 11:00-18:59 (63.1% of rentals in 8 hours).
3. **Weather matters, and matters differently by user type.** With year and month controlled, light rain or snow is associated with 55.5% fewer rentals than clear weather (casual -69.4%, registered -52.4%). Each additional 10 percentage points of humidity is associated with 5.0% fewer, and each 10 wind units with 12.6% fewer. Demand peaks at about 21.5 C (95% CI 19.8 to 23.3 C). These are associations, not causal effects.
4. **A 14-day-ahead forecast is wrong by about 14.5% of volume.** In a rolling-origin backtest over 2012, the selected calendar-only model (ETS with weekly seasonality) reached a hold-out WAPE of 14.46% (MAE 924 rentals per day) for days 1-14 and 17.53% (MAE 1,079) for days 15-28. It is **not distinguishably better than a simple 28-day moving average** (WAPE 14.07% and 17.72%; bootstrap 95% CI of the MAE difference -42 to +100).
5. **Weather forecasts are the main lever.** Using *observed* weather (an upper bound that cannot be known weeks ahead) cuts hold-out WAPE to 10.6-11.4% for days 1-14. Better weather information, not a fancier time-series model, is where accuracy would come from.
6. **Intervals need calibration.** The selected model's nominal 80% interval covered 77.6% of hold-out days (days 1-14); a calibrated empirical interval covered 84.8%.

**Top recommendations**

| Priority | Recommendation |
|---|---|
| High | Plan 2-4 weeks ahead with the calendar-only ETS (or the moving-average benchmark) and a calibrated interval, and hold buffer capacity sized to the interval, not to the point forecast. |
| High | Schedule rebalancing crews around the working-day peaks (07:00-08:59 and 16:00-19:59) and the non-working-day plateau (11:00-18:59); schedule maintenance in the 00:00-05:59 window (2.1% of working-day rentals) and in winter months. |
| Medium | Test whether adding forecast weather improves accuracy before investing, using the observed-weather upper bound (WAPE 10.6-11.4%) as the ceiling. |
| Medium | Treat the 2012 growth rate as not repeatable without fleet, station and membership data. |

**Limitations in one line.** Only two years of history, no station-level data, no fleet-size data to explain growth, and weather forecasts are not in the dataset.

---

## Table of contents

1. Introduction
2. Background and context
3. Data description and acquisition
4. Methodology
5. Exploratory data analysis
6. Business analysis and results (BQ1 to BQ4)
7. Discussion
8. Recommendations
9. Conclusion
10. References
11. Appendices

---

## 1. Introduction

### 1.1 Business background

A docked bike-share system rents bikes from automated stations for short trips. Its operator has to decide, weeks in advance, how many staff and vans to roster, when to take stations or bikes out of service for maintenance, and how much spare capacity to hold. Over the day, bikes accumulate at some stations and run out at others, so crews move bikes by van; this rebalancing is a well-studied operations problem (Vogel, Greiser and Mattfeld, 2011; Schuijbroek, Hampshire and van Hoeve, 2017).

### 1.2 Problem statement

Planning is reactive. Without a forecast with a known error, the team cannot size rosters and maintenance windows two to four weeks ahead or say how much buffer to hold. Without hourly profiles, rebalancing crews are not scheduled around the hours when pressure peaks.

### 1.3 Aim and objectives

**Aim:** give the operations-planning team an evidence base for staffing, maintenance and rebalancing decisions.

Objectives: (1) describe growth, weekly and intraday patterns by user type; (2) quantify the association of weather and calendar events with demand; (3) build and honestly evaluate daily forecasts 14 and 28 days ahead; (4) identify peak and low-demand windows; (5) deliver an interactive dashboard.

### 1.4 Business questions

| ID | Question | Stakeholder | Decision supported |
|---|---|---|---|
| BQ1 | How did demand grow from 2011 to 2012, what weekly and intraday seasonality exists, and how do casual and registered users differ? | Operations manager, finance | Baseline volumes, staffing profile, revenue mix |
| BQ2 | How strongly is daily demand associated with temperature, humidity, wind, weather situation, holidays and working days? | Operations manager | Contingency rules for bad-weather days |
| BQ3 | How accurately can daily demand be forecast 14 and 28 days ahead, and what does weather information add? | Operations manager, finance | Rosters, maintenance windows, buffer capacity |
| BQ4 | What are the peak hours by day type and season, and what share of demand falls in them? | Fleet and rebalancing lead | Crew scheduling, low-demand maintenance windows |

### 1.5 Scope

In scope: system-wide daily and hourly demand for 2011-2012. Out of scope: station-level imbalance (the data has no station information), pricing, causal attribution of growth, and any claim about the operator's costs or revenue.

---

## 2. Background and context

**Industry context.** Bike-share research documents strong variation in use by season, day and hour, and an operating problem created by imbalanced bike distribution (Fishman, Washington and Haworth, 2013; Vogel, Greiser and Mattfeld, 2011). Rebalancing and inventory management are established operations-research problems (Schuijbroek, Hampshire and van Hoeve, 2017). On the Washington, D.C. system itself, cold temperatures, rain and high humidity are reported to reduce bikeshare use (Gebhart and Noland, 2014); BQ2 is compared with that finding in Chapter 7.

**Analytical framework for forecasting.** The forecasting design follows Hyndman and Athanasopoulos (2021): benchmark methods first (seasonal naive, moving average), then exponential smoothing (ETS) and ARIMA-family models, and regression with calendar features; evaluation by time-series cross-validation on a rolling origin (section 5.10) with scale-dependent and scaled error measures (sections 5.8-5.9). Percentage errors that explode at low values and symmetric MAPE are avoided, in line with Hyndman and Koehler (2006). The headline measure here is WAPE (sum of absolute errors divided by sum of actuals), which is robust to low-demand days.

**Business significance.** A planner who knows that a 14-day forecast is typically off by about 14% of volume can size buffers explicitly; one who does not will either over-staff or run short.

---

## 3. Data description and acquisition

### 3.1 Source and collection

The data is the UCI *Bike Sharing* dataset (Fanaee-T, 2013), described in Fanaee-T and Gama (2014). It is **secondary, derived data**: the authors aggregated the public 2011-2012 Capital Bikeshare trip history (3,807,587 trip records) into hourly (17,379 rows) and daily (731 rows) rental counts split into *casual* and *registered*, and added hourly weather history from Freemeteo, DC holiday dates and a working-day flag (Fanaee-T and Gama, 2014). Continuous weather variables were normalised. Daily weather is the average of the hourly values. The data is real, not simulated. It covers the Capital Bikeshare system in Washington, D.C. (whether stations outside the District are included is not documented). Each row counts rentals, not people.

**Licence.** The UCI page states CC BY 4.0 (Fanaee-T, 2013). The upstream operator's licence restricts stand-alone redistribution of its data but allows inclusion as source material in non-commercial analyses (Capital Bikeshare, 2022); this is an interpretation, not legal advice. The project is not affiliated with or endorsed by Capital Bikeshare or Lyft.

### 3.2 Tables and grain

| Table | Grain (one row = ...) | Rows |
|---|---|---|
| Daily | one calendar day, whole system | 731 |
| Hourly (raw) | one clock hour of one day, whole system | 17,379 |
| Hourly (clean) | one clock hour, complete 731 x 24 grid | 17,544 |

There are no personal data, no station or rider identifiers, and no foreign keys beyond the date link from hourly to daily.

### 3.3 Reversing the normalisation

Temperature, apparent temperature, humidity and wind speed are stored as fractions of a maximum. The two documents shipped with the data disagree: the Readme gives temperature x 41, the UCI page gives temperature x 47 - 8 (and 66 x - 16 for apparent temperature). A test of both formulas (`results/dq_denormalisation_test.csv`) shows that the UCI formula for apparent temperature turns the 65 distinct values into whole degrees (share within 0.05 of a whole number: 1.0 versus 0.0737 for the Readme formula). The project uses the UCI formulas (temperature = 47 x - 8 C; apparent = 66 x - 16 C), humidity = 100 x percent and wind = 67 x dataset units. The unit of wind speed is not documented and is reported in dataset units. The two documents also disagree on season coding; the data confirm 1 = winter. This was checked against the data, not against an independent weather record.

### 3.4 Data dictionary (summary)

| Variable | Meaning | Type / unit | Concern |
|---|---|---|---|
| `dteday`, `yr`, `mnth`, `hr`, `weekday` | Date parts (`weekday` 0 = Sunday) | Temporal | `hr` absent for 165 date-hours |
| `season` | 1 winter, 2 spring, 3 summer, 4 fall | Categorical | Readme coding wrong |
| `holiday`, `workingday` | DC holiday flag; weekday and not a holiday | 0/1 | Consistent on all days |
| `weathersit` | 1 clear, 2 mist/cloudy, 3 light rain/snow, 4 heavy | Categorical | Code 4 in 3 hourly rows only |
| `temp`, `atemp`, `hum`, `windspeed` | Normalised weather | Fraction | De-normalised (3.3) |
| `casual`, `registered`, `cnt` | Rentals by user type and total | Count | `cnt` = `casual` + `registered` (0 violations); do not predict `cnt` from its parts |

The full dictionary is in `docs/data_dictionary.md`.

### 3.5 Representativeness, ethics and limitations

- **Population:** all recorded rentals of one system in two years, aggregated. Findings describe this system in this period; generalisation to other cities or years is not supported.
- **Censoring:** counts are realised rentals, not underlying demand; unmet demand when stations are empty or full is invisible (an inference, not a documented fact).
- **Growth confound:** system expansion, membership growth and novelty are plausible drivers of 2012 growth, but the dataset has no fleet, station or member counts.
- **Weather:** one third-party source, one unspecified station, nearest-report filling up to 292 minutes (Fanaee-T and Gama, 2014).
- **Ethics:** aggregated counts with no individuals identifiable; attribution is given as the licence requires.
- **Unknown:** why 165 date-hours are absent, the unit of wind speed, and the size of system expansion. These are stated as unknown, not assumed.

---

## 4. Methodology

### 4.1 Overview

Python 3.12 (pandas, NumPy, SciPy, statsmodels, scikit-learn, matplotlib, plotly); one command (`run_all.py`) rebuilds every result, chart and the dashboard from the raw files. Raw files are never modified; every cleaning step is audited (Appendix B).

### 4.2 Cleaning strategy

No rows were deleted. Hidden missingness was found and treated: 165 absent date-hours were added back as zero-rental hours (flagged); one day of humidity recorded as 0% was interpolated; an implausible apparent-temperature day was flagged (apparent temperature is not used in any model); 15 days that calendar and weather cannot explain were flagged and retained, then excluded only from the main regression with an all-days run reported.

### 4.3 BQ1 and BQ4 methods

Growth is the ratio of annual totals (with per-day averages as a check for 365 versus 366 days). Casual and hourly shares are ratios of sums, so busy days weigh more. Weekly seasonal strength comes from an STL decomposition (period 7, robust) as max(0, 1 - Var(remainder) / Var(seasonal + remainder)). A *peak hour* is an hour whose share of a day type's rentals is at least 1.5 times the flat share (1/24); this is a transparent planning rule, not a statistical estimate.

### 4.4 BQ2: regression with controls

    log(rentals) = year + month + day type + T + T^2 + humidity + wind + weather situation + error

T is daily mean air temperature minus 20 C, so the T coefficient is the slope at 20 C. The log link makes effects multiplicative (percent effect = 100 x (exp(b) - 1)). Year and month controls absorb growth and the annual cycle, so weather is compared within month and year; this is conservative because it absorbs some real weather effect. Residuals are autocorrelated (Durbin-Watson 1.30) and heteroscedastic (Breusch-Pagan p < 0.001), so standard errors are HAC (Newey-West, 7 lags). Models are fitted for total, casual and registered rentals, on 716 days (15 flagged days excluded). Sensitivity specifications: season instead of month, linear temperature, no weather, all 731 days.

### 4.5 BQ3: backtest design

| Element | Choice |
|---|---|
| Target | Daily total rentals |
| Horizons | 1-28 days, reported as 1-14 and 15-28 |
| Origins | Every 7 days from 2011-12-31 to 2012-12-01 (49 origins), expanding window |
| Specification search | ETS form and SARIMA orders chosen by AIC on 2011 only |
| Selection | Lowest WAPE (days 1-14) among deployable models on the 23 origins whose horizon ends by 2012-06-30 |
| Reported accuracy | The 23 hold-out origins from 2012-06-30; full-2012 values also reported |

Candidate models, fixed in advance: seasonal naive (repeat last week); 28-day moving average; ETS(A,N,A) with weekly seasonality; SARIMA (1,1,1)(1,1,1)7 on log rentals with a holiday regressor; calendar regression (trend, annual Fourier terms, weekday dummies, holiday flag). **Calendar-only models are deployable**, because weekdays and holidays are known in advance. Two models additionally use the *observed* weather of the target days (SARIMA and regression); weather weeks ahead is never known, so these are labelled an **upper bound**. Metrics are MAE, WAPE, bias (sum of errors over sum of actuals) and coverage of 80% and 95% prediction intervals. Model differences are tested with a moving-block bootstrap on per-origin MAE because overlapping origins are correlated. Because all origins are Saturdays, accuracy by single horizon day mixes horizon with weekday, so accuracy by horizon is summarised by forecast week.

### 4.6 Assumptions

Absent hours had zero rentals; the UCI normalisation formulas are correct; one weather source represents the city; rentals approximate demand; 2012 is representative for forecasting purposes; the future holiday calendar follows US federal holidays plus DC-specific dates.

### 4.7 Validation strategy

Rule checks (35), independent recomputation of headline numbers in SQL and NumPy (35 of 35 match), leakage tests on the backtest, 25 automated tests, and two clean rebuilds producing identical result files (Appendix C).

---

## 5. Exploratory data analysis

![Daily rentals 2011-2012 with trend](../visuals/bq1_daily_trend.png)
*Figure 1. Daily rentals, 2011-2012. Growth and the annual cycle dominate; the weekly cycle is hard to see in the total.*

Key observations from the profile and exploration:

- **Scale and mix.** 3,292,679 rentals in 731 days; mean daily rentals 3,405.8 (2011) and 5,599.9 (2012). Casual rentals are 18.8% of the two-year total (620,017 of 3,292,679).
- **Calendar consistency.** Daily totals equal the sum of hourly rows on all 731 days; `workingday` agrees with weekday and holiday on all days.
- **Distribution.** Demand varies by a large factor across seasons and weather (see Figure 1), so BQ2 models log rentals and reports effects as percentages.
- **Absent hours.** 165 date-hours are absent from the hourly file across 76 days, 98 of them between 02:00 and 05:59; eight days account for 91 of them.
- **Anomalous days.** 15 days are poorly explained by calendar and weather; the most extreme is 2012-10-29 with 22 rentals in the whole day, 23 absent hours and one rain-or-snow hour in the file.

![Anomalous days](../visuals/dq_anomaly_days.png)
*Figure 2. Days that calendar and weather do not explain. The cause of the late-October 2012 collapse is not established by this dataset.*

---

## 6. Business analysis and results

### 6.1 BQ1 - Demand patterns

**Question and rationale.** How did demand grow, and when do casual and registered users ride? Operations needs baseline volume and the weekly and daily shape; finance needs the user mix. **Data:** daily and clean hourly tables. **Approach:** annual, half-year and monthly growth; mean rentals by weekday and hour; STL seasonal strength. **Assumptions:** absent hours count as 0; 2012 has 366 days.

**Results.**

| Segment | 2011 | 2012 | Growth |
|---|---|---|---|
| Casual | 247,252 | 372,765 | +50.76% |
| Registered | 995,851 | 1,676,811 | +68.38% |
| Total | 1,243,103 | 2,049,576 | +64.88% |

Growth was faster in the first half of the year (January-June +78.7%) than in the second (July-December +54.8%). The casual share is a weekday/weekend story: in 2012 casual users were 12.9% of working-day rentals and 30.6% of non-working-day rentals (mean daily rentals 5,744.6 on working days, 5,288.2 on non-working days). Weekly seasonal strength is 0.633 for casual, 0.348 for registered and only 0.117 for the total.

![Weekly profile](../visuals/bq1_weekly_profile.png)
*Figure 3. Mean daily rentals by weekday and user type: registered users ride on working days, casual users at weekends.*

![Hourly profile](../visuals/bq1_hourly_profile.png)
*Figure 4. Mean rentals per hour by day class and user type: commute peaks on working days, a midday plateau on non-working days.*

**Interpretation.** Registered users behave like commuters, casual users like leisure riders. The total hides the casual weekly cycle because registered rentals are larger and flatter across the week. **Validation:** totals and growth re-computed in SQL (match). **Implications:** staffing and revenue mix depend on day type. Growth cannot be attributed: the dataset has no fleet or station information. **Action:** plan with day-type profiles; do not extrapolate +64.9%.

### 6.2 BQ2 - Weather and calendar sensitivity

**Question and rationale.** How large are the associations of weather and calendar events with demand, so that planners can set contingency rules? **Data:** daily table, 716 days. **Approach:** log-linear regression with year and month controls (4.4). **Assumptions:** linear in the log scale apart from the quadratic temperature term; HAC errors.

**Results** (percent difference in rentals, 95% CI in brackets; total model, R-squared 0.8785):

| Factor | Effect |
|---|---|
| Light rain or snow vs clear | -55.5% (-63.6 to -45.7) |
| Mist or cloudy vs clear | -8.5% (-11.6 to -5.3) |
| +10 percentage points humidity | -5.0% (-6.4 to -3.7) |
| +10 wind units | -12.6% (-15.6 to -9.5) |
| Public holiday vs working day | -18.7% (-29.3 to -6.4) |
| Weekend vs working day | -4.3% (-7.5 to -0.9) |
| Year 2012 vs 2011 | +58.2% (51.3 to 65.5) |
| Temperature slope at 20 C (per 1 C) | +0.63% (-0.08 to +1.26) |

Temperature is non-linear: demand peaks at 21.5 C (95% CI 19.8 to 23.3) for total rentals, 22.3 C for casual (20.6 to 24.0) and 20.9 C for registered (19.0 to 22.9). Casual rentals are more sensitive: light rain or snow -69.4% (casual) against -52.4% (registered), +10 humidity points -10.3% against -4.0%, +10 wind units -20.9% against -10.4%. Without any weather terms R-squared falls from 0.8785 to 0.7124.

![Weather effects](../visuals/bq2_weather_calendar_effects.png)
*Figure 5. Estimated associations with 95% confidence intervals, by user type.*

![Temperature effect](../visuals/bq2_temperature_effect.png)
*Figure 6. Demand relative to 20 C by temperature (non-linear, with a peak near 21.5 C).*

**Interpretation.** Rain, wind and humidity depress demand and casual users react most. **Validation:** year, temperature slope and rain coefficients reproduced to 1e-6 with NumPy least squares; direction and approximate size hold across season controls, linear temperature and all-days specifications (`results/bq2_sensitivity_total.csv`; the all-days run gives a rain effect of -58.5%). The VIF of the temperature term is about 12 because of its overlap with month. **Caveat:** these are associations; weather is not randomly assigned and correlates with events and daylight. **Implications and action:** treat rain days as a planning scenario with roughly half normal volume; do not read the temperature slope as a precise effect (its CI includes zero).

### 6.3 BQ3 - Forecasting

**Question and rationale.** How accurately can daily demand be forecast 14 and 28 days ahead? This sets how much buffer the operator must hold. **Data:** daily totals; calendar fields known in advance. **Approach and assumptions:** section 4.5.

**Results** (hold-out origins from 2012-06-30; WAPE, bias and MAE in rentals per day):

| Model | Days 1-14 WAPE | Days 1-14 MAE | Days 15-28 WAPE | Days 15-28 MAE |
|---|---|---|---|---|
| Seasonal naive | 16.6% | 1,061 | 19.7% | 1,211 |
| 28-day moving average | 14.1% | 899 | 17.7% | 1,090 |
| **ETS (selected, calendar-only)** | **14.5% (bias +1.5%)** | **924** | **17.5% (bias +5.4%)** | **1,079** |
| SARIMA + holiday | 14.5% | 928 | 18.0% | 1,111 |
| Calendar regression | 15.1% | 968 | 16.2% | 996 |
| SARIMA + observed weather (upper bound) | 11.4% | 730 | 13.0% | 798 |
| Regression + observed weather (upper bound) | 10.6% | 679 | 10.9% | 672 |

![Backtest accuracy](../visuals/bq3_backtest_accuracy.png)
*Figure 7. Hold-out accuracy by model and horizon. Observed-weather models are an upper bound, not deployable.*

![Forecast versus actual](../visuals/bq3_forecast_vs_actual_2012.png)
*Figure 8. Selected-model forecasts against actual daily rentals across 2012.*

**Interpretation.** ETS was chosen on the selection window (WAPE 18.3% against 20.4% for the moving average on days 1-14), but on the hold-out it is no better than the moving average: the mean MAE difference is +25 rentals per day with a 95% CI of -42 to +100 (23 origins). The calendar regression has the lowest hold-out WAPE at days 15-28 (16.2%) but was the worst model on the selection window, so it was correctly not selected; its good hold-out result should be read as a hint, not a finding. The gap between ETS and the observed-weather regression is statistically distinguishable on the hold-out (MAE difference +245, CI +76 to +495). Forecast intervals: ETS's 80% interval covered 77.6% (days 1-14) and 76.7% (days 15-28) of hold-out days; calibrated empirical intervals covered 84.8% and 78.9%. The error profile is not monotone in horizon: it depends on weekday (Saturday origins), which is why accuracy is also reported by forecast week.

**Validation.** Seasonal-naive and moving-average backtests were re-implemented in NumPy from the raw CSV and the selected model re-scored: all match (Appendix C); look-ahead and selection leakage tests pass. **Implications:** a planner can expect about +/-14% of volume at two weeks and about +/-17.5% at four. The deployable forecast does not beat a 28-day average by a demonstrable margin; its value is the interval and the weekly structure. **Action:** use ETS or the moving average with the calibrated interval; revisit when real weather forecasts can be tested.

### 6.4 BQ4 - Rebalancing profile

**Question and rationale.** In which hours is the fleet under most pressure, so that crews are scheduled when bikes run out? **Data:** clean hourly table. **Approach:** 4.3. **Assumption:** system-wide data shows *when*, not *where*.

**Results.**

| Day class | Peak hours (>= 1.5 x flat share) | Share of daily rentals | Registered share of peak rentals | Busiest hour (share) |
|---|---|---|---|---|
| Working day | 07:00-08:59, 16:00-19:59 (6 hours) | 52.7% | 90.5% | 17:00 (11.43%) |
| Non-working day | 11:00-18:59 (8 hours) | 63.1% | 64.5% | 13:00 (8.61%) |

Six hours (25% of the day) carry 52.7% of working-day rentals; the busiest hour is 2.74 times the average hour (2.07 on non-working days). The pattern is stable by season: working-day peak-hour share is 52.7-53.1% in every season. In winter the working-day busiest hour is 08:00 rather than 17:00. The 90th percentile of the busiest hour's rentals in 2012 is 899 in summer and 622 in winter on working days, a planning level exceeded about one day in ten. Low-demand windows: 00:00-05:59 holds 2.1% of working-day and 5.9% of non-working-day rentals; January and February 2012 ran at 44.3% and 47.2% of the busiest month (September).

![Peak windows](../visuals/bq4_peak_windows.png)
*Figure 9. Hourly share of daily rentals by day type, with peak windows.*

![Heatmap](../visuals/bq4_hour_dow_heatmap.png)
*Figure 10. Mean 2012 rentals by hour and weekday.*

**Validation.** Peak shares re-computed in SQL (52.685% and 63.136%; match). **Implications:** crews should be on the road before 07:00 and before 16:00 on working days. **Action:** schedule rebalancing ahead of the windows, and maintenance in 00:00-05:59 and in winter.

---

## 7. Discussion

**Interpretation.** Three results hold together: demand has a strong, user-type-specific rhythm (BQ1, BQ4); weather and calendar explain much of the day-to-day variation (BQ2, R-squared 0.88 against 0.71 without weather); and forecasts weeks ahead cannot use weather, so they lose most of that explanatory power (BQ3). The gap between about 14.5% WAPE (deployable) and 10.6-11.4% (observed weather, days 1-14) quantifies what better weather information could be worth, at most.

**Comparison with research.** The signs of the rain, humidity and temperature associations agree with Gebhart and Noland (2014), who report that cold temperatures, rain and high humidity reduce bikeshare use on the same system. The magnitudes here are not directly comparable because that study uses a different design and unit of analysis.

**Alternative explanations.** The 2012 growth could reflect expansion, membership growth or novelty; weather coefficients absorb events and daylight; casual and registered counts reflect product definitions that changed during the period (the 3-day pass replaced the 5-day pass in autumn 2011; Capital Bikeshare, 2016). The cause of the late-October 2012 collapse is not established by the dataset; the dataset's own authors label it from an outside source that was not checked here.

**Limitations and uncertainty.** Two years of history means annual seasonality is seen twice and the model cannot separate trend from the annual cycle with confidence. The backtest has 23 hold-out origins, so differences between calendar-only models are within noise. Counts are censored demand. No station data limits rebalancing to timing. The chosen interval calibration is estimated on one selection window.

**Potential bias.** Selection of the model used only data before the hold-out; the observed-weather upper bound is optimistic by construction; flagged days are excluded from the main regression and the all-days run shows larger effects (rain -58.5%).

---

## 8. Recommendations

Benefits are described qualitatively; no cost or revenue saving is claimed because the data contains none.

| # | Horizon | Recommendation | Evidence | Action | Expected benefit | Difficulty | Risks | Stakeholders | Priority | Success measure |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Short | Roster against a calibrated interval, not a point forecast | Hold-out WAPE 14.5% (1-14 days), 17.5% (15-28); 80% interval coverage 77.6% raw, 84.8% calibrated | Publish weekly 28-day forecast with calibrated 80% band; hold buffer sized to the band | Fewer surprise shortfalls and idle shifts (not quantified) | Low | Calibration from one window; 2013 may differ | Operations manager | High | Rolling WAPE and 80% coverage tracked weekly |
| 2 | Short | Schedule rebalancing around demand peaks | Working-day peaks 07:00-08:59 and 16:00-19:59 (52.7% of rentals); non-working 11:00-18:59 (63.1%) | Start crews before 07:00 and 16:00 on working days | Bikes positioned before pressure | Low | System-wide only; station imbalance unknown | Fleet/rebalancing lead | High | Share of peak hours with stations empty or full (needs station data) |
| 3 | Short | Schedule maintenance in low-demand windows | 00:00-05:59 holds 2.1% of working-day rentals; Jan-Feb 2012 at 44.3-47.2% of peak month | Take bikes and stations out of service at night and in winter | Fewer rentals disrupted | Low | Night work cost and safety | Operations, fleet | High | Rentals lost during maintenance |
| 4 | Medium | Bad-weather contingency rule | Rain/snow -55.5%, wind -12.6% per 10 units, humidity -5.0% per 10 points | Pre-agree reduced roster levels when forecast rain is likely | Less over-staffing on wet days | Medium | Association not causation; forecast error | Operations manager | Medium | Roster-to-demand ratio on rain days |
| 5 | Medium | Evaluate real weather forecasts in the model | Observed-weather WAPE 10.6-11.4% (days 1-14) vs 14.5% | Archive weather forecasts and re-run the backtest | Possible accuracy gain (upper bound only) | Medium | Real forecasts are worse than observed weather | Operations, data team | Medium | Backtest WAPE with archived forecasts |
| 6 | Medium | Plan finance against user mix by day type | Casual share 12.9% (working) vs 30.6% (non-working), 2012 | Report casual and registered separately | Better mix expectations | Low | Product definitions changed | Finance | Medium | Mix forecast error |
| 7 | Long | Collect fleet, station and member counts | Growth +64.9% cannot be attributed | Add expansion variables to the dataset | Separate growth from underlying demand | High | Data availability | Strategy, finance | Medium | Trend explained by covariates |
| 8 | Long | Add station-level data | System-wide data cannot show where | Station-level hourly counts and availability | Targeted rebalancing | High | Data volume and privacy review | Fleet/rebalancing lead | Low | Station-hours with unmet demand |

---

## 9. Conclusion

**Summary.** Demand grew 64.9% from 2011 to 2012, with commuter-like registered users and leisure-like casual users, sharp working-day peaks and a midday weekend plateau. Rain, wind, humidity, holidays and temperature are strongly associated with demand. A calendar-only forecast reaches about 14.5% WAPE two weeks ahead and 17.5% four weeks ahead, no better than a 28-day average by a demonstrable margin; observed weather would lower the error to about 11%.

**Objectives.** All four business questions were answered where the data permits; the causes of growth and of the October 2012 anomaly could not be established. Headline numbers were independently re-computed (35 of 35 match).

**Future work.** Test real weather forecasts, add fleet and station data, extend the history beyond two years, and move from daily system totals to station-level hourly forecasts.

---

## References

Capital Bikeshare (2016) *System data*. Available at: https://capitalbikeshare.com/system-data (Accessed: 10 December 2026).

Capital Bikeshare (2022) *Data license agreement*. Available at: https://capitalbikeshare.com/data-license-agreement (Accessed: 10 December 2026).

Fanaee-T, H. (2013) *Bike Sharing* [Dataset]. UCI Machine Learning Repository. Available at: https://doi.org/10.24432/C5W894 (Accessed: 10 December 2026).

Fanaee-T, H. and Gama, J. (2014) 'Event labeling combining ensemble detectors and background knowledge', *Progress in Artificial Intelligence*, 2(2-3), pp. 113-127. Available at: https://doi.org/10.1007/s13748-013-0040-3.

Fishman, E., Washington, S. and Haworth, N. (2013) 'Bike share: a synthesis of the literature', *Transport Reviews*, 33(2), pp. 148-165. Available at: https://doi.org/10.1080/01441647.2013.775612.

Gebhart, K. and Noland, R.B. (2014) 'The impact of weather conditions on bikeshare trips in Washington, DC', *Transportation*, 41(6), pp. 1205-1225. Available at: https://doi.org/10.1007/s11116-014-9540-7.

Hyndman, R.J. and Athanasopoulos, G. (2021) *Forecasting: principles and practice*. 3rd edn. OTexts. Available at: https://otexts.com/fpp3/ (Accessed: 10 December 2026).

Hyndman, R.J. and Koehler, A.B. (2006) 'Another look at measures of forecast accuracy', *International Journal of Forecasting*, 22(4), pp. 679-688. Available at: https://doi.org/10.1016/j.ijforecast.2006.03.001.

Schuijbroek, J., Hampshire, R.C. and van Hoeve, W.-J. (2017) 'Inventory rebalancing and vehicle routing in bike sharing systems', *European Journal of Operational Research*, 257(3), pp. 992-1004. Available at: https://doi.org/10.1016/j.ejor.2016.08.029.

Vogel, P., Greiser, T. and Mattfeld, D.C. (2011) 'Understanding bike-sharing systems using data mining: exploring activity patterns', *Procedia - Social and Behavioral Sciences*, 20, pp. 514-523. Available at: https://doi.org/10.1016/j.sbspro.2011.08.058.

Data attribution: Fanaee-T, H. (2013), licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/); derived from Capital Bikeshare trip-history data. The data was aggregated and normalised by the dataset authors and further transformed in this project.

---

## Appendices

### Appendix A - Interactive dashboard

![Dashboard overview](../visuals/dashboard_overview.png)
*Figure 11. Overview of the interactive dashboard (`dashboards/bike_demand_dashboard.html`): KPI cards, trend with forecast and interval, profiles by user type, weather sensitivity and backtest accuracy. Specification: `docs/dashboard_spec.md`.*

### Appendix B - Cleaning audit (`results/cleaning_audit.csv`)

| Step | Table | Operation | Rows before | Rows after | Records affected |
|---|---|---|---|---|---|
| 1 | daily | Load, parse dates | 731 | 731 | 0 |
| 2 | daily | De-normalise weather (UCI formulas) | 731 | 731 | 731 |
| 3 | daily | Humidity 0% set to missing, interpolated (2011-03-10) | 731 | 731 | 1 |
| 4 | daily | Flag implausible apparent temperature (flag only) | 731 | 731 | 1 |
| 5 | daily | Decode season, weekday, weather, day type | 731 | 731 | 0 |
| 6 | daily | Flag unexplained days (robust z > 5); retained | 731 | 731 | 15 |
| 7 | hourly | Load, parse dates | 17,379 | 17,379 | 0 |
| 8 | hourly | De-normalise weather | 17,379 | 17,379 | 17,379 |
| 9 | hourly | Humidity 0% set to missing | 17,379 | 17,379 | 22 |
| 10 | hourly | Complete the 731 x 24 grid; absent hours get 0 rentals | 17,379 | 17,544 | 165 |
| 11 | hourly | Attach calendar fields (many-to-one join) | 17,544 | 17,544 | 0 |

Before and after: sums of `cnt` (3,292,679), `casual` (620,017) and `registered` (2,672,662) are identical in raw and clean daily and hourly tables.

### Appendix C - Validation summary

All 35 comparisons in `results/cross_validation.csv` match within tolerance (exact for counts; 0.05 percentage points for rounded percentages; 1e-6 for regression coefficients).

| Headline number | Primary | Independent | Method |
|---|---|---|---|
| Total rentals 2011 | 1,243,103 | 1,243,103 | SQL (sqlite3) |
| Total rentals 2012 | 2,049,576 | 2,049,576 | SQL |
| YoY growth (%) | 64.88 | 64.876 | SQL |
| Casual share 2012 (%) | 18.19 | 18.187 | SQL |
| Working-day peak share (%) | 52.7 | 52.685 | SQL |
| Non-working-day peak share (%) | 63.1 | 63.136 | SQL |
| Regression: year 2012 coefficient | 0.458912 | 0.458912 | NumPy least squares |
| Regression: rain/snow coefficient | -0.810495 | -0.810495 | NumPy least squares |
| Seasonal naive hold-out 1-14: WAPE (%) | 16.608 | 16.608 | NumPy re-implementation |
| 28-day average hold-out 1-14: WAPE (%) | 14.072 | 14.072 | NumPy re-implementation |
| ETS hold-out 1-14: MAE | 924.15 | 924.15 | NumPy re-scoring |
| ETS hold-out 1-14: WAPE (%) | 14.464 | 14.464 | NumPy re-scoring |
| ETS hold-out 15-28: WAPE (%) | 17.53 | 17.53 | NumPy re-scoring |

The ETS and SARIMA forecasts come from statsmodels and are re-scored, not re-fitted with a second library. Two clean rebuilds produced byte-identical result files, and 25 automated tests pass. Errors caught by validation: wrong season coding in the Readme, 165 hidden missing hours, and weekday confounding in accuracy by horizon day. Full detail: `docs/validation.md`.
