"""Data access layer for the app: loads processed datasets once and serves
filtered, cached aggregates keyed only by the filter values."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import streamlit as st

from src import analysis, config, kpi_calculation, operations, pipeline


@dataclass
class Bundle:
    df: pd.DataFrame
    episodes: pd.DataFrame
    daily: pd.DataFrame
    inventory: pd.DataFrame
    profiles: pd.DataFrame
    raw_checks: pd.DataFrame
    generated_at: str


def _processed_ready() -> bool:
    return all((config.PROCESSED_DIR / n).exists() for n in pipeline.OUTPUTS.values())


@st.cache_resource(show_spinner="Loading processed industrial data...")
def load_bundle() -> Bundle:
    if not _processed_ready():
        pipeline.run()
    p = config.PROCESSED_DIR
    meta = p / "run_metadata.json"
    gen = pd.read_json(meta, typ="series").get("generated_at", "") if meta.exists() else ""
    return Bundle(
        df=pd.read_parquet(p / pipeline.OUTPUTS["measurements"]),
        episodes=pd.read_parquet(p / pipeline.OUTPUTS["episodes"]),
        daily=pd.read_parquet(p / pipeline.OUTPUTS["daily"]),
        inventory=pd.read_csv(p / pipeline.OUTPUTS["inventory"], parse_dates=["first_ts", "last_ts"]),
        profiles=pd.read_csv(p / pipeline.OUTPUTS["profiles"]),
        raw_checks=pd.read_csv(p / pipeline.OUTPUTS["raw_checks"]),
        generated_at=str(gen),
    )


def filtered(start, end, systems: tuple[str, ...]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Sample rows, episodes and daily rows for the filter selection (views, no copy)."""
    b = load_bundle()
    df = kpi_calculation.filter_frame(b.df, start, end, systems)
    ep = kpi_calculation.filter_frame(b.episodes, start, end, systems, ts_col="start")
    da = kpi_calculation.filter_frame(b.daily, start, end, systems, ts_col="date")
    return df, ep, da


@st.cache_data(show_spinner=False)
def summary(start, end, systems: tuple[str, ...]) -> dict:
    b = load_bundle()
    return kpi_calculation.summary(b.df, b.episodes, start, end, systems)


@st.cache_data(show_spinner=False)
def summary_by_system(start, end, systems: tuple[str, ...]) -> pd.DataFrame:
    b = load_bundle()
    rows = []
    for s in systems:
        k = kpi_calculation.summary(b.df, b.episodes, start, end, [s])
        if k["kpi_records"]:
            rows.append({"system": s, **k})
    return pd.DataFrame(rows)


@st.cache_data(show_spinner=False)
def periods(start, end, systems: tuple[str, ...], freq: str) -> pd.DataFrame:
    _, _, da = filtered(start, end, systems)
    if freq == "D":
        return da[da["has_data"]].rename(columns={"date": "period"}).assign(
            mass_balance_ratio=lambda x: x["production_t"] / x["flow_mass_t"].replace(0, float("nan")))
    return kpi_calculation.period_table(da, freq)


@st.cache_data(show_spinner=False)
def hourly_states(start, end, systems: tuple[str, ...]) -> pd.DataFrame:
    df, _, _ = filtered(start, end, systems)
    return analysis.state_share_by_hour(df)


@st.cache_data(show_spinner=False)
def heatmap(start, end, systems: tuple[str, ...]) -> pd.DataFrame:
    df, _, _ = filtered(start, end, systems)
    return analysis.utilisation_heatmap(df)


@st.cache_data(show_spinner=False)
def speed_load(start, end, systems: tuple[str, ...]) -> pd.DataFrame:
    df, _, da = filtered(start, end, systems)
    sl = analysis.daily_speed_and_load(df)
    # Re-index on the full calendar so that lines break on days without data
    return da[["system", "date"]].merge(sl, on=["system", "date"], how="left")


@st.cache_data(show_spinner=False)
def threshold_sensitivity(start, end, systems: tuple[str, ...]) -> pd.DataFrame:
    """How the loaded / empty split reacts to the 'loaded' flow threshold."""
    df, _, _ = filtered(start, end, systems)
    d = df[df["use_for_kpi"]]
    rows = []
    for thr in [0.01, 0.03, 0.05, 0.10, 0.15]:
        st_ = operations.classify_states(d, min_flow=thr)
        dur = d["duration_s"]
        lo = dur[st_ == config.STATE_LOADED].sum() / 3600
        em = dur[st_ == config.STATE_EMPTY].sum() / 3600
        sp = dur[st_ == config.STATE_STOPPED].sum() / 3600
        mass_loaded = (d["flow_mass_t"][st_ == config.STATE_LOADED].sum() / d["flow_mass_t"].sum() * 100
                       if d["flow_mass_t"].sum() else float("nan"))
        rows.append({"threshold_tph": thr, "loaded_h": lo, "empty_h": em, "stopped_h": sp,
                     "utilisation_pct": 100 * lo / (lo + em + sp) if (lo + em + sp) else float("nan"),
                     "empty_running_pct": 100 * em / (lo + em) if (lo + em) else float("nan"),
                     "flow_mass_captured_pct": mass_loaded})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- comparisons & sparklines
def previous_window(start, end, min_d, min_days: int = 7):
    """Window of equal length immediately before [start, end]; None if the data does not cover it."""
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    length = (end - start).days + 1
    p_end = start - pd.Timedelta(days=1)
    p_start = max(p_end - pd.Timedelta(days=length - 1), pd.Timestamp(min_d))
    if (p_end - p_start).days + 1 < min_days:
        return None
    return p_start.date(), p_end.date()


@st.cache_data(show_spinner=False)
def daily_series(start, end, systems: tuple[str, ...]) -> pd.DataFrame:
    """Per-day totals across the selected systems (for sparklines and the overview trend)."""
    _, _, da = filtered(start, end, systems)
    d = da[da["has_data"]].groupby("date").agg(
        production_t=("production_t", "sum"), loaded_h=("loaded_h", "sum"), empty_h=("empty_h", "sum"),
        covered_h=("covered_h", "sum"), interruptions=("interruptions", "sum"), systems=("system", "nunique"))
    d["utilisation_pct"] = 100 * d["loaded_h"] / d["covered_h"].replace(0, float("nan"))
    d["empty_running_pct"] = 100 * d["empty_h"] / (d["loaded_h"] + d["empty_h"]).replace(0, float("nan"))
    return d.reset_index()


@st.cache_data(show_spinner=False)
def system_days(start, end, systems: tuple[str, ...]) -> int:
    """Number of (system, day) pairs with data – the denominator for per-day rates."""
    _, _, da = filtered(start, end, systems)
    return int(da["has_data"].sum())
