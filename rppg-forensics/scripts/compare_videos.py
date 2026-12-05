"""Side-by-side comparison of liveness features for several analysed videos.

Usage: python scripts/compare_videos.py results/realwoman:real results/fake:fake results/fake1:fake
(run analyze_video.py on each video first, with the SAME code version)
Writes results/comparison.csv and results/comparison.png and prints a table.
"""
import json, sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

FEATS = [("snr_face_db", "Pulse SNR (dB)", "higher = stronger pulse"),
         ("methods_hr_spread_bpm", "HR disagreement between methods (bpm)", "lower = more consistent"),
         ("hr_spread_bpm", "HR disagreement between ROIs (bpm)", "lower = more consistent"),
         ("roi_corr_mean", "Forehead/cheek signal correlation", "higher = synchronised"),
         ("hr_std_over_time", "HR variation over time (bpm)", "lower = more stable"),
         ("heuristic_liveness_score", "Liveness score (uncalibrated)", "higher = more live")]

rows = []
for arg in sys.argv[1:]:
    folder, _, label = arg.partition(":")
    f = json.loads((Path(folder) / "features.json").read_text())
    rows.append({"video": Path(folder).name, "label": label or "?", "duration_s": f.get("duration_s"),
                 "fps": f.get("fps"), **{k: f.get(k) for k, _, _ in FEATS}})
if not rows:
    sys.exit(__doc__)
df = pd.DataFrame(rows)
Path("results").mkdir(exist_ok=True)
df.to_csv("results/comparison.csv", index=False)
pd.set_option("display.width", 200)
print(df.round(3).to_string(index=False))

colors = ["tab:green" if l == "real" else "tab:red" if l == "fake" else "tab:gray" for l in df["label"]]
names = [f"{v}\n({l})" for v, l in zip(df["video"], df["label"])]
fig, axes = plt.subplots(2, 3, figsize=(14, 7))
for ax, (k, title, hint) in zip(axes.flat, FEATS):
    ax.bar(names, df[k], color=colors)
    ax.set_title(f"{title}\n{hint}", fontsize=9); ax.grid(axis="y", alpha=.3); ax.tick_params(axis="x", labelsize=8)
fig.suptitle("rPPG liveness features: real vs. fake videos (preliminary, small sample)"); fig.tight_layout()
fig.savefig("results/comparison.png", dpi=130)
print("\nSaved results/comparison.csv and results/comparison.png")
