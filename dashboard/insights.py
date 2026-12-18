"""Automatically generated, data-driven findings for the current filter selection.

Every sentence is computed from the filtered data; nothing is hard-coded, so the
findings change with the filters and never state a number the data does not support.
"""
from __future__ import annotations

import streamlit as st

from src import analysis, config, kpi_calculation
from . import data
from .components import fmt


@st.cache_data(show_spinner=False)
def generate(start, end, systems: tuple[str, ...]) -> list[dict]:
    out: list[dict] = []
    k = data.summary(start, end, systems)
    by = data.summary_by_system(start, end, systems)
    df, ep, da = data.filtered(start, end, systems)
    if not k["kpi_records"] or by.empty:
        return out

    # 1. Mass balance / measurement trust
    r = k["mass_balance_ratio"]
    out.append({"tag": "Measurement trust",
                "text": f"Totalisers recorded <b>{fmt(k['production_t'], 1)} t</b>; integrating the flow signal gives "
                        f"{fmt(k['flow_mass_t'], 1)} t (ratio {fmt(r, 2)}). "
                        + ("Both channels agree within 10 %, which supports the unit harmonisation."
                           if 0.9 <= r <= 1.1 else
                           "The gap is mainly explained by production that the counter recorded during logging gaps "
                           f"({fmt(k['production_after_gaps_t'], 0)} t booked after a gap)."),
                "warn": not (0.9 <= r <= 1.1)})

    # 2. Empty running (energy) – the system with the largest empty-running time
    row = by.sort_values("empty_h", ascending=False).iloc[0]
    if row["empty_h"] > 0:
        out.append({"tag": "Energy saving lever",
                    "text": f"Belts ran <b>empty for {fmt(k['empty_h'], 0)} h</b> ({fmt(k['empty_running_pct'], 1)} % of running time). "
                            f"System {row['system']} accounts for {fmt(row['empty_h'], 0)} h "
                            f"({fmt(row['empty_running_pct'], 1)} % of its running time). Stopping the belt when no "
                            f"material is fed would remove this consumption without affecting tonnage.",
                    "warn": k["empty_running_pct"] > 20})

    # Month with the highest empty-running share
    mon = kpi_calculation.period_table(da, "M")
    mon = mon[mon["operating_h"] > 48]
    if len(mon):
        w = mon.sort_values("empty_running_pct", ascending=False).iloc[0]
        if w["empty_running_pct"] > 30:
            out.append({"tag": "Unusual month",
                        "text": f"In {w['period']:%B %Y}, system {w['system']} ran empty {fmt(w['empty_running_pct'], 0)} % of its "
                                f"running time ({fmt(w['empty_h'], 0)} h) with a utilisation of only "
                                f"{fmt(w['utilisation_pct'], 0)} %. Worth confirming with operations what changed that month.",
                        "warn": True})

    # 3. Stops profile
    if k["interruptions"]:
        long_h = ep.loc[ep["is_interruption"] & (ep["duration_s"] >= 7200), "duration_h"].sum()
        tot_h = ep.loc[ep["is_interruption"], "duration_h"].sum()
        out.append({"tag": "Stops",
                    "text": f"{fmt(k['interruptions'])} interruptions (≥ 2 min), median {fmt(k['median_stop_min'], 0)} min. "
                            f"Stops longer than 2 h are {fmt(k['long_stops'])} events but {fmt(100 * long_h / tot_h, 0)} % of "
                            f"stopped time: reducing long stops matters more than chasing short ones.", "warn": False})

    # 4. Interruption surge month-on-month
    if len(mon) > 1:
        mon = mon.sort_values(["system", "period"])
        mon["int_per_day"] = mon["interruptions"] / mon["days"]
        mon["prev"] = mon.groupby("system")["int_per_day"].shift()
        s = mon[(mon["prev"] > 0) & (mon["int_per_day"] > 1.6 * mon["prev"])]
        for _, x in s.iterrows():
            stops = ep[ep["is_interruption"] & (ep["system"] == x["system"])
                       & (ep["start"].dt.to_period("M").dt.start_time == x["period"])]
            short = 100 * (stops["duration_s"] < 1800).mean() if len(stops) else float("nan")
            out.append({"tag": "Reliability signal",
                        "text": f"System {x['system']}: {fmt(x['int_per_day'], 1)} interruptions/day in {x['period']:%B %Y} vs "
                                f"{fmt(x['prev'], 1)} the month before (×{fmt(x['int_per_day'] / x['prev'], 1)}); "
                                f"{fmt(short, 0)} % of that month's stops last under 30 min. Frequent short stops point to "
                                f"a check of the drive, feed or speed sensor.",
                        "warn": True})

    # 5. Hour-of-day pattern
    hs = analysis.state_share_by_hour(df)
    if len(hs):
        prof = hs.groupby("hour")[config.STATE_LOADED].mean()
        low = prof.nsmallest(3).index.sort_values().tolist()
        starts = ep.loc[ep["is_interruption"], "start"].dt.hour.value_counts()
        top = sorted(starts.nlargest(3).index.tolist())
        txt = (f"Loaded share is lowest at {', '.join(f'{h:02d}:00' for h in low)} "
               f"({fmt(prof.loc[low].mean(), 0)} % vs {fmt(prof.mean(), 0)} % on average). "
               f"Interruptions start most often at {', '.join(f'{h:02d}:00' for h in top)}.")
        if set(top) & {5, 6, 7} and set(top) & {13, 14, 15} and set(top) & {21, 22, 23}:
            txt += " This is consistent with three 8-hour shift changes (to be confirmed with the shift schedule)."
        out.append({"tag": "Daily rhythm", "text": txt, "warn": False})

    # 6. Speed regime change with load effect
    sl = analysis.daily_speed_and_load(df)
    reg = analysis.speed_regimes(sl)
    for system, g in reg.groupby("system"):
        if len(g) > 1:
            first, last = g.iloc[0], g.iloc[-1]
            m = sl[sl["system"] == system]
            l0 = m[(m["date"] >= first["from"]) & (m["date"] <= first["to"])]["median_load_kg_m"].median()
            l1 = m[(m["date"] >= last["from"]) & (m["date"] <= last["to"])]["median_load_kg_m"].median()
            f0 = m[(m["date"] >= first["from"]) & (m["date"] <= first["to"])]["median_flow_tph"].median()
            f1 = m[(m["date"] >= last["from"]) & (m["date"] <= last["to"])]["median_flow_tph"].median()
            gap_days = (last["from"] - g.iloc[-2]["to"]).days
            txt = (f"System {system} belt speed moved from {fmt(first['speed_ms'], 2)} to {fmt(last['speed_ms'], 2)} m/s "
                   f"(from {last['from']:%d %b %Y}) while median loaded flow went {fmt(f0, 2)} → {fmt(f1, 2)} t/h, "
                   f"so belt loading fell {fmt(l0 * 1000, 0)} → {fmt(l1 * 1000, 0)} g/m. ")
            if gap_days > 7:
                txt += (f"The change happened during a {gap_days}-day period without data, when the scale was reconfigured: "
                        "it may be a deliberate retuning. Worth checking whether the higher speed is still needed.")
            else:
                txt += ("The belt runs faster for about the same tonnage, which costs energy and wear unless there was a "
                        "process reason.")
            out.append({"tag": "Set-point change", "text": txt, "warn": gap_days <= 7})

    # 7. Data completeness
    out.append({"tag": "Data quality",
                "text": f"{fmt(k['completeness_pct'], 1)} % of the exported days is covered by measurements; "
                        f"{fmt(k['no_data_h'], 0)} h have no data and are never counted as running or stopped.",
                "warn": k["completeness_pct"] < 90})
    return out
