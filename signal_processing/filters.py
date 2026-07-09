import numpy as np
from scipy.signal import butter, filtfilt

def butter_lowpass_filter(data, cutoff=10.0, fs=50.0, order=4):
    """
    Apply a Butterworth low-pass filter.
    """
    if len(data) == 0:
        return data
    nyq = 0.5 * fs
    normal_cutoff = cutoff / nyq
    b, a = butter(order, normal_cutoff, btype='low', analog=False)
    # Use padding to handle small sequences. If data is too short, return as is.
    if len(data) <= max(len(a), len(b)) * 3:
        return data
    y = filtfilt(b, a, data)
    return y

def moving_average(data, window_size=5):
    if len(data) == 0:
        return data
    return np.convolve(data, np.ones(window_size)/window_size, mode='same')

def noise_variance(raw_data, filtered_data):
    if len(raw_data) == 0:
        return 0.0
    noise = np.array(raw_data) - np.array(filtered_data)
    return np.var(noise)

def get_variance_reduction(raw_data, filtered_data):
    var_raw = np.var(raw_data)
    var_filt = np.var(filtered_data)
    if var_raw == 0:
        return 0.0
    return ((var_raw - var_filt) / var_raw) * 100
