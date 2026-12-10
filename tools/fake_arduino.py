"""DEVELOPER TEST TOOL (Linux/macOS): a virtual serial port that speaks the
RASID firmware's text protocol, so Live mode can be tested without hardware.

It REPLAYS the recorded 'closed loop test.xlsx' scan data line by line in the
exact Serial.print format of RASID_CLOSED_LOOP_THRESHOLD.ino, re-emits the
recorded target events, and answers SET_THRESHOLD commands with an ACK.
It is a replay of recorded data, not a live measurement: never use its output
as experimental results.

    python tools/fake_arduino.py          # prints the port path to connect to
"""
from __future__ import annotations

import os
import pty
import select
import sys
import time
import tty
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rasid import data_io  # noqa: E402


def main(interval=0.25):
    master, slave = pty.openpty()
    tty.setraw(slave)
    print(f"Virtual RASID board on: {os.ttyname(slave)}  (Ctrl+C to stop)", flush=True)
    scans = data_io.load_closed_loop_scans()
    events = data_io.load_closed_loop_events().set_index("scan_record")
    buf = b""

    def send(line: str):
        os.write(master, (line + "\r\n").encode())

    send("RASID SYSTEM STARTED")
    send("AUTOMATIC SCANNING...")
    send("THRESHOLD: 15.00")
    while True:
        for r in scans.itertuples():
            r_, _, _ = select.select([master], [], [], interval)
            if r_:
                buf += os.read(master, 256)
                while b"\n" in buf:
                    cmd, buf = buf.split(b"\n", 1)
                    cmd = cmd.decode(errors="ignore").strip()
                    if cmd.startswith("SET_THRESHOLD"):
                        try:
                            v = float(cmd.split()[1])
                            send(f"ACK THRESHOLD: {v:.2f}" if 10 <= v <= 200 else "ERR THRESHOLD out of range (10-200)")
                        except (IndexError, ValueError):
                            send("ERR THRESHOLD missing value")
            send(f"Scan Angle: {int(r.angle)} | Distance: {float(r.distance):.2f}")
            if r.record in events.index:
                e = events.loc[r.record]
                send("TARGET DETECTED")
                send(f"Distance: {float(e.distance_cm):.2f} cm")
                send(f"Detected Angle: {int(e.detected_angle)}")
                send(f"Initial Servo 2 Angle: {int(e.initial_servo2)}")
                send(f"Corrected Angle: {int(e.corrected_angle)}")
                time.sleep(min(1.0, interval * 4))
                send("CORRECTION APPLIED")
                send(f"Final Servo 2 Angle: {int(e.final_servo2)}")
                send("RESUMING SCANNING SOON...")
                time.sleep(min(0.5, interval * 2))
                send("AUTOMATIC SCANNING RESUMED")


if __name__ == "__main__":
    try:
        main(float(sys.argv[1]) if len(sys.argv) > 1 else 0.25)
    except KeyboardInterrupt:
        pass
