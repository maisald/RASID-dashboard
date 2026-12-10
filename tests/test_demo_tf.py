"""Tests for the Demo Mode upload/analysis path and the Transfer Function additions."""
from pathlib import Path

import numpy as np
import pytest

from rasid import control as ct
from rasid import exp_charts as xc
from rasid import experiment as xp

FIX = Path(__file__).parent / "fixtures"


def _load(name):
    sheets = xp.read_file(name, (FIX / name).read_bytes())
    scan = ev = None
    for n, df in sheets.items():
        if xp.table_kind(xp.recognise(df)) == "events":
            ev = ev or n
        else:
            scan = scan or n
    return xp.Dataset(name, "upload", sheets.get(scan), xp.recognise(sheets[scan]) if scan else {},
                      sheets.get(ev), xp.recognise(sheets[ev]) if ev else {}, sheets)


def test_default_dataset_all_records_and_events():
    ds = xp.default_dataset()
    assert len(ds.scans) == 114 and len(ds.events) == 6
    s = xp.scan_summary(ds)
    assert s["valid_readings"] == 101 and s["no_echo_-1"] == 13
    ev = xp.event_analysis(ds)
    assert np.allclose(ev["angular_correction"], 9)
    assert np.allclose(ev["e_pct"].round(3), [12.857, 12.857, 11.25, 8.182, 8.182, 8.182])
    cs = xp.correction_stats(ev)
    assert cs["mean"] == 9 and cs["std"] == 0


@pytest.mark.parametrize("name", ["experiment_B.xlsx", "experiment_B.xls"])
def test_upload_excel_recognition_and_validation(name):
    ds = _load(name)
    assert ds.scan_map["scan_angle"] == "Servo1 scan (deg)" and ds.scan_map["distance"] == "Dist (cm)"
    assert ds.event_map["initial"] and ds.event_map["corrected"] and ds.event_map["reference"]
    checks = {(v["check"], v["level"]) for v in xp.validate(ds)}
    assert ("Missing values", "warn") in checks and ("Invalid readings", "warn") in checks
    ev = xp.event_analysis(ds)
    assert ev.loc[1, "e_pct_note"] != ""          # reference 0° -> % undefined, not divided
    assert np.isnan(ev.loc[1, "e_pct"])
    # invalid values are kept, never replaced with 0
    assert (xp.num(ds.scans, "Dist (cm)") == -1).sum() == 1


def test_upload_csv_time_series_metrics_and_graphs():
    ds = _load("step_response.csv")
    assert ds.scans is not None and ds.scan_map["time"] and ds.scan_map["reference"] and ds.scan_map["corrected"]
    m = ds.scan_map
    r = xp.step_metrics_from_data(xp.num(ds.scans, m["time"]), xp.num(ds.scans, m["reference"]), xp.num(ds.scans, m["corrected"]))
    assert r is not None and 0.3 < r["rise_10_90_s"] < 0.4
    assert xc.g_time_series(ds, "error")[0] is not None
    fig, why = xc.g_dist_angle(ds)
    assert fig is None and why                    # explained, not drawn empty
    checks = [v["check"] for v in xp.validate(ds)]
    assert "Incorrect data type" in checks


def test_no_step_metrics_without_single_step():
    import pandas as pd
    t = pd.Series(np.arange(20.0))
    assert xp.step_metrics_from_data(t, pd.Series([0.0] * 20), t) is None


def test_pd_controller_and_ideal_pid():
    assert [round(v, 6) for v in ct.controller("PD", 2, kd=0.1, n=None)[0]] == [0.1, 2.0]
    num, den = ct.controller("PID", 1, 10, 0.01, None)
    assert list(num) == [0.01, 1, 10] and list(den) == [1.0, 0.0]


def test_routh_matches_roots():
    for den in ([1, 25, 1250], [1, 2, 3, 4, 5], [1, 31.25, 1250, 6250]):
        _, _, changes, _ = ct.routh(den)
        assert changes == int((np.roots(den).real > 1e-9).sum())


def test_p_controller_closed_loop_matches_pdf():
    num, den = ct.closed_loop(ct.controller("P", 1.0), (ct.GS_NUM, ct.GS_DEN))
    m = ct.step_metrics(num, den)
    assert abs(m["overshoot_pct"] - 30.5) < 0.1 and abs(m["ess_pct"] - 50) < 1e-6


def test_serial_log_upload_still_supported():
    ds = _load("serial_log.txt")
    assert len(ds.scans) == 114 and len(ds.events) == 6
    ev = xp.event_analysis(ds)
    assert np.allclose(ev["angular_correction"], 9)
