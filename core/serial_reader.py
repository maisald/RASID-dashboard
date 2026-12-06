"""
serial_reader.py - LIVE MODE link to the Arduino (PySerial, background thread, thread-safe queue).

Firmware protocol (from the workbook's "Arduino Code" sheet, 9600 baud):
    Time_s,Angle_deg,Distance_cm,Danger            <- header, printed once after reset
    1.50,0,15.81,NO
    3.05,30,NO READING,UNKNOWN                      <- no echo before the 30 ms timeout
An optional 5th column  Servo2_Target  is accepted. If it is absent (as in the current firmware)
the value is stored as NaN and shown as "unavailable" - it is never invented.

Design rules
  * ONE SerialManager exists per Streamlit server (st.cache_resource), so reruns never open a 2nd port.
  * The reader thread only reads lines, parses them and puts the result on a queue.
  * The Streamlit side calls drain(): each queue item is consumed exactly once -> no duplicate records.
  * Non-CSV text ("messages") and malformed lines go to a reject log, never into the data.
"""
from __future__ import annotations

import math
import queue
import threading
import time
from collections import deque
from dataclasses import dataclass, field

import pandas as pd

from core.config import MAX_LIVE_RECORDS

MISSING_TOKENS = {"", "NO READING", "NAN", "NONE", "NULL", "UNKNOWN", "N/A", "NA", "INF", "-INF"}


@dataclass
class ParseResult:
    kind: str                       # record | header | message | malformed | empty
    text: str = ""
    record: dict = field(default_factory=dict)
    reason: str = ""


def _to_float(token: str):
    try:
        v = float(token)
    except (TypeError, ValueError):
        return math.nan
    return v if math.isfinite(v) else math.nan


def parse_line(line: str) -> ParseResult:
    """Turn one serial line into a ParseResult. Never raises."""
    text = (line or "").strip().lstrip("﻿")
    if not text:
        return ParseResult("empty")
    if text.lower().startswith("time_s"):
        cols = [c.strip() for c in text.split(",")]
        return ParseResult("header", text, {"has_servo2": len(cols) >= 5})
    if "," not in text:
        return ParseResult("message", text, reason="not CSV (debug / status text)")

    parts = [p.strip() for p in text.split(",")]
    if len(parts) not in (4, 5):
        return ParseResult("malformed", text, reason=f"{len(parts)} fields, expected 4 or 5")
    t, a = _to_float(parts[0]), _to_float(parts[1])
    if math.isnan(t) or math.isnan(a):
        return ParseResult("malformed", text, reason="Time_s or Angle_deg is not a finite number")

    dist_text = parts[2]
    dist = _to_float(dist_text) if dist_text.upper() not in MISSING_TOKENS else math.nan
    danger = parts[3].upper()
    servo2 = _to_float(parts[4]) if len(parts) == 5 else math.nan
    return ParseResult("record", text, {"Time_s": t, "Angle_deg": a, "Distance_cm": dist if not math.isnan(dist) else dist_text or None,
                                        "Danger": danger, "Servo2_Target": servo2})


def list_ports() -> list[str]:
    """Serial ports found by PySerial (e.g. /dev/cu.usbmodem1301 on macOS). [] if PySerial is missing."""
    try:
        from serial.tools import list_ports as lp
        ports = [p.device for p in lp.comports()]
    except Exception:
        return []
    return sorted(ports, key=lambda p: (("usbmodem" not in p and "usbserial" not in p and "ttyACM" not in p), p))


