"""
utils/inflammation.py
──────────────────────
Computes a per-lesion and overall inflammation score by analysing
the colour of pixels inside each segmentation mask.

Method:
  - For each lesion, sample the RGB pixels inside its bounding box
    (or mask polygon if available)
  - Compute the Redness Index:  RI = R / (G + 1)
    High RI → inflamed/active pustule/papule (red, angry)
    Low  RI → comedone / healing / flat (less red)
  - Normalise RI to a 0–1 inflammation score per lesion
  - Aggregate to an overall score with lesion-size weighting

Lesion type estimation (from size + redness):
  - Small area + low redness  → Comedone (blackhead/whitehead)
  - Small area + high redness → Papule
  - Large area + high redness → Pustule / Cystic
  - Large area + low redness  → Nodule / Post-inflammatory
"""

import numpy as np
import cv2
from dataclasses import dataclass, field


@dataclass
class LesionAnalysis:
    index:          int
    redness_index:  float          # raw R/(G+1) ratio
    inflammation:   float          # 0.0 – 1.0 normalised
    lesion_type:    str            # Comedone | Papule | Pustule | Cystic | Nodule
    area_px:        int
    stage:          str            # Active | Healing | Flat


@dataclass
class InflammationResult:
    overall_score:    float                    # 0.0 – 1.0
    overall_label:    str                      # Low | Moderate | High | Very High
    lesions:          list = field(default_factory=list)   # list[LesionAnalysis]
    dominant_type:    str  = "Unknown"
    type_counts:      dict = field(default_factory=dict)
    recommendation:   str  = ""
    acne_stage:       str  = ""               # Flaring | Stable | Resolving | Mixed


# ── constants ─────────────────────────────────────────────────────────────────
# Redness index thresholds (empirically tuned on face photos)
RI_LOW    = 1.10    # below this → low redness
RI_HIGH   = 1.40    # above this → high redness

# Area thresholds (pixels²) to distinguish small vs large lesions
AREA_SMALL = 500
AREA_LARGE = 2000

LABEL_MAP = {
    (0.00, 0.30): "Low",
    (0.30, 0.55): "Moderate",
    (0.55, 0.75): "High",
    (0.75, 1.01): "Very High",
}

STAGE_RECOMMENDATIONS = {
    "Flaring":   "Active flare detected. Avoid heavy products; use gentle, anti-inflammatory actives (Zinc, Centella, Azelaic Acid). Do not pick.",
    "Stable":    "Acne appears stable. Maintain your routine and introduce preventive actives like Niacinamide or low-strength BHA.",
    "Resolving": "Lesions appear to be healing. Focus on barrier repair (Ceramides, Centella) and hyperpigmentation prevention (Niacinamide, Vitamin C).",
    "Mixed":     "Mixed stages detected — some lesions are active, others healing. Spot-treat active lesions; use barrier-repair products overall.",
    "Clear":     "No significant inflammation detected. Maintain a gentle preventive routine.",
}

TYPE_INGREDIENT_HINTS = {
    "Comedone": "Salicylic Acid (BHA) and retinoids work best for comedones — they unclog pores and prevent new formation.",
    "Papule":   "Benzoyl Peroxide targets the bacteria causing papules. Combine with Niacinamide to reduce post-lesion redness.",
    "Pustule":  "Benzoyl Peroxide wash + topical antibiotic (if prescribed). Do not pop — risk of scarring and spread.",
    "Cystic":   "Cystic lesions are deep and require dermatologist intervention. Oral treatments (antibiotics, isotretinoin) are typically needed.",
    "Nodule":   "Nodular acne is the most severe form. Prescription-only treatment strongly recommended. Avoid touching.",
}


def _sample_pixels(img_rgb: np.ndarray, box: list, mask_xy=None) -> np.ndarray:
    """
    Return RGB pixel array from inside a lesion region.
    Uses the segmentation polygon if available, otherwise the bounding box.
    """
    x1, y1, x2, y2 = box
    h, w = img_rgb.shape[:2]

    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)

    if mask_xy is not None and len(mask_xy) > 4:
        # create a polygon mask within the bounding box crop
        pts = np.array(mask_xy, dtype=np.int32)
        region_mask = np.zeros((h, w), dtype=np.uint8)
        cv2.fillPoly(region_mask, [pts], 255)
        pixels = img_rgb[region_mask > 0]
    else:
        crop = img_rgb[y1:y2, x1:x2]
        pixels = crop.reshape(-1, 3)

    # filter out near-white (specular) and near-black (shadow) pixels
    brightness = pixels.mean(axis=1)
    pixels = pixels[(brightness > 40) & (brightness < 220)]

    return pixels


def _redness_index(pixels: np.ndarray) -> float:
    if len(pixels) == 0:
        return 1.0
    r = pixels[:, 0].astype(float)
    g = pixels[:, 1].astype(float)
    return float(np.median(r / (g + 1.0)))


def _normalise_ri(ri: float) -> float:
    """Map raw RI to 0–1 inflammation score."""
    score = (ri - RI_LOW) / (RI_HIGH - RI_LOW)
    return float(np.clip(score, 0.0, 1.0))


