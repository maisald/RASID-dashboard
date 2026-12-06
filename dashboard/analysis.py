"""Lab plan and a seeded illustration of the demo model.

The charts here are one realization of the toy scene. They are not experimental results.
"""

import pandas as pd
import streamlit as st

from dashboard.charts import PLOTLY_CONFIG, illustration_overlay, threshold_response_chart
from dashboard.components import demo_scene_table, page_header, show_html
from dashboard.constants import LAB_SHEET_GUIDE
from dashboard.simulation import (
    blank_lab_sheet_bytes,
    illustration_params,
    run_seeded_sweep,
    threshold_response,
    unique_detection_count,
)


def _lab_plan() -> None:
    choose, record = st.columns(2)
    with choose:
        st.markdown("**What you set in the lab**")
        st.write(
            "Object distance, object angle, sweep speed, and the detection threshold. "
            "Change one of these at a time when you can, so a later change in the sensor reading has a clear cause."
        )
    with record:
        st.markdown("**What you write down**")
        st.write(
            "The distance the sensor reports, whether your program counted a detection, "
            "and a short note if the object was missed or the echo jumped."
        )


def _illustration() -> None:
    st.slider(
        "Illustration threshold (cm)",
        min_value=20.0,
        max_value=200.0,
        step=5.0,
        key="illus_threshold_cm",
        help="Used only on this page. It does not move the live simulator.",
    )
    st.slider(
        "Illustration noise (cm)",
        min_value=0.0,
        max_value=15.0,
        step=0.5,
        key="illus_noise_cm",
        help="Random centimeters in this picture only. Not a measured sensor accuracy.",
    )
    params = illustration_params(
        st.session_state.illus_threshold_cm,
        st.session_state.illus_noise_cm,
    )
    frame = run_seeded_sweep(params)
    counted = unique_detection_count(frame)
    st.write(
        f"In this seeded picture, the model counts {counted} of the 3 demo targets. "
        "The beam half-width is fixed at 7° and the maximum range is fixed at 200 cm. "
        "The same noise seed is reused so the picture is repeatable."
    )
    left, right = st.columns(2)
    with left:
        st.plotly_chart(
            illustration_overlay(frame, params["threshold_cm"]),
            use_container_width=True,
            config=PLOTLY_CONFIG,
            key="analysis_overlay",
        )
        st.caption(
            "Open circles are the scene assigned in code. Dots are one noisy simulated reading. "
            "This is not a calibration plot from the lab."
        )
    with right:
        st.plotly_chart(
            threshold_response_chart(threshold_response(params["noise_cm"])),
            use_container_width=True,
            config=PLOTLY_CONFIG,
            key="analysis_threshold_curve",
        )
        st.caption(
            "The count rises when the threshold passes a scene distance. "
            "Dotted lines mark those assigned distances. "
            "More noise lets a reading fall on either side of the cutoff. "
            "This is one run of the model, not an average of trials."
        )


def render_analysis() -> None:
    page_header(
        "Experimental Analysis",
        "A plan for your lab, plus one illustration of the demo model. Bring your own measurements later.",
    )
    st.write(
        "When you write the report, use your lab sheet and your own measurements. "
        "Leave the pictures on this page inside the app. "
        "The live sweep runs on System Overview, Live Radar, and Control & Performance. It stays still while you read here."
    )
    _lab_plan()

    st.subheader("Demo scene used in the illustration")
    show_html('<div class="gold-rule"></div>')
    demo_scene_table()

    st.subheader("Illustration of the demo model")
    show_html('<div class="gold-rule"></div>')
    st.write(
        "The sliders below build a fresh picture from the same three imaginary targets. "
        "They do not change the live scope."
    )
    _illustration()

    st.subheader("Blank lab sheet")
    show_html('<div class="gold-rule"></div>')
    st.write("The file has headers only. Fill it in after you collect data. There is no example row, so a blank cell cannot be mistaken for a result.")
    guide = pd.DataFrame(LAB_SHEET_GUIDE, columns=["Column", "What you will write after the lab"])
    st.dataframe(guide, hide_index=True, use_container_width=True)
    st.download_button(
        label="Download blank lab sheet (CSV)",
        data=blank_lab_sheet_bytes(),
        file_name="MEN322_lab_sheet_BLANK.csv",
        mime="text/csv",
        key="download_blank_lab_sheet",
    )

    st.subheader("Places to look when a reading is off")
    show_html('<div class="gold-rule"></div>')
    st.write(
        "Discuss error from what you saw in the lab. The items below are common places to look. "
        "This app did not measure them."
    )
    st.write(
        "A wide ultrasonic beam makes the angle uncertain. "
        "The speed of sound changes with air temperature. "
        "A soft or tilted surface can return a weak echo. "
        "A hobby servo can stop short of the angle you commanded. "
        "The delay between the angle command and the range reading can shift the plotted angle."
    )
