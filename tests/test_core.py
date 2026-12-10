"""pytest suite: parser, cleaning, servo-error metrics, control model, serial link, reports."""
import io
import sys
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rasid import cleaning, control as ct, data_io, reports, servo_error as se  # noqa: E402
from rasid.parser import TelemetryAssembler, parse_line, parse_log_text  # noqa: E402
from rasid.serial_link import SerialLink  # noqa: E402

# Lines exactly as RASID_CLOSED_LOOP.ino prints them (Serial.print(float) -> 2 decimals)
FIRMWARE_LOG = """RASID SYSTEM STARTED
AUTOMATIC SCANNING...
Scan Angle: 0 | Distance: -1.00
Scan Angle: 10 | Distance: 127.42
Scan Angle: 20 | Distance: 6.83
TARGET DETECTED
Distance: 6.83 cm
Detected Angle: 20
Initial Servo 2 Angle: 20
Corrected Angle: 29
CORRECTION APPLIED
Final Servo 2 Angle: 29
RESUMING SCANNING SOON...
AUTOMATIC SCANNING RESUMED
garbage line ###
Scan Angle: 20 | Distance: 305.65
"""


def test_parse_scan_line():
    p = parse_line("Scan Angle: 170 | Distance: 55.72\r\n")
    assert p.kind == "scan" and p.values == {"angle": 170.0, "distance": 55.72}
    assert parse_line("Scan Angle: 50 | Distance: -1.00").values["distance"] == -1.0


def test_unknown_lines_are_not_data():
    assert parse_line("hello 12 34").kind == "unknown"
    assert parse_line("").kind == "empty"


def test_assembler_events():
    scans, events, asm = parse_log_text(FIRMWARE_LOG)
    assert len(scans) == 4
    assert len(events) == 1
    e = events.iloc[0]
    assert (e.distance_cm, e.detected_angle, e.corrected_angle, e.final_servo2) == (6.83, 20, 29, 29)
    assert bool(e.correction_applied) and bool(e.resumed)
    assert asm.unknown == ["garbage line ###"]


def test_threshold_ack_lines():
    a = TelemetryAssembler()
    a.feed("THRESHOLD: 15.00", 0)
    assert a.threshold_reported == 15.0 and a.threshold_acked is None
    a.feed("ACK THRESHOLD: 100.00", 1)
    assert a.threshold_acked == 100.0


def test_open_loop_csv_lines():
    assert parse_line("1.50,0,15.81,NO").values["distance"] == 15.81
    assert parse_line("3.05,30,NO READING,UNKNOWN").values["danger"] == "UNKNOWN"


def test_servo_error_expected_values():
    an = se.analyse(data_io.load_servo_error())
    s = se.summary(an)
    assert s["MAE_deg"] == pytest.approx(8.7083, abs=5e-5)
    assert s["full_scale_error_pct"] == pytest.approx(4.838, abs=5e-4)
    cached = data_io.load_servo_error_cached()
    assert np.allclose(an["signed_error"], cached["err_xlsx"])
    assert np.allclose(an["full_scale_pct"] / 100, cached["frac_xlsx"])


def test_inverse_calibration_roundtrip():
    an = se.analyse(data_io.load_servo_error())
    for tgt in (40, 90, 150):
        cmd = se.command_for_target(an, [tgt])[0]
        assert se.measured_from_command(an, [cmd])[0] == pytest.approx(tgt, abs=0.05)


def test_cleaning_closed_loop():
    raw, cl, ex = cleaning.split_raw(data_io.load_closed_loop_scans(), "angle", "distance", max_cm=200)
    assert len(raw) == 114 and len(cl) == 87
    reasons = ex["exclusion_reason"].value_counts()
    assert reasons.filter(like="-1").sum() == 13 and reasons.filter(like="200").sum() == 14
    assert (cl["distance_num"] > 0).all() and (cl["distance_num"] <= 200).all()


def test_cleaning_open_loop_matches_workbook():
    df = data_io.load_open_loop()
    assert len(df) == 125 and df["distance"].isna().sum() == 3
    assert df["distance"].mean() == pytest.approx(48.65040983606558)
    raw, cl, ex = cleaning.split_raw(df, "angle", "distance", max_cm=1e9)
    assert len(cl) == 122


def test_non_numeric_excluded():
    import pandas as pd
    df = pd.DataFrame({"angle": [0, 10, "x", 30], "distance": [12.0, "abc", 5, None]})
    raw, cl, ex = cleaning.split_raw(df, "angle", "distance")
    assert len(cl) == 1 and len(ex) == 3


def test_pdf_transfer_functions():
    p = ct.PhysParams().derived()
    assert p["Gp_gain"] == pytest.approx(54.5, abs=0.1) and p["Gp_pole"] == pytest.approx(25)
    assert p["wn"] == pytest.approx(25, abs=0.01) and p["zeta"] == pytest.approx(0.5, abs=1e-3)
    m = ct.step_metrics(ct.GS_NUM, ct.GS_DEN)
    assert m["overshoot_pct"] == pytest.approx(16.3, abs=0.05)
    assert m["settling_2pct"] == pytest.approx(0.32, abs=0.01)
    assert m["peak_time"] == pytest.approx(0.145, abs=0.002)
    tbl = {r["Kp"]: r for r in ct.p_gain_table()}
    assert tbl[1]["OS_pct"] == pytest.approx(30.5, abs=0.05) and tbl[1]["ess_pct"] == pytest.approx(50.0)
    assert tbl[9]["zeta"] == pytest.approx(0.16, abs=0.005)


def test_pi_removes_steady_state_error():
    n, d = ct.closed_loop(ct.controller("PI", 1, 10), (ct.GS_NUM, ct.GS_DEN))
    assert ct.is_stable(d) and ct.dc_gain(n, d) == pytest.approx(1.0)


def test_identification_worked_example():
    r = ct.identify_from_step(16.3, 0.145, 19.6, 20, 0.03677, 0.01686)
    assert r["zeta"] == pytest.approx(0.5, abs=0.002) and r["wn"] == pytest.approx(25, abs=0.1)
    assert r["Ks"] == pytest.approx(11.46, abs=0.05)


def test_serial_link_with_stream():
    link = SerialLink()
    assert link.connect("TEST", stream=io.BytesIO(FIRMWARE_LOG.encode()))
    time.sleep(0.4)
    link.drain()
    assert len(link.assembler.scans) == 4 and len(link.assembler.events) == 1
    link.disconnect()


def test_threshold_requires_ack():
    class Echo(io.BytesIO):
        def write(self, b):
            return len(b)
    link = SerialLink()
    link.connect("TEST", stream=Echo(b"THRESHOLD: 15.00\n"))
    time.sleep(0.3)
    link.drain()
    assert link.send_threshold(100)
    assert link.threshold_status == "pending"
    link.assembler.feed("ACK THRESHOLD: 100.00", 1.0)
    assert link.threshold_status == "acknowledged"
    link.disconnect()


def test_reports_build():
    import pandas as pd
    df = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    assert reports.to_excel({"s": df})[:2] == b"PK"
    assert reports.to_csv_zip({"s": df})[:2] == b"PK"
