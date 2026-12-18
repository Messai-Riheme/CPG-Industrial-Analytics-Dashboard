"""Exploratory and statistical analyses reused by the dashboard and the reports."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from . import config

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def state_share_by_hour(df: pd.DataFrame) -> pd.DataFrame:
    """Share of observed time in each state, by system and hour of day."""
    d = df[df["use_for_kpi"]].assign(hour=lambda x: x["ts"].dt.hour)
    g = d.groupby(["system", "hour"])[["loaded_s", "empty_s", "stopped_s"]].sum()
    tot = g.sum(axis=1).replace(0, np.nan)
    out = g.div(tot, axis=0).mul(100).rename(columns={
        "loaded_s": config.STATE_LOADED, "empty_s": config.STATE_EMPTY, "stopped_s": config.STATE_STOPPED})
    return out.reset_index()


def utilisation_heatmap(df: pd.DataFrame) -> pd.DataFrame:
    """Loaded-time share (%) by weekday x hour (pivot: rows weekday, columns hour)."""
    d = df[df["use_for_kpi"]].assign(wd=lambda x: x["ts"].dt.dayofweek, hour=lambda x: x["ts"].dt.hour)
    g = d.groupby(["wd", "hour"]).agg(l=("loaded_s", "sum"), e=("empty_s", "sum"), s=("stopped_s", "sum"))
    pct = 100 * g["l"] / (g["l"] + g["e"] + g["s"]).replace(0, np.nan)
    piv = pct.unstack("hour").reindex(range(7))
    piv.index = WEEKDAYS
    return piv


def linear_load(df: pd.DataFrame) -> pd.DataFrame:
    """Belt linear load (kg per metre of belt) while loaded: flow[kg/s] / speed[m/s]."""
    d = df[df["use_for_kpi"] & (df["state"] == config.STATE_LOADED)]
    load = (d["flow_tph"] / 3.6) / d["speed_ms"]
    return d[["system", "date", "ts"]].assign(load_kg_m=load)


def daily_speed_and_load(df: pd.DataFrame) -> pd.DataFrame:
    ll = linear_load(df)
    load = ll.groupby(["system", "date"])["load_kg_m"].median()
    d = df[df["use_for_kpi"] & (df["speed_ms"] >= config.RUNNING_MIN_SPEED)]
    speed = d.groupby(["system", "date"])["speed_ms"].median()
    flow = df[df["use_for_kpi"] & (df["state"] == config.STATE_LOADED)].groupby(["system", "date"])["flow_tph"].median()
    return pd.DataFrame({"median_speed_ms": speed, "median_load_kg_m": load, "median_flow_tph": flow}).reset_index()


def speed_regimes(daily_sl: pd.DataFrame, min_change: float = 0.10, min_days: int = 3) -> pd.DataFrame:
    """Detect lasting changes of the running belt speed (set-point changes).

    A regime starts when the daily median speed moves by more than ``min_change``
    from the current regime level and stays there for ``min_days`` days.
    """
    rows = []
    for system, g in daily_sl.dropna(subset=["median_speed_ms"]).groupby("system"):
        g = g.sort_values("date").reset_index(drop=True)
        start, level = 0, g.loc[0:min_days - 1, "median_speed_ms"].median()
        i = 1
        while i < len(g):
            window = g.loc[i:i + min_days - 1, "median_speed_ms"]
            if len(window) == min_days and (abs(window - level) > min_change).all():
                rows.append((system, g.loc[start, "date"], g.loc[i - 1, "date"], level))
                start, level = i, window.median()
                i += min_days
                continue
            i += 1
        rows.append((system, g.loc[start, "date"], g.loc[len(g) - 1, "date"],
                     g.loc[start:, "median_speed_ms"].median()))
    return pd.DataFrame(rows, columns=["system", "from", "to", "speed_ms"])


def spc_xmr(daily: pd.DataFrame, system: str, min_completeness: float = 90.0) -> pd.DataFrame:
    """Individuals (XmR) control chart of daily production for well-covered days.

    Centre line = mean, limits = mean +/- 2.66 x average moving range (Wheeler).
    """
    d = daily[(daily["system"] == system) & daily["has_data"] & (daily["completeness_pct"] >= min_completeness)]
    d = d.sort_values("date")[["date", "production_t"]].copy()
    if len(d) < 5:
        return d.assign(cl=np.nan, ucl=np.nan, lcl=np.nan, signal=False)
    mr = d["production_t"].diff().abs().mean()
    cl = d["production_t"].mean()
    d["cl"], d["ucl"], d["lcl"] = cl, cl + 2.66 * mr, max(cl - 2.66 * mr, 0.0)
    d["signal"] = (d["production_t"] > d["ucl"]) | (d["production_t"] < d["lcl"])
    return d


def system_comparison(daily: pd.DataFrame, a: str = "A", b: str = "B", min_completeness: float = 90.0) -> dict:
    """Daily production of two systems on days both are well covered."""
    d = daily[daily["has_data"] & (daily["completeness_pct"] >= min_completeness)]
    piv = d.pivot_table(index="date", columns="system", values="production_t")
    if a not in piv or b not in piv:
        return {"days": 0}
    p = piv[[a, b]].dropna()
    if len(p) < 5:
        return {"days": len(p)}
    pr = stats.pearsonr(p[a], p[b])
    sr = stats.spearmanr(p[a], p[b])
    return {"days": len(p), "pearson_r": pr.statistic, "pearson_p": pr.pvalue,
            "spearman_rho": sr.statistic, "spearman_p": sr.pvalue,
            "mean_a": p[a].mean(), "mean_b": p[b].mean(), "frame": p.reset_index()}


def simultaneous_running(df: pd.DataFrame, a: str = "A", b: str = "B", freq: str = "5min") -> pd.DataFrame:
    """Cross-tab of loaded/not-loaded states of two systems on a common 5-minute grid."""
    d = df[df["use_for_kpi"] & df["system"].isin([a, b])]
    g = (d.assign(slot=d["ts"].dt.floor(freq), loaded=d["state"] == config.STATE_LOADED)
         .groupby(["slot", "system"])["loaded"].max().unstack("system").dropna())
    if a not in g or b not in g:
        return pd.DataFrame()
    return pd.crosstab(g[a].map({True: f"{a} loaded", False: f"{a} not loaded"}),
                       g[b].map({True: f"{b} loaded", False: f"{b} not loaded"}), normalize="all") * 100


def stop_distribution(episodes: pd.DataFrame) -> pd.DataFrame:
    s = episodes[episodes["is_interruption"]]
    order = [c[2] for c in config.STOP_CLASSES]
    t = s.groupby(["system", "stop_class"]).agg(stops=("duration_s", "size"), hours=("duration_h", "sum")).reset_index()
    t["stop_class"] = pd.Categorical(t["stop_class"], order, ordered=True)
    return t.sort_values(["system", "stop_class"])


def anomaly_summary(df: pd.DataFrame) -> pd.DataFrame:
    cols = {"flag_speed_negative": "Negative speed", "flag_speed_jump": "Speed jump (isolated)",
            "flag_flow_pulse": "Flow pulse (isolated)", "flag_counter_jump": "Counter jump", "flag_flow_surge": "Flow surge (sustained)",
            "flag_duplicate_ts": "Duplicate timestamp", "flag_missing_value": "Missing value",
            "flag_bad_timestamp": "Unparsable timestamp"}
    t = df.groupby("system")[list(cols)].sum().rename(columns=cols)
    return t.reset_index().melt(id_vars="system", var_name="check", value_name="records")


def flow_speed_correlation(df: pd.DataFrame) -> pd.DataFrame:
    """Spearman correlation of flow and speed while loaded, per system & unit profile."""
    d = df[df["use_for_kpi"] & (df["state"] == config.STATE_LOADED)]
    rows = []
    for (s, p), g in d.groupby(["system", "unit_profile"]):
        if len(g) > 30:
            r = stats.spearmanr(g["flow_tph"], g["speed_ms"])
            rows.append({"system": s, "unit_profile": p, "samples": len(g), "spearman_rho": r.statistic})
    return pd.DataFrame(rows)
