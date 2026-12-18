import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard import data
from dashboard.components import (plot, download_buttons, fmt, insight, kpi_row, require_selection,
                                  section, system_color_map, cat_order)
from dashboard.theme import CRITICAL, INK_2, SYSTEM_COLORS
from src import analysis, config

f = st.session_state["filters"]
if not require_selection(f):
    st.stop()
k = data.summary(*f.key)
if not k["kpi_records"]:
    st.info("No measurements in the selected period.")
    st.stop()

kpi_row([
    {"label": "Total production", "value": fmt(k["production_t"], 1), "unit": "t", "tone": "good",
     "note": f"of which {fmt(k['production_after_gaps_t'], 0)} t recorded across data gaps"},
    {"label": "Flow-integrated mass", "value": fmt(k["flow_mass_t"], 1), "unit": "t", "note": "∫ flow · dt, independent estimate"},
    {"label": "Mass balance", "value": fmt(k["mass_balance_ratio"], 2), "note": "counter ÷ integrated flow (ideal 1.00)",
     "tone": "good" if 0.9 <= k["mass_balance_ratio"] <= 1.1 else "warn"},
    {"label": "Max flow", "value": fmt(k["max_flow_tph"], 2), "unit": "t/h", "note": f"P99 when loaded {fmt(k['p99_flow_tph'], 2)} t/h"},
])

tab1, tab2, tab3, tab4 = st.tabs(["Production trend", "Mass balance", "Control chart (SPC)", "System comparison"])

with tab1:
    c1, c2 = st.columns([1, 3])
    gran = c1.radio("Granularity", ["Daily", "Weekly", "Monthly"], index=1, horizontal=False)
    freq = {"Daily": "D", "Weekly": "W", "Monthly": "M"}[gran]
    p = data.periods(*f.key, freq)
    with c2:
        fig = px.bar(p, x="period", y="production_t", color="system", barmode="group",
                     color_discrete_map=system_color_map(f.systems), category_orders=cat_order(f),
                     labels={"period": "", "production_t": "Production (t)", "system": "System"})
        fig.update_traces(marker_line_width=0, hovertemplate="%{x|%d %b %Y}<br>%{y:.2f} t<extra>System %{fullData.name}</extra>")
        fig.update_layout(height=360, title=f"{gran} production (t)")
        plot(fig)

    section("Cumulative production counter", "Totaliser reading per system (t). Flat sections = no material on the belt; breaks = no data. "
            "System B's legacy counter (Oct 2025, kg) is shown re-based to its own start.")
    df, _, _ = data.filtered(*f.key)
    d = df[df["use_for_kpi"]].copy()
    d["cum_t"] = d.groupby("system")["d_pc_t"].cumsum()
    h = d.set_index("ts").groupby("system")["cum_t"].resample("1h").last().reset_index()
    fig = go.Figure()
    for s in f.systems:
        x = h[h["system"] == s]
        fig.add_scatter(x=x["ts"], y=x["cum_t"], mode="lines", name=f"System {s}", connectgaps=False,
                        line=dict(color=SYSTEM_COLORS[s], width=2),
                        hovertemplate="%{x|%d %b %Y %H:%M}<br>%{y:.1f} t since period start<extra>" + s + "</extra>")
    fig.update_layout(height=330, yaxis_title="t produced since start of selection", hovermode="x unified")
    plot(fig)

    c1, c2 = st.columns(2)
    with c1:
        section("Flow distribution while loaded", "Instantaneous flow, t/h (log-count)")
        ld = d[d["state"] == config.STATE_LOADED]
        fig = px.histogram(ld, x="flow_tph", color="system", nbins=80, barmode="overlay", opacity=0.6,
                           color_discrete_map=system_color_map(f.systems), category_orders=cat_order(f), log_y=True,
                           labels={"flow_tph": "Flow (t/h)", "system": "System"}, range_x=[0, max(1.5, ld["flow_tph"].quantile(0.999))])
        fig.update_layout(height=300, yaxis_title="Samples (log)")
        plot(fig)
    with c2:
        section("Production by hour of day", "Average tonnes per hour slot across the period")
        hh = d.assign(hour=d["ts"].dt.hour).groupby(["system", "hour"])["d_pc_t"].sum().reset_index()
        ndays = d.groupby("system")["date"].nunique()
        hh["t_per_day"] = hh["d_pc_t"] / hh["system"].map(ndays)
        fig = px.bar(hh, x="hour", y="t_per_day", color="system", barmode="group",
                     color_discrete_map=system_color_map(f.systems), category_orders=cat_order(f),
                     labels={"hour": "Hour of day", "t_per_day": "t per day", "system": "System"})
        fig.update_traces(marker_line_width=0)
        fig.update_layout(height=300, xaxis=dict(dtick=2))
        plot(fig)

    section("Period table")
    st.dataframe(p, hide_index=True, use_container_width=True)
    download_buttons(f"production_{gran.lower()}", p, "prod_tbl")

