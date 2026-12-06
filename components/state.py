"""state.py - session state, DEMO playback clock, LIVE serial manager and the Dataset used by every page."""
from __future__ import annotations

import io
import os
import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import streamlit as st

from core.config import (BAUD_OPTIONS, COURSE_B, COURSE_KA, COURSE_KD, COURSE_KI, COURSE_KP, COURSE_M, DANGER_THRESHOLD_CM,
                         DEFAULT_BAUD, DEFAULT_MAX_RANGE_CM, RANGE_OPTIONS_CM)
from core.data_processing import build_records, classify_records, find_workbook, load_workbook_data
from core.serial_reader import SerialManager, list_ports

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEMO_LABEL, LIVE_LABEL = "DEMO MODE", "LIVE MODE"
SPEEDS = {"0.5×": 0.5, "1×": 1.0, "2×": 2.0, "5×": 5.0, "10×": 10.0}

DEFAULTS = {
    "mode_choice": DEMO_LABEL, "max_range": int(DEFAULT_MAX_RANGE_CM),
    "demo_clock": None, "demo_playing": False, "demo_speed_label": "1×", "demo_loop": False, "demo_last_tick": time.perf_counter(),
    "show_history": True, "show_oor": False, "hist_clear_id": 0,
    "cfg_ctrl": "P", "cfg_kp": COURSE_KP, "cfg_ki": COURSE_KI, "cfg_kd": COURSE_KD,
    "cfg_m": COURSE_M, "cfg_b": COURSE_B, "cfg_ka": COURSE_KA, "cfg_rise": "0-100 % (course)", "cfg_tol": 2,
    "cmp_sel": ["P", "PI", "PD", "PID"], "uploaded_wb": None,
}
# widget-backed keys that must survive a page change (Streamlit drops state of widgets that are not drawn)
PERSIST = ["mode_choice", "max_range", "cfg_ctrl", "cfg_kp", "cfg_ki", "cfg_kd", "cfg_m", "cfg_b", "cfg_ka", "cfg_rise",
           "cfg_tol", "rl_kp", "cmp_sel", "show_history", "show_oor", "demo_speed_label", "demo_loop"]


def init_state() -> None:
    for k, v in DEFAULTS.items():
        st.session_state.setdefault(k, v)
    for k in PERSIST:
        if k in st.session_state:
            st.session_state[k] = st.session_state[k]


@st.cache_resource
def get_serial_manager() -> SerialManager:
    """ONE manager per Streamlit server: reruns can never open a second connection."""
    return SerialManager()


# --------------------------------------------------------------------------- #
# DEMO data (the recorded workbook - read only)                                #
# --------------------------------------------------------------------------- #
def _source():
    path = find_workbook(BASE_DIR)
    blob = st.session_state.get("uploaded_wb")
    if path:
        return path, os.path.getmtime(path), None
    if blob:
        return None, 0.0, blob
    return None, 0.0, None


@st.cache_data(show_spinner=False)
def _load_wb(path, mtime, blob):
    return load_workbook_data(io.BytesIO(blob) if blob else path)


@st.cache_data(show_spinner=False)
def _classified(path, mtime, blob, max_range):
    wb = _load_wb(path, mtime, blob)
    return classify_records(build_records(wb["raw"], DEMO_LABEL), float(max_range))


def workbook():
    path, mtime, blob = _source()
    if path is None and blob is None:
        return None
    try:
        return _load_wb(path, mtime, blob)
    except Exception as exc:  # noqa: BLE001
        st.session_state["wb_error"] = str(exc)
        return None


# --------------------------------------------------------------------------- #
# Playback clock                                                               #
# --------------------------------------------------------------------------- #
def _times(full: pd.DataFrame) -> np.ndarray:
    return full["timestamp_s"].to_numpy(float)


def playback_index(full: pd.DataFrame) -> int:
    if full.empty:
        return 0
    clock = st.session_state.demo_clock
    t = _times(full)
    if clock is None:
        st.session_state.demo_clock = float(t[0]) - 1e-6
        clock = st.session_state.demo_clock
    return int(np.searchsorted(t, clock, side="right"))


