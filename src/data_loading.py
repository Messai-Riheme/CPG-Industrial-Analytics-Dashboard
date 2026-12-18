"""Discovery and loading of the "Energy Save" history exports.

Files are CSV exports of an Excel sheet ("...(Sheet1).csv"); .xlsx/.xls files with
the same layout are also supported. Raw files are only read, never modified.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, asdict
from pathlib import Path

import pandas as pd

from . import config

# e.g. "Historique (BRut B 02 2026(Sheet1).csv", "Historique filtré 300A 12 2025(Sheet1).csv",
#      "Historique brut B 2025(Sheet1).csv" (month missing in the name)
_NAME_RE = re.compile(r"(?i)(brut|filtr\S*)\s+(300A|A|B)\s+(?:(\d{1,2})\s+)?(\d{4})")


class SourceFormatError(ValueError):
    """Raised when a file does not have the expected export layout."""


@dataclass
class SourceFile:
    path: Path
    file_name: str
    system: str            # "A", "B" or "300A"
    export_type: str       # "raw" (brut) or "filtered" (filtré)
    name_month: int | None
    name_year: int
    sha256: str
    size_bytes: int

    def as_dict(self) -> dict:
        d = asdict(self)
        d["path"] = str(self.path)
        return d


def parse_file_name(name: str) -> dict:
    """Extract system, export type and period from an export file name."""
    m = _NAME_RE.search(name)
    if not m:
        raise SourceFormatError(f"Cannot identify system/period in file name: {name!r}")
    kind, system, month, year = m.groups()
    return {
        "system": system.upper(),
        "export_type": "raw" if kind.lower() == "brut" else "filtered",
        "name_month": int(month) if month else None,
        "name_year": int(year),
    }


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def discover_files(raw_dir: Path = config.RAW_DIR) -> list[SourceFile]:
    """List every supported export in ``raw_dir`` with its metadata."""
    files = []
    for p in sorted(raw_dir.iterdir()):
        if p.suffix.lower() not in {".csv", ".xlsx", ".xls"}:
            continue
        meta = parse_file_name(p.name)
        files.append(SourceFile(path=p, file_name=p.name, sha256=_sha256(p),
                                size_bytes=p.stat().st_size, **meta))
    if not files:
        raise FileNotFoundError(f"No CSV/Excel export found in {raw_dir}")
    return files


def _read_table(path: Path) -> pd.DataFrame:
    """Read one export, locating the header row instead of assuming its position."""
    if path.suffix.lower() == ".csv":
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            head = [next(f, "") for _ in range(10)]
        header_idx = next((i for i, line in enumerate(head) if line.split(",")[:2] == ["#", "Date"]), None)
        if header_idx is None:
            raise SourceFormatError(f"{path.name}: header '#,Date,...' not found in first 10 lines")
        df = pd.read_csv(path, skiprows=header_idx, dtype=str, encoding="utf-8-sig")
    else:
        probe = pd.read_excel(path, header=None, nrows=10, dtype=str)
        header_idx = next((i for i, row in probe.iterrows() if str(row.iloc[1]).strip() == "Date"), None)
        if header_idx is None:
            raise SourceFormatError(f"{path.name}: header row with 'Date' not found")
        df = pd.read_excel(path, skiprows=header_idx, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    if list(df.columns) != config.EXPECTED_COLUMNS:
        raise SourceFormatError(f"{path.name}: unexpected columns {list(df.columns)}")
    return df


def _to_number(s: pd.Series) -> pd.Series:
    """Parse numbers, accepting a decimal comma; unparsable values become NaN."""
    return pd.to_numeric(s.str.strip().str.replace(",", ".", regex=False), errors="coerce")


def load_file(src: SourceFile) -> pd.DataFrame:
    """Load one export into the standard schema (types parsed, nothing removed)."""
    df = _read_table(src.path).rename(columns=config.COLUMN_MAP)
    out = pd.DataFrame({
        "system": src.system,
        "source_file": src.file_name,
        "row_no": pd.to_numeric(df["row_no"], errors="coerce").astype("Int64"),
        "ts": pd.to_datetime(df["ts"].str.strip(), format="%Y-%m-%d %H:%M:%S", errors="coerce"),
        "db_raw": _to_number(df["db_raw"]),
        "vt_raw": _to_number(df["vt_raw"]),
        "pc_raw": _to_number(df["pc_raw"]),
    })
    # Raw text kept for rows whose timestamp failed to parse, for the quality report
    out["ts_text"] = df["ts"].where(out["ts"].isna())
    return out


def load_all(raw_dir: Path = config.RAW_DIR) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load every distinct export.

    Byte-identical files are detected by SHA-256: only the first copy is loaded and
    the others are reported in the inventory (``duplicate_of``), never silently ignored.
    Returns (records, inventory).
    """
    sources = discover_files(raw_dir)
    seen: dict[str, str] = {}
    frames, inv = [], []
    for src in sources:
        row = src.as_dict()
        row["duplicate_of"] = seen.get(src.sha256)
        if row["duplicate_of"] is None:
            seen[src.sha256] = src.file_name
            df = load_file(src)
            frames.append(df)
            row.update(rows=len(df), first_ts=df["ts"].min(), last_ts=df["ts"].max())
        else:
            row.update(rows=0, first_ts=pd.NaT, last_ts=pd.NaT)
        inv.append(row)
    records = pd.concat(frames, ignore_index=True)
    inventory = pd.DataFrame(inv).drop(columns=["path"]).sort_values(["system", "first_ts"])
    return records, inventory.reset_index(drop=True)
