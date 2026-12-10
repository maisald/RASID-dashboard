"""Loading the bundled workbooks and user imports (CSV / XLSX / serial log).

Bundled files in data/ are copied unchanged from the project uploads.
Nothing here alters a measured value; cleaning is a separate, reversible step
(see cleaning.py) that keeps raw / cleaned / excluded side by side.
"""
from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Optional

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
OPEN_LOOP_XLSX = DATA_DIR / "MEN322_Open_Loop_Test.xlsx"
CLOSED_LOOP_XLSX = DATA_DIR / "closed loop test.xlsx"
SERVO_ERROR_XLSX = DATA_DIR / "MEN322-SERVO_ERROR.xlsx"


# ---------------------------------------------------------------- helpers
def _find_header_row(raw: pd.DataFrame, needles=("angle", "distance")) -> Optional[int]:
    for i in range(min(len(raw), 40)):
        cells = [str(c).lower() for c in raw.iloc[i].tolist() if pd.notna(c)]
        if all(any(n in c for c in cells) for n in needles):
            return i
    return None


def _table_from_sheet(raw: pd.DataFrame, needles=("angle", "distance")) -> pd.DataFrame:
    """Turn a sheet read with header=None into a table, finding the header row."""
    h = _find_header_row(raw, needles)
    if h is None:
        h = 0
    header = [str(c).strip() if pd.notna(c) else "" for c in raw.iloc[h].tolist()]
    body = raw.iloc[h + 1:].copy()
    body.columns = header
    body = body.loc[:, [c for c in body.columns if c]]  # drop unnamed columns
    body = body.dropna(how="all").reset_index(drop=True)
    return body


def guess_column(cols, *keys) -> Optional[str]:
    for k in keys:
        for c in cols:
            if k in str(c).lower():
                return c
    return None


# ---------------------------------------------------------------- bundled data
def load_open_loop() -> pd.DataFrame:
    """'Raw Data' sheet of MEN322_Open_Loop_Test.xlsx (experimental, open loop)."""
    df = pd.read_excel(OPEN_LOOP_XLSX, sheet_name="Raw Data")
    df = df.rename(columns={"Time_s": "time_s", "Angle_deg": "angle",
                            "Distance_cm": "distance", "Danger": "danger"})
    df.insert(0, "record", range(1, len(df) + 1))
    return df


def load_open_loop_summary() -> pd.DataFrame:
    raw = pd.read_excel(OPEN_LOOP_XLSX, sheet_name="Summary", header=None)
    rows = []
    for i in range(2, 15):
        m, r = raw.iat[i, 0], raw.iat[i, 1]
        if pd.notna(m):
            rows.append({"Metric": str(m), "Workbook value": r})
    return pd.DataFrame(rows)


def load_closed_loop_scans() -> pd.DataFrame:
    raw = pd.read_excel(CLOSED_LOOP_XLSX, sheet_name="Scan Data", header=None)
    t = _table_from_sheet(raw)
    return t.rename(columns={"Record": "record", "Scan angle (°)": "angle",
                             "Distance (cm)": "distance"})


def load_closed_loop_events() -> pd.DataFrame:
    raw = pd.read_excel(CLOSED_LOOP_XLSX, sheet_name="Target Events", header=None)
    t = _table_from_sheet(raw, needles=("event", "angle"))
    return t.rename(columns={
        "Event": "event_no", "Scan record": "scan_record", "Distance (cm)": "distance_cm",
        "Detected angle (°)": "detected_angle", "Initial servo 2 angle (°)": "initial_servo2",
        "Corrected angle (°)": "corrected_angle", "Final servo 2 angle (°)": "final_servo2",
        "Log messages": "log"})


def load_servo_error() -> pd.DataFrame:
    """MEN322-SERVO_ERROR.xlsx: commanded angle + 4 measured trials.

    Only the measured cells (A, B:E) are read; the AVERAGE/ERROR formula
    columns are recomputed in servo_error.py and compared with the cached
    workbook values as a check.
    """
    raw = pd.read_excel(SERVO_ERROR_XLSX, sheet_name=0, header=None)
    rows = []
    for i in range(1, len(raw)):
        cmd = raw.iat[i, 0]
        if pd.isna(cmd):
            continue
        trials = [raw.iat[i, j] for j in range(1, 5)]
        rows.append({"commanded_deg": float(cmd),
                     **{f"trial_{j + 1}": float(v) for j, v in enumerate(trials)}})
    return pd.DataFrame(rows)


def load_servo_error_cached() -> pd.DataFrame:
    """Excel's cached formula results, for cross-checking our math."""
    raw = pd.read_excel(SERVO_ERROR_XLSX, sheet_name=0, header=None)
    out = []
    for i in range(1, len(raw)):
        if pd.isna(raw.iat[i, 0]):
            continue
        out.append({"commanded_deg": float(raw.iat[i, 0]), "avg_xlsx": raw.iat[i, 5],
                    "err_xlsx": raw.iat[i, 6], "frac_xlsx": raw.iat[i, 7]})
    return pd.DataFrame(out)


# ---------------------------------------------------------------- user imports
def read_upload(name: str, data: bytes, sheet: Optional[str] = None):
    """Read an uploaded file. Returns (kind, payload, sheets).

    kind = 'table' -> payload is a DataFrame of the chosen sheet/CSV
    kind = 'log'   -> payload is (scans_df, events_df, assembler)
    """
    from .parser import parse_log_text

    lower = name.lower()
    if lower.endswith((".xlsx", ".xlsm", ".xls")):
        xl = pd.ExcelFile(io.BytesIO(data))
        sheets = xl.sheet_names
        use = sheet if sheet in sheets else sheets[0]
        raw = xl.parse(use, header=None)
        return "table", _table_from_sheet(raw), sheets
    text = data.decode("utf-8", errors="replace")
    if lower.endswith((".txt", ".log")) or _looks_like_log(text):
        return "log", parse_log_text(text), []
    # CSV: find the header line, tolerate preamble lines
    lines = text.splitlines()
    start = 0
    for i, ln in enumerate(lines[:40]):
        l = ln.lower()
        if "angle" in l and "dist" in l:
            start = i
            break
    df = pd.read_csv(io.StringIO("\n".join(lines[start:])), sep=None, engine="python")
    return "table", df, []


def _looks_like_log(text: str) -> bool:
    head = text[:4000]
    return bool(re.search(r"Scan Angle:\s*-?\d", head)) or "TARGET DETECTED" in head
