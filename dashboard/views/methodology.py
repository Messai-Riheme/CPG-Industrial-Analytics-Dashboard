import streamlit as st

from dashboard import data
from dashboard.components import back_to_quality, section
from src import config

f = st.session_state["filters"]
back_to_quality()

section("Industrial context")
st.markdown("""
The source system (“Energy Save – Statistiques / Rapports – Historique”) logs each **belt scale** about once a minute:

| Channel | Label in export | Meaning | Used as |
|---|---|---|---|
| **DB** | `DB (T/h)` | *Débit*: instantaneous mass flow on the belt | flow signal (converted to t/h) |
| **VT** | `VT (m/s)` | *Vitesse*: belt speed | running / stopped detection |
| **PC** | `PC (T)` | *Poids cumulé*: totaliser (cumulative mass) | reference for production |

Three weighing systems are present: **A** (Oct 2025 – Mar 2026), **B** (1–18 Oct 2025, then 9 Dec 2025 – Feb 2026, after a
reconfiguration) and **300A** (9–26 Dec 2025, a *filtered* export with its own counter).
""")

section("Processing pipeline")
steps = [("1", "Ingest", "12 raw exports (CSV of Excel sheets), preserved unchanged; header detection, typing, SHA-256 duplicate-file check"),
         ("2", "Harmonise units", "Per-file mass balance ΔPC ÷ ∫DB·dt selects the unit profile; everything converted to t, t/h, m/s"),
         ("3", "Clean & flag", "Chronological order, duplicate timestamps, logging gaps, sensor errors and unusual patterns: flagged, never deleted"),
         ("4", "Attribute time", "Each sample holds until the next one, capped at 5 min; the rest is explicit 'No data'"),
         ("5", "Classify states", "Running loaded / running empty / stopped from belt-scale physics (speed and flow thresholds)"),
         ("6", "Build episodes", "Continuous runs, stops (with duration class, censoring) and gaps"),
         ("7", "Compute KPIs", "Daily → weekly → monthly production, utilisation, interruptions, completeness, SPC limits"),
         ("8", "Decide", "Interactive dashboards, generated findings, exports and reports")]
for row in (steps[:4], steps[4:]):
    cols = st.columns(4)
    for c, (n, t, d) in zip(cols, row):
        c.markdown(f'<div class="step"><h4><span>{n} ·</span> {t}</h4><p>{d}</p></div>',
                   unsafe_allow_html=True)
    st.write("")

section("Key methodological decisions")
st.markdown(f"""
1. **Production comes from the totaliser, not from the flow.** The counter is the instrument's own integration and keeps
   counting during logging gaps. Per-sample increments (ΔPC) are summed per day/week/month. Counter segments restart when
   the unit profile changes or the counter goes backwards, so a reset is never counted as negative production.
2. **Units are inferred from the data itself.** For each file the ratio ΔPC ÷ ∫DB·dt is computed and matched to the closest
   known profile: *t & kg/s* (ratio 3.6) or *kg & kg/h* (ratio 1.0). See *Data quality → Unit harmonisation* for the evidence.
3. **Time attribution is capped.** A sample represents the time until the next one, at most **{config.MAX_ATTRIBUTION_S // 60} min**.
   Anything longer is *No data*: never assumed to be running or stopped.
4. **Operating states follow belt-scale physics** (flow = linear load × speed). Flow with a belt at rest occurs in only one record
   out of 392,821 (a negative-speed sensor error), which supports the rules:
   - *Stopped*: speed < **{config.RUNNING_MIN_SPEED} m/s**
   - *Running empty*: speed ≥ {config.RUNNING_MIN_SPEED} m/s and flow < **{config.LOADED_MIN_FLOW_TPH} t/h**
     (raw readings of 0.01 while running are zero drift)
   - *Running loaded*: speed ≥ {config.RUNNING_MIN_SPEED} m/s and flow ≥ {config.LOADED_MIN_FLOW_TPH} t/h
5. **A zero is not automatically downtime.** “Stopped” means the belt is at rest. Without a shift or maintenance calendar,
   planned and unplanned stops cannot be separated, so the app reports *belt stopped time* and *interruptions*, not OEE availability.
6. **No record is deleted.** Problems are flagged. Physically impossible values (negative speed) are corrected in working
   columns, with the measured value kept. Plausible-but-unusual behaviour (pulses, speed jumps, surges) is kept and flagged.
""")

