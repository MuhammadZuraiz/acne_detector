"""
utils/report.py
───────────────
Full PDF report including: severity, zones, skin tone, inflammation,
texture roughness, progression indicators, and top inflamed lesions.
Uses fpdf2. All characters are ASCII-safe (no em dashes or special symbols).
"""

import io
import os
import tempfile
import uuid
import numpy as np
from datetime import datetime
from PIL import Image



def _ascii(text: str) -> str:
    """Replace Unicode characters unsupported by Helvetica with ASCII equivalents."""
    replacements = {
        "–": "-",   # en dash
        "—": "-",   # em dash
        "‘": "'",   # left single quote
        "’": "'",   # right single quote
        "“": '"',   # left double quote
        "”": '"',   # right double quote
        "…": "...", # ellipsis
        "•": "-",   # bullet
        "°": "deg", # degree
        "±": "+/-", # plus-minus
        "×": "x",   # multiplication
        "÷": "/",   # division
        "→": "->",  # right arrow
        "←": "<-",  # left arrow
        "≤": "<=",  # less or equal
        "≥": ">=",  # greater or equal
    }
    for uni, asc in replacements.items():
        text = text.replace(uni, asc)
    # Final catch-all: drop any remaining non-ASCII
    return text.encode("ascii", errors="replace").decode("ascii").replace("?", "-")


def _pil_to_temp_path(pil_img, directory: str, suffix=".jpg"):
    path = os.path.join(directory, f"{uuid.uuid4().hex}{suffix}")
    pil_img.save(path, format="JPEG", quality=88)
    return path


