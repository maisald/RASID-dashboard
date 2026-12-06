"""charts.py - experimental charts (real data) and control-system plots (theoretical simulation)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from core.config import (BG, CLASS_COLORS, CLASS_ORDER, CONTROLLER_COLORS, DANGER, GOLD, GREEN, MUTED, NEUTRAL, REQ_OVERSHOOT_PCT,
                         REQ_SETTLING_S, SAGE, WARNING, WHITE)
from core.data_processing import detections_by_angle

DIR_COLORS = {"forward": SAGE, "return": GOLD}


def style(fig: go.Figure, title: str, xt: str | None = None, yt: str | None = None, height: int = 360, legend=True) -> go.Figure:
    fig.update_layout(title=dict(text=title, font=dict(color=GOLD, size=15), x=0.01), height=height,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(20,92,66,0.20)", font=dict(color=WHITE),
                      margin=dict(l=55, r=20, t=52, b=48), showlegend=legend,
                      legend=dict(orientation="h", y=1.13, x=0, bgcolor="rgba(0,0,0,0)", font=dict(size=11)),
                      hoverlabel=dict(bgcolor=BG, font_color=WHITE))
    fig.update_xaxes(gridcolor="rgba(184,201,192,0.14)", zerolinecolor="rgba(184,201,192,0.3)", title=xt, linecolor=MUTED)
    fig.update_yaxes(gridcolor="rgba(184,201,192,0.14)", zerolinecolor="rgba(184,201,192,0.3)", title=yt, linecolor=MUTED)
    return fig


def _empty(title: str, msg="No data yet", height=300) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=msg, x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False, font=dict(color=MUTED, size=15))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return style(fig, title, height=height, legend=False)


def _numeric(df):
    return df[np.isfinite(df["distance_cm"]) & (df["distance_cm"] > 0) & df["record_valid"]]


# =========================================================================== #
# Experimental charts (real recorded / live data)                              #
# =========================================================================== #
def chart_distance_time(df, R, thr):
    t = "1 · Distance vs time"
    if df.empty:
        return _empty(t)
    num = _numeric(df)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=num["timestamp_s"], y=num["distance_cm"], mode="lines", name="HC-SR04 distance",
                             line=dict(color="rgba(184,201,192,0.45)", width=1)))
    for cls in ("DETECTED", "DANGER", "OUT OF RANGE"):
        s = num[num["classification"] == cls]
        if len(s):
            fig.add_trace(go.Scatter(x=s["timestamp_s"], y=s["distance_cm"], mode="markers", name=cls.title() if cls != "DANGER" else "Danger",
                                     marker=dict(color=CLASS_COLORS[cls], size=8 if cls != "DANGER" else 11),
                                     hovertemplate="t=%{x:.2f} s<br>%{y:.2f} cm<extra>" + cls + "</extra>"))
    unk = df[df["classification"] == "UNKNOWN"]
    ymax = float(num["distance_cm"].max()) if len(num) else R
    if len(unk):
        xs, ys = [], []
        for tt in unk["timestamp_s"].dropna():
            xs += [tt, tt, None]
            ys += [0, ymax, None]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="No echo (UNKNOWN)", line=dict(color=NEUTRAL, width=1.5, dash="dot"),
                                 hoverinfo="skip"))
    fig.add_hline(y=thr, line_dash="dash", line_color=DANGER, annotation_text=f"danger {thr:g} cm", annotation_font_color=DANGER)
    fig.add_hline(y=R, line_dash="dash", line_color=WARNING, annotation_text=f"max range {R:g} cm", annotation_font_color=WARNING)
    return style(fig, t, "Time (s)", "Distance (cm)")


def chart_angle_time(df):
    t = "2 · Commanded scan angle vs time"
    if df.empty:
        return _empty(t)
    fig = go.Figure(go.Scatter(x=df["timestamp_s"], y=df["angle_deg"], mode="lines+markers", name="Angle command",
                               line=dict(color=SAGE, width=1.6, shape="hv"), marker=dict(size=5, color=GOLD)))
    return style(fig, t + "  (commanded, not measured)", "Time (s)", "Scan angle (°)", legend=False)


def chart_distance_angle(df, R, thr):
    t = "3 · Distance vs scan angle"
    num = _numeric(df) if len(df) else df
    if len(num) == 0:
        return _empty(t)
    fig = go.Figure()
    for cls in ("DETECTED", "DANGER", "OUT OF RANGE"):
        for d, sym in (("forward", "circle"), ("return", "diamond")):
            s = num[(num["classification"] == cls) & (num["scan_direction"] == d)]
            if len(s):
                fig.add_trace(go.Scatter(x=s["angle_deg"], y=s["distance_cm"], mode="markers", name=f"{cls.title()} · {d}",
                                         marker=dict(color=CLASS_COLORS[cls], symbol=sym, size=9, line=dict(color=WHITE, width=0.5)),
                                         hovertemplate="%{x:.0f}° · %{y:.2f} cm<extra>" + f"{cls} · {d}" + "</extra>"))
    fig.add_hline(y=thr, line_dash="dash", line_color=DANGER)
    fig.add_hline(y=R, line_dash="dash", line_color=WARNING)
    fig.update_xaxes(range=[-5, 185], dtick=30)
    return style(fig, t, "Scan angle (°)", "Distance (cm)")


def chart_status_time(df):
    t = "4 · Danger status vs time"
    if df.empty:
        return _empty(t)
    fig = go.Figure()
    for cls in CLASS_ORDER:
        s = df[df["classification"] == cls]
        if len(s):
            fig.add_trace(go.Scatter(x=s["timestamp_s"], y=[cls] * len(s), mode="markers", name=cls.title(),
                                     marker=dict(color=CLASS_COLORS[cls], size=11, symbol="square"),
                                     customdata=np.c_[s["angle_deg"], s["distance_cm"]],
                                     hovertemplate="t=%{x:.2f} s · %{customdata[0]:.0f}° · %{customdata[1]:.2f} cm<extra>" + cls + "</extra>"))
    fig.update_yaxes(categoryorder="array", categoryarray=CLASS_ORDER[::-1])
    return style(fig, t, "Time (s)", "Classification", legend=False)


def chart_polar_detections(df, R):
    t = "5 · Polar detection distribution"
    det = df[df["plottable"]] if len(df) else df
    if len(det) == 0:
        return _empty(t, "No valid detections")
    fig = go.Figure()
    for cls in ("DETECTED", "DANGER"):
        s = det[det["classification"] == cls]
        if len(s):
            fig.add_trace(go.Scatterpolar(theta=s["angle_deg"], r=s["distance_cm"], mode="markers", name=cls.title(),
                                          marker=dict(color=CLASS_COLORS[cls], size=9 if cls == "DETECTED" else 12, opacity=0.85,
                                                      line=dict(color=WHITE, width=0.5))))
    fig.update_layout(polar=dict(sector=[0, 180], bgcolor="rgba(20,92,66,0.25)",
                                 radialaxis=dict(range=[0, R], ticksuffix=" cm", gridcolor="rgba(184,201,192,0.2)", tickfont=dict(color=MUTED)),
                                 angularaxis=dict(direction="counterclockwise", rotation=0, tickvals=list(range(0, 181, 30)), ticksuffix="°",
                                                  gridcolor="rgba(184,201,192,0.2)")))
    return style(fig, t + f" (valid detections ≤ {R:g} cm)", height=420)


def chart_count_by_angle(df):
    t = "6 · Detection count by scan angle"
    g = detections_by_angle(df)
    if g.empty or g["total_valid"].sum() == 0:
        return _empty(t, "No valid detections")
    fig = go.Figure()
    fig.add_trace(go.Bar(x=g["angle_deg"], y=g["DETECTED"], name="Detected", marker_color=SAGE))
    fig.add_trace(go.Bar(x=g["angle_deg"], y=g["DANGER"], name="Danger", marker_color=DANGER))
    fig.update_layout(barmode="stack")
    fig.update_xaxes(dtick=10)
    return style(fig, t, "Scan angle (°)", "Valid detections (count)")


def chart_valid_invalid(df):
    t = "7 · Valid vs invalid readings"
    if df.empty:
        return _empty(t)
    counts = df["classification"].value_counts()
    labels = [c for c in CLASS_ORDER]
    vals = [int(counts.get(c, 0)) for c in labels]
    fig = go.Figure(go.Bar(x=[c.title() for c in labels], y=vals, marker_color=[CLASS_COLORS[c] for c in labels],
                           text=[f"{v}<br>{100 * v / len(df):.1f}%" for v in vals], textposition="outside"))
    fig.update_yaxes(range=[0, max(vals) * 1.25 + 1])
    return style(fig, t + "  (valid = Danger + Detected)", "Classification", "Readings (count)", legend=False)


def chart_histogram(df, R, bin_cm=5.0):
    t = "8 · Distance distribution"
    num = _numeric(df) if len(df) else df
    if len(num) == 0:
        return _empty(t)
    fig = go.Figure()
    fig.add_trace(go.Histogram(x=num["distance_cm"], name="All numeric readings", xbins=dict(start=0, size=bin_cm),
                               marker_color="rgba(137,150,154,0.55)"))
    v = num[num["plottable"]]
    fig.add_trace(go.Histogram(x=v["distance_cm"], name=f"Valid (≤ {R:g} cm)", xbins=dict(start=0, size=bin_cm), marker_color=SAGE))
    fig.update_layout(barmode="overlay")
    fig.add_vline(x=R, line_dash="dash", line_color=WARNING)
    return style(fig, t, "Distance (cm)", "Readings (count)")


def chart_raw_vs_valid(df, R):
    t = "9 · Raw vs valid readings"
    if df.empty:
        return _empty(t)
    num = _numeric(df)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=num["record_id"], y=num["distance_cm"], mode="lines", name="Raw numeric readings",
                             line=dict(color="rgba(184,201,192,0.45)", width=1)))
    v = num[num["plottable"]]
    fig.add_trace(go.Scatter(x=v["record_id"], y=v["distance_cm"], mode="markers", name="Valid (plotted on radar)",
                             marker=dict(color=SAGE, size=7)))
    o = num[num["classification"] == "OUT OF RANGE"]
    fig.add_trace(go.Scatter(x=o["record_id"], y=o["distance_cm"], mode="markers", name="Excluded: out of range",
                             marker=dict(color=WARNING, size=9, symbol="x")))
    u = df[df["classification"] == "UNKNOWN"]
    if len(u):
        fig.add_trace(go.Scatter(x=u["record_id"], y=[0] * len(u), mode="markers", name="Excluded: unknown (no value)",
                                 marker=dict(color=NEUTRAL, size=9, symbol="line-ns-open", line=dict(width=2)),
                                 hovertemplate="record %{x}: no reading<extra>UNKNOWN</extra>"))
    fig.add_hline(y=R, line_dash="dash", line_color=WARNING)
    return style(fig, t + "  (grey marks at 0 only show where no value exists)", "Record number", "Distance (cm)")


def chart_scan_direction(df):
    t = "10 · Scan direction (forward / return passes)"
    if df.empty:
        return _empty(t)
    fig = go.Figure()
    for d in ("forward", "return"):
        s = df[df["scan_direction"] == d]
        if len(s):
            fig.add_trace(go.Scatter(x=s["timestamp_s"], y=s["angle_deg"], mode="markers", name=f"{d.title()} pass",
                                     marker=dict(color=DIR_COLORS[d], size=8, symbol="triangle-up" if d == "forward" else "triangle-down"),
                                     customdata=s["cycle"], hovertemplate="t=%{x:.2f} s · %{y:.0f}° · cycle %{customdata}<extra>" + d + "</extra>"))
    starts = df.groupby("cycle")["timestamp_s"].min()
    for c, tt in list(starts.items())[:40]:
        fig.add_vline(x=float(tt), line_dash="dot", line_color="rgba(199,166,91,0.45)")
        fig.add_annotation(x=float(tt), y=1.0, yref="paper", text=f"cycle {c}", showarrow=False, font=dict(color=GOLD, size=10), xanchor="left")
    return style(fig, t, "Time (s)", "Scan angle (°)")


def chart_heatmap(df, R):
    t = "11 · Detection heatmap (angle × scan pass)"
    det = df[df["plottable"]] if len(df) else df
    if len(det) == 0:
        return _empty(t, "No valid detections")
    passes = list(dict.fromkeys(df["pass_label"]))
    angles = sorted(df["angle_deg"].dropna().unique())
    z = pd.DataFrame(np.nan, index=passes, columns=angles)
    for _, r in det.iterrows():
        z.loc[r["pass_label"], r["angle_deg"]] = r["distance_cm"]
    fig = go.Figure(go.Heatmap(z=z.values, x=angles, y=passes, colorscale=[[0, GREEN], [0.5, SAGE], [1, GOLD]], zmin=0, zmax=R,
                               colorbar=dict(title="cm"), hoverongaps=False, xgap=2, ygap=2,
                               hovertemplate="%{y}<br>%{x}° → %{z:.1f} cm<extra></extra>"))
    dg = det[det["classification"] == "DANGER"]
    if len(dg):
        fig.add_trace(go.Scatter(x=dg["angle_deg"], y=dg["pass_label"], mode="markers", name="Danger",
                                 marker=dict(color=DANGER, size=11, symbol="x", line=dict(color=WHITE, width=1))))
    fig.update_yaxes(autorange="reversed")
    return style(fig, t + "  (blank = unknown / out of range)", "Scan angle (°)", None, height=380)


# =========================================================================== #
# Control-system plots (THEORETICAL - course model)                            #
# =========================================================================== #
def chart_step_compare(results: dict, show_ref=True, show_out=True, show_err=True, t_max: float = 10.0, title="Unit-step response"):
    rows = 2 if show_err else 1
    fig = make_subplots(rows=rows, cols=1, shared_xaxes=True, vertical_spacing=0.09,
                        row_heights=[0.68, 0.32] if rows == 2 else [1.0])
    if show_ref:
        fig.add_trace(go.Scatter(x=[0, t_max], y=[1, 1], name="Reference r(t)=1", line=dict(color=WHITE, width=1.6, dash="dash")), row=1, col=1)
    fig.add_hrect(y0=0.98, y1=1.02, fillcolor="rgba(101,169,130,0.16)", line_width=0, row=1, col=1)
    fig.add_hline(y=1 + REQ_OVERSHOOT_PCT / 100, line_dash="dot", line_color=WARNING, row=1, col=1,
                  annotation_text=f"+{REQ_OVERSHOOT_PCT:g}% overshoot limit", annotation_font_color=WARNING)
    fig.add_vline(x=REQ_SETTLING_S, line_dash="dot", line_color=WARNING, row=1, col=1,
                  annotation_text=f"Ts ≤ {REQ_SETTLING_S:g} s", annotation_font_color=WARNING, annotation_position="top")
    for name, a in results.items():
        color = CONTROLLER_COLORS.get(name, SAGE)
        lab = name + ("" if a["stable"] else " (UNSTABLE)")
        keep = a["t"] <= t_max
        if show_out:
            fig.add_trace(go.Scatter(x=a["t"][keep], y=a["y"][keep], name=f"{lab} · y(t)", line=dict(color=color, width=2.4)), row=1, col=1)
        if show_err:
            fig.add_trace(go.Scatter(x=a["t"][keep], y=a["e"][keep], name=f"{lab} · e(t)", line=dict(color=color, width=2),
                                     showlegend=False), row=2, col=1)
    ymax = max([1.3] + [float(np.nanmax(a["y"][a["t"] <= t_max])) for a in results.values() if a["stable"]] or [1.3])
    fig.update_yaxes(range=[-0.05, min(ymax * 1.08, 3.0)], title_text="Output y (unit step)", row=1, col=1)
    if show_err:
        fig.add_hline(y=0, line_color="rgba(184,201,192,0.4)", row=2, col=1)
        fig.update_yaxes(title_text="Error e = r − y", row=2, col=1)
    fig.update_xaxes(range=[0, t_max], title_text="Time (s)", row=rows, col=1)
    return style(fig, title + "  — SIMULATED (course model)", height=520 if show_err else 400)


def chart_pole_zero(results: dict, title="Closed-loop pole-zero map"):
    fig = go.Figure()
    allre = [-1.0, 1.0]
    allim = [1.0, -1.0]
    for name, a in results.items():
        color = CONTROLLER_COLORS.get(name, SAGE)
        p, z = a["poles"], a["zeros"]
        allre += list(p.real) + list(z.real)
        allim += list(p.imag) + list(z.imag)
        fig.add_trace(go.Scatter(x=p.real, y=p.imag, mode="markers", name=f"{name} poles",
                                 marker=dict(symbol="x", size=13, color=color, line=dict(width=3, color=color)),
                                 hovertemplate="%{x:.3f} %{y:+.3f}j<extra>" + name + " pole</extra>"))
        if len(z):
            fig.add_trace(go.Scatter(x=z.real, y=z.imag, mode="markers", name=f"{name} zeros",
                                     marker=dict(symbol="circle-open", size=12, color=color, line=dict(width=2.5, color=color)),
                                     hovertemplate="%{x:.3f} %{y:+.3f}j<extra>" + name + " zero</extra>"))
    xr = [min(allre) - 1, max(max(allre) + 1, 1.5)]
    yr = [min(allim) - 1, max(allim) + 1]
    fig.add_vrect(x0=0, x1=xr[1], fillcolor="rgba(229,57,53,0.12)", line_width=0)
    fig.add_vline(x=0, line_color=DANGER, line_width=1.5)
    fig.add_hline(y=0, line_color="rgba(184,201,192,0.4)")
    fig.update_xaxes(range=xr)
    fig.update_yaxes(range=yr)
    fig.add_annotation(x=xr[1], y=yr[1], text="unstable (Re s > 0)", showarrow=False, font=dict(color="#FF8A80", size=11), xanchor="right", yanchor="top")
    return style(fig, title, "Real axis σ (1/s)", "Imaginary axis jω (rad/s)", height=400)


def chart_root_locus(ks, roots, kp_sel, sel_poles, ol_poles, ol_zeros=()):
    fig = go.Figure()
    allre, allim = list(roots.real.ravel()), list(roots.imag.ravel())
    xr = [min(allre) - 1, max(max(allre), 0) + 1.5]
    yr = [min(allim) - 1, max(allim) + 1]
    fig.add_vrect(x0=0, x1=xr[1], fillcolor="rgba(229,57,53,0.12)", line_width=0)
    fig.add_vrect(x0=xr[0], x1=0, fillcolor="rgba(101,169,130,0.07)", line_width=0)
    fig.add_vline(x=0, line_color=DANGER, line_width=1.5)
    fig.add_hline(y=0, line_color="rgba(184,201,192,0.45)")
    for j in range(roots.shape[1]):
        fig.add_trace(go.Scatter(x=roots[:, j].real, y=roots[:, j].imag, mode="lines", name="Root locus" if j == 0 else None,
                                 showlegend=j == 0, line=dict(color=GOLD, width=2.4),
                                 customdata=ks, hovertemplate="Kp=%{customdata:.2f}<br>%{x:.3f} %{y:+.3f}j<extra>locus</extra>"))
    fig.add_trace(go.Scatter(x=np.real(ol_poles), y=np.imag(ol_poles), mode="markers", name="Open-loop poles",
                             marker=dict(symbol="x", size=13, color=WHITE, line=dict(width=3, color=WHITE))))
    if len(ol_zeros):
        fig.add_trace(go.Scatter(x=np.real(ol_zeros), y=np.imag(ol_zeros), mode="markers", name="Open-loop zeros",
                                 marker=dict(symbol="circle-open", size=12, color=WHITE, line=dict(width=2.5))))
    fig.add_trace(go.Scatter(x=sel_poles.real, y=sel_poles.imag, mode="markers", name=f"Closed-loop poles at Kp = {kp_sel:g}",
                             marker=dict(symbol="star", size=16, color=DANGER, line=dict(width=1.5, color=WHITE)),
                             hovertemplate="%{x:.3f} %{y:+.3f}j<extra>selected pole</extra>"))
    fig.update_xaxes(range=xr)
    fig.update_yaxes(range=yr)
    fig.add_annotation(x=xr[0], y=yr[1], text="stable region (Re s < 0)", showarrow=False, font=dict(color=SAGE, size=11), xanchor="left", yanchor="top")
    fig.add_annotation(x=xr[1], y=yr[1], text="unstable", showarrow=False, font=dict(color="#FF8A80", size=11), xanchor="right", yanchor="top")
    return style(fig, "Root locus of L(s) = Kp·Gp(s)", "Real axis σ (1/s)", "Imaginary axis jω (rad/s)", height=470)


def chart_requirements(results: dict):
    names = list(results)
    fig = make_subplots(rows=1, cols=3, subplot_titles=("Settling time (s)", "Percent overshoot (%)", "|Steady-state error|"))
    specs = [("Settling time", REQ_SETTLING_S, "settle"), ("Percent overshoot", REQ_OVERSHOOT_PCT, "overshoot"), ("Steady-state error", 0.0, "ess")]
    for i, (key, target, mk) in enumerate(specs, start=1):
        vals, cols, txt = [], [], []
        for n in names:
            verdict, v = results[n]["req"][key]
            v = abs(v) if mk == "ess" and np.isfinite(v) else v
            vals.append(v if np.isfinite(v) else 0)
            cols.append({"PASS": SAGE, "FAIL": DANGER}.get(verdict, NEUTRAL))
            txt.append("N/A" if not np.isfinite(v) else f"{v:.3g}")
        fig.add_trace(go.Bar(x=names, y=vals, marker_color=cols, text=txt, textposition="outside", showlegend=False), row=1, col=i)
        fig.add_hline(y=target, line_dash="dash", line_color=WARNING, row=1, col=i,
                      annotation_text=("requirement ≤ " + f"{target:g}") if mk != "ess" else "requirement = 0", annotation_font_color=WARNING)
        top = max(vals + [target]) * 1.3 + (1e-3 if mk == "ess" else 0.5)
        fig.update_yaxes(range=[0, top], row=1, col=i)
    for ann in fig.layout.annotations[:3]:
        ann.font = dict(color=GOLD, size=13)
    return style(fig, "Selected controllers vs course design requirements (green = PASS, red = FAIL)", height=370, legend=False)
