"""
data_processing.py - workbook loading, validation and classification (shared by DEMO and LIVE).

Two datasets are kept apart:
  RAW DATA   every record exactly as received/recorded (never discarded or edited)
  VALID DATA the subset of raw records that is a plottable detection (DANGER or DETECTED)

Classification (distance d in cm, max_range configurable):
  DANGER        0 < d <= 5
  DETECTED      5 < d <= max_range
  OUT OF RANGE  d > max_range            (kept in raw data, never plotted as a detection)
  UNKNOWN       missing / non-numeric / non-finite / <= 0 / no echo / malformed angle
Unknown readings are never turned into zero and never estimated.
"""
from __future__ import annotations

import glob
import os
import re

import numpy as np
import pandas as pd

from core.config import DANGER_THRESHOLD_CM, DEFAULT_MAX_RANGE_CM

RAW_COLUMNS = ["Time_s", "Angle_deg", "Distance_cm", "Danger"]
RECORD_COLUMNS = ["record_id", "timestamp_s", "angle_deg", "distance_original", "distance_cm",
                  "danger_source", "servo2_target", "mode", "record_valid"]
VALID_CLASSES = ("DANGER", "DETECTED")


# --------------------------------------------------------------------------- #
# Workbook                                                                    #
# --------------------------------------------------------------------------- #
def find_workbook(base_dir: str) -> str | None:
    """Look for MEN322_Open_Loop_Test*.xlsx in <base>/data, then <base>."""
    for folder in (os.path.join(base_dir, "data"), base_dir):
        hits = sorted(glob.glob(os.path.join(folder, "MEN322_Open_Loop_Test*.xlsx")))
        if hits:
            return hits[0]
    return None


def load_workbook_data(source) -> dict:
    """
    Read every sheet of the experiment workbook (path or file-like). The file is opened
    read-only in memory: nothing is ever written back to the workbook.
    Returns dict(raw, summary_metrics, summary_notes, parts, methodology, arduino_code, sheets).
    """
    import openpyxl

    wb = openpyxl.load_workbook(source, data_only=True)
    if "Raw Data" not in wb.sheetnames:
        raise ValueError(f"Sheet 'Raw Data' not found. Sheets in file: {wb.sheetnames}")

    ws = wb["Raw Data"]
    header = [c for c in next(ws.iter_rows(min_row=1, max_row=1, values_only=True))][:4]
    if [str(h).strip() for h in header] != RAW_COLUMNS:
        raise ValueError(f"Raw Data columns are {header}, expected {RAW_COLUMNS}")
    rows = [r[:4] for r in ws.iter_rows(min_row=2, values_only=True) if any(c is not None for c in r[:4])]
    raw = pd.DataFrame(rows, columns=RAW_COLUMNS)

    summary_metrics, summary_notes = {}, {}
    if "Summary" in wb.sheetnames:
        pending = None
        for a, b in wb["Summary"].iter_rows(min_row=1, max_col=2, values_only=True):
            if a is None:
                continue
            if a in ("Data quality", "Interpretation"):
                pending = a
                continue
            if pending:
                summary_notes[pending] = str(a)
                pending = None
                continue
            if a == "Metric" or str(a).startswith("MEN 322"):
                continue
            if b is not None:
                summary_metrics[str(a)] = b

    def _table(name):
        if name not in wb.sheetnames:
            return pd.DataFrame()
        data = [r for r in wb[name].iter_rows(values_only=True) if any(c is not None for c in r)]
        return pd.DataFrame(data[1:], columns=[str(c) for c in data[0]]) if data else pd.DataFrame()

    code = ""
    if "Arduino Code" in wb.sheetnames:
        code = "\n".join("" if r[0] is None else str(r[0]) for r in wb["Arduino Code"].iter_rows(values_only=True))

    return dict(raw=raw, summary_metrics=summary_metrics, summary_notes=summary_notes,
                parts=_table("Parts & Setup"), methodology=_table("Methodology"),
                arduino_code=code, sheets=wb.sheetnames)


