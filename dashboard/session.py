"""Streamlit session: sliders, run/pause, and the simulator clock."""

from __future__ import annotations

import random
import time

import streamlit as st

from dashboard.constants import DEFAULT_PARAMS, SAMPLE_PERIOD_S, SEED
from dashboard.simulation import advance_seconds, new_state


def init_session() -> None:
    for key, value in DEFAULT_PARAMS.items():
        if key not in st.session_state:
            st.session_state[key] = value
    if "illus_threshold_cm" not in st.session_state:
        st.session_state.illus_threshold_cm = 150.0
    if "illus_noise_cm" not in st.session_state:
        st.session_state.illus_noise_cm = 1.5
    if "running" not in st.session_state:
        st.session_state.running = True
    if "sim" not in st.session_state:
        reset_simulator()


def reset_simulator() -> None:
    st.session_state.sim = new_state()
    st.session_state.rng = random.Random(SEED)
    st.session_state.last_tick = time.perf_counter()


def current_params() -> dict:
    return {
        "speed_deg_s": float(st.session_state.speed_deg_s),
        "angle_min": float(st.session_state.angle_min),
        "angle_max": float(st.session_state.angle_max),
        "range_max_cm": float(st.session_state.range_max_cm),
        "threshold_cm": float(st.session_state.threshold_cm),
        "noise_cm": float(st.session_state.noise_cm),
        "beam_half_width_deg": float(st.session_state.beam_half_width_deg),
    }


def set_running(running: bool) -> None:
    st.session_state.running = running
    st.session_state.last_tick = time.perf_counter()


def advance_wall() -> None:
    """Move the demo clock with the wall clock while a live page is open.

    A long pause on another page does not fast-forward the sweep. dt is capped.
    """
    now = time.perf_counter()
    last = float(st.session_state.get("last_tick", now))
    st.session_state.last_tick = now
    if not st.session_state.running:
        return
    dt = min(0.5, max(0.0, now - last))
    if dt <= 0:
        return
    advance_seconds(st.session_state.sim, current_params(), dt, st.session_state.rng)


def sample_spacing_deg() -> float:
    """Angle between demo samples at the current speed setting."""
    return float(st.session_state.speed_deg_s) * SAMPLE_PERIOD_S
