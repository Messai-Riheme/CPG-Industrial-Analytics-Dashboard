"""Central configuration: paths, measurement rules and thresholds.

Every threshold used to classify states or flag anomalies lives here so that the
methodology is explicit, documented and testable. Values were chosen from the
observed distributions (see reports/analytical_report.md, section "Measurement logic").
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"

# --------------------------------------------------------------------------- #
# Source format
# --------------------------------------------------------------------------- #
# The exports have one title line ("Energy Save | Statistiques / Rapports ...")
# followed by this exact header.
EXPECTED_COLUMNS = ["#", "Date", "DB (T/h)", "VT (m/s)", "PC (T)"]
COLUMN_MAP = {"#": "row_no", "Date": "ts", "DB (T/h)": "db_raw", "VT (m/s)": "vt_raw", "PC (T)": "pc_raw"}

# --------------------------------------------------------------------------- #
# Unit profiles
# --------------------------------------------------------------------------- #
# Two instrument configurations exist in the data. The profile of each file is
# inferred from the mass balance  dPC / integral(DB dt)  (see data_validation).
#   * "kg_kgph": totaliser in kg (steps of 10 kg), flow in kg/h  -> ratio ~ 1.0
#   * "t_kgps" : totaliser in t (steps of 1 t), flow labelled "T/h" but
#                numerically consistent with kg/s                -> ratio ~ 3.6
UNIT_PROFILES = {
    "kg_kgph": {"pc_to_t": 1e-3, "db_to_tph": 1e-3, "expected_ratio": 1.0,
                "label": "PC in kg, DB in kg/h (legacy configuration)"},
    "t_kgps": {"pc_to_t": 1.0, "db_to_tph": 3.6, "expected_ratio": 3.6,
               "label": "PC in t, DB numerically in kg/s (x3.6 -> t/h)"},
}

# --------------------------------------------------------------------------- #
# Time attribution
# --------------------------------------------------------------------------- #
NOMINAL_SAMPLE_S = 60          # logger period observed in every file (median dt)
MAX_ATTRIBUTION_S = 300        # a sample represents at most 5 min; beyond = "no data"

# --------------------------------------------------------------------------- #
# Operating-state rules (belt-scale physics: flow = belt load x speed)
# --------------------------------------------------------------------------- #
RUNNING_MIN_SPEED = 0.30       # m/s  - below this the belt is considered at rest
LOADED_MIN_FLOW_TPH = 0.05     # t/h  - below this the belt carries no material
                               #        (raw 0.01 readings are tare / zero drift)

STATE_LOADED = "Running loaded"
STATE_EMPTY = "Running empty"
STATE_STOPPED = "Stopped"
STATE_NODATA = "No data"
STATES = [STATE_LOADED, STATE_EMPTY, STATE_STOPPED, STATE_NODATA]

# Stop classes (duration of a continuous "Stopped" episode)
STOP_CLASSES = [(0, 5 * 60, "Micro (<5 min)"), (5 * 60, 30 * 60, "Short (5-30 min)"),
                (30 * 60, 2 * 3600, "Medium (30 min-2 h)"), (2 * 3600, float("inf"), "Long (>2 h)")]
INTERRUPTION_MIN_S = 120       # a stop shorter than 2 min is not counted as an interruption

# --------------------------------------------------------------------------- #
# Anomaly rules
# --------------------------------------------------------------------------- #
ROLLING_WINDOW = 31            # samples (~30 min) for the rolling median baseline
SPEED_SPIKE_DELTA = 0.50       # m/s  - |VT - rolling median| above this is a spike
FLOW_SPIKE_FACTOR = 3.0        # flow > factor x rolling median of loaded flow ...
FLOW_SPIKE_MIN_TPH = 0.50      # ... and above this absolute floor -> flow spike
