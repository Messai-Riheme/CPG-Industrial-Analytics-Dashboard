"""Tests for loading, unit inference, cleaning, state classification and KPIs."""
import math
import shutil

import numpy as np
import pandas as pd
import pytest

from src import analysis, config, data_cleaning, data_loading, data_validation, kpi_calculation, operations, pipeline
from tests.conftest import write_export


# --------------------------------------------------------------------------- loading
@pytest.mark.parametrize("name,expected", [
    ("Energy Save   Statistiques  Rapports -  Historique (BRut B 02 2026(Sheet1).csv", ("B", "raw", 2, 2026)),
    ("Energy Save   Statistiques  Rapports -  Historique brut A 10 2025(Sheet1).csv", ("A", "raw", 10, 2025)),
    ("Energy Save   Statistiques  Rapports -  Historique brut B 2025(Sheet1).csv", ("B", "raw", None, 2025)),
    ("Energy Save   Statistiques  Rapports -  Historique filtré 300A 12 2025(Sheet1).csv", ("300A", "filtered", 12, 2025)),
])
def test_parse_file_name(name, expected):
    m = data_loading.parse_file_name(name)
    assert (m["system"], m["export_type"], m["name_month"], m["name_year"]) == expected


def test_unrecognised_file_name_raises():
    with pytest.raises(data_loading.SourceFormatError):
        data_loading.parse_file_name("random.csv")


def test_bad_header_raises(tmp_path):
    p = tmp_path / "Historique brut A 01 2026(Sheet1).csv"
    p.write_text("title\n#,Date,Flow\n1,2026-01-01 00:00:00,1\n")
    src = data_loading.discover_files(tmp_path)[0]
    with pytest.raises(data_loading.SourceFormatError):
        data_loading.load_file(src)


def test_duplicate_files_loaded_once(synthetic_raw):
    f = next(synthetic_raw.iterdir())
    shutil.copy(f, synthetic_raw / f.name.replace("(Sheet1)", "(Sheet1) (1)"))
    records, inv = data_loading.load_all(synthetic_raw)
    assert len(records) == 180
    assert inv["duplicate_of"].notna().sum() == 1


def test_decimal_comma_is_parsed(tmp_path):
    p = tmp_path / "Historique brut A 01 2026(Sheet1).csv"
    p.write_text('t\n#,Date,DB (T/h),VT (m/s),PC (T)\n1,2026-01-01 00:00:00,"0,5","1,4",10\n', encoding="utf-8")
    df = data_loading.load_file(data_loading.discover_files(tmp_path)[0])
    assert df["db_raw"].iat[0] == 0.5 and df["vt_raw"].iat[0] == 1.4


# --------------------------------------------------------------------------- units
def test_unit_profile_t_kgps(synthetic_raw):
    records, _ = data_loading.load_all(synthetic_raw)
    prof = data_validation.infer_unit_profile(records)
    assert prof["unit_profile"] == "t_kgps"
    assert prof["delta_pc_raw"] == 12
    assert prof["balance_ratio"] == pytest.approx(3.6, rel=0.02)


def test_unit_profile_selection_uses_ratio():
    ts = pd.Series(pd.date_range("2025-01-01", periods=61, freq="min"))
    # 60 min at raw flow 1.0 -> integral 1.0 ; counter +3.6 -> ratio 3.6 -> t_kgps
    df = pd.DataFrame({"ts": ts, "db_raw": 1.0, "pc_raw": np.linspace(0, 3.6, 61)})
    assert data_validation.infer_unit_profile(df)["unit_profile"] == "t_kgps"
    df["pc_raw"] = np.linspace(0, 1.0, 61)
    assert data_validation.infer_unit_profile(df)["unit_profile"] == "kg_kgph"


def test_integrate_flow_caps_gaps():
    ts = pd.Series(pd.to_datetime(["2025-01-01 00:00", "2025-01-01 00:01", "2025-01-01 05:00"]))
    flow = pd.Series([60.0, 60.0, 60.0])
    # 1 min + 5 min (cap) + 1 min nominal for last sample = 7 min at 60/h = 7
    assert data_validation.integrate_flow(ts, flow) == pytest.approx(7.0)


# --------------------------------------------------------------------------- end to end on synthetic data
@pytest.fixture
def processed(synthetic_raw, tmp_path):
    return pipeline.run(raw_dir=synthetic_raw, out_dir=tmp_path / "out", write=False)


def test_no_record_lost(processed):
    assert len(processed["measurements"]) == 180


