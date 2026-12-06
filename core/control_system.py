"""
control_system.py - plant, controllers, closed loop, step response, root locus.

Course model     m x'' + b x' = Ka u     ->   Gp(s) = Ka / (s (m s + b))
Controllers      P: Kp    PI: Kp + Ki/s    PD: Kp + Kd s    PID: Kp + Ki/s + Kd s
Closed loop      T(s) = C Gp / (1 + C Gp)   (unity negative feedback)

All results are THEORETICAL (course model). The physical prototype has no angular feedback sensor.
"""
from __future__ import annotations

import numpy as np
from scipy import signal

from core.config import COURSE_B, COURSE_KA, COURSE_KD, COURSE_KI, COURSE_KP, COURSE_M
from core.performance_metrics import check_requirements, second_order_formulas, step_metrics
from core.transfer_functions import TF

CONTROLLER_EQ = {
    "P": r"C_P(s)=K_p",
    "PI": r"C_{PI}(s)=K_p+\frac{K_i}{s}",
    "PD": r"C_{PD}(s)=K_p+K_d s",
    "PID": r"C_{PID}(s)=K_p+\frac{K_i}{s}+K_d s",
}


def plant_tf(m: float = COURSE_M, b: float = COURSE_B, ka: float = COURSE_KA) -> TF:
    return TF([ka], [m, b, 0.0])


def controller_tf(kind: str, kp: float, ki: float = 0.0, kd: float = 0.0) -> TF:
    kind = kind.upper()
    if kind == "P":
        return TF([kp], [1.0])
    if kind == "PI":
        return TF([kp, ki], [1.0, 0.0])
    if kind == "PD":
        return TF([kd, kp], [1.0])
    if kind == "PID":
        return TF([kd, kp, ki], [1.0, 0.0])
    raise ValueError(f"unknown controller {kind}")


def controller_gains(kind: str, kp: float, ki: float, kd: float) -> dict:
    """Only the gains the chosen controller actually uses."""
    kind = kind.upper()
    return {"Kp": kp, **({"Ki": ki} if "I" in kind else {}), **({"Kd": kd} if "D" in kind else {})}


def loops(kind: str, kp: float, ki: float, kd: float, plant: TF):
    C = controller_tf(kind, kp, ki, kd)
    L = C * plant
    T = L.feedback()
    return C, L, T


def auto_time_vector(T: TF, n: int = 4000) -> np.ndarray:
    p = T.poles()
    if len(p) and T.is_stable():
        sigma = float(np.min(-p.real))
        t_end = float(np.clip(9.0 / max(sigma, 1e-3), 6.0, 60.0))
    else:
        t_end = 10.0
    return np.linspace(0.0, t_end, n)


def step_response(T: TF, t: np.ndarray | None = None):
    if t is None:
        t = auto_time_vector(T)
    if not T.is_proper():
        raise ValueError("closed-loop transfer function is improper")
    t, y = signal.step((T.num, T.den), T=t)
    return t, y


def analyse(kind: str, kp: float, ki: float, kd: float, plant: TF, settle_tol: float = 0.02,
            rise_def: str = "0-100", t: np.ndarray | None = None) -> dict:
    """Full numerical analysis of one controller. Returns a dict used by the pages and tables."""
    C, L, T = loops(kind, kp, ki, kd, plant)
    stable = T.is_stable()
    t, y = step_response(T, t)
    y_final = T.dc_gain() if stable else float("nan")
    m = step_metrics(t, y, y_final, stable, settle_tol, rise_def)
    return dict(kind=kind, C=C, L=L, T=T, t=t, y=y, e=1.0 - y, stable=stable, metrics=m,
                poles=T.poles(), zeros=T.zeros(), req=check_requirements(m, stable),
                char_poly=T.den / T.den[0])


def is_pure_second_order(T: TF) -> bool:
    """True only for T = k/(s^2+as+c): no zeros, order 2 (textbook formulas are valid)."""
    return T.order == 2 and len(T.num) == 1


def second_order_summary(T: TF) -> dict | None:
    """wn, zeta, wd (and textbook metrics) from the monic characteristic polynomial s^2 + a s + c."""
    if T.order != 2:
        return None
    den = T.den / T.den[0]
    c, a = den[2], den[1]
    if c <= 0:
        return None
    wn = float(np.sqrt(c))
    zeta = float(a / (2 * wn))
    out = second_order_formulas(wn, zeta)
    out["textbook_valid"] = is_pure_second_order(T) and abs(T.dc_gain() - 1.0) < 1e-9
    return out


def root_locus(num, den, k_max: float, n: int = 700):
    """Roots of den(s) + K num(s) = 0 for K in [0, k_max]; branches are matched point to point."""
    ks = np.unique(np.concatenate([np.linspace(0, min(2.0, k_max), n // 3), np.linspace(0, k_max, n)]))
    num, den = np.atleast_1d(num).astype(float), np.atleast_1d(den).astype(float)
    prev = None
    rows = []
    for k in ks:
        r = np.roots(np.polyadd(den, k * num))
        if prev is not None and len(r) == len(prev):
            order, free = [], list(range(len(r)))
            for p in prev:                                   # greedy nearest-neighbour matching
                j = min(free, key=lambda q: abs(r[q] - p))
                order.append(j)
                free.remove(j)
            r = r[order]
        rows.append(r)
        prev = r
    return ks, np.array(rows)


def p_closed_poles(kp: float, plant: TF) -> np.ndarray:
    return np.roots(np.polyadd(plant.den, kp * plant.num))


COURSE_DEFAULTS = dict(m=COURSE_M, b=COURSE_B, ka=COURSE_KA, kp=COURSE_KP, ki=COURSE_KI, kd=COURSE_KD)
