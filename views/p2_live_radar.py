"""Page 2 - Live Radar: the RASID scope, playback / connection controls, object panel, tables, raw data."""
from __future__ import annotations

import html

import numpy as np
import pandas as pd
import streamlit as st

from components.branding import callout, footer, page_header, section, show_chart, show_df
from components.metrics import metric_cards
from components.radar import radar_figure
from components.state import (SPEEDS, advance_playback, cb_clear_history, cb_restart, cb_slider, cb_toggle_play, get_dataset,
                              system_status)
from core.config import DANGER_THRESHOLD_CM
from core.data_processing import compute_stats, processed_csv, raw_csv, valid_csv, valid_data

RECENT_COLS = {"record_id": "Record", "timestamp_s": "Time (s)", "angle_deg": "Angle (°)", "distance_original": "Distance as received",
               "classification": "Class", "scan_direction": "Pass"}


def _object_panel(d) -> None:
    cur = d.current
    if cur is None:
        st.markdown('<div class="panel"><h4>Current reading</h4><span class="muted">Waiting for data…</span></div>', unsafe_allow_html=True)
        return
    cls = cur["classification"]
    colour = {"DANGER": "#E53935", "DETECTED": "#65A982", "OUT OF RANGE": "#F0A43A", "UNKNOWN": "#89969A"}[cls]
    dist = f"{cur['distance_cm']:.2f} cm" if np.isfinite(cur["distance_cm"]) else "no echo"
    servo2 = f"{cur['servo2_target']:.0f}°" if np.isfinite(cur.get("servo2_target", np.nan)) else "Unavailable (not transmitted)"
    if cls in ("DANGER", "DETECTED"):
        note = "Plotted on the radar as an object."
    elif cls == "OUT OF RANGE":
        note = f"Beyond {d.max_range:g} cm: kept in raw data, not plotted as a detection."
    else:
        note = "Missing or invalid reading: no object created, no alert."
    st.markdown(
        f'<div class="panel" style="border-color:{colour}"><h4>Current reading</h4>'
        f'<div style="font-size:1.5rem;font-weight:800;color:{colour}">{cls}</div>'
        f'<table class="tbl"><tr><td>Angle</td><td><b>{cur["angle_deg"]:.0f}°</b></td></tr>'
        f'<tr><td>Distance</td><td><b>{html.escape(dist)}</b></td></tr>'
        f'<tr><td>Timestamp</td><td>{cur["timestamp_s"]:.2f} s</td></tr>'
        f'<tr><td>Record</td><td>#{int(cur["record_id"])} · {cur["scan_direction"]} pass</td></tr>'
        f'<tr><td>Danger class</td><td>{"YES (≤ " + format(DANGER_THRESHOLD_CM, "g") + " cm)" if cls == "DANGER" else "NO"}</td></tr>'
        f'<tr><td>Servo 2 target</td><td>{servo2}</td></tr></table>'
        f'<div class="muted" style="font-size:.8rem">{html.escape(note)}</div></div>', unsafe_allow_html=True)
    last = valid_data(d.view)
    last = last[last["record_id"] > st.session_state.hist_clear_id]
    if len(last):
        o = last.iloc[-1]
        oc = "#E53935" if o["classification"] == "DANGER" else "#65A982"
        st.markdown(f'<div class="panel"><h4>Last detected object</h4><span style="color:{oc};font-weight:800">{o["classification"]}</span> · '
                    f'{o["distance_cm"]:.2f} cm at {o["angle_deg"]:.0f}° · t = {o["timestamp_s"]:.2f} s</div>', unsafe_allow_html=True)


