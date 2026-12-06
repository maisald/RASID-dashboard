"""Live radar page: scope, current-pass chart, and detection log."""

from datetime import timedelta

import streamlit as st

from dashboard.charts import PLOTLY_CONFIG, radar_figure, sweep_distance_chart
from dashboard.components import page_header, show_html, status_cards
from dashboard.constants import REFRESH_MS
from dashboard.session import advance_wall, current_params
from dashboard.simulation import detection_csv_bytes, detection_frame


def _live_body() -> None:
    state = st.session_state.sim
    params = current_params()
    direction = "Increasing" if state["direction"] == 1 else "Decreasing"
    latest = "No echo"
    if state["last_echo"] and state["last_distance_cm"] is not None:
        latest = f"{state['last_distance_cm']:.0f} cm"

    status_cards(
        [
            ("Aim command", f"{state['angle_deg']:.0f}°", f"{direction}. Demo command, not a measured angle."),
            ("Latest range", latest, "Simulated echo at this aim."),
            ("Counted this pass", str(len(state["latched_targets"])), "Each demo target is logged once per pass."),
            ("Simulator time", f"{state['t_s']:.1f} s", "Clock inside the demo, not the Arduino."),
        ]
    )

    scope, profile = st.columns([1.35, 1])
    with scope:
        st.plotly_chart(
            radar_figure(state, params),
            use_container_width=True,
            config=PLOTLY_CONFIG,
            key="live_radar_scope",
        )
        st.caption(
            "0° is the left stop, 90° is straight ahead, and 180° is the right stop. "
            "Open circles are the assigned demo scene. Gold is a counted detection. "
            "Green is an echo outside the threshold. The shaded wedge is the simulated beam."
        )
    with profile:
        rows = state["current_sweep"]
        title = "Current pass"
        if len(rows) < 2 and state["last_sweep_rows"]:
            rows = state["last_sweep_rows"]
            title = "Last completed pass"
        st.plotly_chart(
            sweep_distance_chart(rows, params["threshold_cm"], title),
            use_container_width=True,
            config=PLOTLY_CONFIG,
            key="live_sweep_profile",
        )
        st.caption("Distance against aim for this demo pass. The dashed line is the threshold setting.")

    st.subheader("Detection log")
    show_html('<div class="gold-rule"></div>')
    st.caption(
        "A row is added once per demo target when the beam sweeps onto it inside the threshold. "
        "Echoes beyond the threshold stay on the scope and off this log. Newest row first. "
        "The log keeps the latest 120 simulated rows."
    )
    table = detection_frame(state)
    if table.empty:
        st.write("No simulated detections yet. Wait for the beam to reach demo target A or B, or raise the threshold on the Control page.")
    else:
        renamed = table.rename(
            columns={
                "simulator_time_s": "Simulator time (s)",
                "sweep_number": "Pass",
                "angle_deg": "Angle (deg)",
                "distance_cm": "Distance (cm)",
                "demo_target": "Demo target",
                "data_source": "Data source",
            }
        )
        st.dataframe(renamed, hide_index=True, use_container_width=True, height=280)
    st.download_button(
        label="Download simulated detection log (CSV)",
        data=detection_csv_bytes(state),
        file_name="MEN322_SIMULATED_detection_log.csv",
        mime="text/csv",
        key="download_simulated_log_live",
    )


@st.fragment(run_every=timedelta(milliseconds=REFRESH_MS))
def live_radar_panel() -> None:
    advance_wall()
    _live_body()


def render_live_radar() -> None:
    page_header(
        "Live Radar",
        "A radar scope driven by the demo model. The sweep moves while this page is open.",
    )
    live_radar_panel()
