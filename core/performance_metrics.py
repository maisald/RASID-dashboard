"""
performance_metrics.py - step-response metrics from a *numerical* response, plus requirement checks.

Everything here is computed from simulated transfer functions (course model). It is THEORETICAL data
and must never be presented as a physical measurement of the prototype.
"""
from __future__ import annotations

import math

import numpy as np

from core.config import REQ_ESS, REQ_OVERSHOOT_PCT, REQ_SETTLING_S

NAN = float("nan")


def step_metrics(t: np.ndarray, y: np.ndarray, y_final: float, stable: bool,
                 settle_tol: float = 0.02, rise_def: str = "0-100") -> dict:
    """
    t, y      : unit-step response
    y_final   : steady-state value (analytic DC gain of T; NaN if it does not exist)
    rise_def  : "0-100" (first time y reaches y_final - course definition) or "10-90"
    Returns dict(rise, peak, settle, overshoot, ess, y_final, notes{metric: reason when N/A}).
    """
    out = dict(rise=NAN, peak=NAN, settle=NAN, overshoot=NAN, ess=NAN, y_final=y_final, notes={})
    notes = out["notes"]
    if not stable:
        for k in ("rise", "peak", "settle", "overshoot", "ess"):
            notes[k] = "System is unstable (pole in the right half-plane): the response never settles."
        return out
    if not np.isfinite(y_final) or abs(y_final) < 1e-9:
        for k in ("rise", "peak", "settle", "overshoot"):
            notes[k] = "Final value is zero or undefined, so a normalised step metric is not meaningful."
        out["ess"] = 1.0 - y_final if np.isfinite(y_final) else NAN
        return out

    out["ess"] = 1.0 - y_final                      # e_ss for a unit-step reference, from the final-value theorem
    yn = y / y_final

    # percent overshoot and peak time
    ipk = int(np.argmax(yn))
    os_pct = max(0.0, (yn[ipk] - 1.0) * 100.0)
    out["overshoot"] = os_pct
    if os_pct > 1e-3:
        out["peak"] = float(t[ipk])
    else:
        notes["peak"] = "No overshoot: the response has no peak above the final value."

    # rise time
    def first_cross(level):
        idx = np.where(yn >= level)[0]
        if not len(idx):
            return NAN
        i = idx[0]
        if i == 0:
            return float(t[0])
        return float(t[i - 1] + (level - yn[i - 1]) * (t[i] - t[i - 1]) / (yn[i] - yn[i - 1]))

    if rise_def == "10-90":
        a, b = first_cross(0.1), first_cross(0.9)
        if np.isfinite(a) and np.isfinite(b):
            out["rise"] = b - a
        else:
            notes["rise"] = "10 % or 90 % level never reached in the simulated window."
    else:
        r = first_cross(1.0)
        if np.isfinite(r):
            out["rise"] = r
        else:
            notes["rise"] = ("0–100 % rise time is undefined: the response approaches its final value without "
                             "reaching it (over-damped). Use the 10–90 % definition.")

    # settling time (last time the response is outside the +/- tol band)
    outside = np.where(np.abs(yn - 1.0) > settle_tol)[0]
    if not len(outside):
        out["settle"] = 0.0
    elif outside[-1] < len(t) - 1:
        out["settle"] = float(t[outside[-1] + 1])
    else:
        notes["settle"] = "Response had not entered the settling band by the end of the simulated window."
    return out


def second_order_formulas(wn: float, zeta: float) -> dict:
    """Textbook formulas - valid ONLY for G = wn^2/(s^2+2*zeta*wn*s+wn^2) (no zeros, no extra poles)."""
    out = dict(wn=wn, zeta=zeta, wd=NAN, overshoot=NAN, peak=NAN, settle=NAN, rise=NAN)
    if wn <= 0:
        return out
    out["settle"] = 4.0 / (zeta * wn) if zeta > 0 else NAN
    if 0 < zeta < 1:
        wd = wn * math.sqrt(1 - zeta ** 2)
        out["wd"] = wd
        out["overshoot"] = 100.0 * math.exp(-zeta * math.pi / math.sqrt(1 - zeta ** 2))
        out["peak"] = math.pi / wd
        out["rise"] = (math.pi - math.acos(zeta)) / wd         # 0-100 % rise time of an under-damped system
    return out


def check_requirements(m: dict, stable: bool) -> dict:
    """PASS / FAIL / N/A for Ts <= 2 s, %OS <= 10 %, e_ss = 0 (course design requirements)."""
    def verdict(value, ok):
        if not stable or not np.isfinite(value):
            return "N/A"
        return "PASS" if ok(value) else "FAIL"
    return {
        "Settling time": (verdict(m["settle"], lambda v: v <= REQ_SETTLING_S), m["settle"]),
        "Percent overshoot": (verdict(m["overshoot"], lambda v: v <= REQ_OVERSHOOT_PCT), m["overshoot"]),
        "Steady-state error": (verdict(m["ess"], lambda v: abs(v) <= 1e-6 + REQ_ESS), m["ess"]),
    }
