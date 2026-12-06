"""Page 3 - System Modeling & Control (theory, block diagrams, open vs closed loop)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from components.branding import callout, footer, page_header, section, show_chart
from components.diagrams import closed_loop_diagram, open_loop_diagram
from components.metrics import html_table
from components.state import system_status
from core.control_system import plant_tf
from core.transfer_functions import tf_latex

COMPARISON = pd.DataFrame([
    ("Reference input", "Commanded servo angle (predetermined scan)", "Desired output r(t)"),
    ("Feedback", "No correction feedback", "Measured output y(t) fed back"),
    ("Error calculation", "Not used for correction", "e(t) = r(t) − y(t)"),
    ("Controller", "Predetermined command sequence", "P / PI / PD / PID"),
    ("Output", "Sensor measurement (distance) and scan response", "Corrected system output"),
    ("Main purpose", "Observe system behaviour", "Improve tracking and performance"),
    ("In this project", "Recorded experiment = Open-Loop Task B (physical data)", "Course-model simulation only (theoretical)"),
], columns=["Feature", "Open loop", "Closed loop"])


def render(ds) -> None:
    status, kind = system_status(ds)
    page_header("System Modeling & Control", "Course model, prototype model, and open- vs closed-loop block diagrams", ds.mode_label, status, kind)
    callout("<b>Two different things are modelled here.</b> The <i>course model</i> (mass–damper) is a general linear example used for the "
            "control calculations. The <i>prototype model</i> is the servo and scanning assembly, kept <b>symbolic</b> until its parameters are identified. "
            "The HC-SR04 measures <b>object distance</b>; it is <b>not</b> an angular-position sensor and cannot close a position loop.", "info")

    tabs = st.tabs(["A · Course linear model", "B · Prototype rotational model", "C · Open-loop diagram", "D · Closed-loop diagram", "Open vs closed loop"])

    with tabs[0]:
        section("General course model", "Mass with viscous damping driven by an actuator.")
        st.latex(r"m\,\ddot{x}(t)+b\,\dot{x}(t)=K_a\,u(t)")
        st.markdown("**m** mass · **b** viscous damping coefficient · **K_a** actuator gain · **u(t)** control input · **x(t)** displacement")
        st.markdown("**Step 1 — Laplace transform, zero initial conditions**")
        st.latex(r"m s^{2}X(s)+b\,sX(s)=K_aU(s)")
        st.markdown("**Step 2 — factor X(s)**")
        st.latex(r"(ms^{2}+bs)\,X(s)=K_aU(s)")
        st.markdown("**Step 3 — transfer function**")
        st.latex(r"G_p(s)=\frac{X(s)}{U(s)}=\frac{K_a}{s\,(ms+b)}")
        m, b, ka = st.session_state.cfg_m, st.session_state.cfg_b, st.session_state.cfg_ka
        st.markdown(f"**Course example** (m = {m:g}, b = {b:g}, K_a = {ka:g} — illustrative values, editable on the Control Design page)")
        st.latex(tf_latex(plant_tf(m, b, ka), "G_p(s)"))
        callout("The plant has a pole at s = 0 (an integrator), so a unit-step reference gives zero steady-state error with a simple P controller "
                "in unity feedback (Type 1 system).", "theory")

    with tabs[1]:
        section("Prototype: servo and rotating scanning assembly", "Symbolic model — parameters are not identified.")
        st.latex(r"J\,\ddot{\theta}(t)+b_\theta\,\dot{\theta}(t)=K_\tau\,u(t)")
        st.latex(r"G_p(s)=\frac{\Theta(s)}{U(s)}=\frac{K_\tau}{s\,(Js+b_\theta)}")
        html_table(pd.DataFrame([
            ("J", "Equivalent rotational inertia", "kg·m²", "not identified"),
            ("b_θ", "Rotational damping coefficient", "N·m·s/rad", "not identified"),
            ("K_τ", "Equivalent actuator gain", "—", "not identified"),
            ("u(t)", "Actuator input (servo command)", "—", "commanded"),
            ("θ(t)", "Angular displacement of the scan arm", "rad or °", "NOT measured by the prototype"),
        ], columns=["Symbol", "Meaning", "Unit", "Status"]))
        callout("No numerical values for J, b_θ or K_τ are shown, because none have been measured. They could be identified from a recorded "
                "step response of the arm angle, which needs an independent angle sensor.", "warn")
        callout("<b>HC-SR04 ≠ position feedback.</b> It returns the distance to the nearest object along the scan direction. A standard three-wire SG90 "
                "does not report its own shaft angle to the Arduino either, so <code>servo.write()</code> is a <i>command</i>, never a measured angle.", "alert")

    with tabs[2]:
        section("Open-loop block diagram (the recorded experiment)")
        show_chart(open_loop_diagram(), "md_open")
        st.markdown("- The servo receives **predetermined** angular commands (0°→180°→0°, 10° steps, 500 ms per position).\n"
                    "- The HC-SR04 measures distance at each position and the Arduino logs it.\n"
                    "- The measured distance **does not** correct the commanded angle: there is no feedback path.\n"
                    "- Therefore the uploaded workbook is **Open-Loop Task B**, not a closed-loop position-control experiment.")

    with tabs[3]:
        section("Closed-loop block diagram (theoretical)")
        show_chart(closed_loop_diagram(), "md_closed")
        st.latex(r"e(t)=r(t)-y(t)")
        st.latex(r"T(s)=\frac{Y(s)}{R(s)}=\frac{C(s)\,G_p(s)}{1+C(s)\,G_p(s)}\qquad\text{(unity feedback)}")
        callout("<b>Theoretical / course-model analysis.</b> A genuine closed-loop position controller needs a <i>measured</i> output angle y(t) — e.g. a "
                "potentiometer or encoder on the output shaft — whose reading is used by the Arduino controller. Until such a sensor is installed, "
                "all closed-loop results in RASID are simulations, not measurements of the physical prototype.", "theory")

    with tabs[4]:
        section("Open loop vs closed loop")
        html_table(COMPARISON)
        callout("Recorded experiment → <b>Open-Loop Task B</b>. Closed-loop performance in RASID comes from numerical simulation of the course model.", "info")
    footer()
