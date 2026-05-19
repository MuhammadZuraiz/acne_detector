"""
utils/texture.py
─────────────────
Skin texture roughness analysis using GLCM + LBP on non-lesion skin regions.

Method:
  GLCM (Gray-Level Co-occurrence Matrix):
    Captures coarse texture structure — pore size, surface irregularity.
    Metrics: contrast, dissimilarity, homogeneity, energy, correlation, ASM.

  LBP (Local Binary Pattern):
    Captures micro-texture patterns — fine lines, bumps, skin grain.
    Uses uniform LBP (radius=1, 8 points) + multi-scale (radius=2, 3).
    Entropy of LBP histogram → higher entropy = more irregular = rougher.

  Combined score:
    roughness = 0.55 * glcm_roughness + 0.45 * lbp_roughness
    Normalised to 0–100. Higher = rougher skin texture.

Why GLCM + LBP over YOLOv8 backbone features:
  - GLCM + LBP are specifically designed for texture quantification
  - YOLOv8 backbone is optimised for detection, not texture analysis
  - The combination is more interpretable and calibrated for skin
  - Multiple scale analysis (LBP at 3 radii) catches both fine and coarse roughness
"""

import numpy as np
import cv2
from dataclasses import dataclass


@dataclass
class TextureResult:
    roughness_score:  float        # 0–100
    roughness_label:  str          # Smooth | Mild | Moderate | Rough
    glcm_score:       float        # 0–100  (GLCM contribution)
    lbp_score:        float        # 0–100  (LBP contribution)
    # GLCM raw properties (mean across 4 angles)
    contrast:         float
    homogeneity:      float
    energy:           float
    correlation:      float
    # LBP
    lbp_entropy:      float        # mean across scales
    interpretation:   str
    recommendation:   str
    pixel_count:      int          # usable skin pixels analysed


ROUGHNESS_LABELS = {
    (0,  30): ("Smooth",   "Skin texture appears smooth with minimal surface irregularity."),
    (30, 50): ("Mild",     "Mild texture irregularity detected. Common with mild acne or post-acne marks."),
    (50, 70): ("Moderate", "Moderate surface roughness. Likely due to active lesions, scarring, or enlarged pores."),
    (70,101): ("Rough",    "Significant texture roughness detected. May indicate active inflammation, scarring, or dehydration."),
}

ROUGHNESS_RECOMMENDATIONS = {
    "Smooth":   "Maintain your current routine. Consider a weekly gentle exfoliant to sustain texture quality.",
    "Mild":     "A BHA exfoliant (Salicylic Acid 1–2%) 2–3x per week will help smooth mild texture irregularity.",
    "Moderate": "Consistent use of a retinoid (Adapalene or Retinol) over 8–12 weeks is the most effective approach for moderate roughness.",
    "Rough":    "A dermatologist-prescribed retinoid, along with consistent barrier repair (Ceramides, Centella), is recommended for significant roughness.",
}

# Number of grey levels for GLCM
N_GREY = 64


def _build_skin_mask(img_rgb: np.ndarray, lesion_boxes: list, pad: int = 14) -> np.ndarray:
    """
    Returns boolean mask of clean skin pixels.
    Extra exclusions vs v1:
      - Pixels with ANY channel < 55 excluded (beard stubble, dark hair)
      - Local variance check: 5×5 patch std > 35 excluded (beard transition zones)
      - Brightness range tightened to 65–215
    """
    h, w = img_rgb.shape[:2]

    ycrcb = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2YCrCb)
    lower = np.array([0,   133, 77],  dtype=np.uint8)
    upper = np.array([255, 173, 127], dtype=np.uint8)
    skin  = cv2.inRange(ycrcb, lower, upper).astype(bool)

    no_lesion = np.ones((h, w), dtype=bool)
    for box in lesion_boxes:
        x1, y1, x2, y2 = box
        no_lesion[max(0,y1-pad):min(h,y2+pad), max(0,x1-pad):min(w,x2+pad)] = False

    gray   = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2GRAY)
    bright = (gray > 65) & (gray < 215)

    # Exclude beard/dark-hair pixels — any channel too dark
    no_dark = (img_rgb[:,:,0] > 55) & (img_rgb[:,:,1] > 55) & (img_rgb[:,:,2] > 55)

    # Local variance filter: exclude high-variance patches (beard transition, pores with hair)
    gray_f  = gray.astype(np.float32)
    mean_sq = cv2.blur(gray_f ** 2, (5, 5))
    mean_v  = cv2.blur(gray_f,      (5, 5))
    local_var = mean_sq - mean_v ** 2
    smooth  = local_var < 35.0   # exclude patchy/hairy regions

    return skin & no_lesion & bright & no_dark & smooth


