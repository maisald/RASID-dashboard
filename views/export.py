"""Report export: PDF / Excel / CSV."""
from __future__ import annotations

import datetime as _dt

import numpy as np
import pandas as pd
import streamlit as st

from rasid import cleaning, data_io, reports, servo_error as se, servo_tests as stt, ui
from rasid.i18n import tr
from views import comparison, servo_error as servo_error_view
from views import transfer_function as tf_view


def gather() -> tuple[dict, dict[str, pd.DataFrame]]:
    # servo error
    table = servo_error_view.current_table()
    base = data_io.load_servo_error()
    edited = not table.reset_index(drop=True).equals(base.reset_index(drop=True))
    an = se.analyse(table)
    summ = se.summary(an)
    pred = se.feedforward_prediction(an, an["commanded_deg"].to_numpy())

    # datasets
    ol = data_io.load_open_loop()
    r1, c1, e1 = cleaning.split_raw(ol, "angle", "distance")
    datasets = [{"name": "MEN322_Open_Loop_Test.xlsx (open loop)", "raw": r1, "cleaned": c1, "excluded": e1,
                 "stats": cleaning.stats_by_angle(r1, c1), "events": None, "max_cm": 200.0}]
    cur = st.session_state.get("cl_current")
    if cur is None:
        s = data_io.load_closed_loop_scans()
        r2, c2, e2 = cleaning.split_raw(s, "angle", "distance")
        cur = {"name": "closed loop test.xlsx", "raw": r2, "cleaned": c2, "excluded": e2,
               "stats": cleaning.stats_by_angle(r2, c2), "events": data_io.load_closed_loop_events(), "max_cm": 200.0}
    datasets.append({**cur, "name": f"{cur['name']} (closed loop)"})

    # control system simulation (kept apart from every experimental table)
    from rasid import control as ct
    state = tf_view.model_state()
    _, gs = tf_view.plant(state)
    rows, curves = comparison.controller_rows(gs, state["ctrl"], state.get("designs"))
    c = state["ctrl"]
    cc = ct.controller(c["kind"], c["kp"], c["ki"], c["kd"], c["n"])
    tn, td = ct.closed_loop(cc, gs)
    pid = tf_view.sim_metrics("PID", ct.MATLAB_PRESETS["PID"], gs)
    tf = {"source": state["source"], "kdc": state["kdc"], "ctrl": dict(c), "C_str": ct.tf_to_str(*cc),
          "T_str": ct.tf_to_str(tn, td), "rows": rows, "curves": curves,
          "matlab_ref": comparison.matlab_reference_table(), "pid_stability": comparison.pid_stability_table(gs),
          "discussion": comparison.discussion_table(), "pid_L": pid["L"], "pid_T": (pid["num"], pid["den"]),
          "selected_preset": tf_view.is_preset(state, c["kind"])}

    # 5-point servo calibration tests
    b5, c5, t5 = stt.baseline(), stt.corrected(), stt.summary()

    live = None
    link = st.session_state.get("serial_link")
    if link is not None and link.assembler.scans:
        live = pd.DataFrame(link.assembler.scans)

    ctx = {"servo_an": an, "servo_summary": summ, "servo_pred": pred, "servo_baseline": b5, "servo_corrected": c5,
           "servo_tests": t5, "servo_tests_source": stt.SOURCE,
           "servo_source": "MEN322-SERVO_ERROR.xlsx" + (" (EDITED in dashboard)" if edited else ""),
           "datasets": datasets, "tf": tf, "live": live}

    def lab(df, src):
        d = df.copy()
        d.insert(0, "source", src)
        return d

    sim = pd.DataFrame(rows)
    sim_preset, sim_inter = sim[sim["Gains"] != "interactive"], sim[sim["Gains"] == "interactive"]
    mae = pd.DataFrame([
        {"dataset": "Original calibration (MEN322-SERVO_ERROR.xlsx)", "points": int(summ["n_angles"]), "MAE_deg": summ["MAE_deg"],
         "full_scale_error_pct": summ["full_scale_error_pct"]},
        {"dataset": "Baseline 5-point protractor test", "points": t5["n_points"], "MAE_deg": t5["baseline_mae"],
         "full_scale_error_pct": t5["baseline_mae"] / 180 * 100},
        {"dataset": "Fixed +8 deg correction test (valid only at the 5 points)", "points": t5["n_points"], "MAE_deg": t5["corrected_mae"],
         "full_scale_error_pct": t5["corrected_mae"] / 180 * 100},
    ])
    sheets = {
        "README": pd.DataFrame({"note": [reports.SOURCE_NOTE,
                                         f"Generated {_dt.datetime.now():%Y-%m-%d %H:%M}",
                                         "Sheet prefixes: EXP_ = experimental (Arduino data), CAL_ = servo calibration measurements, "
                                         "SIM_ = control system simulation (model calculations, never hardware data), CMP_ = comparison.",
                                         "Units: angles in degrees, distances in cm, times in s, overshoot / steady-state error in %.",
                                         "Plant G(s) = 625/(s^2+25s+625), unity feedback; P: C=Kp; PI: Kp+Ki/s; PD: Kp+Kd*s; PID: Kp+Ki/s+Kd*s.",
                                         "Missing values are written as 'Not reported' / 'Not defined' / 'Not Measured', never as 0.",
                                         "Cleaning rules: drop -1 (no echo), NaN/empty, non-numeric, distance > max cm, angle outside 0-180."]}),
        "CAL_ServoError_Table": lab(an, "SERVO CALIBRATION" + (" (edited)" if edited else "")),
        "CAL_ServoError_Summary": lab(pd.DataFrame([summ]), "SERVO CALIBRATION"),
        "CAL_ServoError_Predicted": lab(se.feedforward_prediction(an, np.arange(0, 181, 10)), "PREDICTED"),
        "CAL_Baseline_5pt": lab(b5, "SERVO CALIBRATION (protractor)"),
        "CAL_Correction_5pt": lab(c5, "SERVO CALIBRATION (protractor)"),
        "CAL_MAE_Comparison": lab(mae, "SERVO CALIBRATION"),
        "EXP_OpenLoop_Raw": lab(r1, "EXPERIMENTAL"), "EXP_OpenLoop_Cleaned": lab(c1, "EXPERIMENTAL"),
        "EXP_OpenLoop_Excluded": lab(e1, "EXPERIMENTAL"), "EXP_OpenLoop_StatsByAngle": lab(datasets[0]["stats"], "EXPERIMENTAL"),
        "EXP_ClosedLoop_Raw": lab(cur["raw"], "EXPERIMENTAL"), "EXP_ClosedLoop_Cleaned": lab(cur["cleaned"], "EXPERIMENTAL"),
        "EXP_ClosedLoop_Excluded": lab(cur["excluded"], "EXPERIMENTAL"),
        "EXP_ClosedLoop_StatsByAngle": lab(cur["stats"], "EXPERIMENTAL"),
        "SIM_MATLAB_Reference": tf["matlab_ref"],
        "SIM_Dashboard_MATLAB_Gains": sim_preset.astype(str),
        "SIM_PID_Stability": tf["pid_stability"],
        "CMP_Fixed_vs_PID": lab(tf["discussion"], "COMPARISON (experimental vs simulation, not combined)"),
    }
    if len(sim_inter):
        sheets["SIM_Interactive_Results"] = sim_inter.astype(str)
    if cur.get("events") is not None and len(cur["events"]):
        sheets["EXP_ClosedLoop_Events"] = lab(cur["events"], "EXPERIMENTAL")
    if live is not None:
        sheets["EXP_Live_Session"] = lab(live, "EXPERIMENTAL (live)")
    order = {"README": 0, "EXP": 1, "CAL": 2, "SIM": 3, "CMP": 4}
    sheets = dict(sorted(sheets.items(), key=lambda kv: order.get(kv[0].split("_")[0], 9)))
    return ctx, sheets


