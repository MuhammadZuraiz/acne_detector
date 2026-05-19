"""
utils/inference.py
──────────────────
Loads YOLOv8 model and runs inference on a PIL image.
Returns the raw Results object, the annotated image (numpy array),
and a clean list of detection dicts.
"""

import numpy as np
import cv2
from PIL import Image

def load_model(model_path: str):
    """Load YOLOv8 model from .pt file."""
    try:
        from ultralytics import YOLO
        model = YOLO(model_path)
        return model
    except Exception as e:
        raise RuntimeError(f"Failed to load model from {model_path}: {e}")


def run_inference(
    model,
    pil_image: Image.Image,
    conf: float = 0.40,
    iou: float  = 0.45,
    show_masks: bool = True,
    show_conf:  bool = True,
) -> tuple:
    """
    Run YOLOv8 inference on a PIL image.

    Returns
    -------
    results      : ultralytics Results object (raw)
    annotated    : numpy array (RGB) with boxes / masks drawn
    detections   : list of dicts  {box, confidence, mask_xy}
    """
    # Convert PIL → numpy BGR for ultralytics
    img_np  = np.array(pil_image)          # RGB
    img_bgr = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)

    results = model.predict(
        source    = img_bgr,
        conf      = conf,
        iou       = iou,
        verbose   = False,
    )

    result = results[0]

    # ── annotated image ──────────────────────────────────────────────────────
    annotated_bgr = result.plot(
        masks  = show_masks,
        conf   = show_conf,
        boxes  = True,
        labels = True,
        line_width = 1,
    )
    annotated_rgb = cv2.cvtColor(annotated_bgr, cv2.COLOR_BGR2RGB)

    # ── parse detections ─────────────────────────────────────────────────────
    detections = []
    boxes = result.boxes

    if boxes is not None:
        for i, box in enumerate(boxes):
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            confidence = float(box.conf[0])

            det = {
                "index"     : i,
                "box"       : [int(x1), int(y1), int(x2), int(y2)],
                "confidence": confidence,
                "cx"        : int((x1 + x2) / 2),
                "cy"        : int((y1 + y2) / 2),
                "width"     : int(x2 - x1),
                "height"    : int(y2 - y1),
                "mask_xy"   : None,
            }

            # attach segmentation mask polygon if available
            if result.masks is not None and i < len(result.masks.xy):
                det["mask_xy"] = result.masks.xy[i].tolist()

            detections.append(det)

    return result, annotated_rgb, detections
