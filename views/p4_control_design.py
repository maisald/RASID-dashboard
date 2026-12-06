"""Page 4 - Control Design & Analysis (dynamic calculations, tables, root locus)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from components.branding import callout, footer, page_header, section, show_chart
from components.charts import chart_pole_zero, chart_requirements, chart_root_locus, chart_step_compare
from components.metrics import fnum, html_table
from components.state import system_status
from core.config import (COURSE_B, COURSE_KA, COURSE_KD, COURSE_KI, COURSE_KP, COURSE_M, CONTROLLERS, REQ_OVERSHOOT_PCT,
                         REQ_SETTLING_S)
from core.control_system import (CONTROLLER_EQ, analyse, controller_gains, is_pure_second_order, plant_tf, root_locus,
                                 second_order_summary)
from core.transfer_functions import fmt_complex, poly_latex, poly_text, tf_latex, tf_text


def _reset_course() -> None:
    ss = st.session_state
    ss.cfg_m, ss.cfg_b, ss.cfg_ka = COURSE_M, COURSE_B, COURSE_KA
    ss.cfg_kp, ss.cfg_ki, ss.cfg_kd = COURSE_KP, COURSE_KI, COURSE_KD
    ss.rl_kp = COURSE_KP


def analysis_inputs() -> dict:
    """Current plant/controller settings from session state (shared with the comparison page)."""
    ss = st.session_state
    rise = "10-90" if ss.cfg_rise.startswith("10") else "0-100"
    return dict(plant=plant_tf(ss.cfg_m, ss.cfg_b, ss.cfg_ka), kp=ss.cfg_kp, ki=ss.cfg_ki, kd=ss.cfg_kd,
                tol=ss.cfg_tol / 100.0, rise=rise)


def run_all(inp: dict, kinds=CONTROLLERS) -> dict:
    return {k: analyse(k, inp["kp"], inp["ki"], inp["kd"], inp["plant"], inp["tol"], inp["rise"]) for k in kinds}


def reason_cell(value, note, nd=3) -> str:
    return fnum(value, nd) if np.isfinite(value) else "N/A"


def render(ds) -> None:
    ss = st.session_state
    status, kind = system_status(ds)
    page_header("Control Design & Analysis", "Closed-loop calculations from the MEN 322 course model (theoretical)", ds.mode_label, status, kind)
    callout("<b>THEORETICAL.</b> Everything on this page is calculated from transfer functions of the course model. It is not a measurement of the physical prototype.", "theory")

    section("Plant and controller parameters")
    c = st.columns([1, 1, 1, 0.9])
    c[0].number_input("Mass m (kg)", 0.01, 1000.0, step=0.1, key="cfg_m", format="%.3f")
    c[1].number_input("Damping b (N·s/m)", 0.0, 1000.0, step=0.1, key="cfg_b", format="%.3f")
    c[2].number_input("Actuator gain Ka", 0.001, 1000.0, step=0.1, key="cfg_ka", format="%.3f")
    c[3].button("Reset to course example", on_click=_reset_course, help="m = 1, b = 2, Ka = 1, Kp = 9, Ki = 1, Kd = 4")
    ctrl = st.radio("Controller", CONTROLLERS, horizontal=True, key="cfg_ctrl")
    g = st.columns(3)
    g[0].number_input("Kp", 0.0, 10000.0, step=0.5, key="cfg_kp", format="%.3f")
    g[1].number_input("Ki", 0.0, 10000.0, step=0.1, key="cfg_ki", format="%.3f", disabled="I" not in ctrl)
    g[2].number_input("Kd", 0.0, 10000.0, step=0.1, key="cfg_kd", format="%.3f", disabled="D" not in ctrl)
    d = st.columns(2)
    d[0].selectbox("Rise-time definition", ["0-100 % (course)", "10-90 %"], key="cfg_rise")
    d[1].selectbox("Settling band (%)", [2, 5], key="cfg_tol")
    example = (ss.cfg_m, ss.cfg_b, ss.cfg_ka, ss.cfg_kp, ss.cfg_ki, ss.cfg_kd) == (COURSE_M, COURSE_B, COURSE_KA, COURSE_KP, COURSE_KI, COURSE_KD)
    callout("Course example values (m = 1, b = 2, Ka = 1, Kp = 9, Ki = 1, Kd = 4) are <b>illustrative starting values, not experimentally optimised gains</b>."
            + ("" if example else " You have changed them."), "demo")

    inp = analysis_inputs()
    plant = inp["plant"]
    res = run_all(inp)
    a = res[ctrl]
    T, L = a["T"], a["L"]
    m = a["metrics"]

    # ------------------------------------------------------------------ equations
    section(f"Selected controller: {ctrl}")
    st.latex(CONTROLLER_EQ[ctrl])
    st.latex(tf_latex(plant, r"G_p(s)"))
    st.latex(tf_latex(L, "L(s)=C(s)G_p(s)"))
    st.latex(tf_latex(T, "T(s)"))
    st.latex(rf"\text{{Characteristic equation: }}\;{poly_latex(a['char_poly'])}=0")
    pz = st.columns(2)
    pz[0].markdown("**Closed-loop poles**  \n" + "  \n".join(f"s = {fmt_complex(p)}" for p in a["poles"]))
    pz[1].markdown("**Closed-loop zeros**  \n" + ("  \n".join(f"s = {fmt_complex(z)}" for z in a["zeros"]) if len(a["zeros"]) else "none"))
    if not a["stable"]:
        callout("⚠ <b>UNSTABLE</b>: at least one closed-loop pole has a positive real part. Time-domain metrics are N/A.", "alert")

    # ------------------------------------------------------------------ worked P example
    section("Worked example — P controller", "Standard second-order formulas are shown only because P control of this plant gives a pure second-order T(s).")
    ap = res["P"]
    so = second_order_summary(ap["T"])
    if so and so["textbook_valid"]:
        kp, mm, bb, ka = ss.cfg_kp, ss.cfg_m, ss.cfg_b, ss.cfg_ka
        ms = "s" if mm == 1 else f"{mm:g}s"
        st.latex(rf"L(s)=\frac{{{kp * ka:.4g}}}{{s({ms}+{bb:g})}}\quad\Rightarrow\quad T(s)=\frac{{{kp * ka / mm:.4g}}}{{s^2+{bb / mm:.4g}s+{kp * ka / mm:.4g}}}")
        st.latex(rf"\omega_n=\sqrt{{K_pK_a/m}}=\sqrt{{{kp * ka / mm:.4g}}}={so['wn']:.4g}\ \text{{rad/s}}\qquad "
                 rf"\zeta=\frac{{b}}{{2m\omega_n}}=\frac{{{bb:g}}}{{2\cdot{mm:g}\cdot{so['wn']:.4g}}}={so['zeta']:.4g}")
        if 0 < so["zeta"] < 1:
            st.latex(rf"\omega_d=\omega_n\sqrt{{1-\zeta^2}}={so['wd']:.4g}\qquad \%OS=100\,e^{{-\zeta\pi/\sqrt{{1-\zeta^2}}}}={so['overshoot']:.2f}\%")
            st.latex(rf"T_p=\frac{{\pi}}{{\omega_d}}={so['peak']:.4g}\ \text{{s}}\qquad T_s\approx\frac{{4}}{{\zeta\omega_n}}={so['settle']:.4g}\ \text{{s}}\qquad "
                     rf"T_r=\frac{{\pi-\cos^{{-1}}\zeta}}{{\omega_d}}={so['rise']:.4g}\ \text{{s}}")
            pm = ap["metrics"]
            html_table(pd.DataFrame([
                ("Natural frequency ωn", f"{so['wn']:.4g} rad/s", "—"),
                ("Damping ratio ζ", f"{so['zeta']:.4g}", "—"),
                ("Damped frequency ωd", f"{so['wd']:.4g} rad/s", "—"),
                ("Percent overshoot", f"{so['overshoot']:.2f} %", f"{pm['overshoot']:.2f} %"),
                ("Peak time Tp", f"{so['peak']:.4g} s", fnum(pm["peak"], 4, "s")),
                ("Settling time Ts (2 %)", f"{so['settle']:.4g} s  (≈ 4/ζωn)", fnum(pm["settle"], 3, "s") + "  (±" + f"{ss.cfg_tol}" + " % band)"),
                ("Rise time Tr (0–100 %)", f"{so['rise']:.4g} s", fnum(pm["rise"], 4, "s") if inp["rise"] == "0-100" else "see 0–100 % option"),
                ("Steady-state error (unit step)", "0", fnum(pm["ess"], 3)),
            ], columns=["Parameter", "Textbook formula", "Numerical simulation"]))
            st.caption("Ts ≈ 4/(ζωn) is an approximation; the simulated settling time is measured from the actual response.")
        else:
            callout("ζ ≥ 1 or ζ ≤ 0: the under-damped formulas (overshoot, peak time, ωd) do not apply. Use the numerical simulation below.", "warn")
    else:
        callout("With these plant values the P-controller closed loop is not a standard second-order system with unity DC gain, so the textbook formulas are skipped. "
                "Numerical results below are still valid.", "warn")

    # ------------------------------------------------------------------ Table 1
    section("Table 1 — System parameters")
    html_table(pd.DataFrame([
        ("Mass", "m", f"{ss.cfg_m:g}", "kg"), ("Damping coefficient", "b", f"{ss.cfg_b:g}", "N·s/m"),
        ("Actuator gain", "Ka", f"{ss.cfg_ka:g}", "as defined in course model"),
        ("Proportional gain", "Kp", f"{ss.cfg_kp:g}", "controller gain"),
        ("Integral gain", "Ki", f"{ss.cfg_ki:g}", "controller gain"),
        ("Derivative gain", "Kd", f"{ss.cfg_kd:g}", "controller gain"),
    ], columns=["Parameter", "Symbol", "Value", "Unit"]))
    st.caption("Illustrative course-example values" + ("." if example else " (modified by you)."))

    # ------------------------------------------------------------------ Table 2
    section(f"Table 2 — Closed-loop characteristics ({ctrl} controller)")
    so_sel = second_order_summary(T)
    nonstd = "N/A — closed loop is order " + str(T.order) + (" with a zero" if len(a["zeros"]) else "") + ": second-order formulas do not apply"
    rows = [("Closed-loop transfer function", tf_text(T)), ("Characteristic equation", poly_text(a["char_poly"]) + " = 0"),
            ("Closed-loop poles", ",  ".join(fmt_complex(p) for p in a["poles"])),
            ("Natural frequency ωn", f"{so_sel['wn']:.4g} rad/s" if so_sel else nonstd),
            ("Damping ratio ζ", f"{so_sel['zeta']:.4g}" if so_sel else nonstd),
            ("Damped natural frequency ωd", f"{so_sel['wd']:.4g} rad/s" if so_sel and np.isfinite(so_sel["wd"]) else nonstd if not so_sel else "N/A (ζ ≥ 1)"),
            ("Rise time", fnum(m["rise"], 4, "s") if np.isfinite(m["rise"]) else "N/A — " + m["notes"].get("rise", "")),
            ("Peak time", fnum(m["peak"], 4, "s") if np.isfinite(m["peak"]) else "N/A — " + m["notes"].get("peak", "")),
            (f"Settling time (±{ss.cfg_tol} %)", fnum(m["settle"], 3, "s") if np.isfinite(m["settle"]) else "N/A — " + m["notes"].get("settle", "")),
            ("Percent overshoot", fnum(m["overshoot"], 2, "%") if np.isfinite(m["overshoot"]) else "N/A — " + m["notes"].get("overshoot", "")),
            ("Steady-state error (unit step)", fnum(m["ess"], 4) if np.isfinite(m["ess"]) else "N/A — " + m["notes"].get("ess", ""))]
    html_table(pd.DataFrame(rows, columns=["Item", "Value"]))

    # ------------------------------------------------------------------ Table 3
    section("Table 3 — Controller comparison (current gains)")
    rows = []
    for k in CONTROLLERS:
        r = res[k]
        mm_ = r["metrics"]
        gains = ", ".join(f"{n}={v:g}" for n, v in controller_gains(k, ss.cfg_kp, ss.cfg_ki, ss.cfg_kd).items())
        verdicts = [v for v, _ in r["req"].values()]
        rows.append((k, tf_text(r["C"]), gains, f"{len(r['poles'])} / {len(r['zeros'])}", "Stable" if r["stable"] else "UNSTABLE",
                     fnum(mm_["rise"], 3, "s"), fnum(mm_["settle"], 3, "s"), fnum(mm_["overshoot"], 2, "%"), fnum(mm_["ess"], 4),
                     f"{verdicts.count('PASS')}/3 pass"))
    html_table(pd.DataFrame(rows, columns=["Controller", "C(s)", "Gains", "Closed-loop poles / zeros", "Stability", "Rise", "Settling", "%OS", "e_ss", "Requirements"]))
    st.caption("N/A means the metric cannot be computed reliably (e.g. unstable loop, or an over-damped response that never reaches its final value).")

    # ------------------------------------------------------------------ Table 4
    section(f"Table 4 — Design requirements ({ctrl} controller)")
    req = a["req"]
    html_table(pd.DataFrame([
        ("Settling time", f"Ts ≤ {REQ_SETTLING_S:g} s", fnum(req["Settling time"][1], 3, "s"), req["Settling time"][0]),
        ("Percent overshoot", f"%OS ≤ {REQ_OVERSHOOT_PCT:g} %", fnum(req["Percent overshoot"][1], 2, "%"), req["Percent overshoot"][0]),
        ("Steady-state error", "e_ss = 0", fnum(req["Steady-state error"][1], 4), req["Steady-state error"][0]),
    ], columns=["Requirement", "Target", "Result", "Verdict"]))
    st.caption("Requirements come from the course material and are never adjusted to force a pass.")
    show_chart(chart_requirements({ctrl: a}), "cd_req", 330)

    # ------------------------------------------------------------------ plots
    section("Step response and pole-zero map (simulated)")
    tmax = float(st.slider("Time axis (s)", 2.0, 40.0, 10.0, 0.5, key="cd_tmax"))
    left, right = st.columns([1.5, 1])
    with left:
        show_chart(chart_step_compare({ctrl: a}, True, True, True, tmax, f"{ctrl} controller — unit-step response"), "cd_step")
    with right:
        show_chart(chart_pole_zero({ctrl: a}, f"{ctrl}: closed-loop poles and zeros"), "cd_pz")

    # ------------------------------------------------------------------ root locus
    section("Root locus", "L(s) = Kp · Gp(s). Move the slider to place the closed-loop poles.")
    ss.setdefault("rl_kp", float(ss.cfg_kp))
    st.slider("Proportional gain Kp", 0.0, 100.0, step=0.5, key="rl_kp")
    kp_sel = float(ss.rl_kp)
    ks, roots = root_locus(plant.num, plant.den, max(40.0, 2.5 * kp_sel))
    sel = np.roots(np.polyadd(plant.den, kp_sel * plant.num))
    rl = st.columns([1.5, 1])
    with rl[0]:
        show_chart(chart_root_locus(ks, roots, kp_sel, sel, plant.poles(), plant.zeros()), "cd_rl")
    with rl[1]:
        st.markdown(f"**Closed-loop poles at Kp = {kp_sel:g}**")
        for p in sel:
            st.markdown(f"- s = {fmt_complex(p)}")
        sp = np.polyadd(plant.den, kp_sel * plant.num)
        if len(sp) == 3 and sp[0] > 0 and sp[2] > 0:
            wn, zt = float(np.sqrt(sp[2] / sp[0])), float(sp[1] / (2 * np.sqrt(sp[0] * sp[2])))
            st.markdown(f"ωn = {wn:.3f} rad/s · ζ = {zt:.3f}")
            st.markdown("**Over-damped / critically damped** (real poles)" if zt >= 1 else "**Under-damped** (complex poles)")
        st.markdown("**Stable** (all poles in the left half-plane)" if np.all(sel.real < 0) else "**Unstable**")
        st.caption("For L = Kp/(s(s+2)) the branches leave 0 and −2, meet at −1 (Kp = 1) and then move vertically.")
    footer()
