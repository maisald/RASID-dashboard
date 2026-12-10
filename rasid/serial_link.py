"""Background serial reader for Live mode (PySerial).

One SerialLink lives in st.session_state. A daemon thread reads lines from the
port into a thread-safe buffer; the Streamlit script drains that buffer into a
TelemetryAssembler on each refresh. Nothing here invents data: if the port is
closed or silent, the buffers stay empty.
"""
from __future__ import annotations

import queue
import threading
import time
from typing import Optional

from .parser import TelemetryAssembler

try:
    import serial  # pyserial
    from serial.tools import list_ports
except Exception:  # pragma: no cover - pyserial missing
    serial = None
    list_ports = None

BAUD = 115200  # Serial.begin(115200) in RASID_CLOSED_LOOP.ino


def available_ports() -> list[tuple[str, str]]:
    if list_ports is None:
        return []
    out = []
    for p in sorted(list_ports.comports(), key=lambda p: p.device):
        out.append((p.device, p.description or ""))
    return out


class SerialLink:
    def __init__(self) -> None:
        self.port_name: Optional[str] = None
        self._ser = None
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._q: "queue.Queue[tuple[float, str]]" = queue.Queue()
        self.error: Optional[str] = None
        self.connected_at: Optional[float] = None
        self.last_packet_at: Optional[float] = None
        self.lines_received = 0
        self.assembler = TelemetryAssembler()
        self.threshold_requested: Optional[float] = None
        self.threshold_requested_at: Optional[float] = None

    # ----- connection -------------------------------------------------
    @property
    def is_connected(self) -> bool:
        return self._ser is not None and self._thread is not None and self._thread.is_alive()

    def connect(self, port: str, baud: int = BAUD, stream=None) -> bool:
        """Open `port`. `stream` lets tests inject a file-like object."""
        self.disconnect()
        self.error = None
        try:
            if stream is not None:
                self._ser = stream
            else:
                if serial is None:
                    raise RuntimeError("pyserial is not installed")
                self._ser = serial.Serial(port, baud, timeout=0.2)
        except Exception as exc:  # report, don't crash the UI
            self.error = f"{type(exc).__name__}: {exc}"
            self._ser = None
            return False
        self.port_name = port
        self.assembler = TelemetryAssembler()
        self.lines_received = 0
        self.connected_at = time.time()
        self.last_packet_at = None
        self.threshold_requested = None
        self._stop.clear()
        self._thread = threading.Thread(target=self._reader, daemon=True, name="rasid-serial")
        self._thread.start()
        return True

    def disconnect(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        if self._ser is not None:
            try:
                self._ser.close()
            except Exception:
                pass
        self._ser = None
        self._thread = None

    def _reader(self) -> None:
        buf = b""
        while not self._stop.is_set():
            try:
                chunk = self._ser.readline()
            except Exception as exc:
                self.error = f"Read error: {type(exc).__name__}: {exc}"
                break
            if not chunk:
                if hasattr(self._ser, "in_waiting"):
                    continue
                # File-like test stream exhausted.
                time.sleep(0.05)
                continue
            buf += chunk if isinstance(chunk, bytes) else chunk.encode()
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                self._q.put((time.time(), line.decode("utf-8", errors="replace")))
        # thread ends; is_connected becomes False

    # ----- data -------------------------------------------------------
    def drain(self) -> int:
        """Move received lines into the assembler. Returns number of lines."""
        n = 0
        while True:
            try:
                t, line = self._q.get_nowait()
            except queue.Empty:
                break
            rel = t - (self.connected_at or t)
            self.assembler.feed(line, rel)
            self.last_packet_at = t
            n += 1
        self.lines_received += n
        return n

    def send_threshold(self, cm: float) -> bool:
        """Request a new detection threshold.

        Only the modified sketch understands this command. It is reported as
        active only after the board answers "ACK THRESHOLD: <cm>".
        """
        if not self.is_connected:
            return False
        try:
            self._ser.write(f"SET_THRESHOLD {cm:.1f}\n".encode())
            self.threshold_requested = float(cm)
            self.threshold_requested_at = time.time()
            return True
        except Exception as exc:
            self.error = f"Write error: {type(exc).__name__}: {exc}"
            return False

    @property
    def threshold_status(self) -> str:
        """'acknowledged' | 'pending' | 'rejected' | 'not_sent'"""
        a = self.assembler
        if self.threshold_requested is None:
            return "acknowledged" if a.threshold_acked is not None else "not_sent"
        if a.threshold_acked is not None and abs(a.threshold_acked - self.threshold_requested) < 0.051:
            return "acknowledged"
        if a.threshold_error:
            return "rejected"
        return "pending"
