"""SIMULATED sweeps. Every output of this module is simulated, never measured.

Open loop: the scanner steps through commanded angles and a simple sensor
model returns a distance. The commanded angle is not corrected by the
distance (no feedback), matching the open-loop test sketch.

Closed loop (firmware logic): reproduces the state machine of
RASID_CLOSED_LOOP.ino - scan, stop on detection (0 < d <= threshold), move
Servo 2 to the detected angle, then to round(detected + offset) - and
optionally predicts where Servo 2 really lands using the MEASURED calibration
curve (labelled as a prediction).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd


@dataclass
class SimTarget:
    angle: float
    distance: float
    width_deg: float = 10.0


@dataclass
class SweepConfig:
    angle_min: float = 0
    angle_max: float = 180
    step: float = 10
    interval_ms: float = 250        # firmware SCAN_INTERVAL_MS
    sweeps: int = 2                 # one sweep = min->max->min
    beam_half_deg: float = 15.0     # HC-SR04 ~30° cone (datasheet: <15° effectual angle)
    max_range_cm: float = 400.0
    background_cm: float | None = None   # None => no echo (-1)
    noise_sd_cm: float = 0.5
    dropout_prob: float = 0.0
    seed: int = 7
    targets: list[SimTarget] = field(default_factory=list)


def angle_schedule(cfg: SweepConfig) -> np.ndarray:
    up = np.arange(cfg.angle_min, cfg.angle_max + 1e-9, cfg.step)
    down = up[::-1][1:]
    one = np.concatenate([up, down[:-1]]) if len(up) > 1 else up
    sched = np.tile(one, cfg.sweeps)
    return np.concatenate([sched, [cfg.angle_min]])


def sensor_model(angle: float, cfg: SweepConfig, rng: np.random.Generator) -> float:
    hits = [t.distance for t in cfg.targets
            if abs(angle - t.angle) <= max(cfg.beam_half_deg, t.width_deg / 2)]
    if rng.random() < cfg.dropout_prob:
        return -1.0
    if hits:
        d = min(hits)
    elif cfg.background_cm is not None:
        d = cfg.background_cm
    else:
        return -1.0
    d = d + rng.normal(0, cfg.noise_sd_cm)
    if d <= 0 or d > cfg.max_range_cm:
        return -1.0
    return round(float(d), 2)


def simulate_open_loop(cfg: SweepConfig) -> pd.DataFrame:
    rng = np.random.default_rng(cfg.seed)
    ang = angle_schedule(cfg)
    rows = []
    for i, a in enumerate(ang):
        rows.append({"step": i + 1, "time_s": i * cfg.interval_ms / 1000.0,
                     "angle": float(a), "distance": sensor_model(a, cfg, rng)})
    df = pd.DataFrame(rows)
    df["source"] = "SIMULATED"
    return df


def simulate_closed_loop(cfg: SweepConfig, threshold_cm: float, offset_deg: float,
                         settle_ms: float = 35, correction_delay_ms: float = 1000,
                         resume_delay_ms: float = 500, max_steps: int = 200,
                         calib_fn=None):
    """Firmware state machine, time-stepped at scan events.

    Returns (scans_df, events_df). calib_fn(cmd)->predicted actual angle, from
    the measured calibration; if given, events get a 'predicted_actual' column.
    """
    rng = np.random.default_rng(cfg.seed)
    t = 0.0
    angle, direction = cfg.angle_min, 1
    scans, events = [], []
    for _ in range(max_steps):
        d = sensor_model(angle, cfg, rng)
        t += cfg.interval_ms / 1000.0
        scans.append({"record": len(scans) + 1, "time_s": round(t, 3), "angle": angle,
                      "distance": d})
        if 0 < d <= threshold_cm:
            corrected = int(np.clip(np.round(angle + offset_deg), 0, 180))
            ev = {"event_no": len(events) + 1, "scan_record": len(scans), "time_s": round(t, 3),
                  "distance_cm": d, "detected_angle": angle, "initial_servo2": angle,
                  "corrected_angle": corrected, "final_servo2": corrected}
            if calib_fn is not None:
                ev["predicted_actual"] = float(calib_fn(corrected))
                ev["predicted_error"] = angle - ev["predicted_actual"]
            events.append(ev)
            t += (correction_delay_ms + resume_delay_ms) / 1000.0
            # Firmware does not advance scanAngle after a detection.
            continue
        angle += direction * cfg.step
        if angle >= cfg.angle_max:
            angle, direction = cfg.angle_max, -1
        elif angle <= cfg.angle_min:
            angle, direction = cfg.angle_min, 1
    s = pd.DataFrame(scans)
    s["source"] = "SIMULATED"
    e = pd.DataFrame(events)
    if not e.empty:
        e["source"] = "SIMULATED"
    return s, e
