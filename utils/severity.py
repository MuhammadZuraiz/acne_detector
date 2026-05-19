"""
utils/severity.py
─────────────────
Computes acne severity grade from detection results and
assigns face-zone distribution using normalised bounding-box centres.

Severity scale (IGA-inspired):
  0         → Clear
  1 – 5     → Mild
  6 – 20    → Moderate
  21+       → Severe
"""

import numpy as np

# ── thresholds[i] = minimum lesion count for grade i ────────────────────────
SEVERITY_THRESHOLDS = {0: 0, 1: 1, 2: 6, 3: 21}   # 0=Clear 1=Mild 2=Moderate 3=Severe

SEVERITY_LABELS = {0: "Clear", 1: "Mild", 2: "Moderate", 3: "Severe"}

RECOMMENDATIONS = {
    "Clear": (
        "No active lesions detected. Maintain a gentle cleansing routine and "
        "use SPF daily to prevent future breakouts."
    ),
    "Mild": (
        "Mild acne detected. Consider over-the-counter products containing "
        "salicylic acid (0.5–2%) or benzoyl peroxide (2.5–5%). Cleanse twice "
        "daily and avoid picking."
    ),
    "Moderate": (
        "Moderate acne detected. A dermatologist consultation is recommended. "
        "Topical retinoids or azelaic acid may be beneficial. Consistent "
        "skincare and dietary awareness can help."
    ),
    "Severe": (
        "Severe acne detected. Please consult a dermatologist promptly. "
        "Prescription-strength treatments (oral antibiotics, isotretinoin) "
        "may be necessary. Avoid self-treatment."
    ),
}

# ── face zones (normalised y-coordinate bands, approximate) ─────────────────
# Image is assumed to be a face crop; adjust bands if needed.
FACE_ZONES = {
    "Forehead"   : (0.00, 0.30),
    "T-Zone / Nose": (0.30, 0.55),
    "Left Cheek" : None,   # uses x-based logic below
    "Right Cheek": None,
    "Chin / Jaw" : (0.75, 1.00),
}


def _assign_zone(cx_norm: float, cy_norm: float) -> str:
    """Return the face zone name for a normalised (cx, cy)."""
    if cy_norm < 0.30:
        return "Forehead"
    if 0.30 <= cy_norm < 0.55:
        return "T-Zone / Nose"
    if 0.55 <= cy_norm < 0.75:
        return "Left Cheek" if cx_norm < 0.5 else "Right Cheek"
    return "Chin / Jaw"


def compute_severity(detections: list, image_np: np.ndarray) -> dict:
    """
    Parameters
    ----------
    detections : list of dicts from inference.run_inference()
    image_np   : original image as numpy array (H, W, 3)

    Returns
    -------
    dict with keys:
        count, severity, avg_confidence, recommendation, zones
    """
    count = len(detections)
    h, w  = image_np.shape[:2]

    # ── severity grade ───────────────────────────────────────────────────────
    if count == 0:
        grade = 0
    elif count <= SEVERITY_THRESHOLDS[2] - 1:
        grade = 1
    elif count <= SEVERITY_THRESHOLDS[3] - 1:
        grade = 2
    else:
        grade = 3

    severity_name = SEVERITY_LABELS[grade]

    # ── average confidence ────────────────────────────────────────────────────
    if count > 0:
        avg_conf = np.mean([d["confidence"] for d in detections])
    else:
        avg_conf = 0.0

    # ── zone distribution ─────────────────────────────────────────────────────
    zone_counts = {
        "Forehead"      : 0,
        "T-Zone / Nose" : 0,
        "Left Cheek"    : 0,
        "Right Cheek"   : 0,
        "Chin / Jaw"    : 0,
    }

    for det in detections:
        cx_norm = det["cx"] / w
        cy_norm = det["cy"] / h
        zone    = _assign_zone(cx_norm, cy_norm)
        zone_counts[zone] += 1

    # Remove empty zones for cleaner display
    zones_filtered = {k: v for k, v in zone_counts.items() if v > 0}
    if not zones_filtered:
        zones_filtered = zone_counts   # keep all if all empty

    return {
        "count"          : count,
        "severity"       : severity_name,
        "grade"          : grade,
        "avg_confidence" : avg_conf,
        "recommendation" : RECOMMENDATIONS[severity_name],
        "zones"          : zones_filtered,
    }
