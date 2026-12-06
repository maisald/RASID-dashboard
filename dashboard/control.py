"""Control settings and demo-model behavior. Sliders stay outside the refresh loop."""

from datetime import timedelta

import streamlit as st

from dashboard.charts import PLOTLY_CONFIG, command_angle_chart, sweep_distance_chart
from dashboard.components import page_header, status_cards
from dashboard.constants import REFRESH_MS, SAMPLE_PERIOD_S
from dashboard.session import advance_wall, current_params, sample_spacing_deg
from dashboard.simulation import ordered_bounds, samples_frame


def _sliders() -> None:
    aim, logic, noise = st.columns(3)
    with aim:
        st.markdown("**Aim command**")
        st.slider(
            "Sweep speed (degrees per second)",
            min_value=20.0,
            max_value=180.0,
            step=5.0,
            key="speed_deg_s",
            help="How fast the demo moves the aim command. This does not model motor lag.",
        )
        st.slider(
            "Left stop (degrees)",
            min_value=0.0,
            max_value=160.0,
            step=5.0,
            key="angle_min",
            help="Start side of the arc in the demo.",
        )
        st.slider(
            "Right stop (degrees)",
            min_value=20.0,
            max_value=180.0,
            step=5.0,
            key="angle_max",
            help="End side of the arc in the demo.",
        )
    with logic:
        st.markdown("**Range logic**")
        st.slider(
            "Maximum range (cm)",
            min_value=40.0,
            max_value=250.0,
            step=5.0,
            key="range_max_cm",
            help="The model returns no echo farther than this.",
        )
        st.slider(
            "Detection threshold (cm)",
            min_value=10.0,
            max_value=250.0,
            step=5.0,
            key="threshold_cm",
            help="An echo at or inside this distance is counted as a detection.",
        )
    with noise:
        st.markdown("**Demo sensor model**")
        st.slider(
            "Noise (cm)",
            min_value=0.0,
            max_value=15.0,
            step=0.5,
            key="noise_cm",
            help="Random centimeters added to the scene distance. Not a measured accuracy.",
        )
        st.slider(
            "Beam half-width (degrees)",
            min_value=2.0,
            max_value=20.0,
            step=0.5,
            key="beam_half_width_deg",
            help="A demo target within this many degrees of the aim can return an echo.",
        )


def _control_cards() -> None:
    state = st.session_state.sim
    params = current_params()
    lo, hi = ordered_bounds(params)
    if state["last_sweep_duration_s"] is None:
        duration = "Waiting"
        duration_hint = "Finishes when the demo reaches the next stop."
    else:
        duration = f"{state['last_sweep_duration_s']:.2f} s"
        duration_hint = "Simulator clock for the last pass. Not the Arduino loop time."
    samples = "Waiting" if state["last_sweep_samples"] is None else str(state["last_sweep_samples"])
    counted = "Waiting" if state["last_sweep_detections"] is None else str(state["last_sweep_detections"])
    status_cards(
        [
            ("Sweep speed setting", f"{params['speed_deg_s']:.0f} °/s", "Setting. The demo does not measure motor speed."),
            ("Arc in use", f"{lo:.0f}° to {hi:.0f}°", "Stops after the 10° minimum width is applied."),
            ("Last pass duration", duration, duration_hint),
            ("Samples on last pass", samples, f"Demo takes a sample every {SAMPLE_PERIOD_S:.2f} s."),
            ("Detections on last pass", counted, "Unique demo targets counted on that pass."),
            ("Sample spacing", f"{sample_spacing_deg():.1f}°", "Speed times the 0.05 s sample period. A model property."),
        ]
    )
    frame = samples_frame(state["recent_samples"])
    left, right = st.columns(2)
    with left:
        st.plotly_chart(
            command_angle_chart(frame),
            use_container_width=True,
            config=PLOTLY_CONFIG,
            key="control_angle",
        )
        st.caption("The line is the aim command the demo sent to itself. There is no second angle sensor in this model.")
    with right:
        rows = state["last_sweep_rows"] or state["current_sweep"]
        title = "Last completed pass" if state["last_sweep_rows"] else "Current pass"
        st.plotly_chart(
            sweep_distance_chart(rows, params["threshold_cm"], title),
            use_container_width=True,
            config=PLOTLY_CONFIG,
            key="control_profile",
        )
        st.caption("Simulated distance along the pass. Change the threshold and the gold points move with the rule, not with a new experiment.")


@st.fragment(run_every=timedelta(milliseconds=REFRESH_MS))
def control_live() -> None:
    advance_wall()
    _control_cards()


def render_control() -> None:
    page_header(
        "Control & Performance",
        "Settings for the demo model, and the behavior those settings create.",
    )
    st.write(
        "Move the sliders to see the scope and the log change. "
        "These controls do not talk to an Arduino. "
        "When you later run the real system, replace this page's readings with the speed, arc, and threshold you actually command, and with times you measure on the board."
    )
    _sliders()
    st.write(
        "Sweep speed only changes how fast the command moves. "
        "Maximum range cuts off far echoes. "
        "The threshold decides which echoes are counted. "
        "Noise and beam width belong to the toy sensor, so you can see how a cutoff behaves. "
        "They are not a measurement of your module."
    )
    control_live()
