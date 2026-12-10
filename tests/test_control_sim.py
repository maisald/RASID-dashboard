"""Control system simulation vs the approved MATLAB references, and the 5-point servo tests."""
import math

import numpy as np
import pytest

from rasid import control as ct, servo_tests as stt

GS = (ct.GS_NUM, ct.GS_DEN)


def _metrics(kind):
    g = ct.MATLAB_PRESETS[kind]
    num, den = ct.closed_loop(ct.controller(kind, g["kp"], g["ki"], g["kd"], None), GS)
    p = np.roots(den)
    t, y = ct.step_response(num, den, t_end=float(12 / np.abs(p.real).min()), n=40000)
    m = ct.step_metrics(num, den, t, y)
    return num, den, m, t, y


@pytest.mark.parametrize("kind", ["P", "PI", "PD", "PID"])
def test_presets_match_matlab(kind):
    _, den, m, t, y = _metrics(kind)
    ref = ct.MATLAB_RESULTS[kind]
    assert ct.is_stable(den)
    assert m["rise_10_90"] == pytest.approx(ref["rise"], rel=0.01)
    assert m["settling_2pct"] == pytest.approx(ref["settling"], rel=0.005)
    assert m["overshoot_pct"] == pytest.approx(ref["overshoot"], abs=0.1)
    assert abs(m["ess_pct"]) == pytest.approx(ref["sse"], abs=0.01)
    if math.isfinite(ref["peak"]):
        assert float(t[np.argmax(y)]) == pytest.approx(ref["peak"], rel=0.02)


def test_requirements_pass_fail():
    expected = {"P": [True, True, False, False], "PI": [True, True, False, True],
                "PD": [True, True, False, False], "PID": [True, True, True, True]}
    for kind, exp in expected.items():
        _, _, m, _, _ = _metrics(kind)
        vals = [m["rise_10_90"], m["settling_2pct"], m["overshoot_pct"], abs(m["ess_pct"])]
        assert [ct.passes(k, v) for k, v in zip(("rise", "settling", "overshoot", "sse"), vals)] == exp, kind
    assert ct.passes("rise", float("nan")) is None


def test_pid_poles_zeros_margins():
    num, den, *_ = _metrics("PID")
    z, p = ct.poles_zeros(num, den)
    ref = ct.MATLAB_PID_STABILITY
    for r in ref["poles"]:
        assert min(abs(p - r)) < 1e-3
    for r in ref["zeros"]:
        assert min(abs(z - r)) < 1e-3
    g = ct.MATLAB_PRESETS["PID"]
    c = ct.controller("PID", g["kp"], g["ki"], g["kd"], None)
    mg = ct.margins(np.polymul(c[0], GS[0]), np.polymul(c[1], GS[1]))
    assert math.isinf(mg["gain_margin"])
    assert math.isnan(mg["phase_crossover_rad_s"])          # undefined, never 0
    assert mg["phase_margin_deg"] == pytest.approx(ref["phase_margin_deg"], abs=0.01)
    assert mg["gain_crossover_rad_s"] == pytest.approx(ref["gain_crossover_rad_s"], abs=0.01)


def test_pole_pairs_zeta_wn():
    num, den, *_ = _metrics("PID")
    pairs = ct.pole_pairs(np.roots(den))
    cx = [d for d in pairs if d["kind"] == "complex pair"][0]
    assert cx["wn"] == pytest.approx(abs(complex(-17.7598, 34.2811)), rel=1e-4)
    assert cx["zeta"] == pytest.approx(17.7598 / abs(complex(-17.7598, 34.2811)), rel=1e-4)


def test_control_signal_impulse_and_final_value():
    g = ct.MATLAB_PRESETS["PID"]
    c = ct.controller("PID", g["kp"], g["ki"], g["kd"], None)
    t = np.linspace(0, 3, 6000)
    u, imp = ct.control_signal(c, GS, t)
    assert imp == pytest.approx(g["kd"], rel=1e-6)           # ideal derivative: impulse Kd at t = 0
    assert u[-1] == pytest.approx(1.0, abs=1e-3)              # type-1 loop: u settles at 1/G(0) = 1


def test_interactive_gain_change_recomputes():
    g = dict(ct.MATLAB_PRESETS["PID"])
    g["kp"] *= 2
    num, den = ct.closed_loop(ct.controller("PID", g["kp"], g["ki"], g["kd"], None), GS)
    p = np.roots(den)
    assert not any(min(abs(p - r)) < 1e-3 for r in ct.MATLAB_PID_STABILITY["poles"])


def test_servo_5point_datasets():
    b, c, s = stt.baseline(), stt.corrected(), stt.summary()
    assert list(b["reference_deg"]) == [30, 60, 90, 120, 150]
    assert list(b["measured_deg"]) == [25, 55, 80, 110, 140]
    assert list(b["error_deg"]) == [5, 5, 10, 10, 10]
    assert list(c["command_deg"]) == [38, 68, 98, 128, 158]
    assert list(c["remaining_error_deg"]) == [0, 0, 0, 0, 0]
    assert (s["baseline_mae"], s["corrected_mae"], s["reduction_pct"], s["n_points"]) == (8.0, 0.0, 100.0, 5)