# --------------------------------------------------------------------------- #
# Records, validation, classification                                         #
# --------------------------------------------------------------------------- #
def build_records(raw: pd.DataFrame, mode: str) -> pd.DataFrame:
    """
    raw columns: Time_s, Angle_deg, Distance_cm (number / text / None), Danger, optional Servo2_Target.
    Returns the RAW dataset (one row per received record, nothing removed).
    """
    n = len(raw)
    if n == 0:
        return pd.DataFrame(columns=RECORD_COLUMNS + ["classification"])
    num = lambda s: pd.to_numeric(s, errors="coerce")  # noqa: E731
    ts, ang = num(raw["Time_s"]).astype(float), num(raw["Angle_deg"]).astype(float)
    dist = num(raw["Distance_cm"]).astype(float)
    dist[~np.isfinite(dist)] = np.nan
    servo2 = num(raw["Servo2_Target"]).astype(float) if "Servo2_Target" in raw.columns else pd.Series(np.nan, index=raw.index)

    danger = raw["Danger"].astype(str).str.strip().str.upper().replace({"NAN": "", "NONE": ""})
    df = pd.DataFrame({
        "record_id": np.arange(1, n + 1),
        "timestamp_s": ts.to_numpy(),
        "angle_deg": ang.to_numpy(),
        "distance_original": raw["Distance_cm"].astype(object).to_numpy(),
        "distance_cm": dist.to_numpy(),
        "danger_source": danger.to_numpy(),
        "servo2_target": servo2.to_numpy(),
        "mode": mode,
    })
    df["record_valid"] = np.isfinite(df["timestamp_s"]) & np.isfinite(df["angle_deg"]) & df["angle_deg"].between(0, 180)
    for extra in ("run_id", "rx_time"):
        if extra in raw.columns:
            df[extra] = raw[extra].to_numpy()
    return df


def classify_records(df: pd.DataFrame, max_range_cm: float = DEFAULT_MAX_RANGE_CM,
                     danger_cm: float = DANGER_THRESHOLD_CM) -> pd.DataFrame:
    """Adds classification, plottable flag, x/y (cm), scan direction and pass labels."""
    out = df.copy()
    if out.empty:
        for c in ("classification", "plottable", "x_cm", "y_cm", "scan_direction", "cycle", "pass_label",
                  "label_consistent"):
            out[c] = pd.Series(dtype=object)
        return out

    d = out["distance_cm"].to_numpy(float)
    numeric = np.isfinite(d) & (d > 0)
    ok = out["record_valid"].to_numpy(bool)
    cls = np.full(len(out), "UNKNOWN", dtype=object)
    cls[ok & numeric & (d > max_range_cm)] = "OUT OF RANGE"
    cls[ok & numeric & (d > danger_cm) & (d <= max_range_cm)] = "DETECTED"
    cls[ok & numeric & (d <= danger_cm)] = "DANGER"
    out["classification"] = cls
    out["plottable"] = np.isin(cls, VALID_CLASSES)

    theta = np.radians(out["angle_deg"].to_numpy(float))           # radians, as required
    out["x_cm"] = np.where(out["plottable"], d * np.cos(theta), np.nan)
    out["y_cm"] = np.where(out["plottable"], d * np.sin(theta), np.nan)

    # firmware label (YES/NO/UNKNOWN) vs. our own classification of the same number
    src = out["danger_source"].to_numpy(object)
    expect = np.where(numeric & (d <= danger_cm), "YES", np.where(numeric, "NO", "UNKNOWN"))
    out["label_consistent"] = (src == expect) | (src == "")

    return add_scan_structure(out)


