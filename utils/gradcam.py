"""
utils/gradcam.py
─────────────────
Lesion-guided backbone activation map for YOLOv8m-seg.

Why SPPF (layer 9) was wrong:
  SPPF applies max-pooling at multiple scales across the ENTIRE image. Its
  channel-mean activation responds strongly to any high-contrast region —
  including clothing textures — because it has no class specificity.
  Pre-ReLU mean of -0.056 with only 4.6% active positions confirms most
  activations were suppressed, leaving only the shirt visible.

This implementation instead uses:
  1. Layer 4 (C2f at P3/8 stride) — spatial resolution ~80×60 for 640px input,
     8× higher than SPPF. Receptive field is localised to ~48px patches,
     which maps cleanly to individual lesions.
  2. Lesion-guided channel selection: if detections exist, identify which
     channels activate most strongly INSIDE the bounding boxes. Average only
     those channels (top 25%). This makes the map respond to acne-like
     features rather than any high-contrast pattern.
  3. Fallback: if no detections, use global channel-mean on layer 6 (C2f P4).

Pipeline:
  hook → capture (B, C, H, W) → lesion-region channel scoring →
  top-k channel mean → ReLU → normalise → bicubic upsample → JET blend
"""

import numpy as np
import cv2
from PIL import Image


class _FeatureCapture:
    def __init__(self, module):
        self.module   = module
        self.features = None
        self._hook    = None

    def __enter__(self):
        def hook(module, input, output):
            self.features = output.detach().cpu()
        self._hook = self.module.register_forward_hook(hook)
        return self

    def __exit__(self, *args):
        if self._hook:
            self._hook.remove()


def _find_layer(model, target_idx: int):
    """Navigate model.model.model[target_idx]."""
    try:
        seq   = model.model.model
        layer = seq[target_idx]
        info  = f"model.model.model[{target_idx}] — {type(layer).__name__}"
        return layer, info
    except Exception as e:
        return None, str(e)


def _lesion_guided_channels(feat: np.ndarray, boxes: list,
                             img_h: int, img_w: int,
                             top_pct: float = 0.25) -> np.ndarray:
    """
    feat  : (C, fH, fW) numpy array
    boxes : list of [x1,y1,x2,y2] in original image pixels

    Returns a (fH, fW) weighted activation map using only the top-k channels
    that activate most strongly inside the lesion bounding boxes.
    If no boxes, returns global channel-mean.
    """
    C, fH, fW = feat.shape

    if not boxes:
        # Fallback: global channel mean
        return feat.mean(axis=0)

    # Scale boxes to feature-map coordinates
    scale_x = fW / img_w
    scale_y = fH / img_h

    lesion_mask = np.zeros((fH, fW), dtype=bool)
    for box in boxes:
        x1 = max(0, int(box[0] * scale_x))
        y1 = max(0, int(box[1] * scale_y))
        x2 = min(fW, int(box[2] * scale_x) + 1)
        y2 = min(fH, int(box[3] * scale_y) + 1)
        if x2 > x1 and y2 > y1:
            lesion_mask[y1:y2, x1:x2] = True

    if lesion_mask.sum() == 0:
        return feat.mean(axis=0)

    # Score each channel by its mean activation inside lesion regions
    lesion_scores = feat[:, lesion_mask].mean(axis=1)   # (C,)

    # Select top-k channels
    k = max(1, int(C * top_pct))
    top_k_idx = np.argsort(lesion_scores)[-k:]

    activation_map = feat[top_k_idx].mean(axis=0)       # (fH, fW)
    return activation_map


def generate_gradcam(model, pil_image: Image.Image,
                     detections: list = None) -> tuple:
    """
    Returns (blended_pil, raw_heatmap_pil, info_dict, status_str)
    """
    import torch

    img_np  = np.array(pil_image.convert("RGB"))
    h, w    = img_np.shape[:2]
    boxes   = [d["box"] for d in (detections or [])]

    # Choose layer: prefer layer 4 (C2f P3/8, large spatial), fallback to 6
    layer, layer_info = _find_layer(model, 4)
    if layer is None:
        layer, layer_info = _find_layer(model, 6)
    if layer is None:
        layer, layer_info = _find_layer(model, 9)
    if layer is None:
        return None, None, {}, f"No hookable layer found: {layer_info}"

    try:
        with _FeatureCapture(layer) as cap:
            with torch.no_grad():
                _ = model.predict(
                    source  = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR),
                    conf    = 0.25,
                    verbose = False,
                )

        if cap.features is None:
            return None, None, {}, "Hook captured nothing."

        feat = cap.features.squeeze(0).numpy()   # (C, fH, fW)
        C, fH, fW = feat.shape

        # Lesion-guided or global channel selection
        if boxes:
            activation = _lesion_guided_channels(feat, boxes, h, w, top_pct=0.25)
            method_used = f"Lesion-guided top-25% channel selection ({max(1,int(C*0.25))} of {C} channels)"
        else:
            activation  = feat.mean(axis=0)
            method_used = f"Global channel-mean ({C} channels) — no detections to guide selection"

        # ReLU
        relu_map = np.maximum(activation, 0)
        post_relu_pct = float((relu_map > 0).mean() * 100)

        # Normalise
        peak = relu_map.max()
        norm_map = relu_map / peak if peak > 0 else relu_map

        # Upsample
        norm_u8   = (norm_map * 255).astype(np.uint8)
        upsampled = cv2.resize(norm_u8, (w, h), interpolation=cv2.INTER_CUBIC)

        # Draw lesion box outlines on blended image for reference
        jet_bgr  = cv2.applyColorMap(upsampled, cv2.COLORMAP_JET)
        jet_rgb  = cv2.cvtColor(jet_bgr, cv2.COLOR_BGR2RGB)
        blended  = cv2.addWeighted(img_np, 0.50, jet_rgb, 0.50, 0)
        for box in boxes:
            x1,y1,x2,y2 = box
            cv2.rectangle(blended, (x1,y1), (x2,y2), (255,255,255), 2)
            cv2.rectangle(blended, (x1,y1), (x2,y2), (181,97,74),   1)

        raw_heatmap = Image.fromarray(jet_rgb)
        blended_pil = Image.fromarray(blended)

        info = {
            "layer":                layer_info,
            "feature_shape":        f"({C}, {fH}, {fW})",
            "spatial_resolution":   f"{fW}×{fH} (stride {w//fW}×{h//fH})",
            "channel_method":       method_used,
            "post_relu_active":     f"{post_relu_pct:.1f}% of spatial positions",
            "peak_activation":      f"{float(peak):.4f}",
            "upsample":             "Bicubic interpolation",
            "lesion_boxes_used":    str(len(boxes)),
        }
        return blended_pil, raw_heatmap, info, "ok"

    except Exception as e:
        return None, None, {}, f"Grad-CAM failed: {e}"