def advance_playback(full: pd.DataFrame) -> bool:
    """Move the recorded-time clock with the wall clock. Returns True if playback just finished."""
    now = time.perf_counter()
    last = st.session_state.demo_last_tick
    st.session_state.demo_last_tick = now
    if full.empty or not st.session_state.demo_playing:
        return False
    t = _times(full)
    clock = st.session_state.demo_clock if st.session_state.demo_clock is not None else float(t[0]) - 1e-6
    clock += min(0.6, max(0.0, now - last)) * SPEEDS.get(st.session_state.demo_speed_label, 1.0)
    if clock >= t[-1]:
        if st.session_state.demo_loop:
            clock = float(t[0]) - 1e-6
        else:
            clock = float(t[-1])
            st.session_state.demo_playing = False
            st.session_state.demo_clock = clock
            return True
    st.session_state.demo_clock = clock
    return False


def cb_toggle_play(full_times: tuple) -> None:
    ss = st.session_state
    ss.demo_last_tick = time.perf_counter()
    if not ss.demo_playing and ss.demo_clock is not None and full_times and ss.demo_clock >= full_times[-1]:
        ss.demo_clock = full_times[0] - 1e-6              # play pressed at the end -> start again
    ss.demo_playing = not ss.demo_playing


def cb_restart(full_times: tuple) -> None:
    ss = st.session_state
    ss.demo_clock = (full_times[0] - 1e-6) if full_times else None
    ss.demo_last_tick = time.perf_counter()
    ss.demo_playing = True
    ss.hist_clear_id = 0


def cb_slider(full_times: tuple) -> None:
    ss = st.session_state
    pos = int(ss.get("demo_slider", 0))
    if not full_times:
        return
    ss.demo_clock = (full_times[pos - 1] if pos > 0 else full_times[0] - 1e-6)
    ss.demo_last_tick = time.perf_counter()


def cb_clear_history() -> None:
    """Hide everything plotted so far (raw data is untouched). Uses the id of the last record shown."""
    st.session_state.hist_clear_id = int(st.session_state.get("_last_view_id", 0))


# --------------------------------------------------------------------------- #
# Dataset                                                                      #
# --------------------------------------------------------------------------- #
@dataclass
class Dataset:
    is_live: bool
    mode_label: str
    max_range: float
    full: pd.DataFrame                    # every record of the session / experiment (RAW, classified)
    view: pd.DataFrame                    # records revealed so far (DEMO playback) or all received (LIVE)
    idx: int
    n: int
    wb: dict | None
    mgr: SerialManager | None = None
    notes: list = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return self.full.empty

    @property
    def current(self):
        return self.view.iloc[-1] if len(self.view) else None


def get_dataset() -> Dataset:
    ss = st.session_state
    R = float(ss.max_range)
    live = ss.mode_choice == LIVE_LABEL
    wb = workbook()
    if live:
        mgr = get_serial_manager()
        mgr.drain()
        full = classify_records(build_records(mgr.snapshot(), LIVE_LABEL), R)
        return Dataset(True, LIVE_LABEL, R, full, full, len(full), len(full), wb, mgr)
    path, mtime, blob = _source()
    if path is None and blob is None:
        return Dataset(False, DEMO_LABEL, R, classify_records(build_records(pd.DataFrame(columns=["Time_s", "Angle_deg", "Distance_cm", "Danger"]), DEMO_LABEL), R),
                       pd.DataFrame(), 0, 0, None)
    full = _classified(path, mtime, blob, R)
    idx = playback_index(full)
    return Dataset(False, DEMO_LABEL, R, full, full.iloc[:idx], idx, len(full), wb)


def refresh_dataset(ds: Dataset) -> Dataset:
    """Re-read after the playback clock / serial queue moved (used inside the live fragments)."""
    return get_dataset()


