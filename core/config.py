"""Shared constants: palette, thresholds and the course example parameters."""

# ---- palette (from the RASID design brief) ---------------------------------
BG = "#092D22"
BG2 = "#103B2E"
GREEN = "#145C42"
SAGE = "#65A982"
GOLD = "#C7A65B"
WHITE = "#FFFFFF"
MUTED = "#B8C9C0"
DANGER = "#E53935"
WARNING = "#F0A43A"
NEUTRAL = "#89969A"

CLASS_COLORS = {
    "DANGER": DANGER,
    "DETECTED": SAGE,
    "OUT OF RANGE": WARNING,
    "UNKNOWN": NEUTRAL,
}
CLASS_ORDER = ["DANGER", "DETECTED", "OUT OF RANGE", "UNKNOWN"]

# ---- radar / sensor ----------------------------------------------------------
DANGER_THRESHOLD_CM = 5.0           # fixed by the project: danger if 0 < d <= 5 cm
DEFAULT_MAX_RANGE_CM = 100.0        # configurable radar display / validity range
RANGE_OPTIONS_CM = [25, 50, 100, 150, 200, 300, 400]
HC_SR04_DATASHEET_MAX_CM = 400.0
SPEED_OF_SOUND_CM_PER_US = 0.0343   # d = echo_time * 0.0343 / 2

# ---- serial ------------------------------------------------------------------
DEFAULT_BAUD = 9600
BAUD_OPTIONS = [9600, 19200, 38400, 57600, 115200]
MAX_LIVE_RECORDS = 50_000

# ---- documented open-loop experiment (Methodology / Arduino Code sheets) ----------
SCAN_STEP_DEG = 10
SCAN_DELAY_MS = 500

# ---- MEN 322 course example (illustrative values, NOT identified from the prototype) ----
COURSE_M = 1.0
COURSE_B = 2.0
COURSE_KA = 1.0
COURSE_KP = 9.0
COURSE_KI = 1.0
COURSE_KD = 4.0

# design requirements from the course material
REQ_SETTLING_S = 2.0
REQ_OVERSHOOT_PCT = 10.0
REQ_ESS = 0.0

CONTROLLERS = ["P", "PI", "PD", "PID"]
CONTROLLER_COLORS = {"P": GOLD, "PI": SAGE, "PD": "#7FB7E8", "PID": "#D98BC8"}

PROJECT_NAME = "RASID"
PROJECT_AR = "رَاصِد"
PROJECT_LONG = "Radar-Based Autonomous Surveillance & Intelligent Detection"
PROJECT_SUB = "Arduino-Based Radar Detection, Target Tracking & Control System"
COURSE = "MEN 322 – System Dynamics & Control"
DISCLAIMER = ("RASID is an educational radar-detection and control prototype for a university course. "
              "It is not an operational defence or security system.")
