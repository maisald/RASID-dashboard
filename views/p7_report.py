"""Page 7 - Results & Report (sections 1-14, auto summary, downloads)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from components.branding import callout, footer, page_header, section, show_df
from components.metrics import fnum, html_table
from components.state import system_status
from core import report_generator as rg
from core.config import COURSE_B, COURSE_KA, COURSE_KD, COURSE_KI, COURSE_KP, COURSE_M, DANGER_THRESHOLD_CM
from core.control_system import analyse
from core.data_processing import compute_stats, discrepancy_flags, processed_csv, raw_csv, valid_csv, valid_data
from core.transfer_functions import tf_text
from views.p4_control_design import analysis_inputs

LAB_COLUMNS = ["trial", "set_distance_cm", "set_angle_deg", "sweep_speed_setting", "measured_distance_cm", "detected_yes_no", "notes"]


def _context(ds) -> dict:
    inp = analysis_inputs()
    ctrl = []
    for k in ["P", "PI", "PD", "PID"]:
        a = analyse(k, inp["kp"], inp["ki"], inp["kd"], inp["plant"], inp["tol"], inp["rise"])
        ctrl.append(dict(name=k, stable=a["stable"], metrics=a["metrics"], req=a["req"]))
    df = ds.full
    flags = discrepancy_flags(ds.wb, df) if (ds.wb and not ds.is_live and not df.empty) else []
    dang = sorted(df[df["classification"] == "DANGER"]["angle_deg"].unique()) if len(df) else []
    ss = st.session_state
    return dict(stats=compute_stats(df), mode=ds.mode_label, generated=rg.now_stamp(), max_range=ds.max_range, flags=flags,
                source="recorded workbook (replay)" if not ds.is_live else "live serial records", danger_angles=dang, control=ctrl,
                plant_text=f"Gp(s) = {tf_text(inp['plant'])}, m={ss.cfg_m:g}, b={ss.cfg_b:g}, Ka={ss.cfg_ka:g}",
                gains_text=f"Kp={inp['kp']:g}, Ki={inp['ki']:g}, Kd={inp['kd']:g}")


def render(ds) -> None:
    status, kind = system_status(ds)
    page_header("Results & Report", "Project report outline, automatic summary and downloads", ds.mode_label, status, kind)
    callout("Experimental results (recorded / live Arduino data) and theoretical results (course-model simulation) are always labelled separately. "
            "Simulated values are never presented as experimental.", "info")
    ctx = _context(ds)
    s = ctx["stats"]

    section("Automatic summary")
    if ds.empty:
        callout("No experimental data available yet, so only the theoretical part can be summarised.", "warn")
    for t in rg.conclusions(ctx):
        st.markdown("- " + t)
    for f in ctx["flags"]:
        callout("⚠ " + f, "warn")

    section("Report outline (sections 1–14)")
    sections = [
        ("1. Project overview", "RASID is an educational Arduino prototype: an HC-SR04 ultrasonic sensor on an SG90 servo scans 0°–180°, and detections are shown on a radar-style display. "
                                "It is not a military or security system."),
        ("2. Objectives", "Detect objects by distance and angle; flag danger at ≤ 5 cm; analyse open-loop behaviour; apply course control theory (P / PI / PD / PID)."),
        ("3. System description", "Arduino, HC-SR04, two SG90 servos (scan and response), buzzer/LED indicators; serial output at 9600 baud."),
        ("4. Hardware and firmware", "Firmware prints Time_s, Angle_deg, Distance_cm, Danger. A missing echo is logged as NO READING / UNKNOWN."),
        ("5. Mathematical modelling", "Course model m·x'' + b·x' = Ka·u, Gp = Ka / (s(ms+b)); prototype rotational model J·θ'' + bθ·θ' = Kτ·u (parameters not identified)."),
        ("6. Control design", "Unity-feedback P, PI, PD, PID on the course model; example gains Kp=9, Ki=1, Kd=4 are illustrative."),
        ("7. Experimental method", "Open-Loop Task B: predetermined 10° steps, 500 ms per position; distance logged at each angle."),
        ("8. Data validation", f"RAW vs VALID: DANGER 0 < d ≤ {DANGER_THRESHOLD_CM:g} cm, DETECTED up to the range limit, UNKNOWN and OUT OF RANGE kept in raw data only."),
        ("9. Experimental results", f"{s['total']} records, {s['valid']} valid, {s['danger']} danger, {s['unknown']} unknown, {s['out_of_range']} out of range."),
        ("10. Theoretical controller results", "See Control Design and Performance Comparison; results are simulated, not physical."),
        ("11. Discussion", "Open-loop data cannot show closed-loop performance. Data-quality flags and unusually high readings need further investigation."),
        ("12. Limitations", "No output-angle sensor; Servo 2 position not transmitted; HC-SR04 is a distance sensor; closed-loop results are theoretical."),
        ("13. Future improvements", " ".join(f"({i + 1}) {t}" for i, t in enumerate(rg.FUTURE[:4]))),
        ("14. Conclusion", rg.conclusions(ctx)[0] if s["total"] else "Pending experimental data."),
    ]
    for title, text in sections:
        with st.expander(title):
            st.write(text)

    section("Downloads")
    df = ds.full
    d = st.columns(3)
    if not df.empty:
        d[0].download_button("⬇ Raw data CSV", raw_csv(df), "rasid_raw_data.csv", "text/csv", key="dl_raw")
        d[1].download_button("⬇ Valid data CSV", valid_csv(df), "rasid_valid_data.csv", "text/csv", key="dl_valid")
        d[2].download_button("⬇ Processed data CSV", processed_csv(df), "rasid_processed_data.csv", "text/csv", key="dl_proc")
    else:
        st.caption("Data CSV downloads appear once records exist.")
    e = st.columns(3)
    e[0].download_button("⬇ Summary (Markdown)", rg.build_markdown(ctx), "rasid_report_summary.md", "text/markdown", key="dl_md")
    if rg.pdf_available():
        try:
            e[1].download_button("⬇ Summary (PDF)", rg.build_pdf(ctx), "rasid_report_summary.pdf", "application/pdf", key="dl_pdf")
        except Exception as ex:  # noqa: BLE001
            e[1].caption(f"PDF could not be built: {ex}")
    else:
        e[1].caption("PDF needs `reportlab` (pip install reportlab).")
    e[2].download_button("⬇ Blank lab sheet CSV", pd.DataFrame(columns=LAB_COLUMNS).to_csv(index=False), "rasid_lab_sheet.csv", "text/csv", key="dl_lab")
    st.caption("PDF contains text and tables only. Chart images: use the camera icon on any chart (PNG), or its menu.")
    footer()
