"""Record-by-record playback of a recorded dataset (server-side, synchronised).

One integer index in session_state drives every view rendered by `render_fn`
(radar, charts, cursor lines, event markers, tables), so they always show the
same record. A Streamlit fragment re-runs on a timer while playing.
"""
from __future__ import annotations

import math
from typing import Callable

import streamlit as st

from .i18n import tr

SPEEDS = [1, 2, 4, 8, 16]          # records per second
MIN_TICK_S = 0.35                  # never redraw faster than this


def player(key: str, n: int, render_fn: Callable[[int], None], default_speed: int = 4) -> None:
    ss = st.session_state
    ik, pk, sk = f"{key}_idx", f"{key}_play", f"{key}_speed"
    ss.setdefault(ik, 0)
    ss.setdefault(pk, False)
    ss.setdefault(sk, default_speed)
    ss[ik] = min(max(0, ss[ik]), max(0, n - 1))

    def _toggle():
        if not ss[pk] and ss[ik] >= n - 1:
            ss[ik] = 0
        ss[pk] = not ss[pk]

    def _restart():
        ss[ik] = 0
        ss[pk] = False

    c1, c2, c3, c4 = st.columns([1, 1, 1.4, 3], vertical_alignment="bottom")
    c1.button(("❚❚ " + tr("Pause", "إيقاف")) if ss[pk] else ("▶ " + tr("Play", "تشغيل")), key=f"{key}_btn_play",
              on_click=_toggle, type="primary", width="stretch")
    c2.button("⟲ " + tr("Restart", "إعادة"), key=f"{key}_btn_restart", on_click=_restart, width="stretch")
    c3.selectbox(tr("Playback speed", "سرعة العرض"), SPEEDS, key=sk,
                 format_func=lambda v: tr(f"{v} records/s", f"{v} سجل/ث"))
    with c4:
        st.caption(tr("Drag the slider below to jump to any record.", "اسحب المؤشر للانتقال إلى أي سجل."))

    rps = ss[sk]
    tick = max(MIN_TICK_S, 1.0 / rps)
    step = max(1, math.ceil(rps * tick))

    @st.fragment(run_every=tick if ss[pk] else None)
    def _frag():
        if ss[pk]:
            if ss.get(f"{key}_armed"):
                ss[ik] = min(n - 1, ss[ik] + step)
            ss[f"{key}_armed"] = True
            if ss[ik] >= n - 1:
                ss[pk] = False
                ss[f"{key}_armed"] = False
                st.rerun(scope="app")
        else:
            ss[f"{key}_armed"] = False
        slk = f"{key}_slider"
        ss[slk] = ss[ik] + 1

        def _seek():
            ss[ik] = int(ss[slk]) - 1
        st.slider(tr("Current record", "السجل الحالي"), 1, max(1, n), key=slk, on_change=_seek)
        render_fn(ss[ik])

    _frag()
