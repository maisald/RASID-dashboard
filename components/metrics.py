"""metrics.py - metric cards and styled HTML tables."""
from __future__ import annotations

import html

import numpy as np
import pandas as pd
import streamlit as st

TAGS = {"PASS": "pass", "FAIL": "fail", "N/A": "na"}


def metric_cards(items: list[tuple]) -> None:
    """items: (label, value, hint[, tone]) with tone in '', 'danger', 'warn', 'off', 'gold'."""
    parts = ['<div class="cards">']
    for it in items:
        label, value, hint = it[0], it[1], it[2]
        tone = it[3] if len(it) > 3 else ""
        card_cls = tone if tone in ("danger", "warn", "off") else ""
        val_cls = "gold" if tone == "gold" else ""
        parts.append(f'<div class="card {card_cls}"><div class="label">{html.escape(str(label))}</div>'
                     f'<div class="value {val_cls}">{html.escape(str(value))}</div>'
                     f'<div class="hint">{html.escape(str(hint))}</div></div>')
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def _cell(v) -> str:
    if isinstance(v, str) and v.upper() in TAGS:
        return f'<span class="tag {TAGS[v.upper()]}">{v.upper()}</span>'
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return '<span class="tag na">N/A</span>'
    return html.escape(str(v))


def html_table(df: pd.DataFrame, raw_columns: tuple[str, ...] = ()) -> None:
    """Static, theme-matched table. PASS/FAIL/N/A become coloured tags. raw_columns hold trusted HTML."""
    head = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    rows = []
    for _, r in df.iterrows():
        cells = []
        for c in df.columns:
            cells.append(f"<td>{r[c] if c in raw_columns else _cell(r[c])}</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    st.markdown(f'<table class="tbl"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table>',
                unsafe_allow_html=True)


def fnum(v, nd=2, unit="") -> str:
    try:
        if v is None or not np.isfinite(v):
            return "N/A"
    except TypeError:
        return str(v)
    return f"{v:.{nd}f}" + (f" {unit}" if unit else "")
