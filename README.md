# Wind estimation and anomaly detection from glider flight logs

Estimates the horizontal wind from glider flight logs (IGC files) and detects sensor anomalies in the same data.
Several wind estimators from the literature are implemented and compared on 14 real cross-country flights
(Spain, United Kingdom, Namibia, South Africa) and on synthetic flights with known wind.

## Project structure

```
glider-wind-anomaly/
├── README.md               this file
├── requirements.txt        Python packages
├── run_pipeline.sh         runs every step from the raw data
├── data/
│   ├── README.md           data sources and file naming
│   ├── flights.csv         flight codes F01-F14 with WeGlide ID, site, glider, logger
│   ├── raw/                14 IGC flight logs
│   └── external/           ECMWF model wind per thermal (Open-Meteo)
├── src/                    library code
│   ├── igc_parser.py       IGC parser incl. LXNAV extension channels (airspeed, engine noise, wind)
│   ├── preprocess.py       cleaning, uniform time grid, kinematics, sync of flight-computer wind
│   ├── circling.py         circling detectors (threshold, window rule, PELT) and scores
│   ├── wind.py             four wind estimators, one estimate per thermal
│   ├── anomaly.py          fault injection, features, anomaly detectors, scores
│   └── synth.py            synthetic flights with known circling phases and wind
├── scripts/                one script per step
│   ├── 01_inspect.py       step 1: parse, data-quality table
│   ├── 02_clean.py         step 2: cleaning and kinematics
│   ├── 02b_eda.py          step 2: exploratory plots
│   ├── 03_circling.py      step 3: tune, test and apply circling detectors
│   ├── 03b_circling_figs.py
│   ├── 04_wind.py          step 4: wind on synthetic and real flights
│   ├── 04b_wind_figs.py
│   ├── 05_anomaly.py       step 5: injected faults, detectors, evaluation
│   ├── 05b_anomaly_figs.py
│   ├── 06_validation.py    step 6: robustness sweeps, model-wind comparison
│   ├── 06a_fetch_model_wind.py  downloads the model wind (needs internet)
│   └── 06b_validation_figs.py
├── results/                tables per step (CSV) and circling masks
├── reports/figures/        all figures
├── app/                browser web app: drop an IGC file, get thermals, wind and a sensor check
├── docs/
│   ├── Ajay_Vignesh_Project_Pack_Glider_Wind_Anomaly.pdf  all documents in one PDF
│   ├── cover_letter/       project cover letter: LaTeX source and PDF
│   ├── project_plan/       goal, research questions, work plan: LaTeX source and PDF
│   ├── literature_review/  LaTeX source, figures and PDF
│   ├── report/             technical report: LaTeX source and PDF
│   ├── slides/             6-slide presentation: PowerPoint, PDF and build script
│   ├── video/              90-second animated explainer (MP4) and the script that draws it
│   ├── what_i_tried.md     iterations, failures and decisions
│   └── development_log.pdf the same log as PDF
└── tools/make_zip.sh       packs the project into one zip
```

## How to run

```bash
git clone https://github.com/ajayvighnesh/glider-wind-anomaly.git
cd glider-wind-anomaly
pip install -r requirements.txt
bash run_pipeline.sh        # about 2 minutes
```

Intermediate data (`data/processed/`, `data/clean/`) is not stored in the repository; `run_pipeline.sh` recreates it.

## Results

- **Data:** 14 flights, 360,155 GPS fixes, 112 flight hours; 12 flights log true airspeed, 9 log the flight computer's wind.
- **Kinematics check:** computed ground speed matches the logger's own ground speed within 0.2-0.9 km/h (median) on every flight.
- **Circling detection:** F1 = 0.99 on held-out synthetic flights; 600 thermals found in the 13 thermal flights.
- **Wind estimation (503 thermals with at least one full circle):**

| Method | Synthetic error, median (m/s) | vs flight computer, median (m/s) |
|---|---|---|
| A ground-speed fit | 1.28 | 0.76 |
| B circle drift | 0.86 | 1.64 |
| C airspeed variance (Weinzierl) | 1.25 | 0.77 |
| D airspeed-aided fit | **0.49** | **0.69** |

  Synthetic errors are for 1 s logging, wind vector error against the known wind.
- **Anomaly detection (7 injected fault types, 7 held-out test flights):**

| Detector | Point-wise F1 | Alarms per hour without faults |
|---|---|---|
| R physical rules | 0.45 | 0.8 |
| M2 rolling MAD per flight phase | 0.37 | 4.5 |
| I Isolation Forest | 0.08 | 3.0 |
| S slow-fault detector | 0.48 | 1.8 |
| **E ensemble (R + M2 + S)** | **0.58** | 6.2 |
| random baseline | 0.10 | 77.5 |

  Spikes, dropouts and frozen sensors: 100 % found by the ensemble. Slow drift and airspeed bias: about 50 %.
- **Robustness and validation:**
  - GPS noise (0.5-5 m) and logging interval (1-8 s) hardly affect the wind estimates on synthetic flights; airspeed variation within a thermal is the main error source.
  - The anomaly ensemble finds every position jump of 25 m or more, altitude drifts of 100 m (91 %) and airspeed biases of 30 % (92 %).
  - Against ECMWF model wind, all methods differ by about 2.7 m/s (median), close to the 2.1 m/s by which nearby gliders differ from each other: the model comparison shows no large bias but cannot rank the methods.

**Web app:** `app/` holds a browser version of the analysis. Drop an IGC file and it shows the thermals, the wind in each one and a sensor check (see `app/README.md`).

A 90-second animated explainer of the project: `docs/video/Glider_Wind_and_Anomaly_Detection_Explainer.mp4`.

Everything in one PDF (cover letter, project plan, literature review, report, slides, development log): `docs/Ajay_Vignesh_Project_Pack_Glider_Wind_Anomaly.pdf`.

The full write-up is in `docs/report/report.pdf`; a 6-slide summary is in `docs/slides/glider_wind_anomaly_slides.pptx` (PDF: `docs/slides/glider_wind_anomaly_slides.pdf`; rebuilt by `docs/slides/build.js`). See `docs/what_i_tried.md` (PDF: `docs/development_log.pdf`) for the iterations behind each step.
