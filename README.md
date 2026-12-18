# CPG Industrial Analytics Dashboard

**Industrial data analytics and decision-support application for conveyor belt-scale monitoring:
production KPIs, operating-state analysis, data-quality assessment and interactive dashboards.**

Raw minute-level logs from three industrial belt scales (mass flow, belt speed and a cumulative tonnage counter,
six months, 392,821 records) are turned into verified production figures, operating-state intelligence, documented
data quality and a local web application for monitoring and decision support.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-2.2-150458?logo=pandas&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.44-FF4B4B?logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-charts-3F4F75?logo=plotly&logoColor=white)
![Tests](https://img.shields.io/badge/tests-66%20passing-2ea44f)

![Executive dashboard](docs/screenshots/01_executive.png)

> **Data confidentiality.** The industrial exports belong to the company and are **not** included in this repository
> (`data/raw/` and `data/processed/` are git-ignored). The figures and screenshots shown here come from the author's
> local run on that data.

---

## Contents

1. [Industrial context](#1-industrial-context)
2. [Business objectives](#2-business-objectives)
3. [Data preparation](#3-data-preparation)
4. [Data quality](#4-data-quality)
5. [KPI analysis](#5-kpi-analysis)
6. [Main findings](#6-main-findings)
7. [Interactive dashboards](#7-interactive-dashboards)
8. [Decision-support capabilities](#8-decision-support-capabilities)
9. [Technical architecture](#9-technical-architecture)
10. [Skills demonstrated](#10-skills-demonstrated)
11. [Run it locally](#11-run-it-locally)
12. [Limitations and next steps](#12-limitations-and-next-steps)

---

## 1. Industrial context

Material is carried on conveyor belts equipped with **belt scales**. The site's supervision tool
(“Energy Save – Statistiques / Rapports – Historique”) exports one record per minute for each scale:

| Column | Meaning | Verified behaviour |
|---|---|---|
| `Date` | timestamp | regular 60 s logging, extra event records, some gaps |
| `DB (T/h)` | *Débit*, instantaneous mass flow | **numerically kg/s** in the current configuration (see §3) |
| `VT (m/s)` | *Vitesse*, belt speed | 0 when the belt is at rest |
| `PC (T)` | *Poids cumulé*, totaliser | integer counter (1 t steps; 10 kg steps in B's legacy configuration) |

Three weighing systems are covered: **A** (Oct 2025 – Mar 2026), **B** (1–18 Oct 2025, then 9 Dec 2025 – Feb 2026
after a reconfiguration) and **300A** (9–26 Dec 2025, a *filtered* export with its own counter).

## 2. Business objectives

1. Establish **trustworthy production figures** and prove their consistency.
2. Describe **how the belts are actually used**: running loaded, running empty, stopped, or not observed.
3. Quantify **data quality**: coverage, gaps, duplicates, anomalies and unit consistency.
4. Surface **decision levers** for production, maintenance and energy management, in an application that
   operations and management can use without writing code.

## 3. Data preparation

| | |
|---|---|
| Source files | 12 CSV exports of Excel sheets (1 byte-identical duplicate detected by SHA-256 and skipped) |
| Records | 392,821 |
| Period | 1 Oct 2025 – 31 Mar 2026 |
| Missing values / unparsable dates / duplicate rows | 0 / 0 / 0 |
| Logging | 60 s median interval; 624 logger gaps > 5 min, 8 gaps between monthly exports |

```
raw exports ─▶ load & validate ─▶ infer unit profile ─▶ clean & flag ─▶ attribute time ─▶ classify states
                                     (mass balance)        (no deletion)    (≤ 5 min/sample)   (belt-scale physics)
          ─▶ episodes (runs, stops, gaps) ─▶ KPIs & statistics ─▶ Streamlit application + generated reports
```

**Key decisions**

- **Production = totaliser increments (ΔPC).** The counter keeps counting during logging gaps, so tonnage stays
  complete. Counter segments restart on a reset or a unit change, so resets never count as negative production.
- **Units are inferred from the data itself.** For each file, ΔPC ÷ ∫DB·dt is computed:
  - ≈ 3.6 (3.37–3.81 on files without long gaps) → PC in t, DB in **kg/s** (×3.6 → t/h);
  - 1.00 for B's October 2025 export → PC in kg, DB in kg/h.

  After conversion, B's median loaded flow is the same before and after its reconfiguration, which independently
  confirms both conversions.
- **Operating states follow belt-scale physics** (flow = linear load × speed; flow with the belt at rest occurs in
  1 of 392,821 records): *Stopped* if speed < 0.3 m/s; *Running empty* if speed ≥ 0.3 m/s and flow < 0.05 t/h;
  *Running loaded* otherwise. Time not covered by a sample (more than 5 min after it) is **No data** and is never guessed.
- **A zero is not automatically downtime.** “Running empty” (belt moving, no material) is a distinct state. Without a
  shift or maintenance log, planned and unplanned stops cannot be separated, so the application reports *belt stopped
  time* and *interruptions* rather than an OEE availability.
- **No record is deleted.** Sensor errors (negative speed) are corrected in a working column with the measured value
  kept. Plausible but unusual behaviour (isolated speed jumps, flow pulses, flow surges) is kept and flagged.
- **No machine-learning model, on purpose.** Three unlabelled signals over a few months do not justify one. Physics
  rules, mass-balance reconciliation and statistical process control (XmR) are more accurate and explainable here.

## 4. Data quality

Every figure in the application can be traced back to its data coverage:

- **Coverage calendar** per system and day, with days without any export shown as unknown rather than 0 %.
- **Gaps by type**: logger gaps inside an export vs gaps between monthly exports, with the longest gaps listed.
- **Unit-harmonisation evidence**: per-file mass-balance ratios that justify the kg/s → t/h conversion.
- **Anomaly flags** by family (sensor error, speed jump, flow pulse, flow surge) and the flagged records, exportable.
- **File inventory and raw structural checks**, including the duplicate file.

Overall completeness is 93.5 %; 531 records (0.14 %) are flagged. 117 t were booked on the first sample after a gap,
so tonnage stays complete even where the minute signals are missing. A generated report is available in
[`reports/data_quality_report.md`](reports/data_quality_report.md).

## 5. KPI analysis

| KPI | Formula |
|---|---|
| Production (t) | Σ ΔPC |
| Flow-integrated mass (t) | Σ flow × duration |
| Mass-balance ratio | production ÷ flow-integrated mass |
| Avg flow when loaded (t/h) | Σ(flow × duration ∣ loaded) ÷ loaded h |
| Max / P99 flow (t/h) | max / 99th percentile of loaded flow |
| Operating time (h) | loaded h + empty h |
| Utilisation (%) | loaded h ÷ (loaded + empty + stopped) h |
| Empty running (%) | empty h ÷ operating h |
| Interruptions | stops ≥ 2 min that follow a running episode |
| MTBI (h) | operating h ÷ interruptions |
| Completeness (%) | covered h ÷ (24 h × days with an export) |
| Belt linear loading (g/m) | flow (kg/s) ÷ speed (m/s) × 1000 |
| Control limits | mean ± 2.66 × average moving range of daily production |

All thresholds live in [`src/config.py`](src/config.py). The Methodology page shows a live sensitivity analysis of the
“loaded” threshold.

## 6. Main findings

Full dataset, all generated by the pipeline (no value entered by hand):

| System | Production | Mass balance | Utilisation | Empty running | Interruptions | Median stop |
|---|---:|---:|---:|---:|---:|---:|
| A | 616.0 t | 1.15 | 48.2 % | 25.9 % | 862 | 26 min |
| B | 333.8 t | 1.00 | 59.6 % | 9.3 % | 869 | 11 min |
| 300A | 77.0 t | 1.23 | 62.2 % | 27.4 % | 17 | 68 min |

1. **Production figures are reliable.** 1,026.8 t were measured. Monthly mass balances are within ±10 % for every
   month with ≥ 95 % coverage; deviations match logging gaps (A December 2025, 300A).
2. **Empty running is the main energy lever.** The belts ran empty for 893 h (20.3 % of running time). In November
   2025, system A ran empty for 62 % of its running time (279 h) with a utilisation of 25 %.
3. **Long stops dominate lost time.** Stops longer than 2 h are 229 events but 70 % of stopped hours.
4. **System B: reliability signal.** Interruptions rose from 6.3/day (Jan 2026) to 14.1/day (Feb 2026), 77 % of them
   shorter than 30 min, along with 440 isolated speed jumps. The drive and speed sensor are worth a check.
5. **Speed increase without throughput gain.** System A went from 1.44 m/s to 1.89 m/s and then 2.04 m/s in March 2026
   while median loaded flow stayed about 0.22–0.25 t/h. Belt loading fell from 49 to 34 g/m: more energy and wear
   for the same tonnage.
6. **Daily rhythm.** Interruptions start most often at 06:00, 14:00 and 22:00, consistent with 8-hour shift changes
   (to be confirmed with operations).
7. **A and B are independent lines.** Their daily production is not correlated (r = 0.12, p = 0.29, 81 days).
8. **SPC signals.** Out-of-control days: A on 17 and 21 Dec 2025 (high), B on 19 Feb 2026 (zero output on a fully
   covered day).

Details: [`reports/analytical_report.md`](reports/analytical_report.md).

## 7. Interactive dashboards

The sidebar holds the monitoring and analysis pages. A global filter bar (weighing systems, period presets or a
custom date range) sits under every page header and keeps its state across pages; KPIs, charts and findings are
recomputed for the current selection.

| Page | Content |
|---|---|
| **Executive Dashboard** | 4 primary KPI cards with sparklines and a comparison with the preceding window of equal length (shown only when the data covers it), 4 secondary KPIs, production trend (daily / monthly), time split by operating state, decision points, KPI table by system, Excel workbook export |
| **Production Analysis** | Daily / weekly / monthly tonnage, cumulative counters, flow distribution, hourly profile, mass balance, XmR control chart, A vs B comparison |
| **Operational Performance** | Operating-state timeline, hours per state, stop classes, interruption trend, longest stops, hour × weekday heatmap, speed regimes, belt loading |
| **Data Quality** | Coverage calendar, gaps by type, unit-harmonisation evidence, anomaly flags, file inventory, raw checks |
| **Data Explorer** | Minute-level flow / speed / counter with state shading and flags, filterable records, CSV / Excel export |
| Methodology *(linked from Data Quality)* | Pipeline, rules, KPI formulas, threshold sensitivity, limitations |
| Data Diagnostics *(linked from Data Quality)* | Last processing run, record and file counts, processed outputs, unit profiles, cache reset and pipeline re-run |

| Production Analysis | Operational Performance |
|---|---|
| ![Production Analysis](docs/screenshots/02_production.png) | ![Operational Performance](docs/screenshots/03_operations.png) |
| **Data Quality** | **Data Explorer** |
| ![Data Quality](docs/screenshots/04_quality.png) | ![Data Explorer](docs/screenshots/05_explorer.png) |
| **Methodology** | **Data Diagnostics** |
| ![Methodology](docs/screenshots/06_methodology.png) | ![Data Diagnostics](docs/screenshots/07_diagnostics.png) |

## 8. Decision-support capabilities

- **Decision points generated from the data**: energy-saving lever (empty running), unusual months, reliability
  signals (interruption rate changes), speed set-point changes; they update with every filter change.
- **Comparisons with the previous period** on the executive KPIs, so a manager sees direction as well as level.
- **Statistical process control** to separate normal day-to-day variation from days that need an explanation.
- **Drill-down to the minute** in the Data Explorer, from any KPI to the underlying signals and flags.
- **Exports** (CSV and Excel) of KPI tables, periods, flagged records and filtered measurements for reporting.
- **Transparent trust indicators**: completeness, mass balance and flags are shown next to the KPIs they qualify.

## 9. Technical architecture

```
.
├── app.py                    # Streamlit shell: navigation, page header, global filter bar
├── assets/                   # logo and favicon (SVG)
├── src/                      # Pure-Python analytics core (no Streamlit dependency)
│   ├── config.py             # paths, unit profiles, thresholds (single source of truth)
│   ├── data_loading.py       # discovery, header detection, parsing, SHA-256 duplicate files
│   ├── data_validation.py    # unit-profile inference (mass balance), raw quality checks
│   ├── data_cleaning.py      # units, ordering, duplicates, gaps, counter segments, flags
│   ├── operations.py         # operating states, episodes (runs / stops / gaps)
│   ├── kpi_calculation.py    # KPI formulas, daily / weekly / monthly tables
│   ├── analysis.py           # profiles, heatmaps, speed regimes, SPC, comparisons
│   ├── pipeline.py           # reproducible raw → processed run
│   └── reporting.py          # generated Markdown reports
├── dashboard/                # UI layer
│   ├── theme.py              # design tokens, Plotly template, CSS
│   ├── components.py         # filter bar, KPI cards, chart cards, exports
│   ├── data.py               # cached data access keyed by the filters
│   ├── insights.py           # data-driven findings
│   └── views/                # one file per page
├── data/raw/                 # original exports (confidential, git-ignored)
├── data/processed/           # parquet + CSV outputs (git-ignored)
├── reports/                  # generated analytical and data-quality reports
├── tests/                    # 31 unit tests + 35 application smoke tests
└── docs/screenshots/
```

- **Separation of concerns**: the analytics core in `src/` has no UI dependency and is tested on its own; the
  dashboard only reads processed outputs through a cached data layer.
- **Reproducibility**: one command rebuilds every processed table and report from the raw exports.
- **Performance**: processed data in Parquet, aggregates cached per filter combination.

Stack: Python 3.12, pandas, NumPy, SciPy, PyArrow, OpenPyXL, Streamlit, Plotly, pytest. All free and open source.

## 10. Skills demonstrated

| Area | What the project shows |
|---|---|
| Data engineering | Robust ingestion of semi-structured exports, header detection, duplicate-file detection, unit harmonisation, Parquet outputs, reproducible pipeline |
| Data quality | Coverage and gap analysis, anomaly flagging without data loss, mass-balance reconciliation, traceable quality reports |
| Industrial analytics | Operating-state model from belt-scale physics, episodes and interruptions, utilisation, MTBI, belt loading, speed regimes |
| Statistics | XmR control charts, Pearson and Spearman correlation between lines, threshold sensitivity analysis |
| BI and visualisation | KPI design, executive dashboard, drill-down, consistent Plotly design system |
| Software engineering | Modular Python package, cached data layer, 66 automated tests (unit + application smoke tests) |
| Analytical judgement | Challenging assumptions (zero ≠ downtime, label ≠ unit), stating limitations, choosing not to use ML without labels |

## 11. Run it locally

The raw exports are confidential and not part of this repository. With access to them:

```bash
python -m pip install -r requirements.txt
# copy the CSV exports into data/raw/
python -m src.pipeline          # raw exports → data/processed (about 10 s)
python -m src.reporting         # regenerate reports/*.md
python -m pytest -q             # 66 tests (application smoke tests need data/processed)
python -m streamlit run app.py  # opens http://localhost:8501
```

The application runs the pipeline automatically if `data/processed` is empty. The pipeline unit tests run on a small
synthetic fixture; tests that need the real exports or processed data are skipped when those are absent.

## 12. Limitations and next steps

- The DB unit (kg/s) is **inferred**; it should be confirmed against the scale configuration and the export relabelled.
- Planned and unplanned stops cannot be separated without shift calendars and stop-reason logs. With them, the
  application could report true availability / OEE and a stop-cause Pareto.
- Production booked after long gaps is correct in total but cannot be placed at the exact hour.
- 300A covers 18 days with a 111 h gap; B has no export between 18 Oct and 9 Dec 2025.
- The 1 t counter resolution makes single-day balances noisy; weekly or monthly balances are reliable.
- With a power meter: model energy per tonne and quantify the savings from stopping belts that run empty.

---

**Author:** Rihem Messai · [GitHub](https://github.com/Messai-Riheme) · [Portfolio](https://messai-riheme.github.io)
