"""Helpers shared by several pages."""
from __future__ import annotations

import numpy as np

from core.config import DANGER_THRESHOLD_CM
from core.data_processing import compute_stats


def sensor_status(cur) -> tuple[str, str]:
    if cur is None:
        return "No data", "off"
    return {"DANGER": ("Echo OK", ""), "DETECTED": ("Echo OK", ""), "OUT OF RANGE": ("Echo beyond range", "warn"),
            "UNKNOWN": ("No echo / invalid", "warn")}[cur["classification"]]


def status_items(d) -> list[tuple]:
    """The nine system-status cards (label, value, hint, tone)."""
    cur = d.current
    s = compute_stats(d.view)
    if d.is_live:
        m = d.mgr
        conn = (m.status.title(), f"{m.port} @ {m.baud} baud" if m.connected else (m.last_error[:60] if m.last_error else "not connected"),
                "" if m.connected else "warn")
    else:
        conn = ("Not required", "replaying the recorded workbook", "off")
    sens, sens_tone = sensor_status(cur)
    if cur is None:
        angle, dist, det, det_tone = "—", "—", "—", "off"
    else:
        angle = f"{cur['angle_deg']:.0f}°" if np.isfinite(cur["angle_deg"]) else "—"
        dist = f"{cur['distance_cm']:.2f} cm" if np.isfinite(cur["distance_cm"]) else "No echo"
        det = cur["classification"].title()
        det_tone = {"DANGER": "danger", "DETECTED": "gold", "OUT OF RANGE": "warn", "UNKNOWN": "off"}[cur["classification"]]
    total_hint = f"of {d.n} recorded" if not d.is_live else "received this session"
    return [
        ("Operating mode", "LIVE" if d.is_live else "DEMO", "Arduino USB serial" if d.is_live else "recorded experiment replay", "gold"),
        ("Arduino connection", conn[0], conn[1], conn[2]),
        ("Sensor status", sens, "HC-SR04 echo", sens_tone),
        ("Current scan angle", angle, "commanded, not measured", ""),
        ("Current distance", dist, "HC-SR04", ""),
        ("Detection status", det, f"danger ≤ {DANGER_THRESHOLD_CM:g} cm", det_tone),
        ("Total records", s["total"], total_hint, ""),
        ("Valid readings", s["valid"], f"{s['valid_pct']:.0f}% within {d.max_range:g} cm" if s["total"] else "—", ""),
        ("Danger detections", s["danger"], f"≤ {DANGER_THRESHOLD_CM:g} cm", "danger" if s["danger"] else ""),
    ]