section("KPI definitions")
st.markdown(f"""
| KPI | Formula | Note |
|---|---|---|
| Production (t) | Σ ΔPC | per counter segment; increments after a gap are flagged |
| Flow-integrated mass (t) | Σ flow × duration | independent estimate at minute resolution |
| Mass-balance ratio | production ÷ flow-integrated mass | ≈ 1 when units and data are consistent |
| Average flow when loaded (t/h) | Σ(flow × duration ∣ loaded) ÷ loaded hours | |
| Max flow / P99 flow (t/h) | max / 99th percentile of loaded flow | P99 is robust to single pulses |
| Operating time (h) | loaded h + empty h | |
| Utilisation (%) | loaded h ÷ (loaded + empty + stopped) h | share of observed time producing |
| Empty running (%) | empty h ÷ operating h | energy-saving lever |
| Interruptions | stopped episodes ≥ {config.INTERRUPTION_MIN_S // 60} min following a running episode | episodes break at data gaps |
| MTBI (h) | operating h ÷ interruptions | mean time between interruptions |
| Completeness (%) | covered h ÷ (24 h × days with an export) | days without any export are excluded |
| Linear belt loading (g/m) | (flow in kg/s ÷ speed in m/s) × 1000 | material per metre of belt |
| Daily-production control limits | mean ± 2.66 × average moving range | XmR chart, days with ≥ 90 % coverage |
""")

section("Sensitivity of the ‘loaded’ threshold", "How results change with the flow threshold (current filters)")
if f.systems:
    sens = data.threshold_sensitivity(*f.key)
    st.dataframe(sens, hide_index=True, use_container_width=True, column_config={
        "threshold_tph": st.column_config.NumberColumn("Threshold (t/h)", format="%.2f"),
        "loaded_h": st.column_config.NumberColumn("Loaded h", format="%.0f"),
        "empty_h": st.column_config.NumberColumn("Empty h", format="%.0f"),
        "stopped_h": st.column_config.NumberColumn("Stopped h", format="%.0f"),
        "utilisation_pct": st.column_config.NumberColumn("Utilisation %", format="%.1f"),
        "empty_running_pct": st.column_config.NumberColumn("Empty running %", format="%.1f"),
        "flow_mass_captured_pct": st.column_config.NumberColumn("% of flow mass in 'loaded'", format="%.1f")})
    st.caption("Stopped time does not depend on this threshold. The chosen value keeps almost all integrated flow inside the "
               "'loaded' state while excluding zero-drift readings.")

section("Why no machine-learning model?")
st.markdown("""
The data has three signals, five to six months per system, and no labels (no failure log, no shift plan, no energy
meter). A forecasting or classification model would have nothing to learn that the physics-based rules and robust
statistics do not already capture, and it would be harder to explain to operators. The approach favours **transparent rules,
mass-balance reconciliation and statistical process control**. If maintenance logs, shift calendars or power readings
become available, supervised stop-cause classification and energy modelling become worthwhile next steps.
""")

section("Limitations")
st.markdown("""
- The DB unit (kg/s) is **inferred** from consistent mass balances; it should be confirmed against the scale configuration.
- Production booked after long gaps is correct in total but cannot be placed at the right hour.
- System 300A is a *filtered* export over 18 days with a 111 h gap: comparisons with A and B should be read with care.
- System B has no export between 18 Oct and 9 Dec 2025, and its counter was reconfigured in between.
- Stop causes and planned vs unplanned stops are not in the data.
- The totaliser resolution (1 t) makes single-day mass balances noisy; weekly or monthly balances are reliable.
""")
