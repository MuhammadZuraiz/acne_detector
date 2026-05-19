"""
utils/face_guard.py
────────────────────
Validates uploaded images before running inference:
  - Detects whether a face is present using OpenCV Haar cascade
  - Warns if multiple faces are detected
  - Warns if the face region is too small (low resolution)
  - Warns if the image is too dark or too bright

Returns a FaceGuardResult with a list of warnings and a proceed flag.
No extra dependencies — uses OpenCV which is already installed.
"""

import numpy as np
import cv2
import os
from dataclasses import dataclass, field


@dataclass
class FaceGuardResult:
    proceed:      bool
    face_count:   int
    warnings:     list = field(default_factory=list)
    errors:       list = field(default_factory=list)   # hard blockers
    face_boxes:   list = field(default_factory=list)   # [(x,y,w,h), ...]
    largest_face_pct: float = 0.0  # largest face as % of image area


# Haar cascade shipped with OpenCV
CASCADE_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"


def _brightness_stats(img_rgb: np.ndarray) -> tuple[float, float]:
    gray = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2GRAY)
    return float(gray.mean()), float(gray.std())


def validate_image(img_rgb: np.ndarray) -> FaceGuardResult:
    """
    Run pre-inference validation checks on an RGB image.

    Parameters
    ----------
    img_rgb : np.ndarray (H, W, 3)

    Returns
    -------
    FaceGuardResult
    """
    warnings = []
    errors   = []
    h, w     = img_rgb.shape[:2]
    img_area = h * w

    # ── 1. Resolution check ───────────────────────────────────────────────────
    if img_area < 200 * 200:
        errors.append("Image resolution too low (minimum 200×200 px). Upload a higher-quality photo.")
    elif img_area < 400 * 400:
        warnings.append("Low resolution image — detection accuracy may be reduced. 640×640 or higher is recommended.")

    # ── 2. Brightness check ───────────────────────────────────────────────────
    mean_bright, bright_std = _brightness_stats(img_rgb)
    if mean_bright < 45:
        warnings.append("Image appears too dark. Use natural lighting or increase brightness for best results.")
    elif mean_bright > 220:
        warnings.append("Image appears overexposed. Strong flash or direct sunlight can wash out skin details.")

    # ── 3. Face detection ─────────────────────────────────────────────────────
    face_boxes = []
    largest_pct = 0.0

    if os.path.exists(CASCADE_PATH):
        img_bgr = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR)
        gray    = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        # Equalise for better detection under varied lighting
        gray_eq = cv2.equalizeHist(gray)

        cascade = cv2.CascadeClassifier(CASCADE_PATH)
        faces   = cascade.detectMultiScale(
            gray_eq,
            scaleFactor  = 1.10,
            minNeighbors = 7,
            minSize      = (100, 100),
        )

        if len(faces) > 0:
            face_boxes = [tuple(int(v) for v in f) for f in faces]
            areas      = [fw * fh for (_, _, fw, fh) in face_boxes]
            largest_pct = max(areas) / img_area * 100

            if len(faces) > 2:
                warnings.append(
                    f"{len(faces)} faces detected. For best zone analysis, upload a photo with one face only."
                )

        else:
            # No frontal face — could be a side angle (common for acne photos)
            # Try profile cascade too
            profile_path = cv2.data.haarcascades + "haarcascade_profileface.xml"
            if os.path.exists(profile_path):
                profile_cascade = cv2.CascadeClassifier(profile_path)
                profiles = profile_cascade.detectMultiScale(gray_eq, scaleFactor=1.10, minNeighbors=6, minSize=(100,100))
                if len(profiles) > 0:
                    face_boxes  = [tuple(int(v) for v in f) for f in profiles]
                    largest_pct = max(fw*fh for (_,_,fw,fh) in face_boxes) / img_area * 100
                else:
                    warnings.append(
                        "No face detected. If this is a side-angle or cropped photo the model will still attempt detection, "
                        "but zone analysis accuracy may be reduced."
                    )
    else:
        warnings.append("Face validation skipped — Haar cascade not found.")

    proceed = len(errors) == 0

    return FaceGuardResult(
        proceed          = proceed,
        face_count       = len(face_boxes),
        warnings         = warnings,
        errors           = errors,
        face_boxes       = face_boxes,
        largest_face_pct = round(largest_pct, 1),
    )
