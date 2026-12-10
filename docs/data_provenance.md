# Phase 2 — Data acquisition and provenance

Information in this document is split into three kinds and labelled throughout:

- **Verified**: read in the source named next to it (web page, paper or the files themselves).
- **Assumption**: a reasonable inference, stated as such.
- **Unknown**: could not be established; the consequence for the analysis is noted.

Sources were accessed on 10 December 2026.

## 1. Summary

| Item | Value | Status |
|---|---|---|
| Dataset | Bike Sharing Dataset (UCI Machine Learning Repository, id 275): `day.csv`, `hour.csv`, `Readme.txt` | Verified (UCI page) |
| Creator / donor | Hadi Fanaee-T (LIAAD, INESC Porto, University of Porto); donated 19 Dec 2013 | Verified (UCI page, Readme.txt) |
| Publisher | UCI Machine Learning Repository; DOI 10.24432/C5W894 | Verified (UCI page, DataCite) |
| Upstream source | Capital Bikeshare public trip history, Washington, D.C. | Verified (Readme.txt; Fanaee-T and Gama, 2014) |
| Source URL | https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset | Verified |
| Download used | `bike_sharing_dataset.zip`, SHA-256 `b70182d0…5401`; files dated 20 Dec 2013 inside the zip | Verified (local checksum) |
| Licence | Creative Commons Attribution 4.0 International (CC BY 4.0) | Verified (UCI page) |
| Period | 1 Jan 2011 – 31 Dec 2012 | Verified (files, paper) |
| Real or synthetic | Real usage logs, aggregated and normalised by the dataset authors | Verified (paper calls it the "usage log of a real bike sharing system") |
| Update frequency | Static snapshot; no versioning on the UCI page | Assumption (no versions listed; zip dated Dec 2013) |

## 2. How the data was collected (verified: Fanaee-T and Gama, 2014, sec. 3.1; Readme.txt)

1. The operator's software records every rental: duration, start and end date-time, start and end station,
   bike number and member type.
2. The authors took the public trip history for 2011 and 2012 — 3,807,587 trip records. They chose these
   two years "to avoid trend issues".
3. Trips were aggregated to **hourly** (17,379 hours) and **daily** (731 days) counts, split into casual
   and registered.
4. Hourly weather history for Washington, D.C. (temperature, apparent temperature, wind speed, humidity
   and other fields) was taken from freemeteo.com. An hour without a weather report was given the closest
   report: maximum gap 292 minutes, mean 3 minutes, standard deviation 14 minutes.
5. Official DC holidays (from the DC Department of Human Resources holiday schedule) were combined with
   weekends into a working-day flag.
6. Each hour was graded into one of four weather situations (good, cloudy, bad, very bad). Daily weather
   values are daily averages of the hourly values.
7. Continuous weather variables were normalised to 0–1 (formulas: see section 6).

**Original purpose (verified):** academic research on event labelling and anomaly detection, using bike-share
usage "as a supportive source". The Readme lists two associated tasks: regression of hourly or daily counts
on environmental and seasonal settings, and event/anomaly detection.

## 3. What a row represents

| File | Grain | Rows | Status |
|---|---|---|---|
| `day.csv` | One calendar day, whole system | 731 | Verified |
| `hour.csv` | One clock hour of one day, whole system | 17,379 of 17,544 possible | Verified (count); reason for absent hours unknown |

Counts are **rentals (trips)**, not people. One member can make many trips. There is no station, rider or
trip-duration information in these files.

## 4. Population and coverage

- **Population (verified):** all rentals recorded in the public trip history for 2011–2012, aggregated to
  system-wide totals.
- **Geography:** "Washington D.C., USA" (Readme, paper). **Unknown:** whether trips at stations outside the
  District (for example in Arlington, VA) are included.
