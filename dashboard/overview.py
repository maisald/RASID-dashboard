"""System overview: what the course project is, and what the demo stands in for."""

from datetime import timedelta

import streamlit as st

from dashboard.charts import PLOTLY_CONFIG, command_angle_chart, range_chart
from dashboard.components import demo_scene_table, page_header, show_html, signal_path, status_cards
from dashboard.constants import REFRESH_MS
from dashboard.session import advance_wall, current_params
from dashboard.simulation import samples_frame


def _fmt_range(state: dict) -> str:
    if not state["last_echo"] or state["last_distance_cm"] is None:
        return "No echo"
    return f"{state['last_distance_cm']:.0f} cm"


def _overview_cards() -> None:
    state = st.session_state.sim
    running = "Running" if st.session_state.running else "Paused"
    direction = "Increasing" if state["direction"] == 1 else "Decreasing"
    counted = len(state["latched_targets"])
    passes = state["sweep_index"]
    status_cards(
        [
            ("Data source", "Simulated", "Built-in demo model. No serial port is open."),
            ("Simulator", running, "Use Pause or Run in the sidebar."),
            ("Aim command", f"{state['angle_deg']:.0f}°", f"Demo command, {direction}. Not a measured angle."),
            ("Latest range", _fmt_range(state), "Simulated echo at the current aim."),
            ("Counted this pass", str(counted), "Demo targets inside the threshold on this pass."),
            ("Completed passes", str(passes), "Counted by the simulator clock."),
        ]
    )
    params = current_params()
    frame = samples_frame(state["recent_samples"])
    left, right = st.columns(2)
    with left:
        st.plotly_chart(
            command_angle_chart(frame),
            use_container_width=True,
            config=PLOTLY_CONFIG,
            key="overview_angle",
        )
        st.caption("Aim command inside the demo. The model has no separate angle sensor.")
    with right:
        st.plotly_chart(
            range_chart(frame, params["threshold_cm"]),
            use_container_width=True,
            config=PLOTLY_CONFIG,
            key="overview_range",
        )
        st.caption("Simulated ranges. Gold points are inside the threshold. Green points are not.")


@st.fragment(run_every=timedelta(milliseconds=REFRESH_MS))
def overview_live() -> None:
    advance_wall()
    _overview_cards()


def render_overview() -> None:
    page_header(
        "System Overview",
        "A course dashboard for an Arduino radar: servo aim, one ultrasonic range, and a detection threshold.",
    )
    st.write(
        "MEN 322 Arduino Radar Control System. The pages ahead show a radar scope, "
        "control settings, a lab plan, and a report outline. This version fills those "
        "pages with a demo model so you can learn the layout before your hardware is connected."
    )
    overview_live()

    st.subheader("Planned signal path")
    show_html('<div class="gold-rule"></div>')
    signal_path()
    st.caption("The arrows describe the hardware loop the dashboard is built for. Steps 2–4 are simulated today.")

    st.subheader("What the demo simplifies")
    show_html('<div class="gold-rule"></div>')
    st.write(
        "The aim command is treated as the true pointing angle. There is no servo lag, "
        "no serial delay, and no model of temperature or surface reflection. "
        "A demo target returns an echo only when it is inside the beam and inside the maximum range. "
        "The nearest target in the beam is the one that returns. "
        "Random centimeters are then added, and the threshold decides whether that echo is counted."
    )

    st.subheader("Demo scene")
    show_html('<div class="gold-rule"></div>')
    st.write(
        "These three objects are written in the code so the scope has something to draw. "
        "Change them in `dashboard/constants.py` if you want a different practice scene. "
        "They are not objects you placed in the lab."
    )
    demo_scene_table()

    st.subheader("Run it on your Mac")
    show_html('<div class="gold-rule"></div>')
    st.write("Open Terminal, go to this project folder, and run:")
    st.code(
        "cd /Users/maisaaldoaan/MEN322_DASHBOARD\n"
        "python3 -m venv .venv\n"
        "source .venv/bin/activate\n"
        "pip install -r requirements.txt\n"
        "streamlit run app.py",
        language="bash",
    )
    st.write("Then open http://localhost:8501 . Stop the app with Control-C in that Terminal window.")

    st.subheader("Files you are most likely to edit")
    show_html('<div class="gold-rule"></div>')
    st.write(
        "`dashboard/constants.py` holds the colors, the demo targets, and the default settings. "
        "`dashboard/simulation.py` holds the measurement rule. "
        "`dashboard/charts.py` holds the scope, including which way 0° points. "
        "`app.py` is the sidebar."
    )
