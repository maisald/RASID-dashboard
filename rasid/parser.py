"""Serial-line parser for the RASID firmware.

Every pattern below is taken from the Serial.print / Serial.println calls in
firmware/RASID_CLOSED_LOOP.ino (115200 baud). The optional threshold lines
(THRESHOLD / ACK THRESHOLD / ERR THRESHOLD) exist only in the modified sketch
firmware/RASID_CLOSED_LOOP_THRESHOLD.ino.

The open-loop test sketch in MEN322_Open_Loop_Test.xlsx prints CSV lines
("1.50,0,15.81,NO" or "3.05,30,NO READING,UNKNOWN"); those are recognised too
so the same parser can read open-loop serial logs.

Unrecognised lines are kept as kind="unknown" and never turned into data.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

NUM = r"(-?\d+(?:\.\d+)?)"

# Ordered: the first pattern that matches wins.
PATTERNS: list[tuple[str, re.Pattern]] = [
    # Scanner state, printed once per scan step:  Serial.print("Scan Angle: ") ... (" | Distance: ") ...
    ("scan", re.compile(rf"^Scan Angle:\s*{NUM}\s*\|\s*Distance:\s*{NUM}\s*$", re.I)),
    ("target_detected", re.compile(r"^TARGET DETECTED\s*$", re.I)),
    ("event_distance", re.compile(rf"^Distance:\s*{NUM}\s*cm\s*$", re.I)),
    ("detected_angle", re.compile(rf"^Detected Angle:\s*{NUM}\s*$", re.I)),
    ("initial_servo2", re.compile(rf"^Initial Servo 2 Angle:\s*{NUM}\s*$", re.I)),
    ("corrected_angle", re.compile(rf"^Corrected Angle:\s*{NUM}\s*$", re.I)),
    ("correction_applied", re.compile(r"^CORRECTION APPLIED\s*$", re.I)),
    ("final_servo2", re.compile(rf"^Final Servo 2 Angle:\s*{NUM}\s*$", re.I)),
    ("resuming_soon", re.compile(r"^RESUMING SCANNING SOON\.*\s*$", re.I)),
    ("scan_resumed", re.compile(r"^AUTOMATIC SCANNING RESUMED\s*$", re.I)),
    ("system_started", re.compile(r"^RASID SYSTEM STARTED\s*$", re.I)),
    ("auto_scanning", re.compile(r"^AUTOMATIC SCANNING\.*\s*$", re.I)),
    # Only in the modified threshold sketch:
    ("threshold_ack", re.compile(rf"^ACK THRESHOLD:\s*{NUM}(?:\s*cm)?\s*$", re.I)),
    ("threshold_report", re.compile(rf"^THRESHOLD:\s*{NUM}(?:\s*cm)?\s*$", re.I)),
    ("threshold_err", re.compile(r"^ERR THRESHOLD\b.*$", re.I)),
    # Open-loop test sketch (CSV):
    ("ol_header", re.compile(r"^Time_s,Angle_deg,Distance_cm,Danger\s*$", re.I)),
    ("ol_row", re.compile(rf"^{NUM},{NUM},{NUM},(YES|NO)\s*$", re.I)),
    ("ol_noread", re.compile(rf"^{NUM},{NUM},NO READING,UNKNOWN\s*$", re.I)),
]


@dataclass
class ParsedLine:
    kind: str
    raw: str
    values: dict = field(default_factory=dict)


def parse_line(line: str) -> ParsedLine:
    """Classify one serial line. Never raises."""
    raw = line.rstrip("\r\n")
    s = raw.strip()
    if not s:
        return ParsedLine("empty", raw)
    for kind, rx in PATTERNS:
        m = rx.match(s)
        if not m:
            continue
        g = m.groups()
        v: dict = {}
        if kind == "scan":
            v = {"angle": float(g[0]), "distance": float(g[1])}
        elif kind in ("event_distance", "threshold_ack", "threshold_report"):
            v = {"value": float(g[0])}
        elif kind in ("detected_angle", "initial_servo2", "corrected_angle", "final_servo2"):
            v = {"value": float(g[0])}
        elif kind == "ol_row":
            v = {"time_s": float(g[0]), "angle": float(g[1]), "distance": float(g[2]),
                 "danger": g[3].upper()}
        elif kind == "ol_noread":
            v = {"time_s": float(g[0]), "angle": float(g[1]), "distance": None,
                 "danger": "UNKNOWN"}
        return ParsedLine(kind, raw, v)
    return ParsedLine("unknown", raw)


@dataclass
class TargetEvent:
    event_no: int
    t: float
    scan_record: Optional[int] = None
    distance_cm: Optional[float] = None
    detected_angle: Optional[float] = None
    initial_servo2: Optional[float] = None
    corrected_angle: Optional[float] = None
    final_servo2: Optional[float] = None
    correction_applied: bool = False
    resumed: bool = False


class TelemetryAssembler:
    """Stateful assembler: feeds parsed lines into scan records + target events.

    `t` is a host-side timestamp (seconds); the closed-loop firmware does not
    print its own time, so time in Live mode is the PC receive time.
    """

    def __init__(self) -> None:
        self.scans: list[dict] = []
        self.events: list[TargetEvent] = []
        self.unknown: list[str] = []
        self.log: list[tuple[float, str, str]] = []
        self.threshold_reported: Optional[float] = None
        self.threshold_acked: Optional[float] = None
        self.threshold_error: Optional[str] = None
        self.started = False
        self._open_event: Optional[TargetEvent] = None

    def feed(self, line: str, t: float) -> ParsedLine:
        p = parse_line(line)
        if p.kind == "empty":
            return p
        self.log.append((t, p.kind, p.raw))
        k, v = p.kind, p.values
        if k == "scan":
            self.scans.append({"record": len(self.scans) + 1, "t": t,
                               "angle": v["angle"], "distance": v["distance"]})
        elif k == "ol_row" or k == "ol_noread":
            self.scans.append({"record": len(self.scans) + 1, "t": t,
                               "angle": v["angle"],
                               "distance": v["distance"] if v["distance"] is not None else -1.0,
                               "device_time_s": v["time_s"], "danger": v["danger"]})
        elif k == "target_detected":
            ev = TargetEvent(event_no=len(self.events) + 1, t=t,
                             scan_record=len(self.scans) or None)
            self.events.append(ev)
            self._open_event = ev
        elif self._open_event is not None and k in (
                "event_distance", "detected_angle", "initial_servo2",
                "corrected_angle", "final_servo2", "correction_applied", "scan_resumed"):
            ev = self._open_event
            if k == "event_distance":
                ev.distance_cm = v["value"]
            elif k == "detected_angle":
                ev.detected_angle = v["value"]
            elif k == "initial_servo2":
                ev.initial_servo2 = v["value"]
            elif k == "corrected_angle":
                ev.corrected_angle = v["value"]
            elif k == "final_servo2":
                ev.final_servo2 = v["value"]
            elif k == "correction_applied":
                ev.correction_applied = True
            elif k == "scan_resumed":
                ev.resumed = True
                self._open_event = None
        elif k == "threshold_ack":
            self.threshold_acked = v["value"]
            self.threshold_reported = v["value"]
            self.threshold_error = None
        elif k == "threshold_report":
            self.threshold_reported = v["value"]
        elif k == "threshold_err":
            self.threshold_error = p.raw
        elif k in ("system_started", "auto_scanning"):
            self.started = True
        elif k == "unknown":
            self.unknown.append(p.raw)
        return p


def parse_log_text(text: str):
    """Parse a whole saved serial log. Returns (scans_df, events_df, assembler)."""
    import pandas as pd

    asm = TelemetryAssembler()
    for i, line in enumerate(text.splitlines()):
        asm.feed(line, float(i))  # line index stands in for time in saved logs
    scans = pd.DataFrame(asm.scans)
    events = pd.DataFrame([e.__dict__ for e in asm.events])
    return scans, events, asm