def test_states_are_classified(processed):
    df = processed["measurements"]
    counts = df["state"].value_counts()
    assert counts[config.STATE_LOADED] == 120
    assert counts[config.STATE_EMPTY] == 30
    assert counts[config.STATE_STOPPED] == 30


def test_production_kpis(processed):
    df = processed["measurements"]
    k = kpi_calculation.production_kpis(df)
    assert k["production_t"] == pytest.approx(12.0)
    # raw 5/3 kg/s x 3.6 = 6 t/h; integrated over 2 h loaded = 12 t = counter -> ratio 1
    assert k["avg_flow_loaded_tph"] == pytest.approx(6.0)
    assert k["max_flow_tph"] == pytest.approx(6.0)
    assert k["flow_mass_t"] == pytest.approx(12.0, rel=0.01)
    assert k["mass_balance_ratio"] == pytest.approx(1.0, rel=0.01)


def test_operations_kpis(processed):
    df, ep = processed["measurements"], processed["episodes"]
    k = kpi_calculation.operations_kpis(df, ep)
    assert k["loaded_h"] == pytest.approx(2.0)
    assert k["empty_h"] == pytest.approx(0.5)
    assert k["stopped_h"] == pytest.approx(0.5)
    assert k["operating_h"] == pytest.approx(2.5)
    assert k["utilisation_pct"] == pytest.approx(100 * 2 / 3)
    assert k["empty_running_pct"] == pytest.approx(20.0)
    assert k["interruptions"] == 1
    assert k["mean_stop_min"] == pytest.approx(30.0)
    assert k["mtbi_h"] == pytest.approx(2.5)


def test_quality_kpis(processed):
    df = processed["measurements"]
    q = kpi_calculation.quality_kpis(df, calendar_h=24.0)
    assert q["missing_values"] == 0 and q["duplicate_timestamps"] == 0
    assert q["completeness_pct"] == pytest.approx(100 * 3 / 24)


def test_daily_table_consistent_with_summary(processed):
    df, ep, daily = processed["measurements"], processed["episodes"], processed["daily"]
    assert daily["production_t"].sum() == pytest.approx(df["d_pc_t"].sum())
    assert daily["loaded_h"].sum() == pytest.approx(2.0)
    assert daily["interruptions"].sum() == 1


# --------------------------------------------------------------------------- cleaning rules
def _frame(ts, db, vt, pc, profile="t_kgps"):
    n = len(ts)
    return pd.DataFrame({"system": "A", "source_file": "f.csv", "row_no": range(1, n + 1),
                         "ts": pd.to_datetime(ts), "db_raw": db, "vt_raw": vt, "pc_raw": pc,
                         "ts_text": None}), pd.DataFrame({"source_file": ["f.csv"], "unit_profile": [profile]})


def test_duplicate_timestamp_flagged_not_deleted():
    rec, prof = _frame(["2025-01-01 00:00", "2025-01-01 00:00", "2025-01-01 00:01"], [0.1] * 3, [1.5] * 3, [1, 1, 1])
    df = data_cleaning.clean(rec, prof)
    assert len(df) == 3
    assert df["flag_duplicate_ts"].sum() == 1
    assert df["use_for_kpi"].sum() == 2


def test_negative_speed_corrected_and_flagged():
    rec, prof = _frame(pd.date_range("2025-01-01", periods=3, freq="min"), [0, 0, 0], [1.5, -2.0, 1.5], [1, 1, 1])
    df = data_cleaning.clean(rec, prof)
    assert df["flag_speed_negative"].sum() == 1
    assert df.loc[df["flag_speed_negative"], "speed_ms"].iat[0] == 0
    assert df.loc[df["flag_speed_negative"], "speed_ms_meas"].iat[0] == -2.0


def test_counter_reset_starts_new_segment():
    rec, prof = _frame(pd.date_range("2025-01-01", periods=4, freq="min"), [0.1] * 4, [1.5] * 4, [10, 11, 2, 3])
    df = data_cleaning.clean(rec, prof)
    assert (df["d_pc_t"] >= 0).all()
    assert df["counter_segment"].nunique() == 2
    assert df["d_pc_t"].sum() == 2


def test_production_after_gap_is_flagged():
    rec, prof = _frame(["2025-01-01 00:00", "2025-01-01 00:01", "2025-01-01 06:00"], [0.1] * 3, [1.5] * 3, [1, 1, 4])
    df = data_cleaning.clean(rec, prof)
    assert df["flag_pc_after_gap"].sum() == 1
    assert not df["flag_counter_jump"].any()
    assert df["gap_after_kind"].iat[1] == "logger gap"


