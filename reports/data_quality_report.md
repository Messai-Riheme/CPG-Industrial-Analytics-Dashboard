# Data quality report
_Generated 2026-12-18 19:25 by `python -m src.reporting` from 392,821 records._

## 1. Inventory
12 files were found in `data/raw` (CSV exports of the Excel sheet *Sheet1* of the “Energy Save – Statistiques / Rapports – Historique” tool). They are read only; nothing is modified.

| system | file | export_type | rows | first_ts | last_ts | size_bytes |
|---|---|---|---|---|---|---|
| 300A | filtré 300A 12 2025.csv | filtered | 17172 | 2025-12-09 09:40 | 2025-12-26 08:48 | 664333 |
| A | brut A 10 2025.csv | raw | 43141 | 2025-10-01 01:00 | 2025-10-31 01:00 | 1657367 |
| A | brut A 11 2025.csv | raw | 40311 | 2025-11-01 01:00 | 2025-11-30 01:00 | 1555645 |
| A | brut A 12 2025.csv | raw | 34764 | 2025-12-01 01:00 | 2025-12-31 01:00 | 1349702 |
| A | brut A 01 2026.csv | raw | 41080 | 2026-01-01 07:24 | 2026-01-31 08:24 | 1638760 |
| A | brut A 02 2026.csv | raw | 38527 | 2026-02-01 07:24 | 2026-02-28 08:24 | 1525830 |
| A | brut A 03 2026 (1).csv | raw | 40756 | 2026-03-01 07:24 | 2026-03-31 08:24 | 1607770 |
| A | brut A 03 2026.csv | raw | 0 | NaT | NaT | 1607770 |
| B | brut B 2025.csv | raw | 24859 | 2025-10-01 01:00 | 2025-10-18 08:29 | 1040248 |
| B | brut B 12 2025.csv | raw | 30292 | 2025-12-09 09:29 | 2025-12-31 01:00 | 1148619 |
| B | Brut B 01 2026.csv | raw | 42959 | 2026-01-01 07:24 | 2026-01-31 08:24 | 1663892 |
| B | BRut B 02 2026.csv | raw | 38960 | 2026-02-01 07:24 | 2026-02-28 08:24 | 1500713 |

**Duplicate file:** `brut A 03 2026.csv` is byte-identical (SHA-256) to `brut A 03 2026 (1).csv`; it is listed but loaded only once.

## 2. Structural checks on raw records
| system | file | rows | unparsed_timestamps | missing_db | missing_vt | missing_pc | duplicate_rows | duplicate_timestamps | non_chronological | median_interval_s | gaps_over_5min | gaps_over_1h | longest_gap_h | counter_decreases | negative_speed | flow_without_speed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | brut A 01 2026.csv | 41080 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 60.0 | 189 | 0 | 0.9 | 0 | 0 | 0 |
| A | brut A 02 2026.csv | 38527 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 60.0 | 16 | 0 | 0.3 | 0 | 2 | 1 |
| A | brut A 03 2026 (1).csv | 40756 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 60.0 | 96 | 8 | 6.1 | 0 | 0 | 0 |
| B | Brut B 01 2026.csv | 42959 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 60.0 | 5 | 1 | 3.4 | 0 | 0 | 0 |
| B | BRut B 02 2026.csv | 38960 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 60.0 | 1 | 0 | 0.2 | 0 | 0 | 0 |
| A | brut A 10 2025.csv | 43141 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 60.0 | 1 | 1 | 1.5 | 0 | 0 | 0 |
| A | brut A 11 2025.csv | 40311 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 60.0 | 81 | 0 | 0.7 | 0 | 1 | 0 |
| A | brut A 12 2025.csv | 34764 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 60.0 | 227 | 30 | 12.2 | 0 | 0 | 0 |
| B | brut B 12 2025.csv | 30292 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 60.0 | 3 | 2 | 9.0 | 0 | 0 | 0 |
| B | brut B 2025.csv | 24859 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 60.0 | 1 | 1 | 1.5 | 0 | 0 | 0 |
| 300A | filtré 300A 12 2025.csv | 17172 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 60.0 | 4 | 2 | 111.2 | 0 | 0 | 0 |

- No missing value, unparsable timestamp, duplicate row or out-of-order record was found.
- Logging is regular at 60 s (median); shorter intervals (2–59 s) are extra records, not duplicates.
- The counter (PC) never decreases inside a file.

