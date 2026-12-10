"""Experiment datasets: column recognition, validation and project-defined analysis.

Used by Closed Loop Demo for the default RASID experiment and for user uploads.
No value is ever replaced or invented: invalid cells are reported and left out of
the specific calculation that needs them.

Project-defined analytical assumption (Closed Loop):  corrected position = measured position.
    angular correction   Δθ = θ_corrected − θ_initial
    angular difference   eθ = θ_corrected − θ_scan(reference)
    difference %         e% = |eθ| / |θ_scan| × 100   (undefined when θ_scan = 0)
These are analytical values defined by the project, not encoder measurements.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd

# role -> (label, keyword patterns in priority order)
ROLES: dict[str, tuple[str, list[str]]] = {
    "event": ("Event number", [r"^event\b", r"event\s*(no|#|id|number)", r"^evt"]),
    "initial": ("Initial servo angle", [r"initial"]),
    "corrected": ("Corrected / response angle", [r"corrected", r"response", r"measured\s*pos", r"actual\s*(angle|pos)", r"output\s*angle"]),
    "final": ("Final servo angle", [r"final"]),
    "reference": ("Reference / detected angle", [r"detected", r"target\s*angle", r"reference", r"\bref\b", r"desired", r"set\s*point", r"commanded"]),
    "log": ("Log messages", [r"log", r"message", r"comment", r"note"]),
    "status": ("Status / class", [r"danger", r"status", r"class", r"detect(ion)?\s*flag"]),
    "record": ("Record / index", [r"scan\s*record", r"record", r"sample", r"index", r"^step", r"^#", r"^n$", r"^no\.?$"]),
    "time": ("Time", [r"^time", r"time_s", r"\btime\b", r"timestamp", r"^t\s*\(", r"\bms\b", r"seconds"]),
    "distance": ("Distance", [r"distance", r"\bdist", r"range"]),
    "scan_angle": ("Scan angle", [r"scan\s*angle", r"angle_deg", r"^angle", r"scan(?!\s*rec)", r"angle"]),
}
ANGLE_ROLES = ("scan_angle", "reference", "initial", "corrected", "final")
NUMERIC_ROLES = ANGLE_ROLES + ("time", "distance", "record", "event")


def detect_unit(name: str) -> Optional[str]:
    n = str(name).lower()
    m = re.search(r"\(([^)]*)\)|\[([^\]]*)\]", n)
    tok = (m.group(1) or m.group(2)).strip() if m else ""
    for cand in (tok, n):
        if not cand:
            continue
        if "°" in cand or re.search(r"\bdeg|_deg\b|degree", cand):
            return "deg"
        if re.search(r"\brad\b|_rad\b", cand):
            return "rad"
        if re.search(r"\bmm\b|_mm\b", cand):
            return "mm"
        if re.search(r"\bcm\b|_cm\b", cand):
            return "cm"
        if re.search(r"\bms\b|_ms\b", cand):
            return "ms"
        if re.search(r"(^|[\s_(])s$|\bsec|_s\b|\(s\)", cand):
            return "s"
        if cand in ("m",) or re.search(r"_m\b", cand):
            return "m"
    return None


def recognise(df: pd.DataFrame) -> dict[str, Optional[str]]:
    """Guess one column per role from header names (each column used once)."""
    used: set = set()
    out: dict[str, Optional[str]] = {r: None for r in ROLES}
    cols = [c for c in df.columns]
    for role, (_, pats) in ROLES.items():
        for pat in pats:
            hit = next((c for c in cols if c not in used and re.search(pat, str(c).strip().lower())), None)
            if hit is not None:
                if role in NUMERIC_ROLES and pd.to_numeric(df[hit], errors="coerce").notna().sum() == 0:
                    continue
                out[role] = hit
                used.add(hit)
                break
    return out


def table_kind(mapping: dict) -> str:
    if any(mapping.get(r) for r in ("initial", "final", "event")):
        return "events"
    if mapping.get("corrected") and not (mapping.get("time") or mapping.get("scan_angle")):
        return "events"
    return "scans"


def header_table(raw: pd.DataFrame) -> pd.DataFrame:
    """Find the header row in a sheet read with header=None (tolerates titles above the table)."""
    best, best_score = 0, -1
    for i in range(min(len(raw), 30)):
        row = [str(v) for v in raw.iloc[i].tolist() if pd.notna(v)]
        texty = sum(1 for v in row if pd.isna(pd.to_numeric(v, errors="coerce")))
        if len(row) >= 2 and texty >= max(2, len(row) - 1):
            nxt = raw.iloc[i + 1].tolist() if i + 1 < len(raw) else []
            score = texty + sum(1 for v in nxt if pd.notna(pd.to_numeric(v, errors="coerce")))
            if score > best_score:
                best, best_score = i, score
    header = [str(c).strip() if pd.notna(c) else "" for c in raw.iloc[best].tolist()]
    body = raw.iloc[best + 1:].copy()
    body.columns = header
    body = body.loc[:, [c for c in body.columns if c]]
    body = body.dropna(how="all").reset_index(drop=True)
    # make duplicate names unique
    seen: dict = {}
    cols = []
    for c in body.columns:
        seen[c] = seen.get(c, 0) + 1
        cols.append(c if seen[c] == 1 else f"{c}.{seen[c] - 1}")
    body.columns = cols
    return body


def read_file(name: str, data: bytes) -> dict[str, pd.DataFrame]:
    """Return {sheet_name: table}. CSV files give one table named after the file."""
    low = name.lower()
    if low.endswith((".xlsx", ".xlsm", ".xls")):
        engine = "xlrd" if low.endswith(".xls") else None
        xl = pd.ExcelFile(io.BytesIO(data), engine=engine)
        out = {}
        for sh in xl.sheet_names:
            raw = xl.parse(sh, header=None)
            if raw.dropna(how="all").empty:
                continue
            out[sh] = header_table(raw)
        return out
    text = data.decode("utf-8-sig", errors="replace")
    if low.endswith((".txt", ".log")):
        # serial log captured from RASID_CLOSED_LOOP.ino (Serial Monitor copy / Live-mode download)
        from .parser import parse_log_text
        scans, events, _ = parse_log_text(text)
        out = {}
        if len(scans):
            out["Serial log · scans"] = scans.rename(columns={"record": "Scan record", "t": "Receive time (s)",
                                                               "angle": "Scan angle (°)", "distance": "Distance (cm)"})
        if len(events):
            out["Serial log · events"] = events.drop(columns=[c for c in ("correction_applied", "resumed") if c in events]).rename(columns={
                "event_no": "Event", "t": "Receive time (s)", "scan_record": "Scan record", "distance_cm": "Distance (cm)",
                "detected_angle": "Detected angle (°)", "initial_servo2": "Initial servo 2 angle (°)",
                "corrected_angle": "Corrected angle (°)", "final_servo2": "Final servo 2 angle (°)"})
        return out
    raw = pd.read_csv(io.StringIO(text), sep=None, engine="python", header=None, dtype=str,
                      skip_blank_lines=True, on_bad_lines="skip")
    return {name: header_table(raw)}


@dataclass
class Dataset:
    name: str
    source: str                       # "default" | "upload"
    scans: Optional[pd.DataFrame] = None
    scan_map: dict = field(default_factory=dict)
    events: Optional[pd.DataFrame] = None
    event_map: dict = field(default_factory=dict)
    sheets: dict = field(default_factory=dict)

    def units(self) -> dict:
        u = {}
        for tbl, mp in (("scans", self.scan_map), ("events", self.event_map)):
            for role, col in mp.items():
                if col:
                    u[(tbl, role)] = detect_unit(col)
        return u


def num(df: pd.DataFrame, col: Optional[str]) -> Optional[pd.Series]:
    if df is None or not col or col not in df.columns:
        return None
    return pd.to_numeric(df[col], errors="coerce")


# ------------------------------------------------------------------ validation
def validate(ds: Dataset) -> list[dict]:
    """Returns a list of {level: ok|warn|error, table, check, detail}."""
    out = []

    def add(level, table, check, detail):
        out.append({"level": level, "table": table, "check": check, "detail": detail})

    if ds.scans is None and ds.events is None:
        add("error", "—", "Missing data", "No worksheet/table selected.")
        return out
    for tname, df, mp in (("scan data", ds.scans, ds.scan_map), ("events", ds.events, ds.event_map)):
        if df is None:
            continue
        if len(df) < 3:
            add("error", tname, "Insufficient records", f"Only {len(df)} rows; at least 3 are needed for statistics.")
        dup = int(df.duplicated().sum())
        add("warn" if dup else "ok", tname, "Duplicate rows", f"{dup} fully duplicated row(s)." if dup else "None.")
        for idrole in ("record", "event"):
            c = mp.get(idrole)
            if c:
                s = num(df, c)
                d = int(s.dropna().duplicated().sum())
                if d:
                    add("warn", tname, "Duplicate IDs", f"'{c}' has {d} repeated value(s).")
        mapped = {r: c for r, c in mp.items() if c}
        for role, col in mapped.items():
            if role not in NUMERIC_ROLES:
                continue
            raw = df[col]
            s = pd.to_numeric(raw, errors="coerce")
            missing = int(raw.isna().sum() + raw.astype(str).str.strip().eq("").sum() - (raw.isna() & raw.astype(str).str.strip().eq("")).sum())
            bad_type = int((s.isna() & raw.notna() & ~raw.astype(str).str.strip().eq("")).sum())
            if missing:
                add("warn", tname, "Missing values", f"'{col}': {missing} empty cell(s); excluded from calculations that need them.")
            if bad_type:
                ex = raw[s.isna() & raw.notna()].astype(str).unique()[:3]
                add("warn", tname, "Incorrect data type", f"'{col}': {bad_type} non-numeric value(s), e.g. {', '.join(ex)}.")
            if role == "distance":
                neg1 = int(np.isclose(s, -1).sum())
                nonpos = int((s <= 0).sum()) - neg1
                if neg1:
                    add("warn", tname, "Invalid readings", f"'{col}': {neg1} reading(s) = −1 (no echo / timeout). Kept as invalid status, not distance.")
                if nonpos > 0:
                    add("warn", tname, "Invalid readings", f"'{col}': {nonpos} reading(s) ≤ 0 other than −1.")
                big = int((s > 400).sum())
                if big:
                    add("warn", tname, "Invalid readings", f"'{col}': {big} reading(s) > 400 cm (beyond HC-SR04 rated range).")
            if role in ANGLE_ROLES:
                out_rng = int(((s < 0) | (s > 180)).sum())
                if out_rng:
                    add("warn", tname, "Invalid readings", f"'{col}': {out_rng} angle(s) outside 0–180°.")
        if not mapped:
            add("error", tname, "Missing columns", "No column was recognised; map them manually.")
    # analysis requirements
    em, sm = ds.event_map, ds.scan_map
    need = [("Scan angle vs record/time", ds.scans is not None and bool(sm.get("scan_angle")), "scan angle"),
            ("Distance vs scan angle", ds.scans is not None and bool(sm.get("scan_angle")) and bool(sm.get("distance")), "scan angle + distance"),
            ("Angular correction (Δθ)", ds.events is not None and bool(em.get("corrected")) and bool(em.get("initial") or em.get("reference")),
             "corrected + initial (or reference) angle"),
            ("Angular difference eθ, e%", ds.events is not None and bool(em.get("corrected")) and bool(em.get("reference") or em.get("initial")),
             "corrected + reference (scan) angle")]
    for what, ok, cols in need:
        add("ok" if ok else "warn", "analysis", "Missing columns" if not ok else "Columns present",
            f"{what}: {'available' if ok else 'needs ' + cols}.")
    # units
    u = ds.units()
    angle_units = {v for (t, r), v in u.items() if r in ANGLE_ROLES and v}
    if len(angle_units) > 1:
        add("warn", "all", "Inconsistent units", f"Angle columns use different units: {sorted(angle_units)}.")
    for (t, r), v in u.items():
        df = ds.scans if t == "scans" else ds.events
        col = (ds.scan_map if t == "scans" else ds.event_map).get(r)
        s = num(df, col)
        if r in ANGLE_ROLES and s is not None and s.notna().any() and v in (None, "deg") and s.abs().max() <= 6.3 and s.abs().max() > 0:
            add("warn", t, "Inconsistent units", f"'{col}' never exceeds 6.3: possibly radians, labelled/assumed degrees.")
        if r == "distance" and v not in (None, "cm"):
            add("warn", t, "Inconsistent units", f"'{col}' is in {v}; results are shown in that unit, not converted.")
    return out


# ------------------------------------------------------------------ analysis
def scan_summary(ds: Dataset) -> dict:
    if ds.scans is None:
        return {}
    a = num(ds.scans, ds.scan_map.get("scan_angle"))
    d = num(ds.scans, ds.scan_map.get("distance"))
    out = {"records": len(ds.scans)}
    if d is not None:
        valid = d[(d > 0)]
        out.update({"valid_readings": int(valid.notna().sum()), "invalid_readings": int(len(d) - valid.notna().sum()),
                    "no_echo_-1": int(np.isclose(d, -1).sum()), "distance_min": valid.min(), "distance_max": valid.max(),
                    "distance_mean": valid.mean()})
    if a is not None:
        out.update({"angle_min": a.min(), "angle_max": a.max()})
    return out


def event_analysis(ds: Dataset) -> Optional[pd.DataFrame]:
    if ds.events is None:
        return None
    m = ds.event_map
    e = ds.events
    out = pd.DataFrame(index=e.index)
    out["event"] = num(e, m.get("event")) if m.get("event") else pd.Series(range(1, len(e) + 1), index=e.index)
    for role in ("record", "distance", "reference", "initial", "corrected", "final"):
        s = num(e, m.get(role))
        if s is not None:
            out[role] = s
    base = out.get("initial") if "initial" in out else out.get("reference")
    if "corrected" in out and base is not None:
        out["angular_correction"] = out["corrected"] - base
    ref = out.get("reference") if "reference" in out else out.get("initial")
    if "corrected" in out and ref is not None:
        out["e_theta"] = out["corrected"] - ref
        out["e_pct"] = np.where(ref.abs() > 0, out["e_theta"].abs() / ref.abs() * 100, np.nan)
        out["e_pct_note"] = np.where(ref.abs() > 0, "", "reference = 0°: % undefined")
    if "final" in out and "corrected" in out:
        out["final_minus_corrected"] = out["final"] - out["corrected"]
    return out.reset_index(drop=True)


def correction_stats(ev: Optional[pd.DataFrame]) -> dict:
    if ev is None or "angular_correction" not in ev:
        return {}
    c = ev["angular_correction"].dropna()
    st = {"n": int(len(c)), "mean": c.mean(), "min": c.min(), "max": c.max(),
          "std": c.std(ddof=1) if len(c) > 1 else np.nan}
    if "e_theta" in ev:
        st["e_theta_mean"] = ev["e_theta"].mean()
        st["e_pct_mean"] = ev["e_pct"].mean()
        st["zero_ref"] = int((ev["e_pct_note"] != "").sum())
    if "distance" in ev:
        dd = ev["distance"][ev["distance"] > 0]
        st["det_dist_min"], st["det_dist_mean"], st["det_dist_max"] = dd.min(), dd.mean(), dd.max()
    if "reference" in ev:
        st["det_angles"] = sorted(ev["reference"].dropna().unique().tolist())
    return st


def step_metrics_from_data(t: pd.Series, ref: pd.Series, y: pd.Series) -> Optional[dict]:
    """Rise/settling/overshoot/ess from recorded data, only for a single clean reference step."""
    d = pd.DataFrame({"t": t, "r": ref, "y": y}).dropna().sort_values("t")
    if len(d) < 10:
        return None
    changes = np.flatnonzero(np.abs(np.diff(d["r"].to_numpy())) > 1e-9)
    if len(changes) != 1:
        return None
    k = changes[0] + 1
    r0, r1 = d["r"].iloc[k - 1], d["r"].iloc[k]
    seg = d.iloc[k - 1:]
    t0 = seg["t"].iloc[1]
    yy = (seg["y"] - r0) / (r1 - r0)
    tt = seg["t"] - t0
    final = yy.iloc[-max(3, len(yy) // 10):].mean()

    def cross(level):
        idx = np.flatnonzero(yy.to_numpy() >= level)
        return float(tt.iloc[idx[0]]) if len(idx) else np.nan
    out_band = np.flatnonzero(np.abs(yy.to_numpy() - final) > 0.02 * abs(final))
    ts = float(tt.iloc[out_band[-1] + 1]) if len(out_band) and out_band[-1] + 1 < len(tt) else (0.0 if not len(out_band) else np.nan)
    return {"step_from": r0, "step_to": r1, "rise_10_90_s": cross(0.9 * final) - cross(0.1 * final),
            "settling_2pct_s": ts, "overshoot_pct": max(0.0, (yy.max() - final) / final * 100) if final else np.nan,
            "steady_state_error_deg": (1 - final) * (r1 - r0)}


def default_dataset() -> Dataset:
    from . import data_io
    sheets = read_file(data_io.CLOSED_LOOP_XLSX.name, data_io.CLOSED_LOOP_XLSX.read_bytes())
    scan_sheet = next(s for s in sheets if "scan" in s.lower())
    ev_sheet = next(s for s in sheets if "event" in s.lower())
    sc, ev = sheets[scan_sheet], sheets[ev_sheet]
    return Dataset(name=f"RASID default · {data_io.CLOSED_LOOP_XLSX.name}", source="default",
                   scans=sc, scan_map=recognise(sc), events=ev, event_map=recognise(ev), sheets=sheets)