def _classify_lesion(area_px: int, inflammation: float) -> tuple[str, str]:
    """Returns (lesion_type, stage)."""
    high_red = inflammation >= 0.5
    large    = area_px >= AREA_LARGE
    small    = area_px < AREA_SMALL

    if small and not high_red:
        ltype = "Comedone"
    elif small and high_red:
        ltype = "Papule"
    elif large and high_red:
        ltype = "Cystic" if area_px >= AREA_LARGE * 2 else "Pustule"
    else:
        ltype = "Nodule"

    # stage
    if inflammation >= 0.65:
        stage = "Active"
    elif inflammation >= 0.30:
        stage = "Healing"
    else:
        stage = "Flat"

    return ltype, stage


def _overall_label(score: float) -> str:
    for (lo, hi), label in LABEL_MAP.items():
        if lo <= score < hi:
            return label
    return "Very High"


def _dominant_type(type_counts: dict) -> str:
    if not type_counts:
        return "Unknown"
    return max(type_counts, key=type_counts.get)


def _acne_stage(lesions: list) -> str:
    if not lesions:
        return "Clear"
    stages = [l.stage for l in lesions]
    active   = stages.count("Active")
    healing  = stages.count("Healing")
    flat     = stages.count("Flat")
    total    = len(stages)

    if active / total >= 0.6:
        return "Flaring"
    if healing / total >= 0.5:
        return "Resolving"
    if flat / total >= 0.6:
        return "Stable"
    return "Mixed"


def compute_inflammation(img_rgb: np.ndarray, detections: list) -> InflammationResult:
    """
    Parameters
    ----------
    img_rgb    : np.ndarray (H, W, 3) RGB
    detections : list of dicts from inference.run_inference()

    Returns
    -------
    InflammationResult dataclass
    """
    if not detections:
        return InflammationResult(
            overall_score  = 0.0,
            overall_label  = "Low",
            dominant_type  = "None",
            type_counts    = {},
            recommendation = STAGE_RECOMMENDATIONS["Clear"],
            acne_stage     = "Clear",
        )

    lesion_analyses = []
    type_counts     = {}

    for det in detections:
        pixels = _sample_pixels(img_rgb, det["box"], det.get("mask_xy"))
        ri     = _redness_index(pixels)
        score  = _normalise_ri(ri)
        area   = det["width"] * det["height"]
        ltype, stage = _classify_lesion(area, score)

        lesion_analyses.append(LesionAnalysis(
            index         = det["index"],
            redness_index = round(ri, 3),
            inflammation  = round(score, 3),
            lesion_type   = ltype,
            area_px       = area,
            stage         = stage,
        ))

        type_counts[ltype] = type_counts.get(ltype, 0) + 1

    # area-weighted overall score
    areas  = np.array([l.area_px for l in lesion_analyses], dtype=float)
    scores = np.array([l.inflammation for l in lesion_analyses])
    weights = areas / areas.sum() if areas.sum() > 0 else np.ones(len(areas)) / len(areas)
    overall = float(np.dot(weights, scores))

    dom_type  = _dominant_type(type_counts)
    stage     = _acne_stage(lesion_analyses)
    rec       = STAGE_RECOMMENDATIONS.get(stage, "")
    if dom_type in TYPE_INGREDIENT_HINTS:
        rec += " " + TYPE_INGREDIENT_HINTS[dom_type]

    return InflammationResult(
        overall_score  = round(overall, 3),
        overall_label  = _overall_label(overall),
        lesions        = lesion_analyses,
        dominant_type  = dom_type,
        type_counts    = type_counts,
        recommendation = rec.strip(),
        acne_stage     = stage,
    )


def build_radar_data(inflam_result: "InflammationResult", detections: list) -> dict:
    """
    Build data for an acne type confidence radar chart.

    For each lesion type, computes:
      - count-based score (% of lesions that are this type)
      - confidence-weighted score (avg confidence of lesions of this type)
      - inflammation-weighted score (avg inflammation of lesions of this type)

    Returns a dict ready for matplotlib radar plotting.
    """
    type_order = ["Comedone", "Papule", "Pustule", "Cystic", "Nodule"]
    total      = max(len(detections), 1)

    # Map detection index -> confidence
    conf_map = {d["index"]: d["confidence"] for d in detections}

    counts    = {t: 0   for t in type_order}
    conf_sums = {t: 0.0 for t in type_order}
    infl_sums = {t: 0.0 for t in type_order}

    for l in inflam_result.lesions:
        lt = l.lesion_type
        if lt in counts:
            counts[lt]    += 1
            conf_sums[lt] += conf_map.get(l.index, 0.5)
            infl_sums[lt] += l.inflammation

    # Normalise to 0-1
    count_scores = [counts[t] / total for t in type_order]
    conf_scores  = [conf_sums[t] / max(counts[t], 1) for t in type_order]
    infl_scores  = [infl_sums[t] / max(counts[t], 1) for t in type_order]

    return {
        "labels":        type_order,
        "count_scores":  count_scores,
        "conf_scores":   conf_scores,
        "infl_scores":   infl_scores,
        "counts":        [counts[t] for t in type_order],
    }
