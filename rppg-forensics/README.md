# rPPG Forensic Engine — Path A (prototype)

Part of *A Metadata-Independent Forensic Framework: Leveraging rPPG Biometrics and
Blockchain Provenance to Defeat the Liar's Dividend in Compressed Media*
(SEU/IS/20/ICT/074). This folder implements **Path A (biological analysis)**:
Objective 1 (face/ROI tracking) and Objective 2 (rPPG + FFT), and the tooling for
RQ1 / RQ3. Path B (blockchain provenance) is under development.

```
rppg/roi.py        face detection (OpenCV Haar) + forehead / cheek ROIs, smoothed tracking
rppg/extract.py    video -> per-ROI mean RGB traces
rppg/methods.py    GREEN, CHROM, POS rPPG algorithms
rppg/filters.py    Butterworth bandpass 0.75–3 Hz, Tarvainen detrending, smoothing
rppg/spectrum.py   FFT spectrum, heart rate, pulse SNR, spectral entropy
rppg/features.py   liveness features (cross-ROI consistency) + heuristic score
scripts/analyze_video.py      one video -> figures + features.json
scripts/make_compressed.py    ffmpeg CRF / 480p / 360p social-media-like copies
scripts/compression_study.py  RQ3: SNR & HR error vs compression, per method & filter
scripts/train_classifier.py   RQ1 (next stage): real vs fake Random Forest, CV AUC
app.py                        Streamlit "Integrated Diagnostic Console"
```

## Setup (Windows / macOS / Linux)
Install Python 3.10+ and ffmpeg (Windows: `winget install ffmpeg`; macOS: `brew install ffmpeg`).

```bash
pip install -r requirements.txt
```

## Get a test video
Record a **30–60 s selfie video** on your phone: good, even light (face a window),
face filling ~1/3 of the frame, sit still, no makeup/filters. If you can, note
your pulse from a smartwatch / pulse oximeter at the same time (reference HR).
Then send the same video to yourself on **WhatsApp** and save the received copy
— that is a real platform-compressed sample.

## Run
```bash
python scripts/analyze_video.py data/me.mp4 --seconds 30
python scripts/make_compressed.py data/me.mp4
python scripts/compression_study.py data/me.mp4 --seconds 30 --extra data/me_whatsapp.mp4 --ref-bpm 74
streamlit run app.py
```
(`--ref-bpm` only if you measured your real pulse; otherwise omit it.)

For RQ1, put real videos in `data/real/` and deepfakes (e.g. Kaggle DFDC sample,
FaceForensics++, Celeb-DF after access approval) in `data/fake/`:
```bash
python scripts/train_classifier.py --real data/real --fake data/fake
```
