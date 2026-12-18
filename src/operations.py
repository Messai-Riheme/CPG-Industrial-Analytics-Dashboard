"""Operating-state identification and episode (stop/run) segmentation.

A belt scale measures flow = linear load x belt speed, so the pair (speed, flow)
identifies three physical states:

* Running loaded : speed >= RUNNING_MIN_SPEED and flow >= LOADED_MIN_FLOW_TPH
* Running empty  : speed >= RUNNING_MIN_SPEED and flow <  LOADED_MIN_FLOW_TPH
* Stopped        : speed <  RUNNING_MIN_SPEED (belt at rest)

Time not covered by any sample (logging gaps, periods without an export) is
"No data" - it is never assumed to be running or stopped.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config


def classify_states(df: pd.DataFrame,
                    min_speed: float = config.RUNNING_MIN_SPEED,
                    min_flow: float = config.LOADED_MIN_FLOW_TPH) -> pd.Series:
    """Operating state of every sample (NaN-safe; non-KPI rows get 'No data')."""
    running = df["speed_ms"] >= min_speed
    loaded = df["flow_tph"] >= min_flow
    state = np.select([running & loaded, running & ~loaded, ~running],
                      [config.STATE_LOADED, config.STATE_EMPTY, config.STATE_STOPPED],
                      default=config.STATE_NODATA)
    state = pd.Series(state, index=df.index)
    state[df["speed_ms"].isna() | ~df["use_for_kpi"]] = config.STATE_NODATA
    return state


def add_states(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["state"] = classify_states(df)
    for s, col in [(config.STATE_LOADED, "loaded_s"), (config.STATE_EMPTY, "empty_s"),
                   (config.STATE_STOPPED, "stopped_s")]:
        df[col] = np.where(df["state"] == s, df["duration_s"], 0.0)
    df["flow_mass_t"] = df["flow_tph"].fillna(0) * df["duration_s"].fillna(0) / 3600
    return df


def stop_class(seconds: float) -> str:
    for lo, hi, label in config.STOP_CLASSES:
        if lo <= seconds < hi:
            return label
    return config.STOP_CLASSES[-1][2]


def build_episodes(df: pd.DataFrame) -> pd.DataFrame:
    """Collapse consecutive samples with the same state into episodes.

    An episode is broken by any gap longer than MAX_ATTRIBUTION_S; the gap itself
    becomes a 'No data' episode so that no duration is silently attributed.
    """
    d = df[df["use_for_kpi"]].sort_values(["system", "ts"])
    eps = []
    for system, g in d.groupby("system", sort=False):
        broke = g["gap_after_s"].shift().fillna(0) > 0
        key = ((g["state"] != g["state"].shift()) | broke).cumsum()
        agg = g.groupby(key).agg(
            state=("state", "first"), start=("ts", "first"), last_ts=("ts", "last"),
            duration_s=("duration_s", "sum"), samples=("ts", "size"),
            production_t=("d_pc_t", "sum"), flow_mass_t=("flow_mass_t", "sum"),
            mean_flow_tph=("flow_tph", "mean"), mean_speed_ms=("speed_ms", "mean"),
            gap_after_s=("gap_after_s", "last"), gap_after_kind=("gap_after_kind", "last"))
        agg["end"] = agg["start"] + pd.to_timedelta(agg["duration_s"], unit="s")
        agg["system"] = system
        gaps = agg[agg["gap_after_s"] > 0]
        nod = pd.DataFrame({
            "system": system, "state": config.STATE_NODATA, "start": gaps["end"].values,
            "end": (gaps["end"] + pd.to_timedelta(gaps["gap_after_s"], unit="s")).values,
            "duration_s": gaps["gap_after_s"].values, "samples": 0, "production_t": 0.0,
            "flow_mass_t": 0.0, "mean_flow_tph": np.nan, "mean_speed_ms": np.nan,
            "gap_after_kind": gaps["gap_after_kind"].values})
        eps.append(pd.concat([agg.drop(columns=["last_ts", "gap_after_s"]), nod]))
    ep = pd.concat(eps, ignore_index=True).sort_values(["system", "start"]).reset_index(drop=True)
    ep["gap_kind"] = np.where(ep["state"] == config.STATE_NODATA, ep["gap_after_kind"], "")
    ep = ep.drop(columns=["gap_after_kind"])
    prev_state = ep.groupby("system")["state"].shift()
    next_state = ep.groupby("system")["state"].shift(-1)
    running = {config.STATE_LOADED, config.STATE_EMPTY}
    ep["is_interruption"] = ((ep["state"] == config.STATE_STOPPED) & prev_state.isin(running)
                             & (ep["duration_s"] >= config.INTERRUPTION_MIN_S))
    # A stop touching a data gap has an unknown true length: mark it censored
    ep["censored"] = (ep["state"] == config.STATE_STOPPED) & (
        (prev_state == config.STATE_NODATA) | (next_state == config.STATE_NODATA))
    ep["stop_class"] = np.where(ep["state"] == config.STATE_STOPPED, ep["duration_s"].map(stop_class), "")
    ep["duration_h"] = ep["duration_s"] / 3600
    return ep
