from datetime import timedelta

import pandas as pd
import streamlit as st
from plotly.subplots import make_subplots

from dashboard import data
from dashboard.components import plot, download_buttons, require_selection, section
from dashboard.theme import CRITICAL, STATE_COLORS, SYSTEM_COLORS
from src import config

f = st.session_state["filters"]
if not require_selection(f):
    st.stop()
df, ep, da = data.filtered(*f.key)
if df.empty:
    st.info("No data in the selection.")
    st.stop()

c1, c2, c3 = st.columns([1, 2, 1])
system = c1.selectbox("System", f.systems)
d_sys = df[(df["system"] == system) & df["use_for_kpi"]]
if d_sys.empty:
    st.info("No data for this system in the selection.")
    st.stop()
dmin, dmax = d_sys["ts"].min().date(), d_sys["ts"].max().date()
rng = c2.slider("Window", min_value=dmin, max_value=dmax, value=(max(dmin, dmax - timedelta(days=2)), dmax),
                format="DD MMM YYYY")
res = c3.selectbox("Resolution", ["Raw (1 min)", "5 min", "Hourly"], index=0 if (rng[1] - rng[0]).days <= 3 else 2)
w = d_sys[(d_sys["ts"] >= pd.Timestamp(rng[0])) & (d_sys["ts"] < pd.Timestamp(rng[1]) + pd.Timedelta(days=1))]
if (rng[1] - rng[0]).days > 10 and res == "Raw (1 min)":
    st.caption("Large window at raw resolution: switched to 5 min for responsiveness.")
    res = "5 min"

if res == "Raw (1 min)":
    pdat = w.set_index("ts")
else:
    rule = "5min" if res == "5 min" else "1h"
    pdat = w.set_index("ts").resample(rule).agg({"flow_tph": "mean", "speed_ms": "mean", "pc_t": "last",
                                                 "flag_anomaly": "max", "state": lambda s: s.mode().iat[0] if len(s) else None})

col = SYSTEM_COLORS[system]
fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.06,
                    subplot_titles=("Flow (t/h)", "Belt speed (m/s)", "Totaliser (t)"))
fig.add_scatter(x=pdat.index, y=pdat["flow_tph"], mode="lines", line=dict(color=col, width=1.5), name="Flow", row=1, col=1,
                hovertemplate="%{x|%d %b %H:%M}<br>%{y:.3f} t/h<extra></extra>")
fig.add_scatter(x=pdat.index, y=pdat["speed_ms"], mode="lines", line=dict(color="#1757ac", width=1.5), name="Speed", row=2, col=1,
                hovertemplate="%{x|%d %b %H:%M}<br>%{y:.2f} m/s<extra></extra>")
fig.add_scatter(x=pdat.index, y=pdat["pc_t"], mode="lines", line=dict(color="#0e3d7e", width=2, shape="hv"), name="Counter", row=3, col=1,
                hovertemplate="%{x|%d %b %H:%M}<br>%{y:,.2f} t<extra></extra>")
flags = pdat[pdat["flag_anomaly"].astype(bool)]
if len(flags):
    fig.add_scatter(x=flags.index, y=flags["flow_tph"], mode="markers", name="Flagged", row=1, col=1,
                    marker=dict(size=9, color="rgba(0,0,0,0)", line=dict(color=CRITICAL, width=2)))
# State band under the chart: shaded rectangles per episode
e = ep[(ep["system"] == system) & (ep["end"] >= pd.Timestamp(rng[0])) & (ep["start"] < pd.Timestamp(rng[1]) + pd.Timedelta(days=1))]
for _, r in e[e["state"] != config.STATE_LOADED].iterrows():
    fig.add_vrect(x0=r["start"], x1=r["end"], fillcolor=STATE_COLORS[r["state"]], opacity=0.18, line_width=0, layer="below")
fig.update_layout(height=620, showlegend=False, hovermode="x unified")
fig.update_yaxes(rangemode="tozero", row=1, col=1)
plot(fig)
st.markdown("<div class='note'>Background shading: "
            f"<span class='legend-chip' style='background:{STATE_COLORS[config.STATE_EMPTY]}'></span>running empty &nbsp; "
            f"<span class='legend-chip' style='background:{STATE_COLORS[config.STATE_STOPPED]}'></span>stopped &nbsp; "
            f"<span class='legend-chip' style='background:{STATE_COLORS[config.STATE_NODATA]}'></span>no data &nbsp; "
            "unshaded = running loaded · red rings = flagged samples</div>", unsafe_allow_html=True)

section("Records", "Cleaned measurements for the window; filter by state or flags, then export")
c1, c2 = st.columns(2)
states = c1.multiselect("States", config.STATES[:3], default=config.STATES[:3])
only_flags = c2.toggle("Only flagged records", value=False)
t = w[w["state"].isin(states)]
if only_flags:
    t = t[t["flag_anomaly"]]
cols = ["ts", "source_file", "row_no", "db_raw", "vt_raw", "pc_raw", "flow_tph", "speed_ms", "pc_t", "d_pc_t", "state",
        "duration_s", "flag_anomaly", "flag_speed_jump", "flag_flow_pulse", "flag_flow_surge", "flag_speed_negative", "flag_pc_after_gap"]
st.dataframe(t[cols], hide_index=True, use_container_width=True, height=360,
             column_config={"ts": st.column_config.DatetimeColumn("Timestamp", format="DD MMM YYYY HH:mm:ss"),
                            "db_raw": "DB raw", "vt_raw": "VT raw", "pc_raw": "PC raw",
                            "flow_tph": st.column_config.NumberColumn("Flow (t/h)", format="%.3f"),
                            "speed_ms": st.column_config.NumberColumn("Speed (m/s)", format="%.2f"),
                            "pc_t": st.column_config.NumberColumn("Counter (t)", format="%.2f"),
                            "d_pc_t": st.column_config.NumberColumn("Δ counter (t)", format="%.2f")})
st.caption(f"{len(t):,} records")
download_buttons(f"measurements_{system}_{rng[0]}_{rng[1]}", t[cols], "exp_dl", excel=len(t) <= 100_000)

section("Daily KPI table", "All selected systems and dates")
dt = da[da["has_data"]].drop(columns=["has_data"])
st.dataframe(dt, hide_index=True, use_container_width=True, height=300)
download_buttons("daily_kpis", dt, "daily_dl")
