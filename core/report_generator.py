"""
report_generator.py - automatic report text (Markdown) and PDF (ReportLab, optional dependency).

The report keeps two kinds of results strictly apart:
  EXPERIMENTAL  numbers computed from recorded / received Arduino data
  THEORETICAL   numbers simulated from the MEN 322 course model (never a measurement of the prototype)
"""
from __future__ import annotations

import io
from datetime import datetime

import numpy as np

from core.config import COURSE, DANGER_THRESHOLD_CM, DISCLAIMER, PROJECT_LONG, PROJECT_SUB, REQ_OVERSHOOT_PCT, REQ_SETTLING_S

FUTURE = [
    "Add an independent angle sensor (potentiometer or encoder) on the output shaft so a genuine closed-loop position controller can be built and measured.",
    "Identify J, b_theta and K_tau experimentally from a recorded angle step response, then compare the identified model with the course example.",
    "Investigate the unusually high distance readings (target placement, reflections, sensor mounting, noise) and repeat the scan with a defined target.",
    "Use several echo samples per angle (median filter) to reduce missing and spurious readings.",
    "Verify the wiring and firmware of any additional response servo before adding it to the dashboard.",
    "Tune PI / PD / PID gains against the course requirements (Ts <= 2 s, %OS <= 10 %, e_ss = 0) using the identified model.",
]


def _f(v, nd=2, unit=""):
    try:
        if v is None or not np.isfinite(v):
            return "N/A"
    except TypeError:
        return str(v)
    return f"{v:.{nd}f}" + (f" {unit}" if unit else "")


def conclusions(ctx: dict) -> list[str]:
    s, out = ctx["stats"], []
    mode = ctx["mode"]
    if s["total"]:
        out.append(f"EXPERIMENTAL ({mode}): {s['total']} raw records were analysed; {s['valid']} ({_f(s['valid_pct'], 1)} %) are valid detections within "
                   f"{ctx['max_range']:g} cm, {s['unknown']} are unknown (no echo) and {s['out_of_range']} are out of range. Raw data were kept unchanged.")
        if s["danger"]:
            angs = ", ".join(f"{a:g} deg" for a in ctx["danger_angles"])
            out.append(f"{s['danger']} danger detections (distance <= {DANGER_THRESHOLD_CM:g} cm) occurred at scan angles: {angs}. "
                       f"The smallest valid distance was {_f(s['min'], 2, 'cm')}.")
        else:
            out.append("No danger detections occurred in the analysed records.")
        if s["out_of_range"]:
            out.append(f"{s['out_of_range']} readings above {ctx['max_range']:g} cm (maximum {_f(s['num_max'], 2, 'cm')}) were retained and flagged for investigation; "
                       "they are not assumed to be genuine detections.")
    else:
        out.append("No experimental records were available when this report was generated.")
    out.append("The recorded experiment is Open-Loop Task B: the commanded servo angle was not corrected by the measured distance, and the actual servo "
               "angle was not measured. No physical closed-loop performance is claimed.")
    for c in ctx["control"]:
        m = c["metrics"]
        out.append(f"THEORETICAL ({c['name']}, simulated): " + ("unstable" if not c["stable"] else
                   f"Ts = {_f(m['settle'], 2, 's')}, %OS = {_f(m['overshoot'], 1, '%')}, e_ss = {_f(m['ess'], 3)}; requirements: "
                   + ", ".join(f"{k} {v}" for k, (v, _) in c["req"].items())) + ".")
    return out


