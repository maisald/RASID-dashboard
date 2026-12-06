"""radar.py - the RASID semicircular radar screen (Plotly)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from core.config import BG, DANGER, GOLD, MUTED, SAGE, WARNING, WHITE


def nice_step(r: float) -> float:
    for step in (100, 50, 25, 20, 10, 5):
        if 3 <= r / step <= 6:
            return float(step)
    return r / 4.0


def _arc(radius: float, a0: float = 0.0, a1: float = 180.0, n: int = 121):
    th = np.radians(np.linspace(a0, a1, n))          # radians for cos/sin
    return radius * np.cos(th), radius * np.sin(th)


def radar_figure(df: pd.DataFrame, max_range: float, danger_cm: float, show_history: bool = True,
                 hist_from_id: int = 0, show_oor: bool = False, height: int = 620) -> go.Figure:
    """
    df : classified records revealed so far (the last row is the current reading).
    Plot position:  x = d cos(theta),  y = d sin(theta)   (theta in radians, d in cm).
    Only DANGER (red) and DETECTED (green) readings become objects. UNKNOWN / OUT OF RANGE never do.
    """
    R = float(max_range)
    fig = go.Figure()

    # --- screen background, range rings, angle spokes --------------------------------
    x, y = _arc(R)
    fig.add_trace(go.Scatter(x=x, y=y, mode="lines", fill="toself", fillcolor="rgba(20,92,66,0.30)",
                             line=dict(color=GOLD, width=2.5), hoverinfo="skip", showlegend=False))
    step = nice_step(R)
    for r in np.arange(step, R + 1e-9, step):
        x, y = _arc(r)
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines", line=dict(color="rgba(101,169,130,0.45)", width=1),
                                 hoverinfo="skip", showlegend=False))
    for a in range(0, 181, 30):
        c, s = np.cos(np.radians(a)), np.sin(np.radians(a))
        fig.add_trace(go.Scatter(x=[0, R * c], y=[0, R * s], mode="lines",
                                 line=dict(color="rgba(101,169,130,0.35)", width=1), hoverinfo="skip", showlegend=False))
    for a in range(0, 181, 10):                                      # minor ticks at the servo step (10 deg)
        c, s = np.cos(np.radians(a)), np.sin(np.radians(a))
        fig.add_trace(go.Scatter(x=[0.965 * R * c, R * c], y=[0.965 * R * s, R * s], mode="lines",
                                 line=dict(color=GOLD, width=1), hoverinfo="skip", showlegend=False))
    # labels
    ang = list(range(0, 181, 30))
    fig.add_trace(go.Scatter(x=[1.075 * R * np.cos(np.radians(a)) for a in ang],
                             y=[1.075 * R * np.sin(np.radians(a)) for a in ang], mode="text",
                             text=[f"{a}°" for a in ang], textfont=dict(color=GOLD, size=13),
                             hoverinfo="skip", showlegend=False))
    rings = list(np.arange(step, R + 1e-9, step))
    fig.add_trace(go.Scatter(x=rings, y=[-0.045 * R] * len(rings), mode="text", text=[f"{r:g} cm" for r in rings],
                             textfont=dict(color=MUTED, size=11), hoverinfo="skip", showlegend=False))
    if danger_cm < R:                                                # danger ring
        x, y = _arc(danger_cm)
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines", name=f"Danger ring ({danger_cm:g} cm)",
                                 line=dict(color=DANGER, width=1.6, dash="dash"), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=[0], y=[0], mode="markers", name="Sensor (HC-SR04 on SG90)",
                             marker=dict(symbol="diamond", size=13, color=GOLD, line=dict(color=BG, width=1)),
                             hovertemplate="Sensor position<extra></extra>"))

    if df is None or len(df) == 0:
        fig.add_annotation(x=0, y=0.5 * R, text="Waiting for data…", showarrow=False, font=dict(color=MUTED, size=16))
        return _layout(fig, R, height)

    cur = df.iloc[-1]
    data = df[df["record_id"] > hist_from_id]
    det = data[data["plottable"]]
    same_pass = (det["cycle"] == cur["cycle"]) & (det["scan_direction"] == cur["scan_direction"])

    def add_points(sub, cls, name, faded):
        sub = sub[sub["classification"] == cls]
        if sub.empty:
            return
        color = DANGER if cls == "DANGER" else SAGE
        n = len(sub)
        fig.add_trace(go.Scatter(
            x=sub["x_cm"], y=sub["y_cm"], mode="markers", name=name,
            marker=dict(color=color, size=(7 if faded else (15 if cls == "DANGER" else 12)),
                        opacity=0.38 if faded else 1.0, line=dict(color=WHITE if not faded else color, width=0 if faded else 1.5),
                        symbol="circle"),
            customdata=np.c_[sub["record_id"], sub["angle_deg"], sub["distance_cm"], sub["timestamp_s"], sub["scan_direction"]],
            hovertemplate=("<b>%{customdata[2]:.2f} cm</b> at %{customdata[1]:.0f}°<br>record #%{customdata[0]:.0f} · "
                           "t = %{customdata[3]:.2f} s<br>%{customdata[4]} pass<extra>" + cls + "</extra>")))

    if show_history:
        add_points(det[~same_pass], "DETECTED", "History · detected", True)
        add_points(det[~same_pass], "DANGER", "History · danger", True)
    add_points(det[same_pass], "DETECTED", "Current pass · detected", False)
    add_points(det[same_pass], "DANGER", "Current pass · DANGER", False)

    if show_oor:                                                     # not detections: markers on the rim only
        oor = data[data["classification"] == "OUT OF RANGE"]
        if len(oor):
            th = np.radians(oor["angle_deg"].to_numpy(float))
            fig.add_trace(go.Scatter(
                x=R * np.cos(th), y=R * np.sin(th), mode="markers", name="Out of range (not a detection)",
                marker=dict(symbol="triangle-up", size=9, color=WARNING, line=dict(color=BG, width=1)),
                customdata=np.c_[oor["distance_cm"], oor["angle_deg"]],
                hovertemplate="Out of range: %{customdata[0]:.1f} cm at %{customdata[1]:.0f}°<extra></extra>"))

    # --- scanning beam at the current servo angle ---------------------------------
    a = float(cur["angle_deg"]) if np.isfinite(cur["angle_deg"]) else None
    if a is not None:
        recent = df["angle_deg"].dropna().iloc[-4:-1]
        xs, ys = [], []
        for p in recent:
            xs += [0, R * np.cos(np.radians(p)), None]
            ys += [0, R * np.sin(np.radians(p)), None]
        if xs:
            fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color="rgba(199,166,91,0.28)", width=2),
                                     hoverinfo="skip", showlegend=False))
        ax, ay = _arc(R, max(0, a - 4), min(180, a + 4), 15)
        fig.add_trace(go.Scatter(x=np.r_[0, ax, 0], y=np.r_[0, ay, 0], mode="lines", fill="toself",
                                 fillcolor="rgba(199,166,91,0.20)", line=dict(width=0), hoverinfo="skip", showlegend=False))
        fig.add_trace(go.Scatter(x=[0, R * np.cos(np.radians(a))], y=[0, R * np.sin(np.radians(a))], mode="lines",
                                 name=f"Scan beam · {a:.0f}°", line=dict(color=GOLD, width=3.5), hoverinfo="skip"))
        if cur["plottable"]:
            fig.add_trace(go.Scatter(x=[cur["x_cm"]], y=[cur["y_cm"]], mode="markers+text", showlegend=False,
                                     marker=dict(symbol="circle-open", size=26, color=WHITE, line=dict(width=2.5)),
                                     text=[f"{cur['distance_cm']:.1f} cm"], textposition="top center",
                                     textfont=dict(color=WHITE, size=13), hoverinfo="skip"))
    return _layout(fig, R, height)


def _layout(fig: go.Figure, R: float, height: int) -> go.Figure:
    fig.update_xaxes(visible=False, range=[-1.16 * R, 1.16 * R], fixedrange=True)
    fig.update_yaxes(visible=False, range=[-0.13 * R, 1.13 * R], scaleanchor="x", scaleratio=1, fixedrange=True)
    fig.update_layout(height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=0, r=0, t=6, b=0), font=dict(color=WHITE), uirevision="radar",
                      legend=dict(orientation="h", y=-0.02, x=0.5, xanchor="center", bgcolor="rgba(0,0,0,0)",
                                  font=dict(size=11, color=WHITE)),
                      hoverlabel=dict(bgcolor=BG, font_color=WHITE))
    return fig
