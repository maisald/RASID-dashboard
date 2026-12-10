"""Visual theme: dark charcoal/brown, gold/amber accent, cream text."""
from __future__ import annotations

import base64
from pathlib import Path

import plotly.graph_objects as go
import plotly.io as pio

BG = "#1d1a17"
PANEL = "#26211d"
PANEL_2 = "#2d2722"
BORDER = "#43392f"
GOLD = "#e8952e"
GOLD_SOFT = "#c98a3a"
CREAM = "#efe6d6"
MUTED = "#a3978a"
GRID = "#3a322b"

# Provenance colours (validated for CVD on the PANEL surface, see README):
# experimental / simulated / theoretical pass all-pairs; predicted is only ever
# drawn next to experimental (that pair passes too) and always carries a
# diamond marker + dash-dot line as a second cue.
SRC_COLORS = {
    "EXPERIMENTAL": "#d28e05",
    "SIMULATED": "#00a888",
    "THEORETICAL": "#338ced",
    "PREDICTED": "#e24d8b",
    "EXCLUDED": "#7d7267",
}
SRC_DASH = {"EXPERIMENTAL": "solid", "SIMULATED": "dash", "THEORETICAL": "solid",
            "PREDICTED": "dashdot"}
SRC_SYMBOL = {"EXPERIMENTAL": "circle", "SIMULATED": "square", "THEORETICAL": "triangle-up",
              "PREDICTED": "diamond", "EXCLUDED": "x"}

FONT_UI = "'Inter', 'Segoe UI', 'Noto Sans Arabic', 'Tahoma', system-ui, sans-serif"
FONT_MONO = "'JetBrains Mono', 'IBM Plex Mono', 'Consolas', 'DejaVu Sans Mono', monospace"

# Arabic version: Thmanyah Sans (thmanyah.com), embedded in the page only when Arabic is selected.
# Licence: the font may be embedded in a website but the font files may not be re-hosted, so they are
# kept locally in assets/fonts/thmanyah/ (git-ignored). Without them the Arabic pages fall back to FONT_UI.
AR_FONT = "RASID Thmanyah"
FONT_AR = f"'{AR_FONT}', " + FONT_UI
_AR_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "thmanyah"
_AR_FILES = {400: "thmanyahsans-Regular.woff2", 700: "thmanyahsans-Bold.woff2"}


def _ar_font_face() -> str:
    out = []
    for weight, name in _AR_FILES.items():
        try:
            b64 = base64.b64encode((_AR_DIR / name).read_bytes()).decode()
        except OSError:
            continue
        out.append("@font-face { font-family:'%s'; src:url(data:font/woff2;base64,%s) format('woff2'); "
                   "font-weight:%d; font-style:normal; font-display:swap; }" % (AR_FONT, b64, weight))
    return "\n".join(out)


def ar_font_available() -> bool:
    return all((_AR_DIR / n).is_file() for n in _AR_FILES.values())


def register_plotly_template() -> None:
    t = go.layout.Template()
    t.layout = go.Layout(
        paper_bgcolor=PANEL, plot_bgcolor=PANEL,
        font=dict(family=FONT_AR, color=CREAM, size=13),
        title=dict(font=dict(size=15, color=CREAM), x=0.01, xanchor="left", y=0.98, yanchor="top"),
        colorway=[SRC_COLORS["EXPERIMENTAL"], SRC_COLORS["THEORETICAL"], SRC_COLORS["SIMULATED"]],
        xaxis=dict(gridcolor=GRID, zerolinecolor=BORDER, linecolor=BORDER, tickcolor=BORDER,
                   title_font=dict(color=MUTED, size=12), tickfont=dict(color=MUTED)),
        yaxis=dict(gridcolor=GRID, zerolinecolor=BORDER, linecolor=BORDER, tickcolor=BORDER,
                   title_font=dict(color=MUTED, size=12), tickfont=dict(color=MUTED)),
        polar=dict(bgcolor=PANEL,
                   radialaxis=dict(gridcolor=GRID, linecolor=BORDER, tickfont=dict(color=MUTED, size=10)),
                   angularaxis=dict(gridcolor=GRID, linecolor=BORDER, tickfont=dict(color=MUTED, size=10))),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=CREAM, size=12),
                    orientation="h", yanchor="top", y=-0.2, xanchor="left", x=0),
        hoverlabel=dict(bgcolor=PANEL_2, bordercolor=GOLD_SOFT, font=dict(color=CREAM, family=FONT_AR)),
        margin=dict(l=56, r=20, t=56, b=40),
        hovermode="closest",
    )
    pio.templates["rasid"] = t
    pio.templates.default = "rasid"


