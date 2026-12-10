# Phase 3 — Data dictionary

Profiling output behind this document: `results/dq_column_profile.csv` and `results/dq_checks.csv`.

## 1. Tables, grain and keys

| Table | File | Grain (one row = …) | Rows | Primary key | Relationship |
|---|---|---|---|---|---|
| Daily (raw) | `data/raw/day.csv` | one calendar day, whole system | 731 | `dteday` (unique) | 1 day : 0..24 hourly rows |
| Hourly (raw) | `data/raw/hour.csv` | one clock hour of one day, whole system | 17,379 | (`dteday`, `hr`) (unique) | many : 1 to daily via `dteday` |
| Daily (clean) | `data/processed/daily_clean.csv` | one calendar day | 731 | `date` | — |
| Hourly (clean) | `data/processed/hourly_clean.csv` | one clock hour, complete 731 × 24 grid | 17,544 | (`date`, `hr`) | many : 1 to daily via `date` (validated `many_to_one`) |

`instant` is a row number (1..n) in both raw files, not a business key: it is not shared between the files.
There are no foreign keys to other tables, no personal data and no identifiers of people, stations or bikes.

**Variable types.** Temporal: `dteday`, `yr`, `mnth`, `hr`, `weekday`, `season`. Categorical (coded):
`season`, `holiday`, `workingday`, `weathersit`. Numerical: `temp`, `atemp`, `hum`, `windspeed` (continuous,
normalised); `casual`, `registered`, `cnt` (counts). **Potential leakage:** `casual` and `registered` sum to
`cnt`, so neither may be used to predict `cnt`. Observed weather of a future day is not known at forecast time
(treated as an upper bound in BQ3).

## 2. Raw columns (both files unless stated)

| Column | Business meaning | Type | Unit | Allowed values | Missing representation | Example | Analytical relevance | Known quality concerns |
|---|---|---|---|---|---|---|---|---|
| `instant` | Row index | int | — | 1..n | none | 366 | None (drop for analysis) | Not a stable key |
| `dteday` | Calendar date | date (YYYY-MM-DD) | day | 2011-01-01 – 2012-12-31 | none | 2012-01-01 | Time axis, join key | None found |
| `season` | Astronomical season | int code | — | 1 = winter, 2 = spring, 3 = summer, 4 = fall | none | 1 | Seasonality control | **Readme.txt coding is wrong** (says 1 = spring); data matches UCI page: season 1 runs 21 Dec – 20 Mar |
| `yr` | Year | int code | — | 0 = 2011, 1 = 2012 | none | 1 | Trend / growth | None found |
| `mnth` | Month | int | — | 1–12 | none | 1 | Seasonality | None found |
| `hr` (hourly only) | Hour of day | int | hour (start of hour) | 0–23 | absent row (165 date-hours) | 21 | Intraday profile | 165 date-hours absent (section 4) |
| `holiday` | DC public holiday | int flag | — | 0/1 | none | 0 | Calendar effect | 21 days flagged; 2 are DC-specific (2011-04-15, 2012-04-16), not US federal; storms and events not flagged |
| `weekday` | Day of week | int code | — | **0 = Sunday** … 6 = Saturday | none | 0 | Weekly profile | Coding undocumented; verified from the calendar (2011-01-01, a Saturday, is 6) |
| `workingday` | Neither weekend nor holiday | int flag | — | 0/1 | none | 0 | Day type | Consistent with `weekday` and `holiday` on all 731 days |
| `weathersit` | Weather situation grade | int code | — | 1 clear/partly cloudy; 2 mist/cloudy; 3 light rain or snow; 4 heavy rain, snow or fog | none | 1 | Weather effect | Code 4 in only 3 hourly rows, never in `day.csv`; daily value = rounded mean of hourly grades on 99.7% of days (rule undocumented) |
| `temp` | Air temperature, normalised | float | 0–1 | 0.02–1.00 (hourly) | none | 0.24 | Weather effect | Two conflicting de-normalisation formulas (section 3) |
| `atemp` | Apparent ("feels-like") temperature, normalised | float | 0–1 | 0–1 | none | 0.2121 | Not used in models (collinear with `temp`) | 24 hours on 2012-08-17 are > 5 C below air temperature on a warm day: implausible |
| `hum` | Relative humidity, normalised | float | ÷ 100 | 0–1 | none, but 0 is used where a value is implausible | 0.41 | Weather effect | 22 hourly values (all on 2011-03-10) and 1 daily value are exactly 0 |
| `windspeed` | Wind speed, normalised | float | ÷ 67 | 0–0.85 | none; 0 may mean calm or missing | 0.3284 | Weather effect | Unit undocumented; 2,180 hourly zeros (calm and missing cannot be told apart) |
| `casual` | Rentals by casual (short-term pass) users | int | rentals | ≥ 0 | none | 686 | Segment analysis | Trips, not people |
| `registered` | Rentals by registered members | int | rentals | ≥ 0 | none | 1,608 | Segment analysis | Trips, not people |
| `cnt` | Total rentals = `casual` + `registered` | int | rentals | ≥ 0 | none | 2,294 | Target variable | Equals the sum of its parts in every row of both files |

