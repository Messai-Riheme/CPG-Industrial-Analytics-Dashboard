# Analytical report – CPG conveyor weighing data
_Generated 2026-12-18 19:25 by `python -m src.reporting`. All figures are computed from the processed data; no value is entered by hand._

## 1. Context and objectives
Three belt scales (systems **A**, **B**, **300A**) log flow (DB), belt speed (VT) and a cumulative totaliser (PC) about once a minute. The objectives are to (1) establish reliable production figures, (2) describe how the belts are actually used, (3) quantify data quality, and (4) surface decision levers for production, maintenance and energy management.

## 2. Data in scope
- 392,821 records, 182 distinct days, from 01 Oct 2025 to 31 Mar 2026.
- A: 1 Oct 2025 – 31 Mar 2026 (6 monthly exports). B: 1–18 Oct 2025 (legacy configuration) and 9 Dec 2025 – 28 Feb 2026. 300A: 9–26 Dec 2025 (filtered export, own counter).

## 3. Measurement logic (what the data says about itself)
1. **Belt-scale physics holds.** Flow with the belt at rest occurs in a single record (a negative-speed sensor error). Belt speed is therefore a reliable running/stopped indicator, and flow a reliable loaded/empty indicator.
2. **The flow channel is in kg/s, not t/h, in the current configuration.** Per-file mass balances give ΔPC ≈ 3.4–3.8 × ∫DB·dt on well-covered files, i.e. the kg/s → t/h factor 3.6. In the legacy configuration of B (Oct 2025) the ratio is 1.00 with PC in kg and DB in kg/h. After conversion, B's median loaded flow is practically unchanged before and after reconfiguration (see 6.5), which independently confirms both conversions.
3. **Zero flow is not downtime.** 20.3 % of running time has the belt moving with no material (‘running empty’), which is neither production nor a stop.
4. **A constant counter is not a failure.** PC has a 1 t resolution and only moves after a tonne has passed; at ≈ 0.25 t/h this takes about 4 minutes. Flat PC with zero speed is a stop; flat PC with speed and flow is normal.

## 4. Headline results by system
| System | Production (t) | Flow-integrated (t) | Mass balance | Avg t/day | Avg flow loaded (t/h) | P99 flow (t/h) | Loaded h | Empty h | Stopped h | Utilisation % | Empty running % | Interruptions | Median stop (min) | MTBI (h) | Completeness % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 616.00 | 537.79 | 1.15 | 3.38 | 0.27 | 0.86 | 1,962.56 | 685.35 | 1,425.29 | 48.18 | 25.88 | 862 | 26.00 | 3.07 | 93.25 |
| B | 333.84 | 334.78 | 1.00 | 3.34 | 0.25 | 0.36 | 1,361.83 | 140.26 | 781.92 | 59.62 | 9.34 | 869 | 11.02 | 1.73 | 95.17 |
| 300A | 77.00 | 62.74 | 1.23 | 5.50 | 0.35 | 1.44 | 178.06 | 67.20 | 41.19 | 62.16 | 27.40 | 17 | 68.00 | 14.43 | 85.25 |

Total production measured: **1,026.8 t**; flow-integrated estimate 935.3 t (ratio 1.10). 117 t were counted across logging gaps.

