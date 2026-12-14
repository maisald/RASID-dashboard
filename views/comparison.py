"""Performance comparison. A: Servo 2 experimental results · B: control system simulation (MATLAB gains) ·
C: engineering discussion. Blocks are labelled separately and never averaged together."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from rasid import charts, cleaning, control as ct, data_io, servo_error as se, servo_tests as stt, ui
from rasid.i18n import tr
from rasid.theme import CREAM, GOLD, PANEL, SRC_COLORS
from views import servo_error as servo_error_view
from views import transfer_function as tf_view


SIM_COLS = ["Controller", "Gains", "Kp", "Ki", "Kd", "Rise (s)", "Peak (s)", "Settling (s)", "OS (%)", "SSE (%)",
            "Rise ≤ 0.30 s", "Settling ≤ 0.50 s", "OS ≤ 5 %", "SSE ≤ 1 %", "Requirements met",
            "GM", "PM (°)", "ωgc (rad/s)", "Stable", "source"]


def _pf(ok) -> str:
    return "Not defined" if ok is None else ("Pass" if ok else "Fail")


def _sim_row(kind: str, g: dict, gs, interactive: bool) -> tuple[dict, tuple]:
    r = tf_view.sim_metrics(kind, g, gs)
    mg = r["margins"]
    keys = ("rise", "settling", "overshoot", "sse")
    ok = [ct.passes(k, r[k]) for k in keys]
    nd = lambda v, d: (round(v, d) if np.isfinite(v) else "Not defined")
    row = {"Controller": kind, "Gains": "interactive" if interactive else "MATLAB preset",
           "Kp": g["kp"], "Ki": g.get("ki") or 0.0, "Kd": g.get("kd") or 0.0,
           "Rise (s)": nd(r["rise"], 6), "Peak (s)": nd(r["peak"], 6), "Settling (s)": nd(r["settling"], 6),
           "OS (%)": nd(r["overshoot"], 4), "SSE (%)": nd(r["sse"], 4),
           "Rise ≤ 0.30 s": _pf(ok[0]), "Settling ≤ 0.50 s": _pf(ok[1]), "OS ≤ 5 %": _pf(ok[2]), "SSE ≤ 1 %": _pf(ok[3]),
           "Requirements met": f"{sum(bool(o) for o in ok)} / 4",
           "GM": ("∞" if np.isinf(mg["gain_margin"]) else round(mg["gain_margin"], 4)),
           "PM (°)": nd(mg["phase_margin_deg"], 4), "ωgc (rad/s)": nd(mg["gain_crossover_rad_s"], 4),
           "Stable": "Yes" if r["stable"] else "No",
           "source": "INTERACTIVE SIMULATION RESULT" if interactive else "CONTROL SYSTEM SIMULATION (MATLAB gains)"}
    curve = None
    if r["stable"]:
        t, y = ct.step_response(r["num"], r["den"], t_end=1.0, n=4000)
        curve = (f"{kind} · " + ("interactive" if interactive else "MATLAB gains"), t, y)
    return row, curve


def controller_rows(gs, ctrl=None, designs=None) -> tuple[list[dict], list]:
    """P / PI / PD / PID at the approved MATLAB gains, plus one INTERACTIVE row for every controller whose
    gains were changed on the Control System Analysis page. Gains are never invented."""
    rows, curves = [], []
    for kind in ("P", "PI", "PD", "PID"):
        row, c = _sim_row(kind, ct.MATLAB_PRESETS[kind], gs, False)
        rows.append(row)
        if c:
            curves.append(c)
    for kind in ("P", "PI", "PD", "PID"):
        g = (designs or {}).get(kind)
        if g is None:
            continue
        if any(abs(float(g.get(k) or 0.0) - ct.MATLAB_PRESETS[kind][k]) > 1e-9 for k in ("kp", "ki", "kd")):
            row, c = _sim_row(kind, {"kp": float(g["kp"] or 0), "ki": float(g.get("ki") or 0), "kd": float(g.get("kd") or 0), "n": None},
                              gs, True)
            rows.append(row)
            if c:
                curves.append(c)
    return rows, curves


def matlab_reference_table() -> pd.DataFrame:
    """The approved MATLAB values exactly as supplied (missing values are 'Not reported', never 0)."""
    out = []
    for k in ("P", "PI", "PD", "PID"):
        g, m = ct.MATLAB_PRESETS[k], ct.MATLAB_RESULTS[k]
        out.append({"Controller": k, "Kp": g["kp"], "Ki": g["ki"], "Kd": g["kd"],
                    **{lab: (m[key] if np.isfinite(m[key]) else "Not reported")
                       for key, lab in (("rise", "Rise (s)"), ("peak", "Peak (s)"), ("settling", "Settling (s)"),
                                        ("overshoot", "OS (%)"), ("sse", "SSE (%)"))},
                    "source": "MATLAB REFERENCE RESULT (RASID_PID_Complete_Analysis.m)"})
    return pd.DataFrame(out)


def pid_stability_table(gs) -> pd.DataFrame:
    r = tf_view.sim_metrics("PID", ct.MATLAB_PRESETS["PID"], gs)
    z, p = ct.poles_zeros(r["num"], r["den"])
    mg, ref = r["margins"], ct.MATLAB_PID_STABILITY
    fc = lambda arr: ", ".join(f"{c.real:.4f}{c.imag:+.4f}j" for c in sorted(arr, key=lambda c: (round(c.real, 3), c.imag)))
    nd = lambda v, d=4: "∞" if np.isinf(v) else ("Not defined" if np.isnan(v) else f"{v:.{d}f}")
    return pd.DataFrame([
        {"Quantity": "Closed-loop poles", "MATLAB reference": fc(ref["poles"]), "Dashboard": fc(p)},
        {"Quantity": "Closed-loop zeros", "MATLAB reference": fc(ref["zeros"]), "Dashboard": fc(z)},
        {"Quantity": "Gain margin", "MATLAB reference": nd(ref["gain_margin"]), "Dashboard": nd(mg["gain_margin"])},
        {"Quantity": "Phase margin (°)", "MATLAB reference": nd(ref["phase_margin_deg"]), "Dashboard": nd(mg["phase_margin_deg"])},
        {"Quantity": "Gain crossover (rad/s)", "MATLAB reference": nd(ref["gain_crossover_rad_s"]), "Dashboard": nd(mg["gain_crossover_rad_s"])},
        {"Quantity": "Phase crossover (rad/s)", "MATLAB reference": nd(ref["phase_crossover_rad_s"]), "Dashboard": nd(mg["phase_crossover_rad_s"])},
    ]).assign(source="CONTROL SYSTEM SIMULATION")


def discussion_table() -> pd.DataFrame:
    """Section C: fixed compensation (prototype, experimental) vs PID (simulation). Unmeasured = 'Not Measured'."""
    tst = stt.summary()
    pid = ct.MATLAB_RESULTS["PID"]
    nm = "Not Measured"
    return pd.DataFrame([
        {"Quantity": "Implemented on the Arduino prototype", "Fixed offset compensation (experimental)": "Yes (open-loop feed-forward)",
         "PID controller (simulation)": "No (simulation only)"},
        {"Quantity": "Angular MAE at the 5 tested angles (°)", "Fixed offset compensation (experimental)": f"{tst['baseline_mae']:g} → {tst['corrected_mae']:g}",
         "PID controller (simulation)": nm},
        {"Quantity": "Rise time (s)", "Fixed offset compensation (experimental)": nm, "PID controller (simulation)": f"{pid['rise']:g}"},
        {"Quantity": "Settling time (s)", "Fixed offset compensation (experimental)": nm, "PID controller (simulation)": f"{pid['settling']:g}"},
        {"Quantity": "Overshoot (%)", "Fixed offset compensation (experimental)": nm, "PID controller (simulation)": f"≈{pid['overshoot']:g}"},
        {"Quantity": "Steady-state error (%)", "Fixed offset compensation (experimental)": nm, "PID controller (simulation)": f"{pid['sse']:g}"},
        {"Quantity": "Needs a measured Servo 2 angle (sensor)", "Fixed offset compensation (experimental)": "No",
         "PID controller (simulation)": "Yes (feedback)"},
        {"Quantity": "Data source", "Fixed offset compensation (experimental)": "Protractor readings, 5 points",
         "PID controller (simulation)": "MATLAB model G(s) = 625/(s²+25s+625)"},
    ])


def render() -> None:
    ui.header(tr("Analysis — performance comparison", "التحليل — مقارنة الأداء"),
              tr("Performance comparison", "مقارنة الأداء"),
              tr("A: Servo 2 experimental results · B: control system simulation (MATLAB) · C: engineering discussion. "
                 "Each block states where its numbers come from; physical and simulated values are never combined.",
                 "أ: النتائج التجريبية للسيرفو 2 · ب: محاكاة نظام التحكم (MATLAB) · ج: نقاش هندسي. لا تُدمج القيم الفيزيائية مع المحاكاة."))

    # ---------------- A. Servo 2 accuracy
    ui.section(tr("A · Servo 2 experimental results", "أ · النتائج التجريبية للسيرفو 2"))
    st.markdown("**A1 · " + tr("Original calibration dataset · MEN322-SERVO_ERROR.xlsx", "بيانات المعايرة الأصلية · MEN322-SERVO_ERROR.xlsx") + "**")
    ui.src_line("CALIBRATION", tr("6 commanded angles × 4 trials (original workbook, unmodified).", "6 زوايا × 4 محاولات (المصنف الأصلي دون تعديل)."))
    an = se.analyse(servo_error_view.current_table())
    s = se.summary(an)
    pred = se.feedforward_prediction(an, an["commanded_deg"].to_numpy())
    rows = [
        {tr("Strategy", "الاستراتيجية"): tr("No correction", "بدون تصحيح"), tr("Source", "المصدر"): ui.src("CALIBRATION"),
         "MAE (°)": f"{s['MAE_deg']:.6f}", tr("Max |e| (°)", "أقصى خطأ (°)"): f"{s['max_abs_error_deg']:.2f}",
         tr("Full-scale %", "% من المدى"): f"{s['full_scale_error_pct']:.6f}"},
        {tr("Strategy", "الاستراتيجية"): tr("Fixed +8.7083° offset (firmware)", "إزاحة ثابتة (البرنامج الثابت)"),
         tr("Source", "المصدر"): ui.src("PREDICTED"),
         "MAE (°)": f"{pred['error_fixed_offset'].abs().mean():.4f}",
         tr("Max |e| (°)", "أقصى خطأ (°)"): f"{pred['error_fixed_offset'].abs().max():.2f}",
         tr("Full-scale %", "% من المدى"): f"{pred['error_fixed_offset'].abs().mean() / 1.8:.3f}"},
        {tr("Strategy", "الاستراتيجية"): tr("Inverse calibration (angle-dependent)", "معايرة عكسية"),
         tr("Source", "المصدر"): ui.src("PREDICTED"),
         "MAE (°)": f"{pred['error_inverse_cal'].abs().mean():.4f}",
         tr("Max |e| (°)", "أقصى خطأ (°)"): f"{pred['error_inverse_cal'].abs().max():.2f}",
         tr("Full-scale %", "% من المدى"): f"{pred['error_inverse_cal'].abs().mean() / 1.8:.3f}"},
    ]
    a, b = st.columns([1.1, 1])
    with a:
        ui.table(pd.DataFrame(rows).drop(columns=[tr("Source", "المصدر")]))
        st.caption(tr("Predicted rows apply the measured calibration curve to the corrected commands at the 6 tested angles. "
                      "No post-correction angle was measured, so they are not experimental results.",
                      "الصفوف المتوقعة تطبق منحنى المعايرة المقاس على الأوامر المصححة. لم تُقس الزاوية بعد التصحيح."))
    with b:
        fig = go.Figure()
        fig.add_trace(go.Bar(x=an["commanded_deg"], y=an["abs_error"], name=tr("No correction · EXPERIMENTAL", "بدون تصحيح · تجريبي"),
                             marker_color=SRC_COLORS["EXPERIMENTAL"], marker_line=dict(color=PANEL, width=2)))
        fig.add_trace(go.Bar(x=pred["target_deg"], y=pred["error_fixed_offset"].abs(),
                             name=tr("Fixed offset · PREDICTED", "إزاحة ثابتة · متوقع"),
                             marker_color=SRC_COLORS["PREDICTED"], marker_line=dict(color=PANEL, width=2)))
        fig.add_trace(go.Bar(x=pred["target_deg"], y=pred["error_inverse_cal"].abs(),
                             name=tr("Inverse calibration · PREDICTED", "معايرة عكسية · متوقع"),
                             marker_color=SRC_COLORS["PREDICTED"], marker_pattern_shape="/",
                             marker_pattern_fgcolor=PANEL, marker_line=dict(color=PANEL, width=2)))
        fig.update_layout(barmode="group", height=330, title=tr("|Angle error| by target angle", "الخطأ المطلق حسب الزاوية"),
                          xaxis=dict(title=tr("Target angle (°)", "الزاوية المستهدفة (°)"), dtick=30),
                          yaxis_title=tr("|error| (°)", "|الخطأ| (°)"), bargap=0.25, bargroupgap=0.08)
        ui.plot(fig, key="cmp_err")

    # ---------------- A2. 5-point protractor tests
    st.markdown("**A2 · " + tr("Baseline and fixed +8° correction tests (5 reference angles)", "اختبار الأساس والتصحيح الثابت +8° (5 زوايا مرجعية)") + "**")
    ui.src_line("CALIBRATION", stt.SOURCE)
    tst = stt.summary()
    ui.cards([
        (tr("Original calibration MAE", "متوسط الخطأ للمعايرة الأصلية"), f"{s['MAE_deg']:.6f}°", tr("MEN322-SERVO_ERROR.xlsx", "المصنف الأصلي")),
        (tr("Baseline MAE (5 points)", "متوسط الخطأ الأساسي"), f"{tst['baseline_mae']:g}°", tr("no correction", "بدون تصحيح")),
        (tr("MAE after +8° correction", "متوسط الخطأ بعد التصحيح"), f"{tst['corrected_mae']:g}°", tr("same 5 points", "النقاط الخمس نفسها")),
        (tr("MAE reduction", "تخفيض الخطأ"), f"{tst['reduction_pct']:g} %", tr("valid only for the 5 tested points", "صالح للنقاط الخمس فقط")),
    ])
    b5, c5 = stt.baseline(), stt.corrected()
    a, b = st.columns([1.1, 1])
    with a:
        t5 = pd.DataFrame({tr("Reference (°)", "المرجع (°)"): b5["reference_deg"],
                           tr("Baseline measured (°)", "المقاس الأساسي (°)"): b5["measured_deg"],
                           tr("Baseline error (°)", "الخطأ الأساسي (°)"): b5["error_deg"],
                           tr("Corrected command (°)", "الأمر المصحح (°)"): c5["command_deg"],
                           tr("Corrected measured (°)", "المقاس بعد التصحيح (°)"): c5["measured_deg"],
                           tr("Remaining error (°)", "الخطأ المتبقي (°)"): c5["remaining_error_deg"]})
        st.dataframe(t5, hide_index=True, width="stretch")
        st.caption(tr("Manual protractor readings at five angles, not continuous sensor feedback. A 0° MAE after correction is not a "
                      "claim of zero error at other angles.",
                      "قراءات منقلة يدوية عند خمس زوايا وليست تغذية راجعة مستمرة. خطأ 0° لا يعني انعدام الخطأ عند زوايا أخرى."))
    with b:
        fig = go.Figure(go.Bar(x=[tr("Original (6 angles)", "الأصلية (6 زوايا)"), tr("Baseline (5 points)", "الأساس (5 نقاط)"),
                                  tr("After +8° (5 points)", "بعد +8° (5 نقاط)")],
                               y=[s["MAE_deg"], tst["baseline_mae"], tst["corrected_mae"]],
                               marker_color=["#d28e05", "#338ced", "#00a888"], marker_line=dict(color=PANEL, width=2), width=0.5,
                               text=[f"{s['MAE_deg']:.4f}°", f"{tst['baseline_mae']:g}°", f"{tst['corrected_mae']:g}°"], textposition="outside",
                               hovertemplate="%{x}: MAE = %{y:.4f}°<extra></extra>"))
        fig.update_layout(height=330, title=tr("MAE comparison · SERVO CALIBRATION (measured)", "مقارنة متوسط الخطأ · معايرة السيرفو"),
                          yaxis_title="MAE (°)", yaxis_range=[0, 11])
        ui.plot(fig, key="cmp_mae")

    # ---------------- A3. Detection runs (experimental)
    st.markdown("**A3 · " + tr("Recorded scan runs", "تشغيلات المسح المسجلة") + "**")
    ui.src_line("EXPERIMENTAL", tr("Different sketches and settings: compare data quality, not accuracy.",
                                   "برامج وإعدادات مختلفة: قارن جودة البيانات وليس الدقة."))
    ol = data_io.load_open_loop()
    r1, c1_, e1 = cleaning.split_raw(ol, "angle", "distance")
    cl = data_io.load_closed_loop_scans()
    r2, c2_, e2 = cleaning.split_raw(cl, "angle", "distance")
    ev = data_io.load_closed_loop_events()

    def q(raw, cln, exc, n_ev, sketch):
        reasons = exc["exclusion_reason"].value_counts()
        return {tr("Sketch", "البرنامج"): sketch, tr("Records", "السجلات"): len(raw),
                tr("Valid after cleaning", "صالحة بعد التنظيف"): f"{len(cln)} ({100 * len(cln) / len(raw):.1f}%)",
                tr("No echo / empty", "بلا صدى / فارغ"): int(reasons.filter(like="-1").sum() + reasons.filter(like="missing").sum()),
                tr("> 200 cm", "> 200 سم"): int(reasons.filter(like="200").sum()),
                tr("Median distance (cm)", "الوسيط (سم)"): f"{cln['distance_num'].median():.2f}",
                tr("Target events", "أحداث الهدف"): n_ev}

    st.dataframe(pd.DataFrame([
        {tr("Run", "التشغيل"): "MEN322_Open_Loop_Test.xlsx", **q(r1, c1_, e1, "n/a", tr("open loop, 500 ms, 9600 baud", "حلقة مفتوحة"))},
        {tr("Run", "التشغيل"): "closed loop test.xlsx", **q(r2, c2_, e2, str(len(ev)), tr("RASID_CLOSED_LOOP, 250 ms, 115200 baud", "حلقة مغلقة"))},
    ]), hide_index=True)
    cur = st.session_state.get("cl_current")
    if cur is not None and cur["name"] != "closed loop test.xlsx":
        st.caption(tr(f"Imported dataset '{cur['name']}': {len(cur['raw'])} records, {len(cur['cleaned'])} valid.",
                      f"البيانات المستوردة '{cur['name']}': {len(cur['raw'])} سجل، {len(cur['cleaned'])} صالح."))

    # ---------------- B. Control system simulation
    ui.section(tr("B · Control system simulation (MATLAB): P, PI, PD, PID", "ب · محاكاة نظام التحكم (MATLAB): P وPI وPD وPID"))
    ui.src_line("THEORETICAL", "G(s) = 625/(s² + 25s + 625) · " + tr("unity feedback · not hardware measurements", "تغذية راجعة أحادية · ليست قياسات على العتاد"))
    state = tf_view.model_state()
    _, gs = tf_view.plant(state)
    st.markdown("**B1 · " + tr("MATLAB reference results (as supplied)", "نتائج MATLAB المرجعية (كما وردت)") + "**")
    ui.src_line("MATLAB")
    st.dataframe(matlab_reference_table().drop(columns="source").astype(str), hide_index=True, width="stretch")
    st.markdown("**B2 · " + tr("Dashboard simulation: metrics, requirements and stability", "محاكاة اللوحة: المقاييس والمتطلبات والاستقرار") + "**")
    rows, curves = controller_rows(gs, state["ctrl"], state.get("designs"))
    df = pd.DataFrame(rows)
    st.dataframe(df.drop(columns="source").astype(str), hide_index=True, width="stretch")
    if (df["Gains"] == "interactive").any():
        st.markdown(ui.src("INTERACTIVE") + " " + ui.esc(tr("Rows marked 'interactive' use gains changed on the Control System Analysis page; "
                                                             "they are not the approved MATLAB results.",
                                                             "الصفوف 'interactive' تستخدم كسوباً معدلة وليست نتائج MATLAB المعتمدة.")),
                    unsafe_allow_html=True)
    st.caption(tr("Requirements: rise ≤ 0.30 s, settling ≤ 0.50 s, overshoot ≤ 5 %, steady-state error ≤ 1 %. GM = ∞ means the phase "
                  "never crosses −180° (phase crossover not defined).",
                  "المتطلبات: صعود ≤ 0.30 ث، استقرار ≤ 0.50 ث، تجاوز ≤ 5%، خطأ مستقر ≤ 1%. GM = ∞ يعني أن الطور لا يعبر −180°."))
    palette = {"P": GOLD, "PI": SRC_COLORS["THEORETICAL"], "PD": "#00a888", "PID": "#e24d8b"}
    fig = charts.step_plot([(n, t, y, palette[n.split(" ")[0]]) for n, t, y in curves],
                           tr("Unit step responses at the MATLAB gains · CONTROL SYSTEM SIMULATION", "استجابات الخطوة عند كسوب MATLAB · محاكاة نظام التحكم"),
                           height=420)
    for tr_ in fig.data:
        if "interactive" in tr_.name:
            tr_.line.dash = "dash"
    fig.update_xaxes(range=[0, 0.6])
    ui.plot(fig, key="cmp_step")
    st.caption(tr("Click a legend entry to hide or show a controller; drag to zoom, double-click to reset. Dotted line = setpoint (1).",
                  "انقر على عنصر في المفتاح لإخفائه أو إظهاره؛ اسحب للتكبير. الخط المنقط = القيمة المطلوبة."))
    st.markdown("**B3 · " + tr("Final PID: stability, MATLAB vs dashboard", "PID النهائي: الاستقرار، MATLAB مقابل اللوحة") + "**")
    st.dataframe(pid_stability_table(gs).drop(columns="source"), hide_index=True, width="stretch")

    # ---------------- C. Discussion
    ui.section(tr("C · Engineering discussion: fixed compensation vs PID simulation", "ج · نقاش هندسي: التعويض الثابت مقابل محاكاة PID"))
    pts = [
        tr("The prototype corrects Servo 2 with a fixed angle offset added to the command (open-loop feed-forward). In the 5-point "
           "protractor test it reduced the MAE from 8° to 0° at those five angles. This is an experimental result, valid only for the "
           "tested points.",
           "يصحح النموذج الأولي السيرفو 2 بإزاحة ثابتة تضاف للأمر (تعويض أمامي). في اختبار المنقلة خفّض الخطأ من 8° إلى 0° عند النقاط الخمس فقط."),
        tr("A fixed offset cannot react to load, supply voltage or an angle-dependent error; the original calibration (MAE 8.708333°) "
           "shows the error is not exactly constant over the range.",
           "الإزاحة الثابتة لا تستجيب للحمل أو الجهد أو الخطأ المعتمد على الزاوية؛ المعايرة الأصلية تُظهر أن الخطأ ليس ثابتاً تماماً."),
        tr("In simulation, the PID controller (MATLAB gains) is the only one of the four that meets all requirements: rise "
           "0.044 s, settling 0.227 s, overshoot ≈1.35 %, zero steady-state error, phase margin 64.93°.",
           "في المحاكاة، PID هو الوحيد الذي يحقق كل المتطلبات."),
        tr("PID needs a measured Servo 2 angle (feedback sensor) to run on the hardware. The prototype does not implement PID, so its "
           "time-domain behaviour was not measured; physical and simulated times are therefore not compared.",
           "يحتاج PID إلى قياس زاوية السيرفو 2 ليعمل على العتاد. النموذج الأولي لا ينفذ PID، لذا لم تُقس استجابته الزمنية ولا تُقارن الأزمنة."),
    ]
    st.markdown("\n".join(f"- {p_}" for p_ in pts))
    st.dataframe(discussion_table(), hide_index=True, width="stretch")
    st.caption(tr("'Not Measured' means no measurement exists for that quantity; it is never shown as zero.",
                  "'Not Measured' تعني عدم وجود قياس لهذه الكمية؛ لا تُعرض صفراً أبداً."))
