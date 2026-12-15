#!/usr/bin/env bash
# Runs the whole project from the raw IGC files. Usage: bash run_pipeline.sh
set -euo pipefail
cd "$(dirname "$0")"

echo "Step 1: parse and inspect"
python scripts/01_inspect.py data/raw data/processed
mkdir -p results/step1 && cp data/processed/data_quality.csv results/step1/

echo "Step 2: clean, kinematics, EDA"
python scripts/02_clean.py data/processed data/clean
mkdir -p results/step2 && cp data/clean/cleaning_log.csv results/step2/
python scripts/02b_eda.py data/clean reports/figures
mv reports/figures/eda_summary.csv results/step2/

echo "Step 3: circling detection"
python scripts/03_circling.py data/clean results/step3
python scripts/03b_circling_figs.py data/clean results/step3 reports/figures

echo "Step 4: wind estimation"
python scripts/04_wind.py data/clean results/step3 results/step4
python scripts/04b_wind_figs.py data/clean results/step3 results/step4 reports/figures

echo "Step 5: anomaly detection"
python scripts/05_anomaly.py data/processed data/clean results/step3 results/step5
python scripts/05b_anomaly_figs.py results/step5 reports/figures

echo "Step 6: robustness and validation"
# model wind: data/external/model_wind_thermals.csv is included; to download it again run
#   python scripts/06a_fetch_model_wind.py results/step4/real_thermals.csv data/external/model_wind_thermals.csv
python scripts/06_validation.py data/processed data/clean results data/external/model_wind_thermals.csv
python scripts/06b_validation_figs.py results reports/figures

echo "Done."
