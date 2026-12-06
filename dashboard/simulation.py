"""Toy model of a sweeping ultrasonic radar.

The model does three simple things:

1. Move an aim command from one end of an arc to the other.
2. If a demo target sits inside the beam and inside the maximum range,
   return that target's scene distance plus random noise.
3. Count the return as a detection when the noisy distance is at or
   below the threshold.

Servo lag, serial delay, temperature, and real sensor error are not modeled.
Nothing in this file is a laboratory result.
"""

from __future__ import annotations

import random

import pandas as pd

from dashboard.constants import (
    DEMO_TARGETS,
    ILLUSTRATION_BEAM_HALF_WIDTH_DEG,
    ILLUSTRATION_RANGE_CM,
    ILLUSTRATION_STEP_DEG,
    MAX_DETECTIONS,
    MAX_RECENT_SAMPLES,
    SAMPLE_PERIOD_S,
    SEED,
)


def new_state() -> dict:
    """Start a simulator clock at the left side of the arc."""
    return {
        "angle_deg": 0.0,
        "direction": 1,
        "t_s": 0.0,
        "sweep_index": 0,
        "sweep_start_t": 0.0,
        "current_sweep": [],
        "last_sweep_rows": [],
        "recent_samples": [],
        "detections": [],
        "latched_targets": set(),
        "last_sweep_duration_s": None,
        "last_sweep_samples": None,
        "last_sweep_detections": None,
        "last_distance_cm": None,
        "last_echo": False,
    }


def ordered_bounds(params: dict) -> tuple[float, float]:
    """Keep at least 10° between the two stops."""
    lo = float(params["angle_min"])
    hi = float(params["angle_max"])
    if hi < lo + 10.0:
        hi = lo + 10.0
    hi = min(180.0, hi)
    lo = max(0.0, min(lo, hi - 10.0))
    return lo, hi


def measure_at(angle_deg: float, params: dict, rng: random.Random) -> dict:
    """Return the nearest demo target inside the beam, if there is one."""
    in_beam = []
    half = float(params["beam_half_width_deg"])
    max_range = float(params["range_max_cm"])
    for target in DEMO_TARGETS:
        angle_error = abs(float(target["angle_deg"]) - angle_deg)
        distance = float(target["distance_cm"])
        if angle_error <= half and distance <= max_range:
            in_beam.append(target)

    if not in_beam:
        return {
            "echo": False,
            "distance_cm": None,
            "detected": False,
            "demo_target": "",
        }

    nearest = min(in_beam, key=lambda target: float(target["distance_cm"]))
    noise = rng.gauss(0.0, float(params["noise_cm"]))
    distance = max(0.0, float(nearest["distance_cm"]) + noise)
    return {
        "echo": True,
        "distance_cm": round(distance, 2),
        "detected": distance <= float(params["threshold_cm"]),
        "demo_target": nearest["name"],
    }


def _trim(items: list, limit: int) -> None:
    extra = len(items) - limit
    if extra > 0:
        del items[:extra]


def _close_sweep(state: dict) -> None:
    state["last_sweep_duration_s"] = round(state["t_s"] - state["sweep_start_t"], 2)
    state["last_sweep_samples"] = len(state["current_sweep"])
    state["last_sweep_detections"] = len(state["latched_targets"])
    state["last_sweep_rows"] = list(state["current_sweep"])
    state["sweep_index"] += 1
    state["current_sweep"] = []
    state["latched_targets"] = set()
    state["sweep_start_t"] = state["t_s"]


def step_simulator(state: dict, params: dict, dt: float, rng: random.Random) -> None:
    """Advance the aim command by dt seconds and take one sample."""
    lo, hi = ordered_bounds(params)
    if state["angle_deg"] > hi:
        state["angle_deg"] = hi
        state["direction"] = -1
    elif state["angle_deg"] < lo:
        state["angle_deg"] = lo
        state["direction"] = 1

    proposed = state["angle_deg"] + float(params["speed_deg_s"]) * dt * state["direction"]
    crossed_end = False
    if proposed >= hi and state["direction"] == 1:
        proposed = hi
        state["direction"] = -1
        crossed_end = True
    elif proposed <= lo and state["direction"] == -1:
        proposed = lo
        state["direction"] = 1
        crossed_end = True

    state["angle_deg"] = round(proposed, 3)
    state["t_s"] = round(state["t_s"] + dt, 3)

    reading = measure_at(state["angle_deg"], params, rng)
    state["last_echo"] = reading["echo"]
    state["last_distance_cm"] = reading["distance_cm"]

    row = {
        "t_s": state["t_s"],
        "angle_deg": round(state["angle_deg"], 2),
        "distance_cm": reading["distance_cm"],
        "echo": reading["echo"],
        "detected": reading["detected"],
        "demo_target": reading["demo_target"],
        "data_source": "simulated",
        "sweep_number": state["sweep_index"] + 1,
    }
    state["current_sweep"].append(row)
    state["recent_samples"].append(row)
    _trim(state["recent_samples"], MAX_RECENT_SAMPLES)

    target_name = reading["demo_target"]
    if reading["detected"] and target_name and target_name not in state["latched_targets"]:
        # One log row per target per pass, so a wide beam does not flood the table.
        state["latched_targets"].add(target_name)
        state["detections"].append(
            {
                "simulator_time_s": state["t_s"],
                "sweep_number": row["sweep_number"],
                "angle_deg": row["angle_deg"],
                "distance_cm": reading["distance_cm"],
                "demo_target": target_name,
                "data_source": "simulated",
            }
        )
        _trim(state["detections"], MAX_DETECTIONS)

    if crossed_end:
        _close_sweep(state)


