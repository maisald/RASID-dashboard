"""Plotly figure builders. Each trace is tagged with its provenance in the
legend name and colour (theme.SRC_COLORS)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .i18n import src_label, tr
from .theme import BORDER, CREAM, GOLD, GRID, MUTED, PANEL, SRC_COLORS, SRC_DASH, SRC_SYMBOL


def _name(src: str, what: str) -> str:
    return f"{what} · {src_label(src)}"


def theta(a):
    """Map a scan angle (0° = left, 180° = right, as on the hardware) to plotly's polar angle."""
    return 180.0 - np.asarray(a, dtype=float)


def radar_axes(fig: go.Figure, rmax: float, height: int = 420, view: int = 180) -> go.Figure:
    """view = 180 (half screen, the servo's sweep) or 360 (full circle). Labels show the scan angle."""
    full = view == 360
    ticks = list(range(0, 360, 30)) if full else list(range(0, 181, 30))
    fig.update_layout(
        height=height, showlegend=True,
        polar=dict(
            sector=[0, 360] if full else [0, 180], hole=0.0, bgcolor=PANEL,
            angularaxis=dict(rotation=0, direction="counterclockwise", tickmode="array",
                             tickvals=ticks, ticktext=[f"{(180 - v) % 360}°" for v in ticks],
                             gridcolor=GRID, linecolor=BORDER, tickfont=dict(color=MUTED, size=10)),
            radialaxis=dict(range=[0, rmax], gridcolor=GRID, linecolor=BORDER, angle=0, tickangle=0,
                            tickfont=dict(color=MUTED, size=10), ticksuffix=" cm"),
        ),
        margin=dict(l=30, r=30, t=50, b=10),
        legend=dict(orientation="h", y=-0.02, yanchor="top"),
    )
    return fig


def radar(points: pd.DataFrame | None, src: str, rmax: float = 200.0, beam_angle=None,
          threshold: float | None = None, events: pd.DataFrame | None = None,
          title: str = "", height: int = 420, view: int = 180) -> go.Figure:
    fig = go.Figure()
    # Anchor trace so an empty radar still renders as a polar sweep field.
    fig.add_trace(go.Scatterpolar(r=[None], theta=[None], mode="markers", showlegend=False, hoverinfo="skip"))
    if threshold:
        th = np.linspace(0, 180, 91)
        fig.add_trace(go.Scatterpolar(r=[threshold] * len(th), theta=theta(th), mode="lines",
                                      line=dict(color=GOLD, width=1, dash="dot"),
                                      name=tr(f"Threshold {threshold:g} cm", f"العتبة {threshold:g} سم"),
                                      hoverinfo="skip"))
    if beam_angle is not None:
        fig.add_trace(go.Scatterpolar(r=[0, rmax], theta=theta([beam_angle, beam_angle]), mode="lines",
                                      line=dict(color=GOLD, width=2.5),
                                      name=tr("Scanner beam", "شعاع الماسح"), hoverinfo="skip"))
    if points is not None and len(points):
        fig.add_trace(go.Scatterpolar(
            r=points["distance"], theta=theta(points["angle"]), mode="markers", customdata=points["angle"],
            marker=dict(size=8, color=SRC_COLORS[src], symbol=SRC_SYMBOL[src],
                        line=dict(color=PANEL, width=1.5)),
            name=_name(src, tr("Reading", "قراءة")),
            hovertemplate="%{customdata:.0f}° · %{r:.2f} cm<extra></extra>"))
    if events is not None and len(events):
        fig.add_trace(go.Scatterpolar(
            r=events["distance_cm"], theta=theta(events["detected_angle"]), mode="markers",
            customdata=events["detected_angle"],
            marker=dict(size=13, color="rgba(0,0,0,0)", line=dict(color=CREAM, width=2), symbol="circle"),
            name=tr("Target event (firmware)", "حدث هدف (البرنامج الثابت)"),
            hovertemplate=tr("Target at %{customdata:.0f}° · %{r:.2f} cm", "هدف عند %{customdata:.0f}° · %{r:.2f} سم")
                          + "<extra></extra>"))
    radar_axes(fig, rmax, height, view)
    if title:
        fig.update_layout(title=title)
    return fig


