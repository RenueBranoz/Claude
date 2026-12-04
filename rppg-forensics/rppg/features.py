"""Liveness features for real-vs-synthetic classification (RQ1).

Beyond 'is there a pulse peak' (which some high-quality deepfakes inherit from the
source video), we measure *consistency* between independent skin regions: on a live
face, forehead and cheeks are perfused by the same heartbeat, so their rPPG signals
must agree in frequency and be strongly correlated.
"""
import numpy as np

from .methods import METHODS
from .filters import FILTERS
from .spectrum import heart_rate_bpm, pulse_snr_db, spectral_entropy, windowed_hr


def roi_signals(traces, fps, method="POS", filt="detrend+bandpass"):
    m, f = METHODS[method], FILTERS[filt]
    return {k: f(m(v, fps), fps) for k, v in traces.items()}


def liveness_features(traces, fps, method="POS", filt="detrend+bandpass"):
    filt_fn = FILTERS[filt]
    sig = roi_signals(traces, fps, method, filt)
    face = sig["face_skin"]                                   # main pulse estimate (largest skin area)
    names = [k for k in sig if k != "face_skin"]               # small ROIs for spatial consistency
    hrs = {k: heart_rate_bpm(sig[k], fps) for k in names}
    snrs = {k: pulse_snr_db(sig[k], fps) for k in names}
    corr = np.corrcoef(np.vstack([sig[k] for k in names]))
    pair_corr = corr[np.triu_indices(len(names), 1)]
    hr_face = heart_rate_bpm(face, fps)
    whr = windowed_hr(face, fps)
    return {
        "hr_face_bpm": hr_face,
        "snr_face_db": pulse_snr_db(face, fps, hr_face),
        "methods_hr_spread_bpm": float(np.ptp([heart_rate_bpm(filt_fn(m(traces["face_skin"], fps), fps), fps)
                                                for m in METHODS.values()])),
        "hr_spread_bpm": max(hrs.values()) - min(hrs.values()),
        "snr_mean_db": float(np.mean(list(snrs.values()))),
        "snr_min_db": float(np.min(list(snrs.values()))),
        "roi_corr_mean": float(pair_corr.mean()),
        "roi_corr_min": float(pair_corr.min()),
        "spectral_entropy": spectral_entropy(face, fps),
        "hr_std_over_time": float(np.nanstd(whr)) if np.isfinite(whr).sum() > 1 else float("nan"),
        "duration_s": len(sig["forehead"]) / fps,
    }


def heuristic_score(feat):
    """Transparent rule-based liveness score in [0,1] (placeholder until the trained
    classifier in scripts/train_classifier.py is fitted on labelled data)."""
    s_snr = np.clip((feat["snr_face_db"] + 6) / 12, 0, 1)          # -6 dB -> 0, +6 dB -> 1
    s_corr = np.clip(feat["roi_corr_mean"], 0, 1)
    s_agree = np.clip(1 - feat["hr_spread_bpm"] / 20, 0, 1)
    if np.isnan(feat["hr_std_over_time"]):      # video too short to judge stability
        return float((0.3 * s_snr + 0.3 * s_corr + 0.2 * s_agree) / 0.8)
    s_stab = np.clip(1 - feat["hr_std_over_time"] / 15, 0, 1)
    return float(0.3 * s_snr + 0.3 * s_corr + 0.2 * s_agree + 0.2 * s_stab)
