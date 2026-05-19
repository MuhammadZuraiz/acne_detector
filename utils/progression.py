"""
utils/progression.py
─────────────────────
Analyses lesion progression patterns from:
  - Size distribution (coefficient of variation in bounding-box area)
  - Confidence spread (max - min detection confidence)
  - Inflammation variance across lesions
  - Stage composition (Active / Healing / Flat ratios)

Outputs:
  - flare_score     : 0.0 – 1.0  (higher = more active)
  - pattern         : "Active Flare" | "Chronic" | "Resolving" | "Stable" | "Unclear"
  - trajectory      : "Worsening" | "Mixed" | "Stabilising" | "Improving" | "Stable"
  - stage_dist      : dict {stage: count}
  - size_cv         : float  (coefficient of variation of lesion areas)
  - conf_spread     : float  (max_conf - min_conf)
  - inflam_variance : float
  - interpretation  : plain-English paragraph
  - action_note     : short actionable sentence
"""

import numpy as np
from dataclasses import dataclass, field


@dataclass
class ProgressionResult:
    flare_score:     float          # 0.0 – 1.0
    pattern:         str            # Active Flare | Chronic | Resolving | Stable | Unclear
    trajectory:      str            # Worsening | Mixed | Stabilising | Improving | Stable
    stage_dist:      dict = field(default_factory=dict)   # {Active:n, Healing:n, Flat:n}
    size_cv:         float = 0.0    # coefficient of variation of areas
    conf_spread:     float = 0.0    # max - min confidence
    inflam_variance: float = 0.0
    interpretation:  str  = ""
    action_note:     str  = ""
    flare_label:     str  = ""      # Low | Moderate | High | Very High


# ── Thresholds ────────────────────────────────────────────────────────────────
SIZE_CV_HIGH    = 0.70   # >this → highly variable lesion sizes (mixed stages)
SIZE_CV_CHRONIC = 0.30   # <this → uniform sizes (chronic/stable pattern)
CONF_SPREAD_HIGH = 0.35  # >this → model sees varying confidence (different lesion clarity)
INFLAM_VAR_HIGH  = 0.06  # >this → some lesions very inflamed, others not


PATTERN_INTERPRETATIONS = {
    "Active Flare": (
        "Lesion sizes and inflammation levels vary significantly across the face — "
        "a pattern consistent with an active flare where new lesions are forming alongside "
        "older ones at different healing stages. This is the most dynamic phase and also "
        "the most sensitive: avoid introducing new actives or exfoliants right now, as "
        "the skin barrier is likely compromised."
    ),
    "Chronic": (
        "Lesion sizes are relatively uniform and inflammation is consistent, suggesting a "
        "chronic, stable acne pattern rather than an acute flare. Chronic acne tends to "
        "respond well to long-term maintenance routines — retinoids and consistent BHA use "
        "are most effective here. Improvement is gradual but predictable."
    ),
    "Resolving": (
        "A significant proportion of lesions show signs of healing — lower inflammation "
        "and flat stages dominate. The skin appears to be recovering. Focus now should "
        "shift to barrier repair and hyperpigmentation prevention rather than aggressive "
        "active treatments."
    ),
    "Stable": (
        "Lesion patterns are consistent with low activity and minimal new formation. "
        "This is a maintenance phase — sustain the current routine, add sun protection, "
        "and consider introducing gentle preventive actives like Niacinamide if not already used."
    ),
    "Unclear": (
        "Insufficient lesions or data to determine a clear progression pattern. "
        "A single photo provides a snapshot — tracking over multiple sessions gives "
        "a more reliable picture of whether acne is improving, stable, or worsening."
    ),
}

ACTION_NOTES = {
    "Active Flare":  "Simplify your routine. Cleanse, moisturise, SPF. Reintroduce actives only once the flare calms.",
    "Chronic":       "Consistency is key. Stick to your routine for at least 8–12 weeks before evaluating results.",
    "Resolving":     "Switch focus to barrier repair and fading. Niacinamide and Vitamin C will help even skin tone.",
    "Stable":        "Maintain your current routine. Introduce one new active at a time if you wish to improve further.",
    "Unclear":       "Upload photos regularly to track changes over time and build a clearer progression picture.",
}

FLARE_LABELS = {
    (0.00, 0.25): "Low",
    (0.25, 0.50): "Moderate",
    (0.50, 0.75): "High",
    (0.75, 1.01): "Very High",
}


def _flare_label(score: float) -> str:
    for (lo, hi), label in FLARE_LABELS.items():
        if lo <= score < hi:
            return label
    return "Very High"