class SerialManager:
    """Owns the serial port, the reader thread and the session dataset."""

    def __init__(self, serial_factory=None, max_records: int = MAX_LIVE_RECORDS):
        self._factory = serial_factory
        self._max = max_records
        self._lock = threading.RLock()
        self._queue: queue.Queue = queue.Queue()
        self._records: list[dict] = []
        self._rejects: deque = deque(maxlen=300)
        self._thread: threading.Thread | None = None
        self._stop: threading.Event | None = None
        self._ser = None
        self.status = "DISCONNECTED"          # DISCONNECTED | CONNECTED | LOST | ERROR
        self.port: str | None = None
        self.baud = 9600
        self.last_error = ""
        self.has_servo2_column = False
        self.run_id = 1
        self.counts = dict(lines=0, records=0, headers=0, messages=0, malformed=0)
        self._last_ts = -math.inf
        self.last_rx = None

    # ---- connection --------------------------------------------------------
    @property
    def connected(self) -> bool:
        return self.status == "CONNECTED" and self._thread is not None and self._thread.is_alive()

    def connect(self, port: str, baud: int = 9600) -> tuple[bool, str]:
        with self._lock:
            if self.connected:
                return False, f"Already connected to {self.port}. Disconnect first."
            self._join_old()
            try:
                if self._factory is not None:
                    ser = self._factory(port, baud)
                else:
                    import serial  # PySerial
                    ser = serial.Serial(port, baud, timeout=0.2)
            except Exception as exc:  # noqa: BLE001 - show any open failure to the user
                self.status, self.last_error = "ERROR", self._explain(exc, port)
                return False, self.last_error
            self._ser, self.port, self.baud = ser, port, baud
            self.status, self.last_error = "CONNECTED", ""
            self._stop = threading.Event()
            self._thread = threading.Thread(target=self._run, args=(ser, self._stop), daemon=True, name="rasid-serial")
            self._thread.start()
            return True, f"Connected to {port} at {baud} baud."

    def disconnect(self) -> None:
        with self._lock:
            if self._stop is not None:
                self._stop.set()
            self._join_old()
            if self.status != "ERROR":
                self.status = "DISCONNECTED"

    def _join_old(self) -> None:
        th, ser = self._thread, self._ser
        if th is not None and th.is_alive():
            th.join(timeout=1.5)
        if ser is not None:
            try:
                ser.close()
            except Exception:  # noqa: BLE001
                pass
        self._thread, self._ser = None, None

    @staticmethod
    def _explain(exc: Exception, port: str) -> str:
        msg = str(exc)
        hint = ""
        low = msg.lower()
        if "busy" in low or "resource" in low or "permission" in low or "access" in low:
            hint = " Close the Arduino IDE Serial Monitor (or any other program using this port) and try again."
        elif "no such file" in low or "could not open" in low:
            hint = " Check the USB cable and press 'Refresh ports'."
        return f"Could not open {port}: {msg}.{hint}"

    # ---- reader thread -----------------------------------------------------
    def _run(self, ser, stop: threading.Event) -> None:
        try:
            while not stop.is_set():
                raw = ser.readline()
                if not raw:
                    continue
                line = raw.decode("utf-8", errors="replace") if isinstance(raw, (bytes, bytearray)) else str(raw)
                self._queue.put((time.time(), parse_line(line)))
        except Exception as exc:  # noqa: BLE001 - unplugged cable, port vanished, ...
            if not stop.is_set():
                with self._lock:
                    self.status, self.last_error = "LOST", f"Connection lost: {exc}"
        finally:
            try:
                ser.close()
            except Exception:  # noqa: BLE001
                pass

    # ---- main-thread side --------------------------------------------------
    def drain(self) -> int:
        """Move everything currently on the queue into the session dataset. Returns #new records."""
        new = 0
        with self._lock:
            while True:
                try:
                    rx, res = self._queue.get_nowait()
                except queue.Empty:
                    break
                self.counts["lines"] += 1
                self.last_rx = rx
                if res.kind == "record":
                    r = dict(res.record)
                    if r["Time_s"] < self._last_ts - 0.5:           # Arduino restarted -> new run
                        self.run_id += 1
                    self._last_ts = r["Time_s"]
                    r["run_id"], r["rx_time"] = self.run_id, rx
                    self._records.append(r)
                    if len(self._records) > self._max:
                        del self._records[: len(self._records) - self._max]
                    self.counts["records"] += 1
                    new += 1
                elif res.kind == "header":
                    self.counts["headers"] += 1
                    self.has_servo2_column = bool(res.record.get("has_servo2"))
                elif res.kind in ("message", "malformed"):
                    self.counts["messages" if res.kind == "message" else "malformed"] += 1
                    self._rejects.append({"time": rx, "kind": res.kind, "text": res.text, "reason": res.reason})
        return new

    def snapshot(self) -> pd.DataFrame:
        """Copy of the session dataset (raw layout: Time_s, Angle_deg, Distance_cm, Danger, ...)."""
        with self._lock:
            rows = list(self._records)
        cols = ["Time_s", "Angle_deg", "Distance_cm", "Danger", "Servo2_Target", "run_id", "rx_time"]
        return pd.DataFrame(rows, columns=cols) if rows else pd.DataFrame(columns=cols)

    def rejects(self) -> pd.DataFrame:
        with self._lock:
            rows = list(self._rejects)
        return pd.DataFrame(rows, columns=["time", "kind", "text", "reason"]) if rows else pd.DataFrame(columns=["time", "kind", "text", "reason"])

    def clear(self) -> None:
        with self._lock:
            self._records.clear()
            self._rejects.clear()
            self.run_id, self._last_ts = 1, -math.inf
            self.counts = dict(lines=0, records=0, headers=0, messages=0, malformed=0)
            while not self._queue.empty():
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    break
