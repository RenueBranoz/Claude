"""Analyse one video with the rPPG engine and save report figures.

Usage:
    python scripts/analyze_video.py VIDEO [--out results/NAME] [--seconds 30]
Produces: roi_overlay.png, raw_traces.png, rppg_methods.png, spectra.png,
          filters.png, features.json  (+ a printed summary table)
"""
import argparse, json, sys
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rppg.extract import extract_traces
from rppg.methods import METHODS
from rppg.filters import FILTERS
from rppg.spectrum import power_spectrum, heart_rate_bpm, pulse_snr_db, windowed_stats
from rppg.features import liveness_features, heuristic_score


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", default=None)
    ap.add_argument("--seconds", type=float, default=None, help="analyse only the first N seconds")
    args = ap.parse_args()

    out = Path(args.out or f"results/{Path(args.video).stem}")
    out.mkdir(parents=True, exist_ok=True)

    print(f"[1/4] Extracting face ROIs from {args.video} ...")
    d = extract_traces(args.video, max_seconds=args.seconds)
    fps, traces = d["fps"], d["traces"]
    t = np.arange(len(traces["face_skin"])) / fps
    print(f"      {d['n_frames']} frames @ {fps:.2f} fps, face found in {100*d['face_rate']:.1f}% of frames")
    dur = d["n_frames"] / fps
    if dur < 15 or fps < 20:
        print(f"  WARNING: {dur:.1f} s at {fps:.1f} fps is too short/slow for a reliable pulse "
              "(need >= 20 s and >= 25 fps). Results below are NOT trustworthy.")
    if d["overlay"] is not None:
        cv2.imwrite(str(out / "roi_overlay.png"), d["overlay"])

    print("[2/4] Plotting raw RGB traces ...")
    fig, axes = plt.subplots(len(traces), 1, figsize=(10, 7.5), sharex=True)
    for ax, (name, rgb) in zip(axes, traces.items()):
        for c, col in enumerate("rgb"):
            ax.plot(t, rgb[:, c] - rgb[:, c].mean(), color=col, lw=0.8, label=col.upper())
        ax.set_ylabel(name); ax.grid(alpha=.3)
    axes[0].legend(ncol=3, fontsize=8); axes[-1].set_xlabel("time (s)")
    fig.suptitle("Raw mean-RGB traces per skin ROI (mean removed)"); fig.tight_layout()
    fig.savefig(out / "raw_traces.png", dpi=130); plt.close(fig)

    print("[3/4] Running GREEN / CHROM / POS + bandpass + FFT ...")
    fh = traces["face_skin"]
    rows = []
    fig, axes = plt.subplots(len(METHODS), 2, figsize=(12, 7))
    for i, (mname, m) in enumerate(METHODS.items()):
        s = FILTERS["detrend+bandpass"](m(fh, fps), fps)
        ws = windowed_stats(s, fps)
        hr, snr = ws["hr_median"], ws["snr_mean"]
        rows.append((mname, hr, snr, ws))
        axes[i, 0].plot(t, s, lw=0.8); axes[i, 0].set_ylabel(mname); axes[i, 0].grid(alpha=.3)
        a, b = ws["idx"][len(ws["idx"]) // 2]              # spectrum of the middle 10 s window
        f, p = power_spectrum(s[a:b], fps)
        sel = f <= 4
        axes[i, 1].plot(f[sel] * 60, p[sel] / p[sel].max(), lw=1)
        axes[i, 1].axvline(hr, color="r", ls="--", lw=1)
        axes[i, 1].set_title(f"{mname}: median HR = {hr:.1f} bpm, mean SNR = {snr:.2f} dB (10 s windows)", fontsize=9)
        axes[i, 1].axvspan(45, 180, color="g", alpha=.06); axes[i, 1].grid(alpha=.3)
    axes[-1, 0].set_xlabel("time (s)"); axes[-1, 1].set_xlabel("frequency (bpm)")
    fig.suptitle("Face-skin rPPG signal (left) and FFT power spectrum of middle 10 s window (right)"); fig.tight_layout()
    fig.savefig(out / "rppg_methods.png", dpi=130); plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(10, 5), sharex=True)
    for mname, _, _, ws in rows:
        axes[0].plot(ws["t"], ws["hr"], "o-", ms=3, label=mname)
        axes[1].plot(ws["t"], ws["snr"], "o-", ms=3, label=mname)
    axes[0].set_ylabel("HR (bpm)"); axes[1].set_ylabel("SNR (dB)"); axes[1].set_xlabel("time (s)")
    axes[1].axhline(0, color="k", lw=.6)
    for ax in axes: ax.grid(alpha=.3); ax.legend(fontsize=8)
    fig.suptitle("Heart rate and pulse SNR over time (10 s sliding windows)"); fig.tight_layout()
    fig.savefig(out / "hr_over_time.png", dpi=130); plt.close(fig)

    # filter comparison (RQ3) for POS
    fig, ax = plt.subplots(figsize=(10, 4))
    frows = []
    for fname, flt in FILTERS.items():
        s = flt(METHODS["POS"](fh, fps), fps)
        f, p = power_spectrum(s, fps); sel = f <= 4
        ws = windowed_stats(s, fps); snr = ws["snr_mean"]; frows.append((fname, ws["hr_median"], snr))
        ax.plot(f[sel] * 60, p[sel] / p[sel].max(), lw=1, label=f"{fname} (SNR {snr:.2f} dB)")
    ax.set_xlabel("frequency (bpm)"); ax.set_ylabel("normalised power"); ax.legend(fontsize=8); ax.grid(alpha=.3)
    ax.set_title("Effect of filtering strategy on POS spectrum (face skin)"); fig.tight_layout()
    fig.savefig(out / "filters.png", dpi=130); plt.close(fig)

    print("[4/4] Liveness features ...")
    feat = liveness_features(traces, fps)
    feat["heuristic_liveness_score"] = heuristic_score(feat)
    feat.update({"video": str(args.video), "fps": fps, "frames": d["n_frames"], "face_rate": d["face_rate"],
                 "methods": {m: {"hr_bpm": h, "snr_db": s} for m, h, s, _ in rows},
                 "filters_pos": {f: {"hr_bpm": h, "snr_db": s} for f, h, s in frows}})
    (out / "features.json").write_text(json.dumps(feat, indent=2, default=float))

    print("\n  Method   HR (bpm)   SNR (dB)")
    for m, h, s, _ in rows:
        print(f"  {m:<7} {h:9.1f} {s:10.2f}")
    print("\n  Liveness features:")
    for k, v in feat.items():
        if isinstance(v, float):
            print(f"    {k:<26} {v:8.3f}")
    print(f"\nSaved figures to {out}/")


if __name__ == "__main__":
    main()
