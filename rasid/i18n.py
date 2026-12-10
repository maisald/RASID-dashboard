"""English / Arabic text. Strings are written inline as tr("English", "عربي")
so each label carries both languages where it is used."""
from __future__ import annotations

import streamlit as st


def lang() -> str:
    return st.session_state.get("lang", "en")


def is_ar() -> bool:
    return lang() == "ar"


def tr(en: str, ar: str | None = None) -> str:
    if is_ar() and ar:
        return ar
    return en


SOURCE_LABEL = {
    "EXPERIMENTAL": ("EXPERIMENTAL", "تجريبي"),
    "SIMULATED": ("SIMULATED", "محاكاة"),
    "THEORETICAL": ("CONTROL SYSTEM SIMULATION", "محاكاة نظام التحكم"),
    "CALIBRATION": ("SERVO CALIBRATION · MEASURED", "معايرة السيرفو · مقاسة"),
    "INTERACTIVE": ("INTERACTIVE SIMULATION RESULT", "نتيجة محاكاة تفاعلية"),
    "PREDICTED": ("PREDICTED FROM MEASURED CALIBRATION", "تنبؤ من المعايرة المقاسة"),
    "ASSUMED": ("ASSUMED", "مفترض"),
    "LIVE": ("LIVE / MEASURED", "مباشر / مقاس"),
    "RAW": ("RAW EXPERIMENTAL DATA", "بيانات تجريبية خام"),
    "CALCULATED": ("CALCULATED FROM EXPERIMENTAL DATA", "محسوب من البيانات التجريبية"),
    "CONCEPTUAL": ("CONCEPTUAL", "تصوري"),
    "AVAILABLE": ("AVAILABLE", "متاح"),
    "MATLAB": ("MATLAB REFERENCE RESULT", "نتيجة MATLAB المرجعية"),
    "REQUIRED": ("ADDITIONAL EXPERIMENTAL DATA REQUIRED", "مطلوب بيانات تجريبية إضافية"),
}


def src_label(key: str) -> str:
    en, ar = SOURCE_LABEL[key]
    return tr(en, ar)
