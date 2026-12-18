from datetime import timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard import data
from dashboard.components import (plot, download_buttons, fmt, insight, kpi_row, require_selection, section,
                                  system_color_map, cat_order)
from dashboard.theme import SEQ_BLUE, STATE_COLORS, SYSTEM_COLORS
from src import analysis, config

f = st.session_state["filters"]
if not require_selection(f):
    st.stop()
k = data.summary(*f.key)
if not k["kpi_records"]:
    st.info("No measurements in the selected period.")
    st.stop()
df, ep, da = data.filtered(*f.key)

kpi_row([
    {"label": "Operating time", "value": fmt(k["operating_h"], 0), "unit": "h", "note": f"{fmt(k['operating_pct'], 1)} % of observed time"},
    {"label": "Running loaded", "value": fmt(k["loaded_h"], 0), "unit": "h", "note": f"utilisation {fmt(k['utilisation_pct'], 1)} %", "tone": "good"},
    {"label": "Running empty (idle)", "value": fmt(k["empty_h"], 0), "unit": "h", "note": f"{fmt(k['empty_running_pct'], 1)} % of running time", "tone": "warn"},
    {"label": "Belt stopped", "value": fmt(k["stopped_h"], 0), "unit": "h", "note": "planned + unplanned (not separable)", "tone": "neutral"},
    {"label": "Interruptions", "value": fmt(k["interruptions"]), "note": f"median {fmt(k['median_stop_min'], 0)} min · MTBI {fmt(k['mtbi_h'], 1)} h"},
])

tab1, tab2, tab3, tab4 = st.tabs(["State timeline", "Stops", "Daily rhythm", "Speed & belt loading"])

with tab1:
    section("Operating-state timeline", "Each bar is a continuous episode. Pick a window of up to 14 days to keep the view readable.")
    c1, c2 = st.columns([1, 2])
    sys_tl = c1.selectbox("System", f.systems, key="tl_sys")
    avail = sorted(da.loc[(da["system"] == sys_tl) & da["has_data"], "date"].dt.date.unique())
    if not avail:
        st.info("No data for this system in the selection.")
    else:
        default_end = avail[-1]
        default_start = max(avail[0], default_end - timedelta(days=6))
        rng = c2.slider("Window", min_value=avail[0], max_value=avail[-1], value=(default_start, default_end),
                        format="DD MMM YYYY", key="tl_rng")
        if (rng[1] - rng[0]).days > 13:
            rng = (rng[1] - timedelta(days=13), rng[1])
            st.caption("Window limited to the last 14 days of the selected range.")
        e = ep[(ep["system"] == sys_tl) & (ep["end"] >= pd.Timestamp(rng[0])) &
               (ep["start"] < pd.Timestamp(rng[1]) + pd.Timedelta(days=1))].copy()
        e["row"] = e["state"]
        e["dur"] = e["duration_s"].map(lambda s: f"{s / 3600:.1f} h" if s >= 3600 else f"{s / 60:.0f} min")
        fig = px.timeline(e, x_start="start", x_end="end", y="row", color="state", color_discrete_map=STATE_COLORS,
                          category_orders={"row": config.STATES, "state": config.STATES},
                          custom_data=["dur", "production_t", "mean_flow_tph", "mean_speed_ms"],
                          labels={"row": "", "state": ""})
        fig.update_traces(hovertemplate="%{base|%d %b %H:%M} → %{x|%H:%M}<br>%{customdata[0]}<br>"
                                        "production %{customdata[1]:.0f} t · flow %{customdata[2]:.2f} t/h · speed %{customdata[3]:.2f} m/s<extra></extra>",
                          marker_line_width=0)
        fig.update_layout(height=300, showlegend=False)
        plot(fig)
        dd = da[(da["system"] == sys_tl) & (da["date"] >= pd.Timestamp(rng[0])) & (da["date"] <= pd.Timestamp(rng[1]))]
        long = dd.melt(id_vars="date", value_vars=["loaded_h", "empty_h", "stopped_h", "no_data_h"], var_name="state", value_name="h")
        long["state"] = long["state"].map({"loaded_h": config.STATE_LOADED, "empty_h": config.STATE_EMPTY,
                                           "stopped_h": config.STATE_STOPPED, "no_data_h": config.STATE_NODATA})
        fig = px.bar(long, x="date", y="h", color="state", color_discrete_map=STATE_COLORS,
                     category_orders={"state": config.STATES}, labels={"date": "", "h": "hours", "state": ""})
        fig.update_traces(marker_line_color="white", marker_line_width=2,
                          hovertemplate="%{x|%a %d %b}<br>%{y:.1f} h<extra>%{fullData.name}</extra>")
        fig.update_layout(height=280, title="Hours per day by state", yaxis=dict(range=[0, 24.5], dtick=6))
        plot(fig)