CSS = f"""
<style>
:root {{
  --bg:{BG}; --panel:{PANEL}; --panel2:{PANEL_2}; --border:{BORDER};
  --gold:{GOLD}; --cream:{CREAM}; --muted:{MUTED};
}}
html, body, .stApp {{ background:var(--bg); color:var(--cream); font-family:{FONT_UI}; }}
[data-testid="stHeader"] {{ background:transparent; }}
[data-testid="stSidebar"] {{ background:#211d1a; border-right:1px solid var(--border); }}
[data-testid="stSidebar"] * {{ color:var(--cream); }}
.block-container {{ padding-top:1.6rem; max-width:1400px; }}
h1, h2, h3, h4 {{ color:var(--cream); letter-spacing:.2px; }}
.rs-eyebrow {{ font-family:{FONT_MONO}; color:var(--gold); font-size:.74rem; letter-spacing:.16em;
   text-transform:uppercase; margin-bottom:.15rem; }}
.rs-title {{ font-size:1.65rem; font-weight:700; margin:0 0 .2rem 0; }}
.rs-sub {{ color:var(--muted); margin-bottom:1rem; }}
.rs-brand {{ display:flex; gap:.7rem; align-items:center; margin:.2rem 0 1.1rem 0; }}
.rs-logo {{ width:40px; height:40px; border-radius:8px; background:var(--cream); color:#1d1a17;
   display:flex; align-items:center; justify-content:center; font-weight:800; font-family:{FONT_MONO}; }}
.rs-brand-name {{ font-weight:800; letter-spacing:.12em; font-size:1.15rem; }}
.rs-brand-ar {{ font-size:1.05rem; margin-inline-start:.35rem; }}
.rs-brand-sub {{ font-family:{FONT_MONO}; font-size:.66rem; letter-spacing:.18em; color:var(--muted); }}
.rs-section {{ font-family:{FONT_MONO}; font-size:.72rem; letter-spacing:.16em; color:var(--muted);
   text-transform:uppercase; margin:.4rem 0 .4rem 0; }}
.rs-card {{ background:var(--panel); border:1px solid var(--border); border-radius:6px; padding:14px 16px;
   min-height:108px; }}
.rs-card-label {{ font-family:{FONT_MONO}; font-size:.7rem; letter-spacing:.12em; color:var(--muted);
   text-transform:uppercase; }}
.rs-card-value {{ font-size:1.7rem; font-weight:700; margin:.35rem 0 .15rem 0; color:var(--cream); }}
.rs-card-note {{ font-size:.74rem; color:var(--muted); }}
.rs-chip {{ display:inline-block; font-family:{FONT_MONO}; font-size:.66rem; letter-spacing:.12em;
   padding:3px 9px; border:1px solid var(--border); border-radius:4px; color:var(--muted);
   text-transform:uppercase; margin:0 6px 6px 0; background:transparent; }}
.rs-chip.on {{ color:var(--gold); border-color:var(--gold); background:rgba(232,149,46,.08); }}
.rs-chip.ok {{ color:#8fc79a; border-color:#4f7a58; }}
.rs-chip.warn {{ color:#e9b85c; border-color:#8a6a2c; }}
.rs-chip.bad {{ color:#e58a7a; border-color:#8a4a3f; }}
.rs-src {{ display:inline-block; font-family:{FONT_MONO}; font-size:.64rem; letter-spacing:.12em;
   padding:2px 8px; border-radius:3px; margin-inline-end:6px; font-weight:700; color:#1d1a17; }}
.rs-src.EXPERIMENTAL {{ background:{SRC_COLORS['EXPERIMENTAL']}; }}
.rs-src.SIMULATED {{ background:{SRC_COLORS['SIMULATED']}; }}
.rs-src.THEORETICAL {{ background:{SRC_COLORS['THEORETICAL']}; }}
.rs-src.PREDICTED {{ background:{SRC_COLORS['PREDICTED']}; }}
.rs-src.ASSUMED {{ background:#c9b28f; }}
.rs-src.LIVE {{ background:{GOLD}; }}
.rs-src.RAW {{ background:{SRC_COLORS['EXPERIMENTAL']}; }}
.rs-src.CALCULATED {{ background:transparent; color:{SRC_COLORS['EXPERIMENTAL']}; border:1.5px solid {SRC_COLORS['EXPERIMENTAL']}; }}
.rs-src.CONCEPTUAL {{ background:transparent; color:{CREAM}; border:1.5px dashed {MUTED}; }}
.rs-src.AVAILABLE {{ background:transparent; color:#8fc79a; border:1.5px solid #4f7a58; }}
.rs-src.MATLAB {{ background:transparent; color:{SRC_COLORS['THEORETICAL']}; border:1.5px dashed {SRC_COLORS['THEORETICAL']}; }}
.rs-src.CALIBRATION {{ background:#c98a2e; }}
.rs-src.INTERACTIVE {{ background:transparent; color:#e9b85c; border:1.5px solid #e9b85c; }}
.rs-src.REQUIRED {{ background:transparent; color:#e9b85c; border:1.5px solid #8a6a2c; }}
.rs-diagram {{ overflow-x:auto; background:var(--panel); border:1px solid var(--border); border-radius:6px;
   padding:14px 10px; margin:.3rem 0 .6rem 0; }}
.rs-diagram svg {{ min-width:880px; width:100%; height:auto; display:block; }}
.rs-diagram g.blk:hover rect, .rs-diagram g.blk:hover circle {{ stroke:{GOLD}; stroke-width:2.5; fill:#3a2e22; }}
.rs-diagram g.blk {{ cursor:help; }}
.rs-eq {{ background:var(--panel); border:1px solid var(--border); border-radius:6px; padding:12px 16px; margin-bottom:10px; }}
.rs-step {{ background:var(--panel); border:1px solid var(--border); border-radius:6px; padding:12px 14px; height:100%; }}
.rs-step h5 {{ margin:0 0 .35rem 0; font-size:.95rem; color:var(--cream); }}
.rs-step p {{ font-size:.82rem; color:var(--muted); margin:.3rem 0 0 0; }}
.rs-note {{ border-inline-start:3px solid var(--gold); background:rgba(232,149,46,.06); padding:10px 14px;
   border-radius:0 4px 4px 0; color:var(--cream); font-size:.9rem; margin:.4rem 0 .8rem 0; }}
.rs-empty {{ border:1px dashed var(--border); border-radius:6px; padding:28px; text-align:center;
   color:var(--muted); font-family:{FONT_MONO}; letter-spacing:.1em; font-size:.8rem; }}
.rs-footer {{ font-size:.74rem; color:var(--muted); border-top:1px solid var(--border); padding-top:.8rem;
   margin-top:1.2rem; }}
.rs-footer b {{ color:var(--gold); }}
div[data-testid="stMetric"] {{ background:var(--panel); border:1px solid var(--border); border-radius:6px;
   padding:10px 14px; }}
div[data-testid="stMetricLabel"] p {{ font-family:{FONT_MONO}; font-size:.7rem !important; letter-spacing:.1em;
   text-transform:uppercase; color:var(--muted) !important; }}
.stTabs [data-baseweb="tab-list"] {{ gap:4px; border-bottom:1px solid var(--border); }}
.stTabs [data-baseweb="tab"] {{ font-family:{FONT_MONO}; letter-spacing:.06em; }}
.stButton>button[kind="primary"], .stDownloadButton>button[kind="primary"] {{ background:var(--gold);
   color:#1d1a17; border:none; font-weight:700; letter-spacing:.06em; }}
[data-testid="stSidebar"] [role="radiogroup"] label {{ border:1px solid transparent; border-radius:6px;
   padding:8px 10px; margin-bottom:4px; width:100%; }}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {{ background:rgba(232,149,46,.12);
   border-color:#8a5a22; }}
div.rs-table-wrap {{ overflow-x:auto; max-width:100%; -webkit-overflow-scrolling:touch; }}
table.rs-table {{ width:100%; border-collapse:collapse; font-size:.86rem; }}
table.rs-table th {{ font-family:{FONT_MONO}; font-size:.68rem; letter-spacing:.1em; color:var(--muted);
   text-transform:uppercase; text-align:start; border-bottom:1px solid var(--border); padding:6px 8px; }}
table.rs-table td {{ border-bottom:1px solid #332b25; padding:6px 8px; }}
</style>
"""

