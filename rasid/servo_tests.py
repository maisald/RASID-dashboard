"""Latest Servo 2 protractor tests (five reference angles), reported by the project team on
2026-12-10. Manual protractor readings: separate datasets, never merged with the original
calibration workbook (MEN322-SERVO_ERROR.xlsx), and not continuous sensor feedback.

Errors and MAE are recomputed from the angles below; the reported values (MAE 8° before,
0° after, 100 % reduction) are kept alongside as a check.
"""
from __future__ import annotations

import pandas as pd

SOURCE = "Servo 2 protractor tests (manual readings, 5 reference angles), reported by the project team"
REPORTED = {"baseline_mae": 8.0, "corrected_mae": 0.0, "reduction_pct": 100.0, "offset_deg": 8.0}


def baseline() -> pd.DataFrame:
    d = pd.DataFrame({"reference_deg": [30, 60, 90, 120, 150], "measured_deg": [25, 55, 80, 110, 140]})
    d["error_deg"] = d["reference_deg"] - d["measured_deg"]
    d["abs_error_deg"] = d["error_deg"].abs()
    return d


def corrected() -> pd.DataFrame:
    d = pd.DataFrame({"reference_deg": [30, 60, 90, 120, 150]})
    d["command_deg"] = d["reference_deg"] + REPORTED["offset_deg"]
    d["measured_deg"] = [30, 60, 90, 120, 150]
    d["remaining_error_deg"] = d["reference_deg"] - d["measured_deg"]
    d["abs_error_deg"] = d["remaining_error_deg"].abs()
    return d


def summary() -> dict:
    b, c = baseline(), corrected()
    mb, mc = float(b["abs_error_deg"].mean()), float(c["abs_error_deg"].mean())
    return {"baseline_mae": mb, "corrected_mae": mc,
            "reduction_pct": (mb - mc) / mb * 100 if mb else float("nan"), "n_points": len(b)}
