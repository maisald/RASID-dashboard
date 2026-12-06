"""Page 5 - Performance Comparison (P / PI / PD / PID step responses, simulated)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from components.branding import callout, footer, page_header, section, show_chart
from components.charts import chart_pole_zero, chart_requirements, chart_step_compare
from components.metrics import fnum, html_table
from components.state import system_status
from core.config import CONTROLLERS, REQ_OVERSHOOT_PCT, REQ_SETTLING_S
from core.transfer_functions import fmt_complex
from views.p4_control_design import analysis_inputs, run_all


def explanation(res: dict) -> str:
    """Plain-language selection summary that uses only the computed numbers."""
    stable = {k: a for k, a in res.items() if a["stable"]}
    unstable = [k for k, a in res.items() if not a["stable"]]
    passing = [k for k, a in res.items() if all(v == "PASS" for v, _ in a["req"].values())]
    lines = []
    if unstable:
        lines.append(f"{', '.join(unstable)}: unstable with the current gains — metrics are N/A.")
    if passing:
        lines.append(f"Meeting all three course requirements (Ts ≤ {REQ_SETTLING_S:g} s, %OS ≤ {REQ_OVERSHOOT_PCT:g} %, e_ss = 0): **{', '.join(passing)}**.")
    else:
        lines.append("**None** of the selected controllers meets all three course requirements with the current gains. The gains are not changed to force a pass.")
    ts = {k: a["metrics"]["settle"] for k, a in stable.items() if np.isfinite(a["metrics"]["settle"])}
    if len(ts) > 1:
        lines.append(f"Fastest settling: **{min(ts, key=ts.get)}** ({ts[min(ts, key=ts.get)]:.2f} s); slowest: {max(ts, key=ts.get)} ({ts[max(ts, key=ts.get)]:.2f} s).")
    osv = {k: a["metrics"]["overshoot"] for k, a in stable.items() if np.isfinite(a["metrics"]["overshoot"])}
    if len(osv) > 1:
        lines.append(f"Lowest overshoot: **{min(osv, key=osv.get)}** ({osv[min(osv, key=osv.get)]:.2f} %); highest: {max(osv, key=osv.get)} ({osv[max(osv, key=osv.get)]:.2f} %).")
    slow = [k for k, a in stable.items() if len(a["poles"]) and np.min(np.abs(a["poles"].real)) < 0.5 and "I" in k]
    if slow:
        lines.append(f"{', '.join(slow)} include integral action, which adds a slow closed-loop pole near the origin (long tail before the output settles).")
    return "\n\n".join(lines)


def render(ds) -> None:
    status, kind = system_status(ds)
    page_header("Performance Comparison", "P, PI, PD and PID step responses — numerical simulation of the course model", ds.mode_label, status, kind)
    callout("<b>SIMULATED, theoretical responses.</b> These curves come from the transfer functions, not from the Arduino. "
            "The recorded experiment is open loop, and the prototype has no angle sensor for closed-loop control.", "theory")

    sel = st.multiselect("Controllers to compare", CONTROLLERS, key="cmp_sel")
    o = st.columns(4)
    show_ref = o[0].checkbox("Reference", True, key="cmp_ref")
    show_out = o[1].checkbox("Output", True, key="cmp_out")
    show_err = o[2].checkbox("Error", True, key="cmp_err")
    tmax = float(o[3].slider("Time axis (s)", 2.0, 40.0, 10.0, 0.5, key="cmp_tmax"))
    inp = analysis_inputs()
    st.caption(f"Plant m = {st.session_state.cfg_m:g}, b = {st.session_state.cfg_b:g}, Ka = {st.session_state.cfg_ka:g} · gains Kp = {inp['kp']:g}, "
               f"Ki = {inp['ki']:g}, Kd = {inp['kd']:g} (course example values unless changed on the Control Design page).")
    if not sel:
        callout("Select at least one controller.", "warn")
        footer()
        return
    res = run_all(inp, sel)

    section("Step response")
    show_chart(chart_step_compare(res, show_ref, show_out, show_err, tmax), "pc_step")

    section("Performance metrics (numerical simulation)")
    rows = []
    for k, a in res.items():
        m = a["metrics"]
        rows.append((k, fnum(m["rise"], 3, "s"), fnum(m["peak"], 3, "s"), fnum(m["settle"], 3, "s"), fnum(m["overshoot"], 2, "%"), fnum(m["ess"], 4)))
    html_table(pd.DataFrame(rows, columns=["Controller", "Rise Time", "Peak Time", "Settling Time", "Overshoot", "Steady-State Error"]))
    notes = {f"{k}: {n}" for k, a in res.items() for n in a["metrics"]["notes"].values()}
    if notes:
        st.caption("N/A reasons — " + " · ".join(sorted(notes)))

    left, right = st.columns([1.1, 1])
    with left:
        section("Poles and stability")
        html_table(pd.DataFrame([(k, "Stable" if a["stable"] else "UNSTABLE", ",  ".join(fmt_complex(p, 3) for p in a["poles"]),
                                  ",  ".join(fmt_complex(z, 3) for z in a["zeros"]) or "—") for k, a in res.items()],
                                columns=["Controller", "Stability", "Closed-loop poles", "Closed-loop zeros"]))
    with right:
        show_chart(chart_pole_zero(res), "pc_pz")

    section("Course design requirements")
    html_table(pd.DataFrame([(k, a["req"]["Settling time"][0], a["req"]["Percent overshoot"][0], a["req"]["Steady-state error"][0]) for k, a in res.items()],
                            columns=["Controller", f"Ts ≤ {REQ_SETTLING_S:g} s", f"%OS ≤ {REQ_OVERSHOOT_PCT:g} %", "e_ss = 0"]))
    show_chart(chart_requirements(res), "pc_req")

    section("Controller selection explanation")
    st.markdown(explanation(res))
    footer()
