"""Design system: colour tokens, Plotly template and global CSS.

Tokens
------
Navigation surface  navy    #0B1424 -> #0E1A2F
Workspace           neutral #F5F7FA, cards #FFFFFF, hairlines #E6E9EF
Accent              blue    #2F6FED (interactive / active state only)
Status              green (good) and amber (attention); never decorative
Data series         validated categorical slots (A blue, B orange, 300A aqua)
"""
from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio
import streamlit.elements.plotly_chart  # noqa: E402,F401  (sets its own default template on import; ours must come after)

from src import config

# --- data colours (validated categorical order; first three pass all-pairs CVD checks)
SYSTEM_COLORS = {"A": "#257de0", "B": "#f47230", "300A": "#00b894"}
STATE_COLORS = {
    config.STATE_LOADED: "#16a34a",
    config.STATE_EMPTY: "#f5a524",
    config.STATE_STOPPED: "#98a2b3",
    config.STATE_NODATA: "#e4e7ec",
}
# --- UI tokens
ACCENT = "#2F6FED"
GOOD = "#12805c"
WARN = "#b54708"
CRITICAL = "#d92d20"
INK = "#101828"
INK_2 = "#475467"
INK_3 = "#667085"
GRID = "#eef1f6"
LINE = "#e6e9ef"
SURFACE = "#ffffff"
SEQ_BLUE = ["#f2f6fe", "#d6e4fd", "#adc8fa", "#7fa8f5", "#5088ef", "#2f6fed", "#1f53c4", "#173e94"]

FONT = "Inter, 'Segoe UI', system-ui, -apple-system, sans-serif"

_template = go.layout.Template()
_template.layout = go.Layout(
    font=dict(family=FONT, size=12, color=INK_3),
    title=dict(text="", font=dict(size=13, color=INK, family=FONT), x=0, xanchor="left", y=0.98),
    paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
    colorway=list(SYSTEM_COLORS.values()),
    xaxis=dict(showgrid=False, showline=True, linecolor=LINE, ticks="outside", ticklen=4, tickcolor=LINE,
               zeroline=False, title=dict(font=dict(size=11, color=INK_3)), automargin=True),
    yaxis=dict(gridcolor=GRID, gridwidth=1, zeroline=False, showline=False, ticks="",
               title=dict(font=dict(size=11, color=INK_3), standoff=8), automargin=True),
    legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0, title_text="",
                font=dict(size=12, color=INK_2), itemsizing="constant", bgcolor="rgba(0,0,0,0)"),
    hoverlabel=dict(bgcolor="#101828", bordercolor="#101828", font=dict(color="#ffffff", size=12, family=FONT)),
    margin=dict(l=4, r=8, t=28, b=4),
    bargap=0.28, bargroupgap=0.08,
    hovermode="closest",
)
pio.templates["cpg"] = _template
pio.templates.default = "plotly_white+cpg"

PLOTLY_CONFIG = {"displaylogo": False, "responsive": True,
                 "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d", "toggleSpikelines"]}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
:root{
  --ink:#101828; --ink2:#475467; --ink3:#667085; --line:#e6e9ef; --line2:#eef1f6; --bg:#f5f7fa;
  --accent:#2F6FED; --accent-soft:#eef4ff; --good:#12805c; --good-soft:#ecfdf3; --warn:#b54708; --warn-soft:#fffaeb;
  --navy:#0b1424; --navy2:#0e1a2f; --radius:12px;
  --shadow:0 1px 2px rgba(16,24,40,.04), 0 1px 3px rgba(16,24,40,.06);
}
html, body, .stApp { font-family: Inter, 'Segoe UI', system-ui, -apple-system, sans-serif; }
.stApp { background: var(--bg); color: var(--ink); }
[data-testid="stStatusWidget"] { visibility:hidden; }
header[data-testid="stHeader"] { background: transparent; height: 2.6rem; }
.block-container { padding: 2.2rem 2.4rem 4rem; max-width: 1480px; }
h1,h2,h3,h4 { color: var(--ink); letter-spacing:-.015em; font-family: inherit; }

/* ---------------- sidebar ---------------- */
[data-testid="stSidebar"] { background: linear-gradient(180deg, var(--navy) 0%, var(--navy2) 100%);
  border-right: 1px solid rgba(255,255,255,.04); }
[data-testid="stSidebarHeader"] { padding: 1.3rem 1.2rem .5rem; }
[data-testid="stSidebarHeader"] img { height: 2.3rem !important; max-width: none; }
[data-testid="stSidebarNav"] { padding-top: .3rem; }
[data-testid="stNavSectionHeader"] { color:#6b7a95 !important; font-size:.68rem !important; font-weight:600 !important;
  text-transform:uppercase; letter-spacing:.09em; margin: 1.1rem 0 .35rem .35rem !important; }
