"""Cleaning: unit harmonisation, ordering, duplicate flags, anomaly flags, time attribution.

Principle: no record is ever deleted. Problems are *flagged*; a record is only
excluded from KPI calculations through the explicit ``use_for_kpi`` column. The
measured values stay in ``*_meas`` columns; the working columns ``speed_ms`` and
``flow_tph`` differ from them only where a physically impossible value was corrected.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config

SENSOR_ERROR_FLAGS = ["flag_speed_negative", "flag_counter_jump"]
UNUSUAL_PATTERN_FLAGS = ["flag_speed_jump", "flag_flow_pulse", "flag_flow_surge"]


def harmonise_units(records: pd.DataFrame, profiles: pd.DataFrame) -> pd.DataFrame:
    """Convert every file to common units: production in t, flow in t/h, speed in m/s."""
    prof = profiles.set_index("source_file")["unit_profile"]
    df = records.copy()
    df["unit_profile"] = df["source_file"].map(prof)
    pc_f = df["unit_profile"].map({k: v["pc_to_t"] for k, v in config.UNIT_PROFILES.items()})
    db_f = df["unit_profile"].map({k: v["db_to_tph"] for k, v in config.UNIT_PROFILES.items()})
    df["pc_t"] = df["pc_raw"] * pc_f
    df["flow_tph_meas"] = df["db_raw"] * db_f
    df["speed_ms_meas"] = df["vt_raw"].astype(float)
    return df


def flag_structure(df: pd.DataFrame) -> pd.DataFrame:
    """Sort chronologically per system and flag unusable rows (kept, not removed)."""
    df = df.sort_values(["system", "ts", "source_file", "row_no"], kind="stable").reset_index(drop=True)
    df["flag_bad_timestamp"] = df["ts"].isna()
    df["flag_missing_value"] = df[["db_raw", "vt_raw", "pc_raw"]].isna().any(axis=1)
    valid_ts = ~df["flag_bad_timestamp"]
    df["flag_duplicate_ts"] = False
    df.loc[valid_ts, "flag_duplicate_ts"] = df.loc[valid_ts].duplicated(["system", "ts"], keep="first")
    df["use_for_kpi"] = ~(df["flag_bad_timestamp"] | df["flag_duplicate_ts"] | df["pc_raw"].isna())
    return df


def _per_system(df: pd.DataFrame, func) -> pd.DataFrame:
    """Apply ``func`` to the KPI-eligible rows of each system and write results back."""
    parts = [func(g) for _, g in df[df["use_for_kpi"]].groupby("system", sort=False)]
    res = pd.concat(parts)
    for col in res.columns:
        df[col] = res[col].reindex(df.index)
    return df


def _time_and_counter(g: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=g.index)
    nxt = g["ts"].shift(-1)
    dt_next = (nxt - g["ts"]).dt.total_seconds()
    out["dt_next_s"] = dt_next
    out["duration_s"] = dt_next.clip(upper=config.MAX_ATTRIBUTION_S).fillna(config.NOMINAL_SAMPLE_S)
    out["gap_after_s"] = (dt_next - config.MAX_ATTRIBUTION_S).clip(lower=0).fillna(0)
    same_file = g["source_file"].shift(-1) == g["source_file"]
    out["gap_after_kind"] = np.where(out["gap_after_s"] <= 0, "",
                                     np.where(same_file, "logger gap", "between exports"))
    # Counter segments: a new segment starts when the unit profile changes or the counter goes back
    pc = g["pc_t"]
    new_seg = (g["unit_profile"] != g["unit_profile"].shift()) | (pc.diff() < 0)
    seg = new_seg.cumsum()
    out["counter_segment"] = g["system"] + "-" + seg.astype(str)
    d_pc = pc.groupby(seg).diff().fillna(0.0)
    out["d_pc_t"] = d_pc.round(6)
    dt_prev = g["ts"].diff().dt.total_seconds()
    out["dt_prev_s"] = dt_prev
    out["flag_pc_after_gap"] = (d_pc > 0) & (dt_prev > config.MAX_ATTRIBUTION_S)
    step = g["unit_profile"].map({k: v["pc_to_t"] for k, v in config.UNIT_PROFILES.items()})
    step = step * np.where(g["unit_profile"] == "kg_kgph", 10, 1)  # observed counter resolution
    allowed = step + (dt_prev.fillna(0) / 3600) * 3.0             # 3 t/h ~ 2x the highest plausible flow
    out["flag_counter_jump"] = (d_pc > allowed) & ~out["flag_pc_after_gap"]
    return out


def _anomalies(g: pd.DataFrame) -> pd.DataFrame:
    """Two families of flags.

    * Sensor errors (physically impossible, corrected in the working columns):
      negative belt speed -> 0 m/s.
    * Unusual patterns (physically possible, values KEPT and flagged for review):
      isolated speed jumps, isolated flow pulses and sustained flow surges. The
      exploration showed these are real behaviours (pulsed feeding on 300A,
      unstable speed around start/stop on B), so altering them would bias results.
    """
    out = pd.DataFrame(index=g.index)
    d = config.SPEED_SPIKE_DELTA
    run = config.RUNNING_MIN_SPEED
    v = g["speed_ms_meas"]
    vp, vn = v.shift(1), v.shift(-1)
    out["flag_speed_negative"] = v < 0
    # Isolated jump: one sample far from BOTH neighbours while running. Ramps and
    # set-point changes are monotonic, so they are not flagged.
    up = (v - vp > d) & (v - vn > d)
    down = (vp - v > d) & (vn - v > d)
    out["flag_speed_jump"] = (v > run) & (vp > run) & (vn > run) & (up | down)
    f = g["flow_tph_meas"]
    fp, fn = f.shift(1).fillna(0), f.shift(-1).fillna(0)
    out["flag_flow_pulse"] = ((f > config.FLOW_SPIKE_MIN_TPH)
                              & (f > config.FLOW_SPIKE_FACTOR * pd.concat([fp, fn], axis=1).max(axis=1)))
    loaded_med = f.where(f > config.LOADED_MIN_FLOW_TPH).rolling(config.ROLLING_WINDOW, center=True, min_periods=5).median()
    loaded_med = loaded_med.fillna(f[f > config.LOADED_MIN_FLOW_TPH].median())
    out["flag_flow_surge"] = ((f > config.FLOW_SPIKE_MIN_TPH) & (f > config.FLOW_SPIKE_FACTOR * loaded_med)
                              & ~out["flag_flow_pulse"])
    speed = v.copy()
    speed[out["flag_speed_negative"]] = 0.0
    out["speed_ms"] = speed
    out["flow_tph"] = f.copy()
    return out


def clean(records: pd.DataFrame, profiles: pd.DataFrame) -> pd.DataFrame:
    """Full cleaning step; returns one row per original record with flags."""
    df = harmonise_units(records, profiles)
    df = flag_structure(df)
    df = _per_system(df, _time_and_counter)
    df = _per_system(df, _anomalies)
    for c in SENSOR_ERROR_FLAGS + UNUSUAL_PATTERN_FLAGS + ["flag_pc_after_gap"]:
        df[c] = df[c].eq(True)  # NaN (rows not used for KPIs) -> False
    df["flag_sensor_error"] = df[SENSOR_ERROR_FLAGS].any(axis=1)
    df["flag_unusual"] = df[UNUSUAL_PATTERN_FLAGS].any(axis=1)
    df["flag_anomaly"] = df["flag_sensor_error"] | df["flag_unusual"]
    df["date"] = df["ts"].dt.normalize()
    return df
