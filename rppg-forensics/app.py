"""Integrated Diagnostic Console (prototype) – Path A: rPPG biometric liveness.

Run:  streamlit run app.py
"""
import hashlib, tempfile
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from rppg.extract import extract_traces
from rppg.methods import METHODS
from rppg.filters import FILTERS
from rppg.spectrum import power_spectrum, heart_rate_bpm, pulse_snr_db, windowed_stats
from rppg.features import liveness_features, heuristic_score, roi_signals

st.set_page_config(page_title="rPPG Forensic Console", layout="wide")
st.title("Metadata-Independent Forensic Framework")
st.caption("Path A – rPPG biometric liveness engine (prototype) · SEU/IS/20/ICT/074")

with st.sidebar:
    st.header("Settings")
    method = st.selectbox("rPPG method", list(METHODS), index=2)
    filt = st.selectbox("Filter", list(FILTERS), index=1)
    seconds = st.slider("Analyse first N seconds", 5, 60, 20)

up = st.file_uploader("Upload a face video (mp4 / avi / mov)", type=["mp4", "avi", "mov", "mkv", "webm"])
if up is None:
    st.info("Upload a video to begin. Tip: record a 30 s selfie video in good light, keep still.")
    st.stop()

data = up.getvalue()
with tempfile.NamedTemporaryFile(delete=False, suffix=Path(up.name).suffix) as tmp:
    tmp.write(data)
    path = tmp.name

c1, c2 = st.columns([1, 1])
with c1:
    st.subheader("1 · File evidence")
    cap = cv2.VideoCapture(path)
    st.table(pd.DataFrame({
        "Property": ["File name", "Size", "Resolution", "FPS", "Frames", "SHA-256"],
        "Value": [up.name, f"{len(data)/1e6:.2f} MB",
                  f"{int(cap.get(3))}x{int(cap.get(4))}", f"{cap.get(5):.2f}",
                  str(int(cap.get(7))), hashlib.sha256(data).hexdigest()[:32] + "…"]}))
    cap.release()

bar = st.progress(0.0, text="Extracting facial ROIs …")
d = extract_traces(path, max_seconds=seconds, progress=lambda x: bar.progress(x, text="Extracting facial ROIs …"))
bar.empty()
if d["face_rate"] < 0.3:
    st.error("No stable face found in this video.")
    st.stop()
fps, traces = d["fps"], d["traces"]
if d["n_frames"] / fps < 15 or fps < 20:
    st.warning(f"Video is {d['n_frames']/fps:.1f} s at {fps:.1f} fps. A reliable pulse needs >= 20 s at >= 25 fps; "
               "treat the result below as unreliable.")

with c2:
    st.subheader("2 · Face tracking & skin ROIs")
    if d["overlay"] is not None:
        st.image(cv2.cvtColor(d["overlay"], cv2.COLOR_BGR2RGB), width="stretch")
    st.caption(f"Face detected in {100*d['face_rate']:.1f}% of {d['n_frames']} frames")

st.subheader("3 · Blood-volume pulse signal and FFT spectrum")
sig = roi_signals(traces, fps, method, filt)
t = np.arange(len(sig["forehead"])) / fps
fig, ax = plt.subplots(1, 2, figsize=(13, 3.6))
for k, s in sig.items():
    ax[0].plot(t, s, lw=0.8, label=k)
ax[0].set_xlabel("time (s)"); ax[0].legend(fontsize=8); ax[0].grid(alpha=.3); ax[0].set_title(f"{method} + {filt}")
mid = len(sig["face_skin"]) // 2; w10 = int(10 * fps)
for k, s in sig.items():
    f, p = power_spectrum(s[max(mid - w10 // 2, 0):mid + w10 // 2], fps); sel = f <= 4
    ax[1].plot(f[sel] * 60, p[sel] / p[sel].max(), lw=1, label=k)
ax[1].axvspan(45, 180, color="g", alpha=.06); ax[1].set_xlabel("frequency (bpm)"); ax[1].grid(alpha=.3)
ax[1].set_title("Power spectrum per ROI (middle 10 s)"); ax[1].legend(fontsize=8)
fig.tight_layout(); st.pyplot(fig)

st.subheader("4 · Method comparison (face-skin ROI)")
fh = traces["face_skin"]
rows = []
for m, mf in METHODS.items():
    s = FILTERS[filt](mf(fh, fps), fps)
    ws = windowed_stats(s, fps)
    rows.append({"Method": m, "Median HR (bpm)": round(ws["hr_median"], 1),
                 "Mean pulse SNR (dB)": round(ws["snr_mean"], 2), "HR std over time": round(ws["hr_std"], 1)})
st.dataframe(pd.DataFrame(rows), hide_index=True)

st.subheader("5 · Liveness assessment")
feat = liveness_features(traces, fps, method, filt)
score = heuristic_score(feat)
m1, m2, m3, m4 = st.columns(4)
m1.metric("Estimated HR", f"{feat['hr_face_bpm']:.1f} bpm")
m2.metric("Face pulse SNR", f"{feat['snr_face_db']:.2f} dB")
m3.metric("Cross-ROI correlation", f"{feat['roi_corr_mean']:.2f}")
m4.metric("Liveness score", f"{score:.2f}")
verdict = "Consistent physiological pulse detected" if score >= 0.6 else \
          "Weak / inconsistent pulse – needs review" if score >= 0.4 else "No coherent pulse – possible synthetic face"
(st.success if score >= 0.6 else st.warning if score >= 0.4 else st.error)(verdict)
st.caption("Score is a transparent rule-based placeholder; the trained classifier (scripts/train_classifier.py) "
           "replaces it once the labelled real/deepfake dataset is processed.")
with st.expander("All extracted features"):
    st.json({k: round(v, 4) for k, v in feat.items()})

st.subheader("6 · Cryptographic provenance (Path B)")
st.info("Blockchain provenance module – under development. SHA-256 above will be queried against the private ledger.")
