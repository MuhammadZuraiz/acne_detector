"""
services/analysis_service.py
Orchestrates all existing utils. No ML logic lives here — it delegates
entirely to the established pipeline modules.
"""
import io, base64, sys
from pathlib import Path

import numpy as np
from PIL import Image

# ── Path: allow importing from the project-root utils/ folder ─────────────────
# Structure:  project/backend/services/analysis_service.py
#             project/utils/inference.py  ← existing utils live here
_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_ROOT))

from utils.inference      import load_model, run_inference
from utils.severity       import compute_severity
from utils.inflammation   import compute_inflammation, build_radar_data
from utils.skin_tone      import detect_skin_tone
from utils.texture        import compute_texture
from utils.zone_analysis  import analyse_zones, zone_summary
from utils.progression    import analyse_progression
from utils.recommendations import get_recommendations
from utils.heatmap        import generate_heatmap
from utils.gradcam        import generate_gradcam
from utils.face_guard     import validate_image


# ── Image → base64 helper ─────────────────────────────────────────────────────
def _b64(img, quality: int = 88) -> str:
    if isinstance(img, np.ndarray):
        img = Image.fromarray(img.astype(np.uint8))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode()


class AnalysisService:
    def __init__(self, model_path: str):
        self.model      = load_model(model_path)
        self.model_path = model_path

    # ── Main pipeline ──────────────────────────────────────────────────────────
    def run(
        self,
        pil_image:   Image.Image,
        image_bytes: bytes,
        conf:        float = 0.40,
        iou:         float = 0.45,
        skin_type:   str   = "oily",
        show_masks:  bool  = True,
    ) -> dict:

        img_np = np.array(pil_image)
        h, w   = img_np.shape[:2]

        # ── 1. Face validation ─────────────────────────────────────────────────
        guard = validate_image(img_np)
        if guard.errors:
            return {"error": guard.errors[0], "warnings": guard.warnings}

        # ── 2. YOLOv8 inference ────────────────────────────────────────────────
        result, annotated_np, detections = run_inference(
            self.model, pil_image,
            conf=conf, iou=iou,
            show_masks=show_masks, show_conf=True,
        )
        lesion_boxes = [d["box"] for d in detections]

        # ── 3. Analysis modules ────────────────────────────────────────────────
        severity_info = compute_severity(detections, img_np)
        inflam        = compute_inflammation(img_np, detections)
        skin_tone     = detect_skin_tone(img_np, lesion_boxes)
        texture       = compute_texture(img_np, lesion_boxes)
        progression   = analyse_progression(detections, inflam)
        zone_insights = analyse_zones(severity_info.get("zones", {}))
        recs          = get_recommendations(
                            severity_info["severity"],
                            severity_info.get("zones", {}),
                            skin_type, skin_tone, inflam,
                        )
        radar_data    = build_radar_data(inflam, detections)
        z_summary     = zone_summary(zone_insights)

        # ── 4. Images ──────────────────────────────────────────────────────────
        orig_b64 = _b64(pil_image)

        ann_pil  = Image.fromarray(annotated_np.astype(np.uint8)).resize(
                       (w, h), Image.LANCZOS)
        ann_b64  = _b64(ann_pil)

        heatmap_b64 = _b64(generate_heatmap(pil_image, detections))

        gc_blended, gc_raw, gc_info, gc_status = generate_gradcam(
            self.model, pil_image, detections
        )
        gc_blended_b64 = _b64(gc_blended) if gc_blended is not None else None
        gc_raw_b64     = _b64(gc_raw)     if gc_raw     is not None else None

        # ── 5. Serialise ───────────────────────────────────────────────────────
        return {
            # ── Images
            "orig_b64":       orig_b64,
            "ann_b64":        ann_b64,
            "heatmap_b64":    heatmap_b64,
            "gc_blended_b64": gc_blended_b64,
            "gc_raw_b64":     gc_raw_b64,
            "gc_info":        gc_info,
            "gc_status":      gc_status,

            # ── Detection summary
            "lesion_count":    severity_info["count"],
            "severity":        severity_info["severity"],
            "severity_grade":  severity_info["grade"],
            "avg_confidence":  float(severity_info["avg_confidence"]),
            "recommendation":  severity_info["recommendation"],
            "zones":           severity_info.get("zones", {}),
            "detections":      detections,

            # ── Skin tone
            "skin_tone": {
                "fitzpatrick":   skin_tone.fitzpatrick,
                "label":         skin_tone.label,
                "ita":           skin_tone.ita,
                "hex_color":     skin_tone.hex_color,
                "hyperpig_risk": skin_tone.hyperpig_risk,
                "description":   skin_tone.description,
                "region_itas":   skin_tone.region_itas,
                "confidence":    skin_tone.confidence,
                "note":          skin_tone.note,
            },

            # ── Inflammation
            "inflammation": {
                "overall_score":  inflam.overall_score,
                "overall_label":  inflam.overall_label,
                "dominant_type":  inflam.dominant_type,
                "type_counts":    inflam.type_counts,
                "acne_stage":     inflam.acne_stage,
                "recommendation": inflam.recommendation,
                "lesions": [
                    {
                        "index":         l.index,
                        "redness_index": l.redness_index,
                        "inflammation":  l.inflammation,
                        "lesion_type":   l.lesion_type,
                        "area_px":       l.area_px,
                        "stage":         l.stage,
                    }
                    for l in inflam.lesions
                ],
            },

            # ── Texture
            "texture": {
                "roughness_score": texture.roughness_score,
                "roughness_label": texture.roughness_label,
                "glcm_score":      texture.glcm_score,
                "lbp_score":       texture.lbp_score,
                "contrast":        texture.contrast,
                "homogeneity":     texture.homogeneity,
                "energy":          texture.energy,
                "correlation":     texture.correlation,
                "lbp_entropy":     texture.lbp_entropy,
                "interpretation":  texture.interpretation,
                "recommendation":  texture.recommendation,
                "pixel_count":     texture.pixel_count,
            },

            # ── Progression
            "progression": {
                "flare_score":     progression.flare_score,
                "flare_label":     progression.flare_label,
                "pattern":         progression.pattern,
                "trajectory":      progression.trajectory,
                "stage_dist":      progression.stage_dist,
                "size_cv":         progression.size_cv,
                "conf_spread":     progression.conf_spread,
                "inflam_variance": progression.inflam_variance,
                "interpretation":  progression.interpretation,
                "action_note":     progression.action_note,
            },

            # ── Zone analysis
            "zone_insights": [
                {
                    "zone":          z.zone,
                    "count":         z.count,
                    "icon":          z.icon,
                    "likely_causes": z.likely_causes,
                    "explanation":   z.explanation,
                    "targeted_tips": z.targeted_tips,
                    "ingredients":   z.ingredients,
                    "urgency":       z.urgency,
                }
                for z in zone_insights
            ],
            "zone_summary": z_summary,

            # ── Recommendations
            "recommendations": {
                "cleanser":        recs["cleanser"],
                "actives":         recs["actives"],
                "moisturiser":     recs["moisturiser"],
                "spf":             recs["spf"],
                "spot_treatments": recs["spot_treatments"],
                "routine_note":    recs["routine_note"],
                "warning":         recs["warning"],
                "skin_tone_notes": recs.get("skin_tone_notes", []),
                "inflam_notes":    recs.get("inflam_notes", []),
            },

            # ── Radar chart data
            "radar_data": radar_data,

            # ── Meta
            "warnings":    guard.warnings,
            "image_size":  [w, h],
        }

    # ── PDF generation ─────────────────────────────────────────────────────────
    def generate_pdf(self, pil_image: Image.Image,
                     result: dict, patient_name: str,
                     conf_threshold: float = 0.4) -> bytes:
        from utils.report       import generate_pdf_report
        from utils.skin_tone    import SkinToneResult
        from utils.inflammation import InflammationResult, LesionAnalysis
        from utils.progression  import ProgressionResult
        from utils.texture      import TextureResult

        ann_np = np.array(
            Image.open(io.BytesIO(base64.b64decode(result["ann_b64"])))
        )

        sev = {
            "count":          result["lesion_count"],
            "severity":       result["severity"],
            "grade":          result["severity_grade"],
            "avg_confidence": result["avg_confidence"],
            "recommendation": result["recommendation"],
            "zones":          result["zones"],
        }

        st = result["skin_tone"]
        skin_tone = SkinToneResult(**st)

        inf = result["inflammation"]
        inflam = InflammationResult(
            overall_score  = inf["overall_score"],
            overall_label  = inf["overall_label"],
            dominant_type  = inf["dominant_type"],
            type_counts    = inf["type_counts"],
            acne_stage     = inf["acne_stage"],
            recommendation = inf["recommendation"],
            lesions        = [LesionAnalysis(**l) for l in inf["lesions"]],
        )

        progression = ProgressionResult(**result["progression"])
        texture     = TextureResult(**result["texture"])

        return generate_pdf_report(
            pil_image, ann_np, sev,
            result["detections"], conf_threshold, patient_name,
            skin_tone=skin_tone, inflam=inflam,
            progression=progression, texture=texture,
        )
