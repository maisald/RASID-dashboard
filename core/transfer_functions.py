"""transfer_functions.py - small polynomial transfer-function toolkit (NumPy only)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def _trim(c, tol=1e-12) -> np.ndarray:
    c = np.atleast_1d(np.asarray(c, dtype=float))
    scale = max(1.0, float(np.max(np.abs(c)))) if c.size else 1.0
    i = 0
    while i < len(c) - 1 and abs(c[i]) <= tol * scale:
        i += 1
    return c[i:]


@dataclass(frozen=True)
class TF:
    """G(s) = num(s)/den(s); coefficients in descending powers of s."""
    num: np.ndarray
    den: np.ndarray

    def __post_init__(self):
        object.__setattr__(self, "num", _trim(self.num))
        object.__setattr__(self, "den", _trim(self.den))

    # ---- structure
    @property
    def order(self) -> int:
        return len(self.den) - 1

    def poles(self) -> np.ndarray:
        return np.roots(self.den) if self.order > 0 else np.array([])

    def zeros(self) -> np.ndarray:
        return np.roots(self.num) if len(self.num) > 1 else np.array([])

    def is_proper(self) -> bool:
        return len(self.num) <= len(self.den)

    def is_stable(self, tol=1e-9) -> bool:
        p = self.poles()
        return bool(len(p) == 0 or np.all(p.real < -tol))

    def dc_gain(self) -> float:
        """G(0) = num(0)/den(0); NaN when den(0) = 0 (integrator in the transfer function)."""
        d0 = float(self.den[-1])
        return float(self.num[-1]) / d0 if abs(d0) > 1e-12 else float("nan")

    def monic(self) -> "TF":
        k = self.den[0]
        return TF(self.num / k, self.den / k)

    def __mul__(self, other: "TF") -> "TF":
        return TF(np.polymul(self.num, other.num), np.polymul(self.den, other.den))

    def feedback(self) -> "TF":
        """Unity negative feedback: T = L / (1 + L)."""
        num = self.num
        den = np.polyadd(self.den, self.num)
        return TF(num, den)

    def __call__(self, s):
        return np.polyval(self.num, s) / np.polyval(self.den, s)


# ---- LaTeX helpers (used to show the *current* equations on the pages) ------------
def _num_str(v: float) -> str:
    s = f"{abs(v):.4g}"
    return s


def poly_latex(c, var="s") -> str:
    c = _trim(c)
    n = len(c) - 1
    out = ""
    for i, a in enumerate(c):
        p = n - i
        if abs(a) < 1e-12:
            continue
        sign = "-" if a < 0 else "+"
        mag = abs(a)
        coef = "" if (abs(mag - 1) < 1e-12 and p > 0) else _num_str(mag)
        term = coef + (var if p >= 1 else "") + (f"^{{{p}}}" if p > 1 else "")
        if p == 0 and coef == "":
            term = "1"
        out += (f" {sign} " if out else ("-" if sign == "-" else "")) + term
    return out or "0"


def tf_latex(tf: TF, name="T(s)") -> str:
    return rf"{name}=\frac{{{poly_latex(tf.num)}}}{{{poly_latex(tf.den)}}}"


def fmt_complex(z: complex, nd=3) -> str:
    if abs(z.imag) < 1e-9:
        return f"{z.real:.{nd}f}"
    sign = "+" if z.imag >= 0 else "-"
    return f"{z.real:.{nd}f} {sign} j{abs(z.imag):.{nd}f}"


# ---- plain-text helpers (tables / PDF) ----------------------------------------------------
_SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def poly_text(c, var="s") -> str:
    c = _trim(c)
    n = len(c) - 1
    out = ""
    for i, a in enumerate(c):
        p = n - i
        if abs(a) < 1e-12:
            continue
        mag = abs(a)
        coef = "" if (abs(mag - 1) < 1e-12 and p > 0) else f"{mag:.4g}"
        term = coef + (var if p >= 1 else "") + (str(p).translate(_SUP) if p > 1 else "")
        out += ((" - " if a < 0 else " + ") if out else ("-" if a < 0 else "")) + term
    return out or "0"


def tf_text(tf: TF) -> str:
    return f"({poly_text(tf.num)}) / ({poly_text(tf.den)})"
