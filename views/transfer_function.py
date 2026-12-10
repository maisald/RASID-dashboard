"""Control System Analysis & Simulation (transfer-function model; never hardware data).

Sections: A System modeling · B Open-loop analysis · C Closed-loop analysis ·
D Controller design (P, PI, PD, PID) · E Root locus & stability · F MATLAB verification.

Model source: 'RASID Transfer Function.pdf' (Gp, Gs, T and their derivation).
Controller gains: the PDF gives only P (Kp = 1 in its MATLAB code; Kp = 0.5, 1, 4, 9 in its
'Effect of Kp' table). PI, PD and PID gains are not in the documentation, so they stay empty
until the user enters them; nothing is plotted for a controller without gains.
No Excel measurement is used on this page (the optional Kdc button is labelled as a hybrid).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from scipy import signal

from rasid import charts, control as ct, servo_error as se, ui
from rasid.i18n import tr
from rasid.theme import CREAM, GOLD, MUTED, PANEL, SRC_COLORS
from views import servo_error as servo_error_view

THEO = SRC_COLORS["THEORETICAL"]
KINDS = ["P", "PI", "PD", "PID"]
KIND_COLORS = {"P": GOLD, "PI": THEO, "PD": "#00a888", "PID": "#e24d8b"}
NEEDS = {"P": ("kp",), "PI": ("kp", "ki"), "PD": ("kp", "kd"), "PID": ("kp", "ki", "kd")}


# ================================================================== shared state (used by comparison/export)
def model_state() -> dict:
    """Current plant + controller selection (shared with comparison/export)."""
    d = st.session_state.get("tf_state")
    if d is None or d.get("version") != 2:
        d = {"version": 2, "source": "pdf", "params": ct.PhysParams(), "kdc": 1.0,
             # initial presets = approved, independently tuned MATLAB gains (ideal derivative, as pid() in MATLAB)
             "designs": {k: {**v, "n": None} for k, v in ct.MATLAB_PRESETS.items()},
             "ctrl": {"kind": "PID", **ct.MATLAB_PRESETS["PID"], "n": None}}
        st.session_state["tf_state"] = d
    return d


def designed(state: dict, kind: str) -> bool:
    g = state["designs"][kind]
    return all(g.get(k) is not None for k in NEEDS[kind])


def is_preset(state: dict, kind: str) -> bool:
    g, p = state["designs"][kind], ct.MATLAB_PRESETS[kind]
    return all(abs(float(g.get(k) or 0.0) - p[k]) < 1e-9 for k in ("kp", "ki", "kd"))


def ctrl_tf(kind: str, g: dict):
    return ct.controller(kind, g["kp"] or 0.0, g.get("ki") or 0.0, g.get("kd") or 0.0, g.get("n"))


def plant(state: dict):
    if state["source"] == "pdf":
        gp, gs = (ct.GP_NUM, ct.GP_DEN), (ct.GS_NUM, ct.GS_DEN)
    else:
        gp, gs = state["params"].tfs()
    gs = (list(np.asarray(gs[0]) * state["kdc"]), gs[1])
    return gp, gs


def loop(state: dict):
    _, gs = plant(state)
    c = state["ctrl"]
    cc = ct.controller(c["kind"], c["kp"], c.get("ki") or 0.0, c.get("kd") or 0.0, c.get("n"))
    return cc, gs, ct.closed_loop(cc, gs)


def _resp(num, den):
    """Step response with a window long enough to settle (stable) or to show divergence."""
    p = np.roots(ct._trim(den))
    stable = ct.is_stable(den)
    t_end = float(np.clip(8.0 / np.abs(p.real).min(), 0.6, 30.0)) if stable and len(p) else 1.0
    t, y = ct.step_response(num, den, t_end=t_end)
    return t, y, (ct.step_metrics(num, den, t, y) if stable else {"stable": False})


def _verdict(den) -> tuple[str, str]:
    p = np.roots(ct._trim(den))
    if np.any(p.real > 1e-9):
        return tr("UNSTABLE: pole(s) in the right half-plane", "غير مستقر: أقطاب في النصف الأيمن"), "bad"
    if np.any(np.abs(p.real) <= 1e-9):
        return tr("MARGINALLY STABLE: pole(s) on the jω-axis / at the origin", "مستقر هامشيًا: أقطاب على المحور التخيلي"), "warn"
    return tr("STABLE: all poles in the left half-plane", "مستقر: كل الأقطاب في النصف الأيسر"), "ok"


def _poles_table(den, zeros=None) -> pd.DataFrame:
    rows = []
    for r in np.roots(ct._trim(den)):
        wn = abs(r)
        rows.append({tr("pole", "القطب"): f"{r.real:.4f} {r.imag:+.4f}j", "Re": round(r.real, 4), "Im": round(r.imag, 4),
                     "ωn (rad/s)": round(wn, 3), "ζ": round(-r.real / wn, 4) if wn > 1e-12 else None})
    return pd.DataFrame(rows)


def _metric_cards(m: dict, ref: dict | None = None, label: str = "Gs") -> None:
    if not m.get("stable"):
        ui.empty(tr("UNSTABLE: TIME-DOMAIN METRICS ARE NOT DEFINED", "غير مستقر: مقاييس الاستجابة غير معرفة"))
        return
    r = ref or {}
    ui.cards([
        (tr("Rise time 10–90 %", "زمن الصعود"), ui.fmt(m["rise_10_90"], 4, " s"), f"{label}: {ui.fmt(r.get('rise_10_90'), 4, ' s')}" if r else ""),
        (tr("Settling time 2 %", "زمن الاستقرار"), ui.fmt(m["settling_2pct"], 4, " s"), f"{label}: {ui.fmt(r.get('settling_2pct'), 4, ' s')}" if r else ""),
        (tr("Overshoot", "التجاوز"), ui.fmt(m["overshoot_pct"], 2, " %"), f"{label}: {ui.fmt(r.get('overshoot_pct'), 2, ' %')}" if r else ""),
        (tr("Peak time", "زمن القمة"), ui.fmt(m["peak_time"], 4, " s"), tr("— = no overshoot", "— = بلا تجاوز")),
        (tr("Steady-state error", "خطأ الحالة المستقرة"), ui.fmt(m["ess_pct"], 3, " %"), tr("unit step", "خطوة وحدة")),
    ])


# ================================================================== diagrams
def _loop_svg(inp: str, blocks: list[tuple[str, str, str]], out: str, fb: tuple[str, str], title: str,
              dashed_fb: bool = False, sign_note: str = "") -> str:
    c = CREAM
    w = 300 + 230 * len(blocks) + 170
    y = 80
    p = [f'<svg viewBox="0 0 {w} 225" xmlns="http://www.w3.org/2000/svg" font-family="Inter, Segoe UI, sans-serif">',
         f'<defs><marker id="tfa" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8 z" fill="{GOLD}"/></marker>'
         f'<marker id="tfb" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8 z" fill="{MUTED}"/></marker></defs>',
         f'<text x="16" y="24" fill="{GOLD}" font-size="14" font-weight="700" letter-spacing="1.5">{ui.esc(title)}</text>',
         f'<text x="16" y="{y - 10}" fill="{c}" font-size="15" font-weight="700">{ui.esc(inp)}</text>',
         f'<line x1="16" y1="{y}" x2="158" y2="{y}" stroke="{GOLD}" stroke-width="2" marker-end="url(#tfa)"/>',
         f'<circle cx="180" cy="{y}" r="20" fill="{PANEL}" stroke="{c}" stroke-width="1.8"/>'
         f'<text x="180" y="{y + 6}" fill="{GOLD}" font-size="17" text-anchor="middle">Σ</text>'
         f'<text x="150" y="{y - 10}" fill="{c}" font-size="14">+</text><text x="186" y="{y + 38}" fill="{c}" font-size="16">−</text>']
    x = 200
    for name, sub, tip in blocks:
        p.append(f'<line x1="{x}" y1="{y}" x2="{x + 38}" y2="{y}" stroke="{GOLD}" stroke-width="2" marker-end="url(#tfa)"/>')
        bx = x + 40
        p.append(f'<g class="blk"><title>{ui.esc(tip)}</title><rect x="{bx}" y="{y - 36}" width="180" height="72" rx="8" fill="{PANEL}" '
                 f'stroke="#6b5537" stroke-width="1.5"/><text x="{bx + 90}" y="{y - 4}" fill="{c}" font-size="17" font-weight="700" '
                 f'text-anchor="middle">{ui.esc(name)}</text><text x="{bx + 90}" y="{y + 20}" fill="{MUTED}" font-size="12.5" '
                 f'text-anchor="middle">{ui.esc(sub)}</text></g>')
        x = bx + 180
    p.append(f'<line x1="{x}" y1="{y}" x2="{x + 110}" y2="{y}" stroke="{GOLD}" stroke-width="2" marker-end="url(#tfa)"/>'
             f'<text x="{x + 116}" y="{y + 5}" fill="{c}" font-size="15" font-weight="700">{ui.esc(out)}</text>')
    fx = x + 60
    dash = ' stroke-dasharray="7 5"' if dashed_fb else ""
    p.append(f'<path d="M{fx},{y} L{fx},{y + 95} L180,{y + 95} L180,{y + 22}" fill="none" stroke="{MUTED}" stroke-width="2"{dash} marker-end="url(#tfb)"/>'
             f'<rect x="{(fx + 180) / 2 - 130}" y="{y + 76}" width="260" height="38" rx="5" fill="#211d1a" stroke="{MUTED}"/>'
             f'<text x="{(fx + 180) / 2}" y="{y + 92}" fill="{c}" font-size="13.5" font-weight="700" text-anchor="middle">{ui.esc(fb[0])}</text>'
             f'<text x="{(fx + 180) / 2}" y="{y + 107}" fill="{MUTED}" font-size="11.5" text-anchor="middle">{ui.esc(fb[1])}</text>')
    if sign_note:
        p.append(f'<text x="16" y="215" fill="{MUTED}" font-size="12">{ui.esc(sign_note)}</text>')
    p.append("</svg>")
    return "".join(p)


def _diagram(svg: str) -> None:
    st.markdown(f'<div class="rs-diagram">{svg}</div>', unsafe_allow_html=True)


# ================================================================== page
SECTIONS = {
    "A": ("A · System model", "أ · نموذج النظام"),
    "B": ("B · Open-loop analysis", "ب · تحليل الحلقة المفتوحة"),
    "C": ("C · Closed-loop analysis", "ج · تحليل الحلقة المغلقة"),
    "D": ("D · Interactive controller design", "د · تصميم المتحكم التفاعلي"),
    "E": ("E · Root locus & stability", "هـ · المحل الهندسي والاستقرار"),
    "F": ("F · MATLAB reference & validation", "و · مرجع MATLAB والتحقق"),
}


def render() -> None:
    ui.header(tr("Transfer function", "دالة التحويل"),
              tr("Control System Analysis & Simulation", "تحليل نظام التحكم والمحاكاة"),
              tr("Mathematical model of Servo 2 from 'RASID Transfer Function.pdf' and controller simulation with the "
                 "independently tuned MATLAB gains. Every result on this page is a control system simulation, not a "
                 "measurement on the Arduino prototype.",
                 "النموذج الرياضي للسيرفو 2 من ملف دالة التحويل ومحاكاة المتحكمات بكسوب MATLAB المضبوطة. كل النتائج هنا "
                 "محاكاة لنظام التحكم وليست قياسات على النموذج الأولي."))
    ui.src_line("THEORETICAL", "G(s) = 625 / (s² + 25s + 625)  ·  T(s) = C(s)G(s) / [1 + C(s)G(s)]")
    state = model_state()
    _sync_designs(state)
    sec = st.segmented_control(tr("Section", "القسم"), list(SECTIONS), format_func=lambda k: tr(*SECTIONS[k]),
                               required=True, key=ui.keep("tf_sec", "D"), label_visibility="collapsed")
    ui.save("tf_sec")
    {"A": _sec_a, "B": _sec_b, "C": _sec_c, "D": _sec_d, "E": _sec_e, "F": _sec_f}[sec](state)
    _sync_designs(state)
    _publish_metrics(state)


def _sync_designs(state: dict) -> None:
    """Seed design gains from the keep-store so they survive section/page switches."""
    store = st.session_state.setdefault("_keep", {})
    for k in KINDS:
        for g in ("kp", "ki", "kd"):
            key = f"tf_{k}_{g}"
            if key in store and store[key] is not None:
                state["designs"][k][g] = float(store[key])
        state["designs"][k]["n"] = None
    sel = store.get("tf_sel", "PID")
    g = state["designs"][sel]
    state["ctrl"] = {"kind": sel, "kp": float(g["kp"]), "ki": float(g.get("ki") or 0.0),
                     "kd": float(g.get("kd") or 0.0), "n": None}


def _publish_metrics(state: dict) -> None:
    _, gs = plant(state)
    cc, gs, (tn, td) = loop(state)
    t_s, y_s, m_s = _resp(*gs)
    t_t, y_t, m_t = _resp(tn, td)
    c = state["ctrl"]
    st.session_state["tf_metrics"] = {"T": m_t, "Gs": m_s, "stable": ct.is_stable(td), "T_str": ct.tf_to_str(tn, td),
                                      "C_str": ct.tf_to_str(*cc), "ctrl": dict(c), "kdc": state["kdc"],
                                      "source": state["source"], "t": t_t, "y": y_t, "ts": t_s, "ys": y_s}


# ------------------------------------------------------------------ A
def _sec_a(state: dict) -> None:
    ui.section(tr("A · System modeling", "أ · نمذجة النظام"))
    ui.src_line("THEORETICAL", tr("Servo 2 (SG90 on D6) turns the follower platform to the angle at which Servo 1's scan detected a target.",
                                  "السيرفو 2 (SG90 على D6) يدير المنصة التابعة إلى زاوية الاكتشاف التي حددها مسح السيرفو 1."))
    st.markdown(tr(
        "The model has **three layers**. Layer 1 is the physical motor, gearbox and platform (input voltage → angle). "
        "Layer 2 is the complete SG90, whose **internal loop** (built-in P controller Ks and internal potentiometer) is "
        "closed inside the servo and is not accessible to the Arduino. Layer 3 is the **external RASID loop**: the Arduino "
        "controller C(s) acting on the servo command with a position measurement H(s).",
        "يتكون النموذج من **ثلاث طبقات**: الطبقة 1 المحرك والتروس والمنصة (الجهد ← الزاوية). الطبقة 2 السيرفو SG90 كاملًا "
        "بحلقته **الداخلية** (متحكم P داخلي Ks ومقياس جهد داخلي) المغلقة داخل السيرفو. الطبقة 3 هي **الحلقة الخارجية** "
        "لنظام راصد: متحكم الأردوينو C(s) مع قياس الموضع H(s)."))
    l1, l2, l3 = st.columns(3)
    with l1:
        st.markdown('<div class="rs-step"><h5>' + ui.esc(tr("Layer 1 · motor + gears + platform", "الطبقة 1 · المحرك والتروس والمنصة")) + "</h5></div>", unsafe_allow_html=True)
        st.latex(r"G_p(s)=\frac{\Theta(s)}{V(s)}")
    with l2:
        st.markdown('<div class="rs-step"><h5>' + ui.esc(tr("Layer 2 · SG90 servo (internal loop)", "الطبقة 2 · السيرفو (الحلقة الداخلية)")) + "</h5></div>", unsafe_allow_html=True)
        st.latex(r"G_s(s)=\frac{\Theta(s)}{\Theta_{cmd}(s)}")
    with l3:
        st.markdown('<div class="rs-step"><h5>' + ui.esc(tr("Layer 3 · RASID loop (external)", "الطبقة 3 · حلقة راصد (الخارجية)")) + "</h5></div>", unsafe_allow_html=True)
        st.latex(r"T(s)=\frac{\Theta(s)}{\Theta_d(s)}")

    ui.section(tr("Internal loop vs external loop", "الحلقة الداخلية مقابل الحلقة الخارجية"))
    _diagram(_loop_svg("Θcmd", [("Ks", tr("built-in P controller", "متحكم P داخلي"), tr("v = Ks (θcmd − θ), Ks ≈ 11.46 V/rad (ASSUMED)", "Ks مفترض")),
                                ("Gp(s)", tr("motor + gears + platform", "المحرك والتروس والمنصة"), "Gp = KT / (s (J s + B))")],
                       "Θ", (tr("internal potentiometer", "مقياس الجهد الداخلي"), tr("unity feedback, inside the SG90", "تغذية راجعة أحادية داخل السيرفو")),
                       tr("LAYER 2 · SG90 INTERNAL LOOP  →  Gs(s)", "الطبقة 2 · الحلقة الداخلية للسيرفو ← Gs(s)")))
    _diagram(_loop_svg("Θd", [("C(s)", tr("Arduino controller (outer)", "متحكم الأردوينو (خارجي)"), tr("P, PI, PD or PID, section D", "P أو PI أو PD أو PID، القسم د")),
                              ("Gs(s)", tr("SG90 servo (layer 2)", "السيرفو (الطبقة 2)"), "Gs = Ks KT / (J s² + B s + Ks KT)")],
                       "Θ", ("H(s) ≈ 1", tr("angle measurement (ASSUMED ideal)", "قياس الزاوية (مفترض مثالي)")),
                       tr("LAYER 3 · RASID EXTERNAL LOOP  →  T(s)", "الطبقة 3 · حلقة راصد الخارجية ← T(s)"), dashed_fb=True,
                       sign_note=tr("Dashed: the documented build has no Servo 2 angle sensor, so H(s) is a modelling assumption (see System Overview).",
                                    "متقطع: لا يوجد حساس زاوية للسيرفو 2 في البناء الموثق، لذا H(s) افتراض نمذجة.")))

    ui.section(tr("Derivation (from the PDF, sections 01–03)", "الاشتقاق (من الملف، الأقسام 01–03)"))
    st.caption(tr("Assumptions: zero initial conditions · coil inductance L ≈ 0 · linear (no saturation, no deadband) · gear efficiency ≈ 1.",
                  "الافتراضات: شروط ابتدائية صفرية · محاثة الملف ≈ 0 · خطي (بلا تشبع أو منطقة ميتة) · كفاءة التروس ≈ 1."))
    e1, e2 = st.columns(2)
    with e1:
        st.latex(r"v=R\,i+K_b\,\omega_m,\qquad \omega_m=N\omega")
        st.latex(r"I(s)=\frac{V(s)-K_bN\,\Omega(s)}{R}")
        st.latex(r"T=N K_t\, i,\qquad J\dot\omega=T-b\,\omega,\qquad \dot\theta=\omega")
        st.latex(r"J\dot\omega=K_T v-B\omega")
        st.latex(r"K_T=\frac{NK_t}{R},\qquad B=b+\frac{N^2K_tK_b}{R}")
    with e2:
        st.latex(r"G_p(s)=\frac{\Theta(s)}{V(s)}=\frac{K_T}{s\,(Js+B)}")
        st.latex(r"G_p(s)=\frac{K_m}{s(\tau_m s+1)},\quad K_m=\frac{K_T}{B},\ \tau_m=\frac{J}{B}")
        st.latex(r"v=K_s(\theta_{cmd}-\theta)")
        st.latex(r"G_s(s)=\frac{K_sG_p}{1+K_sG_p}=\frac{K_sK_T}{Js^2+Bs+K_sK_T}")
        st.latex(r"T(s)=\frac{C\,G_s}{1+C\,G_s\,H},\qquad H\approx1")

    ui.section(tr("Parameters & provenance", "المعاملات ومصدرها"))
    _params(state)
    gp, gs = plant(state)
    ui.section(tr("Resulting models (used in sections B–F)", "النماذج الناتجة (المستخدمة في الأقسام ب–و)"))
    m1, m2, m3 = st.columns(3)
    m1.latex(r"G_p(s)=\frac{%s}{s(s+%s)}" % (f"{gp[0][0]:.4g}", f"{gp[1][1]:.4g}"))
    m2.latex(r"G_s(s)=\frac{%s}{s^2+%s\,s+%s}" % (f"{gs[0][0]:.4g}", f"{gs[1][1]:.4g}", f"{gs[1][2]:.4g}"))
    m3.latex(r"T(s)=\frac{C\,G_s}{1+C\,G_s}")
    with st.expander(tr("Identify Gs from a step test (PDF section 04 · procedure)", "تعريف Gs من اختبار خطوة (القسم 04)")):
        _identification()


def _params(state: dict) -> None:
    p: ct.PhysParams = state["params"]
    src = st.radio(tr("Plant model", "نموذج المحطة"), ["pdf", "params"], horizontal=True,
                   index=0 if state["source"] == "pdf" else 1,
                   format_func=lambda k: tr("Published PDF values (Gp = 54.5/(s(s+25)), Gs = 625/(s²+25s+625))",
                                            "القيم المنشورة في الملف") if k == "pdf"
                   else tr("Recompute from the parameters below", "إعادة الحساب من المعاملات أدناه"))
    state["source"] = src
    c1, c2, c3, c4, c5 = st.columns(5)
    p.tstall_kgfcm = c1.number_input("Tstall (kgf·cm)", 0.5, 5.0, p.tstall_kgfcm, 0.1, disabled=src == "pdf")
    p.volt = c2.number_input("V (V)", 3.0, 6.0, p.volt, 0.1, disabled=src == "pdf")
    p.t_per_60deg = c3.number_input("s / 60°", 0.05, 0.5, p.t_per_60deg, 0.01, disabled=src == "pdf")
    p.tau_m = c4.number_input("τm = J/B (s) · ASSUMED", 0.005, 0.5, p.tau_m, 0.005, format="%.3f", disabled=src == "pdf")
    p.ks = c5.number_input("Ks (V/rad) · ASSUMED", 1.0, 50.0, p.ks, 0.1, disabled=src == "pdf")
    d = p.derived()
    ui.table(pd.DataFrame([
        ["Tstall", f"{d['Tstall_Nm']:.4f} N·m", "SG90 datasheet"],
        ["KT = Tstall / V", f"{d['KT']:.5f} N·m/V", tr("derived from datasheet", "مشتق من الداتاشيت")],
        ["ω_nl = (π/3) / 0.1 s", f"{d['w_nl']:.3f} rad/s", tr("derived from datasheet", "مشتق من الداتاشيت")],
        ["B = Tstall / ω_nl", f"{d['B']:.5f} N·m·s/rad", tr("derived from datasheet", "مشتق من الداتاشيت")],
        ["J = τm · B", f"{d['J']:.3e} kg·m²", ui.src("ASSUMED") + "τm = 0.04 s"],
        ["Ks", f"{p.ks:.2f} V/rad", ui.src("ASSUMED") + "≈ 0.2 V/°"],
        ["H(s)", "1", ui.src("ASSUMED") + tr("ideal angle sensor", "حساس زاوية مثالي")],
        ["Gp = KT/J / (s(s + B/J))", f"{d['Gp_gain']:.2f} / (s(s + {d['Gp_pole']:.2f}))", tr("result", "النتيجة")],
        ["Gs: ωn, ζ", f"{d['wn']:.3f} rad/s, {d['zeta']:.4f}", tr("result", "النتيجة")],
    ], columns=[tr("Quantity", "الكمية"), tr("Value", "القيمة"), tr("Source", "المصدر")]))
    k1, k2 = st.columns([2, 1], vertical_alignment="bottom")
    state["kdc"] = k1.number_input(tr("Servo DC gain Kdc (ideal model = 1)", "الكسب الساكن للسيرفو Kdc (المثالي = 1)"),
                                   0.5, 1.2, float(state["kdc"]), 0.001, format="%.4f")
    if k2.button(tr("Use measured calibration slope (hybrid)", "استخدام ميل المعايرة المقاس (هجين)"), width="stretch"):
        state["kdc"] = round(se.linear_fit(se.analyse(servo_error_view.current_table()))[0], 4)
        st.rerun()
    if abs(state["kdc"] - 1) > 1e-9:
        st.warning(tr("Kdc ≠ 1 mixes a measured value into the model: every result on this page is then a hybrid model, not a pure model simulation.",
                      "Kdc ≠ 1 يدمج قيمة مقاسة في النموذج: كل النتائج تصبح نموذجًا هجينًا وليست محاكاة بحتة."))


# ------------------------------------------------------------------ B
def _sec_b(state: dict) -> None:
    gp, gs = plant(state)
    ui.section(tr("B · Open-loop analysis", "ب · تحليل الحلقة المفتوحة"))
    ui.src_line("THEORETICAL")
    _diagram(_open_svg())
    a, b = st.columns(2)
    a.latex(r"G_p(s)=\frac{%s}{s\,(s+%s)}" % (f"{gp[0][0]:.4g}", f"{gp[1][1]:.4g}"))
    b.latex(r"G_s(s)=\frac{%s}{s^2+%s\,s+%s}" % (f"{gs[0][0]:.4g}", f"{gs[1][1]:.4g}", f"{gs[1][2]:.4g}"))
    st.caption(tr("Gp is the true open loop of the motor. Gs (the complete servo, internally closed) is the open-loop element "
                  "seen by the Arduino: with C(s) = 1 and H = 1 the outer loop's open-loop transfer function is L(s) = Gs(s).",
                  "Gp هي الحلقة المفتوحة الحقيقية للمحرك. Gs (السيرفو كاملًا) هي العنصر المفتوح الذي يراه الأردوينو: L(s) = Gs(s) عند C = 1."))
    tp = np.linspace(0, 0.4, 800)
    from scipy import signal
    _, yp = signal.step(signal.lti(gp[0], gp[1]), T=tp)
    t_s, y_s, m_s = _resp(*gs)
    c1, c2 = st.columns(2)
    with c1:
        fig = charts.step_plot([(tr("Gp(s) · CONTROL SYSTEM SIMULATION", "Gp(s) · محاكاة"), tp, yp, GOLD)],
                               tr("Gp unit step (1 V): angle grows without bound", "استجابة Gp لخطوة 1 فولت: الزاوية تزداد بلا حد"), ref=0)
        fig.update_layout(yaxis_title="θ (rad)", xaxis_title=tr("Time (s)", "الزمن (ث)"))
        ui.plot(fig, key="tfb_gp")
    with c2:
        fig = charts.step_plot([(tr("Gs(s) · CONTROL SYSTEM SIMULATION", "Gs(s) · محاكاة"), t_s, y_s, THEO)],
                               tr("Gs unit step (servo command → angle)", "استجابة Gs لخطوة وحدة"))
        fig.update_layout(yaxis_title="θ / θcmd", xaxis_title=tr("Time (s)", "الزمن (ث)"))
        ui.plot(fig, key="tfb_gs")
    d = gs[1]
    wn = float(np.sqrt(d[2]))
    zeta = float(d[1] / (2 * wn))
    f = ct.second_order_formulas(zeta, wn)
    rows = []
    for name, (n_, d_) in (("Gp(s)", gp), ("Gs(s)", gs)):
        pz = np.roots(ct._trim(d_))
        v, _ = _verdict(d_)
        rows.append({tr("model", "النموذج"): name, tr("poles", "الأقطاب"): ", ".join(f"{p.real:.3f}{p.imag:+.3f}j" for p in pz),
                     tr("zeros", "الأصفار"): tr("none", "لا يوجد"),
                     tr("system type", "نوع النظام"): int(np.sum(np.abs(pz) < 1e-12)),
                     tr("DC gain", "الكسب الساكن"): "∞" if np.any(np.abs(pz) < 1e-12) else f"{ct.dc_gain(n_, d_):.4f}",
                     tr("stability", "الاستقرار"): v})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    ui.section(tr("Gs time-domain characteristics", "خصائص Gs في المجال الزمني"))
    st.dataframe(pd.DataFrame([
        {tr("quantity", "الكمية"): "ωn (rad/s)", tr("formula", "الصيغة"): "√(constant term)", tr("analytic", "تحليلي"): wn, tr("simulated step", "محاكاة الخطوة"): None},
        {tr("quantity", "الكمية"): "ζ", tr("formula", "الصيغة"): "(s-coefficient) / (2ωn)", tr("analytic", "تحليلي"): zeta, tr("simulated step", "محاكاة الخطوة"): None},
        {tr("quantity", "الكمية"): tr("Overshoot (%)", "التجاوز (%)"), tr("formula", "الصيغة"): "e^(−πζ/√(1−ζ²))·100", tr("analytic", "تحليلي"): f["overshoot_pct"], tr("simulated step", "محاكاة الخطوة"): m_s["overshoot_pct"]},
        {tr("quantity", "الكمية"): tr("Settling time 2 % (s)", "زمن الاستقرار (ث)"), tr("formula", "الصيغة"): "4/(ζωn)", tr("analytic", "تحليلي"): f["settling_2pct"], tr("simulated step", "محاكاة الخطوة"): m_s["settling_2pct"]},
        {tr("quantity", "الكمية"): tr("Peak time (s)", "زمن القمة (ث)"), tr("formula", "الصيغة"): "π/(ωn√(1−ζ²))", tr("analytic", "تحليلي"): f["peak_time"], tr("simulated step", "محاكاة الخطوة"): m_s["peak_time"]},
        {tr("quantity", "الكمية"): tr("Rise time 0–100 % (s)", "زمن الصعود 0–100% (ث)"), tr("formula", "الصيغة"): "(π−φ)/ωd", tr("analytic", "تحليلي"): f["rise_0_100"], tr("simulated step", "محاكاة الخطوة"): m_s["rise_0_100"]},
        {tr("quantity", "الكمية"): tr("Steady-state error (%)", "خطأ الحالة المستقرة (%)"), tr("formula", "الصيغة"): "(1 − Gs(0))·100", tr("analytic", "تحليلي"): (1 - ct.dc_gain(*gs)) * 100, tr("simulated step", "محاكاة الخطوة"): m_s["ess_pct"]},
    ]).round(4), hide_index=True)
    st.caption(tr("Gp has a pole at s = 0 (type 1): its open-loop step response is unbounded, so it is marginally stable and "
                  "has no settling time. Gs has both poles in the left half-plane, so it is stable.",
                  "Gp لها قطب عند الصفر (النوع 1): استجابتها غير محدودة لذا هي مستقرة هامشيًا. Gs أقطابها في النصف الأيسر فهي مستقرة."))


def _open_svg() -> str:
    c = CREAM
    y = 70
    return (f'<svg viewBox="0 0 980 130" xmlns="http://www.w3.org/2000/svg" font-family="Inter, Segoe UI, sans-serif">'
            f'<defs><marker id="tfo" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8 z" fill="{GOLD}"/></marker></defs>'
            f'<text x="16" y="22" fill="{GOLD}" font-size="14" font-weight="700" letter-spacing="1.5">{ui.esc(tr("OPEN LOOP · NO FEEDBACK", "حلقة مفتوحة · بلا تغذية راجعة"))}</text>'
            f'<text x="16" y="{y - 10}" fill="{c}" font-size="15" font-weight="700">V</text>'
            f'<line x1="16" y1="{y}" x2="138" y2="{y}" stroke="{GOLD}" stroke-width="2" marker-end="url(#tfo)"/>'
            f'<rect x="140" y="{y - 32}" width="190" height="64" rx="8" fill="{PANEL}" stroke="#6b5537" stroke-width="1.5"/>'
            f'<text x="235" y="{y - 2}" fill="{c}" font-size="17" font-weight="700" text-anchor="middle">Gp(s)</text>'
            f'<text x="235" y="{y + 20}" fill="{MUTED}" font-size="12" text-anchor="middle">{ui.esc(tr("motor + gears + platform", "المحرك والتروس والمنصة"))}</text>'
            f'<line x1="330" y1="{y}" x2="420" y2="{y}" stroke="{GOLD}" stroke-width="2" marker-end="url(#tfo)"/>'
            f'<text x="428" y="{y + 5}" fill="{c}" font-size="15" font-weight="700">Θ</text>'
            f'<text x="520" y="{y - 10}" fill="{c}" font-size="15" font-weight="700">Θcmd</text>'
            f'<line x1="520" y1="{y}" x2="638" y2="{y}" stroke="{GOLD}" stroke-width="2" marker-end="url(#tfo)"/>'
            f'<rect x="640" y="{y - 32}" width="190" height="64" rx="8" fill="{PANEL}" stroke="#6b5537" stroke-width="1.5"/>'
            f'<text x="735" y="{y - 2}" fill="{c}" font-size="17" font-weight="700" text-anchor="middle">Gs(s)</text>'
            f'<text x="735" y="{y + 20}" fill="{MUTED}" font-size="12" text-anchor="middle">{ui.esc(tr("servo as seen by the Arduino", "السيرفو كما يراه الأردوينو"))}</text>'
            f'<line x1="830" y1="{y}" x2="920" y2="{y}" stroke="{GOLD}" stroke-width="2" marker-end="url(#tfo)"/>'
            f'<text x="928" y="{y + 5}" fill="{c}" font-size="15" font-weight="700">Θ</text></svg>')


# ------------------------------------------------------------------ C
def _sec_c(state: dict) -> None:
    _, gs = plant(state)
    ui.section(tr("C · Closed-loop analysis", "ج · تحليل الحلقة المغلقة"))
    ui.src_line("THEORETICAL", tr("Baseline outer loop with a P controller, as in the PDF (section 03 and its MATLAB code, Kp = 1).",
                                  "الحلقة الخارجية الأساسية بمتحكم P كما في الملف (Kp = 1)."))
    _diagram(_loop_svg("Θd", [("Kp", tr("P controller", "متحكم P"), "C(s) = Kp"), ("Gs(s)", tr("SG90 servo", "السيرفو"), "")], "Θ",
                       ("H(s) = 1", tr("ideal angle measurement (ASSUMED)", "قياس مثالي (مفترض)")),
                       tr("CLOSED LOOP · C(s) = Kp", "حلقة مغلقة · C(s) = Kp"), dashed_fb=True))
    a, b = st.columns([1, 2.2], vertical_alignment="bottom")
    a.number_input("Kp", 0.01, 100.0, step=0.5, key=ui.keep("tf_C_kp", 1.0),
                   help=tr("Baseline loop of the PDF (its MATLAB code uses Kp = 1). Independent of the tuned presets in section D.",
                           "الحلقة الأساسية في الملف (Kp = 1). مستقل عن الكسوب المضبوطة في القسم د."))
    kp = float(ui.save("tf_C_kp"))
    num, den = ct.closed_loop(ct.controller("P", kp), gs)
    b.latex(r"T(s)=\frac{K_pG_s}{1+K_pG_s}=\frac{%s}{s^2+%s\,s+%s}" % (f"{num[-1]:.4g}", f"{den[1]:.4g}", f"{den[2]:.4g}"))
    st.latex(r"\text{Characteristic equation: } 1+K_pG_s(s)=0\;\Rightarrow\; s^2+%s\,s+%s=0" % (f"{den[1]:.4g}", f"{den[2]:.4g}"))
    v, s_ = _verdict(den)
    ui.chips([(v, s_)])
    t, y, m = _resp(num, den)
    t_s, y_s, m_s = _resp(*gs)
    c1, c2 = st.columns([1.3, 1])
    with c1:
        ui.plot(charts.step_plot([(tr("Gs(s) servo alone · SIMULATION", "Gs وحده · محاكاة"), t_s, y_s, CREAM),
                                  (f"T(s), Kp = {kp:g} · " + tr("SIMULATION", "محاكاة"), t, y, THEO)],
                                 tr("Closed-loop unit step response θ/θd", "استجابة الحلقة المغلقة لخطوة وحدة")), key="tfc_step")
    with c2:
        z, p = ct.poles_zeros(num, den)
        ui.plot(charts.pz_map(p, z, tr("T(s) poles and zeros", "أقطاب وأصفار T(s)"), height=330), key="tfc_pz")
    _metric_cards(m, m_s)
    st.dataframe(_poles_table(den), hide_index=True)
    st.caption(tr(f"Zeros: none. DC gain T(0) = {ct.dc_gain(num, den):.4f} → steady-state error {100 * (1 - ct.dc_gain(num, den)):.2f} % "
                  "= 1/(1+Kp) because Gs is type 0 (no integrator).",
                  f"الأصفار: لا يوجد. T(0) = {ct.dc_gain(num, den):.4f} ← خطأ مستقر = 1/(1+Kp) لأن Gs من النوع 0."))


# ------------------------------------------------------------------ D
# ------------------------------------------------------------------ D
EQUATIONS = {
    "P": r"C(s)=K_p",
    "PI": r"C(s)=K_p+\frac{K_i}{s}",
    "PD": r"C(s)=K_p+K_d\,s",
    "PID": r"C(s)=K_p+\frac{K_i}{s}+K_d\,s",
}
GAIN_SPEC = {  # key: (label, max, slider step, number format)
    "kp": ("Kp", 100.0, 0.0001, "%.5f"),
    "ki": ("Ki (1/s)", 100.0, 0.0001, "%.5f"),
    "kd": ("Kd (s)", 1.0, 0.000001, "%.6f"),
}
REQ_LABEL = {"rise": ("Rise time", "زمن الصعود", "s"), "settling": ("Settling time", "زمن الاستقرار", "s"),
             "overshoot": ("Overshoot", "التجاوز", "%"), "sse": ("Steady-state error", "خطأ الحالة المستقرة", "%")}


def sim_metrics(kind: str, g: dict, gs) -> dict:
    """Closed-loop step metrics for one controller (fine grid, stepinfo definitions)."""
    c = ctrl_tf(kind, g)
    num, den = ct.closed_loop(c, gs)
    stable = ct.is_stable(den)
    out = {"num": num, "den": den, "c": c, "stable": stable}
    if stable:
        p = np.roots(den)
        t_end = float(np.clip(12.0 / np.abs(p.real).min(), 0.3, 60.0))
        t, y = ct.step_response(num, den, t_end=t_end, n=40000)
        m = ct.step_metrics(num, den, t, y)
        out.update({"rise": m["rise_10_90"], "peak": float(t[int(np.argmax(y))]), "settling": m["settling_2pct"],
                    "overshoot": m["overshoot_pct"], "sse": abs(m["ess_pct"])})
    else:
        out.update({k: float("nan") for k in ("rise", "peak", "settling", "overshoot", "sse")})
    L = (np.polymul(c[0], gs[0]), np.polymul(c[1], gs[1]))
    out["L"] = L
    out["margins"] = ct.margins(*L)
    return out


def _mark(ok) -> str:
    return "—" if ok is None else ("✓ " + tr("Pass", "ناجح") if ok else "✕ " + tr("Fail", "راسب"))


def _gain_widgets(state: dict, kind: str) -> None:
    ss = st.session_state
    store = ss.setdefault("_keep", {})
    g = state["designs"][kind]
    cols = st.columns(3)
    for col, key in zip(cols, ("kp", "ki", "kd")):
        lab, hi, step, fmt = GAIN_SPEC[key]
        active = key in NEEDS[kind]
        sk, nk, sl = f"tf_{kind}_{key}", f"tfn_{kind}_{key}", f"tfs_{kind}_{key}"
        val = float(min(hi, max(0.0, g.get(key) or 0.0)))
        if nk not in ss:
            ss[nk] = val
        if sl not in ss:
            ss[sl] = val

        def _from_num(nk=nk, sl=sl, sk=sk):
            ss[sl] = float(ss[nk])
            store[sk] = float(ss[nk])

        def _from_sl(nk=nk, sl=sl, sk=sk):
            ss[nk] = float(ss[sl])
            store[sk] = float(ss[sl])
        with col:
            st.number_input(lab, 0.0, hi, step=step * 10, format=fmt, key=nk, on_change=_from_num, disabled=not active)
            st.slider(lab, 0.0, hi, step=step, key=sl, on_change=_from_sl, disabled=not active, label_visibility="collapsed",
                      format=fmt)
            if not active:
                st.caption(tr(f"Not used by {kind} (fixed at 0)", f"غير مستخدم في {kind} (ثابت عند 0)"))
        g[key] = float(ss[nk]) if active else 0.0
        if active:
            store[sk] = g[key]


def _reset(kind: str) -> None:
    ss = st.session_state
    store = ss.setdefault("_keep", {})
    for key, v in ct.MATLAB_PRESETS[kind].items():
        store[f"tf_{kind}_{key}"] = v
        ss[f"tfn_{kind}_{key}"] = float(min(GAIN_SPEC[key][1], v))
        ss[f"tfs_{kind}_{key}"] = float(min(GAIN_SPEC[key][1], v))
    ss["tf_state"]["designs"][kind].update({**ct.MATLAB_PRESETS[kind], "n": None})


def _sec_d(state: dict) -> None:
    _, gs = plant(state)
    ss = st.session_state
    ui.section(tr("D · Interactive controller design", "د · تصميم المتحكم التفاعلي"))
    ui.src_line("THEORETICAL", tr("Unity feedback around G(s). The initial gains of every controller are the independently tuned MATLAB "
                                  "gains (simulation gains, not Arduino gains). Changing a gain recalculates everything below.",
                                  "تغذية راجعة أحادية حول G(s). الكسوب الابتدائية هي كسوب MATLAB المضبوطة لكل متحكم (كسوب محاكاة وليست كسوب أردوينو)."))
    if gs[1] != [1.0, 25.0, 625.0] or abs(gs[0][0] - 625.0) > 1e-9:
        st.warning(tr("The plant differs from G(s) = 625/(s²+25s+625) (section A settings), so results no longer correspond to the MATLAB references.",
                      "النموذج يختلف عن G(s) المعتمد، لذا لا تطابق النتائج مراجع MATLAB."))
    ui.table(pd.DataFrame([{tr("Design requirement", "متطلب التصميم"): tr(*REQ_LABEL[k][:2]),
                            tr("Limit", "الحد"): f"≤ {v:g} {REQ_LABEL[k][2]}"} for k, v in ct.REQUIREMENTS.items()]))
    store = ss.setdefault("_keep", {})
    if "tf_sel" not in ss:
        ss["tf_sel"] = store.get("tf_sel", "PID")
    kind = st.segmented_control(tr("Controller", "المتحكم"), KINDS, required=True, key="tf_sel")
    store["tf_sel"] = kind
    c1, c2 = st.columns([3, 1], vertical_alignment="center")
    c1.latex(EQUATIONS[kind])
    c2.button(tr("Reset to MATLAB preset", "إعادة إلى قيم MATLAB"), on_click=_reset, args=(kind,), width="stretch", key=f"tf_reset_{kind}")
    _gain_widgets(state, kind)
    g = state["designs"][kind]
    preset = is_preset(state, kind)
    badge = "MATLAB" if preset else "INTERACTIVE"
    st.markdown(ui.src(badge) + " " + ui.esc(
        tr("Gains equal the approved MATLAB preset: results below are recalculated here and compared with the MATLAB reference values.",
           "الكسوب تساوي قيم MATLAB المعتمدة: النتائج أدناه محسوبة هنا ومقارنة بقيم MATLAB المرجعية.") if preset else
        tr("Gains changed: every result below is an interactive simulation result, not the original MATLAB reference.",
           "تم تغيير الكسوب: كل النتائج أدناه نتائج محاكاة تفاعلية وليست مرجع MATLAB الأصلي.")), unsafe_allow_html=True)

    res = sim_metrics(kind, g, gs)
    c = res["c"]
    st.caption("C(s) = " + ct.tf_to_str(*c) + "   ·   T(s) = " + ct.tf_to_str(res["num"], res["den"]))
    v, s_ = _verdict(res["den"])
    ui.chips([(v, s_)])
    ref = ct.MATLAB_RESULTS[kind] if preset else None
    items = []
    for key in ("rise", "peak", "settling", "overshoot", "sse"):
        unit = "%" if key in ("overshoot", "sse") else "s"
        nd = 3 if unit == "%" else 4
        name = {"rise": tr("Rise time 10–90 %", "زمن الصعود"), "peak": tr("Peak time", "زمن القمة"),
                "settling": tr("Settling time 2 %", "زمن الاستقرار 2%"), "overshoot": tr("Overshoot", "التجاوز"),
                "sse": tr("Steady-state error", "خطأ الحالة المستقرة")}[key]
        note = _mark(ct.passes(key, res[key])) if key in ct.REQUIREMENTS else tr("no requirement", "بلا متطلب")
        if ref is not None and np.isfinite(ref.get(key, np.nan)):
            note += f" · MATLAB {ref[key]:.{nd}f}"
        items.append((name, ui.fmt(res[key], nd, " " + unit if unit == "s" else " %"), note))
    ui.cards(items)
    st.write("")
    m = res["margins"]
    gm = "∞" if not np.isfinite(m["gain_margin"]) else f"{m['gain_margin']:.4g} ({m['gain_margin_db']:.2f} dB)"
    ui.cards([
        (tr("Gain margin", "هامش الكسب"), gm, tr("phase crossover ", "تقاطع الطور ") + (f"{m['phase_crossover_rad_s']:.4g} rad/s" if np.isfinite(m["phase_crossover_rad_s"]) else tr("not defined", "غير معرف"))),
        (tr("Phase margin", "هامش الطور"), ui.fmt(m["phase_margin_deg"], 3, "°"), tr("gain crossover ", "تقاطع الكسب ") + ui.fmt(m["gain_crossover_rad_s"], 4, " rad/s")),
        (tr("Closed-loop poles", "أقطاب الحلقة المغلقة"), str(len(res["den"]) - 1), ", ".join(f"{p.real:.3f}{p.imag:+.3f}j" for p in np.roots(res["den"]))),
    ])
    with st.expander(tr("Derived metrics: damping ratio ζ and natural frequency ωn from the closed-loop poles", "المقاييس المشتقة: ζ و ωn من الأقطاب"), expanded=False):
        st.caption(tr("Directly calculated: step metrics, poles, margins. Derived: ζ = −Re(p)/|p| and ωn = |p| for each closed-loop pole "
                      "(a real pole has ζ = 1). With more than two poles these describe each mode, not a single second-order system.",
                      "محسوبة مباشرة: مقاييس الخطوة والأقطاب والهوامش. مشتقة: ζ و ωn لكل قطب."))
        st.dataframe(pd.DataFrame([{tr("pole", "القطب"): f"{d['pole'].real:.4f} {('± ' + format(abs(d['pole'].imag), '.4f') + 'j') if d['kind'] != 'real' else ''}",
                                    tr("type", "النوع"): d["kind"], "ωn (rad/s)": round(d["wn"], 4), "ζ": round(d["zeta"], 4)}
                                   for d in ct.pole_pairs(np.roots(res["den"]))]), hide_index=True)

    tabs = st.tabs([tr("Step response", "استجابة الخطوة"), tr("Root locus", "المحل الهندسي"), tr("Pole-zero map", "خريطة الأقطاب والأصفار"),
                    tr("Bode plot", "مخطط بودي"), tr("Error response", "استجابة الخطأ"), tr("Control signal", "إشارة التحكم")])
    with tabs[0]:
        _step_compare(state, gs)
    with tabs[1]:
        _rlocus_tab(kind, g, gs, res)
    with tabs[2]:
        _pz_tab(res)
    with tabs[3]:
        _bode_tab(kind, res)
    with tabs[4]:
        _error_tab(kind, res, preset)
    with tabs[5]:
        _u_tab(kind, res, gs, preset)

    ui.section(tr("Requirement check · all four controllers", "التحقق من المتطلبات · المتحكمات الأربعة"))
    rows = []
    for k in KINDS:
        r = sim_metrics(k, state["designs"][k], gs)
        pre = is_preset(state, k)
        row = {tr("Controller", "المتحكم"): k, "Kp": state["designs"][k]["kp"], "Ki": state["designs"][k]["ki"], "Kd": state["designs"][k]["kd"],
               tr("Gains", "الكسوب"): tr("MATLAB preset", "قيم MATLAB") if pre else tr("interactive", "تفاعلي")}
        for key in ("rise", "settling", "overshoot", "sse"):
            lab = REQ_LABEL[key]
            v = f"{r[key]:.4g} {lab[2]}" if np.isfinite(r[key]) else tr("Not defined", "غير معرّف")
            row[f"{tr(lab[0], lab[1])} ≤ {ct.REQUIREMENTS[key]:g} {lab[2]}"] = f"{v} · {_mark(ct.passes(key, r[key]))}"
        row[tr("Stable", "مستقر")] = "✓" if r["stable"] else "✕"
        rows.append(row)
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.caption(tr("Calculated here from the current gains (fine time grid, MATLAB stepinfo definitions). "
                  "Section F compares the preset results with the MATLAB reference values.",
                  "محسوبة هنا من الكسوب الحالية. القسم و يقارن نتائج القيم المعتمدة بمراجع MATLAB."))


def _label(preset: bool) -> str:
    return tr("CONTROL SYSTEM SIMULATION", "محاكاة نظام التحكم") if preset else tr("INTERACTIVE SIMULATION", "محاكاة تفاعلية")


def _step_compare(state: dict, gs) -> None:
    show = st.multiselect(tr("Curves shown", "المنحنيات المعروضة"), KINDS, default=KINDS, key="tf_show")
    t_end = st.select_slider(tr("Time window (s)", "النافذة الزمنية (ث)"), [0.25, 0.5, 1.0, 2.0], value=1.0, key="tf_twin")
    t = np.linspace(0, t_end, 4000)
    fig = go.Figure()
    fig.add_hline(y=1.0, line=dict(color=CREAM, width=1, dash="dash"), annotation_text=tr("Reference (setpoint = 1)", "المرجع"),
                  annotation_position="top right", annotation_font_color=MUTED)
    any_inter = False
    for k in show:
        g = state["designs"][k]
        num, den = ct.closed_loop(ctrl_tf(k, g), gs)
        _, y = signal.step(signal.lti(num, den), T=t)
        pre = is_preset(state, k)
        any_inter |= not pre
        fig.add_trace(go.Scatter(x=t, y=y, mode="lines", name=f"{k} · " + (tr("MATLAB gains", "كسوب MATLAB") if pre else tr("interactive", "تفاعلي")),
                                 line=dict(color=KIND_COLORS[k], width=2.2, dash="solid" if pre else "dash"),
                                 hovertemplate=f"{k}<br>t=%{{x:.4f}} s<br>θ/θref=%{{y:.4f}}<extra></extra>"))
    fig.update_layout(title=tr("Closed-loop step response · ", "استجابة الخطوة · ") + _label(not any_inter), height=440,
                      xaxis_title=tr("Time (s)", "الزمن (ث)"), yaxis_title=tr("Normalized angular position θ/θref", "الموضع الزاوي المعياري"))
    ui.plot(fig, key="tfd_step")
    st.caption(tr("Click legend entries to hide/show curves; drag to zoom, double-click to reset. Dashed = gains changed from the MATLAB preset.",
                  "انقر على عناصر المفتاح للإخفاء/الإظهار؛ اسحب للتكبير. المتقطع = كسوب معدلة."))


def _rlocus_tab(kind, g, gs, res) -> None:
    kp = float(g["kp"])
    if kp <= 0:
        ui.empty(tr("KP MUST BE > 0 FOR THE ROOT LOCUS", "يجب أن يكون Kp > 0"))
        return
    shape = ctrl_tf(kind, {"kp": 1.0, "ki": (g.get("ki") or 0) / kp, "kd": (g.get("kd") or 0) / kp, "n": None})
    kmax = st.slider(tr("Explore loop gain K = Kp from 0 to", "استكشاف الكسب K = Kp من 0 إلى"), 1.0, 2000.0,
                     float(min(2000.0, max(50.0, 10 * kp))), 1.0, key=f"tfd_kmax_{kind}")
    kx = st.slider(tr("Show closed-loop poles at K =", "عرض الأقطاب عند K ="), 0.0, float(kmax), float(min(kp, kmax)),
                   step=float(kmax) / 1000, key=f"tfd_kx_{kind}")
    ks, arr = ct.root_locus(shape, gs, kmax=kmax)
    oln, old = np.polymul(shape[0], gs[0]), np.polymul(shape[1], gs[1])
    olz = np.roots(ct._trim(oln)) if len(ct._trim(oln)) > 1 else []
    px = np.roots(np.polyadd(old, kx * np.asarray(oln)))
    fig = charts.root_locus_plot(ks, arr, px, np.roots(old), olz,
                                 tr(f"Root locus of L(s) = K·C₀(s)·G(s) · {kind} · poles shown at K = {kx:.4g}",
                                    f"المحل الهندسي · {kind} · الأقطاب عند K = {kx:.4g}"))
    xs = np.concatenate([np.real(arr[np.isfinite(arr)]).ravel(), [0.0]])
    xmax = max(5.0, float(np.nanmax(xs)) * 1.1 + 5)
    fig.add_vrect(x0=0, x1=xmax, fillcolor="#c9655a", opacity=0.10, line_width=0,
                  annotation_text=tr("unstable region (Re > 0)", "منطقة غير مستقرة"), annotation_position="top left",
                  annotation_font_color="#e58a7a")
    fig.add_vrect(x0=float(np.nanmin(xs)) * 1.1 - 5, x1=0, fillcolor="#4f7a58", opacity=0.06, line_width=0,
                  annotation_text=tr("stable region (Re < 0)", "منطقة مستقرة"), annotation_position="top right",
                  annotation_font_color="#8fc79a")
    ui.plot(fig, key=f"tfd_rl_{kind}")
    stable_x = bool(np.all(px.real < -1e-9))
    ui.chips([(tr(f"At K = {kx:.4g}: ", f"عند K = {kx:.4g}: ") + (tr("stable", "مستقر") if stable_x else tr("not asymptotically stable", "غير مستقر")),
               "ok" if stable_x else "bad")])
    st.caption("C₀(s) = C(s)/Kp = " + ct.tf_to_str(*shape) + tr(" · K scales all three gains together (Ki/Kp, Kd/Kp fixed), like MATLAB rlocus(L).",
                                                                 " · K يضرب الكسوب الثلاثة معًا كما في rlocus."))


def _pz_tab(res) -> None:
    L = res["L"]
    olp, olz = np.roots(ct._trim(L[1])), (np.roots(ct._trim(L[0])) if len(ct._trim(L[0])) > 1 else np.array([]))
    clz, clp = ct.poles_zeros(res["num"], res["den"])
    fig = go.Figure()
    fig.add_vline(x=0, line=dict(color="#4a3f35", width=1))
    fig.add_hline(y=0, line=dict(color="#4a3f35", width=1))
    for name, z, sym, col, fill in ((tr("Open-loop poles", "أقطاب الحلقة المفتوحة"), olp, "x", MUTED, None),
                                    (tr("Open-loop zeros", "أصفار الحلقة المفتوحة"), olz, "circle-open", MUTED, None),
                                    (tr("Closed-loop poles", "أقطاب الحلقة المغلقة"), clp, "x", THEO, None),
                                    (tr("Closed-loop zeros", "أصفار الحلقة المغلقة"), clz, "circle-open", GOLD, None)):
        if len(z):
            fig.add_trace(go.Scatter(x=np.real(z), y=np.imag(z), mode="markers", name=name,
                                     marker=dict(symbol=sym, size=13, color=col, line=dict(width=2.5, color=col)),
                                     hovertemplate=name + "<br>%{x:.4f} %{y:+.4f}j<extra></extra>"))
    fig.update_layout(title=tr("Pole-zero map · open loop L(s) and closed loop T(s)", "خريطة الأقطاب والأصفار"), height=420,
                      xaxis_title=tr("Real axis (1/s)", "المحور الحقيقي"), yaxis_title=tr("Imaginary axis (1/s)", "المحور التخيلي"))
    ui.plot(fig, key="tfd_pz")
    rows = [{tr("set", "المجموعة"): n, tr("value", "القيمة"): f"{p.real:.4f} {p.imag:+.4f}j"}
            for n, arr in ((tr("open-loop pole", "قطب مفتوح"), olp), (tr("open-loop zero", "صفر مفتوح"), olz),
                           (tr("closed-loop pole", "قطب مغلق"), clp), (tr("closed-loop zero", "صفر مغلق"), clz)) for p in arr]
    st.dataframe(pd.DataFrame(rows), hide_index=True)


def _bode_tab(kind, res) -> None:
    from plotly.subplots import make_subplots
    w, mag, ph = ct.bode(*res["L"], w=np.logspace(-1, 4, 2500))
    m = res["margins"]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08)
    fig.add_trace(go.Scatter(x=w, y=mag, mode="lines", name=tr("Magnitude |L(jω)|", "المقدار"), line=dict(color=THEO, width=2),
                             hovertemplate="ω=%{x:.4g} rad/s<br>%{y:.3f} dB<extra></extra>"), row=1, col=1)
    fig.add_trace(go.Scatter(x=w, y=ph, mode="lines", name=tr("Phase ∠L(jω)", "الطور"), line=dict(color=GOLD, width=2),
                             hovertemplate="ω=%{x:.4g} rad/s<br>%{y:.3f}°<extra></extra>"), row=2, col=1)
    fig.add_hline(y=0, line=dict(color=MUTED, width=1, dash="dot"), row=1, col=1)
    fig.add_hline(y=-180, line=dict(color=MUTED, width=1, dash="dot"), row=2, col=1)
    if np.isfinite(m["gain_crossover_rad_s"]):
        wc = m["gain_crossover_rad_s"]
        fig.add_vline(x=wc, line=dict(color=CREAM, width=1, dash="dash"))
        fig.add_trace(go.Scatter(x=[wc, wc], y=[-180, -180 + m["phase_margin_deg"]], mode="lines+markers", name=tr("Phase margin", "هامش الطور"),
                                 line=dict(color="#8fc79a", width=3), marker=dict(size=8)), row=2, col=1)
    if np.isfinite(m["phase_crossover_rad_s"]):
        wp = m["phase_crossover_rad_s"]
        fig.add_trace(go.Scatter(x=[wp, wp], y=[-m["gain_margin_db"], 0], mode="lines+markers", name=tr("Gain margin", "هامش الكسب"),
                                 line=dict(color="#e58a7a", width=3), marker=dict(size=8)), row=1, col=1)
    gm = "∞" if not np.isfinite(m["gain_margin"]) else f"{m['gain_margin_db']:.2f} dB"
    fig.update_layout(title=f"{kind} · L(s) = C(s)G(s) · GM = {gm}, PM = {ui.fmt(m['phase_margin_deg'], 2, '°')} "
                            f"(ωgc = {ui.fmt(m['gain_crossover_rad_s'], 4)} rad/s)", height=560)
    fig.update_xaxes(type="log", row=1, col=1)
    fig.update_xaxes(type="log", title_text=tr("Frequency ω (rad/s)", "التردد ω (راد/ث)"), row=2, col=1)
    fig.update_yaxes(title_text=tr("Magnitude (dB)", "المقدار (dB)"), row=1, col=1)
    fig.update_yaxes(title_text=tr("Phase (°)", "الطور (°)"), row=2, col=1)
    ui.plot(fig, key="tfd_bode")
    st.caption(tr("Phase crossover frequency: " + (f"{m['phase_crossover_rad_s']:.4g} rad/s" if np.isfinite(m["phase_crossover_rad_s"]) else
                  "not defined (the phase never reaches −180°), so the gain margin is infinite; it is not shown as 0."),
                  "تردد تقاطع الطور: " + (f"{m['phase_crossover_rad_s']:.4g} rad/s" if np.isfinite(m["phase_crossover_rad_s"]) else
                  "غير معرف (لا يصل الطور إلى −180°)، لذا هامش الكسب لا نهائي ولا يُعرض كصفر.")))


def _sim_t(res, t_end=None):
    p = np.roots(res["den"])
    if t_end is None:
        t_end = float(np.clip(8.0 / np.abs(p.real).min(), 0.3, 30.0)) if res["stable"] else 1.0
    return np.linspace(0, t_end, 4000)


def _error_tab(kind, res, preset) -> None:
    t = _sim_t(res)
    _, y = signal.step(signal.lti(res["num"], res["den"]), T=t)
    e = 1.0 - y
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=t, y=np.ones_like(t), mode="lines", name=tr("Reference r(t) = 1", "المرجع"), line=dict(color=CREAM, width=1, dash="dash")))
    fig.add_trace(go.Scatter(x=t, y=y, mode="lines", name=tr("Response y(t)", "الاستجابة"), line=dict(color=MUTED, width=1.5)))
    fig.add_trace(go.Scatter(x=t, y=e, mode="lines", name=tr("Tracking error e(t) = r − y", "خطأ التتبع"), line=dict(color=KIND_COLORS[kind], width=2.4),
                             hovertemplate="t=%{x:.4f} s<br>e=%{y:.4f}<extra></extra>"))
    fig.add_hline(y=0, line=dict(color="#4a3f35", width=1))
    fig.update_layout(title=f"{kind} · " + tr("tracking error vs time · ", "خطأ التتبع مقابل الزمن · ") + _label(preset), height=420,
                      xaxis_title=tr("Time (s)", "الزمن (ث)"), yaxis_title=tr("Normalized angle", "الزاوية المعيارية"))
    ui.plot(fig, key="tfd_err")
    st.caption(tr(f"Final error e(∞) = {100 * (1 - ct.dc_gain(res['num'], res['den'])):.3f} % of the step.",
                  f"الخطأ النهائي = {100 * (1 - ct.dc_gain(res['num'], res['den'])):.3f} % من الخطوة."))


def _u_tab(kind, res, gs, preset) -> None:
    t = _sim_t(res)
    u, imp = ct.control_signal(res["c"], gs, t)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=t, y=u, mode="lines", name=tr("Controller output u(t)", "خرج المتحكم u(t)"), line=dict(color=KIND_COLORS[kind], width=2.4),
                             hovertemplate="t=%{x:.4f} s<br>u=%{y:.4f}<extra></extra>"))
    if abs(imp) > 1e-12:
        fig.add_annotation(x=0, y=float(u[0]), text=tr(f"+ impulse {imp:.4g}·δ(t) at t = 0 (not drawn)", f"+ نبضة {imp:.4g}·δ(t) عند t = 0"),
                           showarrow=True, arrowhead=2, ax=80, ay=-40, font=dict(color=CREAM))
    fig.add_hline(y=0, line=dict(color="#4a3f35", width=1))
    fig.update_layout(title=f"{kind} · " + tr("control signal for a unit-step reference · ", "إشارة التحكم لخطوة وحدة · ") + _label(preset),
                      height=420, xaxis_title=tr("Time (s)", "الزمن (ث)"), yaxis_title=tr("u(t) (servo command units, normalized)", "u(t) (وحدات معيارية)"))
    ui.plot(fig, key="tfd_u")
    st.caption(tr("U(s)/R(s) = C/(1 + C·G), same simulation conditions as the step response. With an ideal derivative (Kd > 0) a step "
                  "reference produces an impulse of weight Kd at t = 0 (derivative kick), listed above instead of drawn. "
                  "This is the model's controller output, not a signal measured on the Arduino.",
                  "U/R = C/(1 + C·G) بنفس شروط المحاكاة. مع مشتقة مثالية ينتج نبضة وزنها Kd عند t = 0. هذا خرج المتحكم في النموذج وليس إشارة مقاسة."))


def _latex_tf(num, den) -> str:
    def poly(p):
        p = ct._trim(p)
        deg = len(p) - 1
        out = []
        for i, c in enumerate(p):
            k = deg - i
            if abs(c) < 1e-12:
                continue
            cs = f"{abs(c):.4g}"
            term = cs if k == 0 else (("" if abs(abs(c) - 1) < 1e-12 else cs) + ("s" if k == 1 else f"s^{{{k}}}"))
            out.append(("-" if c < 0 else "+") + term)
        s = "".join(out)
        return s[1:] if s.startswith("+") else s
    return r"\frac{%s}{%s}" % (poly(num), poly(den))


# ------------------------------------------------------------------ E
def _sec_e(state: dict) -> None:
    _, gs = plant(state)
    ui.section(tr("E · Root locus & stability", "هـ · المحل الهندسي والاستقرار"))
    ui.src_line("THEORETICAL", tr("Computed from the actual model Gs(s) and the gains entered in section D.",
                                  "محسوب من النموذج الفعلي Gs(s) والكسوب المدخلة في القسم د."))
    opts = [k for k in KINDS if designed(state, k)]
    kind = st.segmented_control(tr("Controller", "المتحكم"), opts, default="PID", required=True, key="tfe_kind")
    g = state["designs"][kind]
    kp = float(g["kp"])
    if kp <= 0:
        ui.empty(tr("KP MUST BE > 0 FOR THE ROOT LOCUS", "يجب أن يكون Kp > 0"))
        return
    # C(s) = Kp · C0(s): the locus varies K = Kp with Ki/Kp and Kd/Kp fixed
    shape = ctrl_tf(kind, {"kp": 1.0, "ki": (g.get("ki") or 0) / kp, "kd": (g.get("kd") or 0) / kp, "n": g.get("n")})
    c = ctrl_tf(kind, g)
    num, den = ct.closed_loop(c, gs)
    kmax = st.slider(tr("Gain range on the locus: K = Kp from 0 to", "مدى الكسب: K = Kp من 0 إلى"), 1.0, 1000.0,
                     float(max(50.0, 4 * kp)), 1.0, key="tfe_kmax")
    ks, arr = ct.root_locus(shape, gs, kmax=kmax)
    oln, old = np.polymul(shape[0], gs[0]), np.polymul(shape[1], gs[1])
    olz = np.roots(ct._trim(oln)) if len(ct._trim(oln)) > 1 else []
    a, b = st.columns([1.3, 1])
    with a:
        ui.plot(charts.root_locus_plot(ks, arr, np.roots(den), np.roots(old), olz,
                                       tr(f"Root locus of 1 + K·C₀(s)·Gs(s) · {kind} · current K = {kp:g}",
                                          f"المحل الهندسي · {kind} · K الحالي = {kp:g}")), key="tfe_rl")
    with b:
        z, p = ct.poles_zeros(num, den)
        ui.plot(charts.pz_map(p, z, tr(f"Pole-zero map of T(s) · {kind}", f"خريطة الأقطاب والأصفار · {kind}"), height=420), key="tfe_pz")
    st.caption("C₀(s) = C(s)/Kp = " + ct.tf_to_str(*shape))
    # gain variation
    ui.section(tr("Gain variation", "تغيّر الكسب"))
    rows = []
    for mult in (0.25, 0.5, 1, 2, 4, 8):
        k = kp * mult
        gg = {"kp": k, "ki": (g.get("ki") or 0) * mult, "kd": (g.get("kd") or 0) * mult, "n": g.get("n")}
        n_, d_ = ct.closed_loop(ctrl_tf(kind, gg), gs)
        pl = np.roots(d_)
        _, _, mm = _resp(n_, d_)
        zmin = min((-r.real / abs(r) for r in pl if abs(r) > 1e-12), default=np.nan)
        rows.append({"K = Kp": round(k, 4), tr("closed-loop poles", "أقطاب الحلقة المغلقة"): ", ".join(f"{r.real:.2f}{r.imag:+.2f}j" for r in pl),
                     tr("min ζ", "أدنى ζ"): round(zmin, 4), tr("stable", "مستقر"): "✓" if ct.is_stable(d_) else "✗",
                     "%OS": round(mm.get("overshoot_pct", np.nan), 2) if mm.get("stable") else None,
                     "Ts 2% (s)": round(mm.get("settling_2pct", np.nan), 4) if mm.get("stable") else None,
                     "ess %": round(mm.get("ess_pct", np.nan), 3) if mm.get("stable") else None})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption(tr("Ki and Kd are scaled with Kp so the controller zeros stay fixed while K moves along the locus.",
                  "يُضرب Ki وKd مع Kp لتبقى أصفار المتحكم ثابتة."))
    # Routh
    ui.section(tr("Routh–Hurwitz criterion", "معيار راوث–هورفيتز"))
    st.latex(r"\text{Characteristic polynomial: } " + _latex_tf([1], den).split("}{", 1)[1][:-1] + "=0")
    rws, first, changes, notes = ct.routh(den)
    n = len(ct._trim(den)) - 1
    rt = pd.DataFrame(rws, index=[f"s{str(n - i).translate(str.maketrans('0123456789', '⁰¹²³⁴⁵⁶⁷⁸⁹'))}" for i in range(len(rws))])
    rt.columns = [f"c{j + 1}" for j in range(rt.shape[1])]
    st.dataframe(rt.round(5), width="content")
    for nt in notes:
        st.caption("• " + nt)
    v, s_ = _verdict(den)
    coef_ok = bool(np.all(ct._trim(den) > 0))
    ui.chips([(tr(f"{changes} sign change(s) in the first column → {changes} right-half-plane pole(s)",
                  f"{changes} تغير إشارة في العمود الأول ← {changes} قطب في النصف الأيمن"), "ok" if changes == 0 else "bad"),
              (v, s_)])
    # interpretation (generated from the results above)
    ui.section(tr("Interpretation", "التفسير"))
    pts = []
    unstable_k = next((float(k) for k, r in zip(ks, arr) if np.any(np.nan_to_num(r.real, nan=-1) > 1e-9)), None)
    pts.append(tr(f"Within K = 0…{kmax:g} the locus " + ("stays in the left half-plane: the loop is stable for every gain in this range."
                                                         if unstable_k is None else f"crosses into the right half-plane at K ≈ {unstable_k:.3g}: the loop is unstable above it."),
                  f"ضمن K = 0…{kmax:g} " + ("يبقى المحل في النصف الأيسر: الحلقة مستقرة لكل الكسوب." if unstable_k is None
                                           else f"يعبر إلى النصف الأيمن عند K ≈ {unstable_k:.3g}.")))
    pts.append(tr(f"Routh: all {len(first)} first-column entries " + ("are positive" if changes == 0 else "do not share one sign") +
                  f"{' and all coefficients are positive' if coef_ok else ''}, so the current design is " + v.split(":")[0].lower() + ".",
                  "راوث: " + ("كل عناصر العمود الأول موجبة" if changes == 0 else "يوجد تغير في الإشارة") + "، لذا التصميم الحالي " + v.split(":")[0] + "."))
    re_parts = ", ".join(f"{v:g}" for v in sorted({round(float(r.real), 3) for r in np.roots(den)}))
    if kind == "P":
        pts.append(tr(f"With P control the complex poles move vertically (real part fixed at {gs[1][1] / -2:.4g}): raising Kp raises ωn and overshoot "
                      "but does not shorten the settling time, and ess = 1/(1+Kp) never reaches zero.",
                      f"مع P تتحرك الأقطاب عموديًا (الجزء الحقيقي ثابت عند {gs[1][1] / -2:.4g}): زيادة Kp ترفع التجاوز ولا تحسن زمن الاستقرار."))
    else:
        dom = max(np.roots(den), key=lambda r: r.real)
        pts.append(tr(f"Dominant closed-loop pole at {dom.real:.3f}{dom.imag:+.3f}j (real parts: {re_parts}).",
                      f"القطب المسيطر عند {dom.real:.3f}{dom.imag:+.3f}j."))
    for p_ in pts:
        st.markdown("• " + p_)


# ------------------------------------------------------------------ F
METRIC_COLS = [("rise", "Rise (s)", 6), ("peak", "Peak (s)", 6), ("settling", "Settling (s)", 6),
               ("overshoot", "OS (%)", 4), ("sse", "SSE (%)", 4)]


def _matlab_script(state: dict) -> str:
    """MATLAB script equivalent to the dashboard computation (same form as RASID_PID_Complete_Analysis.m)."""
    _, gs = plant(state)
    num = " ".join(f"{v:.6g}" for v in gs[0])
    den = " ".join(f"{v:.6g}" for v in gs[1])
    lines = ["% RASID - Servo 2 control system simulation (generated by the RASID dashboard)",
             "% Plant and unity feedback as in RASID_PID_Complete_Analysis.m; pid() uses an ideal derivative.",
             "clc; clear; close all;",
             f"G = tf([{num}],[{den}]);"]
    for k in KINDS:
        g = state["designs"][k]
        tag = "approved MATLAB preset" if is_preset(state, k) else "interactive gains from the dashboard"
        lines += [f"C_{k} = pid({g['kp']:.8g}, {g.get('ki') or 0:.8g}, {g.get('kd') or 0:.8g});   % {tag}",
                  f"T_{k} = feedback(C_{k}*G, 1);"]
    lines += ["names = {'P','PI','PD','PID'}; T = {T_P, T_PI, T_PD, T_PID};",
              "fprintf('%-4s %10s %10s %10s %10s %10s\\n','ctrl','Rise','Peak','Settling','OS%','SSE%');",
              "for k = 1:4",
              "    S = stepinfo(T{k}); ess = 100*abs(1 - dcgain(T{k}));",
              "    fprintf('%-4s %10.6f %10.6f %10.6f %10.4f %10.4f\\n', names{k}, S.RiseTime, S.PeakTime, S.SettlingTime, S.Overshoot, ess);",
              "end",
              "L = C_PID*G; [Gm, Pm, Wcg, Wcp] = margin(L)",
              "pole(T_PID), zero(T_PID)",
              "figure; step(T_P, T_PI, T_PD, T_PID); grid on; legend(names);",
              "figure; rlocus(L); grid on;  figure; margin(L); grid on;  figure; pzmap(T_PID); grid on;"]
    return "\n".join(lines)


def _fmt_c(z) -> str:
    return f"{z.real:.4f} {'+' if z.imag >= 0 else '−'} j{abs(z.imag):.4f}" if abs(z.imag) > 1e-9 else f"{z.real:.4f}"


def _num_or_nd(v, d=4, unit="") -> str:
    """Show a value; ∞ stays ∞ and undefined (NaN) is 'Not defined' — never 0."""
    if v is None:
        return tr("Not reported", "غير مذكور")
    if isinstance(v, float) and np.isinf(v):
        return "∞ (Inf)"
    if isinstance(v, float) and np.isnan(v):
        return tr("Not defined (NaN)", "غير معرّف (NaN)")
    return f"{v:.{d}f}{unit}"


def _sec_f(state: dict) -> None:
    _, gs = plant(state)
    ui.section(tr("F · MATLAB reference & validation", "و · مرجع MATLAB والتحقق"))
    st.markdown(ui.src("MATLAB") + " " + ui.esc(tr("Values reported by the project's MATLAB run (RASID_PID_Complete_Analysis.m).",
                                                     "القيم الناتجة من تشغيل MATLAB الخاص بالمشروع.")) + "<br>" +
                ui.src("THEORETICAL") + " " + ui.esc(tr("Values computed by this dashboard (Python / SciPy) for the same plant, controllers and "
                                                         "definitions (stepinfo: rise 10–90 %, settling band 2 %).",
                                                         "قيم تحسبها لوحة التحكم (بايثون) للنظام والمتحكمات والتعاريف نفسها.")),
                unsafe_allow_html=True)
    if state["source"] != "pdf" or abs(state["kdc"] - 1.0) > 1e-12:
        st.warning(tr("The plant in section A is not the PDF model, so dashboard values below will not match MATLAB.",
                      "النموذج في القسم أ ليس نموذج الملف، لذا لن تطابق القيم MATLAB."))
    # 1. presets vs MATLAB
    ui.section(tr("1 · Approved MATLAB gains and reference results vs dashboard (at the preset gains)",
                  "١ · كسوب MATLAB المعتمدة ونتائجها مقابل لوحة التحكم"))
    rows = []
    for k in KINDS:
        p = ct.MATLAB_PRESETS[k]
        r = sim_metrics(k, p, gs)
        ref = ct.MATLAB_RESULTS[k]
        for key, lab, d in METRIC_COLS:
            mv, pv = ref[key], r[key]
            rows.append({tr("Controller", "المتحكم"): k, "Kp": p["kp"], "Ki": p["ki"], "Kd": p["kd"], tr("Metric", "المقياس"): lab,
                         tr("MATLAB reference", "مرجع MATLAB"): (round(mv, d) if np.isfinite(mv) else tr("Not reported", "غير مذكور")),
                         tr("Dashboard", "لوحة التحكم"): round(pv, d) if np.isfinite(pv) else tr("Not defined", "غير معرّف"),
                         tr("Difference", "الفرق"): (f"{pv - mv:+.{d}f}" if np.isfinite(mv) and np.isfinite(pv) else "—")})
    df = pd.DataFrame(rows).astype(str)
    st.dataframe(df, hide_index=True, height=min(740, 36 * (len(df) + 1)))
    st.caption(tr("Small differences (rise ≈ 0.1 ms, overshoot < 0.08 %) come from the time grid: MATLAB's step() picks its own sample "
                  "spacing, while the dashboard uses 40 000 points. “Not reported” = the MATLAB summary gives no peak time for that controller.",
                  "الفروق الصغيرة سببها شبكة الزمن: يختار MATLAB تباعد العينات بنفسه بينما تستخدم اللوحة 40000 نقطة. "
                  "«غير مذكور» = لا يذكر ملخص MATLAB زمن القمة لهذا المتحكم."))
    # 2. PID stability reference
    ui.section(tr("2 · Final PID: stability reference vs dashboard", "٢ · PID النهائي: مرجع الاستقرار مقابل اللوحة"))
    pid = sim_metrics("PID", ct.MATLAB_PRESETS["PID"], gs)
    z, pl = ct.poles_zeros(pid["num"], pid["den"])
    mg = pid["margins"]
    ref = ct.MATLAB_PID_STABILITY
    srt = lambda arr: sorted(arr, key=lambda c: (round(c.real, 3), c.imag))
    st_rows = [
        (tr("Closed-loop poles", "أقطاب الحلقة المغلقة"), ", ".join(_fmt_c(c) for c in srt(ref["poles"])), ", ".join(_fmt_c(c) for c in srt(pl))),
        (tr("Closed-loop zeros", "أصفار الحلقة المغلقة"), ", ".join(_fmt_c(c) for c in srt(ref["zeros"])), ", ".join(_fmt_c(c) for c in srt(z))),
        (tr("Gain margin", "هامش الكسب"), _num_or_nd(ref["gain_margin"]), _num_or_nd(mg["gain_margin"])),
        (tr("Phase margin", "هامش الطور"), _num_or_nd(ref["phase_margin_deg"], 4, "°"), _num_or_nd(mg["phase_margin_deg"], 4, "°")),
        (tr("Gain crossover ωgc", "تردد عبور الكسب"), _num_or_nd(ref["gain_crossover_rad_s"], 4, " rad/s"), _num_or_nd(mg["gain_crossover_rad_s"], 4, " rad/s")),
        (tr("Phase crossover ωpc", "تردد عبور الطور"), _num_or_nd(ref["phase_crossover_rad_s"]), _num_or_nd(mg["phase_crossover_rad_s"])),
        (tr("Stability", "الاستقرار"), tr("Stable", "مستقر"), tr("Stable", "مستقر") if pid["stable"] else tr("Unstable", "غير مستقر")),
    ]
    st.dataframe(pd.DataFrame(st_rows, columns=[tr("Quantity", "الكمية"), tr("MATLAB reference", "مرجع MATLAB"),
                                                tr("Dashboard", "لوحة التحكم")]), hide_index=True)
    st.caption(tr("The phase of L(s) = C(s)G(s) never reaches −180°, so the phase crossover frequency does not exist and the gain margin is "
                  "infinite. It is shown as “Not defined”, never as 0.",
                  "طور L(s) لا يصل إلى −180°، لذا لا يوجد تردد عبور للطور وهامش الكسب لانهائي. يُعرض «غير معرّف» وليس 0."))
    # 3. requirements
    ui.section(tr("3 · Requirement assessment at the MATLAB gains", "٣ · تقييم المتطلبات عند كسوب MATLAB"))
    rq = []
    for k in KINDS:
        r = sim_metrics(k, ct.MATLAB_PRESETS[k], gs)
        row = {tr("Controller", "المتحكم"): k}
        for key in ("rise", "settling", "overshoot", "sse"):
            lab = REQ_LABEL[key]
            row[f"{tr(lab[0], lab[1])} ≤ {ct.REQUIREMENTS[key]:g} {lab[2]}"] = f"{r[key]:.4g} {lab[2]} · {_mark(ct.passes(key, r[key]))}"
        rq.append(row)
    st.dataframe(pd.DataFrame(rq), hide_index=True)
    st.caption(tr("Only the PID controller meets all four requirements; this is a control system simulation result, not a hardware result.",
                  "متحكم PID وحده يحقق المتطلبات الأربعة؛ هذه نتيجة محاكاة وليست نتيجة على العتاد."))
    # 4. script
    ui.section(tr("4 · Equivalent MATLAB script (current gains)", "٤ · سكربت MATLAB المكافئ (الكسوب الحالية)"))
    script = _matlab_script(state)
    st.code(script, language="matlab")
    st.download_button(tr("Download .m script", "تنزيل السكربت"), script.encode(), "RASID_control_simulation.m", mime="text/plain", key="tff_dl")
    st.caption(tr("MATLAB is not run by this dashboard. The engine reproduces MATLAB's tf/feedback/stepinfo/margin/rlocus/pzmap calculations "
                  "in Python; table 1 and 2 show how closely.",
                  "لا تشغّل اللوحة MATLAB. يعيد المحرك حسابات MATLAB في بايثون؛ يوضح الجدولان ١ و٢ مدى التطابق."))


def _identification() -> None:
    st.caption(tr("PDF section 04: command a small step (e.g. 80° → 100°) and measure %OS, peak time and final value. "
                  "Default values are the PDF's illustrative example, not a measurement.",
                  "القسم 04: أعطِ خطوة صغيرة وقِس التجاوز وزمن القمة والقيمة النهائية. القيم الافتراضية مثال توضيحي."))
    c1, c2, c3, c4 = st.columns(4)
    os_ = c1.number_input("%OS", 0.1, 90.0, 16.3, 0.1)
    tp = c2.number_input("Tp (s)", 0.01, 2.0, 0.145, 0.005, format="%.3f")
    fin = c3.number_input(tr("Final change (°)", "التغير النهائي (°)"), 0.1, 90.0, 19.6, 0.1)
    step = c4.number_input(tr("Commanded step (°)", "الخطوة المأمورة (°)"), 0.1, 90.0, 20.0, 0.5)
    d = ct.PhysParams().derived()
    r = ct.identify_from_step(os_, tp, fin, step, d["KT"], d["B"])
    ui.table(pd.DataFrame([["ζ = −ln OS / √(π² + ln² OS)", f"{r['zeta']:.4f}"],
                           ["ωn = π / (Tp √(1 − ζ²))", f"{r['wn']:.3f} rad/s"],
                           ["Kdc", f"{r['Kdc']:.4f}"],
                           ["J = B / (2 ζ ωn)", f"{r['J']:.3e} kg·m²"],
                           ["Ks = ωn² J / KT", f"{r['Ks']:.3f} V/rad"],
                           ["Gs(s)", f"{r['Gs_num']:.1f} / (s² + {r['Gs_den'][1]:.2f}s + {r['Gs_den'][2]:.1f})"]],
                          columns=[tr("Quantity", "الكمية"), tr("Value", "القيمة")]))