with tab2:
    st.markdown("The **totaliser (PC)** is the reference for tonnage but has a 1 t resolution. The **flow (DB)** signal "
                "integrated over time gives an independent estimate at minute resolution. Their ratio checks units, "
                "calibration and missing data.")
    c0, c00 = st.columns([1, 1])
    gran2 = c0.radio("Granularity", ["Weekly", "Monthly"], horizontal=True, key="mb_gran")
    mb_sys = c00.selectbox("System", f.systems, key="mb_sys")
    p = data.periods(*f.key, "W" if gran2 == "Weekly" else "M")
    ps = p[p["system"] == mb_sys]
    c1, c2 = st.columns(2)
    with c1:
        long = ps.melt(id_vars=["period"], value_vars=["production_t", "flow_mass_t"], var_name="source", value_name="t")
        long["source"] = long["source"].map({"production_t": "Totaliser", "flow_mass_t": "Integrated flow"})
        fig = px.bar(long, x="period", y="t", color="source", barmode="group",
                     color_discrete_sequence=["#1757ac", "#84b9f3"], labels={"period": "", "t": "t", "source": ""})
        fig.update_traces(marker_line_width=0, hovertemplate="%{x|%d %b %Y}<br>%{y:.1f} t<extra>%{fullData.name}</extra>")
        fig.update_layout(height=360, title=f"System {mb_sys}: totaliser vs integrated flow")
        plot(fig)
    with c2:
        fig = px.scatter(p, x="period", y="mass_balance_ratio", color="system", color_discrete_map=system_color_map(f.systems),
                         category_orders=cat_order(f), size="production_t", size_max=18,
                         labels={"period": "", "mass_balance_ratio": "Totaliser ÷ integrated flow", "system": "System"},
                         custom_data=["completeness_pct"])
        fig.update_traces(marker=dict(line=dict(color="white", width=2)),
                          hovertemplate="%{x|%d %b %Y}<br>ratio %{y:.2f}<br>coverage %{customdata[0]:.0f} %<extra>%{fullData.name}</extra>")
        fig.add_hrect(y0=0.9, y1=1.1, fillcolor="#0aac23", opacity=0.08, line_width=0)
        fig.add_hline(y=1, line=dict(color=INK_2, dash="dot", width=1))
        fig.update_layout(height=360, title="Ratio, all systems (band = ±10 %)")
        plot(fig)
    bad = p[(p["mass_balance_ratio"] - 1).abs() > 0.1]
    good = p[(p["mass_balance_ratio"] - 1).abs() <= 0.1]
    if len(bad):
        txt = (f"{len(bad)} of {len(p)} periods fall outside ±10 %. Their median data completeness is "
               f"{fmt(bad['completeness_pct'].median(), 0)} % vs {fmt(good['completeness_pct'].median(), 0)} % for the others")
        if bad["completeness_pct"].median() < good["completeness_pct"].median() - 2:
            txt += (": the counter keeps counting during logging gaps while the flow integral cannot, so gaps push the "
                    "ratio above 1. Short periods also suffer from the 1 t counter resolution.")
        else:
            txt += ". Gaps do not explain them; the 1 t counter resolution on low-tonnage periods is the likely cause."
        insight(txt, "Interpretation", warn=True)
    else:
        insight("Every period is within ±10 %: units and calibration are consistent.", "Interpretation")

