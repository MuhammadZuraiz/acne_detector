"""
utils/multiangle.py
────────────────────
Fuses acne detections from 2-3 photos of the same face taken at different
angles. Fixes the double-counting problem by using zone-max aggregation
instead of summation.

Key insight:
  If 3 forehead lesions are visible from the front AND 2 from a side angle,
  the real count is max(3, 2) = 3, NOT 3+2 = 5.
  The same physical lesions are visible from both angles — they should not
  be summed. Only zones that are EXCLUSIVE to one angle contribute additively.

Fusion strategy:
  1. Run inference independently on each photo.
  2. Correct zone labels for camera angle (left-profile camera sees the
     person's left cheek on the near side, not their "right cheek").
  3. Per zone: take the MAXIMUM lesion count seen from any single angle.
     This is the deduplication step — it prevents double-counting.
  4. Exception: if a zone appears in ONLY one angle (e.g. the far cheek is
     only visible in one photo), that count is taken directly.
  5. Aggregate fused zone counts for total + severity.

Academic outputs:
  - Per-angle zone table showing raw counts before fusion
  - Zone-by-zone comparison matrix
  - Deduplication log explaining each decision
  - Which zones gained new information from additional angles
"""

from dataclasses import dataclass, field
import numpy as np


ANGLE_LABELS = ["Front", "Left Side", "Right Side"]

ANGLE_ZONE_CORRECTIONS = {
    "Front":      {},
    "Left Side":  {
        "Right Cheek": "Left Cheek",
        "Left Cheek":  "Left Cheek",
    },
    "Right Side": {
        "Left Cheek":  "Right Cheek",
        "Right Cheek": "Right Cheek",
    },
}

ALL_ZONES = ["Forehead", "T-Zone / Nose", "Left Cheek", "Right Cheek", "Chin / Jaw"]


@dataclass
class AngleResult:
    angle:        str
    lesion_count: int
    zones:        dict
    severity:     str
    avg_conf:     float
    avg_inflam:   float


@dataclass
class ZoneFusionDetail:
    zone:           str
    counts_by_angle: dict        # {angle: count}
    fused_count:    int
    method:         str          # "max" | "single_angle" | "additive"
    rationale:      str


@dataclass
class FusionResult:
    total_lesions:    int
    fused_zones:      dict
    severity:         str
    avg_confidence:   float
    avg_inflammation: float
    angle_results:    list
    zone_details:     list       # list[ZoneFusionDetail] — academic breakdown
    new_zones_found:  list       # zones only visible from additional angles
    coverage:         str
    summary:          str


def _correct_zone(zone: str, angle: str) -> str:
    return ANGLE_ZONE_CORRECTIONS.get(angle, {}).get(zone, zone)


def _count_to_severity(n: int) -> str:
    if n == 0:   return "Clear"
    if n <= 5:   return "Mild"
    if n <= 20:  return "Moderate"
    return "Severe"


def _get_zone_counts(detections: list, angle: str, img_w=640, img_h=640) -> dict:
    """Return corrected zone counts for one angle's detections."""
    counts = {z: 0 for z in ALL_ZONES}
    for det in detections:
        cx_n = det.get("cx", img_w // 2) / img_w
        cy_n = det.get("cy", img_h // 2) / img_h
        if cy_n < 0.30:
            raw_z = "Forehead"
        elif cy_n < 0.55:
            raw_z = "T-Zone / Nose"
        elif cy_n < 0.75:
            raw_z = "Left Cheek" if cx_n < 0.5 else "Right Cheek"
        else:
            raw_z = "Chin / Jaw"
        corrected = _correct_zone(raw_z, angle)
        counts[corrected] = counts.get(corrected, 0) + 1
    return counts


def fuse_angles(angle_data: list) -> FusionResult:
    """
    Parameters
    ----------
    angle_data : list of (angle_label, detections, severity_info, inflam_result, img_w, img_h)
    """
    angle_results  = []
    zone_counts_by_angle = {}   # {angle: {zone: count}}

    for item in angle_data:
        angle_label, detections, severity_info, inflam, img_w, img_h = item

        zone_counts = _get_zone_counts(detections, angle_label, img_w, img_h)
        zone_counts_by_angle[angle_label] = zone_counts

        confs   = [d["confidence"] for d in detections] if detections else [0.0]
        inflam_scores = [l.inflammation for l in inflam.lesions] if (inflam and inflam.lesions) else [0.0]

        angle_results.append(AngleResult(
            angle        = angle_label,
            lesion_count = len(detections),
            zones        = {z: c for z, c in zone_counts.items() if c > 0},
            severity     = severity_info.get("severity", "Unknown"),
            avg_conf     = float(np.mean(confs)),
            avg_inflam   = float(np.mean(inflam_scores)),
        ))

    # ── Zone-max fusion with academic detail ──────────────────────────────────
    fused_zones  = {}
    zone_details = []
    new_zones    = []
    angles_used  = list(zone_counts_by_angle.keys())
    first_angle  = angles_used[0] if angles_used else None

    for zone in ALL_ZONES:
        counts_by_angle = {a: zone_counts_by_angle[a].get(zone, 0) for a in angles_used}
        nonzero_angles  = {a: c for a, c in counts_by_angle.items() if c > 0}

        if not nonzero_angles:
            continue

        if len(nonzero_angles) == 1:
            only_angle = list(nonzero_angles.keys())[0]
            fused = list(nonzero_angles.values())[0]
            if only_angle != first_angle:
                method    = "single_angle"
                rationale = f"Only visible from {only_angle} — counted directly as new coverage."
                new_zones.append(zone)
            else:
                method    = "single_angle"
                rationale = f"Only detected from {only_angle}."
        else:
            # Multiple angles see this zone — take MAX to avoid double-counting
            fused  = max(nonzero_angles.values())
            best_a = max(nonzero_angles, key=nonzero_angles.get)
            method = "max"
            rationale = (
                f"Visible from {len(nonzero_angles)} angles "
                f"({', '.join([f'{a}:{c}' for a,c in counts_by_angle.items()])}).  "
                f"Max({list(nonzero_angles.values())}) = {fused} taken from {best_a} "
                f"to avoid double-counting the same physical lesions."
            )

        fused_zones[zone] = fused
        zone_details.append(ZoneFusionDetail(
            zone             = zone,
            counts_by_angle  = counts_by_angle,
            fused_count      = fused,
            method           = method,
            rationale        = rationale,
        ))

    total    = sum(fused_zones.values())
    severity = _count_to_severity(total)
    all_confs   = [ar.avg_conf   for ar in angle_results]
    all_inflams = [ar.avg_inflam for ar in angle_results]
    coverage    = "Full (3 angles)" if len(angle_results) >= 3 else f"Partial ({len(angle_results)} angles)"

    zone_parts = [f"{c} in {z}" for z,c in sorted(fused_zones.items(), key=lambda x:-x[1]) if c>0]
    summary = (
        f"{total} lesions fused across {len(angle_results)} angles "
        f"({', '.join(angles_used)}). Severity: {severity}. "
        + (f"Distribution: {'; '.join(zone_parts[:3])}." if zone_parts else "")
    )

    return FusionResult(
        total_lesions    = total,
        fused_zones      = {z: c for z,c in fused_zones.items() if c > 0},
        severity         = severity,
        avg_confidence   = round(float(np.mean(all_confs)), 3),
        avg_inflammation = round(float(np.mean(all_inflams)), 3),
        angle_results    = angle_results,
        zone_details     = zone_details,
        new_zones_found  = new_zones,
        coverage         = coverage,
        summary          = summary,
    )
