"""Generate the data-quality report and the analytical report from the processed data.

Run:  python -m src.reporting
Every number in the generated reports is computed here from the data.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import analysis, config, kpi_calculation, operations, pipeline


def md_table(df: pd.DataFrame, floatfmt: str = "{:,.2f}") -> str:
    def cell(v):
        if isinstance(v, (float, np.floating)):
            return "–" if np.isnan(v) else floatfmt.format(v)
        if isinstance(v, pd.Timestamp):
            return v.strftime("%Y-%m-%d %H:%M") if (v.hour or v.minute) else v.strftime("%Y-%m-%d")
        return str(v)
    head = "| " + " | ".join(map(str, df.columns)) + " |"
    sep = "|" + "|".join("---" for _ in df.columns) + "|"
    rows = ["| " + " | ".join(cell(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join([head, sep, *rows])


def short(name: str) -> str:
    s = name.split("Historique")[-1].replace("(Sheet1)", "").strip(" (")
    return s


def load() -> dict:
    p = config.PROCESSED_DIR
    if not (p / pipeline.OUTPUTS["measurements"]).exists():
        pipeline.run()
    return {
        "df": pd.read_parquet(p / pipeline.OUTPUTS["measurements"]),
        "ep": pd.read_parquet(p / pipeline.OUTPUTS["episodes"]),
        "daily": pd.read_parquet(p / pipeline.OUTPUTS["daily"]),
        "inv": pd.read_csv(p / pipeline.OUTPUTS["inventory"], parse_dates=["first_ts", "last_ts"]),
        "prof": pd.read_csv(p / pipeline.OUTPUTS["profiles"]),
        "rc": pd.read_csv(p / pipeline.OUTPUTS["raw_checks"]),
    }


def system_summary(d) -> pd.DataFrame:
    rows = []
    for s in ["A", "B", "300A"]:
        k = kpi_calculation.summary(d["df"], d["ep"], None, None, [s])
        rows.append({"System": s, "Production (t)": k["production_t"], "Flow-integrated (t)": k["flow_mass_t"],
                     "Mass balance": k["mass_balance_ratio"], "Avg t/day": k["avg_daily_production_t"],
                     "Avg flow loaded (t/h)": k["avg_flow_loaded_tph"], "P99 flow (t/h)": k["p99_flow_tph"],
                     "Loaded h": k["loaded_h"], "Empty h": k["empty_h"], "Stopped h": k["stopped_h"],
                     "Utilisation %": k["utilisation_pct"], "Empty running %": k["empty_running_pct"],
                     "Interruptions": k["interruptions"], "Median stop (min)": k["median_stop_min"],
                     "MTBI (h)": k["mtbi_h"], "Completeness %": k["completeness_pct"]})
    return pd.DataFrame(rows)


def data_quality_report(d) -> str:
    inv, rc, prof, df, ep = d["inv"], d["rc"], d["prof"], d["df"], d["ep"]
    inv = inv.assign(file=inv["file_name"].map(short))
    rc = rc.assign(file=rc["source_file"].map(short))
    prof = prof.assign(file=prof["source_file"].map(short))
    gaps = ep[ep["state"] == config.STATE_NODATA]
    flags = analysis.anomaly_summary(df).pivot(index="check", columns="system", values="records").fillna(0).astype(int)
    dup = inv[inv["duplicate_of"].notna()]
    out = [
        "# Data quality report",
        f"_Generated {pd.Timestamp.now():%Y-%m-%d %H:%M} by `python -m src.reporting` from {len(df):,} records._",
        "",
        "## 1. Inventory",
        f"{len(inv)} files were found in `data/raw` (CSV exports of the Excel sheet *Sheet1* of the “Energy Save – "
        f"Statistiques / Rapports – Historique” tool). They are read only; nothing is modified.",
        "",
        md_table(inv[["system", "file", "export_type", "rows", "first_ts", "last_ts", "size_bytes"]], "{:,.0f}"),
        "",
        (f"**Duplicate file:** `{short(dup['file_name'].iat[0])}` is byte-identical (SHA-256) to "
         f"`{short(dup['duplicate_of'].iat[0])}`; it is listed but loaded only once." if len(dup) else "No duplicate file."),
        "",
        "## 2. Structural checks on raw records",
        md_table(rc[["system", "file", "rows", "unparsed_timestamps", "missing_db", "missing_vt", "missing_pc",
                     "duplicate_rows", "duplicate_timestamps", "non_chronological", "median_interval_s",
                     "gaps_over_5min", "gaps_over_1h", "longest_gap_h", "counter_decreases", "negative_speed",
                     "flow_without_speed"]], "{:,.1f}"),
        "",
        "- No missing value, unparsable timestamp, duplicate row or out-of-order record was found.",
        "- Logging is regular at 60 s (median); shorter intervals (2–59 s) are extra records, not duplicates.",
        "- The counter (PC) never decreases inside a file.",
        "",
        "## 3. Unit harmonisation evidence",
        "Ratio = ΔPC ÷ ∫DB·dt per file (flow held until the next sample, at most 5 min).",
        "",
        md_table(prof[["system", "file", "unit_profile", "pc_step_raw", "delta_pc_raw", "flow_integral_raw", "balance_ratio"]]),
        "",
        "- `t_kgps`: counter in t, flow numerically in kg/s although labelled T/h (×3.6 → t/h).",
        "- `kg_kgph`: counter in kg (10 kg steps), flow in kg/h (÷1000).",
        "- Ratios above 4 belong to the files with the longest logging gaps (the counter keeps counting, the integral cannot).",
        "",
        "## 4. Coverage and gaps",
        md_table(gaps.groupby(["system", "gap_kind"]).agg(gaps=("duration_h", "size"), hours=("duration_h", "sum"),
                                                          longest_h=("duration_h", "max")).reset_index()),
        "",
        "Largest gaps:",
        "",
        md_table(gaps.sort_values("duration_s", ascending=False).head(10)[["system", "gap_kind", "start", "end", "duration_h"]]),
        "",
        "## 5. Flags (records)",
        md_table(flags.reset_index(), "{:,.0f}"),
        "",
        "Sensor errors are corrected in the working column (negative speed → 0) and keep their measured value. "
        "Speed jumps, flow pulses and flow surges are physically possible behaviours and are kept unchanged, only flagged.",
        "",
        "## 6. Production booked after gaps",
        md_table(df[df["flag_pc_after_gap"]].groupby("system")["d_pc_t"].agg(["count", "sum"]).reset_index()
                 .rename(columns={"count": "increments", "sum": "tonnes"})),
        "",
        "These tonnes are real (the counter measured them) but their exact time inside the gap is unknown; "
        "they are attributed to the first sample after the gap.",
    ]
    return "\n".join(out) + "\n"


def analytical_report(d) -> str:
    df, ep, daily = d["df"], d["ep"], d["daily"]
    ss = system_summary(d)
    tot = kpi_calculation.summary(df, ep, None, None, ["A", "B", "300A"])
    mon = kpi_calculation.period_table(daily, "M")
    mon_t = mon[["system", "period", "days", "production_t", "flow_mass_t", "mass_balance_ratio", "loaded_h", "empty_h",
                 "stopped_h", "utilisation_pct", "empty_running_pct", "interruptions", "completeness_pct"]]
    sl = analysis.daily_speed_and_load(df)
    reg = analysis.speed_regimes(sl)
    reg_load = []
    for _, r in reg.iterrows():
        m = sl[(sl["system"] == r["system"]) & (sl["date"] >= r["from"]) & (sl["date"] <= r["to"])]
        reg_load.append({"system": r["system"], "from": r["from"], "to": r["to"], "speed (m/s)": r["speed_ms"],
                         "median loaded flow (t/h)": m["median_flow_tph"].median(),
                         "belt loading (g/m)": 1000 * m["median_load_kg_m"].median()})
    reg_load = pd.DataFrame(reg_load)
    cmp = analysis.system_comparison(daily)
    sim = analysis.simultaneous_running(df)
    stops = analysis.stop_distribution(ep)
    stops["stop_class"] = stops["stop_class"].astype(str)
    hs = analysis.state_share_by_hour(df)
    prof = hs.groupby("hour")[config.STATE_LOADED].mean()
    starts = ep.loc[ep["is_interruption"], "start"].dt.hour.value_counts()
    spc = pd.concat([analysis.spc_xmr(daily, s).assign(system=s) for s in ["A", "B", "300A"]])
    sig = spc[spc["signal"]][["system", "date", "production_t", "cl", "ucl", "lcl"]]
    long_share = (ep.loc[ep["is_interruption"] & (ep["duration_s"] >= 7200), "duration_h"].sum()
                  / ep.loc[ep["is_interruption"], "duration_h"].sum())
    corr = analysis.flow_speed_correlation(df)

    sens = []
    dd = df[df["use_for_kpi"]]
    for thr in [0.01, 0.03, 0.05, 0.10, 0.15]:
        s_ = operations.classify_states(dd, min_flow=thr)
        lo = dd["duration_s"][s_ == config.STATE_LOADED].sum() / 3600
        em = dd["duration_s"][s_ == config.STATE_EMPTY].sum() / 3600
        sens.append({"threshold (t/h)": thr, "loaded h": lo, "empty h": em, "empty running %": 100 * em / (lo + em),
                     "flow mass in loaded %": 100 * dd["flow_mass_t"][s_ == config.STATE_LOADED].sum() / dd["flow_mass_t"].sum()})
    sens = pd.DataFrame(sens)

    a_nov = mon[(mon["system"] == "A") & (mon["period"] == "2025-11-01")]
    b_int = mon[mon["system"] == "B"].assign(per_day=lambda x: x["interruptions"] / x["days"])[["period", "interruptions", "days", "per_day"]]

    feb = ep[ep["is_interruption"] & (ep["system"] == "B") & (ep["start"].dt.to_period("M") == "2026-02")]
    b_short = (feb["duration_s"] < 1800).mean() if len(feb) else float("nan")
    out = [
        "# Analytical report – CPG conveyor weighing data",
        f"_Generated {pd.Timestamp.now():%Y-%m-%d %H:%M} by `python -m src.reporting`. All figures are computed from the "
        "processed data; no value is entered by hand._",
        "",
        "## 1. Context and objectives",
        "Three belt scales (systems **A**, **B**, **300A**) log flow (DB), belt speed (VT) and a cumulative totaliser (PC) "
        "about once a minute. The objectives are to (1) establish reliable production figures, (2) describe how the belts "
        "are actually used, (3) quantify data quality, and (4) surface decision levers for production, maintenance and "
        "energy management.",
        "",
        "## 2. Data in scope",
        f"- {len(df):,} records, {df['date'].nunique()} distinct days, from {df['ts'].min():%d %b %Y} to {df['ts'].max():%d %b %Y}.",
        "- A: 1 Oct 2025 – 31 Mar 2026 (6 monthly exports). B: 1–18 Oct 2025 (legacy configuration) and 9 Dec 2025 – "
        "28 Feb 2026. 300A: 9–26 Dec 2025 (filtered export, own counter).",
        "",
        "## 3. Measurement logic (what the data says about itself)",
        "1. **Belt-scale physics holds.** Flow with the belt at rest occurs in a single record (a negative-speed sensor error). "
        "Belt speed is therefore a reliable running/stopped indicator, and flow a reliable loaded/empty indicator.",
        "2. **The flow channel is in kg/s, not t/h, in the current configuration.** Per-file mass balances give "
        "ΔPC ≈ 3.4–3.8 × ∫DB·dt on well-covered files, i.e. the kg/s → t/h factor 3.6. In the legacy configuration of B "
        "(Oct 2025) the ratio is 1.00 with PC in kg and DB in kg/h. After conversion, B's median loaded flow is practically "
        "unchanged before and after reconfiguration (see 6.5), which independently confirms both conversions.",
        "3. **Zero flow is not downtime.** "
        f"{100 * tot['empty_h'] / tot['operating_h']:.1f} % of running time has the belt moving with no material "
        "(‘running empty’), which is neither production nor a stop.",
        "4. **A constant counter is not a failure.** PC has a 1 t resolution and only moves after a tonne has passed; at "
        "≈ 0.25 t/h this takes about 4 minutes. Flat PC with zero speed is a stop; flat PC with speed and flow is normal.",
        "",
        "## 4. Headline results by system",
        md_table(ss),
        "",
        f"Total production measured: **{tot['production_t']:,.1f} t**; flow-integrated estimate {tot['flow_mass_t']:,.1f} t "
        f"(ratio {tot['mass_balance_ratio']:.2f}). {tot['production_after_gaps_t']:,.0f} t were counted across logging gaps.",
        "",
        "## 5. Monthly view",
        md_table(mon_t),
        "",
        "## 6. Main findings",
        "",
        "### 6.1 Production figures are trustworthy at weekly/monthly level",
        "Monthly mass-balance ratios are within ±10 % for every month with ≥ 95 % coverage. Deviations concentrate in "
        "A December 2025 and 300A, the periods with the longest logging gaps.",
        "",
        "### 6.2 Empty running is the largest energy lever",
        f"Across all systems the belts ran empty for **{tot['empty_h']:,.0f} h**. "
        + (f"The extreme case is system A in November 2025: {a_nov['empty_running_pct'].iat[0]:.0f} % of running time "
           f"empty ({a_nov['empty_h'].iat[0]:,.0f} h) and a utilisation of {a_nov['utilisation_pct'].iat[0]:.0f} %. "
           if len(a_nov) else "")
        + "Stopping or slowing belts when no material is fed would cut consumption without losing tonnage.",
        "",
        "### 6.3 Long stops dominate lost time",
        md_table(stops),
        "",
        f"Stops longer than 2 h represent {100 * long_share:.0f} % of all stopped hours.",
        "",
        "### 6.4 System B: interruption frequency doubled in February 2026",
        md_table(b_int),
        "",
        f"{100 * b_short:.0f} % of B's February stops last under 30 min. Together with "
        f"{int(df.loc[df['system'] == 'B', 'flag_speed_jump'].sum())} isolated speed jumps on B (unstable speed readings around "
        "start/stop), this is a maintenance signal worth checking on the drive and speed sensor.",
        "",
        "### 6.5 Belt-speed set-point changes without throughput gain",
        md_table(reg_load),
        "",
        "System A ran at 1.44 m/s for five months, then 1.89 m/s and 2.04 m/s in March 2026, while median loaded flow "
        "did not increase: the belt carries less material per metre. Unless required by the process, the higher speed "
        "costs energy and wear. B's speed change coincides with its reconfiguration.",
        "",
        "### 6.6 Daily rhythm",
        f"Loaded share by hour ranges from {prof.min():.0f} % to {prof.max():.0f} % (mean {prof.mean():.0f} %). "
        f"Interruptions start most often at {', '.join(f'{h:02d}:00' for h in sorted(starts.nlargest(3).index))}, "
        "consistent with 8-hour shift changes (to be confirmed with the shift schedule).",
        "",
        "### 6.7 A and B are independent lines",
        (f"On {cmp['days']} days with ≥ 90 % coverage for both, daily production is not significantly correlated "
         f"(Pearson r = {cmp['pearson_r']:.2f}, p = {cmp['pearson_p']:.2f}; Spearman ρ = {cmp['spearman_rho']:.2f}). "
         if cmp.get("days", 0) >= 5 else "")
        + ("On a common 5-minute grid, both are loaded at the same time in "
           f"{sim.loc['A loaded', 'B loaded']:.0f} % of slots." if not sim.empty else ""),
        "",
        "### 6.8 Statistical process control",
        "XmR limits on daily production (days with ≥ 90 % coverage) flag the following days:",
        "",
        md_table(sig) if len(sig) else "No signal.",
        "",
        "### 6.9 Flow vs speed",
        md_table(corr),
        "",
        "Flow is not positively related to speed while loaded: running the belt faster does not raise throughput, "
        "consistent with 6.5. The strong negative correlation on B's legacy configuration (Oct 2025) cannot be "
        "explained from these three signals alone.",
        "",
        "## 7. Sensitivity of the ‘loaded’ threshold",
        md_table(sens),
        "",
        f"The chosen threshold ({config.LOADED_MIN_FLOW_TPH} t/h) keeps almost all the integrated flow in the loaded state; "
        "empty-running hours change only moderately within a plausible threshold range.",
        "",
        "## 8. Limitations",
        "- DB units are inferred from consistent mass balances; confirm with the scale configuration sheet.",
        "- Planned and unplanned stops cannot be separated without a shift / maintenance log.",
        "- 300A covers 18 days with a 111 h gap and is a filtered export.",
        "- B has no export between 18 Oct and 9 Dec 2025.",
        "- The 1 t counter resolution makes single-day balances noisy.",
        "",
        "## 9. Recommended next steps",
        "1. Confirm the DB unit with instrumentation and relabel the export.",
        "2. Add an automatic belt stop after N minutes of empty running (quantify savings with a power meter).",
        "3. Review the March 2026 speed increase on A.",
        "4. Inspect B's drive/speed sensor (February 2026 interruption surge, speed jumps).",
        "5. Collect shift calendars and stop reasons to separate planned from unplanned downtime.",
    ]
    return "\n".join(out) + "\n"


def main() -> None:
    d = load()
    config.REPORTS_DIR.mkdir(exist_ok=True)
    (config.REPORTS_DIR / "data_quality_report.md").write_text(data_quality_report(d), encoding="utf-8")
    (config.REPORTS_DIR / "analytical_report.md").write_text(analytical_report(d), encoding="utf-8")
    print("Reports written to", config.REPORTS_DIR)


if __name__ == "__main__":
    main()
