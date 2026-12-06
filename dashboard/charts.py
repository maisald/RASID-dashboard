"""Plotly figures for the demo. Every figure carries a SIMULATED watermark."""

from __future__ import annotations

import math

import pandas as pd
import plotly.graph_objects as go

from dashboard.constants import (
    ACCENT,
    BACKGROUND,
    DEMO_TARGETS,
    PRIMARY,
    SECONDARY,
    TEXT,
)

PLOTLY_CONFIG = {"displaylogo": False, "responsive": True}


def polar_xy(angle_deg: float, radius: float) -> tuple[float, float]:
    """Map a servo angle onto the scope: 0° left, 90° forward, 180° right."""
    math_angle = math.radians(180.0 - angle_deg)
    return radius * math.cos(math_angle), radius * math.sin(math_angle)


def _arc(radius: float, start: float = 0.0, stop: float = 180.0, steps: int = 90) -> tuple[list[float], list[float]]:
    xs: list[float] = []
    ys: list[float] = []
    for index in range(steps + 1):
        angle = start + (stop - start) * index / steps
        x, y = polar_xy(angle, radius)
        xs.append(x)
        ys.append(y)
    return xs, ys


def _watermark(fig: go.Figure) -> None:
    fig.add_annotation(
        text="SIMULATED",
        xref="x domain",
        yref="y domain",
        x=0.99,
        y=0.97,
        xanchor="right",
        yanchor="top",
        showarrow=False,
        font=dict(color=ACCENT, size=13),
    )


def _apply_time_style(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=BACKGROUND,
        font=dict(color=TEXT, family="Arial, sans-serif"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        margin=dict(l=48, r=24, t=48, b=40),
        hovermode="x unified",
    )
    fig.update_xaxes(
        gridcolor="rgba(101, 169, 130, 0.35)",
        zerolinecolor="rgba(101, 169, 130, 0.35)",
        linecolor=SECONDARY,
        tickfont=dict(color=TEXT),
        title_font=dict(color=TEXT),
    )
    fig.update_yaxes(
        gridcolor="rgba(101, 169, 130, 0.35)",
        zerolinecolor="rgba(101, 169, 130, 0.35)",
        linecolor=SECONDARY,
        tickfont=dict(color=TEXT),
        title_font=dict(color=TEXT),
    )
    _watermark(fig)
    return fig


def _empty_note(fig: go.Figure, message: str) -> go.Figure:
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(color=TEXT, size=14),
    )
    return fig


def _echo_xy(rows: list[dict]) -> tuple[list[float], list[float], list[float], list[float], list[str], list[str]]:
    det_x: list[float] = []
    det_y: list[float] = []
    det_custom: list[str] = []
    other_x: list[float] = []
    other_y: list[float] = []
    other_custom: list[str] = []
    for row in rows:
        if not row["echo"] or row["distance_cm"] is None:
            continue
        x, y = polar_xy(row["angle_deg"], row["distance_cm"])
        label = f"{row['demo_target']}<br>{row['angle_deg']}° · {row['distance_cm']} cm<br>simulated"
        if row["detected"]:
            det_x.append(x)
            det_y.append(y)
            det_custom.append(label)
        else:
            other_x.append(x)
            other_y.append(y)
            other_custom.append(label)
    return det_x, det_y, other_x, other_y, det_custom, other_custom