- **User types:** "registered" and "casual". **Verified** current operator definitions: registered = annual,
  30-day or day-key members; casual = single-trip, 24-hour, 3-day or 5-day passes (Capital Bikeshare, 2016).
  The 3-day pass replaced the 5-day pass in fall 2011 (same source). **Unknown:** the exact 2011–2012
  product-to-group mapping.
- **Trip filters:** the operator's current files exclude staff service trips, trips to or from test stations
  and trips under 60 seconds (Capital Bikeshare, 2016). **Unknown:** whether these filters were applied to
  the files the authors downloaded in 2013.

## 5. Licence and redistribution

| Layer | Terms | Status |
|---|---|---|
| UCI files | CC BY 4.0: sharing and adaptation for any purpose with appropriate credit | Verified (UCI page) |
| Readme.txt licence section | Publications using the data must cite Fanaee-T and Gama | Verified |
| Upstream trip data | Capital Bikeshare Data License Agreement (version updated 11 Jan 2022): use, modify and distribute for any lawful purpose; **no** hosting or distribution of the Data "as a stand-alone dataset"; inclusion "as source material" in analyses or reports published for non-commercial purposes is allowed; no implied affiliation or endorsement; no use of trademarks or logos without permission | Verified (2022 version). **Unknown:** the terms in force in 2013, and whether hourly/daily aggregates count as "the Data" |

**Decision.** The three UCI files are committed unmodified in `data/raw/` (1.2 MB in total), with full
attribution, as source material for a non-commercial portfolio analysis. The analysis, not the data, is the
content of the repository. No operator branding or logos are used, and the README, report and dashboard
state that the project is not affiliated with or endorsed by Capital Bikeshare or Lyft. This is an
interpretation of the two licences, not legal advice; the conservative alternative (delete `data/raw/` and
use `scripts/download_data.py`) is supported.

## 6. Conflicting documentation (verified conflicts, resolved with evidence)

| Topic | `Readme.txt` | UCI dataset page | Evidence from the data | Decision |
|---|---|---|---|---|
| Season coding | 1 = spring, 2 = summer, 3 = fall, 4 = winter | 1 = winter, 2 = spring, 3 = summer, 4 = fall | Season 1 covers Dec–Mar and changes on 21 Mar, 21 Jun, 23 Sep and 21 Dec | **UCI coding** (1 = winter, astronomical seasons) |
| Temperature `temp` | value × 41 | (t + 8) / 47, i.e. t = 47 × value − 8 | Not decisive on its own (file rounded to 0.02); see `atemp` | **UCI formula** |
| Apparent temperature `atemp` | value × 50 | t = 66 × value − 16 | UCI formula gives whole degrees for 100% of hours; Readme formula for 7% (`results/dq_denormalisation_test.csv`). In mild, calm hours apparent minus air temperature is 0.5 C (median) with UCI formulas vs 3.7 C with Readme formulas (`results/dq_apparent_vs_air_temperature.csv`) | **UCI formula** |
| Humidity, wind | ÷ 100, ÷ 67 | ÷ 100, ÷ 67 | Both give whole numbers for 100% of hours | Agreed |
| Number of instances | 17,379 hours | 17,389 instances; "Has Missing Values: No" | File has 17,379 rows; 165 date-hours are absent | File is correct; UCI metadata is inconsistent |
| Paper year | 2013, pp. 1–15 (online-first) | 2013 | Crossref: vol. 2, issue 2–3, pp. 113–127, print 2014, online 26 Nov 2013 | Cite as 2014 with final pages |

With the UCI formula the hourly air temperature ranges from −7.1 C to 39.0 C; with the Readme formula from
+0.8 C to 41.0 C. A two-year minimum above freezing would be unusual for Washington winters, which also
favours the UCI formula, but this was **not** checked against independent weather records. The wind-speed
**unit** is not documented (only "divided by 67"), so wind is reported in dataset units.

## 7. Known limitations and potential biases

