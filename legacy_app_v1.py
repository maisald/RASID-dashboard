"""MEN 322 radar dashboard.

From the project folder:

    streamlit run app.py
"""

import streamlit as st

st.set_page_config(
    page_title="MEN 322 Radar Control",
    page_icon="🟢",
    layout="wide",
    initial_sidebar_state="expanded",
)

from dashboard.analysis import render_analysis
from dashboard.components import show_html
from dashboard.constants import DEMO_TARGETS, SEED
from dashboard.control import render_control
from dashboard.live_radar import render_live_radar
from dashboard.overview import render_overview
from dashboard.report import render_report
from dashboard.session import init_session, reset_simulator, set_running
from dashboard.theme import inject_css

PAGES = {
    "System Overview": render_overview,
    "Live Radar": render_live_radar,
    "Control & Performance": render_control,
    "Experimental Analysis": render_analysis,
    "Results & Report": render_report,
}


def render_sidebar() -> str:
    show_html(
        """
        <div class="brand">
          <div class="brand-kicker">MEN 322</div>
          <div class="brand-title">Arduino Radar Control</div>
          <div class="gold-rule"></div>
          <div class="brand-sub">Course dashboard · simulated demo</div>
        </div>
        """
    )
    page = st.radio("Pages", list(PAGES), label_visibility="visible")
    st.divider()
    run_label = "Pause simulator" if st.session_state.running else "Run simulator"
    if st.button(run_label, use_container_width=True):
        set_running(not st.session_state.running)
    if st.button("Reset simulated log", use_container_width=True):
        was_running = st.session_state.running
        reset_simulator()
        st.session_state.running = was_running
    st.caption(f"Noise seed {SEED}. Reset restarts the same demo. The seed is not a trial number.")
    st.markdown("**Demo scene**")
    st.caption("Imaginary targets in the model. Not objects from the lab.")
    for target in DEMO_TARGETS:
        st.caption(f"{target['name']}: {target['angle_deg']}° at {target['distance_cm']} cm")
    st.caption("Edit the scene in dashboard/constants.py.")
    return page


def main() -> None:
    inject_css()
    init_session()
    page = render_sidebar()
    PAGES[page]()


if __name__ == "__main__":
    main()
else:
    main()
