import os
import json
import pandas as pd
import numpy as np
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.biomarkers import compute_biomarkers

def precompute_all():
    print("Starting precomputation for dashboard...")
    os.makedirs('reports', exist_ok=True)
    
    # Load dataset
    data_path = 'haptic_data.csv' if os.path.exists('haptic_data.csv') else 'data/dataset.csv'
    if not os.path.exists(data_path):
        print(f"Dataset {data_path} not found. Skipping precompute.")
        return
        
    df = pd.read_csv(data_path)
    
    # Precompute overview stats
    print("Precomputing overview...")
    try:
        overview_data = {
            "total_samples": len(df),
            "state_counts": df['state'].value_counts().to_dict() if 'state' in df.columns else {},
            "duration_minutes": round(len(df) / 50.0 / 60.0, 1),
            "tremor_mean_freeze": float(df[df['state'] == 'FREEZE']['tremor'].mean()) if 'state' in df.columns and 'tremor' in df.columns else 0.0,
            "tremor_mean_normal": float(df[df['state'] == 'NORMAL']['tremor'].mean()) if 'state' in df.columns and 'tremor' in df.columns else 0.0,
            "tremor_mean_micro": float(df[df['state'] == 'MICROGRAPHIA']['tremor'].mean()) if 'state' in df.columns and 'tremor' in df.columns else 0.0,
            "accel_mean_freeze": float(df[df['state'] == 'FREEZE']['accel'].mean()) if 'state' in df.columns and 'accel' in df.columns else 0.0,
            "accel_mean_normal": float(df[df['state'] == 'NORMAL']['accel'].mean()) if 'state' in df.columns and 'accel' in df.columns else 0.0,
            "accel_mean_micro": float(df[df['state'] == 'MICROGRAPHIA']['accel'].mean()) if 'state' in df.columns and 'accel' in df.columns else 0.0,
            "gz_mean_freeze": float(df[df['state'] == 'FREEZE']['gz'].mean()) if 'state' in df.columns and 'gz' in df.columns else 0.0,
            "gz_mean_normal": float(df[df['state'] == 'NORMAL']['gz'].mean()) if 'state' in df.columns and 'gz' in df.columns else 0.0,
            "gz_mean_micro": float(df[df['state'] == 'MICROGRAPHIA']['gz'].mean()) if 'state' in df.columns and 'gz' in df.columns else 0.0,
        }
        import math
        def clean_nan(obj):
            if isinstance(obj, dict): return {k: clean_nan(v) for k, v in obj.items()}
            elif isinstance(obj, float) and math.isnan(obj): return 0.0
            return obj
            
        with open('reports/overview.json', 'w') as f:
            json.dump(clean_nan(overview_data), f, indent=2)
    except Exception as e:
        print(f"Error computing overview: {e}")

    # Precompute biomarkers
    print("Precomputing biomarkers...")
    try:
        biomarkers_data = compute_biomarkers(df)
        with open('reports/biomarkers.json', 'w') as f:
            json.dump(biomarkers_data, f, indent=2)
    except Exception as e:
        print(f"Error computing biomarkers: {e}")

    # Precompute FFT analysis
    print("Precomputing FFT analysis...")
    try:
        FS = 50.0
        res = {}
        states = df['state'].unique() if 'state' in df.columns else ['ALL']
        
        for state in states:
            if 'state' in df.columns:
                data = df[df['state'] == state]['gz'].values
            else:
                data = df['gz'].values
                
            data = data[:1024] # Limit length for quick FFT but high enough resolution
            if len(data) < 16:
                continue
                
            n = len(data)
            fft_vals = np.fft.fft(data)
            fft_mag = np.abs(fft_vals)[:n // 2] * 2.0 / n
            freqs = np.fft.fftfreq(n, 1/FS)[:n // 2]
            
            # Format for UI (max 50 points)
            display_mags = fft_mag[:50].tolist()
            display_freqs = [round(f, 1) for f in freqs[:50]]
            
            res[state] = {
                "magnitudes": display_mags,
                "frequencies": display_freqs
            }
            
        with open('reports/fft_analysis.json', 'w') as f:
            json.dump(res, f, indent=2)
            
    except Exception as e:
        print(f"Error computing FFT: {e}")

    # Optionally copy the dataset to 'data/current_session.csv' so the backend can find it quickly
    os.makedirs('data', exist_ok=True)
    df.to_csv('data/current_session.csv', index=False)
    
    print("Precomputation complete.")

if __name__ == "__main__":
    precompute_all()