def render() -> None:
    ui.header(tr("Analysis — reports", "التحليل — التقارير"), tr("Report export", "تصدير التقارير"),
              tr("Exports use the current state of the dashboard: edited servo table, imported closed-loop dataset, "
                 "cleaning limit and controller gains.",
                 "التصدير يستخدم الحالة الحالية للوحة: جدول السيرفو المعدل والبيانات المستوردة وحد التنظيف وكسب المتحكم."))
    ctx, sheets = gather()
    ui.table(pd.DataFrame({tr("Sheet / file", "الورقة / الملف"): list(sheets),
                           tr("Rows", "الصفوف"): [len(v) for v in sheets.values()],
                           tr("Source", "المصدر"): [str(v["source"].iloc[0]) if "source" in v and len(v) else "—"
                                                    for v in sheets.values()]}))
    st.write("")
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M")
    a, b, c = st.columns(3)
    with a:
        if st.button(tr("Build PDF report", "إنشاء تقرير PDF"), type="primary", width="stretch"):
            with st.spinner(tr("Rendering PDF…", "جارٍ إنشاء PDF…")):
                st.session_state["pdf_bytes"] = reports.build_pdf(ctx)
        if st.session_state.get("pdf_bytes"):
            st.download_button(tr("Download PDF", "تنزيل PDF"), st.session_state["pdf_bytes"],
                               f"RASID_report_{stamp}.pdf", "application/pdf", width="stretch")
    with b:
        st.download_button(tr("Download Excel workbook", "تنزيل ملف Excel"), reports.to_excel(sheets),
                           f"RASID_analysis_{stamp}.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    with c:
        st.download_button(tr("Download CSV bundle (zip)", "تنزيل ملفات CSV (zip)"), reports.to_csv_zip(sheets),
                           f"RASID_csv_{stamp}.zip", "application/zip", width="stretch")
    st.write("")
    st.markdown("**" + tr("Separate workbooks (experimental and simulation never in the same file)",
                           "ملفات منفصلة (التجريبي والمحاكاة لا يجتمعان في ملف واحد)") + "**")
    readme = {"README": sheets["README"]}
    exp = {**readme, **{k: v for k, v in sheets.items() if k.startswith(("EXP_", "CAL_"))}}
    sim = {**readme, **{k: v for k, v in sheets.items() if k.startswith("SIM_")}}
    d1, d2 = st.columns(2)
    d1.download_button(tr("Experimental + servo calibration (Excel)", "التجريبي + معايرة السيرفو (Excel)"), reports.to_excel(exp),
                       f"RASID_experimental_{stamp}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       width="stretch", key="dl_exp")
    d2.download_button(tr("Control system simulation (Excel)", "محاكاة نظام التحكم (Excel)"), reports.to_excel(sim),
                       f"RASID_simulation_{stamp}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       width="stretch", key="dl_sim")
    ui.note(tr("Every exported table carries a <code>source</code> column (EXPERIMENTAL / CALIBRATION / PREDICTED / CONTROL SYSTEM SIMULATION) so "
               "results stay separated after export.",
               "كل جدول مُصدَّر يحتوي عمود <code>source</code> لتبقى النتائج منفصلة بعد التصدير."))
