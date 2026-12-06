"""Page 1 - System Overview."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from components.branding import callout, footer, page_header, section, show_chart
from components.diagrams import hardware_diagram, sequence_html
from components.metrics import html_table, metric_cards
from components.state import advance_playback, get_dataset, system_status
from core.config import DISCLAIMER
from views.common import status_items

CONNECTIONS = pd.DataFrame([
    ("Servo signal (SG90, orange/yellow)", "D5"),
    ("HC-SR04 TRIG", "D2"),
    ("HC-SR04 ECHO", "D3"),
    ("Servo power (red wire)", "Regulated external 5 V (MB102)"),
    ("HC-SR04 VCC", "Arduino 5 V"),
    ("Common ground", "Arduino GND + MB102 GND (+ servo and sensor GND)"),
], columns=["Component", "Arduino connection"])


def render(ds) -> None:
    status, kind = system_status(ds)
    page_header("System Overview", "Architecture, wiring, measurement sequence and live system status", ds.mode_label, status, kind)

    st.markdown("**RASID** is an Arduino-based radar detection and control prototype. It performs angular scanning with a servo, "
                "measures object distance with an ultrasonic sensor, classifies each measurement, and provides a real-time monitoring interface.")
    callout(DISCLAIMER, "info")

    section("System status")
    ticking = ds.is_live or st.session_state.demo_playing

    @st.fragment(run_every=0.5 if ticking else None)
    def cards():
        if not ds.is_live:
            advance_playback(ds.full)
        metric_cards(status_items(get_dataset()))
        if not ds.is_live and ds.empty:
            callout("The recorded workbook was not found in the <code>data/</code> folder. Upload it from the sidebar.", "warn")
        if ds.is_live and not ds.mgr.connected:
            callout("LIVE MODE is selected but no Arduino is connected. Choose a port in the sidebar and press <b>Connect</b>. "
                    "No values are shown until real data arrive.", "warn")

    cards()
    if not ds.is_live:
        st.caption("Counts and cards follow the replay position (use the Live Radar page to play, pause or jump).")

    section("Hardware architecture", "As documented in the workbook 'Parts & Setup' sheet (open-loop test setup).")
    left, right = st.columns([1.55, 1])
    with left:
        show_chart(hardware_diagram(), "ov_hw")
    with right:
        st.markdown("**Documented connections**")
        html_table(CONNECTIONS)
        callout("<b>Power safety</b><br>• Connect MB102 GND to Arduino GND.<br>• Do <b>not</b> connect MB102 +5 V to Arduino +5 V while USB-powered.<br>"
                "• Never apply 9 V directly to the servo or HC-SR04.", "alert")
        callout("Only <b>one</b> servo (SG90 on D5) appears in the recorded firmware and wiring. A second response servo is not shown "
                "because it is not documented; <b>Servo 2 target is therefore displayed as unavailable</b>.", "info")
    if ds.wb is not None and len(ds.wb["parts"]):
        with st.expander("Parts & Setup (from the workbook)"):
            html_table(ds.wb["parts"].fillna(""))

    section("Measurement sequence", "One cycle of the open-loop scan firmware, repeated for every angle.")
    st.markdown(sequence_html(), unsafe_allow_html=True)

    section("Software chain")
    st.markdown("`Arduino (CSV over USB, 9600 baud)` → `core/serial_reader.py (thread + queue)` → `core/data_processing.py (RAW → VALID)` "
                "→ `radar / charts / control analysis` → `CSV and PDF report`")
    footer()
