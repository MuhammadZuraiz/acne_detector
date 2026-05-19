"""
utils/skin_tone.py
──────────────────
Multi-region skin tone detection using ITA (Individual Typology Angle).

Accuracy improvements over v1:
  - Stricter brightness range (60–210) to exclude beard stubble (dark) and
    specular highlights (bright). Beard hairs appear as very dark pixels
    that skew the ITA toward Fitzpatrick V/VI even on light-skinned people.
  - Additional dark-pixel exclusion: pixels where any channel < 50 excluded
    (catches beard stubble regardless of hue).
  - Cropped region bounds to avoid known contamination zones:
      Forehead: stops at 0.30 (not hairline), starts at 0.08
      Left/Right Cheeks: only use top 65% of cheek region (avoids beard line)
      Chin: only top 40% (beard-heavy zone — small clean sample)
      Nose Bridge: centre strip only (avoids shadow on nose sides)
  - Outlier rejection tightened to 1.5σ (was 2σ) since real skin ITA
    variance across a face is typically <20° — values outside that are
    contaminated by shadow or beard.
  - Minimum region pixel count raised from 80 to 150.
"""

import numpy as np
import cv2
from dataclasses import dataclass


@dataclass
class SkinToneResult:
    fitzpatrick:    int
    label:          str
    ita:            float
    hex_color:      str
    hyperpig_risk:  str
    description:    str
    region_itas:    dict
    confidence:     str
    note:           str = ""    # accuracy caveat shown in UI


FITZPATRICK = {
    1: {"label":"Type I — Very Light",    "hex":"#f5deb3","hyperpig_risk":"Low",
        "ita_min":55, "ita_max":999,
        "desc":"Very fair skin. Always burns, never tans."},
    2: {"label":"Type II — Light",         "hex":"#f0c8a0","hyperpig_risk":"Low",
        "ita_min":45, "ita_max":55,
        "desc":"Fair skin. Usually burns, minimal tan."},
    3: {"label":"Type III — Medium Light", "hex":"#d4a574","hyperpig_risk":"Moderate",
        "ita_min":28, "ita_max":45,
        "desc":"Medium skin. Sometimes burns, gradually tans."},
    4: {"label":"Type IV — Medium",        "hex":"#c68642","hyperpig_risk":"Moderate",
        "ita_min":10, "ita_max":28,
        "desc":"Olive skin. Rarely burns, tans well."},
    5: {"label":"Type V — Medium Dark",    "hex":"#8d5524","hyperpig_risk":"High",
        "ita_min":-30,"ita_max":10,
        "desc":"Brown skin. Very rarely burns, tans deeply."},
    6: {"label":"Type VI — Dark",          "hex":"#4a2912","hyperpig_risk":"High",
        "ita_min":-999,"ita_max":-30,
        "desc":"Dark brown / black skin. Never burns, deeply pigmented."},
}

# Adjusted region bounds — tighter to avoid beard/shadow/hairline
REGIONS = {
    "Forehead":    (0.20, 0.08, 0.80, 0.30),   # avoid hairline (top 8%)
    "Left Cheek":  (0.05, 0.38, 0.40, 0.62),   # top 65% of cheek (avoids beard line)
    "Right Cheek": (0.60, 0.38, 0.95, 0.62),
    "Nose Bridge": (0.40, 0.28, 0.62, 0.55),   # narrow centre strip
    "Chin":        (0.30, 0.70, 0.70, 0.80),   # top strip only (above beard)
}

MIN_PIXELS = 150


def _ycrcb_skin_mask(img_rgb: np.ndarray) -> np.ndarray:
    ycrcb = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2YCrCb)
    lower = np.array([0,   133, 77],  dtype=np.uint8)
    upper = np.array([255, 173, 127], dtype=np.uint8)
    return cv2.inRange(ycrcb, lower, upper).astype(bool)


def _clean_mask(img_rgb: np.ndarray, lesion_boxes: list) -> np.ndarray:
    """Combined mask: skin hue + brightness + no-lesion + no-very-dark-pixels."""
    h, w = img_rgb.shape[:2]
    skin  = _ycrcb_skin_mask(img_rgb)
    gray  = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2GRAY)

    # Exclude dark pixels (beard stubble, shadows) and bright (specular)
    bright_ok = (gray > 60) & (gray < 210)

    # Exclude pixels where ANY channel < 50 (very dark → beard hair)
    no_dark = (img_rgb[:,:,0] > 50) & (img_rgb[:,:,1] > 50) & (img_rgb[:,:,2] > 50)

    # Exclude lesion boxes with padding
    no_lesion = np.ones((h, w), dtype=bool)
    for box in lesion_boxes:
        x1, y1, x2, y2 = box
        pad = 12
        no_lesion[max(0,y1-pad):min(h,y2+pad), max(0,x1-pad):min(w,x2+pad)] = False

    return skin & bright_ok & no_dark & no_lesion