def radar_figure(state: dict, params: dict) -> go.Figure:
    """Semicircle scope for the demo scene and the current simulated beam."""
    rmax = float(params["range_max_cm"])
    fig = go.Figure()

    face_x, face_y = _arc(rmax)
    fig.add_trace(
        go.Scatter(
            x=[0, *face_x, 0],
            y=[0, *face_y, 0],
            fill="toself",
            fillcolor=PRIMARY,
            mode="lines",
            line=dict(color=SECONDARY, width=2),
            hoverinfo="skip",
            showlegend=False,
        )
    )

    ring = 50.0
    while ring < rmax - 1:
        xs, ys = _arc(ring)
        fig.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines",
                line=dict(color="rgba(101, 169, 130, 0.55)", width=1),
                hoverinfo="skip",
                showlegend=False,
            )
        )
        label_x, label_y = polar_xy(90, ring)
        fig.add_annotation(
            x=label_x,
            y=label_y,
            text=f"{int(ring)}",
            showarrow=False,
            font=dict(color=TEXT, size=11),
            xshift=14,
        )
        ring += 50.0

    for angle in range(0, 181, 30):
        x, y = polar_xy(angle, rmax)
        fig.add_trace(
            go.Scatter(
                x=[0, x],
                y=[0, y],
                mode="lines",
                line=dict(color="rgba(101, 169, 130, 0.45)", width=1),
                hoverinfo="skip",
                showlegend=False,
            )
        )
        lx, ly = polar_xy(angle, rmax * 1.08)
        fig.add_annotation(
            x=lx,
            y=ly,
            text=f"{angle}°",
            showarrow=False,
            font=dict(color=TEXT, size=12),
        )

    threshold = float(params["threshold_cm"])
    if 0 < threshold <= rmax:
        tx, ty = _arc(threshold)
        fig.add_trace(
            go.Scatter(
                x=tx,
                y=ty,
                mode="lines",
                name="Detection threshold",
                line=dict(color=ACCENT, width=2, dash="dash"),
                hoverinfo="skip",
            )
        )

    half = float(params["beam_half_width_deg"])
    aim = float(state["angle_deg"])
    wedge_x = [0.0]
    wedge_y = [0.0]
    for index in range(25):
        angle = aim - half + (2 * half) * index / 24
        x, y = polar_xy(angle, rmax)
        wedge_x.append(x)
        wedge_y.append(y)
    wedge_x.append(0.0)
    wedge_y.append(0.0)
    fig.add_trace(
        go.Scatter(
            x=wedge_x,
            y=wedge_y,
            fill="toself",
            fillcolor="rgba(199, 166, 91, 0.28)",
            mode="lines",
            name="Simulated beam",
            line=dict(color=ACCENT, width=2),
            hovertemplate="Simulated beam<br>Aim %{customdata}°<extra></extra>",
            customdata=[aim] * len(wedge_x),
        )
    )

    scene_x: list[float] = []
    scene_y: list[float] = []
    scene_text: list[str] = []
    for target in DEMO_TARGETS:
        distance = float(target["distance_cm"])
        if distance > rmax:
            continue
        x, y = polar_xy(float(target["angle_deg"]), distance)
        scene_x.append(x)
        scene_y.append(y)
        scene_text.append(
            f"{target['name']}<br>Scene {target['angle_deg']}° · {target['distance_cm']} cm<br>assigned, not measured"
        )
    fig.add_trace(
        go.Scatter(
            x=scene_x,
            y=scene_y,
            mode="markers",
            name="Demo scene position",
            marker=dict(symbol="circle-open", size=16, color=TEXT, line=dict(width=2, color=TEXT)),
            hovertext=scene_text,
            hoverinfo="text",
        )
    )

    previous_x, previous_y, previous_other_x, previous_other_y, previous_det, previous_other = _echo_xy(
        state["last_sweep_rows"]
    )
    if previous_x or previous_other_x:
        fig.add_trace(
            go.Scatter(
                x=previous_x + previous_other_x,
                y=previous_y + previous_other_y,
                mode="markers",
                name="Previous pass (simulated)",
                marker=dict(size=7, color=SECONDARY, opacity=0.45),
                hovertext=previous_det + previous_other,
                hoverinfo="text",
            )
        )

    det_x, det_y, other_x, other_y, det_custom, other_custom = _echo_xy(state["current_sweep"])
    fig.add_trace(
        go.Scatter(
            x=other_x,
            y=other_y,
            mode="markers",
            name="Echo outside threshold",
            marker=dict(size=10, color=SECONDARY, line=dict(width=1, color=TEXT)),
            hovertext=other_custom,
            hoverinfo="text",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=det_x,
            y=det_y,
            mode="markers",
            name="Counted detection",
            marker=dict(size=11, color=ACCENT, line=dict(width=1, color=TEXT)),
            hovertext=det_custom,
            hoverinfo="text",
        )
    )

    pad = rmax * 1.22
    fig.update_layout(
        height=560,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=BACKGROUND,
        font=dict(color=TEXT, family="Arial, sans-serif"),
        legend=dict(orientation="h", yanchor="top", y=-0.08, x=0),
        margin=dict(l=20, r=20, t=36, b=80),
        xaxis=dict(
            visible=False,
            range=[-pad, pad],
            scaleanchor="y",
            scaleratio=1,
        ),
        yaxis=dict(visible=False, range=[-rmax * 0.08, rmax * 1.2]),
    )
    _watermark(fig)
    return fig