def add_scan_structure(df: pd.DataFrame) -> pd.DataFrame:
    """
    Scan direction / pass from the angle sequence (the firmware sweeps 0->180 then 180->0):
      angle rises  -> forward;  angle falls -> return;
      repeated angle at an end stop: the 2nd 180 starts the return, the 2nd 0 starts the next forward pass.
    A timestamp that jumps backwards (Arduino reset) starts a new run and a forward pass.
    """
    ang = df["angle_deg"].to_numpy(float)
    ts = df["timestamp_s"].to_numpy(float)
    n = len(df)
    direction = np.empty(n, dtype=object)
    cycle = np.zeros(n, dtype=int)
    cur_dir, cyc, prev_a, prev_t = "forward", 1, np.nan, np.nan
    for i in range(n):
        a, t = ang[i], ts[i]
        if np.isfinite(t) and np.isfinite(prev_t) and t < prev_t - 0.5:       # board restarted
            cur_dir, cyc, prev_a = "forward", cyc + 1, np.nan
        if np.isfinite(a):
            if np.isfinite(prev_a):
                if a > prev_a:
                    new = "forward"
                elif a < prev_a:
                    new = "return"
                else:
                    new = "return" if a >= 90 else "forward"
                if new == "forward" and cur_dir == "return":
                    cyc += 1
                cur_dir = new
            prev_a = a
        if np.isfinite(t):
            prev_t = t
        direction[i], cycle[i] = cur_dir, cyc
    out = df.copy()
    out["scan_direction"] = direction
    out["cycle"] = cycle
    out["pass_label"] = [f"Cycle {c} · {d}" for c, d in zip(cycle, direction)]
    return out


def valid_data(df: pd.DataFrame) -> pd.DataFrame:
    """VALID DATA = plottable detections only (DANGER or DETECTED)."""
    return df[df["plottable"]].copy() if len(df) else df.copy()


# --------------------------------------------------------------------------- #
# Statistics                                                                  #
# --------------------------------------------------------------------------- #
def compute_stats(df: pd.DataFrame) -> dict:
    n = len(df)
    s = dict(total=n, valid=0, invalid=0, unknown=0, out_of_range=0, danger=0, detected=0, valid_pct=np.nan,
             mean=np.nan, min=np.nan, max=np.nan, std=np.nan,
             numeric=0, num_mean=np.nan, num_min=np.nan, num_max=np.nan, num_std=np.nan,
             yes=0, no=0, label_unknown=0, t_min=np.nan, t_max=np.nan, label_mismatch=0)
    if n == 0:
        return s
    cls = df["classification"]
    s["danger"], s["detected"] = int((cls == "DANGER").sum()), int((cls == "DETECTED").sum())
    s["unknown"], s["out_of_range"] = int((cls == "UNKNOWN").sum()), int((cls == "OUT OF RANGE").sum())
    s["valid"] = s["danger"] + s["detected"]
    s["invalid"] = n - s["valid"]
    s["valid_pct"] = 100.0 * s["valid"] / n
    v = df.loc[df["plottable"], "distance_cm"]
    if len(v):
        s.update(mean=float(v.mean()), min=float(v.min()), max=float(v.max()),
                 std=float(v.std(ddof=1)) if len(v) > 1 else np.nan)
    d = df["distance_cm"]
    d = d[np.isfinite(d) & (d > 0)]
    s["numeric"] = int(len(d))
    if len(d):
        s.update(num_mean=float(d.mean()), num_min=float(d.min()), num_max=float(d.max()),
                 num_std=float(d.std(ddof=1)) if len(d) > 1 else np.nan)
    src = df["danger_source"]
    s["yes"], s["no"], s["label_unknown"] = int((src == "YES").sum()), int((src == "NO").sum()), int((src == "UNKNOWN").sum())
    s["label_mismatch"] = int((~df["label_consistent"]).sum())
    t = df["timestamp_s"].dropna()
    if len(t):
        s["t_min"], s["t_max"] = float(t.min()), float(t.max())
    return s


def detections_by_angle(df: pd.DataFrame) -> pd.DataFrame:
    """Count of DANGER / DETECTED readings per commanded angle (all angles that occur are listed)."""
    if df.empty:
        return pd.DataFrame(columns=["angle_deg", "DANGER", "DETECTED", "total_valid", "readings"])
    g = df.groupby("angle_deg")
    out = pd.DataFrame({"readings": g.size(),
                        "DANGER": g["classification"].apply(lambda c: int((c == "DANGER").sum())),
                        "DETECTED": g["classification"].apply(lambda c: int((c == "DETECTED").sum()))})
    out["total_valid"] = out["DANGER"] + out["DETECTED"]
    return out.reset_index()


