"""Page colors for the Saudi-inspired dark green palette."""

import streamlit as st

from dashboard.constants import ACCENT, BACKGROUND, PRIMARY, SECONDARY, TEXT

CSS = f"""
<style>
  .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{
    background-color: {BACKGROUND};
    color: {TEXT};
  }}
  header[data-testid="stHeader"] {{
    background-color: {BACKGROUND};
  }}
  [data-testid="stSidebar"] {{
    background-color: {BACKGROUND};
    border-right: 1px solid {ACCENT};
  }}
  [data-testid="stSidebar"] .brand-kicker {{
    color: {ACCENT};
    letter-spacing: 0.14em;
    font-size: 0.78rem;
    font-weight: 700;
  }}
  .brand-title {{
    color: {TEXT};
    font-size: 1.35rem;
    font-weight: 700;
    line-height: 1.25;
    margin-top: 4px;
  }}
  .brand-sub, .sub {{
    color: {TEXT};
    font-size: 0.92rem;
    line-height: 1.45;
  }}
  .gold-rule {{
    width: 64px;
    height: 3px;
    background: {ACCENT};
    margin: 10px 0 14px 0;
    border-radius: 2px;
  }}
  .demo-banner {{
    background: {PRIMARY};
    border-left: 4px solid {ACCENT};
    color: {TEXT};
    padding: 10px 14px;
    border-radius: 8px;
    margin: 0 0 14px 0;
    line-height: 1.45;
  }}
  .card-row {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 12px;
    margin: 4px 0 16px 0;
  }}
  .card {{
    background: {PRIMARY};
    border-top: 3px solid {ACCENT};
    border-right: 1px solid {SECONDARY};
    border-bottom: 1px solid {SECONDARY};
    border-left: 1px solid {SECONDARY};
    border-radius: 14px;
    padding: 14px 16px 12px 16px;
  }}
  .card .label {{
    color: {TEXT};
    font-size: 0.78rem;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }}
  .card .value {{
    color: {TEXT};
    font-size: 1.45rem;
    font-weight: 700;
    margin: 4px 0;
    line-height: 1.2;
  }}
  .card .hint {{
    color: {TEXT};
    font-size: 0.8rem;
    line-height: 1.35;
  }}
  .flow {{
    display: flex;
    flex-wrap: wrap;
    align-items: stretch;
    gap: 8px;
    margin: 8px 0 4px 0;
  }}
  .flow-box {{
    background: {PRIMARY};
    border: 1px solid {ACCENT};
    border-radius: 12px;
    padding: 12px 14px;
    min-width: 140px;
    flex: 1;
    color: {TEXT};
  }}
  .flow-box span {{
    display: block;
    color: {TEXT};
    font-size: 0.85rem;
    margin-top: 4px;
  }}
  .flow-arrow {{
    align-self: center;
    color: {ACCENT};
    font-size: 1.4rem;
  }}
  .block-container {{
    padding-top: 1.4rem;
    max-width: 1240px;
  }}
  [data-testid="stCaptionContainer"] p {{
    color: {TEXT};
  }}
  .stButton > button, [data-testid="stDownloadButton"] button {{
    background-color: {PRIMARY};
    color: {TEXT};
    border: 1px solid {ACCENT};
    border-radius: 8px;
  }}
  .stButton > button:hover, [data-testid="stDownloadButton"] button:hover {{
    background-color: {PRIMARY};
    color: {TEXT};
    border-color: {SECONDARY};
  }}
  a {{
    color: {ACCENT};
  }}
</style>
"""


def inject_css() -> None:
    if hasattr(st, "html"):
        st.html(CSS)
    else:
        st.markdown(CSS, unsafe_allow_html=True)