## 5. Monthly view
| system | period | days | production_t | flow_mass_t | mass_balance_ratio | loaded_h | empty_h | stopped_h | utilisation_pct | empty_running_pct | interruptions | completeness_pct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 300A | 2025-12-01 | 14 | 77.00 | 62.74 | 1.23 | 178.06 | 67.20 | 41.19 | 62.16 | 27.40 | 17.00 | 85.25 |
| A | 2025-10-01 | 31 | 67.00 | 67.08 | 1.00 | 296.00 | 47.83 | 374.86 | 41.19 | 13.91 | 144.00 | 96.60 |
| A | 2025-11-01 | 30 | 39.00 | 39.42 | 0.99 | 174.25 | 279.40 | 235.98 | 25.27 | 61.59 | 124.00 | 95.78 |
| A | 2025-12-01 | 31 | 174.00 | 117.11 | 1.49 | 241.17 | 165.48 | 211.45 | 39.02 | 40.69 | 151.00 | 83.08 |
| A | 2026-01-01 | 31 | 141.00 | 132.92 | 1.06 | 465.27 | 55.23 | 184.76 | 65.97 | 10.61 | 163.00 | 94.79 |
| A | 2026-02-01 | 28 | 94.00 | 89.50 | 1.05 | 385.44 | 70.02 | 192.73 | 59.46 | 15.37 | 146.00 | 96.46 |
| A | 2026-03-01 | 31 | 101.00 | 91.76 | 1.10 | 400.43 | 67.39 | 225.51 | 57.76 | 14.40 | 134.00 | 93.19 |
| B | 2025-10-01 | 18 | 63.84 | 63.65 | 1.00 | 262.85 | 16.86 | 134.47 | 63.46 | 6.03 | 167.00 | 95.88 |
| B | 2025-12-01 | 23 | 56.00 | 59.90 | 0.93 | 252.23 | 45.34 | 207.32 | 49.96 | 15.24 | 112.00 | 91.47 |
| B | 2026-01-01 | 31 | 114.00 | 111.92 | 1.02 | 446.66 | 58.02 | 211.31 | 62.38 | 11.50 | 195.00 | 96.23 |
| B | 2026-02-01 | 28 | 100.00 | 99.31 | 1.01 | 400.09 | 20.04 | 228.83 | 61.65 | 4.77 | 395.00 | 96.57 |

## 6. Main findings

### 6.1 Production figures are trustworthy at weekly/monthly level
Monthly mass-balance ratios are within ±10 % for every month with ≥ 95 % coverage. Deviations concentrate in A December 2025 and 300A, the periods with the longest logging gaps.

### 6.2 Empty running is the largest energy lever
Across all systems the belts ran empty for **893 h**. The extreme case is system A in November 2025: 62 % of running time empty (279 h) and a utilisation of 25 %. Stopping or slowing belts when no material is fed would cut consumption without losing tonnage.

### 6.3 Long stops dominate lost time
| system | stop_class | stops | hours |
|---|---|---|---|
| 300A | Micro (<5 min) | 2 | 0.11 |
| 300A | Short (5-30 min) | 5 | 1.30 |
| 300A | Medium (30 min-2 h) | 4 | 5.31 |
| 300A | Long (>2 h) | 6 | 26.73 |
| A | Micro (<5 min) | 93 | 4.81 |
| A | Short (5-30 min) | 376 | 93.88 |
| A | Medium (30 min-2 h) | 249 | 247.61 |
| A | Long (>2 h) | 144 | 929.94 |
| B | Micro (<5 min) | 262 | 12.04 |
| B | Short (5-30 min) | 336 | 72.36 |
| B | Medium (30 min-2 h) | 192 | 184.74 |
| B | Long (>2 h) | 79 | 470.79 |

Stops longer than 2 h represent 70 % of all stopped hours.

### 6.4 System B: interruption frequency doubled in February 2026
| period | interruptions | days | per_day |
|---|---|---|---|
| 2025-10-01 | 167.00 | 18 | 9.28 |
| 2025-12-01 | 112.00 | 23 | 4.87 |
| 2026-01-01 | 195.00 | 31 | 6.29 |
| 2026-02-01 | 395.00 | 28 | 14.11 |

77 % of B's February stops last under 30 min. Together with 440 isolated speed jumps on B (unstable speed readings around start/stop), this is a maintenance signal worth checking on the drive and speed sensor.

