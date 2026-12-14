"""RASID · راصد — MEN322 servo radar engineering dashboard.

Run with:  streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

st.set_page_config(page_title="RASID · راصد", page_icon="📡", layout="wide",
                   initial_sidebar_state="auto")

# Clean copy: small captions / descriptions are hidden for a simpler view.
from streamlit.delta_generator import DeltaGenerator  # noqa: E402
DeltaGenerator.caption = lambda self, *a, **k: None
st.caption = lambda *a, **k: None

from rasid import theme, ui  # noqa: E402
from rasid.i18n import is_ar, tr  # noqa: E402
from views import closed_loop, comparison, export, live, open_loop, overview, transfer_function  # noqa: E402

theme.register_plotly_template()
st.markdown(theme.CSS, unsafe_allow_html=True)
if is_ar():
    st.markdown(theme.RTL_CSS, unsafe_allow_html=True)

PAGES = {
    "overview": (overview.render, lambda: tr("SYSTEM OVERVIEW", "نظرة عامة على النظام"),
                 lambda: tr("Architecture · experimental results", "المعمارية · النتائج التجريبية")),
    "live": (live.render, lambda: tr("01 / LIVE MODE", "01 / الوضع المباشر"),
             lambda: tr("Closed loop / Hardware", "حلقة مغلقة / العتاد")),
    "open": (open_loop.render, lambda: tr("02 / DEMO MODE", "02 / وضع العرض"),
             lambda: tr("Open loop", "حلقة مفتوحة")),
    "closed": (closed_loop.render, lambda: tr("03 / DEMO MODE", "03 / وضع العرض"),
               lambda: tr("Closed loop / Recorded data, upload & simulation", "حلقة مغلقة / بيانات مسجلة ورفع ومحاكاة")),
    "tf": (transfer_function.render, lambda: tr("CONTROL SYSTEM ANALYSIS & SIMULATION", "تحليل نظام التحكم والمحاكاة"),
           lambda: tr("Transfer function G(s) · P / PI / PD / PID", "دالة التحويل G(s) · P / PI / PD / PID")),
    "cmp": (comparison.render, lambda: tr("PERFORMANCE COMPARISON", "مقارنة الأداء"),
            lambda: tr("Experimental results · control system simulation", "النتائج التجريبية · محاكاة نظام التحكم")),
    "export": (export.render, lambda: tr("REPORT EXPORT", "تصدير التقارير"),
               lambda: tr("PDF · Excel · CSV", "PDF · Excel · CSV")),
}

with st.sidebar:
    st.markdown(
        '<div class="rs-brand"><div class="rs-logo">R</div><div>'
        '<div><span class="rs-brand-name">RASID</span><span class="rs-brand-ar">رَاصِد</span></div>'
        '<div class="rs-brand-sub">POSITIONING SYSTEM</div></div></div>', unsafe_allow_html=True)
    st.segmented_control("Language", ["en", "ar"], format_func=lambda k: "English" if k == "en" else "العربية",
                         default="en", required=True, key="lang", label_visibility="collapsed")
    ui.section(tr("Operating modes / 03", "أوضاع التشغيل / 03"))
    keys = list(PAGES)
    page = st.radio("mode", keys, key="page", index=0,
                    format_func=lambda k: PAGES[k][1](),
                    label_visibility="collapsed")
    st.markdown(
        '<div class="rs-footer"><b>RASID / ENGINEERING CONSOLE</b><br>'
        + ui.esc(tr("Radar & angular positioning system · MEN322 prototype", "نظام الرادار وتحديد الزاوية · نموذج MEN322"))
        + "<br>UNO · 2× SG90 (D5, D6) · HC-SR04 (D2/D3) · 115200 baud</div>",
        unsafe_allow_html=True)

st.markdown(
    '<div style="display:flex;flex-wrap:wrap;gap:6px;justify-content:space-between;align-items:center;border-bottom:1px solid var(--border);'
    'padding-bottom:.7rem;margin-bottom:1.1rem"><div class="rs-section" style="margin:0;color:var(--cream)">'
    + ui.esc(tr("Radar & angular positioning system", "نظام الرادار وتحديد الموضع الزاوي")) + "</div>"
    + "</div>",
    unsafe_allow_html=True)

PAGES[page][0]()
ui.footer()
