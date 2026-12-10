"""00 / SYSTEM OVERVIEW: landing page.

Numerical source: data/closed loop test.xlsx only (Scan Data + Target Events).
Every derived number is computed here from those cells; nothing is typed in.
Firmware constants quoted in the text come from firmware/RASID_CLOSED_LOOP.ino.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from rasid import data_io, servo_error as se, servo_tests as stt, ui
from rasid.i18n import tr
from rasid.theme import CREAM, GOLD, MUTED, PANEL, SRC_COLORS

EXP = SRC_COLORS["EXPERIMENTAL"]
INVALID = "#c9655a"


@st.cache_data
def _load():
    scans = data_io.load_closed_loop_scans()
    events = data_io.load_closed_loop_events()
    for c in ("record", "angle", "distance"):
        scans[c] = pd.to_numeric(scans[c], errors="coerce")
    for c in ("event_no", "scan_record", "distance_cm", "detected_angle", "initial_servo2",
              "corrected_angle", "final_servo2"):
        events[c] = pd.to_numeric(events[c], errors="coerce")
    return scans, events


def correction_table(ev: pd.DataFrame) -> pd.DataFrame:
    """Δθ = θcorr − θinit ; e = θcorr − θfinal ; Corr% = Δθ/θinit·100 (θinit ≠ 0)."""
    t = ev[["event_no", "distance_cm", "detected_angle", "initial_servo2", "corrected_angle", "final_servo2"]].copy()
    t["delta_theta"] = t["corrected_angle"] - t["initial_servo2"]
    t["final_error"] = t["corrected_angle"] - t["final_servo2"]
    t["correction_pct"] = np.where(t["initial_servo2"] != 0, t["delta_theta"] / t["initial_servo2"] * 100, np.nan)
    return t


# ------------------------------------------------------------------ diagrams
def _functional_svg() -> str:
    stages = [
        (("Automatic", "Scan"), tr("Servo 1 · D5", "سيرفو 1 · D5"), "servo",
         "Servo 1 steps 0°→180°→0° in 10° steps every 250 ms (SCAN_STEP, SCAN_INTERVAL_MS)."),
        (("Ultrasonic", "Measurement"), "HC-SR04 · D2/D3", "sonar",
         "TRIG pulse 10 µs, pulseIn(ECHO, 25 ms timeout); distance = t·0.0343/2 cm, −1 if no echo."),
        (("Target", "Detection"), "0 < d ≤ 15 cm", "decision",
         "A target is declared when 0 < distance ≤ DETECTION_MAX_CM (15 cm). Scanner pauses."),
        (("Angle", "Identification"), "θd = scan angle", "angle",
         "detectedAngle = current scan angle; Servo 2 is first commanded to θd."),
        (("Servo Angle", "Correction"), "θd + 8.7083° (rounded)", "sum",
         "After 1000 ms: correctedAngle = constrain(round(θd + 8.7083), 0, 180)."),
        (("Final Servo", "Position"), tr("Servo 2 · D6", "سيرفو 2 · D6"), "target",
         "Servo 2 is commanded to the corrected angle ('Final Servo 2 Angle' in the log)."),
        (("Auto Scanning", "Resumes"), "+500 ms", "loop",
         "After RESUME_DELAY_MS (500 ms) the state machine returns to SCANNING."),
    ]
    W, bw, bh, gap, y0 = 1260, 150, 166, 31, 20
    parts = [f'<svg viewBox="0 0 {W} 250" xmlns="http://www.w3.org/2000/svg" font-family="Inter, Segoe UI, sans-serif">',
             f'<defs><marker id="ah" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto">'
             f'<path d="M0,0 L10,4 L0,8 z" fill="{GOLD}"/></marker></defs>']
    for i, (name, sub, sym, tip) in enumerate(stages):
        x = 12 + i * (bw + gap)
        cx, cy = x + bw / 2, y0 + 48
        parts.append(f'<g class="blk"><title>{ui.esc(" ".join(name))}: {ui.esc(tip)}</title>'
                     f'<rect x="{x}" y="{y0}" width="{bw}" height="{bh}" rx="8" fill="{PANEL}" stroke="#6b5537" stroke-width="1.5"/>'
                     f'<text x="{x + 10}" y="{y0 + 18}" fill="{GOLD}" font-size="12" font-family="monospace">{i + 1:02d}</text>')
        parts.append(_symbol(sym, cx, cy))
        for k, ln in enumerate(name):
            parts.append(f'<text x="{cx}" y="{y0 + 100 + k * 19}" fill="{CREAM}" font-size="16" font-weight="700" text-anchor="middle">{ui.esc(ln)}</text>')
        parts.append(f'<text x="{cx}" y="{y0 + 152}" fill="{MUTED}" font-size="12.5" text-anchor="middle">{ui.esc(sub)}</text></g>')
        if i < len(stages) - 1:
            parts.append(f'<line x1="{x + bw + 2}" y1="{y0 + bh / 2}" x2="{x + bw + gap - 3}" y2="{y0 + bh / 2}" '
                         f'stroke="{GOLD}" stroke-width="2" marker-end="url(#ah)"/>')
    xl = 12 + 6 * (bw + gap) + bw / 2
    xf = 12 + bw / 2
    yb = y0 + bh
    parts.append(f'<path d="M{xl},{yb} L{xl},{yb + 45} L{xf},{yb + 45} L{xf},{yb + 6}" fill="none" stroke="{GOLD}" '
                 f'stroke-width="2" stroke-dasharray="6 4" marker-end="url(#ah)"/>')
    parts.append(f'<text x="{(xl + xf) / 2}" y="{yb + 36}" fill="{MUTED}" font-size="13" text-anchor="middle">'
                 + ui.esc(tr("cycle repeats: scanning continues from the same scan angle",
                             "تتكرر الدورة: يستمر المسح من زاوية المسح نفسها")) + "</text></svg>")
    return "".join(parts)


def _symbol(kind: str, cx: float, cy: float) -> str:
    s = f'stroke="{CREAM}" stroke-width="1.8" fill="none"'
    if kind == "servo":   # motor symbol: circle with M + sweep arc
        return (f'<circle cx="{cx}" cy="{cy}" r="17" {s}/><text x="{cx}" y="{cy + 5}" fill="{CREAM}" font-size="14" '
                f'text-anchor="middle" font-weight="700">M</text><path d="M{cx - 26},{cy + 4} A26,26 0 0 1 {cx + 26},{cy + 4}" '
                f'stroke="{GOLD}" stroke-width="1.6" fill="none"/>')
    if kind == "sonar":   # two transducers + waves
        return (f'<circle cx="{cx - 14}" cy="{cy}" r="9" {s}/><circle cx="{cx + 14}" cy="{cy}" r="9" {s}/>'
                f'<path d="M{cx - 8},{cy - 20} q8,-6 16,0 M{cx - 13},{cy - 27} q13,-9 26,0" stroke="{GOLD}" stroke-width="1.6" fill="none"/>')
    if kind == "decision":
        return (f'<path d="M{cx},{cy - 20} L{cx + 24},{cy} L{cx},{cy + 20} L{cx - 24},{cy} z" {s}/>'
                f'<text x="{cx}" y="{cy + 5}" fill="{GOLD}" font-size="13" text-anchor="middle">≤?</text>')
    if kind == "angle":
        return (f'<path d="M{cx - 22},{cy + 14} L{cx + 22},{cy + 14} M{cx - 22},{cy + 14} L{cx + 12},{cy - 16}" {s}/>'
                f'<path d="M{cx - 4},{cy + 14} A18,18 0 0 0 {cx - 8},{cy + 2}" stroke="{GOLD}" stroke-width="1.8" fill="none"/>'
                f'<text x="{cx + 6}" y="{cy + 9}" fill="{GOLD}" font-size="12">θ</text>')
    if kind == "sum":
        return (f'<circle cx="{cx}" cy="{cy}" r="17" {s}/><text x="{cx}" y="{cy + 6}" fill="{GOLD}" font-size="18" '
                f'text-anchor="middle">Σ</text>')
    if kind == "target":
        return (f'<circle cx="{cx}" cy="{cy}" r="16" {s}/><circle cx="{cx}" cy="{cy}" r="7" stroke="{GOLD}" stroke-width="1.8" fill="none"/>'
                f'<path d="M{cx - 22},{cy} L{cx + 22},{cy} M{cx},{cy - 22} L{cx},{cy + 22}" stroke="{CREAM}" stroke-width="1"/>')
    return (f'<path d="M{cx + 16},{cy - 6} A17,17 0 1 1 {cx + 6},{cy - 16}" {s}/>'
            f'<path d="M{cx + 2},{cy - 22} L{cx + 9},{cy - 16} L{cx + 1},{cy - 10}" stroke="{GOLD}" stroke-width="1.8" fill="none"/>')


def _control_svg() -> str:
    c = CREAM
    p = []
    p.append('<svg viewBox="0 0 1180 285" xmlns="http://www.w3.org/2000/svg" font-family="Inter, Segoe UI, sans-serif">')
    p.append(f'<defs><marker id="ah2" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto">'
             f'<path d="M0,0 L10,4 L0,8 z" fill="{GOLD}"/></marker>'
             f'<marker id="ah3" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto">'
             f'<path d="M0,0 L10,4 L0,8 z" fill="{MUTED}"/></marker></defs>')
    y = 95
    # input
    p.append(f'<text x="20" y="{y - 14}" fill="{c}" font-size="15" font-weight="700">{ui.esc(tr("Desired / commanded", "المطلوب / المأمور"))}</text>')
    p.append(f'<text x="20" y="{y + 26}" fill="{MUTED}" font-size="12.5">{ui.esc(tr("θd = detected scan angle", "θd = زاوية الاكتشاف"))}</text>')
    p.append(f'<line x1="20" y1="{y}" x2="232" y2="{y}" stroke="{GOLD}" stroke-width="2" marker-end="url(#ah2)"/>')
    # summing junction
    p.append(f'<g class="blk"><title>{ui.esc(tr("Error: e = θd − θ (conceptual: θ is not measured in the current build)", "الخطأ: e = θd − θ (تصوري)"))}</title>'
             f'<circle cx="255" cy="{y}" r="22" fill="{PANEL}" stroke="{c}" stroke-width="1.8"/>'
             f'<text x="255" y="{y + 6}" fill="{GOLD}" font-size="18" text-anchor="middle">Σ</text></g>'
             f'<text x="222" y="{y - 12}" fill="{c}" font-size="14">+</text><text x="262" y="{y + 42}" fill="{c}" font-size="16">−</text>')
    p.append(f'<line x1="277" y1="{y}" x2="388" y2="{y}" stroke="{GOLD}" stroke-width="2" marker-end="url(#ah2)"/>'
             f'<text x="332" y="{y - 10}" fill="{MUTED}" font-size="14" text-anchor="middle">e</text>')
    blocks = [
        (390, tr("Position Error /", "خطأ الموضع /"), tr("Correction Logic", "منطق التصحيح"), "Arduino UNO",
         tr("Implemented today: θcmd = constrain(round(θd + 8.7083°), 0, 180), a fixed offset with no measured θ.",
            "المنفذ حالياً: إزاحة ثابتة دون قياس θ.")),
        (650, tr("Servo", "تشغيل"), tr("Actuation", "السيرفو"), "SG90 Servo 2 · D6 (PWM)",
         tr("Servo 2 receives the PWM angle command; its internal potentiometer loop is inside the servo and not readable by the Arduino.",
            "السيرفو 2 يستقبل أمر الزاوية؛ حلقته الداخلية غير مقروءة من الأردوينو.")),
    ]
    for x, l1, l2, hw, tip in blocks:
        p.append(f'<g class="blk"><title>{ui.esc(tip)}</title><rect x="{x}" y="{y - 45}" width="200" height="90" rx="8" '
                 f'fill="{PANEL}" stroke="#6b5537" stroke-width="1.5"/>'
                 f'<text x="{x + 100}" y="{y - 12}" fill="{c}" font-size="17" font-weight="700" text-anchor="middle">{ui.esc(l1)}</text>'
                 f'<text x="{x + 100}" y="{y + 6}" fill="{c}" font-size="17" font-weight="700" text-anchor="middle">{ui.esc(l2)}</text>'
                 f'<text x="{x + 100}" y="{y + 30}" fill="{MUTED}" font-size="12.5" text-anchor="middle">{ui.esc(hw)}</text></g>')
    p.append(f'<line x1="590" y1="{y}" x2="648" y2="{y}" stroke="{GOLD}" stroke-width="2" marker-end="url(#ah2)"/>'
             f'<text x="619" y="{y - 10}" fill="{MUTED}" font-size="14" text-anchor="middle">θcmd</text>')
    p.append(f'<line x1="850" y1="{y}" x2="1040" y2="{y}" stroke="{GOLD}" stroke-width="2" marker-end="url(#ah2)"/>')
    p.append(f'<text x="1050" y="{y - 6}" fill="{c}" font-size="15" font-weight="700">{ui.esc(tr("Actual angular", "الموضع الزاوي"))}</text>'
             f'<text x="1050" y="{y + 11}" fill="{c}" font-size="15" font-weight="700">{ui.esc(tr("position θ", "الفعلي θ"))}</text>')
    # feedback (dashed, conceptual)
    p.append(f'<g class="blk"><title>{ui.esc(tr("Conceptual feedback path. No Servo 2 angle sensor (encoder, AS5600, pot read-back) exists in the documented build, so this signal is not measured.", "مسار تغذية راجعة تصوري؛ لا يوجد حساس زاوية للسيرفو 2."))}</title>'
             f'<path d="M945,{y} L945,{y + 120} L255,{y + 120} L255,{y + 26}" fill="none" stroke="{MUTED}" stroke-width="2" '
             f'stroke-dasharray="7 5" marker-end="url(#ah3)"/>'
             f'<rect x="440" y="{y + 101}" width="380" height="40" rx="5" fill="#211d1a" stroke="{MUTED}" stroke-dasharray="4 3"/>'
             f'<text x="630" y="{y + 118}" fill="{c}" font-size="14" text-anchor="middle" font-weight="700">'
             f'{ui.esc(tr("Position feedback (CONCEPTUAL)", "تغذية راجعة للموضع (تصوري)"))}</text>'
             f'<text x="630" y="{y + 134}" fill="{MUTED}" font-size="12" text-anchor="middle">'
             f'{ui.esc(tr("no Servo 2 angle sensor in the documented build", "لا يوجد حساس زاوية للسيرفو 2"))}</text></g>')
    p.append(f'<text x="20" y="{y + 178}" fill="{MUTED}" font-size="13">'
             + ui.esc(tr("Confirmed hardware/signals: Arduino UNO, HC-SR04 distance (D2/D3), Servo 1 PWM (D5), Servo 2 PWM (D6), serial log at 115200 baud. "
                         "Dashed = not physically implemented.",
                         "العتاد المؤكد: Arduino UNO و HC-SR04 وإشارات PWM للسيرفو 1 و2 وسجل تسلسلي. الخط المتقطع غير منفذ فعلياً."))
             + "</text></svg>")
    return "".join(p)


# ------------------------------------------------------------------ charts
def _with_status(fig_rows_title: str, x, y_valid, x_invalid, xt, yt, title, mode="markers", height=420):
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.84, 0.16], vertical_spacing=0.04)
    fig.add_trace(go.Scatter(x=x, y=y_valid, mode=mode, name=tr("Recorded distance (cm)", "المسافة المسجلة (سم)"),
                             line=dict(color=EXP, width=1.6), connectgaps=False,
                             marker=dict(size=8, color=EXP, line=dict(color=PANEL, width=1.5)),
                             hovertemplate=f"{xt}: %{{x}}<br>{yt}: %{{y:.2f}}<extra></extra>"), row=1, col=1)
    fig.add_trace(go.Scatter(x=x_invalid, y=[0] * len(x_invalid), mode="markers",
                             name=tr("Status −1: no echo (not a distance)", "الحالة −1: لا صدى (ليست مسافة)"),
                             marker=dict(symbol="line-ns-open", size=14, color=INVALID, line=dict(width=2.5)),
                             hovertemplate=f"{xt}: %{{x}}<br>" + tr("recorded value −1 → invalid / no echo", "القيمة −1 ← غير صالحة") + "<extra></extra>"),
                  row=2, col=1)
    fig.update_yaxes(title_text=yt, row=1, col=1, rangemode="tozero")
    fig.update_yaxes(showticklabels=False, showgrid=False, zeroline=False, title_text=tr("status", "الحالة"), row=2, col=1)
    fig.update_xaxes(title_text=xt, row=2, col=1)
    fig.update_layout(title=title, height=height, legend=dict(orientation="h", y=-0.22, yanchor="top"),
                      margin=dict(b=70))
    return fig


def _xy(x, y, xt, yt, title, mode="lines+markers", height=340, extra=None, hover_names=None):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode=mode, name=yt, line=dict(color=EXP, width=2),
                             marker=dict(size=10, color=EXP, line=dict(color=PANEL, width=1.5)),
                             text=hover_names, hovertemplate=f"{xt}: %{{x}}<br>{yt}: %{{y}}" +
                             ("<br>%{text}" if hover_names is not None else "") + "<extra></extra>"))
    for t in extra or []:
        fig.add_trace(t)
    fig.update_layout(title=title, height=height, xaxis_title=xt, yaxis_title=yt, showlegend=True)
    return fig


# ------------------------------------------------------------------ page
def render() -> None:
    scans, ev = _load()
    src_name = data_io.CLOSED_LOOP_XLSX.name

    # 1 · Introduction
    ui.header(tr("00 / System overview", "00 / نظرة عامة على النظام"),
              "RASID – Smart Radar Control System · راصد",
              tr("An Arduino UNO scans a 0–180° field with an ultrasonic sensor on a servo, detects a nearby target, "
                 "identifies its angle and points a second servo at it with an angle correction, then resumes scanning.",
                 "يمسح Arduino UNO مجالاً من 0 إلى 180° بحساس فوق صوتي على سيرفو، ويكتشف الهدف القريب ويحدد زاويته ويوجه سيرفو ثانياً "
                 "نحوه مع تصحيح للزاوية، ثم يستأنف المسح."))
    steps = [
        (tr("Automatic angular scanning", "المسح الزاوي التلقائي"), tr("Servo 1 sweeps 0°↔180° in 10° steps.", "السيرفو 1 يمسح بخطوات 10°.")),
        (tr("Ultrasonic distance", "قياس المسافة فوق الصوتي"), tr("HC-SR04 echo time → distance (cm); −1 = no echo.", "زمن الصدى ← المسافة؛ −1 = لا صدى.")),
        (tr("Target detection & angle", "اكتشاف الهدف والزاوية"), tr("0 < d ≤ 15 cm stops the scan; θd is stored.", "0 < d ≤ 15 سم يوقف المسح وتُحفظ θd.")),
        (tr("Servo angular correction", "تصحيح زاوية السيرفو"), tr("Servo 2 → θd, then → round(θd + 8.7083°).", "السيرفو 2 ← θd ثم ← round(θd + 8.7083°).")),
        (tr("Scanning resumes", "استئناف المسح"), tr("After 1.0 s + 0.5 s the sweep continues.", "بعد 1.0 + 0.5 ث يستأنف المسح.")),
    ]
    cols = st.columns(5)
    for i, (c, (h, d)) in enumerate(zip(cols, steps)):
        c.markdown(f'<div class="rs-step"><div class="rs-card-label">{i + 1:02d}</div><h5>{ui.esc(h)}</h5><p>{ui.esc(d)}</p></div>',
                   unsafe_allow_html=True)
    st.caption(tr("Operating values above are the constants in firmware/RASID_CLOSED_LOOP.ino.",
                  "القيم أعلاه هي الثوابت في البرنامج الثابت RASID_CLOSED_LOOP.ino."))

    # 1b · Objectives
    ui.section(tr("Project objectives", "أهداف المشروع"))
    objs = [
        tr("Scan a 0–180° field automatically and measure target distance with an ultrasonic sensor.",
           "مسح مجال 0–180° تلقائياً وقياس مسافة الهدف بحساس فوق صوتي."),
        tr("Detect a target inside the detection threshold and identify its angle.", "اكتشاف هدف داخل حد الاكتشاف وتحديد زاويته."),
        tr("Point a second servo (Servo 2) at the detected angle and compensate its measured angular error.",
           "توجيه السيرفو الثاني نحو الزاوية المكتشفة وتعويض خطئه الزاوي المقاس."),
        tr("Quantify servo accuracy experimentally (calibration and correction tests).", "قياس دقة السيرفو تجريبياً (اختبارات المعايرة والتصحيح)."),
        tr("Model Servo 2 and compare P, PI, PD and PID controllers by control system simulation (MATLAB).",
           "نمذجة السيرفو 2 ومقارنة متحكمات P وPI وPD وPID بمحاكاة نظام التحكم (MATLAB)."),
    ]
    st.markdown("\n".join(f"{i + 1}. {o}" for i, o in enumerate(objs)))

    # 1c · Hardware
    ui.section(tr("Hardware components & functions", "المكونات المادية ووظائفها"))
    ui.src_line("RAW", tr("Pins and constants: firmware/RASID_CLOSED_LOOP.ino · SG90 ratings: 'RASID Transfer Function.pdf' (datasheet values).",
                          "المنافذ والثوابت من البرنامج الثابت · قيم SG90 من ملف دالة التحويل (من ورقة البيانات)."))
    hw = pd.DataFrame([
        {tr("Component", "المكوّن"): "Arduino UNO", tr("Connection", "التوصيل"): tr("USB serial, 115200 baud", "USB تسلسلي، 115200 baud"),
         tr("Function", "الوظيفة"): tr("Runs the scan / detect / correct logic and streams log lines to the dashboard.",
                                       "يشغّل منطق المسح والاكتشاف والتصحيح ويرسل السجلات إلى لوحة التحكم.")},
        {tr("Component", "المكوّن"): "SG90 servo · Servo 1 (scanner)", tr("Connection", "التوصيل"): "D5",
         tr("Function", "الوظيفة"): tr("Carries the ultrasonic sensor and sweeps 0°↔180° in 10° steps.", "يحمل الحساس ويمسح 0°↔180° بخطوات 10°.")},
        {tr("Component", "المكوّن"): "SG90 servo · Servo 2 (pointer)", tr("Connection", "التوصيل"): "D6",
         tr("Function", "الوظيفة"): tr("Turns to the detected angle, then to the corrected angle (fixed offset).",
                                       "يتجه إلى الزاوية المكتشفة ثم إلى الزاوية المصححة (إزاحة ثابتة).")},
        {tr("Component", "المكوّن"): "HC-SR04 ultrasonic sensor", tr("Connection", "التوصيل"): "TRIG D2 · ECHO D3",
         tr("Function", "الوظيفة"): tr("Echo time → distance (cm); −1 is logged when no echo returns (status, not a distance).",
                                       "زمن الصدى ← المسافة؛ −1 عند عدم وجود صدى (حالة وليست مسافة).")},
        {tr("Component", "المكوّن"): tr("PC dashboard (this website)", "لوحة التحكم (هذا الموقع)"), tr("Connection", "التوصيل"): "PySerial",
         tr("Function", "الوظيفة"): tr("Live monitoring, recorded-data playback, analysis, simulation and report export.",
                                       "المراقبة المباشرة وتشغيل البيانات المسجلة والتحليل والمحاكاة وتصدير التقارير.")},
    ])
    st.dataframe(hw, hide_index=True, width="stretch")
    st.caption(tr("SG90 ratings used by the model (datasheet, as quoted in the PDF): stall torque 1.8 kgf·cm at 4.8 V, speed 0.1 s/60°. "
                  "No other hardware specification is stated here.",
                  "قيم SG90 المستخدمة في النموذج (من ورقة البيانات كما في الملف): عزم التوقف 1.8 kgf·cm عند 4.8 V، السرعة 0.1 s/60°."))

    # 2 · Data source
    ui.section(tr("Data source & methodology", "مصدر البيانات والمنهجية"))
    n_inv = int((scans["distance"] == -1).sum())
    ui.note(tr(
        f"<b>{ui.esc(src_name)}</b> is the only source of experimental numbers on this page. "
        f"<b>Scan Data</b>: Record, Scan angle (°), Distance (cm), {len(scans)} records. "
        f"<b>Target Events</b>: Event, Scan record, Distance, Detected angle, Initial / Corrected / Final servo 2 angle, "
        f"Log messages, {len(ev)} events. Values are read as stored; every derived quantity is computed from them. "
        f"{n_inv} distance readings are −1 (the firmware's no-echo status) and are shown as status markers, never as distances. "
        "No values from the presentation poster are used.",
        f"<b>{ui.esc(src_name)}</b> هو المصدر الوحيد للأرقام التجريبية في هذه الصفحة: {len(scans)} سجل مسح و{len(ev)} أحداث. "
        f"القيم تُقرأ كما هي وكل كمية مشتقة تُحسب منها. {n_inv} قراءة تساوي −1 (لا صدى) وتظهر كعلامات حالة وليست مسافات."))

    # 3 · Functional block diagram
    ui.section(tr("System architecture · functional block diagram", "معمارية النظام · المخطط الوظيفي"))
    st.markdown(f'<div class="rs-diagram">{_functional_svg()}</div>', unsafe_allow_html=True)
    st.caption(tr("Hover a block for the firmware detail behind it.", "مرّر المؤشر على أي كتلة لعرض تفاصيلها."))

    # 4 · Control block diagram
    ui.section(tr("Closed-loop control block diagram", "مخطط التحكم بالحلقة المغلقة"))
    ui.src_line("CONCEPTUAL", tr("Conceptual representation of the intended position loop. The feedback path is not "
                                 "physically implemented: the current firmware applies a fixed offset (feed-forward).",
                                 "تمثيل تصوري لحلقة الموضع. مسار التغذية الراجعة غير منفذ فعلياً؛ البرنامج الحالي يطبق إزاحة ثابتة."))
    st.markdown(f'<div class="rs-diagram">{_control_svg()}</div>', unsafe_allow_html=True)

    ui.section(tr("Open-loop and closed-loop concepts", "مفهوما الحلقة المفتوحة والمغلقة"))
    c1, c2 = st.columns(2)
    c1.markdown('<div class="rs-step"><h5>' + ui.esc(tr("Open loop", "الحلقة المفتوحة")) + "</h5><p>" + ui.esc(tr(
        "The command is sent to the servo and the output is not measured or fed back. Errors in the servo (dead band, gear play, "
        "calibration offset) remain in the output. RASID's scan sweep and its Servo 2 correction (a fixed offset added to the "
        "command, i.e. feed-forward compensation) work this way.",
        "يُرسل الأمر إلى السيرفو دون قياس المخرج أو إعادته. تبقى أخطاء السيرفو في المخرج. المسح وتصحيح السيرفو 2 (إزاحة ثابتة "
        "تضاف للأمر، أي تعويض أمامي) يعملان بهذه الطريقة.")) + "</p></div>", unsafe_allow_html=True)
    c2.markdown('<div class="rs-step"><h5>' + ui.esc(tr("Closed loop", "الحلقة المغلقة")) + "</h5><p>" + ui.esc(tr(
        "The output is measured and compared with the reference; a controller C(s) acts on the error e = θd − θ. In RASID the "
        "outer target-tracking loop is closed through detection events, and the P / PI / PD / PID position loop is studied in "
        "the Control System Analysis & Simulation page (model calculations, not implemented on the prototype).",
        "يُقاس المخرج ويقارن بالمرجع ويعمل المتحكم C(s) على الخطأ. في راصد تُغلق حلقة تتبع الهدف عبر أحداث الاكتشاف، "
        "وتُدرس حلقة الموضع P / PI / PD / PID في صفحة تحليل نظام التحكم والمحاكاة (حسابات نموذج، غير منفذة على النموذج الأولي).")) +
        "</p></div>", unsafe_allow_html=True)

    # 5 · Raw scan data
    ui.section(tr("Experimental results · scan data", "النتائج التجريبية · بيانات المسح"))
    ui.src_line("RAW", f"{src_name} · Scan Data · {len(scans)} " + tr("records", "سجل"))
    valid = scans[scans["distance"] != -1]
    inv = scans[scans["distance"] == -1]
    ui.cards([
        (tr("Scan records", "سجلات المسح"), str(len(scans)), tr("all rows imported", "كل الصفوف")),
        (tr("Distance readings", "قراءات المسافة"), str(len(valid)), tr("recorded values ≠ −1", "قيم ≠ −1")),
        (tr("Status −1 (no echo)", "الحالة −1 (لا صدى)"), str(len(inv)), tr("kept as status, not distance", "تبقى حالة")),
        (tr("Angle range", "مدى الزاوية"), f"{scans['angle'].min():.0f}°–{scans['angle'].max():.0f}°",
         tr(f"distance {valid['distance'].min():.2f}–{valid['distance'].max():.2f} cm", f"المسافة {valid['distance'].min():.2f}–{valid['distance'].max():.2f} سم")),
    ])
    st.write("")
    ang_t, dist_t, rec_t = tr("Scan angle (°)", "زاوية المسح (°)"), tr("Measured distance (cm)", "المسافة المقاسة (سم)"), tr("Scan record (#)", "رقم السجل")
    ui.plot(_with_status("", valid["angle"], valid["distance"], inv["angle"], ang_t, dist_t,
                         tr("1 · Scan angle vs measured distance", "1 · زاوية المسح مقابل المسافة المقاسة")), key="ov_g1")
    a, b = st.columns(2)
    with a:
        ui.plot(_xy(scans["record"], scans["angle"], rec_t, ang_t,
                    tr("2 · Scan record vs scan angle", "2 · رقم السجل مقابل زاوية المسح"), height=400), key="ov_g2")
    with b:
        dist_line = scans["distance"].where(scans["distance"] != -1)  # gaps at −1, never zero
        ui.plot(_with_status("", scans["record"], dist_line, inv["record"], rec_t, dist_t,
                             tr("3 · Scan record vs measured distance", "3 · رقم السجل مقابل المسافة"),
                             mode="lines+markers", height=400), key="ov_g3")
    with st.expander(tr(f"Raw Scan Data table ({len(scans)} rows, as recorded)", f"جدول بيانات المسح الخام ({len(scans)} صف)")):
        st.dataframe(scans, hide_index=True)

    # 6 · Target events
    ui.section(tr("Target detection analysis", "تحليل اكتشاف الهدف"))
    ui.src_line("RAW", f"{src_name} · Target Events · {len(ev)} " + tr("events", "أحداث"))
    tbl = ev[["event_no", "distance_cm", "detected_angle", "initial_servo2", "corrected_angle", "final_servo2"]].rename(columns={
        "event_no": tr("Event", "الحدث"), "distance_cm": tr("Distance (cm)", "المسافة (سم)"),
        "detected_angle": tr("Detected angle (°)", "الزاوية المكتشفة (°)"), "initial_servo2": tr("Initial servo (°)", "السيرفو الابتدائي (°)"),
        "corrected_angle": tr("Corrected angle (°)", "الزاوية المصححة (°)"), "final_servo2": tr("Final servo (°)", "السيرفو النهائي (°)")})
    st.dataframe(tbl, hide_index=True)
    ev_t = tr("Event (#)", "الحدث")
    a, b = st.columns(2)
    with a:
        ui.plot(_xy(ev["event_no"], ev["detected_angle"], ev_t, tr("Detected angle (°)", "الزاوية المكتشفة (°)"),
                    tr("1 · Detected angle vs event", "1 · الزاوية المكتشفة مقابل الحدث"),
                    hover_names=[f"scan record {r}" for r in ev["scan_record"]]), key="ov_e1")
    with b:
        lo, hi = float(ev["initial_servo2"].min()) - 10, float(ev["final_servo2"].max()) + 10
        ref = go.Scatter(x=[lo, hi], y=[lo, hi], mode="lines", name=tr("Reference: final = initial", "مرجع: النهائي = الابتدائي"),
                         line=dict(color=MUTED, width=1, dash="dot"), hoverinfo="skip")
        ui.plot(_xy(ev["initial_servo2"], ev["final_servo2"], tr("Initial servo 2 angle (°)", "زاوية السيرفو 2 الابتدائية (°)"),
                    tr("Final servo 2 angle (°)", "زاوية السيرفو 2 النهائية (°)"),
                    tr("2 · Initial vs final servo angle", "2 · الزاوية الابتدائية مقابل النهائية"), mode="markers", extra=[ref],
                    hover_names=[f"event {e}" for e in ev["event_no"]]), key="ov_e2")
    a, b = st.columns(2)
    with a:
        ui.plot(_xy(ev["detected_angle"], ev["distance_cm"], tr("Detected angle (°)", "الزاوية المكتشفة (°)"),
                    tr("Distance (cm)", "المسافة (سم)"), tr("3 · Distance vs detected angle", "3 · المسافة مقابل الزاوية المكتشفة"),
                    mode="markers", hover_names=[f"event {e}" for e in ev["event_no"]]), key="ov_e3")
    ct_ = correction_table(ev)
    with b:
        fig = go.Figure(go.Bar(x=ct_["event_no"], y=ct_["delta_theta"], marker_color=EXP, width=0.5,
                               marker_line=dict(color=PANEL, width=2), name="Δθ = θcorr − θinit (°)",
                               hovertemplate=tr("Event", "الحدث") + " %{x}: Δθ = %{y}°<extra></extra>"))
        fig.update_layout(title=tr("4 · Servo correction vs event", "4 · تصحيح السيرفو مقابل الحدث"), height=340,
                          xaxis=dict(title=ev_t, dtick=1), yaxis_title="Δθ (°)", showlegend=True)
        ui.plot(fig, key="ov_e4")

    # 7 · Correction equations
    ui.section(tr("Closed-loop correction equations", "معادلات التصحيح"))
    ui.src_line("CALCULATED", tr(f"Computed from the {len(ev)} Target Events rows.", f"محسوبة من {len(ev)} صفوف الأحداث."))
    dth = ct_["delta_theta"]
    pct = ct_["correction_pct"].dropna()
    std = float(dth.std(ddof=1)) if len(dth) > 1 else float("nan")
    eqs = [
        (r"\Delta\theta = \theta_{corrected} - \theta_{initial}",
         ", ".join(f"{v:g}" for v in dth) + " °",
         tr("Every event adds the same correction: the firmware's fixed offset round(8.7083°) = 9°.",
            "كل حدث يضيف التصحيح نفسه: الإزاحة الثابتة round(8.7083°) = 9°.")),
        (r"e = \theta_{corrected} - \theta_{final}",
         ", ".join(f"{v:g}" for v in ct_["final_error"]) + " °",
         tr("Zero by construction: 'Final servo 2 angle' is the commanded value the firmware prints, not a measured "
            "position. It confirms the command was sent, not that Servo 2 reached it.",
            "صفر بحكم التعريف: الزاوية النهائية قيمة مأمورة وليست موضعاً مقاساً.")),
        (r"\text{Corr}\,(\%) = \frac{\Delta\theta}{\theta_{initial}}\times 100",
         ", ".join(f"{v:.2f}" for v in ct_["correction_pct"]) + " %",
         tr(f"Computed only where θ_initial ≠ 0 (all {len(pct)} events). Range {pct.min():.2f}–{pct.max():.2f} %: a constant offset is a larger fraction of small angles.",
            f"المدى {pct.min():.2f}–{pct.max():.2f} %: الإزاحة الثابتة نسبة أكبر من الزوايا الصغيرة.")),
        (r"\overline{\Delta\theta} = \frac{\sum \Delta\theta}{n}",
         f"{dth.sum():g} / {len(dth)} = {dth.mean():.4g} °",
         tr("Average correction applied per detection.", "متوسط التصحيح لكل اكتشاف.")),
        (r"s_{\Delta\theta} = \sqrt{\frac{\sum(\Delta\theta-\overline{\Delta\theta})^2}{n-1}}",
         f"{std:.4g} °",
         tr("Sample standard deviation. Zero spread: the correction does not adapt to angle or distance.",
            "الانحراف المعياري للعينة. لا تشتت: التصحيح لا يتكيف مع الزاوية أو المسافة.")),
    ]
    for latex, res, interp in eqs:
        c1, c2, c3 = st.columns([1.3, 0.8, 1.6], vertical_alignment="center")
        with c1:
            st.latex(latex)
        c2.markdown(f'<div class="rs-card-value" style="font-size:1.15rem">{ui.esc(res)}</div>', unsafe_allow_html=True)
        c3.caption(interp)
    with st.expander(tr("Per-event calculation table", "جدول الحساب لكل حدث"), expanded=True):
        st.dataframe(ct_.rename(columns={"delta_theta": "Δθ (°)", "final_error": "e (°)", "correction_pct": "Correction (%)"}).round(4),
                     hide_index=True)

    # 8 · Controller methodology
    ui.section(tr("Controller methodology (control system simulation)", "منهجية المتحكم (محاكاة نظام التحكم)"))
    ui.src_line("THEORETICAL", tr("Organised as: identification → model → architecture → P, PI, PD, PID → comparison → selection. "
                                  "Gains are the approved MATLAB values; nothing here is a hardware measurement.",
                                  "الكسوب هي قيم MATLAB المعتمدة؛ لا شيء هنا قياس على العتاد."))
    REQ = ui.src("REQUIRED")
    OK = ui.src("AVAILABLE")
    method = [
        ("1 · " + tr("System identification", "تعريف النظام"), REQ,
         tr("Still needs a Servo 2 step test with the actual angle measured over time (e.g. pot read-back or AS5600). "
            "The workbooks log commands and discrete events only.", "يحتاج اختبار خطوة للسيرفو 2 مع قياس الزاوية الفعلية عبر الزمن.")),
        ("2 · " + tr("Mathematical model", "النموذج الرياضي"), OK,
         tr("G(s) = 625/(s² + 25s + 625), unity feedback ('RASID Transfer Function.pdf' and the MATLAB script).",
            "G(s) = 625/(s² + 25s + 625) بتغذية راجعة أحادية.")),
        ("3 · " + tr("Open- and closed-loop architecture", "معمارية الحلقة المفتوحة والمغلقة"), OK,
         tr("Shown above: the prototype uses open-loop feed-forward correction; the position loop is studied in simulation.",
            "موضحة أعلاه: النموذج الأولي يستخدم تصحيحاً أمامياً؛ حلقة الموضع تُدرس بالمحاكاة.")),
        ("4 · " + tr("P controller", "متحكم P"), OK,
         tr("Kp = 1.5363 (MATLAB). Fails overshoot and steady-state error requirements.", "Kp = 1.5363. لا يحقق التجاوز وخطأ الحالة المستقرة.")),
        ("5 · " + tr("PI controller", "متحكم PI"), OK,
         tr("Kp = 0.54738, Ki = 14.22 (MATLAB). Removes steady-state error; overshoot above 5 %.", "يزيل خطأ الحالة المستقرة؛ التجاوز فوق 5%.")),
        ("6 · " + tr("PD controller", "متحكم PD"), OK,
         tr("Kp = 58.739, Kd = 0.3248 (MATLAB). Fast, but overshoot and steady-state error fail.", "سريع لكن لا يحقق التجاوز وخطأ الحالة المستقرة.")),
        ("7 · " + tr("PID controller", "متحكم PID"), OK,
         tr("Kp = 2.0951, Ki = 29.801, Kd = 0.036824 (MATLAB). Meets all four requirements in simulation.",
            "يحقق المتطلبات الأربعة في المحاكاة.")),
        ("8 · " + tr("Controller comparison", "مقارنة المتحكمات"), OK,
         tr("Rise, settling, overshoot and steady-state error compared in Performance Comparison (section B).",
            "مقارنة في صفحة مقارنة الأداء (القسم ب).")),
        ("9 · " + tr("Final controller selection", "اختيار المتحكم النهائي"), OK,
         tr("PID selected in simulation. The prototype itself still uses a fixed offset (+8.7083° in the firmware, +8° in the "
            "5-point correction test); PID is not implemented on the hardware.",
            "اختير PID في المحاكاة. النموذج الأولي ما زال يستخدم إزاحة ثابتة؛ PID غير منفذ على العتاد.")),
    ]
    for row in range(3):
        cols = st.columns(3)
        for c, (h, badge, d) in zip(cols, method[row * 3:(row + 1) * 3]):
            c.markdown(f'<div class="rs-step"><h5>{ui.esc(h)}</h5>{badge}<p>{ui.esc(d)}</p></div>', unsafe_allow_html=True)
        st.write("")

    # 9 · Performance summary
    ui.section(tr("Experimental performance summary", "ملخص الأداء التجريبي"))
    ui.src_line("CALCULATED", src_name)
    det_angles = sorted(ev["detected_angle"].dropna().unique())
    ui.cards([
        (tr("Valid distance share", "نسبة المسافات الصالحة"), f"{100 * len(valid) / len(scans):.1f}%",
         tr(f"{len(valid)} of {len(scans)} records", f"{len(valid)} من {len(scans)}")),
        (tr("Target events", "أحداث الهدف"), str(len(ev)),
         tr("angles: ", "الزوايا: ") + ", ".join(f"{a:g}°" for a in det_angles)),
        (tr("Detection distance", "مسافة الاكتشاف"), f"{ev['distance_cm'].min():.2f}–{ev['distance_cm'].max():.2f} cm",
         tr(f"mean {ev['distance_cm'].mean():.2f} cm", f"المتوسط {ev['distance_cm'].mean():.2f} سم")),
        (tr("Mean correction Δθ", "متوسط التصحيح"), f"{dth.mean():.4g}° ± {std:.3g}°",
         tr("sample std-dev", "انحراف العينة")),
    ])
    ui.note(tr("These figures describe what the firmware detected and commanded. Servo 2's achieved angle was not measured in "
               "this workbook, so positioning accuracy is not reported here (see Servo Error Analysis for the separate calibration test).",
               "هذه الأرقام تصف ما اكتشفه البرنامج وما أمر به. لم تُقس الزاوية الفعلية للسيرفو 2 في هذا المصنف."))

    # 10 · Summary of experimental testing (each row computed from its own source file)
    ui.section(tr("Summary of experimental testing", "ملخص الاختبارات التجريبية"))
    ol = data_io.load_open_loop()
    se_sum = se.summary(se.analyse(data_io.load_servo_error()))
    tst = stt.summary()
    rows = [
        (tr("Open-loop scan test", "اختبار المسح بالحلقة المفتوحة"), "EXPERIMENTAL", data_io.OPEN_LOOP_XLSX.name,
         tr(f"{len(ol)} records, angles 0–180°", f"{len(ol)} سجل، الزوايا 0–180°")),
        (tr("Closed-loop detection test", "اختبار الاكتشاف بالحلقة المغلقة"), "EXPERIMENTAL", src_name,
         tr(f"{len(scans)} scan records, {len(ev)} target events (event-based, no continuous Servo 2 signal)",
            f"{len(scans)} سجل مسح، {len(ev)} أحداث (قائمة على الأحداث)")),
        (tr("Servo calibration (original)", "معايرة السيرفو (الأصلية)"), "CALIBRATION", data_io.SERVO_ERROR_XLSX.name,
         f"MAE = {se_sum['MAE_deg']:.6f}°, " + tr("full-scale error", "خطأ النطاق الكامل") + f" = {se_sum['full_scale_error_pct']:.6f} %"),
        (tr("Baseline 5-point protractor test", "اختبار المنقلة الأساسي (5 نقاط)"), "CALIBRATION", stt.SOURCE,
         f"MAE = {tst['baseline_mae']:g}°"),
        (tr("Fixed +8° correction test", "اختبار التصحيح الثابت +8°"), "CALIBRATION", stt.SOURCE,
         f"MAE = {tst['corrected_mae']:g}° " + tr(f"at the {tst['n_points']} tested points ({tst['reduction_pct']:g} % reduction)",
                                                 f"عند النقاط {tst['n_points']} المختبرة (تخفيض {tst['reduction_pct']:g} %)")),
    ]
    st.markdown('<div style="overflow-x:auto"><table class="rs-table"><tr><th>' + "</th><th>".join(ui.esc(h) for h in (
        tr("Test", "الاختبار"), tr("Type", "النوع"), tr("Source", "المصدر"), tr("Result", "النتيجة"))) + "</th></tr>" +
        "".join(f"<tr><td>{ui.esc(a)}</td><td>{ui.src(b)}</td><td>{ui.esc(c)}</td><td>{ui.esc(d)}</td></tr>" for a, b, c, d in rows) +
        "</table></div>", unsafe_allow_html=True)
    st.caption(tr("The 0° MAE after correction is valid only for the five tested reference angles; it is not a claim of zero error "
                  "over the whole range.", "خطأ 0° بعد التصحيح صالح للنقاط الخمس المختبرة فقط وليس على كامل المدى."))

    # 11 · Summary of the control system simulation
    ui.section(tr("Summary of the control system simulation", "ملخص محاكاة نظام التحكم"))
    ui.src_line("THEORETICAL", "G(s) = 625/(s² + 25s + 625) · " + tr("unity feedback · approved MATLAB gains", "تغذية راجعة أحادية · كسوب MATLAB المعتمدة"))
    st.dataframe(_sim_summary(), hide_index=True, width="stretch")
    st.caption(tr("Requirements: rise ≤ 0.30 s, settling ≤ 0.50 s, overshoot ≤ 5 %, steady-state error ≤ 1 %. Only PID meets all four. "
                  "These are model calculations (MATLAB-equivalent), not hardware measurements.",
                  "المتطلبات: صعود ≤ 0.30 ث، استقرار ≤ 0.50 ث، تجاوز ≤ 5%، خطأ مستقر ≤ 1%. PID وحده يحققها. هذه حسابات نموذج."))


@st.cache_data
def _sim_summary() -> pd.DataFrame:
    from rasid import control as ctl
    out = []
    for k, g in ctl.MATLAB_PRESETS.items():
        num, den = ctl.closed_loop(ctl.controller(k, g["kp"], g["ki"], g["kd"], None), (ctl.GS_NUM, ctl.GS_DEN))
        p = np.roots(den)
        t, y = ctl.step_response(num, den, t_end=float(12.0 / np.abs(p.real).min()), n=40000)
        m = ctl.step_metrics(num, den, t, y)
        vals = {"rise": m["rise_10_90"], "settling": m["settling_2pct"], "overshoot": m["overshoot_pct"], "sse": abs(m["ess_pct"])}
        ok = [ctl.passes(key, v) for key, v in vals.items()]
        out.append({"Controller": k, "Kp": g["kp"], "Ki": g["ki"], "Kd": g["kd"],
                    "Rise (s)": round(vals["rise"], 4), "Settling (s)": round(vals["settling"], 4),
                    "OS (%)": round(vals["overshoot"], 3), "SSE (%)": round(vals["sse"], 3),
                    "Requirements met": f"{sum(ok)} / 4"})
    return pd.DataFrame(out)