def advance_seconds(state: dict, params: dict, dt: float, rng: random.Random) -> None:
    """Step in small slices so a fast sweep cannot jump over a target."""
    remaining = dt
    while remaining > 1e-9:
        chunk = min(SAMPLE_PERIOD_S, remaining)
        step_simulator(state, params, chunk, rng)
        remaining -= chunk


def samples_frame(rows: list[dict]) -> pd.DataFrame:
    columns = [
        "t_s",
        "angle_deg",
        "distance_cm",
        "echo",
        "detected",
        "demo_target",
        "data_source",
        "sweep_number",
    ]
    if not rows:
        return pd.DataFrame(columns=columns)
    return pd.DataFrame(rows)


def detection_frame(state: dict) -> pd.DataFrame:
    columns = [
        "simulator_time_s",
        "sweep_number",
        "angle_deg",
        "distance_cm",
        "demo_target",
        "data_source",
    ]
    if not state["detections"]:
        return pd.DataFrame(columns=columns)
    frame = pd.DataFrame(state["detections"])
    return frame.loc[:, columns].iloc[::-1].reset_index(drop=True)


def detection_csv_bytes(state: dict) -> bytes:
    frame = detection_frame(state).iloc[::-1].reset_index(drop=True)
    if frame.empty:
        frame = pd.DataFrame(
            columns=[
                "simulator_time_s",
                "sweep_number",
                "angle_deg",
                "distance_cm",
                "demo_target",
                "data_source",
                "note",
            ]
        )
    else:
        frame["note"] = "Simulated demo. Not a laboratory measurement."
    return frame.to_csv(index=False).encode("utf-8")


def blank_lab_sheet_bytes() -> bytes:
    columns = [
        "trial",
        "set_distance_cm",
        "set_angle_deg",
        "sweep_speed_setting",
        "measured_distance_cm",
        "detected_yes_no",
        "notes",
    ]
    return pd.DataFrame(columns=columns).to_csv(index=False).encode("utf-8")


def run_seeded_sweep(params: dict, seed: int = SEED, step_deg: float = ILLUSTRATION_STEP_DEG) -> pd.DataFrame:
    """One deterministic pass from 0° to 180°. Independent of the live clock."""
    rng = random.Random(seed)
    rows = []
    angle = 0.0
    while angle <= 180.0 + 1e-9:
        reading = measure_at(min(angle, 180.0), params, rng)
        rows.append(
            {
                "angle_deg": round(min(angle, 180.0), 2),
                "distance_cm": reading["distance_cm"],
                "echo": reading["echo"],
                "detected": reading["detected"],
                "demo_target": reading["demo_target"],
                "data_source": "simulated",
            }
        )
        angle += step_deg
    return pd.DataFrame(rows)


def unique_detection_count(frame: pd.DataFrame) -> int:
    if frame.empty:
        return 0
    hits = frame.loc[frame["detected"], "demo_target"]
    hits = hits[hits.astype(str).str.len() > 0]
    return int(hits.nunique())


def threshold_response(noise_cm: float, seed: int = SEED) -> pd.DataFrame:
    """How many of the three scene targets the model counts as the cutoff rises.

    Each threshold reuses the same noise seed. This is one realization of the
    demo model, not an average of lab trials.
    """
    rows = []
    for threshold in range(20, 201, 5):
        params = {
            "beam_half_width_deg": ILLUSTRATION_BEAM_HALF_WIDTH_DEG,
            "range_max_cm": ILLUSTRATION_RANGE_CM,
            "threshold_cm": float(threshold),
            "noise_cm": float(noise_cm),
        }
        frame = run_seeded_sweep(params, seed=seed)
        rows.append(
            {
                "threshold_cm": threshold,
                "demo_targets_counted": unique_detection_count(frame),
                "data_source": "simulated",
            }
        )
    return pd.DataFrame(rows)


def illustration_params(threshold_cm: float, noise_cm: float) -> dict:
    return {
        "beam_half_width_deg": ILLUSTRATION_BEAM_HALF_WIDTH_DEG,
        "range_max_cm": ILLUSTRATION_RANGE_CM,
        "threshold_cm": float(threshold_cm),
        "noise_cm": float(noise_cm),
    }


if __name__ == "__main__":
    from dashboard.constants import DEFAULT_PARAMS

    params = dict(DEFAULT_PARAMS)
    frame = run_seeded_sweep(params, seed=SEED)
    echoes = frame.loc[frame["echo"], "demo_target"].nunique()
    counted = unique_detection_count(frame)
    print("Demo model self-check (not a lab result)")
    print(f"Seed {SEED}")
    print(f"Scene targets with an echo: {echoes}")
    print(f"Scene targets counted at the default threshold: {counted}")

    state = new_state()
    rng = random.Random(SEED)
    guard = 0
    while state["last_sweep_detections"] is None and guard < 5000:
        step_simulator(state, params, SAMPLE_PERIOD_S, rng)
        guard += 1
    print(f"Detections latched on the first live pass: {state['last_sweep_detections']}")
    if echoes != 3 or counted != 2 or state["last_sweep_detections"] != 2:
        raise SystemExit("Self-check failed.")
    print("Self-check passed.")
