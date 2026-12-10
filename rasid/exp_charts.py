"""Charts for experiment datasets (default RASID test and uploads).

Each builder returns (figure, None) or (None, reason) so the page can explain a
missing graph instead of drawing an empty or misleading one. Every figure plots
the original data points; −1 distances are drawn as status markers only.
"""
from __future__ import annotations

import io
from typing import Optional

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .experiment import Dataset, detect_unit, num
from .i18n import tr
from .theme import CREAM, GOLD, MUTED, PANEL, SRC_COLORS

EXP = SRC_COLORS["EXPERIMENTAL"]
INVALID = "#c9655a"
# Fixed per-dataset colours for comparison (validated categorical order).
DS_COLORS = ["#d28e05", "#338ced", "#00a888", "#e24d8b"]


def _lab(ds_map: dict, role: str, fallback: str) -> str:
    col = ds_map.get(role)
    u = detect_unit(col) if col else None
    unit = {"deg": "°", "rad": "rad", "cm": "cm", "mm": "mm", "m": "m", "s": "s", "ms": "ms"}.get(u or "", "")
    return f"{fallback} ({unit})" if unit else fallback


def _base(fig, title, xt, yt, height=360):
    fig.update_layout(title=title, height=height, xaxis_title=xt, yaxis_title=yt, showlegend=True)
    return fig


def _pt(x, y, name, color=EXP, mode="markers", size=8, symbol="circle", **kw):
    return go.Scatter(x=x, y=y, mode=mode, name=name, line=dict(color=color, width=1.8),
                      marker=dict(size=size, color=color, symbol=symbol, line=dict(color=PANEL, width=1.2)), **kw)


def scan_x(ds: Dataset):
    m = ds.scan_map
    if m.get("time"):
        return num(ds.scans, m["time"]), _lab(m, "time", tr("Time", "الزمن"))
    if m.get("record"):
        return num(ds.scans, m["record"]), tr("Scan record (#)", "رقم السجل")
    return pd.Series(np.arange(1, len(ds.scans) + 1)), tr("Row index (#)", "رقم الصف")


# ------------------------------------------------------------------ scan-table graphs
def g_scan_angle(ds: Dataset, upto: Optional[int] = None, events_at: Optional[list] = None):
    if ds.scans is None or not ds.scan_map.get("scan_angle"):
        return None, tr("needs a scan-angle column in the scan table", "يتطلب عمود زاوية المسح")
    x, xt = scan_x(ds)
    a = num(ds.scans, ds.scan_map["scan_angle"])
    yt = _lab(ds.scan_map, "scan_angle", tr("Scan angle", "زاوية المسح"))
    fig = go.Figure()
    if upto is not None:
        fig.add_trace(_pt(x, a, "", color="rgba(210,142,5,0.22)", mode="lines+markers", size=6, hoverinfo="skip", showlegend=False))
        x2, a2 = x.iloc[: upto + 1], a.iloc[: upto + 1]
    else:
        x2, a2 = x, a
    fig.add_trace(_pt(x2, a2, tr("Scan angle · EXPERIMENTAL", "زاوية المسح · تجريبي"), mode="lines+markers",
                      hovertemplate=f"{xt}: %{{x}}<br>%{{y}}<extra></extra>"))
    for r in events_at or []:
        fig.add_vline(x=r, line=dict(color=CREAM, width=1, dash="dot"))
    if upto is not None:
        fig.add_vline(x=float(x.iloc[upto]), line=dict(color=GOLD, width=2))
    return _base(fig, tr("Scan angle vs ", "زاوية المسح مقابل ") + xt.split(" (")[0].lower(), xt, yt), None