1. **Censored demand (assumption, analytical inference).** Counts are realised rentals. When a station is
   empty or full, lost demand is not recorded, so counts understate demand at peaks.
2. **No location data.** Results describe *when* the system is busy, not *where*.
3. **Two years only.** The annual cycle is observed twice; trend and annual seasonality cannot be cleanly
   separated, and forecasts are evaluated on a single year.
4. **Structural growth (assumption).** A system launched in 2010 may have grown through new stations,
   bikes and members. None of these are in the data, so growth cannot be attributed. The authors chose
   2011–2012 "to avoid trend issues", yet 2012 rentals are much higher than 2011 (see BQ1).
5. **Weather measurement.** One third-party source, unspecified station, gaps filled with the nearest
   report (up to 292 minutes away), daily values averaged, weather situation 4 in only 3 hourly rows.
6. **Observed vs forecast weather.** Models using observed weather overstate what could be achieved in
   operation, where only weather forecasts exist (treated as an upper bound in BQ3).
7. **Event flags.** Only DC government holidays are flagged; storms, festivals and federal events are not.
8. **Product changes** during the period (5-day pass replaced by 3-day pass in fall 2011) may shift the
   casual/registered split.
9. **Generalisability.** One city, 2011–2012, docked bikes only, before e-bikes and dockless schemes.
10. **Data errors** found in profiling (humidity 0% on 2011-03-10; implausible apparent temperature on
    2012-08-17): see `docs/data_quality_report.md`.

## 8. Unknowns that matter, and how the analysis handles them

| Unknown | Consequence | Handling |
|---|---|---|
| Why 165 date-hours are absent | Absent hours could be zero-rental hours, outages or data loss | Daily totals equal the sum of hours present, so absent hours are treated as 0 rentals and flagged; 98 of 165 fall between 02:00 and 05:59 |
| Correct temperature formula | Temperature thresholds in C depend on it | UCI formula chosen on evidence; both formulas documented |
| Cause of late-October 2012 collapse | Cannot be asserted from the data | The dataset authors labelled 2012-10-30 "Sandy" after a web search (Fanaee-T and Gama, 2014); not independently verified here. Days are flagged, not deleted |
| System expansion 2011–2012 | Growth cannot be attributed | Year term in models; growth described, not explained |
| Freemeteo station and terms | Weather accuracy unknown | Weather effects reported as associations with uncertainty |

## 9. Attribution text (used in README, report and dashboard)

> Data: Fanaee-T, H. (2013) Bike Sharing [Dataset]. UCI Machine Learning Repository.
> https://doi.org/10.24432/C5W894. Licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).
> Original publication: Fanaee-T, H. and Gama, J. (2014) 'Event labeling combining ensemble detectors and
> background knowledge', Progress in Artificial Intelligence, 2(2-3), pp. 113-127,
> doi:10.1007/s13748-013-0040-3. Derived from Capital Bikeshare system trip-history data
> (https://capitalbikeshare.com/system-data), provided under the Capital Bikeshare Data License Agreement.
> This project is not affiliated with, or endorsed by, Capital Bikeshare or Lyft. The data was aggregated and
> normalised by the dataset authors and further transformed in this project.

## References

- Capital Bikeshare (2016) *System data*. Available at: https://capitalbikeshare.com/system-data (Accessed: 10 December 2026).
- Capital Bikeshare (2022) *Data license agreement*. Available at: https://capitalbikeshare.com/data-license-agreement (Accessed: 10 December 2026).
- Fanaee-T, H. (2013) *Bike Sharing* [Dataset]. UCI Machine Learning Repository. Available at: https://doi.org/10.24432/C5W894 (Accessed: 10 December 2026).
- Fanaee-T, H. and Gama, J. (2014) 'Event labeling combining ensemble detectors and background knowledge', *Progress in Artificial Intelligence*, 2(2-3), pp. 113-127. Available at: https://doi.org/10.1007/s13748-013-0040-3.
