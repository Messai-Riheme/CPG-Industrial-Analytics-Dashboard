"""Reusable UI building blocks: header, filter bar, KPI cards, chart cards, findings, exports."""
from __future__ import annotations

import io
import math
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from html import escape

import pandas as pd
import streamlit as st

from .theme import FONT, INK_3, PLOTLY_CONFIG, STATE_COLORS, SYSTEM_COLORS

SYSTEM_LABELS = {"A": "System A", "B": "System B", "300A": "System 300A"}
PRESETS = ["Full period", "Q4 2025", "Q1 2026", "Custom"]


@dataclass
class Filters:
    start: date
    end: date
    systems: tuple[str, ...]

    @property
    def key(self):
        return (self.start, self.end, self.systems)

    @property
    def label(self) -> str:
        return f"{self.start:%d %b %Y} – {self.end:%d %b %Y}"


# --------------------------------------------------------------------------- header & filters
def page_header(eyebrow: str, title: str, desc: str, f: Filters | None) -> None:
    rng = ""
    if f is not None:
        systems = ", ".join(f.systems) if f.systems else "no system"
        rng = (f'<div class="range"><span class="dot"></span><b>{f.label}</b>'
               f'<span>·</span><span>{escape(systems)}</span></div>')
    st.markdown(f'<div class="ph"><div><div class="eyebrow">{eyebrow}</div><h1>{title}</h1>'
                f'<div class="desc">{desc}</div></div>{rng}</div>', unsafe_allow_html=True)


def filter_bar(min_d: date, max_d: date, systems: list[str]) -> Filters:
    """Global filters, rendered once by the app shell so their state survives page changes."""
    presets = {"Full period": (min_d, max_d), "Q4 2025": (date(2025, 10, 1), date(2025, 12, 31)),
               "Q1 2026": (date(2026, 1, 1), date(2026, 3, 31))}
    with st.container(border=True, key="card_filters"):
        c1, c2, c3 = st.columns([1.15, 1.35, 1.1], vertical_alignment="bottom")
        with c1:
            kw = {} if "f_systems" in st.session_state else {"default": systems}
            sel = st.pills("Weighing systems", systems, selection_mode="multi", key="f_systems",
                           format_func=lambda s: SYSTEM_LABELS.get(s, s), **kw)
        with c2:
            kw = {} if "f_preset" in st.session_state else {"default": "Full period"}
            preset = st.segmented_control("Period", PRESETS, key="f_preset", **kw) or "Full period"
        with c3:
            if preset == "Custom":
                kw = {} if "f_range" in st.session_state else {"value": (min_d, max_d)}
                rng = st.date_input("Date range", min_value=min_d, max_value=max_d, key="f_range",
                                    format="DD/MM/YYYY", **kw)
                start, end = rng if isinstance(rng, (tuple, list)) and len(rng) == 2 else (min_d, max_d)
            else:
                start, end = presets[preset]
                st.markdown(f'<div class="note" style="padding-bottom:.55rem">Data available '
                            f'{min_d:%d %b %Y} – {max_d:%d %b %Y}</div>', unsafe_allow_html=True)
    start, end = max(start, min_d), min(end, max_d)
    sel = sel or []
    return Filters(start, end, tuple(s for s in systems if s in sel))


# --------------------------------------------------------------------------- formatting
def fmt(v, digits: int = 0, suffix: str = "") -> str:
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return "–"
    return f"{v:,.{digits}f}{suffix}".replace(",", " ")


