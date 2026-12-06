"""Run:  python tests/test_serial.py   (uses a fake serial port - no Arduino needed)"""
import sys, os, time, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.serial_reader import SerialManager, parse_line
from core.data_processing import build_records, classify_records

# ---- parser
assert parse_line("Time_s,Angle_deg,Distance_cm,Danger").kind == "header"
r = parse_line("1.50,0,15.81,NO"); assert r.kind == "record" and r.record["Distance_cm"] == 15.81 and r.record["Danger"] == "NO"
r = parse_line("3.05,30,NO READING,UNKNOWN"); assert r.kind == "record" and r.record["Distance_cm"] == "NO READING"
r = parse_line("4.57,60,3.93,YES,90"); assert r.record["Servo2_Target"] == 90
assert parse_line("Servo ready").kind == "message"
assert parse_line("abc,def,1,2").kind == "malformed"
assert parse_line("1,2,3").kind == "malformed"
assert parse_line("1.0,50,inf,NO").record["Distance_cm"] == "inf"      # non-finite kept as text, classified UNKNOWN later
assert parse_line("").kind == "empty"

# ---- fake port: header, good lines, noise, malformed, then a cable pull
class FakeSerial:
    def __init__(self, lines): self.lines = list(lines); self.closed = False
    def readline(self):
        time.sleep(0.01)
        if not self.lines: time.sleep(0.05); return b""
        item = self.lines.pop(0)
        if isinstance(item, Exception): raise item
        return item.encode()
    def close(self): self.closed = True

lines = ["Time_s,Angle_deg,Distance_cm,Danger\n", "1.50,0,15.81,NO\n", "debug: hello\n", "2.01,10,3.9,YES\n",
         "garbage,,,\n", "3.05,30,NO READING,UNKNOWN\n", "3.56,40,0,NO\n", "4.0,20,-1,NO\n", OSError("device disconnected")]
fake = FakeSerial(lines)
m = SerialManager(serial_factory=lambda port, baud: fake)
ok, msg = m.connect("/dev/cu.fake", 9600); assert ok, msg
ok2, _ = m.connect("/dev/cu.fake", 9600); assert not ok2, "second connection must be refused"
time.sleep(0.5)
n1 = m.drain(); n2 = m.drain(); n3 = m.drain()
assert n1 == 5 and n2 == 0 and n3 == 0, (n1, n2, n3)          # repeated drains (= Streamlit reruns) add nothing
assert m.status == "LOST", m.status
df = m.snapshot(); assert len(df) == 5
rej = m.rejects(); assert set(rej.kind) == {"message", "malformed"}, rej
cl = classify_records(build_records(df, "LIVE MODE"), 100)
print(cl[["record_id", "angle_deg", "distance_original", "classification", "servo2_target"]].to_string())
assert list(cl.classification) == ["DETECTED", "DANGER", "UNKNOWN", "UNKNOWN", "UNKNOWN"]   # 0 and -1 are invalid, not zero-distance objects
assert cl.servo2_target.isna().all()
assert fake.closed
# reconnect works after loss
fake2 = FakeSerial(["Time_s,Angle_deg,Distance_cm,Danger\n", "0.5,0,20.0,NO\n"])
m._factory = lambda p, b: fake2
assert m.connect("/dev/cu.fake")[0]; time.sleep(0.3); assert m.drain() == 1 and len(m.snapshot()) == 6
m.disconnect(); assert m.status == "DISCONNECTED" and fake2.closed
# open failure message
def bad(p, b): raise OSError("[Errno 16] Resource busy: '/dev/cu.usbmodem1301'")
m2 = SerialManager(serial_factory=bad); ok, msg = m2.connect("/dev/cu.usbmodem1301"); assert not ok and "Serial Monitor" in msg and m2.status == "ERROR"
# run id on Arduino restart
m3 = SerialManager(serial_factory=lambda p, b: FakeSerial(["10.0,0,10,NO\n", "10.5,10,10,NO\n", "0.5,0,10,NO\n"]))
m3.connect("x"); time.sleep(0.3); m3.drain(); assert list(m3.snapshot().run_id) == [1, 1, 2]; m3.disconnect()
print("serial tests passed")
