import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard import data, insights
from dashboard.components import (card, cat_order, delta_chip, findings_grid, fmt, kpi_grid, plot, require_selection,
                                  section, sparkline, system_color_map, to_excel)
from dashboard.theme import ACCENT, GOOD, STATE_COLORS, SYSTEM_COLORS, WARN
from src import config

f = st.session_state["filters"]
if not require_selection(f):
    st.stop()
k = data.summary(*f.key)
if not k["kpi_records"]:
    st.info("No measurements for these systems in the selected period.")
    st.stop()

# ----------------------------------------------------------------- comparison with the preceding window
# Shown only when the data covers an equally long window just before the selection (never for the full period).
b = data.load_bundle()
min_d = b.df.loc[b.df["use_for_kpi"], "ts"].min().date()
pw = data.previous_window(f.start, f.end, min_d)
p = data.summary(pw[0], pw[1], f.systems) if pw else None
if p is not None and not p["kpi_records"]:
    p = None
n_days = data.system_days(*f.key)
p_days = data.system_days(pw[0], pw[1], f.systems) if p else 0
vs = f" · vs {pw[0]:%d %b} – {pw[1]:%d %b}" if p else ""


def chip(curr, prev, good_up, kind="pct"):
    return delta_chip(curr, prev, good_up, kind) if p is not None else ""


ds = data.daily_series(*f.key)
int_rate = k["interruptions"] / n_days if n_days else float("nan")
p_int_rate = p["interruptions"] / p_days if p and p_days else None

kpi_grid([
    {"label": "Production", "value": fmt(k["production_t"], 1), "unit": "t",
     "delta": chip(k["avg_daily_production_t"], p and p["avg_daily_production_t"], True),
     "note": f"{fmt(k['avg_daily_production_t'], 2)} t/day{vs}",
     "spark": sparkline(ds["production_t"].tail(90), ACCENT)},
    {"label": "Utilisation", "value": fmt(k["utilisation_pct"], 1), "unit": "%",
     "delta": chip(k["utilisation_pct"], p and p["utilisation_pct"], True, "pp"),
     "note": "loaded time ÷ observed time", "spark": sparkline(ds["utilisation_pct"].tail(90), GOOD)},
    {"label": "Empty running", "value": fmt(k["empty_running_pct"], 1), "unit": "%",
     "tone": "warn" if k["empty_running_pct"] > 15 else "good",
     "delta": chip(k["empty_running_pct"], p and p["empty_running_pct"], False, "pp"),
     "note": f"{fmt(k['empty_h'], 0)} h belt moving without load", "spark": sparkline(ds["empty_running_pct"].tail(90), WARN)},
    {"label": "Interruptions", "value": fmt(k["interruptions"]),
     "delta": chip(int_rate, p_int_rate, False),
     "note": f"{fmt(int_rate, 1)} per system-day · stops ≥ 2 min",
     "spark": sparkline(ds["interruptions"].tail(90), "#667085")},
])
st.write("")
kpi_grid([
    {"label": "Avg flow when loaded", "value": fmt(k["avg_flow_loaded_tph"], 2), "unit": "t/h",
     "delta": chip(k["avg_flow_loaded_tph"], p and p["avg_flow_loaded_tph"], True), "note": f"P99 {fmt(k['p99_flow_tph'], 2)} t/h"},
    {"label": "Mean time between interruptions", "value": fmt(k["mtbi_h"], 1), "unit": "h",
     "delta": chip(k["mtbi_h"], p and p["mtbi_h"], True), "note": "operating hours per stop"},
    {"label": "Stops longer than 2 h", "value": fmt(k["long_stops"]),
     "note": f"median stop {fmt(k['median_stop_min'], 0)} min"},
    {"label": "Data completeness", "value": fmt(k["completeness_pct"], 1), "unit": "%",
     "tone": "good" if k["completeness_pct"] >= 95 else "warn",
     "delta": chip(k["completeness_pct"], p and p["completeness_pct"], True, "pp"), "note": f"{fmt(k['no_data_h'], 0)} h without data"},
], compact=True)
st.write("")

