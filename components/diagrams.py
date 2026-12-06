"""diagrams.py - engineering block diagrams (Plotly shapes, with hover tooltips) and the sequence strip."""
from __future__ import annotations

import html

import plotly.graph_objects as go

from core.config import BG, BG2, DANGER, GOLD, GREEN, MUTED, NEUTRAL, SAGE, WARNING, WHITE

BLUE = "#7FB7E8"


def _canvas(xr, yr, height) -> go.Figure:
    fig = go.Figure()
    fig.update_xaxes(visible=False, range=xr, fixedrange=True)
    fig.update_yaxes(visible=False, range=yr, fixedrange=True)
    fig.update_layout(height=height, margin=dict(l=4, r=4, t=4, b=4), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", showlegend=False, hoverlabel=dict(bgcolor=BG, font_color=WHITE, align="left"))
    return fig


def _block(fig, x0, y0, x1, y1, title, sub="", hover="", fill=GREEN, border=GOLD, dash=None, size=13):
    fig.add_shape(type="rect", x0=x0, y0=y0, x1=x1, y1=y1, fillcolor=fill, line=dict(color=border, width=2, dash=dash),
                  layer="below")
    txt = f"<b>{title}</b>" + (f"<br><span style='font-size:{size - 3}px;color:{MUTED}'>{sub}</span>" if sub else "")
    fig.add_annotation(x=(x0 + x1) / 2, y=(y0 + y1) / 2, text=txt, showarrow=False, font=dict(color=WHITE, size=size))
    if hover:
        fig.add_trace(go.Scatter(x=[(x0 + x1) / 2], y=[(y0 + y1) / 2], mode="markers", hoverinfo="text",
                                 hovertext=hover, marker=dict(size=70, opacity=0)))


def _label(fig, x, y, text, color=MUTED, size=11, anchor="center"):
    fig.add_annotation(x=x, y=y, text=text, showarrow=False, font=dict(color=color, size=size), xanchor=anchor)


def _arrow(fig, x0, y0, x1, y1, label="", color=WHITE, dash=None, lx=None, ly=None):
    fig.add_annotation(x=x1, y=y1, ax=x0, ay=y0, xref="x", yref="y", axref="x", ayref="y", text="", showarrow=True,
                       arrowhead=2, arrowsize=1.3, arrowwidth=2, arrowcolor=color)
    if dash:
        fig.add_shape(type="line", x0=x0, y0=y0, x1=x1, y1=y1, line=dict(color=color, width=2, dash=dash))
    if label:
        _label(fig, lx if lx is not None else (x0 + x1) / 2, ly if ly is not None else (y0 + y1) / 2 + 2.6, label, color=color)


def _path(fig, pts, label="", color=WHITE, dash=None, lx=None, ly=None):
    for (xa, ya), (xb, yb) in zip(pts[:-2], pts[1:-1]):
        fig.add_shape(type="line", x0=xa, y0=ya, x1=xb, y1=yb, line=dict(color=color, width=2, dash=dash))
    (xa, ya), (xb, yb) = pts[-2], pts[-1]
    _arrow(fig, xa, ya, xb, yb, color=color)
    if label and lx is not None:
        _label(fig, lx, ly, label, color=color)


# --------------------------------------------------------------------------- #
def open_loop_diagram(height=420) -> go.Figure:
    """Recorded experiment: commanded angle -> servo -> mechanism. HC-SR04 only logs distance."""
    f = _canvas([0, 110], [-2, 63], height)
    _block(f, 2, 8, 24, 54, "Arduino UNO R3", "servo.write(θcmd)<br>pulseIn() → distance<br>classify · print CSV",
           "Arduino UNO R3 (firmware in the workbook 'Arduino Code' sheet).<br>Commands the servo through a pre-set 0→180→0° sequence (10° steps, 500 ms each)<br>"
           "and calculates distance = echo_time × 0.0343 / 2.")
    _block(f, 32, 40, 50, 54, "SG90 servo", "actuator", "SG90 micro servo, signal on D5, powered by the regulated MB102 5 V rail.<br>"
           "Its internal position sensor is NOT available to the Arduino.")
    _block(f, 58, 40, 78, 54, "Mechanical", "scanning system", "Servo horn + HC-SR04 bracket. Moves the sensor to the commanded angle.")
    _block(f, 86, 40, 108, 54, "Actual angle θ(t)", "not measured", "The real shaft angle is never measured by the prototype,<br>so it cannot be compared with the command.",
           fill=BG2, border=NEUTRAL, dash="dash")
    _block(f, 58, 8, 78, 22, "HC-SR04", "distance along θ", "Ultrasonic sensor: TRIG on D2, ECHO on D3.<br>Measures the distance to the nearest object in the scan direction (not the servo angle).")
    _block(f, 86, 8, 108, 22, "RASID dashboard", "Streamlit · PySerial", "Receives Time_s, Angle_deg, Distance_cm, Danger over USB serial.<br>"
           "Validates, classifies and plots the data.")
    _arrow(f, 24, 47, 32, 47, "PWM (D5)")
    _arrow(f, 50, 47, 58, 47, "torque")
    _arrow(f, 78, 47, 86, 47, "no sensor", color=NEUTRAL, dash="dot")
    _arrow(f, 68, 40, 68, 22, "")
    _label(f, 69.5, 31, "sensor looks along θ", anchor="left")
    _arrow(f, 58, 15, 24, 15, "echo pulse (D3) · trigger (D2)", lx=41, ly=18)
    _path(f, [(14, 8), (14, 2), (97, 2), (97, 8)], "USB serial · 9600 baud · CSV", lx=55, ly=4.6)
    _label(f, 55, 59.5, "OPEN LOOP — the measured distance never corrects the commanded angle θcmd", color=WARNING, size=13)
    _label(f, 41, 56.5, "θcmd  (predetermined scan)", color=GOLD, size=11)
    return f


def closed_loop_diagram(height=380) -> go.Figure:
    """Theoretical unity-feedback loop used for the course analysis."""
    f = _canvas([0, 110], [0, 52], height)
    f.add_shape(type="circle", x0=13, y0=30, x1=19, y1=36, fillcolor=GREEN, line=dict(color=GOLD, width=2))
    f.add_trace(go.Scatter(x=[16], y=[33], mode="markers", hoverinfo="text", marker=dict(size=40, opacity=0),
                           hovertext="Summing junction: e(t) = r(t) − y(t)<br>Negative feedback: the measured output is subtracted from the reference."))
    _label(f, 11.6, 35.2, "+", color=WHITE, size=16)
    _label(f, 17.9, 27.6, "−", color=DANGER, size=20)
    _block(f, 28, 27, 46, 39, "Controller C(s)", "P · PI · PD · PID", "C(s) turns the error into the control input u(t).<br>P: Kp · PI: Kp+Ki/s · PD: Kp+Kd·s · PID: Kp+Ki/s+Kd·s")
    _block(f, 58, 27, 78, 39, "Plant Gp(s)", "Ka / (s(ms+b))", "Course model m·x'' + b·x' = Ka·u.<br>For the prototype the rotational form Kτ / (s(Js+bθ)) applies; J, bθ, Kτ are NOT identified yet.")
    _block(f, 40, 4, 68, 18, "Feedback sensor H(s) = 1", "needs a real measurement of y(t)",
           "Required for closed-loop control: an independent angle sensor (potentiometer / encoder) on the output shaft.<br>"
           "A standard SG90 does NOT provide this signal; the HC-SR04 measures distance, not angle.",
           fill=BG2, border=WARNING, dash="dash")
    _arrow(f, 3, 33, 13, 33, "r(t)  reference", lx=8, ly=36.5)
    _arrow(f, 19, 33, 28, 33, "e(t)", lx=23.5, ly=36)
    _arrow(f, 46, 33, 58, 33, "u(t)", lx=52, ly=36)
    _arrow(f, 78, 33, 104, 33, "y(t)  output", lx=95, ly=36.5)
    f.add_trace(go.Scatter(x=[90], y=[33], mode="markers", hoverinfo="skip", marker=dict(size=9, color=WHITE)))
    _path(f, [(90, 33), (90, 11), (68, 11)], "", color=WARNING)
    _path(f, [(40, 11), (16, 11), (16, 30)], "ym(t)  measured output", color=WARNING, lx=28, ly=14)
    _label(f, 55, 48.5, "THEORETICAL course-model loop — not implemented on the physical prototype", color=BLUE, size=13)
    _label(f, 55, 44.5, "e(t) = r(t) − y(t)        T(s) = C·Gp / (1 + C·Gp)", color=GOLD, size=12)
    return f


def hardware_diagram(height=470) -> go.Figure:
    """Documented wiring from the workbook 'Parts & Setup' sheet."""
    f = _canvas([0, 112], [-6, 63], height)
    _block(f, 2, 24, 20, 40, "PC · RASID", "Streamlit + PySerial", "Dashboard computer (macOS). Reads the Arduino over USB serial at 9600 baud.")
    _block(f, 32, 10, 54, 56, "Arduino UNO R3", "D5 · D2 · D3<br>5 V · GND", "Microcontroller. USB powered. Runs the open-loop scan sketch.")
    _block(f, 72, 44, 98, 57, "SG90 servo", "signal D5 · red 5 V (MB102) · brown GND", "Scanning actuator. Powered ONLY from the regulated MB102 5 V rail.")
    _block(f, 72, 26, 98, 39, "HC-SR04", "VCC Arduino 5 V · TRIG D2 · ECHO D3", "Ultrasonic distance sensor, powered from the Arduino 5 V pin.")
    _block(f, 72, 4, 98, 17, "MB102 supply", "5 V rail → servo only", "Breadboard power module. 5 V output powers the servo only.", fill=BG2)
    _block(f, 56, 4, 68, 17, "9 V DC", "adapter", "9 V adapter into the MB102 input. Check polarity and current rating.", fill=BG2, size=11)
    _arrow(f, 20, 34, 32, 34, "")
    _arrow(f, 32, 30, 20, 30, "USB serial", lx=26, ly=36.8, color=SAGE)
    _arrow(f, 54, 51, 72, 51, "D5 · PWM signal", lx=63, ly=53.8)
    _arrow(f, 54, 36, 72, 36, "D2 · TRIG", lx=63, ly=38.6)
    _arrow(f, 72, 30, 54, 30, "D3 · ECHO", lx=63, ly=27.2)
    _arrow(f, 68, 10.5, 72, 10.5, "")
    _path(f, [(98, 10.5), (102, 10.5), (102, 50.5), (98, 50.5)], "+5 V servo", color=WARNING, lx=107, ly=31)
    _path(f, [(43, 10), (43, -3), (85, -3), (85, 4)], "Common GND: Arduino · MB102 · servo · HC-SR04", color=MUTED, dash="dot", lx=64, ly=-4.8)
    _label(f, 56, 60.5, "Never join MB102 +5 V to Arduino +5 V while USB-powered · never apply 9 V to the servo or HC-SR04", color=DANGER, size=12)
    return f


SEQUENCE = [
    ("Set scanning angle", "Loop picks the next angle (0→180→0°, 10° steps)."),
    ("Command the servo", "servo.write(angle) sends a PWM command (D5)."),
    ("Wait to settle", "delay(500 ms) lets the SG90 reach the position."),
    ("Trigger HC-SR04", "10 µs pulse on TRIG (D2)."),
    ("Measure Echo pulse", "pulseIn(ECHO, HIGH, 30 000 µs) on D3."),
    ("Calculate distance", "d = echo_time × 0.0343 / 2  (cm)."),
    ("Classify measurement", "YES ≤ 5 cm · NO > 5 cm · UNKNOWN if no echo."),
    ("Send over USB serial", "Time_s,Angle_deg,Distance_cm,Danger at 9600 baud."),
    ("Display on RASID", "Parse · validate · plot on the radar."),
    ("Store & analyse", "Raw + valid datasets, charts, CSV, report."),
]


def sequence_html() -> str:
    boxes = "".join(f'<div class="step"><b>{html.escape(t)}</b>{html.escape(d)}</div>' for t, d in SEQUENCE)
    return f'<div class="steps">{boxes}</div>'
