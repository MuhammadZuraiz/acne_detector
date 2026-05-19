"""
utils/heatmap.py
─────────────────
Generates a kernel-density-estimation heatmap of lesion spatial distribution,
blended over the original face image.

Pipeline:
  1. Extract lesion centroids (cx, cy) weighted by lesion area (larger lesions = more weight)
  2. Fit a 2-D Gaussian KDE on the centroids
  3. Evaluate the KDE on a grid matching the image dimensions
  4. Apply a perceptually-uniform colormap (hot → transparent)
  5. Alpha-blend over the original image
  6. Optionally mark each lesion centroid with a small dot

Returns a PIL Image ready to display or save.
"""

import numpy as np
import cv2
from PIL import Image


def _kde_density_map(
    centroids: np.ndarray,
    weights:   np.ndarray,
    h: int,
    w: int,
    bandwidth: float | None = None,
) -> np.ndarray:
    """
    Compute a 2-D weighted Gaussian KDE density map.

    Parameters
    ----------
    centroids : (N, 2) array of (x, y) pixel coordinates
    weights   : (N,)  array of non-negative weights
    h, w      : image dimensions
    bandwidth : KDE bandwidth in pixels (None = Scott's rule)

    Returns
    -------
    density : (h, w) float array, values in [0, 1]
    """
    if len(centroids) == 0:
        return np.zeros((h, w), dtype=np.float32)

    # Normalise weights
    weights = np.asarray(weights, dtype=float)
    weights = weights / weights.sum()

    # Default bandwidth: Scott's rule scaled to image size
    n = len(centroids)
    if bandwidth is None:
        bandwidth = (n ** (-1 / 6)) * max(h, w) * 0.08
    bandwidth = max(bandwidth, 1.0)

    # Build density map using manual Gaussian splatting
    # (avoids scipy dependency issue and is ~3x faster for small N)
    density = np.zeros((h, w), dtype=np.float64)
    sigma   = bandwidth

    Y, X = np.mgrid[0:h, 0:w]

    for (cx, cy), wt in zip(centroids, weights):
        gauss = np.exp(-((X - cx) ** 2 + (Y - cy) ** 2) / (2 * sigma ** 2))
        density += wt * gauss

    # Normalise to [0, 1]
    peak = density.max()
    if peak > 0:
        density /= peak

    return density.astype(np.float32)


def _apply_heatmap_colormap(density: np.ndarray) -> np.ndarray:
    """
    Convert density map to RGBA heatmap using a warm colormap.
    Low density → transparent; high density → opaque red/orange.
    """
    h, w = density.shape

    # Custom warm colormap: transparent → yellow → orange → red
    # R, G, B channels as functions of density t ∈ [0, 1]
    t = density

    r = np.clip(t * 2.0,         0, 1)            # red rises fast
    g = np.clip(t * 1.5 - 0.1,  0, 1) * 0.7      # green moderate
    b = np.zeros_like(t)                            # no blue
    a = np.clip(t * 1.2 - 0.05, 0, 0.80)          # alpha: transparent at low density

    rgba = np.stack([r, g, b, a], axis=-1)
    return (rgba * 255).astype(np.uint8)


def generate_heatmap(
    pil_image:    Image.Image,
    detections:   list,
    bandwidth:    float | None = None,
    dot_radius:   int = 4,
    show_dots:    bool = True,
    blend_alpha:  float = 0.72,
) -> Image.Image:
    """
    Generate a lesion density heatmap blended over the original image.

    Parameters
    ----------
    pil_image   : original PIL RGB image
    detections  : list of dicts from inference.run_inference()
    bandwidth   : KDE bandwidth in pixels (None = auto)
    dot_radius  : radius of lesion centroid markers in pixels
    show_dots   : whether to mark each lesion centroid
    blend_alpha : overall heatmap opacity (0–1)

    Returns
    -------
    PIL Image (RGB) — original + heatmap overlay
    """
    img_np = np.array(pil_image.convert("RGB"))
    h, w   = img_np.shape[:2]

    if not detections:
        return pil_image.copy()

    # Extract centroids and area-based weights
    centroids = np.array([[d["cx"], d["cy"]] for d in detections], dtype=float)
    areas     = np.array([d["width"] * d["height"] for d in detections], dtype=float)
    # Weight by square-root of area (avoids one large lesion dominating entirely)
    weights   = np.sqrt(areas + 1e-6)

    # KDE density map
    density = _kde_density_map(centroids, weights, h, w, bandwidth)

    # RGBA heatmap
    heat_rgba = _apply_heatmap_colormap(density)
    heat_pil  = Image.fromarray(heat_rgba, mode="RGBA")

    # Blend over original
    base_rgba = pil_image.convert("RGBA")
    blended   = Image.alpha_composite(base_rgba, heat_pil)
    result    = blended.convert("RGB")

    # Optional: draw centroid dots
    if show_dots and detections:
        result_np = np.array(result)
        for det in detections:
            cx, cy = det["cx"], det["cy"]
            # White dot with red border
            cv2.circle(result_np, (cx, cy), dot_radius + 1, (255, 255, 255), -1)
            cv2.circle(result_np, (cx, cy), dot_radius,     (200, 60, 60),   -1)
        result = Image.fromarray(result_np)

    return result


def generate_heatmap_standalone(
    pil_image:  Image.Image,
    detections: list,
    bandwidth:  float | None = None,
) -> Image.Image:
    """
    Generate a standalone heatmap (black background, no original image blend).
    Useful for the zone map view.
    """
    img_np  = np.array(pil_image)
    h, w    = img_np.shape[:2]

    if not detections:
        return Image.fromarray(np.zeros((h, w, 3), dtype=np.uint8))

    centroids = np.array([[d["cx"], d["cy"]] for d in detections], dtype=float)
    areas     = np.array([d["width"] * d["height"] for d in detections], dtype=float)
    weights   = np.sqrt(areas + 1e-6)

    density   = _kde_density_map(centroids, weights, h, w, bandwidth)

    # Apply OpenCV colormap (COLORMAP_HOT) for the standalone version
    density_u8  = (density * 255).astype(np.uint8)
    heat_bgr    = cv2.applyColorMap(density_u8, cv2.COLORMAP_HOT)
    heat_rgb    = cv2.cvtColor(heat_bgr, cv2.COLOR_BGR2RGB)

    return Image.fromarray(heat_rgb)
