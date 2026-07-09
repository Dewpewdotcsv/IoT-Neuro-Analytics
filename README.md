# Neuromotor Analytics Platform

This repository contains a python-based pipeline to process motion data (accelerometer and gyroscope) from an MPU6050 sensor to detect anomalies related to neuromotor conditions (such as micrographia and freezing of gait).

## Project Structure

- `backend/` - FastAPI backend to serve features and metrics.
- `frontend/` - Web dashboard for visualizing findings.
- `feature_engineering/` - Code to extract time-domain and frequency-domain features from raw sensor data.
- `signal_processing/` - Low-pass filtering and signal conditioning.
- `models/` - Scripts for model training (XGBoost) and SHAP analysis.
- `scripts/` - Utility scripts for data preparation and precomputation.
- `data/` - Output directories for extracted feature files and dataset versions.

## Setup and Usage

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the dashboard and backend**:
   ```bash
   ./run.sh
   ```
   Open `frontend/dashboard.html` in your browser or navigate to `http://localhost:8000/frontend/dashboard.html`.

## Dataset and Generation

The pipeline trains on `haptic_data.csv`. If you are generating this dataset dynamically, place your generation script (e.g., `generate_data.py`) in the root directory or under the `scripts/` folder so it is tracked together with the repository.

