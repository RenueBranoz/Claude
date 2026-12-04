"""Objective 1: face detection, tracking and skin ROI (forehead / cheeks) selection.

Uses OpenCV's bundled Haar cascade (no model download). The face box is smoothed
over time (exponential moving average) so the ROIs do not jitter frame to frame.
ROIs are defined as fixed fractions of the face box, which keeps eyes, mouth and
hair out of the skin patches.
"""
import cv2
import numpy as np

# (x0, y0, x1, y1) as fractions of the face bounding box
ROI_LAYOUT = {
    "forehead":    (0.30, 0.08, 0.70, 0.25),
    "left_cheek":  (0.15, 0.50, 0.38, 0.72),
    "right_cheek": (0.62, 0.50, 0.85, 0.72),
}
ROI_COLORS = {"forehead": (0, 255, 0), "left_cheek": (255, 128, 0), "right_cheek": (0, 128, 255)}


class FaceTracker:
    def __init__(self, smoothing=0.8, detect_every=1):
        if not hasattr(cv2, "CascadeClassifier"):
            raise ImportError("OpenCV 5 moved the Haar face detector to the contrib build. Run:\n"
                              "  pip uninstall -y opencv-python opencv-python-headless\n"
                              "  pip install opencv-contrib-python")
        path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self.detector = cv2.CascadeClassifier(path)
        self.smoothing = smoothing
        self.detect_every = detect_every
        self.box = None
        self._i = 0

    def update(self, frame_bgr):
        """Return the smoothed face box (x, y, w, h) or None if no face seen yet."""
        if self._i % self.detect_every == 0 or self.box is None:
            gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
            min_side = max(40, min(gray.shape) // 8)
            faces = self.detector.detectMultiScale(gray, 1.1, 5, minSize=(min_side, min_side))
            if len(faces):
                new = np.array(max(faces, key=lambda f: f[2] * f[3]), dtype=float)  # largest face
                self.box = new if self.box is None else self.smoothing * self.box + (1 - self.smoothing) * new
        self._i += 1
        return None if self.box is None else self.box.astype(int)


def roi_boxes(face_box):
    x, y, w, h = face_box
    return {name: (int(x + fx0 * w), int(y + fy0 * h), int(x + fx1 * w), int(y + fy1 * h))
            for name, (fx0, fy0, fx1, fy1) in ROI_LAYOUT.items()}


def mean_rgb(frame_bgr, box):
    x0, y0, x1, y1 = box
    patch = frame_bgr[max(y0, 0):y1, max(x0, 0):x1]
    if patch.size == 0:
        return np.array([np.nan] * 3)
    b, g, r = patch.reshape(-1, 3).mean(axis=0)
    return np.array([r, g, b])


def face_skin_rgb(frame_bgr, face_box):
    """Mean RGB of *skin* pixels in the central face area (YCrCb skin segmentation).
    Eyes, brows, lips, hair and background are rejected by the colour mask, so far more
    useful pixels are averaged than in the small patches -> lower noise."""
    x, y, w, h = face_box
    x0, x1 = max(int(x + 0.12 * w), 0), int(x + 0.88 * w)
    y0, y1 = max(int(y + 0.05 * h), 0), int(y + 0.95 * h)
    patch = frame_bgr[y0:y1, x0:x1]
    if patch.size == 0:
        return np.array([np.nan] * 3), None
    ycc = cv2.cvtColor(patch, cv2.COLOR_BGR2YCrCb)
    mask = cv2.inRange(ycc, (40, 133, 77), (250, 173, 127))
    mask = cv2.erode(mask, np.ones((3, 3), np.uint8))
    if mask.sum() < 255 * 50:                       # too few skin pixels: fall back to whole patch
        mask[:] = 255
    b, g, r = cv2.mean(patch, mask=mask)[:3]
    return np.array([r, g, b]), (x0, y0, x1, y1, mask)


def draw_overlay(frame_bgr, face_box, rois, skin=None):
    out = frame_bgr.copy()
    if skin is not None:                              # tint the skin pixels used by the face_skin ROI
        x0, y0, x1, y1, mask = skin
        region = out[y0:y1, x0:x1]
        tint = region.copy(); tint[mask > 0] = (255, 0, 255)
        out[y0:y1, x0:x1] = cv2.addWeighted(region, 0.75, tint, 0.25, 0)
    x, y, w, h = face_box
    cv2.rectangle(out, (x, y), (x + w, y + h), (255, 255, 255), 2)
    for name, (x0, y0, x1, y1) in rois.items():
        cv2.rectangle(out, (x0, y0), (x1, y1), ROI_COLORS[name], 2)
        cv2.putText(out, name, (x0, y0 - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.45, ROI_COLORS[name], 1)
    return out