[data-testid="stNavSectionHeader"] * { color:#6b7a95 !important; }
[data-testid="stSidebarNav"] a { border-radius:8px; margin: 1px .5rem; padding: .5rem .7rem; transition: background .15s ease; }
[data-testid="stSidebarNav"] a span { color:#c3cddd !important; font-size:.9rem; font-weight:500; }
[data-testid="stSidebarNav"] a [data-testid="stIconMaterial"] { color:#7f8ea9 !important; font-size:1.15rem; }
[data-testid="stSidebarNav"] a:hover { background: rgba(255,255,255,.05); }
[data-testid="stSidebarNav"] a:hover span { color:#ffffff !important; }
[data-testid="stSidebarNav"] a[aria-current="page"] { background: rgba(47,111,237,.16); box-shadow: inset 2px 0 0 var(--accent); }
[data-testid="stSidebarNav"] a[aria-current="page"] span { color:#ffffff !important; font-weight:600; }
[data-testid="stSidebarNav"] a[aria-current="page"] [data-testid="stIconMaterial"] { color:#8fb3ff !important; }
/* reference links on Data Quality */
[class*="st-key-reflinks"] [data-testid="stPageLink-NavLink"] { padding:.3rem .6rem; border:1px solid var(--line); border-radius:8px; background:#fff; }
[class*="st-key-reflinks"] [data-testid="stPageLink-NavLink"] p { font-size:.82rem; color: var(--ink2); font-weight:500; }
[class*="st-key-reflinks"] [data-testid="stPageLink-NavLink"]:hover { border-color: var(--accent); }
[class*="st-key-reflinks"] [data-testid="stPageLink-NavLink"] [data-testid="stIconMaterial"] { color: var(--ink3); font-size:1rem; }
.st-key-reflinks_back { width: fit-content; margin-bottom: .4rem; }
/* custom page links (main navigation drawn with st.page_link) */
.nav-sec { color:#6b7a95; font-size:.68rem; font-weight:600; text-transform:uppercase; letter-spacing:.09em; margin: 1.5rem 0 0 .75rem; padding-bottom: 1rem; }
[data-testid="stSidebarUserContent"] { padding-top: .2rem; }
[data-testid="stSidebar"] [data-testid="stPageLink"] { margin: 0; }
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: .2rem; }
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] { border-radius:8px; padding: .6rem .75rem; background: transparent; transition: background .15s ease; }
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] span,
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] p { color:#c3cddd !important; font-size:.9rem; font-weight:500; }
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] [data-testid="stIconMaterial"] { color:#7f8ea9 !important; font-size:1.15rem; }
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"]:hover { background: rgba(255,255,255,.05); }
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"]:hover p,
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"]:hover span { color:#ffffff !important; }
[data-testid="stSidebarCollapseButton"] *, [data-testid="stSidebarCollapsedControl"] * { color:#c3cddd !important; }
[data-testid="stSidebarCollapsedControl"] { background:#0b1424; border-radius: 8px; }

/* ---------------- page header ---------------- */
.ph { display:flex; justify-content:space-between; align-items:flex-start; gap:1rem; flex-wrap:wrap; margin-bottom: 1.1rem; }
.ph .eyebrow { font-size:.72rem; font-weight:600; color: var(--accent); text-transform:uppercase; letter-spacing:.09em; margin-bottom:.3rem; }
.ph h1 { font-size:1.75rem; font-weight:700; margin:0; padding:0; line-height:1.2; }
.ph .desc { color: var(--ink2); font-size:.95rem; margin-top:.35rem; max-width: 760px; }
.ph .range { display:inline-flex; align-items:center; gap:.5rem; background:#fff; border:1px solid var(--line);
  border-radius:999px; padding:.4rem .9rem; font-size:.8rem; color: var(--ink2); box-shadow: var(--shadow); white-space:nowrap; }
.ph .range b { color: var(--ink); font-weight:600; }
.ph .dot { width:7px; height:7px; border-radius:50%; background: var(--good); display:inline-block; }

/* ---------------- cards (bordered containers) ---------------- */
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div[class*="st-key-card_"]) { background:#fff; border:1px solid var(--line) !important;
  border-radius: var(--radius) !important; box-shadow: var(--shadow); }
.card-h { display:flex; justify-content:space-between; align-items:baseline; gap:.6rem; flex-wrap:wrap; }
.card-h .t { font-size:.98rem; font-weight:600; color: var(--ink); }
.card-h .s { font-size:.8rem; color: var(--ink3); }
.step { background:#fff; border:1px solid var(--line); border-radius: var(--radius); padding:.9rem 1rem; height:100%; box-shadow: var(--shadow); }
.step h4 { font-size:.9rem; font-weight:600; color: var(--ink); margin:0 0 .35rem; padding:0; }
.step h4 span { color: var(--accent); font-variant-numeric: tabular-nums; }
.step p { font-size:.8rem; color: var(--ink2); margin:0; line-height:1.45; }
.sec { font-size:.72rem; font-weight:600; color: var(--ink3); text-transform:uppercase; letter-spacing:.09em; margin: 1.5rem 0 .65rem; }

/* ---------------- KPI cards ---------------- */
.kgrid { display:grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 14px; margin-bottom: 14px; }
.kgrid.compact { grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); }
.k { background:#fff; border:1px solid var(--line); border-radius: var(--radius); padding: 1rem 1.1rem .95rem; box-shadow: var(--shadow);
     position:relative; overflow:hidden; transition: box-shadow .2s ease; min-height: 128px; }
.k:hover { box-shadow: 0 6px 16px rgba(16,24,40,.08); }
.k .l { font-size:.8rem; font-weight:500; color: var(--ink2); display:flex; align-items:center; gap:.45rem; }
.k .v { font-size:1.85rem; font-weight:700; color: var(--ink); margin-top:.4rem; line-height:1.1; font-variant-numeric: tabular-nums; letter-spacing:-.02em; }
.k .u { font-size:.92rem; font-weight:500; color: var(--ink3); margin-left:.25rem; letter-spacing:0; }
.k .f { display:flex; align-items:center; gap:.45rem; margin-top:.65rem; font-size:.76rem; color: var(--ink3); flex-wrap:wrap; }
.k .spark { position:absolute; right:1rem; top:1rem; }
.kgrid.compact .k { min-height: 100px; padding:.85rem 1rem; }
.kgrid.compact .k .v { font-size:1.4rem; }
.chip { display:inline-flex; align-items:center; gap:.2rem; font-weight:600; font-size:.72rem; padding:.12rem .45rem; border-radius:999px; }
.chip.good { color: var(--good); background: var(--good-soft); }
.chip.warn { color: var(--warn); background: var(--warn-soft); }
.chip.neutral { color: var(--ink2); background: #f2f4f7; }
.sdot { width:8px; height:8px; border-radius:50%; display:inline-block; }

/* ---------------- findings ---------------- */
.fgrid { display:grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 12px; }
.fx { background:#fff; border:1px solid var(--line); border-radius: var(--radius); padding:.9rem 1rem; box-shadow: var(--shadow); display:flex; gap:.8rem; }
.fx .bar { width:3px; border-radius:3px; background: var(--accent); flex: 0 0 3px; }
.fx.warn .bar { background: #f5a524; }
.fx .tag { font-size:.68rem; font-weight:600; letter-spacing:.08em; text-transform:uppercase; color: var(--ink3); margin-bottom:.25rem; }
.fx .tx { font-size:.88rem; color: var(--ink); line-height:1.5; }

/* ---------------- widgets ---------------- */
.stTabs [data-baseweb="tab-list"] { gap: 1.6rem; border-bottom: 1px solid var(--line); }
.stTabs [data-baseweb="tab"] { height: 2.6rem; padding: 0; background: transparent; }
.stTabs [data-baseweb="tab"] p { font-size:.9rem; font-weight:500; color: var(--ink3); }
.stTabs [aria-selected="true"] p { color: var(--ink); font-weight:600; }
.stTabs [data-baseweb="tab-highlight"] { background: var(--accent); height: 2px; }
.stTabs [data-baseweb="tab-border"] { display:none; }
[data-testid="stDataFrame"] { border:1px solid var(--line); border-radius: 10px; overflow:hidden; }
.stDownloadButton button, .stButton button { border-radius: 8px; font-weight:500; font-size:.85rem; }
[data-testid="stWidgetLabel"] p { font-size:.78rem; font-weight:600; color: var(--ink3); text-transform: uppercase; letter-spacing:.06em; }
.note { font-size:.8rem; color: var(--ink3); }
.legend-chip { display:inline-block; width:9px; height:9px; border-radius:2px; margin: 0 .35rem 0 .7rem; vertical-align: middle; }

/* ---------------- responsive ---------------- */
@media (max-width: 1100px) { .block-container { padding: 1.8rem 1.4rem 3rem; } }
@media (max-width: 768px) {
  .block-container { padding: 3.6rem .8rem 3rem; }
  .ph h1 { font-size:1.35rem; }
  .ph .range { white-space: normal; }
  .k .v { font-size:1.5rem; }
  .k .spark { display:none; }
  .fgrid { grid-template-columns: 1fr; }
  .stTabs [data-baseweb="tab-list"] { gap: .9rem; overflow-x:auto; }
}
</style>
"""
