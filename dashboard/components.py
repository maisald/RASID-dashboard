"""Shared layout pieces: banner, cards, and the demo-scene table."""

import html

import pandas as pd
import streamlit as st

from dashboard.constants import BANNER_TEXT, DEMO_TARGETS


def show_html(markup: str) -> None:
    if hasattr(st, "html"):
        st.html(markup)
    else:
        st.markdown(markup, unsafe_allow_html=True)


def page_header(title: str, subtitle: str) -> None:
    show_html(
        f'<div class="demo-banner">{html.escape(BANNER_TEXT)}</div>'
        f"<h1>{html.escape(title)}</h1>"
        f'<p class="sub">{html.escape(subtitle)}</p>'
        '<div class="gold-rule"></div>'
    )


def status_cards(items: list[tuple[str, str, str]]) -> None:
    """items are (label, value, hint). Hints say where the value comes from."""
    parts = ['<div class="card-row">']
    for label, value, hint in items:
        parts.append(
            '<div class="card">'
            f'<div class="label">{html.escape(label)}</div>'
            f'<div class="value">{html.escape(value)}</div>'
            f'<div class="hint">{html.escape(hint)}</div>'
            "</div>"
        )
    parts.append("</div>")
    show_html("".join(parts))


def signal_path() -> None:
    show_html(
        """
        <div class="flow">
          <div class="flow-box"><b>1. Arduino</b><span>Chooses the next aim angle and applies the threshold.</span></div>
          <div class="flow-arrow">→</div>
          <div class="flow-box"><b>2. Servo</b><span>Points the sensor. This demo treats the command as the aim.</span></div>
          <div class="flow-arrow">→</div>
          <div class="flow-box"><b>3. Ultrasonic sensor</b><span>Would return one range. Here, a geometric model does that.</span></div>
          <div class="flow-arrow">→</div>
          <div class="flow-box"><b>4. This dashboard</b><span>Draws the scan. It is not connected to a serial port.</span></div>
        </div>
        """
    )


def demo_scene_table() -> None:
    frame = pd.DataFrame(
        [
            {
                "Demo target": target["name"],
                "Scene angle (deg)": target["angle_deg"],
                "Scene distance (cm)": target["distance_cm"],
                "Why it is in the scene": target["note"],
                "Data source": "simulated scene",
            }
            for target in DEMO_TARGETS
        ]
    )
    st.dataframe(frame, hide_index=True, use_container_width=True)
