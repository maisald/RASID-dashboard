"""PDF analysis report for an experiment dataset (Closed Loop Demo · Export Report).

Built in memory only; original uploads and the bundled workbooks are never written.
"""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from .reports import SOURCE_NOTE, _cell, _font_path

PROJECT_NOTE = ("Angular correction (Δθ = corrected − initial), angular difference (eθ = corrected − scan) and e% "
                "use the project assumption 'corrected position = measured position'. They are project-defined "
                "analytical values, not independent physical encoder measurements.")


def analysis_pdf(name: str, mapping: pd.DataFrame, validation: pd.DataFrame, summary: pd.DataFrame,
                 events: pd.DataFrame | None, pngs: list[tuple[str, bytes]], missing: list[tuple[str, str]]) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    font = "Helvetica"
    fp = _font_path()
    if fp:
        try:
            pdfmetrics.registerFont(TTFont("DejaVu", fp))
            font = "DejaVu"
        except Exception:
            pass
    ss = getSampleStyleSheet()
    H1 = ParagraphStyle("h1", parent=ss["Heading1"], fontName=font, fontSize=15)
    H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontName=font, fontSize=11.5, spaceBefore=8)
    S = ParagraphStyle("s", parent=ss["BodyText"], fontName=font, fontSize=8.4, leading=11)

    def tbl(df: pd.DataFrame, widths=None):
        df = df.copy()
        data = [list(map(str, df.columns))] + [[_cell(v) for v in r] for r in df.itertuples(index=False)]
        data = [[Paragraph(str(c), S) for c in row] for row in data]
        t = Table(data, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2d2722")),
                               ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#efe6d6")),
                               ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#bbbbbb")),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return t

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm, bottomMargin=14 * mm)
    story = [Paragraph("RASID · Closed Loop Demo · Experimental analysis report", H1),
             Paragraph(f"Dataset: <b>{name}</b>", S), Paragraph("Source label: EXPERIMENTAL (recorded data). " + SOURCE_NOTE, S),
             Paragraph(PROJECT_NOTE, S), Spacer(1, 6),
             Paragraph("Column mapping", H2), tbl(mapping),
             Paragraph("Data validation", H2), tbl(validation, [18 * mm, 22 * mm, 32 * mm, 108 * mm]),
             Paragraph("Calculated results", H2), tbl(summary)]
    if events is not None and len(events):
        keep = [c for c in ("event", "record", "distance", "reference", "initial", "corrected", "final",
                            "angular_correction", "e_theta", "e_pct") if c in events]
        story += [Paragraph("Event-by-event analysis (Δθ = angular_correction, eθ = e_theta, e% = e_pct; "
                            "e% is undefined where the reference angle is 0°)", S), tbl(events[keep].round(3))]
    story.append(PageBreak())
    story.append(Paragraph("Graphs (original data points, EXPERIMENTAL)", H2))
    for title, png in pngs:
        story += [Image(io.BytesIO(png), width=175 * mm, height=84 * mm), Spacer(1, 4)]
    if missing:
        story.append(Paragraph("Graphs not generated (the data does not support them)", H2))
        for t, why in missing:
            story.append(Paragraph(f"• {t}: {why}", S))
    doc.build(story)
    return buf.getvalue()