Ranges: daily `cnt` 22–8,714 (mean 4,504); hourly `cnt` 1–977 (mean 189).

## 3. De-normalisation (decision)

| Variable | Formula used (UCI page) | Readme.txt alternative | Physical range, hourly (UCI) |
|---|---|---|---|
| `temp` → `temp_c` | 47 × temp − 8 | 41 × temp | −7.1 to 39.0 C |
| `atemp` → `atemp_c` | 66 × atemp − 16 | 50 × atemp | −16.0 to 50.0 C |
| `hum` → `hum_pct` | 100 × hum | same | 0–100 % (0 treated as missing) |
| `windspeed` → `wind` | 67 × windspeed | same | 0–57 (unit undocumented) |

Why the UCI formulas: the UCI `atemp` formula turns every hourly value into a whole number of degrees, the
Readme formula only 7% of them (`results/dq_denormalisation_test.csv`); and in mild, calm hours the UCI
formulas put apparent temperature 0.5 C above air temperature (median), the Readme formulas 3.7 C
(`results/dq_apparent_vs_air_temperature.csv`). Physical thresholds in this project (e.g. "a 5 C day")
depend on this choice; all model inputs are linear transforms, so the *shape* of the temperature
relationship does not.

## 4. Cleaned tables: derived columns

### `daily_clean.csv` (731 rows)

| Column | Meaning | Derivation |
|---|---|---|
| `date` | Calendar date | `dteday` |
| `year`, `month` | Calendar year and month | from `date` |
| `season`, `season_name` | Season code and label | `season` decoded with UCI coding |
| `weekday`, `dow` | Day of week code and label | `weekday` decoded (0 = Sun) |
| `holiday`, `workingday` | Flags as in raw | unchanged |
| `day_type` | Working day / Weekend / Holiday | from `holiday` and `workingday` |
| `weathersit`, `weather_label` | Weather grade and label | decoded |
| `temp_c`, `atemp_c` | Air and apparent temperature (C) | UCI formulas |
| `hum_pct` | Relative humidity (%) | 100 × `hum`; the single 0% day (2011-03-10) replaced by linear interpolation |
| `wind` | Wind speed (dataset units) | 67 × `windspeed` |
| `casual`, `registered`, `cnt` | Rentals | unchanged |
| `absent_hours` | Hours of this day absent from `hour.csv` | count against the 24-hour grid |
| `flag_hum_interpolated` | 1 if humidity was interpolated | cleaning step 3 |
| `flag_atemp_suspect` | 1 if apparent temp > 5 C below air temp on a day above 15 C | cleaning step 4 |
| `flag_anomaly` | 1 if calendar and weather cannot explain the day (\|robust z\| > 5) | `results/dq_anomaly_days.csv` |
| `day_index` | Days since 2011-01-01 | for trend terms |

### `hourly_clean.csv` (17,544 rows)

Same calendar and weather columns as the daily table, plus `datetime` (date + hour), `hr`,
`flag_hour_imputed` (1 for the 165 date-hours absent from `hour.csv`, whose counts are set to 0 and whose
weather is left missing) and `flag_hum_zero` (1 for the 22 hours with humidity recorded as 0, set to missing).

## 5. Analytical metrics derived from the data

| Metric | Formula | Grain |
|---|---|---|
| Casual share | Σ casual / Σ cnt | any period |
| YoY growth | Σ cnt (2012) / Σ cnt (2011) − 1 | year |
| Hourly share | Σ cnt in hour h / Σ cnt of the day type (ratio of sums, 2011–2012) | day type × hour |
| Peak hour | hourly share ≥ 1.5 / 24 | day type × hour |
| Daily busiest hour | max over h of hourly `cnt` for a date | day |
| Forecast error metrics | MAE, WAPE, bias, MASE, coverage (see `docs/methodology.md`) | forecast origin × horizon |
