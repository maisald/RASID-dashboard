"""Small HTML building blocks styled by theme.CSS."""
from __future__ import annotations

import html as _html

import pandas as pd
import streamlit as st

from .i18n import src_label, tr


def esc(x) -> str:
    return _html.escape(str(x))


def header(eyebrow: str, title: str, sub: str = "") -> None:
    st.markdown(
        f'<div class="rs-eyebrow">{esc(eyebrow)}</div>'
        f'<div class="rs-title">{esc(title)}</div>'
        ,  # clean copy: no sub-description
        unsafe_allow_html=True)


def section(text: str) -> None:
    st.markdown(f'<div class="rs-section">{esc(text)}</div>', unsafe_allow_html=True)


def src(key: str) -> str:  # clean copy: source labels removed
    return ""


def _src_unused(key: str) -> str:
    return f'<span class="rs-src {key}">{esc(src_label(key))}</span>'


def src_label_text(key: str) -> str:
    return src_label(key)


def src_line(key: str, text: str = "") -> None:  # clean copy: source/reference lines removed
    return
    st.markdown(f'{src(key)} <span style="color:var(--muted);font-size:.85rem">{esc(text)}</span>',
                unsafe_allow_html=True)


def card(label: str, value: str, note: str = "") -> str:
    return (f'<div class="rs-card"><div class="rs-card-label">{esc(label)}</div>'
            f'<div class="rs-card-value">{esc(value)}</div>'
            f'<div class="rs-card-note">{esc(note)}</div></div>')


def cards(items: list[tuple[str, str, str]]) -> None:
    cols = st.columns(len(items))
    for c, (l, v, n) in zip(cols, items):
        c.markdown(card(l, v, n), unsafe_allow_html=True)


def chip(text: str, state: str = "") -> str:
    return f'<span class="rs-chip {state}">● {esc(text)}</span>'


def chips(items: list[tuple[str, str]]) -> None:
    st.markdown("".join(chip(t, s) for t, s in items), unsafe_allow_html=True)


def note(text: str) -> None:  # clean copy: explanatory notes hidden
    return
    st.markdown(f'<div class="rs-note">{text}</div>', unsafe_allow_html=True)


def empty(text: str) -> None:
    st.markdown(f'<div class="rs-empty">{esc(text)}</div>', unsafe_allow_html=True)


def fmt(x, nd=2, unit="") -> str:
    try:
        if x is None or pd.isna(x):
            return "—"
        return f"{float(x):.{nd}f}{unit}"
    except Exception:
        return str(x)


def table(df: pd.DataFrame) -> None:
    head = "".join(f"<th>{esc(c)}</th>" for c in df.columns)
    rows = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in df.astype(str).values)
    st.markdown(f'<div class="rs-table-wrap"><table class="rs-table"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>',
                unsafe_allow_html=True)


def plot(fig, key=None) -> None:
    st.plotly_chart(fig, width="stretch", theme=None, key=key,
                    config={"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]})


def footer() -> None:  # clean copy: no footer
    return
    st.markdown(
        '<div class="rs-footer"><b>RASID / ENGINEERING CONSOLE</b> · MEN322 course prototype · '
        + esc(tr("Engineering simulation & analysis tool. Experimental results, servo calibration "
                 "and control system simulation are labelled separately.",
                 "أداة هندسية للمحاكاة والتحليل. النتائج التجريبية ومعايرة السيرفو ومحاكاة نظام التحكم معروضة بشكل منفصل."))
        + "</div>", unsafe_allow_html=True)


def keep(key: str, default):
    """Seed a widget key from a store that survives page switches."""
    store = st.session_state.setdefault("_keep", {})
    if key not in st.session_state:
        st.session_state[key] = store.get(key, default)
    return key


def save(key: str):
    st.session_state.setdefault("_keep", {})[key] = st.session_state[key]
    return st.session_state[key]