with tab2:
    stops = ep[ep["is_interruption"]].copy()
    c1, c2 = st.columns(2)
    with c1:
        section("Stops by duration class", "Count of interruptions and the stopped hours they represent")
        sd = analysis.stop_distribution(ep)
        sd["stop_class"] = sd["stop_class"].astype(str)
        order = [c[2] for c in config.STOP_CLASSES]
        fig = px.bar(sd, x="stop_class", y="stops", color="system", barmode="group", color_discrete_map=system_color_map(f.systems), 
                     category_orders={"system": list(f.systems), "stop_class": order}, custom_data=["hours"],
                     labels={"stop_class": "", "stops": "Number of stops", "system": "System"})
        fig.update_traces(marker_line_width=0, hovertemplate="%{x}<br>%{y} stops · %{customdata[0]:.0f} h<extra>%{fullData.name}</extra>")
        fig.update_layout(height=320)
        plot(fig)
    with c2:
        section("Stopped hours by duration class", "Long stops dominate lost time")
        fig = px.bar(sd, x="stop_class", y="hours", color="system", barmode="group", color_discrete_map=system_color_map(f.systems), 
                     category_orders={"system": list(f.systems), "stop_class": order}, labels={"stop_class": "", "hours": "Stopped hours", "system": "System"})
        fig.update_traces(marker_line_width=0)
        fig.update_layout(height=320)
        plot(fig)
    section("Interruptions per day", "7-day rolling mean")
    di = da[da["has_data"]].sort_values("date")
    fig = go.Figure()
    for s in f.systems:
        x = di[di["system"] == s].set_index("date")["interruptions"]
        if x.empty:
            continue
        r = x.rolling("7D").mean()
        fig.add_scatter(x=r.index, y=r.values, mode="lines", name=f"System {s}", line=dict(color=SYSTEM_COLORS[s], width=2),
                        hovertemplate="%{x|%d %b %Y}<br>%{y:.1f} interruptions/day<extra></extra>")
    fig.update_layout(height=290, yaxis_title="interruptions / day", hovermode="x unified")
    plot(fig)
    section("Longest stops", "Censored = the stop touches a data gap, so its true length is unknown")
    top = stops.sort_values("duration_s", ascending=False).head(25)[["system", "start", "end", "duration_h", "censored", "stop_class"]]
    st.dataframe(top, hide_index=True, use_container_width=True,
                 column_config={"duration_h": st.column_config.NumberColumn("Duration (h)", format="%.2f"),
                                "start": st.column_config.DatetimeColumn("Start", format="DD MMM YYYY HH:mm"),
                                "end": st.column_config.DatetimeColumn("End", format="DD MMM YYYY HH:mm")})
    download_buttons("stops", stops[["system", "start", "end", "duration_h", "stop_class", "censored"]], "stops_dl")