RTL_CSS = ("<style>\n" + _ar_font_face() + """
.stApp, .stApp p, .stApp li, .stApp label, .stApp button, .stApp input, .stApp textarea, .stApp h1, .stApp h2,
.stApp h3, .stApp h4, .stApp h5, .stApp td, .stApp th, .stApp [data-testid="stMarkdownContainer"], .rs-eyebrow, .rs-section,
.rs-card-label, .rs-card-value, .rs-chip, .rs-src, .rs-brand-sub, .rs-title, table.rs-table th, .stTabs [data-baseweb="tab"] { font-family: """ + FONT_AR + """; }
.block-container, [data-testid="stSidebar"] { direction: rtl; text-align: right; }
.js-plotly-plot, .stDataFrame, [data-testid="stDataEditor"], code, pre, .katex, .katex-display, [data-testid="stLatex"] { direction: ltr; unicode-bidi: isolate; }
.rs-card-value, .rs-card-note { unicode-bidi: plaintext; }
/* Arabic reads from the right: every text block starts at the right edge */
.block-container p, .block-container li, .block-container h1, .block-container h2, .block-container h3,
.block-container h4, .block-container h5, .block-container label, .block-container td, .block-container th,
.block-container [data-testid="stMarkdownContainer"], .block-container [data-testid="stCaptionContainer"],
.rs-step, .rs-card, .rs-note, .rs-eyebrow, .rs-title, .rs-sub, .rs-section, [data-testid="stSidebar"] p,
[data-testid="stSidebar"] label { direction: rtl; text-align: right !important; }
.block-container ol, .block-container ul { padding-right: 1.4em; padding-left: 0; }
.stDataFrame, .stDataFrame * { text-align: initial; }
/* Arabic letters must join: no letter-spacing on the uppercase/mono labels in Arabic mode */
.rs-eyebrow, .rs-section, .rs-card-label, .rs-chip, .rs-src, .rs-brand-sub, table.rs-table th,
.stTabs [data-baseweb="tab"], div[data-testid="stMetricLabel"] p { letter-spacing: 0 !important; }
</style>
""")
