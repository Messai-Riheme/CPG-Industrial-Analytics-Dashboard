import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard import data
from dashboard.components import (plot, download_buttons, fmt, insight, kpi_row, reference_links, require_selection,
                                  section)
from dashboard.theme import INK_2, SEQ_BLUE
from src import analysis, config

f = st.session_state["filters"]
if not require_selection(f):
    st.stop()
b = data.load_bundle()
k = data.summary(*f.key)
df, ep, da = data.filtered(*f.key)

kpi_row([
    {"label": "Records in scope", "value": fmt(k["records"]), "note": f"{fmt(k['kpi_records'])} used for KPIs"},
    {"label": "Missing values", "value": fmt(k["missing_values"]), "note": f"unparsable dates: {fmt(k['bad_timestamps'])}", "tone": "good" if k["missing_values"] == 0 else "warn"},
    {"label": "Duplicate timestamps", "value": fmt(k["duplicate_timestamps"]), "note": "+ 1 duplicate file detected (all scope)", "tone": "good"},
    {"label": "Flagged records", "value": fmt(k["anomalies"]), "note": f"{fmt(k['anomaly_rate_pct'], 2)} % of records", "tone": "warn" if k["anomalies"] else "good"},
    {"label": "Completeness", "value": fmt(k["completeness_pct"], 1), "unit": "%", "note": f"{fmt(k['logger_gaps'])} logger gaps > 5 min",
     "tone": "good" if k["completeness_pct"] >= 95 else "warn"},
])
reference_links()

tab1, tab2, tab3, tab4 = st.tabs(["Coverage", "Unit harmonisation", "Anomalies & patterns", "Source files"])

with tab1:
    section("Coverage calendar", "Share of each day covered by measurements (%). Grey = no export supplied for that day.")
    full = b.daily[b.daily["system"].isin(f.systems)]
    full = full[(full["date"] >= pd.Timestamp(f.start)) & (full["date"] <= pd.Timestamp(f.end))]
    piv = full.pivot_table(index="system", columns="date", values="completeness_pct", dropna=False)
    allx = pd.date_range(pd.Timestamp(f.start), pd.Timestamp(f.end), freq="D")
    piv = piv.reindex(columns=allx).reindex([s for s in f.systems if s in piv.index])
    fig = go.Figure(go.Heatmap(z=piv.values, x=piv.columns, y=[f"System {s}" for s in piv.index],
                               colorscale=[[i / (len(SEQ_BLUE) - 1), c] for i, c in enumerate(SEQ_BLUE)], zmin=0, zmax=100,
                               xgap=1, ygap=3, colorbar=dict(title="%", thickness=12),
                               hovertemplate="%{y} · %{x|%d %b %Y}<br>covered %{z:.0f} %<extra></extra>"))
    fig.update_layout(height=120 + 55 * len(piv), plot_bgcolor="#eceff3", yaxis=dict(autorange="reversed", automargin=True), margin=dict(l=96))
    plot(fig)
    gaps = ep[ep["state"] == config.STATE_NODATA].copy()
    c1, c2 = st.columns([2, 3])
    with c1:
        section("Data gaps by type")
        g = gaps.groupby(["system", "gap_kind"]).agg(gaps=("duration_h", "size"), hours=("duration_h", "sum")).reset_index()
        st.dataframe(g, hide_index=True, use_container_width=True,
                     column_config={"hours": st.column_config.NumberColumn("Hours", format="%.1f"), "gap_kind": "Type"})
        st.caption("**Logger gap**: interruption inside an export. **Between exports**: the monthly files do not join "
                   "(e.g. one report ends at 01:00 on the last day, the next starts on the 1st).")
    with c2:
        section("Largest gaps")
        st.dataframe(gaps.sort_values("duration_s", ascending=False).head(15)[["system", "gap_kind", "start", "end", "duration_h"]],
                     hide_index=True, use_container_width=True,
                     column_config={"duration_h": st.column_config.NumberColumn("Hours", format="%.1f"),
                                    "start": st.column_config.DatetimeColumn(format="DD MMM YYYY HH:mm"),
                                    "end": st.column_config.DatetimeColumn(format="DD MMM YYYY HH:mm")})
    insight(f"The totaliser keeps counting during gaps: {fmt(k['production_after_gaps_t'], 0)} t were booked on the first "
            "sample after a gap. Production totals therefore stay complete even where the minute signals are missing; "
            "operating-state hours inside gaps are reported as 'No data', never guessed.", "Why gaps do not bias tonnage")

