"""Page 6 - Experimental Analysis (real recorded data in DEMO, real serial data in LIVE)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from components import charts as ch
from components.branding import callout, footer, page_header, section, show_chart, show_df
from components.metrics import fnum, html_table, metric_cards
from components.state import system_status
from core.config import DANGER_THRESHOLD_CM, SCAN_DELAY_MS, SCAN_STEP_DEG
from core.data_processing import (compute_stats, detections_by_angle, discrepancy_flags, distance_outliers, workbook_verification)


def render(ds) -> None:
    status, kind = system_status(ds)
    page_header("Experimental Analysis", "Open-loop scan data: quality checks, statistics and charts", ds.mode_label, status, kind)

    if ds.empty:
        callout("No experimental data yet. In DEMO MODE the workbook must be in <code>data/</code> (or uploaded in the sidebar). "
                "In LIVE MODE connect the Arduino and let it scan; analysis uses only the records actually received.", "warn")
        footer()
        return

    scope_full = True
    if not ds.is_live:
        scope_full = st.radio("Analyse", ["Complete recorded experiment", "Only the records played back so far"], horizontal=True, key="exp_scope") \
            .startswith("Complete")
    df = ds.full if scope_full else ds.view
    if df.empty:
        callout("Nothing has been played back yet. Press Play on the Live Radar page.", "info")
        footer()
        return
    R = ds.max_range
    s = compute_stats(df)

    # ------------------------------------------------------------------ classification of the experiment
    callout("<b>Classification: Open-Loop Task B.</b> The servo follows predetermined angular commands; the HC-SR04 only logs distance. "
            "The measured distance never corrects the commanded angle, and the actual servo angle is not measured, so this is <b>not</b> closed-loop position control.",
            "info")
    p = st.columns(5)
    sm = ds.wb["summary_metrics"] if ds.wb else {}
    for col, (k, v) in zip(p, [("Scan", sm.get("Scan pattern", "0° to 180° and back")), ("Angle step", sm.get("Angle increment", f"{SCAN_STEP_DEG}°")),
                               ("Delay / position", sm.get("Delay per position", f"{SCAN_DELAY_MS} ms")),
                               ("Danger threshold", f"≤ {DANGER_THRESHOLD_CM:g} cm"), ("Sensor / actuator", "HC-SR04 / SG90")]):
        col.metric(k, str(v))
    st.caption("Scan parameters are those documented in the workbook (Summary / Methodology / Arduino Code sheets)." if ds.wb else
               "Scan parameters shown are the documented open-loop setup.")

    # ------------------------------------------------------------------ data quality
    section("Data quality", "Raw Data is the source of truth. Nothing in the workbook or the raw records is altered.")
    flags = discrepancy_flags(ds.wb, ds.full) if (ds.wb and not ds.is_live) else []
    for f in flags:
        callout("⚠ <b>Data-quality discrepancy.</b> " + f, "warn")
    if ds.is_live:
        callout("Workbook cross-checks apply to the recorded dataset (DEMO MODE). LIVE statistics below come only from received serial records.", "info")
    metric_cards([("Total readings", s["total"], f"t = {fnum(s['t_min'], 2)}–{fnum(s['t_max'], 2)} s", ""),
                  ("Valid readings", s["valid"], f"{fnum(s['valid_pct'], 1)} % · within {R:g} cm", "gold"),
                  ("Invalid readings", s["invalid"], "unknown + out of range", "warn" if s["invalid"] else ""),
                  ("Danger detections", s["danger"], f"≤ {DANGER_THRESHOLD_CM:g} cm", "danger" if s["danger"] else ""),
                  ("Unknown", s["unknown"], "no echo / invalid", "off"),
                  ("Out of range", s["out_of_range"], f"> {R:g} cm", "warn" if s["out_of_range"] else "")])
    st.markdown("**Statistics**")
    html_table(pd.DataFrame([
        ("Mean distance", fnum(s["mean"], 2, "cm"), fnum(s["num_mean"], 2, "cm")),
        ("Minimum distance", fnum(s["min"], 2, "cm"), fnum(s["num_min"], 2, "cm")),
        ("Maximum distance", fnum(s["max"], 2, "cm"), fnum(s["num_max"], 2, "cm")),
        ("Standard deviation (sample)", fnum(s["std"], 2, "cm"), fnum(s["num_std"], 2, "cm")),
        ("Readings used", s["valid"], s["numeric"]),
    ], columns=["Metric", f"VALID data (≤ {R:g} cm)", "All numeric readings (workbook definition)"]))
    st.caption("Invalid readings never enter the valid-distance statistics. The right-hand column reproduces the workbook's own Summary definition "
               "(all numeric readings, including unusually high ones).")

    if ds.wb and not ds.is_live:
        with st.expander("Workbook Summary sheet vs numbers recomputed from Raw Data", expanded=bool(flags)):
            html_table(workbook_verification(ds.wb, ds.full).astype(str))
            st.caption("Text in the workbook: “" + ds.wb["summary_notes"].get("Data quality", "") + "”")

    out = distance_outliers(df, R)
    if len(out):
        with st.expander(f"⚠ {len(out)} unusually high readings beyond {R:g} cm — kept in raw data, flagged for investigation", expanded=False):
            show_df(out.rename(columns={"record_id": "Record", "timestamp_s": "Time (s)", "angle_deg": "Angle (°)", "distance_cm": "Distance (cm)",
                                        "scan_direction": "Pass", "classification": "Class"}))
            callout("The workbook warns that some distances are unusually high and may depend on target placement, reflections and sensor stability. "
                    "These values are <b>not</b> assumed to be genuine object detections.", "warn")

    # ------------------------------------------------------------------ charts
    section("Charts")
    t1, t2, t3, t4 = st.tabs(["Time series", "Angle & direction", "Detections", "Data quality"])
    with t1:
        show_chart(ch.chart_distance_time(df, R, DANGER_THRESHOLD_CM), "ex_dt")
        a, b = st.columns(2)
        with a:
            show_chart(ch.chart_angle_time(df), "ex_at")
        with b:
            show_chart(ch.chart_status_time(df), "ex_st")
    with t2:
        a, b = st.columns(2)
        with a:
            show_chart(ch.chart_distance_angle(df, R, DANGER_THRESHOLD_CM), "ex_da")
        with b:
            show_chart(ch.chart_scan_direction(df), "ex_sd")
        show_chart(ch.chart_heatmap(df, R), "ex_hm")
    with t3:
        a, b = st.columns(2)
        with a:
            show_chart(ch.chart_polar_detections(df, R), "ex_polar")
        with b:
            show_chart(ch.chart_count_by_angle(df), "ex_cnt")
        g = detections_by_angle(df)
        if len(g):
            st.markdown("**Detection distribution by angle**")
            show_df(g.rename(columns={"angle_deg": "Angle (°)", "readings": "Readings", "DANGER": "Danger", "DETECTED": "Detected", "total_valid": "Valid detections"}))
    with t4:
        a, b = st.columns(2)
        with a:
            show_chart(ch.chart_valid_invalid(df), "ex_vi")
        with b:
            show_chart(ch.chart_histogram(df, R), "ex_hist")
        show_chart(ch.chart_raw_vs_valid(df, R), "ex_rv")

    if ds.wb is not None:
        with st.expander("Methodology and arduino sketch (from the workbook)"):
            html_table(ds.wb["methodology"].fillna(""))
            st.code(ds.wb["arduino_code"], language="cpp")
    footer()
