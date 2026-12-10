"""Transfer-function analysis (THEORETICAL), from 'RASID Transfer Function.pdf'.

Layer 1  Gp(s) = Θ/V      = 54.5 / (s (s + 25))            [rad/V]
Layer 2  Gs(s) = Θ/Θcmd   = 625 / (s² + 25 s + 625)        (ζ = 0.5, ωn = 25 rad/s)
Layer 3  T(s)  = Θ/Θd     = C Gs / (1 + C Gs H),  H(s) ≈ 1 (assumed)

Parameter provenance (as stated in the PDF):
  Tstall = 1.8 kgf·cm, V = 4.8 V, 0.1 s/60°   -> SG90 datasheet
  KT = Tstall/V, B = Tstall/ωnl               -> derived from datasheet
  τm = J/B = 0.04 s  (so J = 6.74e-4 kg·m²)   -> ASSUMED
  Ks = 11.46 V/rad (≈0.2 V/deg)               -> ASSUMED
  H(s) = 1                                    -> ASSUMED (ideal angle sensor)
These must be replaced by identified values (step test, PDF section 04).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import signal

KGF_CM_TO_NM = 0.0980665

# Published (rounded) TFs from the PDF
GP_NUM, GP_DEN = [54.5], [1.0, 25.0, 0.0]
GS_NUM, GS_DEN = [625.0], [1.0, 25.0, 625.0]


@dataclass
class PhysParams:
    tstall_kgfcm: float = 1.8      # datasheet
    volt: float = 4.8              # datasheet
    t_per_60deg: float = 0.1       # datasheet
    tau_m: float = 0.04            # ASSUMED
    ks: float = 11.46              # ASSUMED

    def derived(self) -> dict:
        tstall = self.tstall_kgfcm * KGF_CM_TO_NM
        kt = tstall / self.volt
        w_nl = (np.pi / 3) / self.t_per_60deg
        b = tstall / w_nl
        j = self.tau_m * b
        gp_gain = kt / j
        gp_pole = b / j
        wn2 = self.ks * kt / j
        wn = np.sqrt(wn2)
        zeta = (b / j) / (2 * wn)
        return {"Tstall_Nm": tstall, "KT": kt, "w_nl": w_nl, "B": b, "J": j,
                "Gp_gain": gp_gain, "Gp_pole": gp_pole, "wn2": wn2, "wn": wn, "zeta": zeta}

    def tfs(self):
        d = self.derived()
        gp = ([d["Gp_gain"]], [1.0, d["Gp_pole"], 0.0])
        gs = ([d["wn2"]], [1.0, d["Gp_pole"], d["wn2"]])
        return gp, gs


def controller(kind: str, kp: float, ki: float = 0.0, kd: float = 0.0, n: float | None = 100.0):
    """C(s) as (num, den).

    P  : Kp                    PI : Kp + Ki/s
    PD : Kp + Kd·s             PID: Kp + Ki/s + Kd·s
    With a derivative filter N (rad/s) the derivative term is Kd·N·s/(s+N); pass n=None (or 0)
    for the ideal derivative (still proper in the loop because Gs(s) is strictly proper).
    """
    kind = kind.upper()
    ideal = n is None or n <= 0
    if kind == "P":
        return [kp], [1.0]
    if kind == "PI":
        return [kp, ki], [1.0, 0.0]
    if kind == "PD":
        if ideal:
            return list(_trim([kd, kp])), [1.0]
        return [kp + kd * n, kp * n], [1.0, n]
    if kind == "PID":
        if ideal:
            return [kd, kp, ki], [1.0, 0.0]
        # Kp + Ki/s + Kd N s/(s+N)  ->  common denominator s (s+N)
        num = np.polyadd(np.polyadd(np.polymul([kp], [1.0, n, 0.0]),
                                    np.polymul([ki], [1.0, n])),
                         [kd * n, 0.0, 0.0])
        return list(num), [1.0, n, 0.0]
    raise ValueError(kind)


def routh(den, eps: float = 1e-9):
    """Routh-Hurwitz array of a characteristic polynomial (highest power first).

    Returns (rows, first_column, sign_changes, notes). A zero first element is replaced
    by ε (noted); an all-zero row is replaced by the derivative of the auxiliary polynomial.
    """
    a = [float(x) for x in _trim(den)]
    n = len(a) - 1
    width = n // 2 + 1
    r0 = a[0::2] + [0.0] * (width - len(a[0::2]))
    r1 = a[1::2] + [0.0] * (width - len(a[1::2]))
    rows = [r0, r1]
    notes = []
    for i in range(2, n + 1):
        up, cur = rows[-2], rows[-1]
        if all(abs(v) < 1e-12 for v in cur):
            order = n - (i - 1) + 1
            aux = [c * (order - 2 * k) for k, c in enumerate(up) if order - 2 * k >= 0]
            cur = aux + [0.0] * (width - len(aux))
            rows[-1] = cur
            notes.append(f"row s^{n - i + 1} was all zeros: replaced by the auxiliary-polynomial derivative "
                         "(roots symmetric about the origin, e.g. on the jω-axis)")
        if abs(cur[0]) < 1e-12:
            cur = [eps] + cur[1:]
            rows[-1] = cur
            notes.append(f"first element of row s^{n - i + 1} was 0: replaced by ε → 0⁺")
        new = []
        for j in range(width - 1):
            new.append((cur[0] * up[j + 1] - up[0] * cur[j + 1]) / cur[0])
        new.append(0.0)
        rows.append(new)
    rows = rows[: n + 1]
    first = [r[0] for r in rows]
    changes = int(sum(1 for x, y in zip(first, first[1:]) if np.sign(x) != np.sign(y) and abs(y) > 1e-15))
    return rows, first, changes, notes


def closed_loop(c, g, h=([1.0], [1.0])):
    """T = C G / (1 + C G H)."""
    cn, cd = c
    gn, gd = g
    hn, hd = h
    ol_n = np.polymul(cn, gn)
    ol_d = np.polymul(cd, gd)
    num = np.polymul(ol_n, hd)
    den = np.polyadd(np.polymul(ol_d, hd), np.polymul(ol_n, hn))
    return _trim(num), _trim(den)


def _trim(p):
    p = np.atleast_1d(np.asarray(p, dtype=float))
    nz = np.flatnonzero(np.abs(p) > 1e-12)
    return p[nz[0]:] if len(nz) else np.array([0.0])


def poles_zeros(num, den):
    return np.roots(_trim(num)) if len(_trim(num)) > 1 else np.array([]), np.roots(_trim(den))


def is_stable(den) -> bool:
    p = np.roots(_trim(den))
    return bool(np.all(p.real < -1e-9))


def dc_gain(num, den) -> float:
    n0, d0 = np.polyval(num, 0.0), np.polyval(den, 0.0)
    return float(n0 / d0) if abs(d0) > 1e-15 else float("inf")


def step_response(num, den, t_end: float | None = None, n: int = 4000):
    p = np.roots(_trim(den))
    if t_end is None:
        re = np.abs(p.real[p.real < -1e-9]) if np.any(p.real < -1e-9) else np.array([1.0])
        t_end = float(np.clip(8.0 / re.min(), 0.5, 60.0))
    t = np.linspace(0, t_end, n)
    t, y = signal.step(signal.lti(num, den), T=t)
    return t, y


def step_metrics(num, den, t=None, y=None) -> dict:
    stable = is_stable(den)
    if t is None:
        t, y = step_response(num, den)
    if not stable:
        return {"stable": False}
    yf = dc_gain(num, den)
    peak_i = int(np.argmax(y))
    peak = float(y[peak_i])
    os_pct = max(0.0, (peak - yf) / abs(yf) * 100.0) if yf else float("nan")

    def first_cross(level):
        idx = np.flatnonzero(y >= level)
        return float(t[idx[0]]) if len(idx) else float("nan")

    t10, t90, t100 = first_cross(0.1 * yf), first_cross(0.9 * yf), first_cross(yf)
    band = 0.02 * abs(yf)
    outside = np.flatnonzero(np.abs(y - yf) > band)
    if len(outside) == 0:
        ts = 0.0
    elif outside[-1] >= len(t) - 1:
        ts = float("nan")  # did not settle within the simulated window
    else:
        ts = float(t[outside[-1] + 1])
    return {"stable": True, "final_value": yf, "ess_pct": (1.0 - yf) * 100.0,
            "overshoot_pct": os_pct, "peak": peak,
            "peak_time": float(t[peak_i]) if os_pct > 0.05 else float("nan"),  # no peak without overshoot
            "rise_10_90": t90 - t10, "rise_0_100": t100, "settling_2pct": ts}


def second_order_formulas(zeta: float, wn: float) -> dict:
    wd = wn * np.sqrt(1 - zeta ** 2)
    phi = np.arctan(np.sqrt(1 - zeta ** 2) / zeta)
    return {"overshoot_pct": np.exp(-np.pi * zeta / np.sqrt(1 - zeta ** 2)) * 100,
            "settling_2pct": 4 / (zeta * wn), "peak_time": np.pi / wd,
            "rise_0_100": (np.pi - phi) / wd}


def root_locus(c_shape, g, kmax: float = 200.0, n: int = 600):
    """Closed-loop poles of 1 + K·Cshape·G = 0 for K in [0, kmax]."""
    cn, cd = c_shape
    gn, gd = g
    ln, ld = np.polymul(cn, gn), np.polymul(cd, gd)
    ks = np.concatenate([[0.0], np.logspace(-3, np.log10(kmax), n)])
    rows = []
    for k in ks:
        r = np.roots(np.polyadd(ld, k * np.asarray(ln)))
        rows.append(np.sort_complex(r))
    width = max(len(r) for r in rows)
    arr = np.full((len(ks), width), np.nan + 0j)
    for i, r in enumerate(rows):
        arr[i, :len(r)] = r
    return ks, arr


def p_gain_table(gs=(GS_NUM, GS_DEN), kps=(0.5, 1, 4, 9)) -> list[dict]:
    """Reproduces the 'Effect of Kp' table on PDF page 5."""
    out = []
    for kp in kps:
        num, den = closed_loop(controller("P", kp), gs)
        wn = np.sqrt(den[-1])
        zeta = den[1] / (2 * wn)
        m = step_metrics(num, den)
        out.append({"Kp": kp, "wn": wn, "zeta": zeta,
                    "OS_pct": second_order_formulas(zeta, wn)["overshoot_pct"],
                    "Ts_s": 4 / (zeta * wn), "ess_pct": 100 / (1 + kp),
                    "OS_sim_pct": m["overshoot_pct"]})
    return out


def identify_from_step(os_pct: float, tp: float, final_change: float, step: float,
                       kt: float, b: float) -> dict:
    """PDF section 04: ζ, ωn, Kdc from a measured step; back-calculate J, Ks."""
    os = os_pct / 100.0
    zeta = -np.log(os) / np.sqrt(np.pi ** 2 + np.log(os) ** 2)
    wn = np.pi / (tp * np.sqrt(1 - zeta ** 2))
    kdc = final_change / step
    j = b / (2 * zeta * wn)
    ks = wn ** 2 * j / kt
    return {"zeta": zeta, "wn": wn, "Kdc": kdc, "J": j, "Ks": ks,
            "Gs_num": kdc * wn ** 2, "Gs_den": [1.0, 2 * zeta * wn, wn ** 2]}


def tf_to_str(num, den, var="s") -> str:
    def poly(p):
        p = _trim(p)
        deg = len(p) - 1
        terms = []
        for i, c in enumerate(p):
            k = deg - i
            if abs(c) < 1e-12:
                continue
            cs = f"{c:.4g}"
            if k == 0:
                terms.append(cs)
            elif k == 1:
                terms.append(f"{'' if abs(c - 1) < 1e-12 else cs + ' '}{var}")
            else:
                terms.append(f"{'' if abs(c - 1) < 1e-12 else cs + ' '}{var}^{k}")
        return " + ".join(terms).replace("+ -", "− ") or "0"
    return f"({poly(num)}) / ({poly(den)})"


# ------------------------------------------------------------------ MATLAB reference (independent tuning)
# Approved, independently tuned controller gains and stepinfo results from the project's MATLAB run
# (RASID_PID_Complete_Analysis.m, G = 625/(s^2+25s+625), unity feedback, pid() with ideal derivative).
MATLAB_PRESETS = {
    "P": {"kp": 1.5363, "ki": 0.0, "kd": 0.0},
    "PI": {"kp": 0.54738, "ki": 14.22, "kd": 0.0},
    "PD": {"kp": 58.739, "ki": 0.0, "kd": 0.3248},
    "PID": {"kp": 2.0951, "ki": 29.801, "kd": 0.036824},
}
NAN = float("nan")
MATLAB_RESULTS = {   # as reported by MATLAB; NaN = not reported
    "P": {"rise": 0.033747, "peak": NAN, "settling": 0.28105, "overshoot": 35.313, "sse": 39.428},
    "PI": {"rise": 0.07338, "peak": NAN, "settling": 0.48513, "overshoot": 6.3095, "sse": 0.0},
    "PD": {"rise": 0.0051022, "peak": NAN, "settling": 0.035412, "overshoot": 22.149, "sse": 1.674},
    "PID": {"rise": 0.044174, "peak": 0.0774, "settling": 0.22682, "overshoot": 1.348, "sse": 0.0},
}
MATLAB_PID_STABILITY = {
    "poles": [complex(-17.7598, 34.2811), complex(-17.7598, -34.2811), complex(-12.4953, 0)],
    "zeros": [complex(-28.4475, 0.1513), complex(-28.4475, -0.1513)],
    "gain_margin": float("inf"), "phase_margin_deg": 64.9328,
    "gain_crossover_rad_s": 39.8327, "phase_crossover_rad_s": NAN,
}
REQUIREMENTS = {"rise": 0.30, "settling": 0.50, "overshoot": 5.0, "sse": 1.0}   # ≤ each


def passes(metric: str, value: float):
    if value is None or not np.isfinite(value):
        return None
    return bool(value <= REQUIREMENTS[metric] + 1e-12)


def bode(num, den, w=None):
    """Frequency response of L(s) = num/den: (w, |L| dB, phase deg unwrapped)."""
    if w is None:
        w = np.logspace(-1, 4, 3000)
    s = 1j * w
    L = np.polyval(num, s) / np.polyval(den, s)
    mag = 20 * np.log10(np.abs(L))
    ph = np.degrees(np.unwrap(np.angle(L)))
    return w, mag, ph


def margins(num, den) -> dict:
    """Gain/phase margins of the open loop L (unity feedback), MATLAB margin() conventions.
    Undefined crossovers are NaN (gain margin = inf when the phase never crosses −180°)."""
    w = np.logspace(-3, 5, 200000)
    _, mag, ph = bode(num, den, w)
    out = {"gain_margin": float("inf"), "gain_margin_db": float("inf"), "phase_crossover_rad_s": NAN,
           "phase_margin_deg": float("inf"), "gain_crossover_rad_s": NAN}
    # gain crossover |L| = 1 (last downward crossing)
    idx = np.flatnonzero(np.sign(mag[:-1]) != np.sign(mag[1:]))
    if len(idx):
        i = idx[-1]
        f = mag[i] / (mag[i] - mag[i + 1])
        wc = w[i] * (w[i + 1] / w[i]) ** f
        phc = ph[i] + f * (ph[i + 1] - ph[i])
        out["gain_crossover_rad_s"] = float(wc)
        out["phase_margin_deg"] = float(((phc + 180) + 180) % 360 - 180)
    # phase crossover: phase = −180 (mod 360)
    shifted = (ph + 180) / 360
    k = np.floor(shifted)
    idx = np.flatnonzero(k[:-1] != k[1:])
    if len(idx):
        i = idx[0]
        target = (max(k[i], k[i + 1])) * 360 - 180
        f = (target - ph[i]) / (ph[i + 1] - ph[i])
        wp = w[i] * (w[i + 1] / w[i]) ** f
        m = mag[i] + f * (mag[i + 1] - mag[i])
        out["phase_crossover_rad_s"] = float(wp)
        out["gain_margin_db"] = float(-m)
        out["gain_margin"] = float(10 ** (-m / 20))
    return out


def control_signal(c, g, t):
    """u(t) for a unit-step reference, U/R = C / (1 + C G).

    An ideal derivative makes U/R improper: the polynomial part q(s) gives a direct step
    (constant term) and an impulse (s term, weight q1) at t = 0. Returns (u_regular, impulse_weight)."""
    cn, cd = c
    gn, gd = g
    num = _trim(np.polymul(cn, gd))
    den = _trim(np.polyadd(np.polymul(cd, gd), np.polymul(cn, gn)))
    impulse = 0.0
    direct = 0.0
    if len(num) >= len(den):
        q, r = np.polydiv(num, den)
        q = _trim(q)
        if len(q) >= 2:
            impulse = float(q[-2])
        direct = float(q[-1])
        num = _trim(r) if np.any(np.abs(r) > 1e-12) else np.array([0.0])
    if len(num) == 1 and abs(num[0]) < 1e-15:
        y = np.zeros_like(t)
    else:
        _, y = signal.step(signal.lti(num, den), T=t)
    return y + direct, impulse


def pole_pairs(poles) -> list[dict]:
    """ζ and ωn derived from each closed-loop pole (complex pairs reported once)."""
    out = []
    for p in sorted(poles, key=lambda r: (-r.real, -abs(r.imag))):
        if p.imag < -1e-9:
            continue
        wn = abs(p)
        out.append({"pole": p, "wn": wn, "zeta": (-p.real / wn) if wn > 1e-12 else NAN,
                    "kind": "complex pair" if abs(p.imag) > 1e-9 else "real"})
    return out
