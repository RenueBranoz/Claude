"""Read a video and produce per-ROI mean RGB traces (the raw rPPG input)."""
import cv2
import numpy as np

from .roi import FaceTracker, roi_boxes, mean_rgb, face_skin_rgb, draw_overlay, ROI_LAYOUT


def extract_traces(video_path, max_seconds=None, overlay_at=2.0, progress=None):
    """Return dict(fps, traces={roi: (N,3) RGB array}, overlay=BGR frame or None, n_frames, face_rate)."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise IOError(f"Cannot open video: {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    limit = int(max_seconds * fps) if max_seconds else None

    tracker = FaceTracker()
    traces = {"face_skin": [], **{k: [] for k in ROI_LAYOUT}}
    overlay, n, n_face = None, 0, 0
    while True:
        ok, frame = cap.read()
        if not ok or (limit and n >= limit):
            break
        box = tracker.update(frame)
        if box is None:
            for k in traces:
                traces[k].append([np.nan] * 3)
        else:
            n_face += 1
            rois = roi_boxes(box)
            for k, b in rois.items():
                traces[k].append(mean_rgb(frame, b))
            rgb, skin = face_skin_rgb(frame, box)
            traces["face_skin"].append(rgb)
            if overlay is None and n >= overlay_at * fps:
                overlay = draw_overlay(frame, box, rois, skin)
        n += 1
        if progress and total and n % 30 == 0:
            progress(min(n / (limit or total), 1.0))
    cap.release()

    out = {}
    for k, v in traces.items():
        arr = np.asarray(v, dtype=float)
        # fill short gaps (frames where detection had not started) by interpolation
        for c in range(3):
            col = arr[:, c]
            bad = np.isnan(col)
            if bad.all():
                continue
            col[bad] = np.interp(np.flatnonzero(bad), np.flatnonzero(~bad), col[~bad])
        out[k] = arr
    return {"fps": fps, "traces": out, "overlay": overlay, "n_frames": n,
            "face_rate": n_face / max(n, 1)}