def render(ds) -> None:
    ss = st.session_state
    status, kind = system_status(ds)
    page_header("Live Radar", "Servo scan · HC-SR04 distance · classification · danger alerts", ds.mode_label, status, kind)

    times = tuple(ds.full["timestamp_s"].tolist()) if not ds.is_live else ()
    c = st.columns([1, 1, 1, 1, 1.25, 1.25])
    if ds.is_live:
        c[0].markdown(f'<span class="pill {"ok" if ds.mgr.connected else "warn"}">{ds.mgr.status}</span>', unsafe_allow_html=True)
        c[1].caption(f"{ds.mgr.counts['records']} records · {ds.mgr.counts['malformed']} malformed · {ds.mgr.counts['messages']} messages")
    else:
        c[0].button("⏸ Pause" if ss.demo_playing else "▶ Play", key="btn_play", on_click=cb_toggle_play, args=(times,), disabled=ds.empty)
        c[1].button("⏮ Restart", key="btn_restart", on_click=cb_restart, args=(times,), disabled=ds.empty)
        c[2].selectbox("Playback speed", list(SPEEDS), key="demo_speed_label")
        c[3].checkbox("Loop", key="demo_loop")
    c[4].toggle("Show detection history", key="show_history")
    c[5].button("Clear detection history", key="btn_clear_hist", on_click=cb_clear_history,
                help="Hides plotted detections only. The raw data table and CSV files are not changed.")
    st.toggle("Mark out-of-range echoes on the rim (orange triangles — not detections)", key="show_oor")

    if ds.is_live and not ds.mgr.connected:
        callout("Not connected. Pick the Arduino's port in the sidebar and press <b>Connect</b>. Close the Arduino IDE Serial Monitor first. "
                "The radar stays empty until real readings arrive — nothing is simulated in LIVE MODE.", "warn")
    if not ds.is_live and ds.empty:
        callout("Recorded workbook not found. Put <code>MEN322_Open_Loop_Test(1).xlsx</code> in the <code>data/</code> folder or upload it in the sidebar.", "warn")

    ticking = ds.is_live or ss.demo_playing

    @st.fragment(run_every=0.4 if ticking else None)
    def scope():
        finished = False
        if not ds.is_live:
            finished = advance_playback(ds.full)
        d = get_dataset()
        if not d.is_live and d.n:
            ss["demo_slider"] = d.idx                     # keep the slider in step with the clock
            st.slider("Playback position (records shown)", 0, d.n, key="demo_slider", on_change=cb_slider, args=(times,),
                      help="Drag to move through the recorded experiment. Pausing keeps the current radar position.")
        if d.current is not None:
            ss["_last_view_id"] = int(d.current["record_id"])
        s = compute_stats(d.view)
        left, right = st.columns([3, 1.25])
        with left:
            show_chart(radar_figure(d.view, d.max_range, DANGER_THRESHOLD_CM, ss.show_history, ss.hist_clear_id, ss.show_oor), "radar_scope")
        with right:
            if d.current is not None and d.current["classification"] == "DANGER":
                callout(f"⚠ DANGER — object at <b>{d.current['distance_cm']:.2f} cm</b>, bearing <b>{d.current['angle_deg']:.0f}°</b>", "alert")
            _object_panel(d)
        metric_cards([("Valid readings", s["valid"], f"{s['valid_pct']:.0f}% of shown" if s["total"] else "—", ""),
                      ("Danger", s["danger"], f"≤ {DANGER_THRESHOLD_CM:g} cm", "danger" if s["danger"] else ""),
                      ("Detected", s["detected"], f"{DANGER_THRESHOLD_CM:g}–{d.max_range:g} cm", ""),
                      ("Out of range", s["out_of_range"], f"> {d.max_range:g} cm (raw only)", "warn" if s["out_of_range"] else ""),
                      ("Unknown", s["unknown"], "no echo / invalid", "off"),
                      ("Invalid total", s["invalid"], "unknown + out of range", "")])
        t1, t2 = st.tabs(["Recent readings", "Detection history"])
        with t1:
            rec = d.view.tail(12).iloc[::-1][list(RECENT_COLS)].rename(columns=RECENT_COLS)
            show_df(rec.assign(**{"Distance as received": rec["Distance as received"].astype(str).replace({"None": "—", "nan": "—"})}))
        with t2:
            hist = valid_data(d.view)
            hist = hist[hist["record_id"] > ss.hist_clear_id].tail(40).iloc[::-1]
            if hist.empty:
                st.caption("No detections to show.")
            else:
                show_df(hist[["record_id", "timestamp_s", "angle_deg", "distance_cm", "classification", "scan_direction"]]
                        .rename(columns={"record_id": "Record", "timestamp_s": "Time (s)", "angle_deg": "Angle (°)", "distance_cm": "Distance (cm)",
                                         "classification": "Class", "scan_direction": "Pass"}))
        if finished:
            st.rerun()

    scope()

    section("Original readings and exports",
            "The raw table shows every record exactly as recorded/received, with its validation class. Nothing is removed or edited.")
    full = ds.full
    if full.empty:
        st.caption("No records yet.")
    else:
        with st.expander(f"Raw data table ({len(full)} records)", expanded=False):
            show_df(full[["record_id", "timestamp_s", "angle_deg", "distance_original", "danger_source", "classification", "scan_direction"]]
                    .astype({"distance_original": str}).replace({"None": "—", "nan": "—"}), height=320)
        b = st.columns(3)
        b[0].download_button("⬇ Raw data (CSV)", raw_csv(full), "rasid_raw_data.csv", "text/csv", key="dl_raw_radar")
        b[1].download_button("⬇ Valid data (CSV)", valid_csv(full), "rasid_valid_data.csv", "text/csv", key="dl_valid_radar")
        b[2].download_button("⬇ Processed data (CSV)", processed_csv(full), "rasid_processed_data.csv", "text/csv", key="dl_proc_radar")
    footer()