def test_counter_jump_without_gap_is_flagged():
    rec, prof = _frame(pd.date_range("2025-01-01", periods=3, freq="min"), [0.1] * 3, [1.5] * 3, [1, 1, 9])
    df = data_cleaning.clean(rec, prof)
    assert df["flag_counter_jump"].sum() == 1


def test_legacy_profile_converted_to_tonnes():
    rec, prof = _frame(pd.date_range("2025-01-01", periods=3, freq="min"), [250, 250, 250], [1.3] * 3,
                       [5_000_000, 5_000_010, 5_000_020], profile="kg_kgph")
    df = data_cleaning.clean(rec, prof)
    assert df["flow_tph"].iat[0] == pytest.approx(0.25)
    assert df["d_pc_t"].sum() == pytest.approx(0.02)


def test_isolated_speed_jump_flagged_but_ramp_is_not():
    v = [1.5, 1.5, 2.6, 1.5, 1.5, 1.0, 0.5, 0.0]
    rec, prof = _frame(pd.date_range("2025-01-01", periods=len(v), freq="min"), [0.1] * len(v), v, [1] * len(v))
    df = data_cleaning.clean(rec, prof)
    assert df["flag_speed_jump"].tolist() == [False, False, True, False, False, False, False, False]
    assert df["speed_ms"].iat[2] == 2.6  # kept, only flagged


# --------------------------------------------------------------------------- states & episodes
def test_state_thresholds():
    df = pd.DataFrame({"speed_ms": [0.0, 0.2, 1.5, 1.5, np.nan], "flow_tph": [0.0, 0.5, 0.01, 0.3, 0.3],
                       "use_for_kpi": [True] * 5})
    s = operations.classify_states(df).tolist()
    assert s == [config.STATE_STOPPED, config.STATE_STOPPED, config.STATE_EMPTY, config.STATE_LOADED, config.STATE_NODATA]


def test_stop_class():
    assert operations.stop_class(60) == "Micro (<5 min)"
    assert operations.stop_class(600) == "Short (5-30 min)"
    assert operations.stop_class(3600) == "Medium (30 min-2 h)"
    assert operations.stop_class(5 * 3600) == "Long (>2 h)"


def test_gap_becomes_no_data_episode():
    rec, prof = _frame(["2025-01-01 00:00", "2025-01-01 00:01", "2025-01-01 02:00"], [0.1] * 3, [1.5] * 3, [1, 1, 1])
    df = operations.add_states(data_cleaning.clean(rec, prof))
    ep = operations.build_episodes(df)
    nd = ep[ep["state"] == config.STATE_NODATA]
    assert len(nd) == 1
    assert nd["duration_s"].iat[0] == pytest.approx(119 * 60 - 300)


# --------------------------------------------------------------------------- analysis
def test_spc_limits():
    daily = pd.DataFrame({"system": "A", "date": pd.date_range("2025-01-01", periods=6), "has_data": True,
                          "completeness_pct": 100.0, "production_t": [2, 4, 2, 4, 2, 20]})
    x = analysis.spc_xmr(daily, "A")
    mr = np.mean([2, 2, 2, 2, 18])
    assert x["ucl"].iat[0] == pytest.approx(np.mean([2, 4, 2, 4, 2, 20]) + 2.66 * mr)
    assert x["lcl"].iat[0] == 0.0


def test_speed_regime_detection():
    dates = pd.date_range("2026-03-01", periods=12)
    sl = pd.DataFrame({"system": "A", "date": dates, "median_speed_ms": [1.44] * 6 + [2.04] * 6})
    reg = analysis.speed_regimes(sl)
    assert len(reg) == 2
    assert reg["speed_ms"].tolist() == pytest.approx([1.44, 2.04])


def test_safe_division_returns_nan():
    assert math.isnan(kpi_calculation._safe_div(1, 0))


# --------------------------------------------------------------------------- real data (skipped if absent)
@pytest.mark.skipif(not any(config.RAW_DIR.glob("*.csv")), reason="raw exports not available")
def test_real_data_invariants():
    out = pipeline.run(write=False)
    df = out["measurements"]
    inv = out["inventory"]
    assert len(df) == inv["rows"].sum()                    # nothing lost
    assert (df["d_pc_t"] >= 0).all()                       # no negative production
    assert set(out["profiles"]["unit_profile"]) <= set(config.UNIT_PROFILES)
    # monthly mass balance close to 1 for well-covered months
    m = kpi_calculation.period_table(out["daily"], "M")
    good = m[m["completeness_pct"] >= 95]
    assert ((good["mass_balance_ratio"] - 1).abs() < 0.15).all()
