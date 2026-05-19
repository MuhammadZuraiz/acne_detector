"""
utils/tracker.py
─────────────────
Persists scan results to a local JSON file (scan_history.json).
Each record stores the key metrics from one analysis session.
Provides helpers to load history, save a new record, and compute deltas.
"""

import json
import os
from datetime import datetime
from dataclasses import dataclass, field, asdict


HISTORY_FILE = "scan_history.json"
MAX_RECORDS  = 50     # keep last 50 scans


@dataclass
class ScanRecord:
    timestamp:      str
    label:          str          # user-supplied name (optional)
    lesion_count:   int
    severity:       str
    inflammation:   float        # 0–1
    flare_score:    float        # 0–1
    pattern:        str
    fitzpatrick:    int
    avg_confidence: float
    dominant_type:  str
    acne_stage:     str


def _load_raw() -> list:
    if not os.path.exists(HISTORY_FILE):
        return []
    try:
        with open(HISTORY_FILE, "r") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except (json.JSONDecodeError, IOError):
        return []


def load_history() -> list[ScanRecord]:
    """Return list of ScanRecord (most recent last)."""
    raw = _load_raw()
    records = []
    for r in raw:
        try:
            records.append(ScanRecord(**r))
        except TypeError:
            pass   # skip malformed records
    return records


def save_record(record: ScanRecord) -> None:
    """Append a new record and trim to MAX_RECORDS."""
    raw = _load_raw()
    raw.append(asdict(record))
    raw = raw[-MAX_RECORDS:]   # keep only the most recent
    try:
        with open(HISTORY_FILE, "w") as f:
            json.dump(raw, f, indent=2)
    except IOError:
        pass   # non-fatal if we can't write


def clear_history() -> None:
    if os.path.exists(HISTORY_FILE):
        os.remove(HISTORY_FILE)


def build_record(
    label: str,
    severity_info: dict,
    inflam,
    progression,
    skin_tone,
    detections: list,
) -> ScanRecord:
    """Convenience constructor — pulls the right fields from each result object."""
    confs = [d["confidence"] for d in detections] if detections else [0.0]
    return ScanRecord(
        timestamp      = datetime.now().strftime("%Y-%m-%d %H:%M"),
        label          = label or "Unnamed",
        lesion_count   = severity_info["count"],
        severity       = severity_info["severity"],
        inflammation   = round(inflam.overall_score, 3),
        flare_score    = round(progression.flare_score, 3),
        pattern        = progression.pattern,
        fitzpatrick    = skin_tone.fitzpatrick,
        avg_confidence = round(sum(confs) / len(confs), 3),
        dominant_type  = inflam.dominant_type,
        acne_stage     = inflam.acne_stage,
    )


def compute_delta(history: list[ScanRecord], current: ScanRecord) -> dict | None:
    """
    Compare current scan to the most recent previous one.
    Returns a dict with delta values, or None if no previous scan.
    """
    if len(history) < 1:
        return None
    prev = history[-1]
    return {
        "lesion_delta":    current.lesion_count   - prev.lesion_count,
        "inflam_delta":    current.inflammation   - prev.inflammation,
        "flare_delta":     current.flare_score    - prev.flare_score,
        "prev_severity":   prev.severity,
        "prev_timestamp":  prev.timestamp,
        "improved":        current.lesion_count   < prev.lesion_count,
    }
