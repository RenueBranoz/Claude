"""Objective 2: rPPG algorithms that turn an RGB trace into a blood-volume-pulse (BVP) signal.

GREEN : Verkruysse et al. 2008 – green channel only (proposal's baseline).
CHROM : de Haan & Jeanne 2013 – chrominance projection, robust to motion/illumination.
POS   : Wang et al. 2017 – plane-orthogonal-to-skin projection.
"""
import numpy as np


def green(rgb, fps):
    g = rgb[:, 1]
    return (g - g.mean()) / (g.std() + 1e-9)


def chrom(rgb, fps, win_sec=1.6):
    n = len(rgb)
    w = int(win_sec * fps)
    if w < 2 or n < w:
        w = n
    out = np.zeros(n)
    hann = np.hanning(w)
    for start in range(0, n - w + 1, max(w // 2, 1)):
        seg = rgb[start:start + w]
        norm = seg / (seg.mean(axis=0) + 1e-9)
        x = 3 * norm[:, 0] - 2 * norm[:, 1]
        y = 1.5 * norm[:, 0] + norm[:, 1] - 1.5 * norm[:, 2]
        alpha = x.std() / (y.std() + 1e-9)
        s = x - alpha * y
        out[start:start + w] += hann * (s - s.mean())
    return (out - out.mean()) / (out.std() + 1e-9)


def pos(rgb, fps, win_sec=1.6):
    n = len(rgb)
    w = int(win_sec * fps)
    if w < 2 or n < w:
        w = n
    out = np.zeros(n)
    P = np.array([[0, 1, -1], [-2, 1, 1]])
    for start in range(0, n - w + 1):
        seg = rgb[start:start + w]
        cn = (seg / (seg.mean(axis=0) + 1e-9)).T          # 3 x w
        s = P @ cn                                          # 2 x w
        h = s[0] + (s[0].std() / (s[1].std() + 1e-9)) * s[1]
        out[start:start + w] += h - h.mean()
    return (out - out.mean()) / (out.std() + 1e-9)


METHODS = {"GREEN": green, "CHROM": chrom, "POS": pos}
