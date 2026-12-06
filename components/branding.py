"""branding.py - RASID theme (CSS), logo, sidebar brand block, page headers, small helpers."""
from __future__ import annotations

import html

import streamlit as st

from core.config import (BG, BG2, COURSE, DANGER, DISCLAIMER, GOLD, GREEN, MUTED, NEUTRAL, PROJECT_AR,
                         PROJECT_LONG, PROJECT_NAME, PROJECT_SUB, SAGE, WARNING, WHITE)

LOGO_SVG = f"""<svg viewBox="0 0 120 70" xmlns="http://www.w3.org/2000/svg" width="100%" height="100%">
<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{GREEN}"/><stop offset="1" stop-color="{BG}"/></linearGradient></defs>
<path d="M10 62 A50 50 0 0 1 110 62 Z" fill="url(#g)" stroke="{GOLD}" stroke-width="2"/>
<path d="M28 62 A32 32 0 0 1 92 62" fill="none" stroke="{SAGE}" stroke-width="1" opacity=".7"/>
<path d="M44 62 A16 16 0 0 1 76 62" fill="none" stroke="{SAGE}" stroke-width="1" opacity=".7"/>
<line x1="60" y1="62" x2="60" y2="12" stroke="{SAGE}" stroke-width="1" opacity=".5"/>
<line x1="60" y1="62" x2="25" y2="27" stroke="{SAGE}" stroke-width="1" opacity=".5"/>
<line x1="60" y1="62" x2="95" y2="27" stroke="{SAGE}" stroke-width="1" opacity=".5"/>
<path d="M60 62 L88 24 A46 46 0 0 1 98 33 Z" fill="{GOLD}" opacity=".25"/>
<line x1="60" y1="62" x2="88" y2="24" stroke="{GOLD}" stroke-width="3" stroke-linecap="round"/>
<circle cx="76" cy="40" r="3.2" fill="{DANGER}"/><circle cx="41" cy="38" r="2.6" fill="{SAGE}"/>
<circle cx="60" cy="62" r="3.5" fill="{GOLD}"/></svg>"""