def sparkline(values, color: str = "#2F6FED", w: int = 92, h: int = 30) -> str:
    vals = [float(v) for v in values if v is not None and not (isinstance(v, float) and math.isnan(v))]
    if len(vals) < 3:
        return ""
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    pts = [(i * (w - 2) / (len(vals) - 1) + 1, h - 2 - (v - lo) / span * (h - 4)) for i, v in enumerate(vals)]
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"1,{h} " + path + f" {w - 1},{h}"
    return (f'<svg class="spark" width="{w}" height="{h}" viewBox="0 0 {w} {h}" aria-hidden="true">'
            f'<polygon points="{area}" fill="{color}" opacity=".08"/>'
            f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="1.6" stroke-linejoin="round"/></svg>')


def delta_chip(curr: float, prev: float, higher_is_good: bool, kind: str = "pct", digits: int = 1) -> str:
    """Comparison chip vs. the previous period. kind='pct' (relative) or 'pp' (percentage points)."""
    if prev is None or curr is None or any(isinstance(x, float) and math.isnan(x) for x in (curr, prev)):
        return ""
    if kind == "pct":
        if prev == 0:
            return ""
        d = 100 * (curr - prev) / abs(prev)
        txt = f"{d:+.{digits}f} %"
    else:
        d = curr - prev
        txt = f"{d:+.{digits}f} pp"
    if abs(d) < 0.05:
        cls, arrow = "neutral", "→"
    else:
        good = (d > 0) == higher_is_good
        cls, arrow = ("good" if good else "warn"), ("↑" if d > 0 else "↓")
    return f'<span class="chip {cls}">{arrow} {txt}</span>'


# --------------------------------------------------------------------------- KPI cards
_DOT = {"good": "#16a34a", "warn": "#f5a524", "crit": "#d92d20"}


def kpi_grid(items: list[dict], compact: bool = False) -> None:
    """items: label, value, unit, note, tone (good/warn/crit, optional), delta (html), spark (html)."""
    cards = []
    for it in items:
        dot = (f'<span class="sdot" style="background:{_DOT[it["tone"]]}"></span>' if it.get("tone") in _DOT else "")
        foot = " ".join(x for x in [it.get("delta", ""), f'<span>{it.get("note", "")}</span>' if it.get("note") else ""] if x)
        cards.append(f'<div class="k">{it.get("spark", "")}<div class="l">{dot}{it["label"]}</div>'
                     f'<div class="v">{it["value"]}<span class="u">{it.get("unit", "")}</span></div>'
                     f'<div class="f">{foot}</div></div>')
    st.markdown(f'<div class="kgrid{" compact" if compact else ""}">{"".join(cards)}</div>', unsafe_allow_html=True)


def kpi_row(items: list[dict]) -> None:
    """Compact KPI strip (kept for the analytics pages)."""
    kpi_grid(items, compact=True)


# --------------------------------------------------------------------------- cards, charts, sections
@contextmanager
def card(title: str | None = None, sub: str | None = None, right: str = ""):
    # The key gives the container a stable "st-key-card_N" class, used by the CSS to style only cards.
    n = st.session_state.get("_card_n", 0) + 1
    st.session_state["_card_n"] = n
    with st.container(border=True, key=f"card_{n}"):
        if title:
            st.markdown(f'<div class="card-h"><span class="t">{title}</span><span class="s">{sub or ""}{right}</span></div>',
                        unsafe_allow_html=True)
        yield


def plot(fig, height: int | None = None, key: str | None = None, framed: bool = True,
         title: str | None = None, sub: str | None = None) -> None:
    """Render a chart. By default inside a card whose header takes the figure's own title."""
    if height:
        fig.update_layout(height=height)
    # Streamlit's frontend fills these from its own theme when the layout (not the template) leaves them unset
    fig.update_layout(paper_bgcolor=fig.layout.paper_bgcolor or "#ffffff", plot_bgcolor=fig.layout.plot_bgcolor or "#ffffff",
                      font=dict(family=fig.layout.font.family or FONT, color=fig.layout.font.color or INK_3,
                                size=fig.layout.font.size or 12))
    if not framed:
        st.plotly_chart(fig, use_container_width=True, config=PLOTLY_CONFIG, key=key, theme=None)
        return
    title = title or (fig.layout.title.text if fig.layout.title and fig.layout.title.text else None)
    fig.update_layout(title=dict(text=""))
    with card(title, sub):
        st.plotly_chart(fig, use_container_width=True, config=PLOTLY_CONFIG, key=key, theme=None)


def reference_links() -> None:
    """Discreet access to the reference pages (methodology, technical diagnostics) from Data Quality."""
    with st.container(key="reflinks"):
        c0, c1, c2 = st.columns([5, 1.25, 1.35], vertical_alignment="center")
        c0.markdown('<div class="note">Reference: how the figures are built and the status of the processed data</div>',
                    unsafe_allow_html=True)
        c1.page_link("dashboard/views/methodology.py", label="Methodology", icon=":material/menu_book:")
        c2.page_link("dashboard/views/diagnostics.py", label="Data diagnostics", icon=":material/settings:")


def back_to_quality() -> None:
    with st.container(key="reflinks_back"):
        st.page_link("dashboard/views/quality.py", label="Back to Data Quality", icon=":material/arrow_back:")


def section(title: str, sub: str | None = None) -> None:
    st.markdown(f'<div class="sec">{title}</div>' + (f'<div class="note" style="margin:-.4rem 0 .6rem">{sub}</div>' if sub else ""),
                unsafe_allow_html=True)


def insight(text: str, tag: str = "Insight", warn: bool = False) -> None:
    st.markdown(_finding_html({"text": text, "tag": tag, "warn": warn}), unsafe_allow_html=True)


def _finding_html(it: dict) -> str:
    return (f'<div class="fx{" warn" if it.get("warn") else ""}"><div class="bar"></div><div>'
            f'<div class="tag">{it["tag"]}</div><div class="tx">{it["text"]}</div></div></div>')


def findings_grid(items: list[dict]) -> None:
    st.markdown(f'<div class="fgrid">{"".join(_finding_html(i) for i in items)}</div>', unsafe_allow_html=True)


def legend_html(mapping: dict[str, str]) -> str:
    return "".join(f'<span class="legend-chip" style="background:{c}"></span>{k}' for k, c in mapping.items())


def state_legend() -> None:
    st.markdown(f'<div class="note">{legend_html(STATE_COLORS)}</div>', unsafe_allow_html=True)


def system_color_map(systems) -> dict:
    return {s: SYSTEM_COLORS[s] for s in systems if s in SYSTEM_COLORS}


def cat_order(f: Filters) -> dict:
    return {"system": list(f.systems)}


def require_selection(f: Filters) -> bool:
    if not f.systems:
        st.info("Select at least one weighing system in the filter bar.")
        return False
    return True


# --------------------------------------------------------------------------- exports
def to_excel(sheets: dict[str, pd.DataFrame]) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for name, frame in sheets.items():
            out = frame.copy()
            for c in out.select_dtypes(include=["datetimetz"]).columns:
                out[c] = out[c].dt.tz_localize(None)
            out.to_excel(xw, sheet_name=name[:31], index=False)
    return buf.getvalue()


def download_buttons(name: str, frame: pd.DataFrame, key: str, excel: bool = True) -> None:
    c1, c2, _ = st.columns([1, 1, 4])
    c1.download_button("Export CSV", frame.to_csv(index=False).encode("utf-8"), f"{name}.csv", "text/csv",
                       key=f"{key}_csv", use_container_width=True, icon=":material/download:")
    if excel:
        c2.download_button("Export Excel", to_excel({name: frame}), f"{name}.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           key=f"{key}_xlsx", use_container_width=True, icon=":material/table_view:")