### 6.5 Belt-speed set-point changes without throughput gain
| system | from | to | speed (m/s) | median loaded flow (t/h) | belt loading (g/m) |
|---|---|---|---|---|---|
| 300A | 2025-12-09 | 2025-12-26 | 1.65 | 0.29 | 48.78 |
| A | 2025-10-02 | 2026-03-01 | 1.44 | 0.25 | 48.61 |
| A | 2026-03-02 | 2026-03-16 | 1.89 | 0.22 | 31.91 |
| A | 2026-03-17 | 2026-03-31 | 2.04 | 0.25 | 34.31 |
| B | 2025-10-01 | 2025-10-18 | 1.26 | 0.27 | 58.75 |
| B | 2025-12-09 | 2026-02-28 | 1.55 | 0.25 | 45.16 |

System A ran at 1.44 m/s for five months, then 1.89 m/s and 2.04 m/s in March 2026, while median loaded flow did not increase: the belt carries less material per metre. Unless required by the process, the higher speed costs energy and wear. B's speed change coincides with its reconfiguration.

### 6.6 Daily rhythm
Loaded share by hour ranges from 24 % to 75 % (mean 56 %). Interruptions start most often at 06:00, 14:00, 22:00, consistent with 8-hour shift changes (to be confirmed with the shift schedule).

### 6.7 A and B are independent lines
On 81 days with ≥ 90 % coverage for both, daily production is not significantly correlated (Pearson r = 0.12, p = 0.29; Spearman ρ = 0.11). On a common 5-minute grid, both are loaded at the same time in 55 % of slots.

### 6.8 Statistical process control
XmR limits on daily production (days with ≥ 90 % coverage) flag the following days:

| system | date | production_t | cl | ucl | lcl |
|---|---|---|---|---|---|
| A | 2025-12-17 | 7.00 | 2.94 | 6.21 | 0.00 |
| A | 2025-12-21 | 12.00 | 2.94 | 6.21 | 0.00 |
| B | 2025-10-02 | 6.01 | 3.44 | 6.01 | 0.87 |
| B | 2026-02-19 | 0.00 | 3.44 | 6.01 | 0.87 |

### 6.9 Flow vs speed
| system | unit_profile | samples | spearman_rho |
|---|---|---|---|
| 300A | t_kgps | 10674 | -0.02 |
| A | t_kgps | 115072 | -0.21 |
| B | kg_kgph | 15779 | -0.84 |
| B | t_kgps | 65964 | -0.42 |

Flow is not positively related to speed while loaded: running the belt faster does not raise throughput, consistent with 6.5. The strong negative correlation on B's legacy configuration (Oct 2025) cannot be explained from these three signals alone.

## 7. Sensitivity of the ‘loaded’ threshold
| threshold (t/h) | loaded h | empty h | empty running % | flow mass in loaded % |
|---|---|---|---|---|
| 0.01 | 3,572.27 | 822.98 | 18.72 | 100.00 |
| 0.03 | 3,571.08 | 824.17 | 18.75 | 100.00 |
| 0.05 | 3,502.44 | 892.81 | 20.31 | 99.73 |
| 0.10 | 3,468.17 | 927.08 | 21.09 | 99.47 |
| 0.15 | 3,292.77 | 1,102.48 | 25.08 | 96.94 |

The chosen threshold (0.05 t/h) keeps almost all the integrated flow in the loaded state; empty-running hours change only moderately within a plausible threshold range.

## 8. Limitations
- DB units are inferred from consistent mass balances; confirm with the scale configuration sheet.
- Planned and unplanned stops cannot be separated without a shift / maintenance log.
- 300A covers 18 days with a 111 h gap and is a filtered export.
- B has no export between 18 Oct and 9 Dec 2025.
- The 1 t counter resolution makes single-day balances noisy.

## 9. Recommended next steps
1. Confirm the DB unit with instrumentation and relabel the export.
2. Add an automatic belt stop after N minutes of empty running (quantify savings with a power meter).
3. Review the March 2026 speed increase on A.
4. Inspect B's drive/speed sensor (February 2026 interruption surge, speed jumps).
5. Collect shift calendars and stop reasons to separate planned from unplanned downtime.