def generate_pdf_report(
    original_image,
    annotated_image,
    severity_info: dict,
    detections: list,
    conf_threshold: float,
    patient_name: str = "Anonymous",
    skin_tone=None,
    inflam=None,
    progression=None,
    texture=None,
) -> bytes:
    try:
        from fpdf import FPDF
    except ImportError:
        raise ImportError("fpdf2 required. Run: pip install fpdf2")

    # ── Palette ───────────────────────────────────────────────────────────────
    BG      = (250, 248, 245)
    SURFACE = (255, 255, 255)
    CARD    = (242, 237, 230)
    ACCENT  = (181,  97,  74)
    TEXT    = ( 28,  25,  23)
    MUTED   = (120, 113, 108)
    MILD    = ( 74, 124, 111)
    MODCOL  = (154, 123,   0)
    SEVERE  = (184,  64,  64)

    SEV_COLORS = {"Clear": MILD, "Mild": MILD, "Moderate": MODCOL, "Severe": SEVERE}
    sev_color  = SEV_COLORS.get(severity_info["severity"], ACCENT)

    tmp_dir = tempfile.TemporaryDirectory(prefix="acnescope_report_")
    orig_path = _pil_to_temp_path(original_image, tmp_dir.name)
    if isinstance(annotated_image, np.ndarray):
        ann_pil = Image.fromarray(annotated_image.astype(np.uint8))
    else:
        ann_pil = annotated_image
    ann_path = _pil_to_temp_path(ann_pil, tmp_dir.name)

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=12)
    W, H, M = pdf.w, pdf.h, 14

    # ── helpers ────────────────────────────────────────────────────────────────
    def bg():
        pdf.set_fill_color(*BG)
        pdf.rect(0, 0, W, H, style="F")

    def card_rect(x, y, w, h, color=SURFACE):
        pdf.set_fill_color(*color)
        pdf.rect(x, y, w, h, style="F")

    def label(x, y, txt, color=MUTED, size=6.5, bold=False):
        pdf.set_xy(x, y)
        pdf.set_font("Helvetica", "B" if bold else "", size)
        pdf.set_text_color(*color)
        pdf.cell(0, 4, _ascii(str(txt)))

    def value(x, y, txt, color=TEXT, size=10, bold=True):
        pdf.set_xy(x, y)
        pdf.set_font("Helvetica", "B" if bold else "", size)
        pdf.set_text_color(*color)
        pdf.cell(0, 6, _ascii(str(txt)))

    def hline(y, color=CARD):
        pdf.set_draw_color(*color)
        pdf.line(M, y, W - M, y)

    def section_head(y, title):
        pdf.set_fill_color(*CARD)
        pdf.rect(M, y, W - 2*M, 7, style="F")
        pdf.set_fill_color(*ACCENT)
        pdf.rect(M, y, 3, 7, style="F")
        pdf.set_xy(M + 5, y + 1)
        pdf.set_font("Helvetica", "B", 7.5)
        pdf.set_text_color(*ACCENT)
        pdf.cell(0, 5, title.upper())
        return y + 10

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE 1 — Overview
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    bg()

    # Header bar
    pdf.set_fill_color(*ACCENT)
    pdf.rect(0, 0, W, 22, style="F")
    pdf.set_xy(M, 5)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 10, "AcneScope")
    pdf.set_font("Helvetica", "", 8)
    pdf.set_xy(W - M - 50, 8)
    pdf.cell(50, 6, "AI Skin Analysis Report", align="R")

    # Meta strip
    now = datetime.now().strftime("%B %d, %Y  %H:%M")
    meta = [("PATIENT", patient_name), ("DATE", now),
            ("MODEL", "YOLOv8m-seg"), ("THRESHOLD", f"{conf_threshold:.0%}")]
    mw = (W - 2*M) / 4
    for i, (lbl, val) in enumerate(meta):
        x = M + i * mw
        card_rect(x, 25, mw - 1.5, 14, SURFACE)
        label(x + 2, 27, lbl)
        value(x + 2, 31, str(val), size=8)

    y = 44

    # Severity banner
    pdf.set_fill_color(*sev_color)
    pdf.rect(M, y, W - 2*M, 12, style="F")
    pdf.set_xy(M + 4, y + 2)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(255, 255, 255)
    sev_txt = f"{severity_info['severity'].upper()} ACNE  -  {severity_info['count']} LESIONS DETECTED"
    pdf.cell(0, 8, _ascii(sev_txt))
    y += 16

    # Images
    img_w = (W - 2*M - 5) / 2
    img_h = min(img_w * (original_image.height / original_image.width), 65)
    label(M, y, "ORIGINAL IMAGE"); label(M + img_w + 5, y, "DETECTION RESULT")
    y += 4
    card_rect(M, y, img_w, img_h, SURFACE)
    card_rect(M + img_w + 5, y, img_w, img_h, SURFACE)
    pdf.image(orig_path, x=M, y=y, w=img_w, h=img_h)
    pdf.image(ann_path,  x=M + img_w + 5, y=y, w=img_w, h=img_h)
    y += img_h + 6

    # Key metrics row
    metrics = [
        ("LESIONS", str(severity_info["count"])),
        ("SEVERITY", severity_info["severity"]),
        ("AVG CONF", f"{severity_info['avg_confidence']:.0%}"),
    ]
    if skin_tone:
        metrics.append(("FITZPATRICK", f"Type {skin_tone.fitzpatrick}"))
    if inflam:
        metrics.append(("INFLAMMATION", f"{inflam.overall_score:.0%}"))
    if texture:
        metrics.append(("TEXTURE", f"{texture.roughness_label}"))

    cw = (W - 2*M - (len(metrics)-1)*1.5) / len(metrics)
    for i, (lbl, val) in enumerate(metrics):
        x = M + i * (cw + 1.5)
        card_rect(x, y, cw, 16, SURFACE)
        label(x+2, y+2, lbl)
        pdf.set_xy(x+2, y+6)
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_text_color(*sev_color if lbl in ("LESIONS","SEVERITY") else TEXT)
        pdf.cell(cw-4, 7, val)
    y += 21

    # Recommendation
    card_rect(M, y, W-2*M, 18, SURFACE)
    pdf.set_fill_color(*ACCENT)
    pdf.rect(M, y, 3, 18, style="F")
    label(M+5, y+2, "RECOMMENDATION")
    pdf.set_xy(M+5, y+7)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(W-2*M-8, 4.5, _ascii(severity_info["recommendation"]))
    y += 23

    # Zone distribution
    zones = severity_info.get("zones", {})
    if zones:
        y = section_head(y, "Face Zone Distribution")
        total_z = max(sum(zones.values()), 1)
        bw = W - 2*M
        for zn, cnt in zones.items():
            pct = cnt / total_z
            label(M, y, f"{zn}  ({cnt} lesion{'s' if cnt!=1 else ''})", size=7.5, color=TEXT)
            y += 4
            pdf.set_fill_color(*CARD)
            pdf.rect(M, y, bw, 3.5, style="F")
            pdf.set_fill_color(*ACCENT)
            pdf.rect(M, y, bw*pct, 3.5, style="F")
            y += 6

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE 2 — Skin Profile + Progression
    # ══════════════════════════════════════════════════════════════════════════
    pdf.add_page()
    bg()

    # Sub-header
    pdf.set_fill_color(*CARD)
    pdf.rect(0, 0, W, 14, style="F")
    pdf.set_fill_color(*ACCENT)
    pdf.rect(0, 14, W, 1.5, style="F")
    pdf.set_xy(M, 3)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(*ACCENT)
    pdf.cell(0, 8, "AcneScope")
    pdf.set_xy(M+30, 3)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 8, _ascii("  Skin Profile and Progression Analysis"))
    y2 = 20

    # Skin tone
    if skin_tone:
        y2 = section_head(y2, "Skin Tone (Auto-detected)")
        card_rect(M, y2, W-2*M, 28, SURFACE)
        pdf.set_fill_color(*ACCENT)
        # colour swatch square
        try:
            r = int(skin_tone.hex_color[1:3], 16)
            g = int(skin_tone.hex_color[3:5], 16)
            b = int(skin_tone.hex_color[5:7], 16)
            pdf.set_fill_color(r, g, b)
        except Exception:
            pdf.set_fill_color(*ACCENT)
        pdf.rect(M+2, y2+2, 18, 18, style="F")
        label(M+24, y2+3, _ascii(skin_tone.label), color=TEXT, size=9, bold=True)
        label(M+24, y2+9, f"ITA angle: {skin_tone.ita}  |  PIH Risk: {skin_tone.hyperpig_risk}", size=7.5)
        label(M+24, y2+14, _ascii(skin_tone.description), size=7.5)
        conf_c = MILD if skin_tone.confidence=="High" else MODCOL if skin_tone.confidence=="Medium" else SEVERE
        label(M+24, y2+19, f"Detection confidence: {skin_tone.confidence}", color=conf_c, size=7.5, bold=True)
        regions_txt = "  |  ".join([f"{k}: {v}" for k, v in list(skin_tone.region_itas.items())[:4]])
        label(M+2, y2+22, f"Regions sampled: {regions_txt}", size=6.5)
        y2 += 33

    # Inflammation
    if inflam:
        y2 = section_head(y2, "Inflammation Analysis")
        inf_metrics = [
            ("Score", f"{inflam.overall_score:.0%}"),
            ("Level", inflam.overall_label),
            ("Stage", inflam.acne_stage),
            ("Dominant Type", inflam.dominant_type),
        ]
        iw = (W - 2*M - 4.5) / 4
        for i, (lbl, val) in enumerate(inf_metrics):
            x = M + i*(iw+1.5)
            card_rect(x, y2, iw, 14, SURFACE)
            label(x+2, y2+2, lbl)
            inf_c = SEVERE if "High" in val or "Flaring" in val else MILD if "Low" in val or "Stable" in val else MODCOL
            pdf.set_xy(x+2, y2+6)
            pdf.set_font("Helvetica", "B", 8.5)
            pdf.set_text_color(*inf_c)
            pdf.cell(iw-4, 6, val)
        y2 += 19

        # Type breakdown
        total_l = max(sum(inflam.type_counts.values()), 1)
        tc_map  = {"Comedone":(120,113,108),"Papule":(154,123,0),"Pustule":(192,112,48),"Cystic":(184,64,64),"Nodule":(139,0,0)}
        bw = W - 2*M
        for lt, cnt in inflam.type_counts.items():
            if cnt == 0: continue
            pct = cnt / total_l
            tc  = tc_map.get(lt, ACCENT)
            label(M, y2, f"{lt}  ({cnt}  |  {pct:.0%})", color=tc, size=7, bold=True)
            y2 += 3.5
            pdf.set_fill_color(*CARD)
            pdf.rect(M, y2, bw, 3, style="F")
            pdf.set_fill_color(*tc)
            pdf.rect(M, y2, bw*pct, 3, style="F")
            y2 += 5

    # Texture
    if texture:
        y2 = section_head(y2, "Skin Texture Roughness (GLCM + LBP)")
        card_rect(M, y2, W-2*M, 18, SURFACE)
        tx_c = MILD if texture.roughness_label=="Smooth" else MODCOL if texture.roughness_label=="Mild" else SEVERE
        label(M+2, y2+2, "ROUGHNESS SCORE", size=6.5)
        pdf.set_xy(M+2, y2+6)
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(*tx_c)
        pdf.cell(0, 7, f"{texture.roughness_label.upper()}  {texture.roughness_score:.0f}/100")
        label(M+70, y2+2, f"GLCM: {texture.glcm_score:.0f}  |  LBP: {texture.lbp_score:.0f}  |  {texture.pixel_count:,} skin px", size=6.5)
        label(M+2, y2+14, _ascii(texture.recommendation), size=6.5)
        y2 += 23

    # Progression
    if progression:
        y2 = section_head(y2, "Lesion Progression Indicators")
        prog_metrics = [
            ("Pattern",    progression.pattern),
            ("Trajectory", progression.trajectory),
            ("Flare Score",f"{progression.flare_score:.0%}"),
            ("Stage",      inflam.acne_stage if inflam else "-"),
        ]
        pw = (W - 2*M - 4.5) / 4
        for i, (lbl, val) in enumerate(prog_metrics):
            x = M + i*(pw+1.5)
            card_rect(x, y2, pw, 14, SURFACE)
            label(x+2, y2+2, lbl)
            prog_c = SEVERE if val in ("Active Flare","Worsening","Flaring") else MILD if val in ("Stable","Improving","Resolving") else MODCOL
            pdf.set_xy(x+2, y2+6)
            pdf.set_font("Helvetica", "B", 8)
            pdf.set_text_color(*prog_c)
            pdf.cell(pw-4, 6, val)
        y2 += 19

        # Action note
        card_rect(M, y2, W-2*M, 14, SURFACE)
        pdf.set_fill_color(*ACCENT)
        pdf.rect(M, y2, 3, 14, style="F")
        label(M+5, y2+2, "ACTION")
        pdf.set_xy(M+5, y2+6)
        pdf.set_font("Helvetica", "", 7.5)
        pdf.set_text_color(*MUTED)
        pdf.multi_cell(W-2*M-8, 4, _ascii(progression.action_note))
        y2 += 19

    # ══════════════════════════════════════════════════════════════════════════
    # PAGE 3 — Detection log
    # ══════════════════════════════════════════════════════════════════════════
    if detections:
        pdf.add_page()
        bg()
        pdf.set_fill_color(*CARD)
        pdf.rect(0, 0, W, 14, style="F")
        pdf.set_fill_color(*ACCENT)
        pdf.rect(0, 14, W, 1.5, style="F")
        pdf.set_xy(M, 3)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(*ACCENT)
        pdf.cell(0, 8, "AcneScope")
        pdf.set_xy(M+30, 3)
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(*MUTED)
        pdf.cell(0, 8, _ascii("  Detection Log"))
        y3 = 20

        y3 = section_head(y3, f"All Detections ({len(detections)} total  |  conf >= {conf_threshold:.0%})")

        cols   = ["#", "Confidence", "Box (x1,y1,x2,y2)", "W", "H", "Type"]
        col_ws = [10, 25, 65, 16, 16, 30]

        # Table header
        card_rect(M, y3, W-2*M, 7, CARD)
        x = M
        for col, cw in zip(cols, col_ws):
            label(x+1.5, y3+1.5, col, size=6.5, bold=True)
            x += cw
        y3 += 8

        from utils.inflammation import _classify_lesion, _normalise_ri, _redness_index, _sample_pixels
        import numpy as np_inner

        for i, det in enumerate(detections):
            row_bg = SURFACE if i % 2 == 0 else BG
            card_rect(M, y3, W-2*M, 6.5, row_bg)
            # Estimate lesion type from area
            area   = det["width"] * det["height"]
            ltype  = "Nodule" if area > 4000 else "Cystic" if area > 2000 else "Pustule" if area > 500 else "Papule"

            row_vals = [
                str(i+1),
                f"{det['confidence']:.3f}",
                f"({det['box'][0]},{det['box'][1]},{det['box'][2]},{det['box'][3]})",
                str(det["width"]),
                str(det["height"]),
                ltype,
            ]
            x = M
            for val, cw in zip(row_vals, col_ws):
                pdf.set_xy(x+1.5, y3+1)
                pdf.set_font("Helvetica", "", 6.5)
                pdf.set_text_color(*TEXT)
                pdf.cell(cw-2, 5, val)
                x += cw
            y3 += 6.5
            if y3 > H - 18:
                pdf.add_page()
                bg()
                y3 = 14

    # ── Footer on every page ──────────────────────────────────────────────────
    for pg in range(1, pdf.page + 1):
        pdf.page = pg
        pdf.set_xy(M, H - 10)
        pdf.set_font("Helvetica", "", 6)
        pdf.set_text_color(*MUTED)
        pdf.cell(0, 4,
            "AcneScope  -  For educational and research use only  -  Not a medical diagnostic tool",
            align="C")
        pdf.set_xy(W - M - 20, H - 10)
        pdf.cell(20, 4, f"Page {pg}", align="R")

    pdf_bytes = bytes(pdf.output())
    tmp_dir.cleanup()
    return pdf_bytes