def _quantise(gray: np.ndarray, n: int = N_GREY) -> np.ndarray:
    """Quantise 8-bit grayscale to n levels."""
    return (gray.astype(np.float32) / 255.0 * (n - 1)).astype(np.int32)


def _glcm_manual(q: np.ndarray, mask: np.ndarray, d: int = 1) -> np.ndarray:
    """
    Compute GLCM from quantised image for 4 angles (0°, 45°, 90°, 135°).
    Only considers pixel pairs where both pixels are in the mask.
    Returns averaged (symmetric) GLCM of shape (N_GREY, N_GREY).
    """
    n   = N_GREY
    glcm = np.zeros((n, n), dtype=np.float64)

    offsets = [(0, d), (d, d), (d, 0), (d, -d)]   # 0°,45°,90°,135°

    for dy, dx in offsets:
        # source and target slices
        if dy >= 0:
            sy, ey = 0, q.shape[0] - dy
            ty, ffy = dy, q.shape[0]
        else:
            sy, ey = -dy, q.shape[0]
            ty, ffy = 0, q.shape[0] + dy

        if dx >= 0:
            sx, ex = 0, q.shape[1] - dx
            tx, ffx = dx, q.shape[1]
        else:
            sx, ex = -dx, q.shape[1]
            tx, ffx = 0, q.shape[1] + dx

        src_mask  = mask[sy:ey, sx:ex]
        tgt_mask  = mask[ty:ffy, tx:ffx]
        valid     = src_mask & tgt_mask

        i_vals = q[sy:ey, sx:ex][valid]
        j_vals = q[ty:ffy, tx:ffx][valid]

        np.add.at(glcm, (i_vals, j_vals), 1)
        np.add.at(glcm, (j_vals, i_vals), 1)   # symmetrise

    total = glcm.sum()
    if total > 0:
        glcm /= total
    return glcm


def _glcm_properties(glcm: np.ndarray) -> dict:
    """Compute standard GLCM texture properties."""
    n    = glcm.shape[0]
    I, J = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")

    contrast     = float(np.sum(glcm * (I - J) ** 2))
    dissimilarity = float(np.sum(glcm * np.abs(I - J)))
    homogeneity  = float(np.sum(glcm / (1 + (I - J) ** 2)))
    energy       = float(np.sum(glcm ** 2))
    # Correlation
    mu_i  = float(np.sum(I * glcm))
    mu_j  = float(np.sum(J * glcm))
    sig_i = float(np.sqrt(np.sum(glcm * (I - mu_i) ** 2) + 1e-10))
    sig_j = float(np.sqrt(np.sum(glcm * (J - mu_j) ** 2) + 1e-10))
    correlation = float(np.sum(glcm * (I - mu_i) * (J - mu_j)) / (sig_i * sig_j))

    return {
        "contrast":      contrast,
        "dissimilarity": dissimilarity,
        "homogeneity":   homogeneity,
        "energy":        energy,
        "correlation":   correlation,
    }


def _lbp_single(gray_crop: np.ndarray, radius: int = 1, n_points: int = 8) -> float:
    """
    Compute LBP entropy for one region at a given radius.
    Higher entropy → more varied micro-texture → rougher.
    """
    h, w = gray_crop.shape
    lbp_img = np.zeros((h, w), dtype=np.uint8)

    angles = np.linspace(0, 2 * np.pi, n_points, endpoint=False)
    coords = [(int(round(radius * np.cos(a))), int(round(radius * np.sin(a)))) for a in angles]

    for bit, (dy, dx) in enumerate(coords):
        # Shift image
        y1, y2 = max(0, -dy), min(h, h - dy)
        x1, x2 = max(0, -dx), min(w, w - dx)
        sy1, sy2 = max(0, dy), min(h, h + dy)
        sx1, sx2 = max(0, dx), min(w, w + dx)

        neighbour = gray_crop[sy1:sy2, sx1:sx2]
        center    = gray_crop[y1:y2, x1:x2]

        h_n, w_n = neighbour.shape
        h_c, w_c = center.shape
        hh = min(h_n, h_c)
        ww = min(w_n, w_c)

        cond = neighbour[:hh, :ww] >= center[:hh, :ww]
        lbp_img[y1:y1+hh, x1:x1+ww] += (cond.astype(np.uint8) << bit)

    # Histogram + entropy
    hist, _ = np.histogram(lbp_img, bins=256, range=(0, 256))
    hist     = hist.astype(np.float64)
    hist    /= hist.sum() + 1e-10
    entropy  = -np.sum(hist * np.log2(hist + 1e-10))

    # Normalise: max LBP entropy ≈ 8 bits → 8.0
    return float(entropy / 8.0)


