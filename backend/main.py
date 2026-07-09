from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import pandas as pd
import numpy as np
import io
import json
import pickle
import os
import sys

# Ensure the current directory is in sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from feature_engineering.extractor import extract_features
from signal_processing.filters import butter_lowpass_filter, noise_variance
from backend.biomarkers import compute_biomarkers

app = FastAPI(title="Neuromotor Analytics API")

# Allow CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from fastapi.staticfiles import StaticFiles
app.mount("/frontend", StaticFiles(directory="frontend"), name="frontend")

# Load Models
try:
    with open('models/saved/best_model.pkl', 'rb') as f:
        model = pickle.load(f)
    with open('models/saved/label_encoder.pkl', 'rb') as f:
        le = pickle.load(f)
    with open('models/saved/feature_names.json', 'r') as f:
        feature_names = json.load(f)
except Exception as e:
    print("Warning: Model files not found. Ensure training has been run.")
    model, le, feature_names = None, None, None


@app.post("/upload")
async def upload_data(file: UploadFile = File(...)):
    """
    Receives CSV file and triggers full pipeline.
    """
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Only CSV files allowed")
    
    contents = await file.read()
    try:
        df = pd.read_csv(io.StringIO(contents.decode('utf-8')))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid CSV: {e}")
        
    # Check columns
    required_cols = ['timestamp', 'ax', 'ay', 'az', 'gx', 'gy', 'gz']
    if not all(col in df.columns for col in required_cols):
        raise HTTPException(status_code=400, detail=f"Missing columns. Need: {required_cols}")
        
    # Process features
    features_df = extract_features(df)
    
    # Store processed data locally to serve subsequent requests
    # In a real app, use a DB or cache. Here we save to disk for simplicity.
    df.to_csv('data/current_session.csv', index=False)
    features_df.to_csv('data/current_features.csv', index=False)
    
    # Inference
    if model is not None:
        X = features_df[feature_names]
        preds = model.predict(X)
        pred_labels = le.inverse_transform(preds)
        
        state_counts = pd.Series(pred_labels).value_counts().to_dict()
    else:
        state_counts = {}

    return {
        "status": "success",
        "samples": len(df),
        "windows": len(features_df),
        "state_distribution": state_counts
    }


# Global Dataset Cache for fast slicing
global_df = None
try:
    global_df = pd.read_csv('data/current_session.csv')
except Exception:
    pass

@app.get("/analyze")
def analyze_signal(axis: str = 'ax', window: int = 200, start_pct: int = 0):
    """
    Returns raw and filtered signals for the explorer view. Uses in-memory dataframe.
    """
    global global_df
    if global_df is None:
        try:
            global_df = pd.read_csv('data/current_session.csv')
        except:
            raise HTTPException(status_code=404, detail="No data uploaded yet")
            
    if axis not in global_df.columns and axis not in ['tremor', 'accel']:
        axis = 'ax'
        
    start_idx = int((start_pct / 100.0) * max(0, len(global_df) - window))
    slice_df = global_df.iloc[start_idx:start_idx + window]
    
    if axis in slice_df.columns:
        raw_signal = slice_df[axis].values
    else:
        raw_signal = slice_df['ax'].values
        
    filtered_signal = butter_lowpass_filter(raw_signal)
    
    var_raw = float(np.var(raw_signal))
    var_filt = float(np.var(filtered_signal))
    reduction = ((var_raw - var_filt) / var_raw * 100) if var_raw > 0 else 0
    
    return {
        "raw": raw_signal.tolist(),
        "filtered": filtered_signal.tolist(),
        "variance_raw": var_raw,
        "variance_filtered": var_filt,
        "noise_reduction_pct": reduction,
        "labels": list(range(len(raw_signal)))
    }


import math

def clean_nan(obj):
    if isinstance(obj, dict):
        return {k: clean_nan(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [clean_nan(v) for v in obj]
    elif isinstance(obj, float) and math.isnan(obj):
        return None
    return obj

@app.get("/metrics")
def get_metrics():
    """
    Returns ML metrics loaded from the reports directory.
    """
    try:
        with open('reports/metrics.json', 'r') as f:
            metrics = json.load(f)
        with open('reports/confusion_matrix.json', 'r') as f:
            cm = json.load(f)
        metrics['confusion_matrix'] = cm
        return clean_nan(metrics)
    except Exception as e:
        raise HTTPException(status_code=404, detail="Metrics not found")


@app.get("/feature-importance")
def get_feature_importance():
    try:
        with open('reports/feature_importance.json', 'r') as f:
            feat_imp = json.load(f)
        with open('reports/shap_values.json', 'r') as f:
            shap_vals = json.load(f)
        return clean_nan({
            "importance": feat_imp,
            "shap": shap_vals
        })
    except Exception as e:
        raise HTTPException(status_code=404, detail="Feature importance not found")


@app.get("/biomarkers")
def get_biomarkers():
    """
    Returns precomputed biomarkers from JSON.
    """
    try:
        with open('reports/biomarkers.json', 'r') as f:
            return clean_nan(json.load(f))
    except Exception as e:
        raise HTTPException(status_code=404, detail="Biomarkers not precomputed yet")


@app.get("/fft-analysis")
def get_fft_analysis():
    """
    Returns precomputed FFT analysis from JSON.
    """
    try:
        with open('reports/fft_analysis.json', 'r') as f:
            return clean_nan(json.load(f))
    except Exception as e:
        raise HTTPException(status_code=404, detail="FFT analysis not precomputed yet")

@app.get("/overview")
def get_overview():
    """
    Returns basic dataset stats.
    """
    try:
        with open('reports/overview.json', 'r') as f:
            return clean_nan(json.load(f))
    except Exception as e:
        raise HTTPException(status_code=404, detail="Overview not precomputed yet")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