## 3. Unit harmonisation evidence
Ratio = ΔPC ÷ ∫DB·dt per file (flow held until the next sample, at most 5 min).

| system | file | unit_profile | pc_step_raw | delta_pc_raw | flow_integral_raw | balance_ratio |
|---|---|---|---|---|---|---|
| A | brut A 01 2026.csv | t_kgps | 1.00 | 136.00 | 36.92 | 3.68 |
| A | brut A 02 2026.csv | t_kgps | 1.00 | 89.00 | 24.86 | 3.58 |
| A | brut A 03 2026 (1).csv | t_kgps | 1.00 | 97.00 | 25.49 | 3.81 |
| B | Brut B 01 2026.csv | t_kgps | 1.00 | 110.00 | 31.09 | 3.54 |
| B | BRut B 02 2026.csv | t_kgps | 1.00 | 96.00 | 27.59 | 3.48 |
| A | brut A 10 2025.csv | t_kgps | 1.00 | 67.00 | 18.63 | 3.60 |
| A | brut A 11 2025.csv | t_kgps | 1.00 | 37.00 | 10.95 | 3.38 |
| A | brut A 12 2025.csv | t_kgps | 1.00 | 171.00 | 32.52 | 5.26 |
| B | brut B 12 2025.csv | t_kgps | 1.00 | 56.00 | 16.63 | 3.37 |
| B | brut B 2025.csv | kg_kgph | 10.00 | 63,840.00 | 63,647.25 | 1.00 |
| 300A | filtré 300A 12 2025.csv | t_kgps | 1.00 | 77.00 | 17.43 | 4.42 |

- `t_kgps`: counter in t, flow numerically in kg/s although labelled T/h (×3.6 → t/h).
- `kg_kgph`: counter in kg (10 kg steps), flow in kg/h (÷1000).
- Ratios above 4 belong to the files with the longest logging gaps (the counter keeps counting, the integral cannot).

## 4. Coverage and gaps
| system | gap_kind | gaps | hours | longest_h |
|---|---|---|---|---|
| 300A | logger gap | 4 | 120.70 | 111.08 |
| A | between exports | 5 | 123.99 | 30.31 |
| A | logger gap | 610 | 154.24 | 12.11 |
| B | between exports | 3 | 1,302.15 | 1,248.92 |
| B | logger gap | 10 | 21.27 | 8.94 |

Largest gaps:

| system | gap_kind | start | end | duration_h |
|---|---|---|---|---|
| B | between exports | 2025-10-18 08:34 | 2025-12-09 09:29 | 1,248.92 |
| 300A | logger gap | 2025-12-20 23:51 | 2025-12-25 14:56 | 111.08 |
| B | between exports | 2025-12-31 01:05 | 2026-01-01 07:24 | 30.32 |
| A | between exports | 2025-12-31 01:05 | 2026-01-01 07:24 | 30.31 |
| A | between exports | 2025-11-30 01:05 | 2025-12-01 01:00 | 23.93 |
| A | between exports | 2025-10-31 01:05 | 2025-11-01 01:00 | 23.92 |
| A | between exports | 2026-01-31 08:29 | 2026-02-01 07:24 | 22.93 |
| B | between exports | 2026-01-31 08:29 | 2026-02-01 07:24 | 22.91 |
| A | between exports | 2026-02-28 08:29 | 2026-03-01 07:24 | 22.91 |
| A | logger gap | 2025-12-13 19:07 | 2025-12-14 07:13 | 12.11 |

## 5. Flags (records)
| check | 300A | A | B |
|---|---|---|---|
| Counter jump | 0 | 0 | 0 |
| Duplicate timestamp | 0 | 0 | 0 |
| Flow pulse (isolated) | 42 | 23 | 2 |
| Flow surge (sustained) | 18 | 2 | 0 |
| Missing value | 0 | 0 | 0 |
| Negative speed | 0 | 3 | 0 |
| Speed jump (isolated) | 0 | 1 | 440 |
| Unparsable timestamp | 0 | 0 | 0 |

Sensor errors are corrected in the working column (negative speed → 0) and keep their measured value. Speed jumps, flow pulses and flow surges are physically possible behaviours and are kept unchanged, only flagged.

## 6. Production booked after gaps
| system | increments | tonnes |
|---|---|---|
| 300A | 2 | 15.00 |
| A | 58 | 94.00 |
| B | 2 | 8.00 |

These tonnes are real (the counter measured them) but their exact time inside the gap is unknown; they are attributed to the first sample after the gap.
