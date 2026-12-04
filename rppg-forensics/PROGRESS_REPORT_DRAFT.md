# Progress Report — SEU/IS/20/ICT/074
**Title:** A Metadata-Independent Forensic Framework: Leveraging rPPG Biometrics and Blockchain Provenance to Defeat the Liar's Dividend in Compressed Media
**Supervisor:** Mr. M.J. Ahamed Sabani

> Fill every [ ] from YOUR OWN runs. Do not copy numbers from anywhere else.

## 1. Summary of progress
Path A of the framework (biological / rPPG analysis engine) has been implemented as a
Python prototype covering Specific Objectives 1 and 2, together with an experimental
pipeline for RQ3 (compression impact) and a dashboard prototype. Path B (private
blockchain provenance, Objective 3) and the hybrid scoring engine are the remaining work.

| Component | Status |
|---|---|
| Face detection & ROI tracking (forehead, cheeks) – Obj. 1 | Implemented |
| rPPG extraction: GREEN, CHROM, POS + FFT – Obj. 2 | Implemented |
| Filtering methods (bandpass, detrending, smoothing) – RQ3 | Implemented |
| Compression simulation (H.264 CRF 18–43, 480p/360p) + real WhatsApp sample – RQ3 | Implemented, initial results |
| Liveness features (SNR, cross-ROI correlation, HR consistency) – RQ1 | Implemented |
| Real vs deepfake classifier on labelled dataset – RQ1 | Code ready, dataset processing in progress |
| Diagnostic console (Streamlit) | Prototype |
| Private blockchain ledger (Ethereum/Ganache) – Obj. 3 / RQ2 | Under development |
| Hybrid scoring engine | Pending (depends on Path B) |

## 2. Implementation
### 2.1 Face detection and ROI selection (Objective 1)
OpenCV face detection with temporally smoothed bounding box; three skin ROIs
(forehead, left cheek, right cheek) defined as fixed proportions of the face box,
excluding eyes, mouth and hair.
**Figure 1:** ROI overlay (`results/<video>/roi_overlay.png`)

### 2.2 rPPG signal extraction (Objective 2)
Per-frame mean RGB of each ROI → rPPG algorithm (GREEN – proposal baseline; CHROM and
POS – illumination/motion-robust baselines from the literature) → Tarvainen detrending
→ 3rd-order Butterworth bandpass 0.75–3.0 Hz (45–180 bpm) → FFT power spectrum; the
dominant peak gives heart rate, and pulse SNR measures signal quality.
**Figure 2:** raw RGB traces (`raw_traces.png`)
**Figure 3:** pulse signal + spectrum for each method (`rppg_methods.png`)
**Table 1:** HR and SNR per method: [from analyze_video.py output]

### 2.3 Compression study (RQ3)
The same video was re-encoded with H.264 at CRF 18, 23, 28, 33, 38, 43, a
WhatsApp-like profile (480p, ≤1 Mbps) and 360p, plus a copy actually sent through
WhatsApp. Metadata was stripped in every copy.
**Figure 4:** SNR / HR error vs compression (`snr_vs_compression.png`)
**Figure 5:** filter comparison under compression (`filters_vs_compression.png`)
**Table 2:** [from compression_study.py output]
**Initial observations:** [describe what YOUR plot shows: at which level the pulse is lost, which method/filter holds up best]

### 2.4 Liveness features (towards RQ1)
Pulse SNR, cross-ROI correlation (forehead vs cheeks), HR agreement between ROIs, HR
stability over time, spectral entropy. Rationale: recent work shows some high-quality
deepfakes inherit a pulse from the source video, so *spatial consistency* of the pulse
is used rather than only the presence of a peak.

### 2.5 Diagnostic console
**Figure 6–7:** Streamlit dashboard screenshots (upload, ROI view, spectrum, liveness score, Path B placeholder).

## 3. Challenges
- GREEN method is sensitive to head motion and illumination; CHROM/POS more robust.
- Strong compression removes the subtle colour variation carrying the pulse.
- Access to licensed deepfake datasets (FaceForensics++, Celeb-DF) requires approval.

## 4. Remaining work & timeline
| Task | Target |
|---|---|
| Process labelled real/deepfake dataset, train & evaluate classifier (accuracy, AUC per compression level) | [ ] |
| Private blockchain (Ganache + Solidity contract) for SHA-256 registration/query – Obj. 3 | [ ] |
| Hybrid scoring engine combining Path A & B | [ ] |
| Final evaluation & thesis writing | [ ] |
