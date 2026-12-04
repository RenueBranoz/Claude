"""RQ3: how compression affects the rPPG pulse, per method and per filter.

Usage: python scripts/compression_study.py ORIGINAL_VIDEO [--variants data/compressed/NAME] [--seconds 30]
Runs every method x filter on the original and each compressed copy, writes
compression_results.csv and plots SNR / HR error vs compression level.
HR error is measured against the POS estimate on the original (or --ref-bpm if
you measured your pulse with a finger oximeter / smartwatch while recording).
"""
import argparse, csv, sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rppg.extract import extract_traces
from rppg.methods import METHODS
from rppg.filters import FILTERS
from rppg.spectrum import heart_rate_bpm, pulse_snr_db, windowed_stats
from rppg.features import liveness_features

ORDER = ["original", "crf18", "crf23", "crf28", "whatsapp_like", "crf33", "low_360p", "crf38", "crf43"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--variants", default=None)
    ap.add_argument("--seconds", type=float, default=None)
    ap.add_argument("--ref-bpm", type=float, default=None)
    ap.add_argument("--extra", nargs="*", default=[], help="extra files, e.g. a real WhatsApp-forwarded copy")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    src = Path(args.video)
    vdir = Path(args.variants or f"data/compressed/{src.stem}")
    files = {"original": src}
    for p in sorted(vdir.glob("*.mp4")):
        files[p.stem.replace(src.stem + "_", "")] = p
    for e in args.extra:
        files[Path(e).stem] = Path(e)
    order = [k for k in ORDER if k in files] + [k for k in files if k not in ORDER]

    out = Path(args.out or f"results/{src.stem}_compression")
    out.mkdir(parents=True, exist_ok=True)
    rows, ref = [], args.ref_bpm
    for level in order:
        print(f"analysing {level} ...")
        d = extract_traces(files[level], max_seconds=args.seconds)
        fps, fh = d["fps"], d["traces"]["face_skin"]
        feat = liveness_features(d["traces"], fps)
        for m, mf in METHODS.items():
            for fn, ff in FILTERS.items():
                s = ff(mf(fh, fps), fps)
                ws = windowed_stats(s, fps); hr = ws["hr_median"]
                if ref is None and level == "original" and m == "POS" and fn == "detrend+bandpass":
                    ref = hr
                rows.append({"level": level, "size_mb": files[level].stat().st_size / 1e6, "method": m,
                             "filter": fn, "hr_bpm": hr, "snr_db": ws["snr_mean"],
                             "roi_corr_mean": feat["roi_corr_mean"]})
    for r in rows:
        r["hr_abs_err"] = abs(r["hr_bpm"] - ref)

    with open(out / "compression_results.csv", "w", newline="") as fh_:
        w = csv.DictWriter(fh_, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
    for m in METHODS:
        sub = [r for r in rows if r["method"] == m and r["filter"] == "detrend+bandpass"]
        axes[0].plot([r["level"] for r in sub], [r["snr_db"] for r in sub], "o-", label=m)
        axes[1].plot([r["level"] for r in sub], [r["hr_abs_err"] for r in sub], "o-", label=m)
    axes[0].set_ylabel("pulse SNR (dB)"); axes[1].set_ylabel(f"|HR - reference {ref:.1f}| (bpm)")
    for ax in axes:
        ax.tick_params(axis="x", rotation=40); ax.grid(alpha=.3); ax.legend(); ax.set_xlabel("compression level")
    fig.suptitle("rPPG signal quality vs. compression (face-skin ROI, detrend+bandpass)"); fig.tight_layout()
    fig.savefig(out / "snr_vs_compression.png", dpi=130); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    for fn in FILTERS:
        sub = [r for r in rows if r["method"] == "POS" and r["filter"] == fn]
        ax.plot([r["level"] for r in sub], [r["snr_db"] for r in sub], "o-", label=fn)
    ax.set_ylabel("pulse SNR (dB)"); ax.set_title("Filter comparison under compression (POS)")
    ax.tick_params(axis="x", rotation=40); ax.grid(alpha=.3); ax.legend(fontsize=8); fig.tight_layout()
    fig.savefig(out / "filters_vs_compression.png", dpi=130); plt.close(fig)

    print(f"\n{'level':<15}{'MB':>7}{'GREEN':>9}{'CHROM':>9}{'POS':>9}   (SNR dB, detrend+bandpass)")
    for level in order:
        sub = {r["method"]: r for r in rows if r["level"] == level and r["filter"] == "detrend+bandpass"}
        print(f"{level:<15}{sub['POS']['size_mb']:7.2f}" + "".join(f"{sub[m]['snr_db']:9.2f}" for m in METHODS))
    print(f"\nreference HR = {ref:.1f} bpm; results in {out}/")


if __name__ == "__main__":
    main()
