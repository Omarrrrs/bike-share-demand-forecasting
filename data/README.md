# Data

## Source

**Bike Sharing Dataset** — UCI Machine Learning Repository, dataset 275
(https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset). Created and donated by Hadi Fanaee-T
(LIAAD, INESC Porto, University of Porto), December 2013. System-wide hourly and daily counts of bike
rentals in the Capital Bikeshare system, Washington, D.C., 1 January 2011 – 31 December 2012, with weather
(from freemeteo.com) and DC holiday information added by the dataset authors.

## Folders

| Folder | Contents | In git? |
|---|---|---|
| `raw/` | `day.csv` (731 rows), `hour.csv` (17,379 rows), `Readme.txt` — **unmodified** files from the UCI zip; `SHA256SUMS.txt` with their checksums | Yes (1.2 MB) |
| `sample/` | First two weeks of 2012 from both files (unmodified rows), for a quick look | Yes |
| `processed/` | `daily_clean.csv`, `hourly_clean.csv` built by `python run_all.py` | No (rebuilt) |

## Licence and attribution

The UCI files are licensed under **Creative Commons Attribution 4.0 International (CC BY 4.0)**
(https://creativecommons.org/licenses/by/4.0/), which permits sharing and adaptation with appropriate
credit. The dataset's `Readme.txt` asks that publications using it cite Fanaee-T and Gama (2014).

> Data: Fanaee-T, H. (2013) Bike Sharing [Dataset]. UCI Machine Learning Repository.
> https://doi.org/10.24432/C5W894. Licensed under CC BY 4.0.
> Original publication: Fanaee-T, H. and Gama, J. (2014) 'Event labeling combining ensemble detectors and
> background knowledge', Progress in Artificial Intelligence, 2(2-3), pp. 113-127,
> doi:10.1007/s13748-013-0040-3.
> Derived from Capital Bikeshare system trip-history data (https://capitalbikeshare.com/system-data),
> provided under the Capital Bikeshare Data License Agreement
> (https://capitalbikeshare.com/data-license-agreement).
> This project is not affiliated with, or endorsed by, Capital Bikeshare or Lyft. The data was aggregated
> and normalised by the dataset authors and further transformed in this project (see `docs/cleaning_log.md`).

**Upstream terms.** The Capital Bikeshare Data License Agreement (version updated 11 January 2022) does not
allow the trip data to be distributed "as a stand-alone dataset", but allows it as source material in
analyses and reports published for non-commercial purposes, and forbids implying endorsement or using the
operator's trademarks. This repository is a non-commercial analysis in which the data is source material;
it uses no operator branding. This is an interpretation, not legal advice. If you prefer not to keep the
files in the repository, delete `data/raw/*.csv` and `data/raw/Readme.txt` and run the download script below.

## How to obtain the data again

```bash
python scripts/download_data.py          # downloads the UCI zip, checks SHA-256, extracts into data/raw/
python scripts/download_data.py --force  # overwrite existing files
```

The UCI server can be slow. Expected checksums:

| File | SHA-256 |
|---|---|
| `bike+sharing+dataset.zip` | `b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401` |
| `day.csv` | `a6bcf826782d3c0fbfdcbeead17cd0884185a0dafe8ff10cd48a874ee7ba18be` |
| `hour.csv` | `e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f` |
| `Readme.txt` | `b92c8628622948bf0828c43a1b315d1517c3d7fd63654730d0dea379b8e88175` |

`python run_all.py` verifies these checksums before every run and stops if a file differs.

## Important notes before using the data

- Counts are **rentals (trips)**, not people.
- `Readme.txt` gives a **wrong season coding** and a temperature formula that conflicts with the UCI page;
  see `docs/data_dictionary.md` for the evidence and the coding used here.
- 165 date-hours are absent from `hour.csv`; see `docs/data_quality_report.md`.
