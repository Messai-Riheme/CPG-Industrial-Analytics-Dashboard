"""KPI definitions. Every function works on the cleaned sample table (one row per
record, with ``state``, ``duration_s``, ``d_pc_t`` ...) and/or the episode table.

Formulas (all durations from the capped time attribution, see config):
    production_t          = sum(d_pc_t)                      (totaliser increments)
    flow_mass_t           = sum(flow_tph * duration_h)       (integrated flow)
    mass_balance_ratio    = production_t / flow_mass_t
    operating_h           = loaded_h + empty_h
    covered_h             = loaded_h + empty_h + stopped_h
    utilisation_pct       = loaded_h / covered_h
    empty_running_pct     = empty_h / operating_h
    avg_flow_loaded_tph   = sum(flow * dur | loaded) / loaded_h
    completeness_pct      = covered_h / calendar_h
    interruptions         = stops >= INTERRUPTION_MIN_S that follow a running episode
    mtbi_h                = operating_h / interruptions
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config


def _safe_div(a: float, b: float) -> float:
    return float(a) / float(b) if b else float("nan")


def filter_frame(df: pd.DataFrame, start=None, end=None, systems=None, ts_col: str = "ts") -> pd.DataFrame:
    """Filter by inclusive date range [start, end] (dates) and systems."""
    m = pd.Series(True, index=df.index)
    if systems is not None:
        m &= df["system"].isin(list(systems))
    if start is not None:
        m &= df[ts_col] >= pd.Timestamp(start)
    if end is not None:
        m &= df[ts_col] < pd.Timestamp(end) + pd.Timedelta(days=1)
    return df[m]


def production_kpis(df: pd.DataFrame) -> dict:
    d = df[df["use_for_kpi"]]
    loaded = d["state"] == config.STATE_LOADED
    loaded_h = d["loaded_s"].sum() / 3600
    daily = d.groupby(["system", "date"])["d_pc_t"].sum()
    return {
        "production_t": float(d["d_pc_t"].sum()),
        "production_after_gaps_t": float(d.loc[d["flag_pc_after_gap"], "d_pc_t"].sum()),
        "flow_mass_t": float(d["flow_mass_t"].sum()),
        "mass_balance_ratio": _safe_div(d["d_pc_t"].sum(), d["flow_mass_t"].sum()),
        "avg_flow_loaded_tph": _safe_div(d.loc[loaded, "flow_mass_t"].sum(), loaded_h),
        "max_flow_tph": float(d["flow_tph"].max()) if len(d) else float("nan"),
        "p99_flow_tph": float(d.loc[loaded, "flow_tph"].quantile(0.99)) if loaded.any() else float("nan"),
        "avg_daily_production_t": float(daily.groupby(level="system").mean().sum()) if len(daily) else float("nan"),
        "best_day_t": float(daily.max()) if len(daily) else float("nan"),
    }


def operations_kpis(df: pd.DataFrame, episodes: pd.DataFrame) -> dict:
    d = df[df["use_for_kpi"]]
    loaded_h = d["loaded_s"].sum() / 3600
    empty_h = d["empty_s"].sum() / 3600
    stopped_h = d["stopped_s"].sum() / 3600
    operating_h = loaded_h + empty_h
    covered_h = operating_h + stopped_h
    stops = episodes[episodes["is_interruption"]]
    n_int = int(len(stops))
    return {
        "loaded_h": loaded_h, "empty_h": empty_h, "stopped_h": stopped_h,
        "operating_h": operating_h, "covered_h": covered_h,
        "utilisation_pct": 100 * _safe_div(loaded_h, covered_h),
        "operating_pct": 100 * _safe_div(operating_h, covered_h),
        "empty_running_pct": 100 * _safe_div(empty_h, operating_h),
        "interruptions": n_int,
        "mtbi_h": _safe_div(operating_h, n_int),
        "mean_stop_min": float(stops["duration_s"].mean() / 60) if n_int else float("nan"),
        "median_stop_min": float(stops["duration_s"].median() / 60) if n_int else float("nan"),
        "long_stops": int((stops["duration_s"] >= 2 * 3600).sum()),
    }


def quality_kpis(df: pd.DataFrame, calendar_h: float) -> dict:
    d = df[df["use_for_kpi"]]
    covered_h = (d["loaded_s"].sum() + d["empty_s"].sum() + d["stopped_s"].sum()) / 3600
    n = len(df)
    return {
        "records": int(n),
        "kpi_records": int(len(d)),
        "missing_values": int(df["flag_missing_value"].sum()),
        "bad_timestamps": int(df["flag_bad_timestamp"].sum()),
        "duplicate_timestamps": int(df["flag_duplicate_ts"].sum()),
        "anomalies": int(df["flag_anomaly"].sum()),
        "anomaly_rate_pct": 100 * _safe_div(df["flag_anomaly"].sum(), n),
        "logger_gaps": int(((d["gap_after_s"] > 0) & (d["gap_after_kind"] == "logger gap")).sum()),
        "no_data_h": max(calendar_h - covered_h, 0.0),
        "completeness_pct": 100 * _safe_div(covered_h, calendar_h),
    }


def calendar_hours(start, end, n_systems: int) -> float:
    days = (pd.Timestamp(end) - pd.Timestamp(start)).days + 1
    return float(days * 24 * n_systems)


def summary(df: pd.DataFrame, episodes: pd.DataFrame, start, end, systems) -> dict:
    """All headline KPIs for a filter selection."""
    f = filter_frame(df, start, end, systems)
    e = filter_frame(episodes, start, end, systems, ts_col="start")
    out = {}
    out.update(production_kpis(f))
    out.update(operations_kpis(f, e))
    # Calendar = days in the window on which each system has an export, so that
    # periods for which no file was supplied do not count against completeness.
    days = f[f["use_for_kpi"]].groupby("system")["date"].nunique()
    out.update(quality_kpis(f, float(days.sum() * 24)))
    return out


# --------------------------------------------------------------------------- #
# Time-bucketed tables
# --------------------------------------------------------------------------- #
def daily_table(df: pd.DataFrame, episodes: pd.DataFrame) -> pd.DataFrame:
    """One row per system and calendar day, from first to last day of each system."""
    d = df[df["use_for_kpi"]]
    g = d.groupby(["system", "date"])
    t = g.agg(production_t=("d_pc_t", "sum"), flow_mass_t=("flow_mass_t", "sum"),
              loaded_s=("loaded_s", "sum"), empty_s=("empty_s", "sum"), stopped_s=("stopped_s", "sum"),
              max_flow_tph=("flow_tph", "max"), median_speed_ms=("speed_ms", lambda s: s[s >= config.RUNNING_MIN_SPEED].median()),
              samples=("ts", "size"), anomalies=("flag_anomaly", "sum"))
    t["production_after_gap_t"] = d[d["flag_pc_after_gap"]].groupby(["system", "date"])["d_pc_t"].sum()
    eps = episodes[episodes["is_interruption"]].assign(date=lambda x: x["start"].dt.normalize())
    t["interruptions"] = eps.groupby(["system", "date"]).size()
    t = t.fillna({"production_after_gap_t": 0.0, "interruptions": 0})
    # Complete calendar per system: days without any record appear explicitly
    full = []
    for s, sub in t.groupby(level="system"):
        dates = sub.index.get_level_values("date")
        idx = pd.MultiIndex.from_product([[s], pd.date_range(dates.min(), dates.max(), freq="D")], names=["system", "date"])
        full.append(sub.reindex(idx))
    t = pd.concat(full)
    t["has_data"] = t["samples"].notna()
    for c in ["loaded", "empty", "stopped"]:
        t[f"{c}_h"] = t[f"{c}_s"].fillna(0) / 3600
    t["covered_h"] = t["loaded_h"] + t["empty_h"] + t["stopped_h"]
    t["no_data_h"] = (24 - t["covered_h"]).clip(lower=0)
    t["operating_h"] = t["loaded_h"] + t["empty_h"]
    t["utilisation_pct"] = 100 * t["loaded_h"] / t["covered_h"].replace(0, np.nan)
    t["empty_running_pct"] = 100 * t["empty_h"] / t["operating_h"].replace(0, np.nan)
    t["avg_flow_loaded_tph"] = (t["flow_mass_t"] / t["loaded_h"].replace(0, np.nan))
    t["completeness_pct"] = 100 * t["covered_h"] / 24
    # Days without any export are unknown, not 0 %: blank the ratios
    t.loc[~t["has_data"], ["completeness_pct", "utilisation_pct", "empty_running_pct"]] = np.nan
    t = t.drop(columns=["loaded_s", "empty_s", "stopped_s"]).reset_index()
    return t


def period_table(daily: pd.DataFrame, freq: str) -> pd.DataFrame:
    """Aggregate the daily table to weeks ('W-MON' starts) or months ('MS')."""
    d = daily[daily["has_data"]].copy()
    d["period"] = d["date"].dt.to_period("W-SUN").dt.start_time if freq == "W" else d["date"].dt.to_period("M").dt.start_time
    p = d.groupby(["system", "period"]).agg(
        production_t=("production_t", "sum"), flow_mass_t=("flow_mass_t", "sum"),
        loaded_h=("loaded_h", "sum"), empty_h=("empty_h", "sum"), stopped_h=("stopped_h", "sum"),
        no_data_h=("no_data_h", "sum"), interruptions=("interruptions", "sum"), days=("date", "nunique"),
        max_flow_tph=("max_flow_tph", "max")).reset_index()
    p["operating_h"] = p["loaded_h"] + p["empty_h"]
    covered = p["operating_h"] + p["stopped_h"]
    p["utilisation_pct"] = 100 * p["loaded_h"] / covered.replace(0, np.nan)
    p["empty_running_pct"] = 100 * p["empty_h"] / p["operating_h"].replace(0, np.nan)
    p["avg_flow_loaded_tph"] = p["flow_mass_t"] / p["loaded_h"].replace(0, np.nan)
    p["mass_balance_ratio"] = p["production_t"] / p["flow_mass_t"].replace(0, np.nan)
    p["completeness_pct"] = 100 * covered / (p["days"] * 24)
    p["production_per_day_t"] = p["production_t"] / p["days"]
    return p
