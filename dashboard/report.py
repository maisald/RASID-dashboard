"""Report outline. The results section is a prompt, not a filled-in finding."""

import pandas as pd
import streamlit as st

from dashboard.components import page_header, show_html
from dashboard.constants import LAB_SHEET_GUIDE
from dashboard.simulation import blank_lab_sheet_bytes, detection_csv_bytes


REPORT_OUTLINE = """# MEN 322 Arduino Radar Control System

## 1. Introduction
## 2. System description
## 3. Control approach
## 4. Experimental method
## 5. Results
## 6. Discussion
## 7. Conclusion
## References
"""


def render_report() -> None:
    page_header(
        "Results & Report",
        "A structure for the course report. Write the results section from your lab sheet, after you collect data.",
    )
    st.write(
        "This project stores a writing guide, a blank sheet, and a simulated log you can use to practice the download button. "
        "It does not store a laboratory trial, a serial recording, or an error statistic."
    )

    st.subheader("Headings you can copy")
    show_html('<div class="gold-rule"></div>')
    st.code(REPORT_OUTLINE, language="markdown")

    st.subheader("What to write under each heading")
    show_html('<div class="gold-rule"></div>')
    sections = [
        (
            "1. Introduction",
            "State the job of the radar in one or two sentences: point a sensor with a servo, read a range, and decide when something is close enough to count. Say what you wanted to learn in the lab.",
        ),
        (
            "2. System description",
            "Name the controller, the servo, and the ultrasonic module you actually used. Describe the path from angle command to range reading to this kind of display. Mention supply voltage and how the parts are mounted if your instructor asked for that.",
        ),
        (
            "3. Control approach",
            "Explain the sweep: the stops, the speed, and the threshold rule. Say whether the servo is sent a new angle in steps, and what has to be true before a range is accepted as a detection.",
        ),
        (
            "4. Experimental method",
            "Say how you set the true distance and the true angle, what you changed between trials, and what you wrote down. Use the column names from the blank sheet so a reader can follow the file.",
        ),
        (
            "5. Results",
            "Enter this section from the lab sheet after the experiment. Include the trials, the sensor readings, and the plots you make from those readings. The simulated log in this app is practice data for the buttons, not a source for this section.",
        ),
        (
            "6. Discussion",
            "Compare the sensor reading with the distance you set. Describe misses, jumps, and any angle where the object disappeared. Connect those observations to the beam, the surface, the servo, or the timing, based on what you saw.",
        ),
        (
            "7. Conclusion",
            "Answer the question your lab asked, in a few sentences, using your measurements. State one limit of the setup that your trials made visible.",
        ),
        (
            "References",
            "Cite the course lab handout, the datasheet for the ultrasonic module you used, the datasheet for the servo you used, and any textbook chapter your instructor assigned.",
        ),
    ]
    for title, body in sections:
        with st.expander(title, expanded=title.startswith("5.")):
            st.write(body)

    st.subheader("Before you submit")
    show_html('<div class="gold-rule"></div>')
    st.write("Use plots made from your measurements, with units on every axis.")
    st.write("State how you measured the true distance and the true angle.")
    st.write("State what you changed between trials.")
    st.write("Write the results section from the lab sheet.")
    st.write("Keep the simulated watermark off any figure you present as a lab result. Those figures should come from your data.")

    st.subheader("Files")
    show_html('<div class="gold-rule"></div>')
    guide = pd.DataFrame(LAB_SHEET_GUIDE, columns=["Column", "What you will write after the lab"])
    st.dataframe(guide, hide_index=True, use_container_width=True)
    sheet_col, log_col = st.columns(2)
    with sheet_col:
        st.download_button(
            label="Download blank lab sheet (CSV)",
            data=blank_lab_sheet_bytes(),
            file_name="MEN322_lab_sheet_BLANK.csv",
            mime="text/csv",
            key="download_blank_lab_sheet_report",
        )
        st.caption("Headers only. Fill this in from the experiment.")
    with log_col:
        st.download_button(
            label="Download simulated detection log (CSV)",
            data=detection_csv_bytes(st.session_state.sim),
            file_name="MEN322_SIMULATED_detection_log.csv",
            mime="text/csv",
            key="download_simulated_log_report",
        )
        st.caption(
            "Practice export. The file name and the data_source column both say simulated. "
            "Open Live Radar with the simulator running if you want rows to practice on."
        )