def _compute_ita(lab_crop: np.ndarray, mask_crop: np.ndarray):
    """Returns ITA float, representative_hex, pixel_count or None on failure."""
    if mask_crop.sum() < MIN_PIXELS:
        return None, "", 0

    lab = lab_crop.astype(np.float32)
    L   = lab[:,:,0][mask_crop] / 255.0 * 100.0
    b   = lab[:,:,2][mask_crop].astype(np.float32) - 128.0
    L_med = float(np.median(L))
    b_med = float(np.median(b))
    if abs(b_med) < 0.5:
        return None, "", 0
    ita = float(np.degrees(np.arctan((L_med - 50.0) / b_med)))

    # Representative hex from RGB median of clean pixels
    px = None
    return ita, "", int(mask_crop.sum())


def _hex_from_region(img_rgb: np.ndarray, mask: np.ndarray) -> str:
    if mask.sum() == 0:
        return "#c68642"
    px = img_rgb[mask]
    r, g, b = int(np.median(px[:,0])), int(np.median(px[:,1])), int(np.median(px[:,2]))
    return f"#{r:02x}{g:02x}{b:02x}"


def _ita_to_fitz(ita: float) -> int:
    for ftype, d in FITZPATRICK.items():
        if d["ita_min"] <= ita < d["ita_max"]:
            return ftype
    return 6 if ita < -30 else 1


def _weighted_median(itas, weights):
    pairs  = sorted(zip(itas, weights), key=lambda x: x[0])
    total  = sum(w for _, w in pairs)
    cumsum = 0.0
    for ita, w in pairs:
        cumsum += w
        if cumsum >= total / 2:
            return ita
    return pairs[-1][0]


def detect_skin_tone(img_rgb: np.ndarray, lesion_boxes: list) -> SkinToneResult:
    h, w   = img_rgb.shape[:2]
    global_mask = _clean_mask(img_rgb, lesion_boxes)
    lab_full    = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2Lab)

    region_results = {}   # name → (ita, pixel_count)

    for name, (fx1, fy1, fx2, fy2) in REGIONS.items():
        rx1, ry1 = max(0,int(fx1*w)), max(0,int(fy1*h))
        rx2, ry2 = min(w,int(fx2*w)), min(h,int(fy2*h))
        region_mask = global_mask[ry1:ry2, rx1:rx2]
        region_lab  = lab_full[ry1:ry2, rx1:rx2]

        ita, _, n_px = _compute_ita(region_lab, region_mask)
        if ita is not None:
            region_results[name] = (ita, n_px)

    if not region_results:
        return SkinToneResult(
            fitzpatrick=3, label=FITZPATRICK[3]["label"],
            ita=35.0, hex_color="#d4a574",
            hyperpig_risk=FITZPATRICK[3]["hyperpig_risk"],
            description=FITZPATRICK[3]["desc"],
            region_itas={}, confidence="Low",
            note="Insufficient clean skin pixels. Result unreliable — try better lighting."
        )

    # Outlier rejection: 1.5σ (tighter than before)
    ita_vals   = [v[0] for v in region_results.values()]
    ita_median = float(np.median(ita_vals))
    ita_std    = float(np.std(ita_vals)) if len(ita_vals) > 1 else 999.0

    clean = {n: v for n, v in region_results.items()
             if abs(v[0] - ita_median) <= 1.5 * ita_std}
    rejected = set(region_results.keys()) - set(clean.keys())

    if not clean:
        clean = region_results

    itas    = [v[0] for v in clean.values()]
    weights = [v[1] for v in clean.values()]
    final   = _weighted_median(itas, weights) if len(itas) > 1 else itas[0]

    # Best hex from region with most pixels
    best_reg  = max(clean.items(), key=lambda x: x[1][1])
    best_name = best_reg[0]
    rx1 = max(0, int(REGIONS[best_name][0]*w))
    ry1 = max(0, int(REGIONS[best_name][1]*h))
    rx2 = min(w, int(REGIONS[best_name][2]*w))
    ry2 = min(h, int(REGIONS[best_name][3]*h))
    # Pass the matching image crop so its shape equals the mask crop
    best_hex = _hex_from_region(img_rgb[ry1:ry2, rx1:rx2], global_mask[ry1:ry2, rx1:rx2])

    n_used = len(clean)
    ita_range = max(itas) - min(itas) if len(itas) > 1 else 0
    if n_used >= 3 and ita_range < 18:
        confidence = "High"
    elif n_used >= 2 and ita_range < 30:
        confidence = "Medium"
    else:
        confidence = "Low"

    ftype = _ita_to_fitz(final)
    data  = FITZPATRICK[ftype]

    note = ""
    if rejected:
        note = (f"Regions excluded as outliers (>1.5σ): {', '.join(rejected)}. "
                f"This often indicates shadow, beard stubble, or hair near the sample area. "
                f"Result based on {n_used} clean region(s).")
    if confidence == "Low":
        note += (" Low confidence — large ITA variance across regions. "
                 "Ensure good, even lighting without shadows for accurate skin tone detection.")

    return SkinToneResult(
        fitzpatrick   = ftype,
        label         = data["label"],
        ita           = round(final, 1),
        hex_color     = best_hex,
        hyperpig_risk = data["hyperpig_risk"],
        description   = data["desc"],
        region_itas   = {n: round(v[0], 1) for n, v in clean.items()},
        confidence    = confidence,
        note          = note.strip(),
    )