def distance_outliers(df: pd.DataFrame, max_range_cm: float) -> pd.DataFrame:
    """Readings that are above the configured range - kept in raw data and flagged for investigation."""
    cols = ["record_id", "timestamp_s", "angle_deg", "distance_cm", "scan_direction", "classification"]
    return df.loc[df["classification"] == "OUT OF RANGE", cols].copy()


# --------------------------------------------------------------------------- #
# Workbook cross-checks (Raw Data is the source of truth)                       #
# --------------------------------------------------------------------------- #
_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}


def workbook_verification(wb: dict, df: pd.DataFrame) -> pd.DataFrame:
    """Compare the workbook Summary sheet with numbers recomputed from Raw Data."""
    s = compute_stats(df)
    sm = wb.get("summary_metrics", {})
    pairs = [
        ("Total records", "Total records", s["total"]),
        ("YES (≤5 cm)", "YES (≤5 cm)", s["yes"]),
        ("NO (>5 cm)", "NO (>5 cm)", s["no"]),
        ("UNKNOWN / NO READING", "UNKNOWN / NO READING", s["label_unknown"]),
        ("Valid numeric readings", "Valid numeric readings", s["numeric"]),
        ("Minimum distance (cm)", "Minimum distance (cm)", s["num_min"]),
        ("Maximum distance (cm)", "Maximum distance (cm)", s["num_max"]),
        ("Average distance (cm)", "Average distance (cm)", s["num_mean"]),
    ]
    rows = []
    for label, key, recomputed in pairs:
        ws_val = sm.get(key)
        ok = ws_val is not None and np.isclose(float(ws_val), float(recomputed), atol=0.005)
        rows.append({"Metric": label, "Workbook Summary sheet": ws_val if ws_val is not None else "—",
                     "Recomputed from Raw Data": round(float(recomputed), 3), "Match": "✔" if ok else "✘"})
    return pd.DataFrame(rows)


def discrepancy_flags(wb: dict, df: pd.DataFrame) -> list[str]:
    """Visible data-quality flags. Raw Data is the source of truth; the workbook is never changed."""
    flags = []
    n_unknown = int((df["danger_source"] == "UNKNOWN").sum()) if len(df) else 0
    texts = list(wb.get("summary_notes", {}).values())
    meth = wb.get("methodology", pd.DataFrame())
    if len(meth) and "Description" in meth.columns:
        texts += [str(t) for t in meth["Description"]]
    for t in texts:
        m = re.search(r"\b(one|two|three|four|five|six|\d+)\s+(?:readings?|records?)\b[^.]*NO READING", t, re.I)
        if m:
            word = m.group(1).lower()
            claimed = _WORDS.get(word, int(word) if word.isdigit() else None)
            if claimed is not None and claimed != n_unknown:
                flags.append(f"The workbook text says {claimed} NO READING record(s) (“{t[:60]}…”), but the Raw Data "
                             f"sheet contains {n_unknown} UNKNOWN records. Raw Data is used as the source of truth; "
                             f"the workbook has not been changed.")
    if len(df) and int((~df["label_consistent"]).sum()):
        flags.append(f"{int((~df['label_consistent']).sum())} record(s) have a YES/NO label that disagrees with the "
                     f"distance value (≤5 cm rule). Investigate.")
    return list(dict.fromkeys(flags))


# --------------------------------------------------------------------------- #
# CSV exports                                                                 #
# --------------------------------------------------------------------------- #
RAW_EXPORT_COLS = ["record_id", "timestamp_s", "angle_deg", "distance_original", "danger_source",
                   "servo2_target", "classification", "record_valid", "mode"]


def raw_csv(df: pd.DataFrame) -> bytes:
    """Every record, original distance preserved, with its validation classification."""
    cols = [c for c in RAW_EXPORT_COLS if c in df.columns]
    return df[cols].to_csv(index=False).encode("utf-8")


def valid_csv(df: pd.DataFrame) -> bytes:
    v = valid_data(df)
    cols = ["record_id", "timestamp_s", "angle_deg", "distance_cm", "classification", "x_cm", "y_cm",
            "scan_direction", "cycle", "servo2_target", "mode"]
    return v[[c for c in cols if c in v.columns]].to_csv(index=False).encode("utf-8")


def processed_csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")