def g_dist_angle(ds: Dataset, upto: Optional[int] = None):
    m = ds.scan_map
    if ds.scans is None or not (m.get("scan_angle") and m.get("distance")):
        return None, tr("needs scan-angle and distance columns", "يتطلب عمودي الزاوية والمسافة")
    a = num(ds.scans, m["scan_angle"])
    d = num(ds.scans, m["distance"])
    rng = slice(None) if upto is None else slice(0, upto + 1)
    a, d = a.iloc[rng], d.iloc[rng]
    ok = d > 0
    xt = _lab(m, "scan_angle", tr("Scan angle", "زاوية المسح"))
    yt = _lab(m, "distance", tr("Ultrasonic distance", "المسافة فوق الصوتية"))
    fig = go.Figure()
    fig.add_trace(_pt(a[ok], d[ok], tr("Recorded distance · EXPERIMENTAL", "المسافة المسجلة · تجريبي"),
                      hovertemplate="%{x}° · %{y:.2f}<extra></extra>"))
    bad = d.notna() & ~ok
    if bad.any():
        fig.add_trace(go.Scatter(x=a[bad], y=[0] * int(bad.sum()), mode="markers",
                                 name=tr("Invalid reading (e.g. −1 no echo), drawn at axis, not a distance",
                                         "قراءة غير صالحة (−1)، مرسومة على المحور وليست مسافة"),
                                 marker=dict(symbol="line-ns-open", size=14, color=INVALID, line=dict(width=2.5)),
                                 customdata=d[bad], hovertemplate="%{x}° · recorded %{customdata}<extra>invalid</extra>"))
    fig.update_xaxes(dtick=30)
    return _base(fig, tr("Ultrasonic distance vs scan angle", "المسافة فوق الصوتية مقابل زاوية المسح"), xt, yt), None


def g_timeline(ds: Dataset, ev: Optional[pd.DataFrame], upto: int):
    """Target-event timeline along the record axis, synchronised with playback."""
    x, xt = scan_x(ds)
    fig = go.Figure()
    cur = float(x.iloc[upto])
    if ev is not None and "record" in ev:
        past = ev[ev["record"] <= cur]
        fut = ev[ev["record"] > cur]
        pos = {e: ("top center" if k % 2 == 0 else "bottom center") for k, e in enumerate(ev["event"])}
        fig.add_trace(go.Scatter(x=fut["record"], y=[1] * len(fut), mode="markers+text", text=[f"E{int(e)}" for e in fut["event"]],
                                 textposition=[pos[e] for e in fut["event"]], name=tr("Upcoming event", "حدث قادم"),
                                 marker=dict(size=13, symbol="diamond-open", color=MUTED, line=dict(width=2)),
                                 textfont=dict(color=MUTED)))
        fig.add_trace(go.Scatter(x=past["record"], y=[1] * len(past), mode="markers+text", text=[f"E{int(e)}" for e in past["event"]],
                                 textposition=[pos[e] for e in past["event"]], name=tr("Event reached · EXPERIMENTAL", "حدث تم بلوغه · تجريبي"),
                                 marker=dict(size=14, symbol="diamond", color=EXP, line=dict(color=PANEL, width=1.5)),
                                 textfont=dict(color=CREAM),
                                 customdata=past[[c for c in ("reference", "corrected", "distance") if c in past]].to_numpy(),
                                 hovertemplate=tr("record %{x}<br>detected %{customdata[0]}° → corrected %{customdata[1]}°",
                                                  "السجل %{x}<br>المكتشفة %{customdata[0]}° ← المصححة %{customdata[1]}°") + "<extra></extra>"))
    fig.add_vline(x=cur, line=dict(color=GOLD, width=2))
    fig.update_layout(title=tr("Target event timeline", "الخط الزمني لأحداث الهدف"), height=250,
                      xaxis=dict(title=xt, range=[float(x.min()) - 1, float(x.max()) + 1]),
                      yaxis=dict(visible=False, range=[0.4, 1.6]), margin=dict(t=46, b=40),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=1, xanchor="right"))
    return fig


# ------------------------------------------------------------------ event-table graphs
def _need(ev, *cols):
    return ev is not None and all(c in ev and ev[c].notna().any() for c in cols)