with tab3:
    c1, c2 = st.columns([2, 3])
    with c1:
        section("State share by hour of day", "All selected systems")
        hs = data.hourly_states(*f.key)
        w = df[df["use_for_kpi"]].groupby("system")["duration_s"].sum()
        hs["w"] = hs["system"].map(w)
        agg = hs.groupby("hour").apply(lambda g: pd.Series({s: (g[s] * g["w"]).sum() / g["w"].sum()
                                                             for s in [config.STATE_LOADED, config.STATE_EMPTY, config.STATE_STOPPED]}),
                                       include_groups=False).reset_index()
        long = agg.melt(id_vars="hour", var_name="state", value_name="pct")
        fig = px.bar(long, x="hour", y="pct", color="state", color_discrete_map=STATE_COLORS,
                     category_orders={"state": config.STATES}, labels={"hour": "Hour of day", "pct": "% of time", "state": ""})
        fig.update_traces(marker_line_color="white", marker_line_width=1.5,
                          hovertemplate="%{x}:00<br>%{y:.1f} %<extra>%{fullData.name}</extra>")
        fig.update_layout(height=360, xaxis=dict(dtick=2), yaxis=dict(range=[0, 100]))
        plot(fig)
    with c2:
        section("Utilisation heatmap", "Share of observed time running loaded (%), weekday × hour")
        hm = data.heatmap(*f.key)
        fig = go.Figure(go.Heatmap(z=hm.values, x=[f"{h:02d}" for h in hm.columns], y=hm.index,
                                   colorscale=[[i / (len(SEQ_BLUE) - 1), c] for i, c in enumerate(SEQ_BLUE)],
                                   zmin=0, zmax=100, xgap=2, ygap=2, colorbar=dict(title="%", thickness=12),
                                   hovertemplate="%{y} %{x}:00<br>loaded %{z:.0f} %<extra></extra>"))
        fig.update_layout(height=360, yaxis=dict(autorange="reversed"), xaxis_title="Hour of day")
        plot(fig)
    starts = ep.loc[ep["is_interruption"], "start"].dt.hour.value_counts().sort_index()
    fig = px.bar(x=starts.index, y=starts.values, labels={"x": "Hour of day", "y": "Interruptions started"})
    fig.update_traces(marker_color="#8a8f98", marker_line_width=0)
    fig.update_layout(height=240, title="When do interruptions start?", xaxis=dict(dtick=1))
    plot(fig)
    top3 = sorted(starts.nlargest(3).index.tolist())
    insight(f"Interruptions start most often at {', '.join(f'{h:02d}:00' for h in top3)}. Without a shift calendar the data cannot "
            "say whether these are planned (handover, cleaning) or unplanned; matching them with the shift log is the next step.",
            "Reading the pattern")

with tab4:
    sl = data.speed_load(*f.key)
    c1, c2 = st.columns(2)
    with c1:
        section("Running belt speed", "Daily median while running (m/s)")
        fig = px.line(sl, x="date", y="median_speed_ms", color="system", color_discrete_map=system_color_map(f.systems), category_orders=cat_order(f),
                      labels={"date": "", "median_speed_ms": "m/s", "system": "System"}, markers=False)
        fig.update_traces(line_width=2, connectgaps=False)
        fig.update_layout(height=300, hovermode="x unified")
        plot(fig)
    with c2:
        section("Belt linear loading", "Daily median of flow ÷ speed while loaded (g of material per metre of belt)")
        fig = px.line(sl.assign(g_m=sl["median_load_kg_m"] * 1000), x="date", y="g_m", color="system",
                      color_discrete_map=system_color_map(f.systems), category_orders=cat_order(f), labels={"date": "", "g_m": "g / m", "system": "System"})
        fig.update_traces(line_width=2, connectgaps=False)
        fig.update_layout(height=300, hovermode="x unified")
        plot(fig)
    reg = analysis.speed_regimes(sl.dropna(subset=["median_speed_ms"]))
    reg["from"], reg["to"] = reg["from"].dt.date, reg["to"].dt.date
    section("Detected speed regimes", "Lasting changes of the running speed (> 0.10 m/s for ≥ 3 days)")
    st.dataframe(reg, hide_index=True, column_config={"speed_ms": st.column_config.NumberColumn("Median speed (m/s)", format="%.2f")})
    section("Empty running per day", "Hours the belt moved without material: the main energy-saving lever")
    fig = px.bar(da[da["has_data"]], x="date", y="empty_h", color="system", color_discrete_map=system_color_map(f.systems), category_orders=cat_order(f),
                 barmode="group", labels={"date": "", "empty_h": "hours empty", "system": "System"})
    fig.update_traces(marker_line_width=0)
    fig.update_layout(height=280)
    plot(fig)
