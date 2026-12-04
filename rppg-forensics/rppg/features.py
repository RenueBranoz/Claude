"""Liveness features for real-vs-synthetic classification (RQ1).

Beyond 'is there a pulse peak' (which some high-quality deepfakes inherit from the
source video), we measure *consistency* between independent skin regions: on a live
face, forehead and cheeks are perfused by the same heartbeat, so their rPPG signals
must agree in frequency and be strongly correlated.
"""
import numpy as np

from .methods import METHODS
from .filters import FILTERS
from .spectrum import heart_rate_bpm, pulse_snr_db, spectral_entropy, windowed_stats


def roi_signals(traces, fps, method="POS", filt="detrend+bandpass"):
    m, f = METHODS[method], FILTERS[filt]
    return {k: f(m(v, fps), fps) for k, v in traces.items()}


def liveness_features(traces, fps, method="POS", filt="detrend+bandpass"):
    filt_fn = FILTERS[filt]
    sig = roi_signals(traces, fps, method, filt)
    face = sig["face_skin"]                                   # main pulse estimate (largest skin area)
    names = [k for k in sig if k != "face_skin"]               # small ROIs for spatial consistency
    # every quantity is computed per 10 s window and then aggregated
    face_w = windowed_stats(face, fps)
    roi_w = {k: windowed_stats(sig[k], fps) for k in names}
    hrs = {k: v["hr_median"] for k, v in roi_w.items()}
    corr_w = []
    for a, b in face_w["idx"]:
        c = np.corrcoef(np.vstack([sig[k][a:b] for k in names]))
        corr_w.append(c[np.triu_indices(len(names), 1)])
    corr_w = np.array(corr_w)
    meth_hr = [windowed_stats(filt_fn(m(traces["face_skin"], fps), fps), fps)["hr_median"] for m in METHODS.values()]
    return {
        "hr_face_bpm": face_w["hr_median"],
        "snr_face_db": face_w["snr_mean"],
        "methods_hr_spread_bpm": float(np.ptp(meth_hr)),
        "hr_spread_bpm": max(hrs.values()) - min(hrs.values()),
        "snr_mean_db": float(np.mean([v["snr_mean"] for v in roi_w.values()])),
        "snr_min_db": float(np.min([v["snr_mean"] for v in roi_w.values()])),
        "roi_corr_mean": float(corr_w.mean()),
        "roi_corr_min": float(corr_w.mean(axis=0).min()),
        "spectral_entropy": float(np.mean([spectral_entropy(face[a:b], fps) for a, b in face_w["idx"]])),
        "hr_std_over_time": face_w["hr_std"],
        "duration_s": len(face) / fps,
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
