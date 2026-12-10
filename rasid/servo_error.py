"""Servo calibration error analysis (MEN322-SERVO_ERROR.xlsx).

Sign convention (same as the workbook, column G = A - F):
    signed error  e = commanded - measured_average   (positive => servo undershoots)

Metrics
    MAE                 = mean(|e|)                         -> 8.7083° for the workbook
    full-scale error %  = MAE / 180° * 100                  -> 4.838 %
    percent error       = |e| / commanded * 100             (per angle)
    RMSE, max |e|, mean signed error (bias), trial std-dev (repeatability)

The firmware uses ESTIMATED_ERROR_DEG = 8.7083 as a fixed offset added to every
command. That is feed-forward compensation: no sensor measures Servo 2's
actual angle, so the loop is not closed on position.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

FULL_SCALE_DEG = 180.0
FIRMWARE_OFFSET_DEG = 8.7083  # ESTIMATED_ERROR_DEG in RASID_CLOSED_LOOP.ino
TRIAL_COLS = ["trial_1", "trial_2", "trial_3", "trial_4"]


def analyse(table: pd.DataFrame) -> pd.DataFrame:
    t = table.copy()
    trials = [c for c in t.columns if c.startswith("trial_")]
    vals = t[trials].apply(pd.to_numeric, errors="coerce")
    t["n_trials"] = vals.notna().sum(axis=1)
    t["measured_avg"] = vals.mean(axis=1)
    t["trial_std"] = vals.std(axis=1, ddof=1)
    t["trial_range"] = vals.max(axis=1) - vals.min(axis=1)
    t["signed_error"] = t["commanded_deg"] - t["measured_avg"]
    t["abs_error"] = t["signed_error"].abs()
    t["percent_error"] = 100.0 * t["abs_error"] / t["commanded_deg"].replace(0, np.nan)
    t["full_scale_pct"] = 100.0 * t["abs_error"] / FULL_SCALE_DEG
    return t


def summary(an: pd.DataFrame) -> dict:
    e = an["signed_error"].dropna()
    a = e.abs()
    return {
        "n_angles": int(len(e)),
        "MAE_deg": float(a.mean()),
        "RMSE_deg": float(np.sqrt((e ** 2).mean())),
        "max_abs_error_deg": float(a.max()),
        "mean_signed_error_deg": float(e.mean()),
        "full_scale_error_pct": float(a.mean() / FULL_SCALE_DEG * 100.0),
        "mean_percent_error": float(an["percent_error"].mean()),
        "mean_trial_std_deg": float(an["trial_std"].mean()),
    }


def linear_fit(an: pd.DataFrame) -> tuple[float, float, float]:
    """Least-squares measured = a * commanded + b. Returns (a, b, R²)."""
    x = an["commanded_deg"].to_numpy(float)
    y = an["measured_avg"].to_numpy(float)
    m = ~np.isnan(x) & ~np.isnan(y)
    x, y = x[m], y[m]
    a, b = np.polyfit(x, y, 1)
    yhat = a * x + b
    ss_res = float(((y - yhat) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1 - ss_res / ss_tot if ss_tot else float("nan")
    return float(a), float(b), r2


def measured_from_command(an: pd.DataFrame, cmd, method: str = "interp"):
    """Predicted actual angle for a command, from the measured calibration.

    method 'interp': piecewise-linear between measured points; outside the
    measured range it extends the end segments (flagged by `in_range`).
    method 'linear': least-squares line.
    """
    cmd = np.asarray(cmd, dtype=float)
    d = an.dropna(subset=["measured_avg"]).sort_values("commanded_deg")
    x, y = d["commanded_deg"].to_numpy(float), d["measured_avg"].to_numpy(float)
    if method == "linear":
        a, b, _ = linear_fit(an)
        return a * cmd + b
    out = np.interp(cmd, x, y)
    lo = cmd < x[0]
    hi = cmd > x[-1]
    if lo.any():
        s = (y[1] - y[0]) / (x[1] - x[0])
        out = np.where(lo, y[0] + s * (cmd - x[0]), out)
    if hi.any():
        s = (y[-1] - y[-2]) / (x[-1] - x[-2])
        out = np.where(hi, y[-1] + s * (cmd - x[-1]), out)
    return out


def command_for_target(an: pd.DataFrame, target, method: str = "interp"):
    """Inverse calibration: command needed so the servo lands on `target`."""
    target = np.asarray(target, dtype=float)
    if method == "linear":
        a, b, _ = linear_fit(an)
        return (target - b) / a
    grid = np.linspace(-30, 230, 5201)
    pred = measured_from_command(an, grid, "interp")
    order = np.argsort(pred)
    return np.interp(target, pred[order], grid[order])


def in_measured_range(an: pd.DataFrame, cmd) -> np.ndarray:
    cmd = np.asarray(cmd, dtype=float)
    return (cmd >= an["commanded_deg"].min()) & (cmd <= an["commanded_deg"].max())


def feedforward_prediction(an: pd.DataFrame, angles, offset: float = FIRMWARE_OFFSET_DEG,
                           method: str = "interp") -> pd.DataFrame:
    """PREDICTED (not measured) effect of the firmware's fixed offset.

    Firmware: corrected = constrain(round(detected + offset), 0, 180).
    Predicted actual = calibration(corrected). Residual = detected - predicted.
    Also shows the predicted residual with an inverse-calibration command.
    """
    angles = np.asarray(angles, dtype=float)
    corrected = np.clip(np.round(angles + offset), 0, 180)
    act_none = measured_from_command(an, angles, method)
    act_ff = measured_from_command(an, corrected, method)
    inv_cmd = np.clip(np.round(command_for_target(an, angles, method)), 0, 180)
    act_inv = measured_from_command(an, inv_cmd, method)
    return pd.DataFrame({
        "target_deg": angles,
        "error_uncorrected": angles - act_none,
        "firmware_command": corrected,
        "error_fixed_offset": angles - act_ff,
        "inverse_cal_command": inv_cmd,
        "error_inverse_cal": angles - act_inv,
        "within_measured_range": in_measured_range(an, angles),
    })
