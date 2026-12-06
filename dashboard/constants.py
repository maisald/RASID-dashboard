"""Colors, demo scene, and default simulator settings.

Edit DEMO_TARGETS to move the imaginary objects. Those objects are not
positions measured in a lab. They exist so the dashboard has a scene to draw.
"""

BACKGROUND = "#092D22"
PRIMARY = "#145C42"
SECONDARY = "#65A982"
ACCENT = "#C7A65B"
TEXT = "#FFFFFF"

# Fixed seed so the demo repeats after a reset. This is not a lab trial id.
SEED = 322

# Seconds between range samples inside the demo model.
SAMPLE_PERIOD_S = 0.05

# How often the open page redraws, in milliseconds.
REFRESH_MS = 400

# Caps so the demo does not store an endless log.
MAX_RECENT_SAMPLES = 500
MAX_DETECTIONS = 120

# The illustration on the analysis page uses a fixed arc and beam so the
# picture stays comparable while the live sliders change.
ILLUSTRATION_RANGE_CM = 200.0
ILLUSTRATION_BEAM_HALF_WIDTH_DEG = 7.0
ILLUSTRATION_STEP_DEG = 2.0

DEFAULT_PARAMS = {
    "speed_deg_s": 80.0,
    "angle_min": 0.0,
    "angle_max": 180.0,
    "range_max_cm": 200.0,
    "threshold_cm": 150.0,
    "noise_cm": 1.5,
    "beam_half_width_deg": 7.0,
}

# Imaginary targets. One sits beyond the default 150 cm threshold on purpose,
# so the scope can show an echo that the demo logic does not count.
DEMO_TARGETS = [
    {
        "name": "Demo target A",
        "angle_deg": 40,
        "distance_cm": 55,
        "note": "Inside the default threshold, so the demo can count it.",
    },
    {
        "name": "Demo target B",
        "angle_deg": 92,
        "distance_cm": 125,
        "note": "Inside the default threshold, farther out than A.",
    },
    {
        "name": "Demo target C",
        "angle_deg": 150,
        "distance_cm": 185,
        "note": "Beyond the default threshold, so an echo is drawn but not counted.",
    },
]

LAB_SHEET_GUIDE = [
    ("trial", "Trial number: 1, 2, 3, and so on."),
    ("set_distance_cm", "Distance you set with a ruler or tape, in centimeters."),
    ("set_angle_deg", "Angle you set for the object, in degrees."),
    ("sweep_speed_setting", "Sweep speed you commanded for that trial."),
    ("measured_distance_cm", "Distance your sensor reported, in centimeters."),
    ("detected_yes_no", "Whether your program called it a detection: yes or no."),
    ("notes", "What changed, or anything that went wrong."),
]

BANNER_TEXT = (
    "Simulated demo. Numbers on this page come from a built-in model. "
    "They are not measurements from your Arduino or from a lab trial."
)
