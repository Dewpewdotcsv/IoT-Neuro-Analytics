import numpy as np
import pandas as pd
from scipy.stats import entropy
import sys
import os

# Ensure the current directory is in sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from signal_processing.filters import butter_lowpass_filter

FS = 50.0  # 50 Hz

def compute_time_domain_features(window_data, prefix):
    if len(window_data) == 0:
        return {}
    
    mean_val = np.mean(window_data)
    std_val = np.std(window_data)
    rms = np.sqrt(np.mean(np.square(window_data)))
    var = np.var(window_data)
    energy = np.sum(np.square(window_data))
    
    # Jerk (derivative of acceleration/gyro)
    jerk = np.diff(window_data)
    jerk_mag = np.mean(np.abs(jerk)) if len(jerk) > 0 else 0
    
    # Zero crossing rate (mean centered)
    centered = window_data - mean_val
    zcr = ((centered[:-1] * centered[1:]) < 0).sum() / len(window_data)
    
    # Peak count (simple implementation: local maxima)
    peaks = (np.diff(np.sign(np.diff(window_data))) < 0).sum()
    
    return {
        f'{prefix}_mean': mean_val,
        f'{prefix}_std': std_val,
        f'{prefix}_rms': rms,
        f'{prefix}_var': var,
        f'{prefix}_energy': energy,
        f'{prefix}_jerk_mag': jerk_mag,
        f'{prefix}_zcr': zcr,
        f'{prefix}_peaks': peaks
    }

def compute_frequency_domain_features(window_data, prefix):
    if len(window_data) == 0:
        return {}
    
    n = len(window_data)
    # FFT
    fft_vals = np.fft.fft(window_data)
    fft_mag = np.abs(fft_vals)[:n // 2] * 2.0 / n
    freqs = np.fft.fftfreq(n, 1/FS)[:n // 2]
    
    # Dominant frequency
    if len(fft_mag) > 0 and np.sum(fft_mag) > 0:
        dom_freq_idx = np.argmax(fft_mag)
        dom_freq = freqs[dom_freq_idx]
    else:
        dom_freq = 0
        
    # Tremor band power (3-8 Hz)
    tremor_band_mask = (freqs >= 3.0) & (freqs <= 8.0)
    total_power = np.sum(fft_mag)
    if total_power > 0:
        tremor_power = np.sum(fft_mag[tremor_band_mask])
        tremor_band_ratio = tremor_power / total_power
    else:
        tremor_band_ratio = 0
        
    # Spectral Entropy
    if total_power > 0:
        psd = fft_mag / total_power
        # Add small epsilon to avoid log(0) in entropy
        psd = psd + 1e-12
        spec_entropy = entropy(psd)
    else:
        spec_entropy = 0
        
    # Spectral Centroid
    if total_power > 0:
        spec_centroid = np.sum(freqs * fft_mag) / total_power
    else:
        spec_centroid = 0
        
    # Harmonic Energy (energy outside tremor band)
    harmonic_energy = total_power - np.sum(fft_mag[tremor_band_mask]) if total_power > 0 else 0
        
    return {
        f'{prefix}_dom_freq': dom_freq,
        f'{prefix}_tremor_power': tremor_band_ratio,
        f'{prefix}_spec_entropy': spec_entropy,
        f'{prefix}_spec_centroid': spec_centroid,
        f'{prefix}_harmonic_energy': harmonic_energy
    }

def extract_features(df, window_size_sec=1, overlap=0.8, chunk_sec=5):
    """
    df: DataFrame containing 'ax', 'ay', 'az', 'gx', 'gy', 'gz', 'state'
    Returns a DataFrame with extracted features and a 'group_id' for cross-validation.
    """
    window_samples = int(window_size_sec * FS)
    step_samples = int(window_samples * (1 - overlap))
    chunk_samples = int(chunk_sec * FS)
    
    features_list = []
    
    axes = ['ax', 'ay', 'az', 'gx', 'gy', 'gz']
    
    for i in range(0, len(df) - window_samples + 1, step_samples):
        window = df.iloc[i:i+window_samples]
        
        row_features = {}
        row_features['group_id'] = i // chunk_samples
        
        # Prioritize rare classes
        if 'state' in window.columns:
            states_in_window = window['state'].unique()
            if 'MICROGRAPHIA' in states_in_window:
                state = 'MICROGRAPHIA'
            elif 'NORMAL' in states_in_window:
                state = 'NORMAL'
            else:
                state = 'FREEZE'
            row_features['state'] = state
        
        # Calculate angular variance (sum of variances of gx, gy, gz)
        angular_var = np.var(window['gx']) + np.var(window['gy']) + np.var(window['gz'])
        row_features['angular_variance'] = angular_var
        
        # Signal magnitude area (accelerometer)
        sma = np.sum(np.abs(window['ax'])) + np.sum(np.abs(window['ay'])) + np.sum(np.abs(window['az']))
        row_features['sma'] = sma
        
        for axis in axes:
            axis_data = window[axis].values
            
            filtered_data = butter_lowpass_filter(axis_data, cutoff=10.0, fs=FS)
            
            # Time domain features
            time_feats = compute_time_domain_features(filtered_data, axis)
            row_features.update(time_feats)
            
            # Frequency domain features
            freq_feats = compute_frequency_domain_features(filtered_data, axis)
            row_features.update(freq_feats)
            
        features_list.append(row_features)
        
    return pd.DataFrame(features_list)
