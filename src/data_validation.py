"""Validation rules: unit-profile inference, mass balance and data-quality checks."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config


def integrate_flow(ts: pd.Series, flow: pd.Series, max_gap_s: float = config.MAX_ATTRIBUTION_S) -> float:
    """Integral of ``flow`` (per hour) over time, each sample held until the next one.

    Intervals longer than ``max_gap_s`` are truncated: we do not extrapolate a flow
    reading across a logging gap.
    """
    dt_h = ts.diff().shift(-1).dt.total_seconds().clip(upper=max_gap_s).fillna(config.NOMINAL_SAMPLE_S) / 3600
    return float((flow * dt_h).sum())


def infer_unit_profile(df: pd.DataFrame) -> dict:
    """Infer the instrument configuration of one file from its own mass balance.

    ratio = (PC_end - PC_start) / integral(DB raw dt). With consistent units the
    ratio equals the conversion factor between the two channels. The profile whose
    expected ratio is closest on a log scale is selected and the evidence returned.
    """
    d = df.dropna(subset=["ts", "db_raw", "pc_raw"]).sort_values("ts")
    integral = integrate_flow(d["ts"], d["db_raw"])
    delta_pc = float(d["pc_raw"].iloc[-1] - d["pc_raw"].iloc[0]) if len(d) else np.nan
    ratio = delta_pc / integral if integral > 0 else np.nan
    if not np.isfinite(ratio) or ratio <= 0:
        raise ValueError("Cannot infer unit profile: no flow or no counter movement")
    best = min(config.UNIT_PROFILES, key=lambda k: abs(np.log(ratio / config.UNIT_PROFILES[k]["expected_ratio"])))
    steps = d["pc_raw"].diff()
    step = float(steps[steps > 0].min()) if (steps > 0).any() else np.nan
    return {"unit_profile": best, "balance_ratio": ratio, "delta_pc_raw": delta_pc,
            "flow_integral_raw": integral, "pc_step_raw": step}


def file_profiles(records: pd.DataFrame) -> pd.DataFrame:
    """Unit profile and mass-balance evidence for every loaded file."""
    rows = []
    for name, g in records.groupby("source_file", sort=False):
        rows.append({"source_file": name, "system": g["system"].iat[0], **infer_unit_profile(g)})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Quality checks on the raw records
# --------------------------------------------------------------------------- #
def raw_quality_checks(records: pd.DataFrame) -> pd.DataFrame:
    """Per-file counts of structural problems found in the raw records."""
    out = []
    for name, g in records.groupby("source_file", sort=False):
        ts = g["ts"]
        dt = ts.diff().dt.total_seconds()
        rn = g["row_no"].astype("float")
        out.append({
            "source_file": name,
            "system": g["system"].iat[0],
            "rows": len(g),
            "unparsed_timestamps": int(ts.isna().sum()),
            "missing_db": int(g["db_raw"].isna().sum()),
            "missing_vt": int(g["vt_raw"].isna().sum()),
            "missing_pc": int(g["pc_raw"].isna().sum()),
            "duplicate_rows": int(g.duplicated(["ts", "db_raw", "vt_raw", "pc_raw"]).sum()),
            "duplicate_timestamps": int(ts.duplicated().sum()),
            "row_number_breaks": int((rn.diff().dropna() != 1).sum()),
            "non_chronological": int((dt < 0).sum()),
            "median_interval_s": float(dt.median()),
            "gaps_over_5min": int((dt > config.MAX_ATTRIBUTION_S).sum()),
            "gaps_over_1h": int((dt > 3600).sum()),
            "longest_gap_h": float(dt.max() / 3600) if len(dt) > 1 else 0.0,
            "counter_decreases": int((g["pc_raw"].diff() < 0).sum()),
            "negative_speed": int((g["vt_raw"] < 0).sum()),
            "flow_without_speed": int(((g["db_raw"] > 0) & (g["vt_raw"] <= 0)).sum()),
        })
    return pd.DataFrame(out)


def physical_consistency(df: pd.DataFrame) -> dict:
    """Checks that should always hold for a belt scale (flow = load x speed)."""
    return {
        "flow_with_belt_at_rest": int(((df["flow_tph"] > config.LOADED_MIN_FLOW_TPH)
                                       & (df["speed_ms"] < config.RUNNING_MIN_SPEED)).sum()),
        "counter_decreases": int((df["d_pc_t"] < 0).sum()),
        "counter_moves_without_flow": int(((df["d_pc_t"] > 0) & (df["flow_tph"] <= 0)
                                           & (df["flow_tph"].shift() <= 0)).sum()),
    }
