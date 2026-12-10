# Phase 4 — Cleaning plan and audit trail

Raw files in `data/raw/` are never modified (SHA-256 checked at the start of every run). Cleaning is done by
`src/bikeshare/cleaning.py`; every operation is logged with rows before and after and the number of records
affected (`results/cleaning_audit.csv`), and totals are compared before and after
(`results/cleaning_before_after.csv`). **No row is deleted.**

## 1. Cleaning plan (written after profiling, before any change)

| # | Data issue | Evidence | Business impact | Proposed treatment | Justification | Validation |
|---|---|---|---|---|---|---|
| 1 | Weather stored as normalised 0–1 values, two conflicting formulas | Readme ×41/×50 vs UCI 47x−8/66x−16; UCI formula gives whole-degree `atemp` in 100% of hours | Temperature effects must be explained in degrees to stakeholders | Convert with UCI formulas: `temp_c`, `atemp_c`, `hum_pct`, `wind`; keep original columns in raw | Evidence-based choice (see data dictionary); linear transform, so model fit is unaffected | `test_uci_denormalisation_recovers_whole_numbers`; ranges −7.1 to 39 C (hourly) |
| 2 | Humidity 0% on 2011-03-10 (1 day; 22 hours) | Physically implausible | Would distort the humidity coefficient (one extreme point) | Daily: set to missing and linearly interpolate from adjacent days, flag. Hourly: set to missing, flag | Options considered: drop the day (loses a real demand day), mean impute (ignores season), interpolate (uses the neighbouring days' weather: chosen). One day of 731: negligible bias | Flag count = 1 day, 22 hours; no missing humidity remains in the daily table |
| 3 | Apparent temperature implausible on 2012-08-17 | 24 hours > 5 C below air temperature on a warm day | None if `atemp` is not used | Flag only (`flag_atemp_suspect`); do not use `atemp` in models | `atemp` is highly collinear with `temp`; air temperature is the better-measured variable | Flag count = 1 day |
| 4 | Undocumented / conflicting codes (`season`, `weekday`) | Calendar checks | Wrong labels would mislabel every chart | Decode: season 1 = winter; weekday 0 = Sunday; add `day_type`, labels | Verified against the calendar for all rows | `test_calendar_coding` |
| 5 | 165 absent date-hours on 76 days | Grid check; minimum present `cnt` is 1; daily totals equal the sum of hours present | Hourly averages and peak shares would be biased upward if absent hours were ignored | Complete the 731 × 24 grid; absent hours get 0 rentals and missing weather; flag (`flag_hour_imputed`) | Options: ignore (inflates hourly means for the affected hours), interpolate (invents rentals that the daily totals say did not happen), set to 0 (consistent with daily totals and with the evidence that zero-rental hours were omitted: chosen) | Rows 17,379 → 17,544; hourly total unchanged; `test_cleaning_preserves_rows_and_totals` |
| 6 | 15 days unexplained by calendar and weather | Robust z > 5 in the screening regression; hourly weather and absent hours inspected | Would bias weather coefficients; forecast errors on these days are unavoidable | Keep all days; flag (`flag_anomaly`); exclude from the main BQ2 regression and report a run with all days; keep in BQ3 | Real rentals (not recording errors) — see data quality report section 5 | Flag count = 15; BQ2 `n` = 716 (main) and 731 (all days) |
| 7 | Wind speed 0 in 2,180 hours | Calm or missing cannot be distinguished | Possible mild attenuation of the wind coefficient | Keep as recorded | No evidence to separate calm from missing; daily wind is an average of 24 hours, which dilutes the issue | Documented limitation |
| 8 | Duplicates | 0 duplicate dates / date-hours | None | No action | — | `test_no_duplicate_keys_or_nan` |
| 9 | Outlying counts (very high or low days) | Distribution checks | Real demand | No capping or removal | Extreme days are real operations; capping would understate risk | Totals unchanged |

## 2. Audit trail (`results/cleaning_audit.csv`)

| Step | Table | Operation | Rows before | Rows after | Records affected |
|---|---|---|---|---|---|
| 1 | daily | Load `day.csv`; parse date | 731 | 731 | 0 |
| 2 | daily | Convert normalised weather to physical units (UCI formulas) | 731 | 731 | 731 |
| 3 | daily | Humidity 0% → missing → linear interpolation; flagged | 731 | 731 | 1 |
| 4 | daily | Flag implausible apparent temperature | 731 | 731 | 1 |
| 5 | daily | Decode season, weekday, weather labels, day type | 731 | 731 | 0 (labels added) |
| 6 | daily | Flag days unexplained by calendar and weather; retained | 731 | 731 | 15 |
| 7 | hourly | Load `hour.csv`; parse date | 17,379 | 17,379 | 0 |
| 8 | hourly | Convert normalised weather to physical units | 17,379 | 17,379 | 17,379 |
| 9 | hourly | Humidity 0% → missing (not imputed) | 17,379 | 17,379 | 22 |
| 10 | hourly | Complete the 731 × 24 grid; absent hours = 0 rentals; flagged | 17,379 | 17,544 | 165 |
| 11 | hourly | Attach calendar fields from the daily table (validated many-to-one join) | 17,544 | 17,544 | 0 |

## 3. Before and after (`results/cleaning_before_after.csv`)

| Table | Measure | Raw | Clean | Difference |
|---|---|---|---|---|
| daily | rows | 731 | 731 | 0 |
| daily | sum of `cnt` | 3,292,679 | 3,292,679 | 0 |
| daily | sum of `casual` | 620,017 | 620,017 | 0 |
| daily | sum of `registered` | 2,672,662 | 2,672,662 | 0 |
| daily | missing humidity values | 1 (recorded as 0%) | 0 | −1 (interpolated) |
| hourly | rows | 17,379 | 17,544 | +165 (completed grid) |
| hourly | sum of `cnt` | 3,292,679 | 3,292,679 | 0 |
| hourly | missing humidity values | 22 (recorded as 0%) | 187 | +165 (no weather for absent hours) |

## 4. Bias and sample-size notes

- No observation is removed from the analysis tables, so there is no sample-size loss from cleaning.
- The BQ2 main model uses 716 of 731 days (15 flagged days excluded); the all-days run shows the effect of
  that choice (`results/bq2_sensitivity_total.csv`).
- Setting absent hours to 0 lowers hourly averages slightly compared with ignoring them; given that the
  daily totals already exclude any rentals in those hours, 0 is the value consistent with the source.
