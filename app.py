"""RASID | رَاصِد  -  dashboard entry point.   Run:  streamlit run app.py"""
import streamlit as st

st.set_page_config(page_title="RASID | رَاصِد", page_icon="📡", layout="wide", initial_sidebar_state="expanded")

from components.branding import inject_css, sidebar_brand, sidebar_footer  # noqa: E402
from components.state import get_dataset, init_state, render_sidebar_controls  # noqa: E402
from views import (p1_overview, p2_live_radar, p3_modeling, p4_control_design, p5_performance, p6_experimental, p7_report)  # noqa: E402

PAGES = {
    "1 · System Overview": p1_overview,
    "2 · Live Radar": p2_live_radar,
    "3 · System Modeling & Control": p3_modeling,
    "4 · Control Design & Analysis": p4_control_design,
    "5 · Performance Comparison": p5_performance,
    "6 · Experimental Analysis": p6_experimental,
    "7 · Results & Report": p7_report,
}

inject_css()
init_state()
with st.sidebar:
    sidebar_brand()
    page = st.radio("Navigate", list(PAGES), key="nav_page", label_visibility="collapsed")
    st.divider()
    render_sidebar_controls()
    sidebar_footer(st.session_state.get("mode_choice", "DEMO MODE"))

PAGES[page].render(get_dataset())