def _lbp_multiscale(gray_region: np.ndarray) -> float:
    """
    Multi-scale LBP entropy: radii 1, 2, 3 weighted by scale importance.
    """
    e1 = _lbp_single(gray_region, radius=1, n_points=8)
    e2 = _lbp_single(gray_region, radius=2, n_points=12)
    e3 = _lbp_single(gray_region, radius=3, n_points=16)
    # Fine scale weighted more
    return float(0.50 * e1 + 0.30 * e2 + 0.20 * e3)


def _roughness_label(score: float) -> tuple[str, str]:
    for (lo, hi), (label, desc) in ROUGHNESS_LABELS.items():
        if lo <= score < hi:
            return label, desc
    return "Rough", ROUGHNESS_LABELS[(70, 101)][1]


def compute_texture(img_rgb: np.ndarray, lesion_boxes: list) -> TextureResult:
    """
    Compute skin texture roughness using GLCM + LBP.

    Parameters
    ----------
    img_rgb      : np.ndarray (H, W, 3) RGB
    lesion_boxes : list of [x1, y1, x2, y2]

    Returns
    -------
    TextureResult
    """
    h, w   = img_rgb.shape[:2]
    mask   = _build_skin_mask(img_rgb, lesion_boxes)
    n_px   = int(mask.sum())

    if n_px < 200:
        return TextureResult(
            roughness_score=0.0, roughness_label="Smooth",
            glcm_score=0.0, lbp_score=0.0,
            contrast=0.0, homogeneity=1.0, energy=1.0, correlation=1.0,
            lbp_entropy=0.0,
            interpretation="Insufficient clean skin pixels for texture analysis.",
            recommendation="Ensure good lighting and minimal lesion coverage for accurate results.",
            pixel_count=n_px,
        )

    gray = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2GRAY)

    # ── GLCM ──────────────────────────────────────────────────────────────────
    q    = _quantise(gray)
    glcm = _glcm_manual(q, mask, d=1)
    props = _glcm_properties(glcm)

    # Also compute at d=2 for multi-scale GLCM
    glcm2 = _glcm_manual(q, mask, d=2)
    props2 = _glcm_properties(glcm2)

    # Average d=1 and d=2
    contrast    = (props["contrast"]    + props2["contrast"])    / 2
    homogeneity = (props["homogeneity"] + props2["homogeneity"]) / 2
    energy      = (props["energy"]      + props2["energy"])      / 2
    correlation = (props["correlation"] + props2["correlation"]) / 2

    # GLCM roughness score: contrast ↑ + (1-homogeneity) ↑ + (1-energy) ↑
    # Empirically calibrated normalisation factors for skin
    glcm_roughness = (
        0.40 * min(contrast / 0.30, 1.0)      +
        0.35 * min((1 - homogeneity) / 0.60, 1.0) +
        0.25 * min((1 - energy) / 0.98, 1.0)
    )
    glcm_score = float(np.clip(glcm_roughness * 100, 0, 100))

    # ── LBP (on a representative skin crop for efficiency) ────────────────────
    # Extract the largest contiguous skin region (bounding box of mask)
    ys, xs = np.where(mask)
    if len(xs) > 0:
        cy1, cy2 = int(ys.min()), int(ys.max())
        cx1, cx2 = int(xs.min()), int(xs.max())
        # Cap crop to avoid huge regions
        cy2 = min(cy2, cy1 + 400)
        cx2 = min(cx2, cx1 + 400)
        gray_crop = gray[cy1:cy2, cx1:cx2]
        crop_mask = mask[cy1:cy2, cx1:cx2]
        # Zero out non-skin pixels in crop
        gray_skin = gray_crop.copy()
        gray_skin[~crop_mask] = 0
    else:
        gray_skin = gray

    lbp_entropy = _lbp_multiscale(gray_skin)
    lbp_score   = float(np.clip(lbp_entropy * 100, 0, 100))

    # ── Combined score ────────────────────────────────────────────────────────
    roughness_score = float(0.55 * glcm_score + 0.45 * lbp_score)
    roughness_score = float(np.clip(roughness_score, 0, 100))

    label, interpretation = _roughness_label(roughness_score)
    recommendation        = ROUGHNESS_RECOMMENDATIONS[label]

    return TextureResult(
        roughness_score = round(roughness_score, 1),
        roughness_label = label,
        glcm_score      = round(glcm_score, 1),
        lbp_score       = round(lbp_score, 1),
        contrast        = round(contrast, 4),
        homogeneity     = round(homogeneity, 4),
        energy          = round(energy, 4),
        correlation     = round(correlation, 4),
        lbp_entropy     = round(lbp_entropy, 4),
        interpretation  = interpretation,
        recommendation  = recommendation,
        pixel_count     = n_px,
    )
