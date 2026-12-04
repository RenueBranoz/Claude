"""Create social-media-like compressed copies of a video with ffmpeg (RQ3).

Usage: python scripts/make_compressed.py VIDEO [--out data/compressed]
Variants: H.264 at CRF 18/23/28/33/38/43, plus 'whatsapp_like' (480p, ~1 Mbps,
CRF 30) and 'low_360p' (360p, CRF 35). Audio and metadata are stripped, as a
messaging platform would.
"""
import argparse, subprocess
from pathlib import Path

VARIANTS = {
    **{f"crf{c}": ["-c:v", "libx264", "-preset", "medium", "-crf", str(c)] for c in (18, 23, 28, 33, 38, 43)},
    "whatsapp_like": ["-vf", "scale=-2:480", "-c:v", "libx264", "-crf", "30", "-maxrate", "1M", "-bufsize", "2M"],
    "low_360p": ["-vf", "scale=-2:360", "-c:v", "libx264", "-crf", "35"],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", default="data/compressed")
    args = ap.parse_args()
    src = Path(args.video)
    out = Path(args.out) / src.stem
    out.mkdir(parents=True, exist_ok=True)
    for name, opts in VARIANTS.items():
        dst = out / f"{src.stem}_{name}.mp4"
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), *opts,
               "-pix_fmt", "yuv420p", "-an", "-map_metadata", "-1", str(dst)]
        subprocess.run(cmd, check=True)
        print(f"{name:<14} -> {dst}  ({dst.stat().st_size/1e6:.2f} MB)")


if __name__ == "__main__":
    main()