with tab3:
    st.markdown("Individuals (XmR) chart of **daily production** on days with ≥ 90 % data coverage. Limits = mean ± 2.66 × "
                "average moving range. Points outside the limits are days whose output is not explained by routine variation.")
    s = st.selectbox("System", f.systems, key="spc_sys")
    _, _, da = data.filtered(*f.key)
    x = analysis.spc_xmr(da, s)
    if len(x) < 5:
        st.info("Not enough well-covered days for a control chart in this selection.")
    else:
        fig = go.Figure()
        fig.add_scatter(x=x["date"], y=x["production_t"], mode="lines+markers", name="Daily production",
                        line=dict(color=SYSTEM_COLORS[s], width=2), marker=dict(size=7, line=dict(color="white", width=1.5)),
                        hovertemplate="%{x|%a %d %b %Y}<br>%{y:.1f} t<extra></extra>")
        sig = x[x["signal"]]
        fig.add_scatter(x=sig["date"], y=sig["production_t"], mode="markers", name="Out of control",
                        marker=dict(size=13, color="rgba(0,0,0,0)", line=dict(color=CRITICAL, width=2.5)))
        for col, name, dash in [("ucl", "UCL", "dash"), ("cl", "Mean", "solid"), ("lcl", "LCL", "dash")]:
            fig.add_hline(y=x[col].iat[0], line=dict(color=INK_2, dash=dash, width=1),
                          annotation_text=f"{name} {x[col].iat[0]:.1f} t", annotation_position="right")
        fig.update_layout(height=380, yaxis_title="t / day", margin=dict(r=90))
        plot(fig)
        kpi_row([{"label": "Days charted", "value": fmt(len(x))},
                 {"label": "Mean", "value": fmt(x["cl"].iat[0], 2), "unit": "t/day"},
                 {"label": "Upper limit", "value": fmt(x["ucl"].iat[0], 2), "unit": "t/day"},
                 {"label": "Signals", "value": fmt(int(x["signal"].sum())), "tone": "crit" if x["signal"].any() else "good"}])
        if len(sig):
            st.dataframe(sig[["date", "production_t", "cl", "ucl", "lcl"]], hide_index=True)

with tab4:
    if not {"A", "B"} <= set(f.systems):
        st.info("Select systems A and B to compare them.")
    else:
        _, _, da = data.filtered(*f.key)
        cmp = analysis.system_comparison(da)
        if cmp.get("days", 0) < 5:
            st.info("Fewer than 5 days where both A and B are well covered in this selection.")
        else:
            c1, c2 = st.columns([3, 2])
            fr = cmp["frame"]
            with c1:
                fig = px.scatter(fr, x="A", y="B", labels={"A": "System A (t/day)", "B": "System B (t/day)"},
                                 hover_data={"date": "|%d %b %Y"})
                fig.update_traces(marker=dict(size=9, color="#257de0", opacity=0.75, line=dict(color="white", width=1.5)))
                fig.update_layout(height=360, title="Daily production, days with ≥ 90 % coverage on both")
                plot(fig)
            with c2:
                kpi_row([{"label": "Common days", "value": fmt(cmp["days"])},
                         {"label": "Pearson r", "value": fmt(cmp["pearson_r"], 2), "note": f"p = {cmp['pearson_p']:.3f}"},
                         {"label": "Spearman ρ", "value": fmt(cmp["spearman_rho"], 2), "note": f"p = {cmp['spearman_p']:.3f}"}])
                df, _, _ = data.filtered(*f.key)
                ct = analysis.simultaneous_running(df)
                if not ct.empty:
                    st.markdown("**Simultaneous loading** (share of 5-min slots where both have data)")
                    st.dataframe(ct.round(1).astype(str) + " %", use_container_width=True)
            strong = abs(cmp["pearson_r"]) >= 0.5 and cmp["pearson_p"] < 0.05
            insight(("Daily tonnages of A and B move together: they likely share an upstream feed or schedule."
                     if strong else
                     "Daily tonnages of A and B are not significantly correlated: their day-to-day output is driven by "
                     "independent factors, so each line should be steered with its own targets.")
                    + f" Mean output on common days: A {fmt(cmp['mean_a'], 2)} t, B {fmt(cmp['mean_b'], 2)} t.", "Comparison")
