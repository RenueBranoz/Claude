"""RQ1 (next stage): real vs. synthetic classifier on rPPG liveness features.

Usage: python scripts/train_classifier.py --real data/real --fake data/fake [--seconds 20]
Each folder holds .mp4/.avi/.mov videos. Features are cached in features.csv.
Reports 5-fold cross-validated accuracy and ROC-AUC of a Random Forest.
"""
import argparse, sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import accuracy_score, roc_auc_score, classification_report

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rppg.extract import extract_traces
from rppg.features import liveness_features

EXT = {".mp4", ".avi", ".mov", ".mkv", ".webm"}


def collect(folder, label, seconds):
    rows = []
    for p in sorted(Path(folder).rglob("*")):
        if p.suffix.lower() in EXT:
            try:
                d = extract_traces(p, max_seconds=seconds)
                if d["face_rate"] < 0.5:
                    print(f"skip {p.name}: face in only {d['face_rate']:.0%} of frames"); continue
                f = liveness_features(d["traces"], d["fps"])
                f["hr_std_over_time"] = np.nan_to_num(f["hr_std_over_time"], nan=-1.0)
                f.update(video=p.name, label=label); rows.append(f); print(f"ok   {p.name}")
            except Exception as e:  # noqa: BLE001
                print(f"fail {p.name}: {e}")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", required=True)
    ap.add_argument("--fake", required=True)
    ap.add_argument("--seconds", type=float, default=20)
    ap.add_argument("--out", default="results/classifier")
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)

    df = pd.DataFrame(collect(args.real, 1, args.seconds) + collect(args.fake, 0, args.seconds))
    df.to_csv(out / "features.csv", index=False)
    X = df.drop(columns=["video", "label"]).values
    y = df["label"].values
    k = min(5, np.bincount(y).min())
    if k < 2:
        sys.exit("Need at least 2 real and 2 fake videos.")
    clf = RandomForestClassifier(n_estimators=300, random_state=0)
    proba = cross_val_predict(clf, X, y, cv=StratifiedKFold(k, shuffle=True, random_state=0), method="predict_proba")[:, 1]
    pred = (proba >= 0.5).astype(int)
    print(f"\n{k}-fold CV  accuracy = {accuracy_score(y, pred):.3f}   ROC-AUC = {roc_auc_score(y, proba):.3f}")
    print(classification_report(y, pred, target_names=["fake", "real"]))
    clf.fit(X, y)
    imp = sorted(zip(df.drop(columns=["video", "label"]).columns, clf.feature_importances_), key=lambda z: -z[1])
    print("feature importance:"); [print(f"  {n:<22}{v:.3f}") for n, v in imp]


if __name__ == "__main__":
    main()