CSS = f"""
<style>
.stApp {{ background: radial-gradient(1200px 600px at 80% -10%, {BG2} 0%, {BG} 55%); color:{WHITE}; }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stSidebar"] {{ background: linear-gradient(180deg, {BG2} 0%, {BG} 100%); border-right:1px solid rgba(199,166,91,.45); }}
.block-container {{ padding-top: 1.2rem; max-width: 1500px; }}
h1,h2,h3,h4,h5, p, li, label, span, div {{ color:{WHITE}; }}
h2, h3 {{ letter-spacing:.01em; }}
[data-testid="stCaptionContainer"] p, .muted {{ color:{MUTED} !important; }}
a {{ color:{GOLD}; }}
hr {{ border-color: rgba(199,166,91,.25); }}

.brand {{ display:flex; gap:12px; align-items:center; margin:2px 0 6px 0; }}
.brand .logo {{ width:74px; height:44px; flex:none; }}
.brand .name {{ font-size:1.55rem; font-weight:800; letter-spacing:.12em; line-height:1; color:{GOLD}; }}
.brand .ar {{ font-size:1.25rem; color:{WHITE}; line-height:1.2; font-family:'Geeza Pro','Noto Naskh Arabic','Arial',sans-serif; direction:rtl; }}
.idbar {{ display:flex; gap:16px; align-items:center; padding:10px 14px; margin-bottom:8px; border:1px solid rgba(199,166,91,.45); border-radius:12px; background:linear-gradient(90deg,{BG2},{BG}); }}
.idbar .right {{ display:flex; gap:8px; flex-wrap:wrap; justify-content:flex-end; }}
.brand-sub {{ color:{MUTED}; font-size:.78rem; line-height:1.35; margin:2px 0 4px 0; }}
.gold-rule {{ width:64px; height:3px; background:{GOLD}; margin:8px 0 12px 0; border-radius:2px; }}

.pill {{ display:inline-block; padding:3px 11px; border-radius:999px; font-size:.72rem; font-weight:800; letter-spacing:.08em; border:1px solid transparent; }}
.pill.demo {{ background:rgba(199,166,91,.18); color:{GOLD}; border-color:{GOLD}; }}
.pill.live {{ background:rgba(229,57,53,.18); color:#FF8A80; border-color:{DANGER}; }}
.pill.ok {{ background:rgba(101,169,130,.20); color:{SAGE}; border-color:{SAGE}; }}
.pill.warn {{ background:rgba(240,164,58,.18); color:{WARNING}; border-color:{WARNING}; }}
.pill.off {{ background:rgba(137,150,154,.18); color:{NEUTRAL}; border-color:{NEUTRAL}; }}

.page-head {{ background:linear-gradient(110deg,{GREEN} 0%, rgba(20,92,66,.15) 100%); border:1px solid rgba(199,166,91,.45);
  border-radius:16px; padding:16px 22px; margin:0 0 16px 0; display:flex; justify-content:space-between; gap:16px; align-items:center; flex-wrap:wrap; }}
.page-head .kick {{ color:{GOLD}; font-size:.72rem; letter-spacing:.16em; font-weight:700; }}
.page-head .title {{ font-size:1.65rem; font-weight:750; line-height:1.2; margin:2px 0; }}
.page-head .sub {{ color:{MUTED}; font-size:.92rem; }}
.page-head .right {{ display:flex; gap:8px; flex-wrap:wrap; justify-content:flex-end; }}

.cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin:4px 0 14px 0; }}
.card {{ background:rgba(20,92,66,.62); border:1px solid rgba(101,169,130,.45); border-top:3px solid {GOLD}; border-radius:14px; padding:12px 15px; }}
.card.danger {{ border-top-color:{DANGER}; background:rgba(229,57,53,.16); border-color:{DANGER}; }}
.card.warn {{ border-top-color:{WARNING}; }}
.card.off {{ border-top-color:{NEUTRAL}; }}
.card .label {{ color:{MUTED}; font-size:.7rem; letter-spacing:.09em; text-transform:uppercase; font-weight:600; }}
.card .value {{ color:{WHITE}; font-size:1.55rem; font-weight:760; line-height:1.2; margin-top:3px; }}
.card .value.gold {{ color:{GOLD}; }}
.card .hint {{ color:{MUTED}; font-size:.76rem; line-height:1.35; margin-top:2px; }}

.panel {{ background:rgba(16,59,46,.85); border:1px solid rgba(199,166,91,.35); border-radius:14px; padding:14px 18px; margin-bottom:12px; }}
.panel h4 {{ color:{GOLD}; margin:0 0 6px 0; font-size:1rem; }}
.callout {{ border-radius:10px; padding:10px 14px; margin:8px 0 12px 0; font-size:.9rem; line-height:1.5; }}
.callout.info {{ background:rgba(101,169,130,.14); border-left:4px solid {SAGE}; }}
.callout.demo {{ background:rgba(199,166,91,.14); border-left:4px solid {GOLD}; }}
.callout.warn {{ background:rgba(240,164,58,.14); border-left:4px solid {WARNING}; }}
.callout.alert {{ background:rgba(229,57,53,.20); border-left:4px solid {DANGER}; font-weight:600; }}
.callout.theory {{ background:rgba(127,183,232,.12); border-left:4px solid #7FB7E8; }}

table.tbl {{ width:100%; border-collapse:collapse; font-size:.88rem; margin:6px 0 12px 0; }}
table.tbl th {{ background:{GREEN}; color:{GOLD}; text-align:left; padding:7px 10px; font-weight:650; border-bottom:2px solid {GOLD}; }}
table.tbl td {{ padding:6px 10px; border-bottom:1px solid rgba(184,201,192,.18); color:{WHITE}; vertical-align:top; }}
table.tbl tr:nth-child(even) td {{ background:rgba(20,92,66,.28); }}
.tag {{ display:inline-block; padding:1px 9px; border-radius:6px; font-weight:800; font-size:.78rem; }}
.tag.pass {{ background:rgba(101,169,130,.25); color:#8FE0B0; }}
.tag.fail {{ background:rgba(229,57,53,.25); color:#FF8A80; }}
.tag.na {{ background:rgba(137,150,154,.25); color:{MUTED}; }}

.steps {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:10px; counter-reset:s; }}
.step {{ background:rgba(20,92,66,.55); border:1px solid rgba(101,169,130,.4); border-radius:12px; padding:10px 12px 10px 44px; position:relative; font-size:.86rem; }}
.step:before {{ counter-increment:s; content:counter(s); position:absolute; left:10px; top:9px; width:24px; height:24px; border-radius:50%;
  background:{GOLD}; color:{BG}; font-weight:800; text-align:center; line-height:24px; font-size:.82rem; }}
.step b {{ color:{GOLD}; display:block; }}

.stButton > button, [data-testid="stDownloadButton"] button {{ background:{GREEN}; color:{WHITE}; border:1px solid {GOLD}; border-radius:10px; font-weight:600; }}
.stButton > button:hover, [data-testid="stDownloadButton"] button:hover {{ background:{GOLD}; color:{BG}; border-color:{GOLD}; }}
.stTabs [data-baseweb="tab"] {{ color:{MUTED}; }}
.stTabs [aria-selected="true"] {{ color:{GOLD}; }}
div[data-testid="stDataFrame"] {{ border:1px solid rgba(199,166,91,.35); border-radius:10px; }}
.katex {{ color:{WHITE}; }}

@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');
/* ---- Figma "RASID — Aerospace Command Dashboard" styling ---- */
html, body, .stApp, button, input, select, textarea {{ font-family:'Inter',-apple-system,'Segoe UI',Roboto,sans-serif; }}
.stApp {{ background:{BG}; }}
[data-testid="stSidebar"] {{ background:#071F18; border-right:1px solid #285646; }}
[data-testid="stSidebar"] > div:first-child {{ padding-top:10px; }}
h1,h2,h3,h4,h5,p,li,label,span,div {{ color:#EAF1ED; }}
[data-testid="stCaptionContainer"] p, .muted {{ color:#9AB2A6 !important; }}
.fg-brand {{ display:flex; gap:10px; align-items:center; margin:4px 0 8px 0; }}
.fg-mark {{ width:38px; height:38px; border-radius:10px; background:#145C42; color:{GOLD}; font-weight:700; font-size:20px; display:flex; align-items:center; justify-content:center; flex:none; }}
.fg-name {{ font-size:18px; font-weight:700; color:#EAF1ED; line-height:1.1; letter-spacing:.04em; }}
.fg-ar {{ font-size:13px; color:{GOLD}; line-height:1.2; direction:rtl; text-align:left; font-family:'Geeza Pro','Noto Naskh Arabic',Arial,sans-serif; }}
.fg-sub {{ font-size:8px; font-weight:700; color:#9AB2A6; letter-spacing:.06em; line-height:1.5; margin:6px 0 8px 0; text-transform:uppercase; }}
.fg-rule {{ height:1px; background:#285646; margin:10px 0; }}
.fg-label {{ font-size:9px; font-weight:700; color:#9AB2A6; letter-spacing:.08em; text-transform:uppercase; margin:6px 0 6px 2px; }}
.fg-foot {{ font-size:9px; font-weight:700; color:#9AB2A6; letter-spacing:.04em; line-height:1.9; }}
.fg-foot .w {{ color:{WARNING}; font-size:11px; }} .fg-foot .g {{ color:{SAGE}; font-size:11px; }}
[data-testid="stSidebar"] div[role="radiogroup"] label {{ background:#071F18; border-radius:9px; padding:9px 12px; margin:0 0 4px 0; width:100%; }}
[data-testid="stSidebar"] div[role="radiogroup"] label:hover {{ background:#103B2E; }}
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{ background:#145C42; box-shadow:inset 3px 0 0 {GOLD}; }}
[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child {{ display:none; }}
[data-testid="stSidebar"] div[role="radiogroup"] label p {{ font-size:12px; color:#9AB2A6; }}
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p {{ color:#EAF1ED; font-weight:600; }}
.fg-top {{ font-size:12px; font-weight:700; color:#EAF1ED; letter-spacing:.08em; text-transform:uppercase; padding:4px 2px 10px 2px; }}
.fg-strip {{ display:flex; justify-content:flex-end; align-items:center; gap:10px; padding:6px 0 14px 0; flex-wrap:wrap; }}
.fg-badge {{ border-radius:20px; padding:7px 12px; font-size:10px; font-weight:700; letter-spacing:.05em; text-transform:uppercase; }}
.fg-badge.ok {{ background:#163F31; color:{SAGE}; }} .fg-badge.warn {{ background:#3E3020; color:{WARNING}; }}
.fg-badge.live {{ background:#3E1F20; color:#FF8A80; }} .fg-badge.off {{ background:#1D2B27; color:#9AB2A6; }}
.fg-strip .note {{ font-size:10px; color:#9AB2A6; }}
.fg-title {{ font-size:22px; font-weight:700; color:#EAF1ED; line-height:1.2; }}
.fg-subtitle {{ font-size:12px; color:#9AB2A6; margin:4px 0 16px 0; }}
.cards .card, .card {{ background:#103B2E; border:1px solid #285646; border-top:1px solid #285646; border-radius:12px; padding:16px 18px; }}
.card .label {{ font-size:10px; font-weight:700; letter-spacing:.08em; color:#9AB2A6; }}
.card .value {{ font-size:26px; font-weight:700; color:#EAF1ED; }}
.card .value.gold {{ color:{GOLD}; }}
.card .hint {{ font-size:10px; color:#9AB2A6; }}
.card.danger {{ background:#3A1F1E; border-color:{DANGER}; }}
.card.warn {{ border-color:{WARNING}; }}
.panel {{ background:#103B2E; border:1px solid #285646; border-radius:14px; }}
.callout {{ background:#103B2E; border:1px solid #285646; border-radius:12px; font-size:12px; }}
.callout.info {{ border-left:3px solid {SAGE}; }} .callout.demo {{ border-left:3px solid {GOLD}; }}
.callout.warn {{ border-left:3px solid {WARNING}; }} .callout.alert {{ border-left:3px solid {DANGER}; background:#3A1F1E; }}
.callout.theory {{ border-left:3px solid #7FB7E8; }}
h3 {{ font-size:11px !important; font-weight:700 !important; letter-spacing:.08em; text-transform:uppercase; color:{GOLD} !important; }}
.step {{ background:#164333; border:1px solid #285646; }}
table.tbl th {{ background:#164333; color:{GOLD}; font-size:10px; letter-spacing:.06em; text-transform:uppercase; border-bottom:1px solid #285646; }}
table.tbl td {{ border-bottom:1px solid #285646; }}
table.tbl tr:nth-child(even) td {{ background:rgba(22,67,51,.45); }}
.stButton > button, [data-testid="stDownloadButton"] button {{ background:#164333; border:1px solid #285646; border-radius:9px; font-size:12px; }}
.stButton > button:hover, [data-testid="stDownloadButton"] button:hover {{ background:{GOLD}; color:#071F18; border-color:{GOLD}; }}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def pill(text: str, kind: str = "ok") -> str:
    return f'<span class="pill {kind}">{html.escape(text)}</span>'


def sidebar_brand() -> None:
    """Figma sidebar: brand mark, RASID, Arabic name, full name, COMMAND CENTER label."""
    st.markdown(
        f'<div class="fg-brand"><div class="fg-mark">R</div><div><div class="fg-name">{PROJECT_NAME}</div>'
        f'<div class="fg-ar">{PROJECT_AR}</div></div></div>'
        f'<div class="fg-sub">{html.escape(PROJECT_LONG)}</div><div class="fg-rule"></div>'
        f'<div class="fg-label">Command center</div>', unsafe_allow_html=True)


def sidebar_footer(mode_label: str = "DEMO MODE") -> None:
    live = mode_label.startswith("LIVE")
    st.markdown(
        f'<div class="fg-rule"></div><div class="fg-foot">{html.escape(COURSE.upper())}<br>'
        f'<span class="{"g" if live else "w"}">Arduino · {"Live link" if live else "Offline (replay)"}</span><br>'
        f'<span class="g">Mode · {"LIVE" if live else "DEMO"}</span><br><span style="color:#9AB2A6;font-weight:400">UI build: Figma style v2</span></div>', unsafe_allow_html=True)


def page_header(title: str, subtitle: str, mode_label: str, status_text: str, status_kind: str) -> None:
    """Figma layout: small uppercase page name, status strip (mode + system status), then heading and subtitle."""
    live = mode_label.startswith("LIVE")
    kind = {"ok": "ok", "live": "live", "warn": "warn", "off": "off"}.get(status_kind, "off")
    st.markdown(
        f'<div class="fg-top">{html.escape(title)}</div>'
        f'<div class="fg-strip"><span class="fg-badge {"live" if live else "ok"}">● {html.escape(mode_label)}</span>'
        f'<span class="fg-badge {kind}">● SYSTEM · {html.escape(status_text)}</span>'
        f'<span class="note">{"LIVE STREAM" if live else "RECORDED DATA REPLAY"}</span></div>'
        f'<div class="fg-title">{html.escape(title)}</div>'
        f'<div class="fg-subtitle">{html.escape(PROJECT_NAME)} · {html.escape(COURSE)} &nbsp;/&nbsp; {html.escape(subtitle)}</div>',
        unsafe_allow_html=True)


def callout(text_html: str, kind: str = "info") -> None:
    """text_html is trusted markup written in this code base (not user data)."""
    st.markdown(f'<div class="callout {kind}">{text_html}</div>', unsafe_allow_html=True)


def section(title: str, caption: str | None = None) -> None:
    st.markdown(f"### {title}")
    st.markdown('<div class="gold-rule"></div>', unsafe_allow_html=True)
    if caption:
        st.caption(caption)


def footer() -> None:
    st.markdown(f'<div class="muted" style="font-size:.78rem;margin-top:26px;border-top:1px solid rgba(199,166,91,.25);padding-top:8px">'
                f'{html.escape(DISCLAIMER)}</div>', unsafe_allow_html=True)


def show_chart(fig, key: str, height: int | None = None) -> None:
    """Plotly chart stretched to the column width; works on old and new Streamlit versions."""
    if height:
        fig.update_layout(height=height)
    try:
        st.plotly_chart(fig, width="stretch", key=key, config={"displaylogo": False})
    except TypeError:
        st.plotly_chart(fig, use_container_width=True, key=key, config={"displaylogo": False})


def show_df(df, height: int | None = None, **kw) -> None:
    args = dict(hide_index=True, **kw)
    if height:
        args["height"] = height
    try:
        st.dataframe(df, width="stretch", **args)
    except TypeError:
        st.dataframe(df, use_container_width=True, **args)