def g_xy_events(ev, xcol, ycol, title, xt, yt, ref_line=False, highlight_upto=None):
    if not _need(ev, xcol, ycol):
        return None, tr(f"needs '{xcol}' and '{ycol}' columns", f"يتطلب العمودين '{xcol}' و '{ycol}'")
    fig = go.Figure()
    if ref_line:
        lo = float(min(ev[xcol].min(), ev[ycol].min())) - 10
        hi = float(max(ev[xcol].max(), ev[ycol].max())) + 10
        fig.add_trace(go.Scatter(x=[lo, hi], y=[lo, hi], mode="lines", name="y = x",
                                 line=dict(color=MUTED, width=1, dash="dot"), hoverinfo="skip"))
    e = ev if highlight_upto is None else ev[ev["record"] <= highlight_upto] if "record" in ev else ev
    if highlight_upto is not None and len(e) < len(ev):
        rest = ev.drop(e.index)
        fig.add_trace(_pt(rest[xcol], rest[ycol], tr("Not yet reached", "لم يتم بلوغه"), color="rgba(163,151,138,0.45)",
                          hoverinfo="skip"))
    fig.add_trace(_pt(e[xcol], e[ycol], f"{yt.split(' (')[0]} · " + tr("EXPERIMENTAL", "تجريبي"), size=11,
                      mode="markers" if ref_line else "lines+markers", customdata=e["event"],
                      hovertemplate=tr("event %{customdata}", "الحدث %{customdata}") + f"<br>{xt}: %{{x}}<br>{yt}: %{{y}}<extra></extra>"))
    if xcol == "event":
        fig.update_xaxes(dtick=1)
    return _base(fig, title, xt, yt, height=340), None


def g_correction_bar(ev, highlight_upto=None):
    if not _need(ev, "angular_correction"):
        return None, tr("needs corrected and initial (or reference) angle columns", "يتطلب عمود الزاوية المصححة والابتدائية")
    reached = ev["record"] <= highlight_upto if (highlight_upto is not None and "record" in ev) else pd.Series(True, index=ev.index)
    colors = [EXP if r else "rgba(163,151,138,0.45)" for r in reached]
    fig = go.Figure(go.Bar(x=ev["event"], y=ev["angular_correction"], marker_color=colors, width=0.5,
                           marker_line=dict(color=PANEL, width=2), name="Δθ = θcorr − θinit · " + tr("project-defined", "معرّف بالمشروع"),
                           hovertemplate=tr("event %{x}: Δθ = %{y}°", "الحدث %{x}: Δθ = %{y}°") + "<extra></extra>"))
    fig.update_xaxes(dtick=1)
    return _base(fig, tr("Angular correction vs event", "التصحيح الزاوي مقابل الحدث"), tr("Event (#)", "الحدث"), "Δθ (°)", 340), None


def g_event_comparison(ev):
    cols = [c for c in ("reference", "initial", "corrected", "final") if c in ev] if ev is not None else []
    if len(cols) < 2:
        return None, tr("needs at least two angle columns in the event table", "يتطلب عمودين للزوايا على الأقل")
    names = {"reference": tr("Detected/reference", "المكتشفة/المرجع"), "initial": tr("Initial servo", "الابتدائية"),
             "corrected": tr("Corrected", "المصححة"), "final": tr("Final servo", "النهائية")}
    fig = go.Figure()
    for i, c in enumerate(cols):
        fig.add_trace(go.Bar(x=ev["event"], y=ev[c], name=names[c], marker_color=DS_COLORS[i % 4],
                             marker_line=dict(color=PANEL, width=1.5), hovertemplate=f"{names[c]}: %{{y}}°<extra></extra>"))
    fig.update_layout(barmode="group")
    fig.update_xaxes(dtick=1)
    return _base(fig, tr("Experimental event comparison (all angle columns per event)", "مقارنة الأحداث التجريبية"),
                 tr("Event (#)", "الحدث"), tr("Angle (°)", "الزاوية (°)"), 360), None