def system_status(ds: Dataset) -> tuple[str, str]:
    """(text, pill kind) for the header."""
    cur = ds.current
    if ds.is_live:
        m = ds.mgr
        if m.status == "LOST":
            return "LINK LOST", "warn"
        if m.status == "ERROR":
            return "ERROR", "warn"
        if not m.connected:
            return "OFFLINE", "off"
        if cur is None:
            return "WAITING FOR DATA", "warn"
        recent = m.last_rx is not None and (time.time() - m.last_rx) < 6
        if cur["classification"] == "DANGER" and recent:
            return "DANGER", "live"
        return ("ONLINE", "ok") if recent else ("IDLE", "warn")
    if ds.empty:
        return "NO WORKBOOK", "warn"
    if cur is not None and cur["classification"] == "DANGER":
        return "DANGER (REPLAY)", "live"
    if st.session_state.demo_playing:
        return "REPLAYING", "ok"
    return ("PAUSED" if ds.idx > 0 else "READY"), "ok" if ds.idx else "off"


# --------------------------------------------------------------------------- #
# Sidebar (mode selector, global settings, serial connection)                  #
# --------------------------------------------------------------------------- #
def render_connection_panel() -> None:
    mgr = get_serial_manager()
    ss = st.session_state
    ports = list_ports()
    refresh = st.button("↻ Refresh ports", key="refresh_ports")
    if "live_ports" not in ss or refresh:
        ss.live_ports = ports
    ports = ss.live_ports or ports
    options = ports + ["— enter manually —"] if ports else ["— enter manually —"]
    choice = st.selectbox("Serial port", options, key="live_port_choice",
                          help="Detected USB serial ports. On macOS the Arduino usually appears as /dev/cu.usbmodemXXXX.")
    manual = st.text_input("Port path", value="", placeholder="/dev/cu.usbmodem1301", key="live_port_manual") if choice.startswith("—") else ""
    port = manual.strip() if choice.startswith("—") else choice
    baud = st.selectbox("Baud rate", BAUD_OPTIONS, index=BAUD_OPTIONS.index(DEFAULT_BAUD), key="live_baud",
                        help="Must match Serial.begin() in the sketch. The documented firmware uses 9600.")
    c1, c2 = st.columns(2)
    if c1.button("Connect", key="btn_connect", disabled=mgr.connected or not port):
        ok, msg = mgr.connect(port, int(baud))
        (st.success if ok else st.error)(msg)
    if c2.button("Disconnect", key="btn_disconnect", disabled=not mgr.connected):
        mgr.disconnect()
    if mgr.status in ("LOST", "ERROR") and port and st.button("Reconnect", key="btn_reconnect"):
        ok, msg = mgr.connect(port, int(baud))
        (st.success if ok else st.error)(msg)
    kind = {"CONNECTED": "ok", "DISCONNECTED": "off", "LOST": "warn", "ERROR": "warn"}[mgr.status]
    st.markdown(f'<span class="pill {kind}">{mgr.status}</span>' + (f' <span class="muted">{mgr.port}</span>' if mgr.port and mgr.connected else ""),
                unsafe_allow_html=True)
    if mgr.last_error:
        st.error(mgr.last_error)
    st.caption("Close the Arduino IDE Serial Monitor first — only one program can use the port.")
    if st.button("Clear session data", key="btn_clear_live"):
        mgr.clear()
        ss.hist_clear_id = 0


def render_sidebar_controls() -> None:
    ss = st.session_state
    st.markdown("**Operating mode**")
    st.radio("Operating mode", [DEMO_LABEL, LIVE_LABEL], key="mode_choice", label_visibility="collapsed",
             help="DEMO plays back the recorded experiment from the Excel workbook. LIVE reads the Arduino over USB.")
    if ss.mode_choice == DEMO_LABEL:
        st.caption("Replays the recorded open-loop experiment (Excel workbook). No values are generated.")
        if _source() == (None, 0.0, None):
            up = st.file_uploader("Workbook not found in /data — upload MEN322_Open_Loop_Test(1).xlsx", type=["xlsx"], key="wb_upload")
            if up is not None:
                ss.uploaded_wb = up.getvalue()
                st.rerun()
    else:
        render_connection_panel()
    st.divider()
    st.select_slider("Maximum radar range (cm)", options=RANGE_OPTIONS_CM, key="max_range",
                     help="Readings above this are classified OUT OF RANGE and are not plotted as detections.")
    st.caption(f"Danger threshold: ≤ {DANGER_THRESHOLD_CM:g} cm (fixed by the project)")
