"""FFT spectrum analysis: heart-rate estimate, pulse SNR and spectral features."""
import numpy as np
from scipy import signal

from .filters import LOW_HZ, HIGH_HZ


def power_spectrum(x, fps, nfft_min=4096):
    nfft = max(nfft_min, 1 << int(np.ceil(np.log2(len(x)))))
    f, p = signal.periodogram(x * np.hanning(len(x)), fs=fps, nfft=nfft)
    return f, p


def heart_rate_bpm(x, fps):
    f, p = power_spectrum(x, fps)
    band = (f >= LOW_HZ) & (f <= HIGH_HZ)
    return 60.0 * f[band][np.argmax(p[band])]


def pulse_snr_db(x, fps, hr_bpm=None):
    """SNR as in de Haan & Jeanne 2013: power at HR fundamental + 1st harmonic (±0.1 Hz)
    vs. remaining power in the 0.75–3.0 Hz band... extended to 0.75–4 Hz for the harmonic."""
    f, p = power_spectrum(x, fps)
    hr = (hr_bpm or heart_rate_bpm(x, fps)) / 60.0
    band = (f >= LOW_HZ) & (f <= 4.0)
    sig = band & ((np.abs(f - hr) <= 0.1) | (np.abs(f - 2 * hr) <= 0.2))
    noise = band & ~sig
    return 10 * np.log10(p[sig].sum() / (p[noise].sum() + 1e-12) + 1e-12)


def spectral_entropy(x, fps):
    f, p = power_spectrum(x, fps)
    band = (f >= LOW_HZ) & (f <= HIGH_HZ)
    q = p[band] / (p[band].sum() + 1e-12)
    return float(-(q * np.log2(q + 1e-12)).sum() / np.log2(len(q)))


def windowed_hr(x, fps, win_sec=10, step_sec=2):
    w, s = int(win_sec * fps), int(step_sec * fps)
    if len(x) < w + s:          # too short for more than one window -> stability unknown
        return np.array([np.nan])
    return np.array([heart_rate_bpm(x[i:i + w], fps) for i in range(0, len(x) - w + 1, s)])


def windows(n, fps, win_sec=10, step_sec=2):
    """Start/stop indices of sliding windows (standard rPPG practice: HR is only
    stationary over ~10 s, so long videos must not be analysed with a single FFT)."""
    w, st = int(win_sec * fps), int(step_sec * fps)
    if n < w:
        return [(0, n)]
    return [(i, i + w) for i in range(0, n - w + 1, st)]


def windowed_stats(x, fps, win_sec=10, step_sec=2):
    """Per-window HR and SNR -> dict with median HR, mean SNR, HR std and the series."""
    idx = windows(len(x), fps, win_sec, step_sec)
    hr = np.array([heart_rate_bpm(x[a:b], fps) for a, b in idx])
    snr = np.array([pulse_snr_db(x[a:b], fps, h) for (a, b), h in zip(idx, hr)])
    t = np.array([(a + b) / 2 / fps for a, b in idx])
    return {"hr_median": float(np.median(hr)), "snr_mean": float(snr.mean()),
            "hr_std": float(hr.std()) if len(hr) > 1 else float("nan"),
            "t": t, "hr": hr, "snr": snr, "idx": idx}
