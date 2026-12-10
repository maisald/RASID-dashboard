"""Raw -> cleaned / excluded split for scan data.

Rules (each excluded row keeps the reason it was excluded):
  * non-numeric angle or distance (text that is not a number)
  * missing value (NaN / empty cell)
  * distance == -1  (firmware returns -1.0 when pulseIn() times out: no echo)
  * distance <= 0   (physically impossible reading)
  * distance > max_cm (editable, default 200 cm; HC-SR04 readings above this
    are treated as out-of-range / multipath, e.g. the ~305 cm values)
  * angle outside 0-180 deg

Raw values are never modified: the cleaned table is a filtered copy.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

DEFAULT_MAX_CM = 200.0


def split_raw(df: pd.DataFrame, angle_col: str, dist_col: str,
              max_cm: float = DEFAULT_MAX_CM, drop_neg1: bool = True,
              time_col: str | None = None):
    raw = df.copy().reset_index(drop=True)
    if "record" not in raw.columns:
        raw.insert(0, "record", range(1, len(raw) + 1))
    ang = pd.to_numeric(raw[angle_col], errors="coerce")
    dist = pd.to_numeric(raw[dist_col], errors="coerce")
    ang_missing = raw[angle_col].isna() | raw[angle_col].astype(str).str.strip().eq("")
    dist_missing = raw[dist_col].isna() | raw[dist_col].astype(str).str.strip().eq("")

    reason = pd.Series([""] * len(raw), index=raw.index, dtype=object)

    def mark(mask, text):
        m = mask & reason.eq("")
        reason[m] = text

    mark(ang_missing | dist_missing, "missing value (NaN/empty)")
    mark(ang.isna() | dist.isna(), "non-numeric value")
    if drop_neg1:
        mark(np.isclose(dist, -1.0), "-1 (no echo / sensor timeout)")
    mark(dist <= 0, "distance <= 0")
    mark(dist > max_cm, f"distance > {max_cm:g} cm (out of range)")
    mark((ang < 0) | (ang > 180), "angle outside 0-180°")

    raw["angle_num"] = ang
    raw["distance_num"] = dist
    raw["status"] = np.where(reason.eq(""), "kept", "excluded")
    raw["exclusion_reason"] = reason
    if time_col and time_col in raw.columns:
        raw["time_num"] = pd.to_numeric(raw[time_col], errors="coerce")

    cleaned = raw[raw["status"] == "kept"].copy()
    excluded = raw[raw["status"] == "excluded"].copy()
    return raw, cleaned, excluded


def stats_by_angle(raw: pd.DataFrame, cleaned: pd.DataFrame) -> pd.DataFrame:
    total = raw.groupby("angle_num").size().rename("records")
    g = cleaned.groupby("angle_num")["distance_num"]
    out = pd.concat([
        total,
        g.size().rename("valid"),
        g.mean().rename("mean_cm"),
        g.median().rename("median_cm"),
        g.std(ddof=1).rename("std_cm"),
        g.min().rename("min_cm"),
        g.max().rename("max_cm"),
    ], axis=1)
    out["valid"] = out["valid"].fillna(0).astype(int)
    out["valid_pct"] = 100.0 * out["valid"] / out["records"]
    out.index.name = "angle_deg"
    return out.reset_index()


def exclusion_summary(excluded: pd.DataFrame) -> pd.DataFrame:
    if excluded.empty:
        return pd.DataFrame(columns=["reason", "count"])
    s = excluded["exclusion_reason"].value_counts()
    return s.rename_axis("reason").reset_index(name="count")