def scatter_xy(df: pd.DataFrame, x: str, y: str, src: str, xt: str, yt: str, title: str,
               mode="markers", excluded: pd.DataFrame | None = None, ex_y: str | None = None,
               height=360, extra: list | None = None) -> go.Figure:
    fig = go.Figure()
    if df is not None and len(df):
        fig.add_trace(go.Scatter(
            x=df[x], y=df[y], mode=mode, name=_name(src, yt.split(" (")[0]),
            line=dict(color=SRC_COLORS[src], width=2, dash=SRC_DASH.get(src, "solid")),
            marker=dict(size=8, color=SRC_COLORS[src], symbol=SRC_SYMBOL[src],
                        line=dict(color=PANEL, width=1.5)),
            hovertemplate=f"{xt}: %{{x}}<br>{yt}: %{{y:.2f}}<extra></extra>"))
    if excluded is not None and len(excluded):
        yy = excluded[ex_y or y]
        fig.add_trace(go.Scatter(
            x=excluded[x], y=yy, mode="markers", name=tr("Excluded (raw value)", "مستبعد (القيمة الخام)"),
            marker=dict(size=8, color=SRC_COLORS["EXCLUDED"], symbol="x"),
            customdata=excluded[["exclusion_reason"]].to_numpy(),
            hovertemplate=f"{xt}: %{{x}}<br>{yt}: %{{y}}<br>%{{customdata[0]}}<extra></extra>"))
    for tr_ in extra or []:
        fig.add_trace(tr_)
    fig.update_layout(title=title, height=height, xaxis_title=xt, yaxis_title=yt)
    return fig


def detections_by_angle(events: pd.DataFrame, src: str, title: str, height=320) -> go.Figure:
    fig = go.Figure()
    if events is not None and len(events):
        c = events.groupby("detected_angle").size().reset_index(name="n")
        fig.add_trace(go.Bar(x=c["detected_angle"], y=c["n"], marker_color=SRC_COLORS[src],
                             marker_line=dict(color=PANEL, width=2), width=6,
                             name=_name(src, tr("Detections", "الاكتشافات")),
                             hovertemplate="%{x:.0f}° · %{y} <extra></extra>"))
    fig.update_layout(title=title, height=height, xaxis=dict(range=[-5, 185], dtick=30, title="°"),
                      yaxis=dict(title=tr("Count", "العدد"), dtick=1), bargap=0.3, showlegend=False)
    return fig


def servo_error_bars(an: pd.DataFrame, pred: pd.DataFrame | None = None, height=380) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=an["commanded_deg"], y=an["signed_error"],
                         name=_name("EXPERIMENTAL", tr("Signed error (cmd − measured)", "الخطأ بالإشارة")),
                         marker_color=SRC_COLORS["EXPERIMENTAL"], width=7,
                         marker_line=dict(color=PANEL, width=2),
                         hovertemplate="%{x:.0f}° · %{y:.2f}°<extra></extra>"))
    if pred is not None:
        fig.add_trace(go.Scatter(x=pred["target_deg"], y=pred["error_fixed_offset"], mode="lines+markers",
                                 name=_name("PREDICTED", tr("After fixed +8.7083° offset", "بعد إزاحة ثابتة +8.7083°")),
                                 line=dict(color=SRC_COLORS["PREDICTED"], width=2, dash="dashdot"),
                                 marker=dict(symbol="diamond", size=9, color=SRC_COLORS["PREDICTED"]),
                                 hovertemplate="%{x:.0f}° · %{y:.2f}°<extra></extra>"))
    fig.add_hline(y=0, line=dict(color=MUTED, width=1))
    fig.update_layout(title=tr("Servo 2 angle error by commanded angle", "خطأ زاوية السيرفو 2 حسب الزاوية المطلوبة"),
                      height=height, xaxis=dict(title=tr("Commanded angle (°)", "الزاوية المطلوبة (°)"), dtick=30),
                      yaxis=dict(title=tr("Error (°)", "الخطأ (°)")))
    return fig


def calibration_curve(an: pd.DataFrame, fit: tuple, interp_x, interp_y, height=400) -> go.Figure:
    a, b, r2 = fit
    fig = go.Figure()
    xs = np.array([0, 180.0])
    fig.add_trace(go.Scatter(x=xs, y=xs, mode="lines", name=tr("Ideal (measured = commanded)", "مثالي"),
                             line=dict(color=MUTED, width=1, dash="dot"), hoverinfo="skip"))
    trials = [c for c in an.columns if c.startswith("trial_")]
    long = an.melt(id_vars="commanded_deg", value_vars=trials, value_name="measured").dropna()
    fig.add_trace(go.Scatter(x=long["commanded_deg"], y=long["measured"], mode="markers",
                             name=_name("EXPERIMENTAL", tr("Individual trials", "المحاولات")),
                             marker=dict(size=7, color="rgba(210,142,5,0.45)", symbol="circle"),
                             hovertemplate="%{x:.0f}° → %{y:.0f}°<extra></extra>"))
    fig.add_trace(go.Scatter(x=an["commanded_deg"], y=an["measured_avg"], mode="markers",
                             name=_name("EXPERIMENTAL", tr("Trial average", "متوسط المحاولات")),
                             marker=dict(size=11, color=SRC_COLORS["EXPERIMENTAL"], line=dict(color=PANEL, width=2)),
                             error_y=dict(type="data", array=an["trial_std"].fillna(0), color=GOLD, thickness=1.2),
                             hovertemplate="%{x:.0f}° → %{y:.2f}°<extra></extra>"))
    fig.add_trace(go.Scatter(x=interp_x, y=interp_y, mode="lines",
                             name=tr("Piecewise-linear interpolation", "استيفاء خطي متقطع"),
                             line=dict(color=SRC_COLORS["EXPERIMENTAL"], width=1.5)))
    fig.add_trace(go.Scatter(x=xs, y=a * xs + b, mode="lines",
                             name=tr(f"LS fit: {a:.4f}·cmd {b:+.3f} (R²={r2:.4f})",
                                     f"ملاءمة: {a:.4f}·cmd {b:+.3f} (R²={r2:.4f})"),
                             line=dict(color=CREAM, width=1.5, dash="dash")))
    fig.update_layout(title=tr("Calibration curve: measured vs commanded angle", "منحنى المعايرة: المقاس مقابل المطلوب"),
                      height=height, xaxis=dict(title=tr("Commanded (°)", "المطلوب (°)"), range=[0, 185], dtick=30),
                      yaxis=dict(title=tr("Measured (°)", "المقاس (°)"), range=[0, 185], dtick=30))
    return fig