def _trajectory(stage_dist: dict, size_cv: float, inflam_var: float) -> str:
    total   = max(sum(stage_dist.values()), 1)
    active  = stage_dist.get("Active",  0) / total
    healing = stage_dist.get("Healing", 0) / total
    flat    = stage_dist.get("Flat",    0) / total

    if active >= 0.6:
        return "Worsening"
    if healing >= 0.5:
        return "Improving"
    if flat >= 0.6:
        return "Stable"
    if active >= 0.3 and healing >= 0.3:
        return "Mixed"
    return "Stabilising"


def analyse_progression(detections: list, inflam_result) -> ProgressionResult:
    """
    Parameters
    ----------
    detections    : list of dicts from inference.run_inference()
    inflam_result : InflammationResult from compute_inflammation()

    Returns
    -------
    ProgressionResult
    """
    if not detections or len(detections) < 2:
        return ProgressionResult(
            flare_score    = 0.0,
            pattern        = "Unclear",
            trajectory     = "Stable",
            stage_dist     = {},
            interpretation = PATTERN_INTERPRETATIONS["Unclear"],
            action_note    = ACTION_NOTES["Unclear"],
            flare_label    = "Low",
        )

    # ── size variance ─────────────────────────────────────────────────────────
    areas = np.array([d["width"] * d["height"] for d in detections], dtype=float)
    size_cv = float(areas.std() / (areas.mean() + 1e-6))

    # ── confidence spread ─────────────────────────────────────────────────────
    confs       = np.array([d["confidence"] for d in detections])
    conf_spread = float(confs.max() - confs.min())

    # ── inflammation variance ─────────────────────────────────────────────────
    if inflam_result.lesions:
        inflam_scores = np.array([l.inflammation for l in inflam_result.lesions])
        inflam_var    = float(inflam_scores.var())
    else:
        inflam_var = 0.0

    # ── stage distribution ────────────────────────────────────────────────────
    stage_dist = {"Active": 0, "Healing": 0, "Flat": 0}
    for l in inflam_result.lesions:
        stage_dist[l.stage] = stage_dist.get(l.stage, 0) + 1

    # ── flare score (weighted composite) ─────────────────────────────────────
    # Each component normalised to 0-1 and weighted
    size_score   = min(size_cv / SIZE_CV_HIGH, 1.0)                  # weight 0.35
    conf_score   = min(conf_spread / CONF_SPREAD_HIGH, 1.0)          # weight 0.20
    inflam_score = min(inflam_var / INFLAM_VAR_HIGH, 1.0)            # weight 0.25
    # active ratio from stage dist
    total_l    = max(sum(stage_dist.values()), 1)
    active_ratio = stage_dist["Active"] / total_l                    # weight 0.20

    flare_score = (
        0.35 * size_score
        + 0.20 * conf_score
        + 0.25 * inflam_score
        + 0.20 * active_ratio
    )
    flare_score = float(np.clip(flare_score, 0.0, 1.0))

    # ── pattern ───────────────────────────────────────────────────────────────
    active_r  = stage_dist["Active"]  / total_l
    healing_r = stage_dist["Healing"] / total_l
    flat_r    = stage_dist["Flat"]    / total_l

    if flare_score >= 0.55 or (active_r >= 0.5 and size_cv >= SIZE_CV_HIGH * 0.7):
        pattern = "Active Flare"
    elif size_cv < SIZE_CV_CHRONIC and inflam_var < INFLAM_VAR_HIGH:
        pattern = "Chronic" if active_r > 0.3 else "Stable"
    elif healing_r >= 0.45 and flat_r >= 0.2:
        pattern = "Resolving"
    elif flat_r >= 0.6:
        pattern = "Stable"
    else:
        pattern = "Unclear"

    trajectory = _trajectory(stage_dist, size_cv, inflam_var)

    return ProgressionResult(
        flare_score     = round(flare_score, 3),
        pattern         = pattern,
        trajectory      = trajectory,
        stage_dist      = stage_dist,
        size_cv         = round(size_cv, 3),
        conf_spread     = round(conf_spread, 3),
        inflam_variance = round(inflam_var, 4),
        interpretation  = PATTERN_INTERPRETATIONS.get(pattern, PATTERN_INTERPRETATIONS["Unclear"]),
        action_note     = ACTION_NOTES.get(pattern, ACTION_NOTES["Unclear"]),
        flare_label     = _flare_label(flare_score),
    )