def g_time_series(ds: Dataset, kind: str):
    """kind = 'error' (reference − response vs time) or 'response' (response & reference vs time).
    Uses the scan table when it carries time + reference/response columns."""
    m = ds.scan_map
    if ds.scans is None or not m.get("time"):
        return None, tr("needs a time column with response data in the same table", "يتطلب عمود زمن مع بيانات الاستجابة")
    t = num(ds.scans, m["time"])
    resp = num(ds.scans, m.get("corrected")) if m.get("corrected") else None
    ref = num(ds.scans, m.get("reference")) if m.get("reference") else None
    xt = _lab(m, "time", tr("Time", "الزمن"))
    if kind == "response":
        if resp is None:
            return None, tr("needs a response / measured angle column vs time", "يتطلب عمود استجابة مقابل الزمن")
        fig = go.Figure()
        fig.add_trace(_pt(t, resp, tr("Servo position response · EXPERIMENTAL", "استجابة موضع السيرفو · تجريبي"), mode="lines+markers"))
        if ref is not None:
            fig.add_trace(_pt(t, ref, tr("Reference", "المرجع"), color=CREAM, mode="lines", size=4))
        return _base(fig, tr("Servo position response vs time", "استجابة موضع السيرفو مقابل الزمن"), xt, tr("Angle (°)", "الزاوية (°)")), None
    if resp is None or ref is None:
        return None, tr("needs reference and response angle columns vs time", "يتطلب عمودي المرجع والاستجابة مقابل الزمن")
    fig = go.Figure(_pt(t, ref - resp, tr("Position error = reference − response · EXPERIMENTAL", "خطأ الموضع · تجريبي"), mode="lines+markers"))
    fig.add_hline(y=0, line=dict(color=MUTED, width=1))
    return _base(fig, tr("Position error vs time", "خطأ الموضع مقابل الزمن"), xt, tr("Error (°)", "الخطأ (°)")), None


