import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

HEADER = "Energy Save |  Statistiques / Rapports -  Historique (Tableau),,,,\n#,Date,DB (T/h),VT (m/s),PC (T)\n"


def write_export(path: Path, rows: list[tuple]) -> Path:
    """rows: (timestamp, db, vt, pc) -> a file in the exact export layout."""
    lines = [f"{i},{ts},{db},{vt},{pc}" for i, (ts, db, vt, pc) in enumerate(rows, 1)]
    path.write_text(HEADER + "\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def synthetic_raw(tmp_path):
    """A small, fully known data set in the t / kg-per-second profile.

    System A, one sample per minute from 00:00 to 02:59 (180 samples):
      00:00-00:59 running loaded at raw DB 5/3 kg/s (= 6 t/h), speed 1.5
      01:00-01:29 running empty (DB 0, speed 1.5)
      01:30-01:59 stopped (DB 0, speed 0)
      02:00-02:59 running loaded again
    Counter: +1 t every 10 min while loaded -> 12 t in 2 h = 6 t/h, consistent
    with the flow, so the mass-balance ratio is 3.6 (t / kg-per-second profile).
    """
    start = pd.Timestamp("2025-12-01 00:00:00")
    rows, pc = [], 100
    for m in range(180):
        ts = start + pd.Timedelta(minutes=m)
        if m < 60 or m >= 120:
            db, vt = 5 / 3, 1.5
            if m % 10 == 9:
                pc += 1
        elif m < 90:
            db, vt = 0.0, 1.5
        else:
            db, vt = 0.0, 0.0
        rows.append((ts.strftime("%Y-%m-%d %H:%M:%S"), db, vt, pc))
    raw = tmp_path / "raw"
    raw.mkdir()
    write_export(raw / "Energy Save   Statistiques  Rapports -  Historique brut A 12 2025(Sheet1).csv", rows)
    return raw
