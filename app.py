"""CPG Conveyor Analytics – industrial decision-support system (local Streamlit app).

Launch:  python -m streamlit run app.py

The shell renders, on every page: the brand, the navigation, the page header and the
global filter bar. Filters live here (not in the pages) so their state survives
navigation without reloads.
"""
from __future__ import annotations

import streamlit as st

st.set_page_config(page_title="CPG Conveyor Analytics", page_icon="assets/mark.svg", layout="wide",
                   initial_sidebar_state="auto")

from dashboard import theme  # noqa: E402  (registers the Plotly template)
from dashboard.components import filter_bar, page_header  # noqa: E402
from dashboard.data import load_bundle  # noqa: E402

st.markdown(theme.CSS, unsafe_allow_html=True)
st.logo("assets/logo.svg", size="large", icon_image="assets/mark.svg")

V = "dashboard/views/"
# Main navigation: operational monitoring and analysis only
MAIN = {
    "Overview": [
        st.Page(V + "executive.py", title="Executive Dashboard", icon=":material/space_dashboard:", default=True),
    ],
    "Analytics": [
        st.Page(V + "production.py", title="Production Analysis", icon=":material/stacked_line_chart:", url_path="production"),
        st.Page(V + "operations.py", title="Operational Performance", icon=":material/speed:", url_path="operations"),
        st.Page(V + "quality.py", title="Data Quality", icon=":material/fact_check:", url_path="quality"),
        st.Page(V + "explorer.py", title="Data Explorer", icon=":material/table_rows:", url_path="explorer"),
    ],
}
# Reference pages: registered (reachable from the Data Quality page and by URL) but kept out of the sidebar
REFERENCE = [
    st.Page(V + "methodology.py", title="Methodology", icon=":material/menu_book:", url_path="methodology"),
    st.Page(V + "diagnostics.py", title="Data Diagnostics", icon=":material/settings:", url_path="diagnostics"),
]
# eyebrow, description, show the global filters
META = {
    "Executive Dashboard": ("Overview", "Production, utilisation and reliability of the conveyor weighing systems at a glance.", True),
    "Production Analysis": ("Analytics", "Tonnage trends, flow behaviour, mass-balance consistency and statistical control.", True),
    "Operational Performance": ("Analytics", "How the belts were used: operating states, stops, daily rhythm and belt behaviour.", True),
    "Data Quality": ("Analytics", "Coverage, gaps, unit consistency and flagged measurements behind every figure.", True),
    "Data Explorer": ("Analytics", "Minute-level signals and records with operating states and flags, ready to export.", True),
    "Methodology": ("Data Quality · Reference", "How raw logs become indicators, the rules applied, and what the data cannot tell.", True),
    "Data Diagnostics": ("Data Quality · Reference", "Technical status of the processed dataset and the processing pipeline.", False),
}

nav = st.navigation([p for ps in MAIN.values() for p in ps] + REFERENCE, position="hidden")
with st.sidebar:
    for section_name, pages in MAIN.items():
        st.markdown(f'<div class="nav-sec">{section_name}</div>', unsafe_allow_html=True)
        for pg in pages:
            st.page_link(pg, label=pg.title, icon=pg.icon)
# Active entry (the reference pages belong to Data Quality, so that entry stays highlighted while they are open)
active = "quality" if nav.url_path in ("methodology", "diagnostics") else nav.url_path
sel = f'[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"][href="{active}"]'
st.markdown(f"<style>{sel} {{ background: rgba(47,111,237,.16) !important; box-shadow: inset 2px 0 0 #2F6FED; }}"
            f"{sel} p, {sel} span {{ color:#ffffff !important; font-weight:600; }}"
            f'{sel} [data-testid="stIconMaterial"] {{ color:#8fb3ff !important; }}</style>', unsafe_allow_html=True)
st.session_state["_card_n"] = 0  # card counter, reset each run so card keys stay stable
# Keep filter values alive on pages that do not render the filter bar
for _k in ("f_systems", "f_preset", "f_range"):
    if _k in st.session_state:
        st.session_state[_k] = st.session_state[_k]
bundle = load_bundle()
valid = bundle.df.loc[bundle.df["use_for_kpi"], "ts"]
systems = [s for s in ["A", "B", "300A"] if s in set(bundle.df["system"])]

eyebrow, desc, show_filters = META.get(nav.title, ("", "", True))
header = st.container()
f = filter_bar(valid.min().date(), valid.max().date(), systems) if show_filters else None
st.session_state["filters"] = f if f is not None else st.session_state.get("filters")
with header:
    page_header(eyebrow, nav.title, desc, f)

nav.run()
