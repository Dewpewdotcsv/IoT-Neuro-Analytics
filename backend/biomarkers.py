import numpy as np
import pandas as pd
from feature_engineering.extractor import extract_features

def compute_biomarkers(df):
    """
    Computes Tremor Score, Motion Stability Index, Freeze Probability, 
    and Stroke Consistency Score from the dataset.
    """
    features_df = extract_features(df)
    
    tremor_band_power = features_df[[c for c in features_df.columns if 'tremor_power' in c]].mean(axis=1).mean()
    # Normalize tremor score 0-100 (assuming tremor_band_power is a ratio 0-1)
    tremor_score = min(100, tremor_band_power * 100 * 1.5)
    
    # Motion Stability: lower angular variance means higher stability
    if 'angular_variance' in features_df.columns:
        mean_ang_var = features_df['angular_variance'].mean()
    else:
        mean_ang_var = 0.5
    stability_score = max(0, 100 - (mean_ang_var * 10))
    
    # Freeze Probability
    if 'state' in df.columns:
        freeze_prob = (df['state'] == 'FREEZE').mean() * 100
    else:
        freeze_prob = 0.0
        
    # Stroke Consistency: related to variance of acceleration
    accel_var = features_df[[c for c in features_df.columns if 'var' in c and ('ax' in c or 'ay' in c or 'az' in c)]].mean().mean()
    stroke_consistency = max(0, 100 - (accel_var * 1000))

    # Time series of tremor and stability (using the windows)
    # Scale indices to time
    window_times = [i * 1.0 for i in range(len(features_df))] # Approx 1s steps
    tremor_time = [min(100, val * 100 * 1.5) for val in features_df[[c for c in features_df.columns if 'tremor_power' in c]].mean(axis=1)]
    
    if 'angular_variance' in features_df.columns:
        stability_time = [max(0, 100 - (val * 10)) for val in features_df['angular_variance']]
    else:
        stability_time = [50] * len(features_df)

    return {
        'scores': {
            'tremor': round(tremor_score),
            'stability': round(stability_score),
            'freeze_prob': round(freeze_prob),
            'stroke_consistency': round(stroke_consistency)
        },
        'timeline': {
            'time': window_times,
            'tremor': tremor_time,
            'stability': stability_time
        }
    }