def step_plot(curves: list[tuple[str, np.ndarray, np.ndarray, str]], title: str, height=380,
              ref: float = 1.0) -> go.Figure:
    fig = go.Figure()
    for name, t, y, color in curves:
        fig.add_trace(go.Scatter(x=t, y=y, mode="lines", name=name, line=dict(color=color, width=2),
                                 hovertemplate="t=%{x:.3f} s · %{y:.3f}<extra></extra>"))
    fig.add_hline(y=ref, line=dict(color=MUTED, width=1, dash="dot"))
    fig.update_layout(title=title, height=height, xaxis_title="t (s)", yaxis_title="θ / θ_ref",
                      hovermode="x unified")
    return fig


def pz_map(poles, zeros, title: str, height=360, color=SRC_COLORS["THEORETICAL"]) -> go.Figure:
    fig = go.Figure()
    fig.add_vline(x=0, line=dict(color=BORDER, width=1))
    fig.add_hline(y=0, line=dict(color=BORDER, width=1))
    if len(poles):
        fig.add_trace(go.Scatter(x=np.real(poles), y=np.imag(poles), mode="markers", name=tr("Poles", "الأقطاب"),
                                 marker=dict(symbol="x", size=13, color=color, line=dict(width=2.5, color=color)),
                                 hovertemplate="%{x:.3f} %{y:+.3f}j<extra></extra>"))
    if len(zeros):
        fig.add_trace(go.Scatter(x=np.real(zeros), y=np.imag(zeros), mode="markers", name=tr("Zeros", "الأصفار"),
                                 marker=dict(symbol="circle-open", size=12, color=CREAM, line=dict(width=2)),
                                 hovertemplate="%{x:.3f} %{y:+.3f}j<extra></extra>"))
    fig.update_layout(title=title, height=height, xaxis_title="Re(s)", yaxis_title="Im(s)")
    return fig


def root_locus_plot(ks, arr, current_poles, ol_poles, ol_zeros, title, height=420) -> go.Figure:
    fig = go.Figure()
    fig.add_vline(x=0, line=dict(color=BORDER, width=1))
    for j in range(arr.shape[1]):
        col = arr[:, j]
        fig.add_trace(go.Scatter(x=col.real, y=col.imag, mode="lines", showlegend=(j == 0),
                                 name=tr("Locus (K: 0 → max)", "المحل الهندسي"),
                                 line=dict(color=SRC_COLORS["THEORETICAL"], width=1.6),
                                 customdata=ks, hovertemplate="K=%{customdata:.3g}<br>%{x:.2f} %{y:+.2f}j<extra></extra>"))
    fig.add_trace(go.Scatter(x=np.real(ol_poles), y=np.imag(ol_poles), mode="markers",
                             name=tr("Open-loop poles", "أقطاب الحلقة المفتوحة"),
                             marker=dict(symbol="x", size=12, color=CREAM, line=dict(width=2, color=CREAM))))
    if len(ol_zeros):
        fig.add_trace(go.Scatter(x=np.real(ol_zeros), y=np.imag(ol_zeros), mode="markers",
                                 name=tr("Open-loop zeros", "أصفار الحلقة المفتوحة"),
                                 marker=dict(symbol="circle-open", size=12, color=CREAM, line=dict(width=2))))
    fig.add_trace(go.Scatter(x=np.real(current_poles), y=np.imag(current_poles), mode="markers",
                             name=tr("Closed-loop poles at current gain", "أقطاب الحلقة المغلقة عند الكسب الحالي"),
                             marker=dict(symbol="diamond", size=11, color=GOLD, line=dict(color=PANEL, width=1.5))))
    fig.update_layout(title=title, height=height, xaxis_title="Re(s)", yaxis_title="Im(s)")
    return fig