def build_markdown(ctx: dict) -> str:
    s = ctx["stats"]
    L = [f"# RASID — Project Report Summary", f"**{PROJECT_LONG}**  ", f"{PROJECT_SUB}  ", f"{COURSE}  ",
         f"Generated: {ctx['generated']} · Mode: **{ctx['mode']}** · Source: {ctx['source']}", "", f"> {DISCLAIMER}", "",
         "## 1. Experimental dataset (open loop)", f"- Total records: {s['total']}", f"- Valid detections (<= {ctx['max_range']:g} cm): {s['valid']} ({_f(s['valid_pct'], 1)} %)",
         f"- Danger (<= {DANGER_THRESHOLD_CM:g} cm): {s['danger']}", f"- Unknown: {s['unknown']} · Out of range: {s['out_of_range']}",
         f"- Mean / min / max valid distance: {_f(s['mean'])} / {_f(s['min'])} / {_f(s['max'])} cm · std {_f(s['std'])} cm", ""]
    if ctx["flags"]:
        L += ["### Data-quality flags"] + [f"- {f}" for f in ctx["flags"]] + [""]
    L += ["## 2. Controller analysis — THEORETICAL (course model simulation)",
          "| Controller | Stable | Rise (s) | Peak (s) | Settling (s) | %OS | e_ss | Ts<=2 | %OS<=10 | e_ss=0 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for c in ctx["control"]:
        m = c["metrics"]
        L.append(f"| {c['name']} | {'yes' if c['stable'] else 'NO'} | {_f(m['rise'], 3)} | {_f(m['peak'], 3)} | {_f(m['settle'], 3)} | {_f(m['overshoot'], 2)} | {_f(m['ess'], 4)} | "
                 + " | ".join(v for v, _ in c["req"].values()) + " |")
    L += ["", "## 3. Conclusions"] + [f"- {t}" for t in conclusions(ctx)] + ["", "## 4. Future improvements"] + [f"- {t}" for t in FUTURE]
    return "\n".join(L)


# --------------------------------------------------------------------------- #
_ASCII = {"≤": "<=", "≥": ">=", "→": "->", "−": "-", "–": "-", "—": "-", "·": "|", "°": " deg", "ζ": "zeta", "ω": "w", "θ": "theta", "τ": "tau",
          "µ": "u", "×": "x", "“": '"', "”": '"', "’": "'", "✔": "ok", "⚠": "!"}


def _safe(t) -> str:
    t = str(t)
    for k, v in _ASCII.items():
        t = t.replace(k, v)
    return t.encode("latin-1", "replace").decode("latin-1")


def pdf_available() -> bool:
    try:
        import reportlab  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def build_pdf(ctx: dict) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    green, gold = colors.HexColor("#145C42"), colors.HexColor("#C7A65B")
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Heading1"], textColor=green, fontSize=20, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], textColor=green, fontSize=13, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9.2, leading=12.5)
    small = ParagraphStyle("s", parent=body, fontSize=8, textColor=colors.HexColor("#444444"))
    P = lambda t, st=body: Paragraph(_safe(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), st)  # noqa: E731

    def table(rows, widths=None):
        t = Table([[P(c, small if i else ParagraphStyle("th", parent=small, textColor=colors.white)) for c in r] for i, r in enumerate(rows)],
                  colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), green), ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#999999")),
                               ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EEF4F0")]),
                               ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        return t

    s = ctx["stats"]
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title="RASID project report", author="RASID dashboard")
    el = [P("RASID - Project Report Summary", h1), P(PROJECT_LONG, body), P(PROJECT_SUB, body), P(COURSE, body),
          P(f"Generated {ctx['generated']} | Mode: {ctx['mode']} | Data source: {ctx['source']}", small), Spacer(1, 4), P(DISCLAIMER, small),
          P("1. Experimental dataset (open loop)", h2),
          table([["Quantity", "Value"], ["Total records", s["total"]], [f"Valid detections (<= {ctx['max_range']:g} cm)", f"{s['valid']} ({_f(s['valid_pct'], 1)} %)"],
                 [f"Danger (<= {DANGER_THRESHOLD_CM:g} cm)", s["danger"]], ["Unknown (no echo / invalid)", s["unknown"]], ["Out of range", s["out_of_range"]],
                 ["Mean valid distance", _f(s["mean"], 2, "cm")], ["Minimum / maximum valid distance", f"{_f(s['min'], 2)} / {_f(s['max'], 2)} cm"],
                 ["Standard deviation (valid)", _f(s["std"], 2, "cm")], ["Time range", f"{_f(s['t_min'], 2)} - {_f(s['t_max'], 2)} s"]], [90 * mm, 70 * mm])]
    if ctx["flags"]:
        el += [P("Data-quality flags", h2)] + [P("- " + f) for f in ctx["flags"]]
    el += [P("2. Controller analysis - THEORETICAL (course model simulation)", h2),
           P("Plant: " + ctx["plant_text"] + ". These values come from numerical simulation of transfer functions, not from the physical prototype.", small)]
    rows = [["Controller", "Stable", "Rise (s)", "Peak (s)", "Settling (s)", "%OS", "e_ss", "Ts<=2", "%OS<=10", "e_ss=0"]]
    for c in ctx["control"]:
        m = c["metrics"]
        rows.append([c["name"], "yes" if c["stable"] else "NO", _f(m["rise"], 3), _f(m["peak"], 3), _f(m["settle"], 3), _f(m["overshoot"], 2), _f(m["ess"], 4)]
                    + [v for v, _ in c["req"].values()])
    el += [table(rows), Spacer(1, 4), P(f"Requirements: Ts <= {REQ_SETTLING_S:g} s, %OS <= {REQ_OVERSHOOT_PCT:g} %, e_ss = 0. Gains: " + ctx["gains_text"] +
                                       " (course example values unless changed; not experimentally optimised).", small),
           P("3. Conclusions", h2)] + [P("- " + t) for t in conclusions(ctx)] + [P("4. Future improvements", h2)] + [P("- " + t) for t in FUTURE]
    doc.build(el)
    return buf.getvalue()


def now_stamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")