def command_angle_chart(frame: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    if frame.empty:
        _empty_note(fig, "Waiting for the simulator…")
    else:
        fig.add_trace(
            go.Scatter(
                x=frame["t_s"],
                y=frame["angle_deg"],
                mode="lines",
                name="Aim command",
                line=dict(color=ACCENT, width=2),
                hovertemplate="Simulator time %{x} s<br>Command %{y}°<extra></extra>",
            )
        )
    fig.update_xaxes(title_text="Simulator time (s)")
    fig.update_yaxes(title_text="Aim command (deg)")
    return _apply_time_style(fig, 320)


def range_chart(frame: pd.DataFrame, threshold_cm: float) -> go.Figure:
    fig = go.Figure()
    echoes = frame[frame["echo"]] if not frame.empty else frame
    if echoes.empty:
        _empty_note(fig, "No simulated echo in the recent samples.")
    else:
        outside = echoes[~echoes["detected"]]
        inside = echoes[echoes["detected"]]
        fig.add_trace(
            go.Scatter(
                x=outside["t_s"],
                y=outside["distance_cm"],
                mode="markers",
                name="Echo outside threshold",
                marker=dict(color=SECONDARY, size=8),
            )
        )
        fig.add_trace(
            go.Scatter(
                x=inside["t_s"],
                y=inside["distance_cm"],
                mode="markers",
                name="Counted detection",
                marker=dict(color=ACCENT, size=9),
            )
        )
    fig.add_hline(y=threshold_cm, line_dash="dash", line_color=ACCENT)
    fig.update_xaxes(title_text="Simulator time (s)")
    fig.update_yaxes(title_text="Simulated distance (cm)")
    return _apply_time_style(fig, 320)


def sweep_distance_chart(rows: list[dict], threshold_cm: float, title: str) -> go.Figure:
    frame = pd.DataFrame(rows)
    fig = go.Figure()
    if frame.empty or not frame["echo"].any():
        _empty_note(fig, "Waiting for a simulated echo on this pass.")
    else:
        echoes = frame[frame["echo"]]
        outside = echoes[~echoes["detected"]]
        inside = echoes[echoes["detected"]]
        fig.add_trace(
            go.Scatter(
                x=outside["angle_deg"],
                y=outside["distance_cm"],
                mode="markers",
                name="Echo outside threshold",
                marker=dict(color=SECONDARY, size=9),
            )
        )
        fig.add_trace(
            go.Scatter(
                x=inside["angle_deg"],
                y=inside["distance_cm"],
                mode="markers",
                name="Counted detection",
                marker=dict(color=ACCENT, size=10),
            )
        )
    fig.add_hline(y=threshold_cm, line_dash="dash", line_color=ACCENT)
    fig.update_layout(title=dict(text=title, font=dict(color=TEXT, size=16)))
    fig.update_xaxes(title_text="Aim command (deg)", range=[0, 180])
    fig.update_yaxes(title_text="Simulated distance (cm)")
    return _apply_time_style(fig, 340)


def illustration_overlay(frame: pd.DataFrame, threshold_cm: float) -> go.Figure:
    """Scene positions against one seeded simulated pass. Not a calibration plot."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=[target["angle_deg"] for target in DEMO_TARGETS],
            y=[target["distance_cm"] for target in DEMO_TARGETS],
            mode="markers+text",
            name="Scene position (assigned)",
            text=[target["name"].replace("Demo target ", "") for target in DEMO_TARGETS],
            textposition="top center",
            textfont=dict(color=TEXT),
            marker=dict(symbol="circle-open", size=14, color=TEXT, line=dict(width=2, color=TEXT)),
        )
    )
    echoes = frame[frame["echo"]] if not frame.empty else frame
    if not echoes.empty:
        outside = echoes[~echoes["detected"]]
        inside = echoes[echoes["detected"]]
        fig.add_trace(
            go.Scatter(
                x=outside["angle_deg"],
                y=outside["distance_cm"],
                mode="markers",
                name="Simulated reading outside threshold",
                marker=dict(color=SECONDARY, size=8),
            )
        )
        fig.add_trace(
            go.Scatter(
                x=inside["angle_deg"],
                y=inside["distance_cm"],
                mode="markers",
                name="Simulated reading inside threshold",
                marker=dict(color=ACCENT, size=8),
            )
        )
    fig.add_hline(y=threshold_cm, line_dash="dash", line_color=ACCENT)
    fig.update_xaxes(title_text="Angle (deg)", range=[0, 180])
    fig.update_yaxes(title_text="Distance (cm)", range=[0, 210])
    return _apply_time_style(fig, 420)


def threshold_response_chart(frame: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=frame["threshold_cm"],
            y=frame["demo_targets_counted"],
            mode="lines+markers",
            name="Demo targets counted",
            line=dict(color=ACCENT, width=2),
            marker=dict(color=ACCENT, size=7),
        )
    )
    for target in DEMO_TARGETS:
        fig.add_vline(
            x=target["distance_cm"],
            line_dash="dot",
            line_color=SECONDARY,
        )
        fig.add_annotation(
            x=target["distance_cm"],
            y=3.15,
            yref="y",
            text=target["name"].replace("Demo target ", ""),
            showarrow=False,
            font=dict(color=TEXT, size=11),
            yanchor="bottom",
        )
    fig.update_xaxes(title_text="Detection threshold (cm)")
    fig.update_yaxes(title_text="Demo targets counted (of 3)", dtick=1, range=[-0.15, 3.55])
    styled = _apply_time_style(fig, 420)
    return styled
