"""RQ3: filtering strategies compared for preserving the pulse under compression."""
import numpy as np
from scipy import signal, sparse
from scipy.sparse.linalg import spsolve

LOW_HZ, HIGH_HZ = 0.75, 3.0   # 45–180 bpm, as in the proposal


def bandpass(x, fps, low=LOW_HZ, high=HIGH_HZ, order=3):
    nyq = fps / 2.0
    b, a = signal.butter(order, [low / nyq, min(high / nyq, 0.99)], btype="band")
    return signal.filtfilt(b, a, x)


def detrend_tarvainen(x, lam=100):
    """Smoothness-priors detrending (Tarvainen et al. 2002), removes slow illumination drift."""
    n = len(x)
    I = sparse.eye(n, format="csc")
    D2 = sparse.diags([1.0, -2.0, 1.0], [0, 1, 2], shape=(n - 2, n), format="csc", dtype=float)
    trend = spsolve(I + lam ** 2 * (D2.T @ D2), x)
    return x - trend


def moving_average(x, k=3):
    return np.convolve(x, np.ones(k) / k, mode="same")


FILTERS = {
    "bandpass": lambda x, fps: bandpass(x, fps),
    "detrend+bandpass": lambda x, fps: bandpass(detrend_tarvainen(x), fps),
    "detrend+smooth+bandpass": lambda x, fps: bandpass(moving_average(detrend_tarvainen(x), 3), fps),
}
