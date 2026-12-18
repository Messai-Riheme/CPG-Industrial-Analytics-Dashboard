"""Reproducible end-to-end processing: raw exports -> cleaned & processed datasets.

Run:  python -m src.pipeline
"""
from __future__ import annotations

import json
import logging
import time

import pandas as pd

from . import config, data_cleaning, data_loading, data_validation, kpi_calculation, operations

log = logging.getLogger("cpg.pipeline")

OUTPUTS = {
    "measurements": "measurements_clean.parquet",
    "episodes": "episodes.parquet",
    "daily": "daily_kpis.parquet",
    "inventory": "file_inventory.csv",
    "profiles": "unit_profiles.csv",
    "raw_checks": "raw_quality_checks.csv",
}


def run(raw_dir=config.RAW_DIR, out_dir=config.PROCESSED_DIR, write: bool = True) -> dict[str, pd.DataFrame]:
    t0 = time.perf_counter()
    records, inventory = data_loading.load_all(raw_dir)
    log.info("Loaded %d records from %d files (%d duplicates skipped)", len(records),
             len(inventory), inventory["duplicate_of"].notna().sum())
    raw_checks = data_validation.raw_quality_checks(records)
    profiles = data_validation.file_profiles(records)
    df = data_cleaning.clean(records, profiles)
    df = operations.add_states(df)
    episodes = operations.build_episodes(df)
    daily = kpi_calculation.daily_table(df, episodes)

    # Sanity: no record may disappear between loading and the cleaned table
    if len(df) != len(records):
        raise RuntimeError(f"Record count changed during cleaning: {len(records)} -> {len(df)}")

    result = {"measurements": df, "episodes": episodes, "daily": daily,
              "inventory": inventory, "profiles": profiles, "raw_checks": raw_checks}
    if write:
        out_dir.mkdir(parents=True, exist_ok=True)
        for key, name in OUTPUTS.items():
            path = out_dir / name
            if name.endswith(".parquet"):
                result[key].to_parquet(path, index=False)
            else:
                result[key].to_csv(path, index=False)
        # Human-readable cleaned export (one CSV for all systems)
        keep = ["system", "source_file", "row_no", "ts", "db_raw", "vt_raw", "pc_raw", "unit_profile",
                "pc_t", "flow_tph", "speed_ms", "state", "duration_s", "d_pc_t", "counter_segment",
                "use_for_kpi", "flag_anomaly", "flag_sensor_error", "flag_unusual", "flag_speed_negative", "flag_speed_jump",
                "flag_flow_pulse", "flag_flow_surge", "flag_counter_jump", "flag_pc_after_gap", "flag_duplicate_ts"]
        df[keep].to_csv(out_dir / "measurements_clean.csv.gz", index=False, compression="gzip")
        daily.to_csv(out_dir / "daily_kpis.csv", index=False)
        meta = {"generated_at": pd.Timestamp.now().isoformat(timespec="seconds"),
                "records": int(len(df)), "files": int(len(inventory)),
                "seconds": round(time.perf_counter() - t0, 1)}
        (out_dir / "run_metadata.json").write_text(json.dumps(meta, indent=2))
    log.info("Pipeline finished in %.1f s", time.perf_counter() - t0)
    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    run()