# ----------------------------------------------------------------- trend + time split
c1, c2 = st.columns([1.8, 1], gap="medium")
with c1:
    with card("Production trend", "t from totaliser counters · daily bars, 7-day mean lines"):
        gran = st.segmented_control("Granularity", ["Daily", "Monthly"], default="Daily", key="exec_gran",
                                    label_visibility="collapsed") or "Daily"
        if gran == "Monthly":
            m = data.periods(*f.key, "M")
            fig = px.bar(m, x="period", y="production_t", color="system", barmode="group",
                         color_discrete_map=system_color_map(f.systems), category_orders=cat_order(f),
                         labels={"period": "", "production_t": "t / month", "system": ""},
                         custom_data=["days", "completeness_pct"])
            fig.update_traces(marker_line_width=0, hovertemplate="%{x|%b %Y}<br>%{y:.1f} t<br>%{customdata[0]} days · "
                              "%{customdata[1]:.0f} % covered<extra>System %{fullData.name}</extra>")
            fig.update_layout(xaxis=dict(dtick="M1", tickformat="%b %Y"), bargap=0.35)
        else:
            _, _, dfull = data.filtered(*f.key)
            d = dfull.sort_values("date")
            fig = go.Figure()
            for s in f.systems:
                x = d[d["system"] == s]
                if x.empty:
                    continue
                col = SYSTEM_COLORS[s]
                fig.add_bar(x=x["date"], y=x["production_t"], marker_color=col, opacity=0.25, marker_line_width=0,
                            showlegend=False, hovertemplate="%{x|%d %b %Y}<br>%{y:.1f} t<extra>System " + s + "</extra>")
                roll = x.set_index("date")["production_t"].rolling("7D", min_periods=4).mean()
                fig.add_scatter(x=roll.index, y=roll.values, name=f"System {s}", mode="lines",
                                connectgaps=False, line=dict(color=col, width=2),
                                hovertemplate="%{x|%d %b %Y}<br>7-day mean %{y:.2f} t<extra>System " + s + "</extra>")
            fig.update_layout(barmode="overlay", yaxis_title="t / day")
        plot(fig, 330, key="exec_trend", framed=False)
with c2:
    with card("Time by operating state", "share of calendar time"):
        by = data.summary_by_system(*f.key)
        long = by.melt(id_vars="system", value_vars=["loaded_h", "empty_h", "stopped_h", "no_data_h"],
                       var_name="state", value_name="hours")
        long["state"] = long["state"].map({"loaded_h": config.STATE_LOADED, "empty_h": config.STATE_EMPTY,
                                           "stopped_h": config.STATE_STOPPED, "no_data_h": config.STATE_NODATA})
        long["pct"] = 100 * long["hours"] / long.groupby("system")["hours"].transform("sum")
        long["system"] = "System " + long["system"]
        fig = px.bar(long, y="system", x="pct", color="state", orientation="h", color_discrete_map=STATE_COLORS,
                     category_orders={"state": config.STATES,
                                      "system": ["System " + s for s in f.systems]},
                     custom_data=["hours"], labels={"pct": "% of time", "system": "", "state": ""})
        fig.update_traces(hovertemplate="%{fullData.name}<br>%{x:.1f} % · %{customdata[0]:.0f} h<extra></extra>",
                          marker_line_color="white", marker_line_width=2)
        fig.update_layout(barmode="stack", bargap=0.45, xaxis=dict(range=[0, 100], ticksuffix=" %", title=None),
                          yaxis=dict(autorange="reversed"),
                          legend=dict(orientation="h", x=0, y=-0.12, yanchor="top"), margin=dict(t=8, b=8))
        plot(fig, 376, key="exec_states", framed=False)

# ----------------------------------------------------------------- decision points
section("Decision points", "Generated from the filtered data; they update with every filter change")
items = sorted(insights.generate(*f.key), key=lambda x: not x["warn"])
findings_grid(items[:4])
if len(items) > 4:
    with st.expander(f"Show {len(items) - 4} more findings"):
        findings_grid(items[4:])

# ----------------------------------------------------------------- by system
section("Performance by system")
by = data.summary_by_system(*f.key)
show = by[["system", "production_t", "avg_daily_production_t", "avg_flow_loaded_tph", "max_flow_tph", "loaded_h", "empty_h",
           "stopped_h", "utilisation_pct", "empty_running_pct", "interruptions", "mtbi_h", "median_stop_min",
           "mass_balance_ratio", "completeness_pct"]]
st.dataframe(show, hide_index=True, use_container_width=True, column_config={
    "system": "System", "production_t": st.column_config.NumberColumn("Production (t)", format="%.1f"),
    "avg_daily_production_t": st.column_config.NumberColumn("Avg t/day", format="%.2f"),
    "avg_flow_loaded_tph": st.column_config.NumberColumn("Avg flow loaded (t/h)", format="%.3f"),
    "max_flow_tph": st.column_config.NumberColumn("Max flow (t/h)", format="%.2f"),
    "loaded_h": st.column_config.NumberColumn("Loaded (h)", format="%.0f"),
    "empty_h": st.column_config.NumberColumn("Empty (h)", format="%.0f"),
    "stopped_h": st.column_config.NumberColumn("Stopped (h)", format="%.0f"),
    "utilisation_pct": st.column_config.ProgressColumn("Utilisation", format="%.1f %%", min_value=0, max_value=100),
    "empty_running_pct": st.column_config.NumberColumn("Empty running %", format="%.1f"),
    "interruptions": "Interruptions", "mtbi_h": st.column_config.NumberColumn("MTBI (h)", format="%.1f"),
    "median_stop_min": st.column_config.NumberColumn("Median stop (min)", format="%.0f"),
    "mass_balance_ratio": st.column_config.NumberColumn("Mass balance", format="%.2f"),
    "completeness_pct": st.column_config.NumberColumn("Completeness %", format="%.1f"),
})
st.download_button("Export KPI workbook", to_excel({"kpis_by_system": show, "monthly": data.periods(*f.key, "M"),
                                                    "daily": data.periods(*f.key, "D")}),
                   "cpg_kpis.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                   icon=":material/download:")