with tab2:
    st.markdown("""Two instrument configurations exist. The unit profile of each file is **inferred from its own mass balance**:
the ratio between the counter increase (ΔPC) and the time integral of the flow signal (∫DB·dt).""")
    pr = b.profiles[b.profiles["system"].isin(f.systems)].copy()
    pr["first_ts"] = pr["source_file"].map(b.inventory.set_index("file_name")["first_ts"])
    pr = pr.sort_values(["system", "first_ts"])
    pr["file"] = pr["source_file"].str.extract(r"Historique\s*\(?(.*?)\(Sheet1\)", expand=False).str.strip()
    fig = px.scatter(pr, x="file", y="balance_ratio", color="unit_profile", symbol="system",
                     color_discrete_map={"t_kgps": "#257de0", "kg_kgph": "#f47230"},
                     labels={"file": "", "balance_ratio": "ΔPC ÷ ∫DB·dt", "unit_profile": "Profile"})
    fig.update_traces(marker=dict(size=13, line=dict(color="white", width=2)))
    fig.add_hline(y=3.6, line=dict(color=INK_2, dash="dot", width=1), annotation_text="3.6 = kg/s → t/h")
    fig.add_hline(y=1.0, line=dict(color=INK_2, dash="dot", width=1), annotation_text="1.0 = consistent units")
    fig.update_layout(height=380, xaxis_tickangle=-30)
    plot(fig)
    st.dataframe(pr[["system", "file", "unit_profile", "pc_step_raw", "delta_pc_raw", "flow_integral_raw", "balance_ratio"]],
                 hide_index=True, use_container_width=True,
                 column_config={"balance_ratio": st.column_config.NumberColumn("Ratio", format="%.2f"),
                                "flow_integral_raw": st.column_config.NumberColumn("∫DB·dt (raw units·h)", format="%.1f"),
                                "delta_pc_raw": st.column_config.NumberColumn("ΔPC (raw)", format="%.0f"),
                                "pc_step_raw": st.column_config.NumberColumn("Counter step", format="%.0f")})
    rc = b.raw_checks.set_index("source_file")
    allp = b.profiles.assign(long_gaps=b.profiles["source_file"].map(rc["gaps_over_1h"]))
    cur = allp[(allp["unit_profile"] == "t_kgps") & (allp["long_gaps"] <= 1)]["balance_ratio"]
    bdf = b.df[(b.df["system"] == "B") & (b.df["state"] == config.STATE_LOADED)]
    med = bdf.groupby("unit_profile")["flow_tph"].median()
    c1, c2 = st.columns(2)
    with c1:
        insight("<b>Current configuration (system A throughout, B from Dec 2025, 300A)</b>: the counter moves in 1-unit steps and, "
                f"on files with at most one gap > 1 h, ΔPC = {fmt(cur.min(), 2)}–{fmt(cur.max(), 2)} × ∫DB·dt "
                f"(median {fmt(cur.median(), 2)}). 3.6 is exactly the kg/s → t/h factor: DB is labelled “T/h” but behaves as "
                "kg/s. Flow is therefore converted with ×3.6 and PC read as tonnes.", "Evidence 1")
    with c2:
        if {"kg_kgph", "t_kgps"} <= set(med.index):
            insight("<b>Legacy configuration (system B, Oct 2025)</b>: the counter reads ~5.1 million in 10-unit steps and "
                    "ΔPC ≈ 1.00 × ∫DB·dt, i.e. kg and kg/h. After conversion, B's median loaded flow is "
                    f"{fmt(med['kg_kgph'], 3)} t/h in the legacy period and {fmt(med['t_kgps'], 3)} t/h after reconfiguration: "
                    "the same belt gives the same flow, an independent confirmation of both conversions.", "Evidence 2")
    st.caption("Files with a higher ratio (A Dec 2025, 300A) are the ones with long logging gaps; see Coverage.")

with tab3:
    an = analysis.anomaly_summary(df)
    an = an[an["records"] > 0]
    c1, c2 = st.columns([3, 2])
    with c1:
        section("Flags by type and system")
        if an.empty:
            st.success("No flagged record in this selection.")
        else:
            fig = px.bar(an, y="check", x="records", color="system", orientation="h", barmode="group",
                         color_discrete_map={"A": "#257de0", "B": "#f47230", "300A": "#00b894"},
                         labels={"check": "", "records": "Records", "system": "System"}, text="records")
            fig.update_traces(marker_line_width=0, textposition="outside")
            fig.update_layout(height=320)
            plot(fig)
    with c2:
        section("How flags are treated")
        st.markdown("""
| Family | Rule | Treatment |
|---|---|---|
| **Sensor error** | speed < 0 m/s; counter jump not explained by elapsed time | speed set to 0; flagged |
| **Speed jump** | one sample ≥ 0.5 m/s away from both neighbours while running | kept, flagged |
| **Flow pulse** | flow > 0.5 t/h and > 3× both neighbours | kept, flagged |
| **Flow surge** | flow > 0.5 t/h and > 3× rolling loaded median (31 samples) | kept, flagged |
""")
        st.caption("Pulses and jumps proved to be real behaviour (intermittent feeding on 300A, unstable speed around "
                   "start/stop on B), so values are kept and only flagged for review.")
    flag_cols = ["flag_speed_negative", "flag_counter_jump", "flag_speed_jump", "flag_flow_pulse", "flag_flow_surge"]
    fl = df[df["flag_anomaly"]][["system", "ts", "flow_tph_meas", "speed_ms_meas", "pc_t"] + flag_cols]
    section("Flagged records", f"{len(fl):,} records")
    st.dataframe(fl.head(2000), hide_index=True, use_container_width=True, height=300)
    download_buttons("flagged_records", fl, "flag_dl")

with tab4:
    inv = b.inventory.copy()
    inv["file"] = inv["file_name"].str.extract(r"Historique\s*\(?(.*?)\(Sheet1\)", expand=False).str.strip()
    section("Source file inventory", "Original files are preserved unchanged in data/raw; duplicates detected by SHA-256")
    st.dataframe(inv[["system", "file", "export_type", "rows", "first_ts", "last_ts", "size_bytes", "duplicate_of"]],
                 hide_index=True, use_container_width=True,
                 column_config={"first_ts": st.column_config.DatetimeColumn("First record", format="DD MMM YYYY HH:mm"),
                                "last_ts": st.column_config.DatetimeColumn("Last record", format="DD MMM YYYY HH:mm"),
                                "size_bytes": st.column_config.NumberColumn("Size (bytes)", format="%d")})
    section("Raw structural checks per file")
    rc = b.raw_checks.copy()
    rc["source_file"] = rc["source_file"].str.extract(r"Historique\s*\(?(.*?)\(Sheet1\)", expand=False).str.strip()
    st.dataframe(rc, hide_index=True, use_container_width=True)
    download_buttons("raw_quality_checks", rc, "rc_dl")