# ------------------------------------------------------------------ export helper
def fig_to_png(fig: go.Figure) -> bytes:
    """Re-draw a cartesian plotly figure with matplotlib (no browser needed)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    f, ax = plt.subplots(figsize=(7.5, 3.6), dpi=150)
    bars = [t for t in fig.data if t.type == "bar"]
    nb = len(bars)
    width = 0.8 / max(1, nb)

    def _col(c):
        return c if isinstance(c, str) and not c.startswith("rgba") else "#999999"
    for tr_ in fig.data:
        name = tr_.name if tr_.showlegend is not False and tr_.name else None
        x = list(tr_.x) if tr_.x is not None else []
        y = list(tr_.y) if tr_.y is not None else []
        if tr_.type == "bar":
            mc = tr_.marker.color
            cols = [_col(c) for c in mc] if isinstance(mc, (list, tuple)) else _col(mc)
            k = bars.index(tr_)
            xs = [float(v) + (k - (nb - 1) / 2) * width for v in x]
            ax.bar(xs, y, color=cols, label=name, width=width * 0.92)
        elif tr_.type == "scatter":
            col = getattr(tr_.marker, "color", None)
            col = col if isinstance(col, str) and not col.startswith("rgba") else getattr(tr_.line, "color", None)
            col = _col(col)
            mode = tr_.mode or "markers"
            ls = "-" if "lines" in mode else "none"
            mk = "o" if "markers" in mode else None
            ax.plot(x, y, linestyle=ls, marker=mk, markersize=4, color=col, label=name, linewidth=1.3)
    lay = fig.layout
    ax.set_title(lay.title.text or "", fontsize=10, loc="left")
    ax.set_xlabel(lay.xaxis.title.text or "")
    ax.set_ylabel(lay.yaxis.title.text or "")
    ax.grid(True, color="#dddddd", linewidth=0.6)
    if any(l for l in ax.get_legend_handles_labels()[1]):
        ax.legend(fontsize=7, frameon=True, framealpha=0.85)
    f.tight_layout()
    buf = io.BytesIO()
    f.savefig(buf, format="png")
    plt.close(f)
    return buf.getvalue()


# ------------------------------------------------------------------ event-based (one value per detection event)
def g_ref_corrected(ev):
    """Reference (scan/detected) and corrected position per event. Corrected position = measured position (project convention)."""
    if not _need(ev, "reference", "corrected"):
        return None, tr("needs reference (scan) and corrected angle columns", "يتطلب عمودي زاوية المرجع والمصححة")
    fig = go.Figure()
    fig.add_trace(_pt(ev["event"], ev["reference"], tr("Reference = scan angle", "المرجع = زاوية المسح"), color=DS_COLORS[1],
                      mode="lines+markers", size=9, hovertemplate="event %{x}: θref = %{y}°<extra></extra>"))
    fig.add_trace(_pt(ev["event"], ev["corrected"], tr("Corrected = measured position", "المصححة = الموضع المقاس"), color=EXP,
                      mode="lines+markers", size=9, symbol="diamond", hovertemplate="event %{x}: θcorr = %{y}°<extra></extra>"))
    fig.update_xaxes(dtick=1)
    return _base(fig, tr("Reference & corrected position per event (event-based)", "المرجع والموضع المصحح لكل حدث (قائم على الأحداث)"),
                 tr("Event (#)", "الحدث"), tr("Angle (°)", "الزاوية (°)"), 340), None


def g_angular_error(ev):
    if not _need(ev, "e_theta"):
        return None, tr("needs reference (scan) and corrected angle columns", "يتطلب عمودي زاوية المرجع والمصححة")
    fig = go.Figure(go.Bar(x=ev["event"], y=ev["e_theta"], marker_color=SRC_COLORS["CALCULATED"] if "CALCULATED" in SRC_COLORS else EXP,
                           width=0.5, marker_line=dict(color=PANEL, width=2), name="eθ = θcorr − θscan",
                           hovertemplate=tr("event %{x}: eθ = %{y}°", "الحدث %{x}: eθ = %{y}°") + "<extra></extra>"))
    fig.update_xaxes(dtick=1)
    return _base(fig, tr("Angular error eθ = corrected − scan angle (event-based)", "الخطأ الزاوي eθ = المصححة − زاوية المسح (قائم على الأحداث)"),
                 tr("Event (#)", "الحدث"), "eθ (°)", 340), None


def g_control_output(ev):
    """The only control output the workbook logs: the final Servo 2 command at each event (no continuous u(t))."""
    if not _need(ev, "final"):
        return None, tr("needs a final Servo 2 command column in the event table", "يتطلب عمود الأمر النهائي للسيرفو 2")
    fig = go.Figure()
    fig.add_trace(_pt(ev["event"], ev["final"], tr("Final Servo 2 command (logged)", "الأمر النهائي للسيرفو 2 (مسجل)"), color=EXP,
                      mode="markers", size=11, symbol="square", hovertemplate="event %{x}: %{y}°<extra></extra>"))
    if "initial" in ev:
        fig.add_trace(_pt(ev["event"], ev["initial"], tr("Initial Servo 2 command (logged)", "الأمر الابتدائي للسيرفو 2 (مسجل)"),
                          color=DS_COLORS[1], mode="markers", size=9, hovertemplate="event %{x}: %{y}°<extra></extra>"))
    fig.update_xaxes(dtick=1)
    return _base(fig, tr("Available control output: Servo 2 commands per event (no continuous signal logged)",
                         "مخرج التحكم المتاح: أوامر السيرفو 2 لكل حدث (لا توجد إشارة مستمرة)"),
                 tr("Event (#)", "الحدث"), tr("Command (°)", "الأمر (°)"), 340), None
