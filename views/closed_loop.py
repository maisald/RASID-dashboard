"""03 / DEMO MODE - closed loop.

Recorded experiment (default RASID dataset + Upload & Analyze your own data),
firmware-logic simulation, and (separate module) servo error analysis.

Section order on the recorded-experiment view:
 1 Default Experimental Dataset · 2 Upload New Experiment · 3 Data Preview & Column Mapping
 4 Data Validation · 5 Experimental Analysis · 6 Interactive Graphs & Results
 7 Experiment Comparison · 8 Export Report
Nothing here is theoretical: every graph and table is EXPERIMENTAL (recorded data) or a
project-defined value calculated from it.
"""
from __future__ import annotations

import hashlib
import io
import zipfile

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from rasid import charts, cleaning, data_io, exp_charts as xc, experiment as xp, playback, servo_error as se, ui
from rasid.exp_report import PROJECT_NOTE, analysis_pdf
from rasid.i18n import tr
from rasid.reports import to_csv_zip, to_excel
from rasid.simulation import SimTarget, SweepConfig, simulate_closed_loop
from rasid.theme import PANEL
from views import servo_error as servo_error_view

THRESHOLD_CM = 15.0     # DETECTION_MAX_CM in RASID_CLOSED_LOOP.ino
NONE = "—"


def render() -> None:
    ui.header(tr("03 / Demo mode — closed loop", "03 / الوضع التجريبي — حلقة مغلقة"),
              tr("Closed loop: recorded experiment, upload & analysis", "الحلقة المغلقة: التجربة المسجلة والرفع والتحليل"),
              tr("Detection → Servo 2 follows → fixed angle correction, as implemented in RASID_CLOSED_LOOP.ino.",
                 "اكتشاف ← السيرفو 2 يتبع ← تصحيح زاوية ثابت، كما في البرنامج الثابت."))
    pages = {
        "rec": tr("Recorded experiment · Upload & analyze", "التجربة المسجلة · الرفع والتحليل"),
        "sim": tr("Firmware-logic simulation", "محاكاة منطق البرنامج الثابت"),
        "err": tr("Servo Error Analysis · تحليل أخطاء محرك السيرفو", "تحليل أخطاء محرك السيرفو · Servo Error Analysis"),
    }
    sel = st.segmented_control(tr("View", "العرض"), list(pages), format_func=lambda k: pages[k],
                               default="rec", required=True, key="cl_page", label_visibility="collapsed")
    if sel == "rec":
        _experiment()
    elif sel == "sim":
        _simulation()
    else:
        servo_error_view.render()


# ================================================================== dataset store
@st.cache_data
def _default_cached():
    return xp.default_dataset()


def _store() -> dict:
    ss = st.session_state
    if "cl_ds" not in ss:
        d = _default_cached()
        d = xp.Dataset(d.name, d.source, d.scans, dict(d.scan_map), d.events, dict(d.event_map), d.sheets)
        ss["cl_ds"] = {d.name: d}
        ss["cl_active"] = d.name
        ss["cl_default"] = d.name
        ss["cl_seen"] = {}
    return ss["cl_ds"]


def _active() -> xp.Dataset:
    s = _store()
    if st.session_state.get("cl_active") not in s:
        st.session_state["cl_active"] = st.session_state["cl_default"]
    return s[st.session_state["cl_active"]]


def _ev_for_export(ev: pd.DataFrame | None) -> pd.DataFrame:
    if ev is None:
        return pd.DataFrame()
    m = {"event": "event_no", "record": "scan_record", "distance": "distance_cm", "reference": "detected_angle",
         "initial": "initial_servo2", "corrected": "corrected_angle", "final": "final_servo2"}
    return ev[[c for c in m if c in ev]].rename(columns=m)


def _publish_current(ds: xp.Dataset, ev) -> None:
    """Keep st.session_state['cl_current'] (used by the global Report export page) in sync."""
    m = ds.scan_map
    if ds.scans is None or not (m.get("scan_angle") and m.get("distance")):
        return
    raw, cl, ex = cleaning.split_raw(ds.scans, m["scan_angle"], m["distance"], max_cm=200.0, drop_neg1=True,
                                     time_col=m.get("time"))
    name = data_io.CLOSED_LOOP_XLSX.name if ds.source == "default" else ds.name
    st.session_state["cl_current"] = {"name": name, "raw": raw, "cleaned": cl, "excluded": ex,
                                      "stats": cleaning.stats_by_angle(raw, cl), "events": _ev_for_export(ev),
                                      "max_cm": 200.0}


def _project_label() -> None:
    ui.src_line("CALCULATED", tr("Project-defined analytical values (assumption: corrected position = measured position), "
                                 "not independent physical encoder measurements.",
                                 "قيم تحليلية معرّفة في المشروع (افتراض: الموضع المصحح = الموضع المقاس)، "
                                 "وليست قياسات مستقلة من مشفّر فيزيائي."))


# ================================================================== main view
def _experiment() -> None:
    store = _store()
    default = store[st.session_state["cl_default"]]
    _section_default(default)
    _section_upload(store)
    ds = _active()
    _section_mapping(ds)
    val = _section_validation(ds)
    ev = xp.event_analysis(ds)
    _publish_current(ds, ev)
    _section_analysis(ds, ev, val)
    figs = _section_graphs(ds, ev)
    _section_compare(store)
    _section_export(ds, ev, val, figs)


# ------------------------------------------------------------------ 1 default dataset
def _status_at(scans, m, i, ev):
    rec = xp.num(scans, m.get("record"))
    d = xp.num(scans, m.get("distance"))
    r = float(rec.iloc[i]) if rec is not None else i + 1
    dist = float(d.iloc[i]) if d is not None else np.nan
    hit = ev[ev["record"] == r] if ev is not None and "record" in ev else pd.DataFrame()
    if len(hit):
        return r, dist, tr(f"TARGET DETECTED · event {int(hit['event'].iloc[0])}", f"تم اكتشاف هدف · الحدث {int(hit['event'].iloc[0])}"), "warn"
    if np.isclose(dist, -1):
        return r, dist, tr("NO ECHO (−1 status, not a distance)", "لا صدى (−1 حالة وليست مسافة)"), ""
    if np.isnan(dist):
        return r, dist, tr("No reading", "لا قراءة"), ""
    return r, dist, tr(f"No target within {THRESHOLD_CM:g} cm", f"لا هدف ضمن {THRESHOLD_CM:g} سم"), "ok"


def _section_default(ds: xp.Dataset) -> None:
    ui.section(tr("1 · Default experimental dataset", "1 · مجموعة البيانات التجريبية الافتراضية"))
    ui.src_line("EXPERIMENTAL", tr(f"{data_io.CLOSED_LOOP_XLSX.name} · sheets: " + ", ".join(ds.sheets) +
                                   ". All scan records and all target events, as recorded.",
                                   f"{data_io.CLOSED_LOOP_XLSX.name} · الأوراق: " + "، ".join(ds.sheets) +
                                   ". كل سجلات المسح وكل أحداث الهدف كما سُجلت."))
    m, scans = ds.scan_map, ds.scans
    ev = xp.event_analysis(ds)
    summ = xp.scan_summary(ds)
    ui.cards([
        (tr("Scan records", "سجلات المسح"), str(summ.get("records", 0)), tr("Scan Data sheet", "ورقة بيانات المسح")),
        (tr("Valid distance readings", "قراءات صالحة"), str(summ.get("valid_readings", "—")), tr("distance > 0", "المسافة > 0")),
        (tr("No-echo status (−1)", "حالة بلا صدى (−1)"), str(summ.get("no_echo_-1", "—")), tr("status, not distance", "حالة وليست مسافة")),
        (tr("Target events", "أحداث الهدف"), str(0 if ev is None else len(ev)), tr("Target Events sheet", "ورقة أحداث الهدف")),
        (tr("Distance range", "مدى المسافة"), f"{ui.fmt(summ.get('distance_min'), 2)}–{ui.fmt(summ.get('distance_max'), 2)} cm",
         tr("valid readings", "القراءات الصالحة")),
    ])
    st.write("")
    a = xp.num(scans, m["scan_angle"])
    d = xp.num(scans, m["distance"])
    rec = xp.num(scans, m.get("record")) if m.get("record") else pd.Series(np.arange(1, len(scans) + 1))
    ev_recs = ev["record"].tolist() if ev is not None and "record" in ev else []
    rng_opts = {"50": 50.0, "100": 100.0, "200": 200.0, "full": float(np.ceil(d[d > 0].max() / 50) * 50)}
    st.radio(tr("Radar range (cm)", "مدى الرادار (سم)"), list(rng_opts), index=3, horizontal=True, key="clp_rng",
             format_func=lambda k: tr("Full", "كامل") + f" ({rng_opts['full']:g})" if k == "full" else k)

    def view(i: int) -> None:
        r, dist, status, state = _status_at(scans, m, i, ev)
        reached = ev[ev["record"] <= r] if ev is not None and "record" in ev else None
        ui.cards([
            (tr("Record", "السجل"), f"{int(r)} / {int(rec.max())}", tr(f"row {i + 1} of {len(scans)}", f"الصف {i + 1} من {len(scans)}")),
            (tr("Current scan angle", "زاوية المسح الحالية"), ui.fmt(a.iloc[i], 0, "°"), "Servo 1"),
            (tr("Measured distance", "المسافة المقاسة"), "−1 " + tr("(status)", "(حالة)") if np.isclose(dist, -1) else ui.fmt(dist, 2, " cm"), "HC-SR04"),
            (tr("Detection status", "حالة الاكتشاف"), status.split(" · ")[0], status.split(" · ")[1] if " · " in status else ""),
        ])
        ui.chips([(status, state)])
        g1, g2 = st.columns([1.05, 1])
        with g1:
            ok = (d.iloc[: i + 1] > 0)
            pts = pd.DataFrame({"angle": a.iloc[: i + 1][ok], "distance": d.iloc[: i + 1][ok]})
            evp = None
            if reached is not None and len(reached) and "reference" in reached:
                evp = reached.rename(columns={"distance": "distance_cm", "reference": "detected_angle"})
            ui.plot(charts.radar(pts, "EXPERIMENTAL", rmax=rng_opts[st.session_state.get("clp_rng", "full")],
                                 beam_angle=float(a.iloc[i]), threshold=THRESHOLD_CM, events=evp,
                                 title=tr(f"Radar · records 1…{int(r)} (ring = {THRESHOLD_CM:g} cm firmware threshold)",
                                          f"الرادار · السجلات 1…{int(r)} (الحلقة = عتبة {THRESHOLD_CM:g} سم)"), height=430),
                    key="clp_radar")
        with g2:
            ui.plot(xc.g_timeline(ds, ev, i), key="clp_tl")
            if reached is not None:
                st.caption(tr(f"Events reached: {len(reached)} of {len(ev)}", f"الأحداث التي تم بلوغها: {len(reached)} من {len(ev)}"))
                st.dataframe(ev.assign(reached=ev["record"] <= r)[[c for c in ("event", "record", "distance", "reference", "initial",
                                                                               "corrected", "final", "reached") if c in ev or c == "reached"]],
                             hide_index=True, height=250)
        specs = [
            ("1", xc.g_scan_angle(ds, upto=i, events_at=ev_recs)),
            ("2", xc.g_dist_angle(ds, upto=i)),
            ("3", xc.g_xy_events(ev, "initial", "corrected", tr("Initial Servo 2 position vs corrected position", "الموضع الابتدائي للسيرفو 2 مقابل المصحح"),
                                 tr("Initial Servo 2 angle (°)", "الزاوية الابتدائية (°)"), tr("Corrected angle (°)", "الزاوية المصححة (°)"),
                                 ref_line=True, highlight_upto=r)),
            ("4", xc.g_correction_bar(ev, highlight_upto=r)),
            ("5", xc.g_xy_events(ev, "event", "reference", tr("Detected angle vs event", "الزاوية المكتشفة مقابل الحدث"),
                                 tr("Event (#)", "الحدث"), tr("Detected angle (°)", "الزاوية المكتشفة (°)"), highlight_upto=r)),
            ("6", xc.g_xy_events(ev, "corrected", "final", tr("Final position vs corrected position", "الموضع النهائي مقابل المصحح"),
                                 tr("Corrected angle (°)", "الزاوية المصححة (°)"), tr("Final Servo 2 angle (°)", "الزاوية النهائية (°)"),
                                 ref_line=True, highlight_upto=r)),
        ]
        for k in range(0, len(specs), 2):
            cols = st.columns(2)
            for c, (n, (fig, why)) in zip(cols, specs[k:k + 2]):
                with c:
                    if fig is None:
                        ui.empty(f"{n} · " + why)
                    else:
                        fig.update_layout(title=f"{n} · {fig.layout.title.text}")
                        ui.plot(fig, key=f"clp_g{n}")

    playback.player("clp", len(scans), view, default_speed=4)

    # ---- project-defined calculations
    ui.section(tr("Project-defined calculations (default dataset)", "الحسابات المعرّفة في المشروع (البيانات الافتراضية)"))
    _project_label()
    l1, l2, l3 = st.columns(3)
    l1.latex(r"\Delta\theta=\theta_{corrected}-\theta_{initial}")
    l2.latex(r"e_\theta=\theta_{corrected}-\theta_{scan}")
    l3.latex(r"e\%=\frac{|e_\theta|}{|\theta_{scan}|}\times100")
    st.caption(tr("e% is undefined when the scan (reference) angle is 0°; such events are listed separately, never divided by zero.",
                  "e% غير معرّفة عندما تكون زاوية المسح 0°؛ تُذكر هذه الأحداث بشكل منفصل."))
    _stats_cards(xp.correction_stats(ev))
    _event_table(ev)
    _event_notes(data_io.load_closed_loop_events())
    with st.expander(tr(f"Raw scan data ({len(scans)} rows, as recorded)", f"بيانات المسح الخام ({len(scans)} صف)")):
        st.dataframe(scans, hide_index=True)


def _stats_cards(cs: dict) -> None:
    if not cs:
        ui.empty(tr("Angular correction needs corrected and initial (or reference) angle columns",
                    "يتطلب التصحيح الزاوي عمودي الزاوية المصححة والابتدائية"))
        return
    ui.cards([
        (tr("Average angular correction", "متوسط التصحيح الزاوي"), ui.fmt(cs["mean"], 3, "°"), f"Δθ · n = {cs['n']}"),
        (tr("Min / max correction", "أدنى / أعلى تصحيح"), f"{ui.fmt(cs['min'], 2)}° / {ui.fmt(cs['max'], 2)}°", "Δθ"),
        (tr("Standard deviation", "الانحراف المعياري"), ui.fmt(cs["std"], 3, "°"), tr("Δθ · sample (n−1)", "Δθ · عينة (n−1)")),
        (tr("Average angular difference", "متوسط الفرق الزاوي"), ui.fmt(cs.get("e_theta_mean"), 3, "°"), tr("eθ = corrected − scan", "eθ = المصححة − المسح")),
        (tr("Average difference %", "متوسط نسبة الفرق"), ui.fmt(cs.get("e_pct_mean"), 2, " %"),
         tr(f"e% · {cs.get('zero_ref', 0)} event(s) at 0° excluded", f"e% · {cs.get('zero_ref', 0)} حدث عند 0° مستبعد")),
    ])


def _event_table(ev) -> None:
    if ev is None:
        return
    show = ev.rename(columns={"event": tr("Event", "الحدث"), "record": tr("Scan record", "سجل المسح"),
                              "distance": tr("Distance (cm)", "المسافة (سم)"), "reference": tr("Scan/detected angle (°)", "زاوية المسح (°)"),
                              "initial": tr("Initial (°)", "الابتدائية (°)"), "corrected": tr("Corrected = measured (°)", "المصححة = المقاسة (°)"),
                              "final": tr("Final (°)", "النهائية (°)"), "angular_correction": "Δθ (°)", "e_theta": "eθ (°)",
                              "e_pct": "e (%)", "e_pct_note": tr("Note", "ملاحظة"), "final_minus_corrected": tr("Final − corrected (°)", "النهائية − المصححة (°)")})
    st.caption(tr("Event-by-event summary", "ملخص كل حدث"))
    st.dataframe(show.round(3), hide_index=True)


# ------------------------------------------------------------------ 2 upload
def _make_dataset(name: str, sheets: dict, scan_sheet, ev_sheet) -> xp.Dataset:
    sc = sheets.get(scan_sheet) if scan_sheet and scan_sheet != NONE else None
    evt = sheets.get(ev_sheet) if ev_sheet and ev_sheet != NONE else None
    return xp.Dataset(name=name, source="upload", scans=sc, scan_map=xp.recognise(sc) if sc is not None else {},
                      events=evt, event_map=xp.recognise(evt) if evt is not None else {}, sheets=sheets)


def _guess_sheets(sheets: dict):
    scan, ev = None, None
    for n, df in sheets.items():
        kind = xp.table_kind(xp.recognise(df))
        if kind == "events" and ev is None:
            ev = n
        elif kind == "scans" and scan is None:
            scan = n
    return scan, ev


def _section_upload(store: dict) -> None:
    ss = st.session_state
    ui.section(tr("2 · Upload new experiment", "2 · رفع تجربة جديدة"))
    st.caption(tr("Excel (.xlsx, .xls) or CSV; a RASID serial log (.txt / .log) is also accepted. Drag a file onto the box or browse. Uploaded files are read in memory; "
                  "the original file and the default dataset are never modified.",
                  "ملفات Excel أو CSV (وسجل تسلسلي .txt/.log). اسحب الملف أو تصفّح. تُقرأ الملفات في الذاكرة ولا يُعدّل الملف الأصلي أو البيانات الافتراضية."))
    c1, c2 = st.columns([1.6, 1])
    with c1:
        up = st.file_uploader(tr("Experiment file", "ملف التجربة"), type=["xlsx", "xls", "csv", "txt", "log"], key="cl_upload")
    with c2:
        make_active = st.toggle(tr("Make the new upload the active dataset", "اجعل الملف الجديد مجموعة البيانات النشطة"),
                                value=True, key="cl_make_active")
    if up is not None:
        data = up.getvalue()
        h = hashlib.sha1(data).hexdigest()[:10]
        if h not in ss["cl_seen"]:
            try:
                sheets = xp.read_file(up.name, data)
            except Exception as exc:  # noqa: BLE001
                st.error(tr(f"Could not read {up.name}: {exc}", f"تعذّرت قراءة {up.name}: {exc}"))
                sheets = None
            if sheets is not None:
                if not sheets:
                    st.error(tr(f"{up.name} contains no non-empty worksheet.", f"لا توجد ورقة غير فارغة في {up.name}."))
                else:
                    name, k = up.name, 2
                    while name in store:
                        name, k = f"{up.name} ({k})", k + 1
                    sc, evs = _guess_sheets(sheets)
                    store[name] = _make_dataset(name, sheets, sc, evs)
                    ss["cl_seen"][h] = name
                    if make_active:
                        ss["cl_active"] = name
                    st.success(tr(f"Loaded {up.name}: {len(sheets)} table(s).", f"تم تحميل {up.name}: {len(sheets)} جدول."))
        else:
            st.caption(tr(f"{up.name} is already loaded as '{ss['cl_seen'][h]}'.", f"{up.name} محمّل باسم '{ss['cl_seen'][h]}'."))

    names = list(store)
    a1, a2, a3 = st.columns([2, 1, 1], vertical_alignment="bottom")
    a1.selectbox(tr("Active dataset (used by sections 3–6 and 8)", "مجموعة البيانات النشطة (الأقسام 3–6 و8)"), names,
                 key="cl_active", format_func=lambda n: ("★ " if n == ss["cl_default"] else "⬆ ") + n)

    def _to_default():
        ss["cl_active"] = ss["cl_default"]

    def _remove():
        n = ss["cl_active"]
        if n != ss["cl_default"]:
            store.pop(n, None)
            ss["cl_seen"] = {h: v for h, v in ss["cl_seen"].items() if v != n}
            ss["cl_active"] = ss["cl_default"]
    a2.button(tr("Return to default dataset", "العودة للبيانات الافتراضية"), on_click=_to_default, width="stretch",
              disabled=ss["cl_active"] == ss["cl_default"])
    a3.button(tr("Remove this upload", "إزالة هذا الملف"), on_click=_remove, width="stretch",
              disabled=ss["cl_active"] == ss["cl_default"])

    ds = store[ss["cl_active"]]
    if ds.source == "upload":
        opts = [NONE] + list(ds.sheets)
        b1, b2 = st.columns(2)
        cur_s = next((n for n, df in ds.sheets.items() if df is ds.scans), NONE)
        cur_e = next((n for n, df in ds.sheets.items() if df is ds.events), NONE)
        ks, ke = f"cl_sheet_s_{ds.name}", f"cl_sheet_e_{ds.name}"
        ss.setdefault(ks, cur_s)
        ss.setdefault(ke, cur_e)
        s_sel = b1.selectbox(tr("Worksheet with scan / time-series data", "الورقة التي تحتوي بيانات المسح / السلسلة الزمنية"), opts, key=ks)
        e_sel = b2.selectbox(tr("Worksheet with target-event data", "الورقة التي تحتوي أحداث الهدف"), opts, key=ke)
        if s_sel != cur_s or e_sel != cur_e:
            nd = _make_dataset(ds.name, ds.sheets, s_sel, e_sel)
            store[ds.name] = nd


# ------------------------------------------------------------------ 3 preview & mapping
SCAN_ROLES = ["record", "time", "scan_angle", "distance", "status", "reference", "corrected", "log"]
EVENT_ROLES = ["event", "record", "distance", "reference", "initial", "corrected", "final", "log"]
ROLE_LABEL = {
    "record": ("Record / sample index", "رقم السجل / العينة"), "time": ("Time", "الزمن"), "scan_angle": ("Scan angle", "زاوية المسح"),
    "distance": ("Distance", "المسافة"), "status": ("Status / class", "الحالة"), "log": ("Log messages", "رسائل السجل"),
    "reference": ("Reference angle (scan / detected)", "زاوية المرجع (المسح / المكتشفة)"),
    "corrected": ("Corrected / response angle", "الزاوية المصححة / الاستجابة"), "initial": ("Initial position", "الموضع الابتدائي"),
    "final": ("Final position", "الموضع النهائي"), "event": ("Event number", "رقم الحدث"),
}


def _section_mapping(ds: xp.Dataset) -> None:
    ui.section(tr("3 · Data preview & column mapping", "3 · معاينة البيانات وربط الأعمدة"))
    ui.src_line("RAW", tr(f"Active dataset: {ds.name}. Columns were recognised automatically from their headers; "
                          "change any mapping below. Choose which columns are the reference and the response.",
                          f"مجموعة البيانات النشطة: {ds.name}. تم التعرف على الأعمدة تلقائيًا؛ يمكنك تغيير الربط أدناه."))
    for tbl, df, mp, roles, title in (("scans", ds.scans, ds.scan_map, SCAN_ROLES, tr("Scan / time-series table", "جدول المسح / السلسلة الزمنية")),
                                      ("events", ds.events, ds.event_map, EVENT_ROLES, tr("Target-event table", "جدول أحداث الهدف"))):
        if df is None:
            st.caption(f"{title}: " + tr("not selected", "غير محدد"))
            continue
        auto = xp.recognise(df)
        st.markdown(f"**{title}** · {len(df)} " + tr("rows", "صف") + f" · {len(df.columns)} " + tr("columns", "عمود"))
        st.dataframe(df.head(12), hide_index=True)
        cols = [NONE] + [str(c) for c in df.columns]
        grid = st.columns(4)
        for j, role in enumerate(roles):
            key = f"map_{ds.name}_{tbl}_{'|'.join(map(str, df.columns))[:80]}_{role}"
            cur = mp.get(role)
            if key not in st.session_state:
                st.session_state[key] = str(cur) if cur is not None and str(cur) in cols else NONE
            lab = tr(*ROLE_LABEL[role])
            tag = tr(" (auto)", " (تلقائي)") if auto.get(role) and str(auto.get(role)) == st.session_state[key] else ""
            v = grid[j % 4].selectbox(lab + tag, cols, key=key)
            mp[role] = None if v == NONE else next(c for c in df.columns if str(c) == v)
        units = [{"column": str(c), "role": next((tr(*ROLE_LABEL[r]) for r, cc in mp.items() if cc == c and r in ROLE_LABEL), "—"),
                  "unit": xp.detect_unit(c) or "—",
                  "numeric values": int(pd.to_numeric(df[c], errors="coerce").notna().sum())} for c in df.columns]
        with st.expander(tr("Detected roles, units and numeric content", "الأدوار والوحدات المكتشفة")):
            st.dataframe(pd.DataFrame(units), hide_index=True)


# ------------------------------------------------------------------ 4 validation
def _section_validation(ds: xp.Dataset) -> pd.DataFrame:
    ui.section(tr("4 · Data validation", "4 · التحقق من البيانات"))
    val = pd.DataFrame(xp.validate(ds))
    if val.empty:
        val = pd.DataFrame([{"level": "ok", "table": "—", "check": "—", "detail": "No issues."}])
    n_err, n_warn = int((val.level == "error").sum()), int((val.level == "warn").sum())
    ui.chips([(tr(f"{n_err} error(s)", f"{n_err} خطأ"), "bad" if n_err else "ok"),
              (tr(f"{n_warn} warning(s)", f"{n_warn} تحذير"), "warn" if n_warn else "ok")])
    st.caption(tr("Invalid values are never replaced with zero and missing measurements are never filled in: each "
                  "calculation simply leaves out the rows it cannot use, and the issue is listed here.",
                  "لا تُستبدل القيم غير الصالحة بالصفر ولا تُختلق القياسات المفقودة؛ تُستبعد الصفوف غير الصالحة من الحساب فقط."))
    icon = {"ok": "✓", "warn": "⚠", "error": "✕"}
    show = val.assign(level=val.level.map(lambda v: f"{icon.get(v, '')} {v}"))
    st.dataframe(show, hide_index=True)
    return val


# ------------------------------------------------------------------ 5 analysis
def _section_analysis(ds: xp.Dataset, ev, val) -> None:
    ui.section(tr("5 · Experimental analysis", "5 · التحليل التجريبي"))
    ui.src_line("EXPERIMENTAL", ds.name)
    s = xp.scan_summary(ds)
    if s:
        items = [(tr("Records", "السجلات"), str(s["records"]), tr("scan table", "جدول المسح"))]
        if "valid_readings" in s:
            items += [(tr("Valid readings", "قراءات صالحة"), str(s["valid_readings"]), tr("distance > 0", "المسافة > 0")),
                      (tr("Invalid readings", "قراءات غير صالحة"), str(s["invalid_readings"]),
                       tr(f"incl. {s['no_echo_-1']} × −1, empty or non-numeric", f"منها {s['no_echo_-1']} × −1")),
                      (tr("Distance min / mean / max", "المسافة أدنى / متوسط / أعلى"),
                       f"{ui.fmt(s['distance_min'], 1)} / {ui.fmt(s['distance_mean'], 1)} / {ui.fmt(s['distance_max'], 1)}", tr("valid only", "الصالحة فقط"))]
        if ev is not None:
            items.append((tr("Detections (events)", "الاكتشافات (الأحداث)"), str(len(ev)), tr("event table", "جدول الأحداث")))
        ui.cards(items)
    elif ev is None:
        ui.empty(tr("NO TABLE SELECTED FOR ANALYSIS", "لم يتم اختيار جدول للتحليل"))
        return
    cs = xp.correction_stats(ev)
    if ev is not None:
        st.write("")
        _project_label()
        _stats_cards(cs)
        if cs.get("det_angles"):
            st.caption(tr("Detection angles: ", "زوايا الاكتشاف: ") + ", ".join(f"{v:g}°" for v in cs["det_angles"]) +
                       tr(f" · detection distance {ui.fmt(cs.get('det_dist_min'), 2)}–{ui.fmt(cs.get('det_dist_max'), 2)} cm",
                          f" · مسافة الاكتشاف {ui.fmt(cs.get('det_dist_min'), 2)}–{ui.fmt(cs.get('det_dist_max'), 2)} سم"))
        _event_table(ev)
    # time-domain metrics only with a real time series and a defined reference
    m = ds.scan_map
    st.markdown("**" + tr("Time-response metrics (rise time, settling time, overshoot, steady-state error)",
                          "مقاييس الاستجابة الزمنية") + "**")
    if ds.scans is not None and m.get("time") and m.get("reference") and m.get("corrected"):
        r = xp.step_metrics_from_data(xp.num(ds.scans, m["time"]), xp.num(ds.scans, m["reference"]), xp.num(ds.scans, m["corrected"]))
        if r:
            ui.cards([(tr("Step", "الخطوة"), f"{r['step_from']:g}° → {r['step_to']:g}°", ui.src_label_text("EXPERIMENTAL")),
                      (tr("Rise time 10–90 %", "زمن الصعود"), ui.fmt(r["rise_10_90_s"], 3, " s"), ""),
                      (tr("Settling time 2 %", "زمن الاستقرار"), ui.fmt(r["settling_2pct_s"], 3, " s"), ""),
                      (tr("Overshoot", "التجاوز"), ui.fmt(r["overshoot_pct"], 2, " %"), ""),
                      (tr("Steady-state error", "خطأ الحالة المستقرة"), ui.fmt(r["steady_state_error_deg"], 3, "°"), "")])
        else:
            ui.note(tr("Not calculated: the mapped reference column is not a single clean step (exactly one change) with at "
                       "least 10 time samples, so rise/settling/overshoot would be meaningless.",
                       "لم تُحسب: عمود المرجع ليس خطوة واحدة نظيفة مع 10 عينات زمنية على الأقل."))
    else:
        extra = (tr("The RASID closed-loop test logs one corrected angle per event (no time series of Servo 2's position), "
                    "so it does not support them.", "اختبار راصد يسجل زاوية مصححة واحدة لكل حدث دون سلسلة زمنية لموضع السيرفو 2.")
                 if ds.source == "default" else
                 tr("Map the time, reference and response columns in section 3 if your file has them.",
                    "اربط أعمدة الزمن والمرجع والاستجابة في القسم 3 إن وُجدت."))
        ui.note(tr("Not calculated: these need a time column plus a reference and a response angle sampled over time in the "
                   "same table (scan / time-series table). ", "لم تُحسب: تتطلب عمود زمن مع زاوية مرجع واستجابة مسجلة عبر الزمن في الجدول نفسه. ") + extra)


# ------------------------------------------------------------------ 6 graphs
GRAPH_TITLES = [
    ("Scan angle vs time / record", "زاوية المسح مقابل الزمن / السجل"),
    ("Distance vs scan angle", "المسافة مقابل زاوية المسح"),
    ("Initial vs corrected position", "الموضع الابتدائي مقابل المصحح"),
    ("Angular correction vs event", "التصحيح الزاوي مقابل الحدث"),
    ("Target detection angle vs event", "زاوية اكتشاف الهدف مقابل الحدث"),
    ("Final vs corrected position", "الموضع النهائي مقابل المصحح"),
    ("Position error vs time", "خطأ الموضع مقابل الزمن"),
    ("Servo position response vs time", "استجابة موضع السيرفو مقابل الزمن"),
    ("Experimental event comparison", "مقارنة الأحداث التجريبية"),
    ("Reference & corrected position", "المرجع والموضع المصحح"),
    ("Angular error (corrected − scan)", "الخطأ الزاوي (المصححة − المسح)"),
    ("Available control output", "مخرج التحكم المتاح"),
]


def build_figs(ds: xp.Dataset, ev) -> list[tuple[str, go.Figure | None, str | None]]:
    t = [tr(*x) for x in GRAPH_TITLES]
    res = [
        xc.g_scan_angle(ds),
        xc.g_dist_angle(ds),
        xc.g_xy_events(ev, "initial", "corrected", t[2], tr("Initial angle (°)", "الزاوية الابتدائية (°)"),
                       tr("Corrected angle (°)", "الزاوية المصححة (°)"), ref_line=True),
        xc.g_correction_bar(ev),
        xc.g_xy_events(ev, "event", "reference", t[4], tr("Event (#)", "الحدث"), tr("Detected angle (°)", "الزاوية المكتشفة (°)")),
        xc.g_xy_events(ev, "corrected", "final", t[5], tr("Corrected angle (°)", "الزاوية المصححة (°)"),
                       tr("Final angle (°)", "الزاوية النهائية (°)"), ref_line=True),
        xc.g_time_series(ds, "error"),
        xc.g_time_series(ds, "response"),
        xc.g_event_comparison(ev),
        xc.g_ref_corrected(ev),
        xc.g_angular_error(ev),
        xc.g_control_output(ev),
    ]
    out = []
    for k, (title, (fig, why)) in enumerate(zip(t, res), start=1):
        if fig is not None:
            fig.update_layout(title=f"{k} · {fig.layout.title.text} · " + tr("EXPERIMENTAL", "تجريبي"))
        out.append((f"{k} · {title}", fig, why))
    return out


def _section_graphs(ds: xp.Dataset, ev):
    ui.section(tr("6 · Interactive graphs & results", "6 · الرسوم التفاعلية والنتائج"))
    ui.src_line("EXPERIMENTAL", tr(f"{ds.name} · original data points; hover any point for its values. Graphs update "
                                   "whenever the active dataset or its column mapping changes.",
                                   f"{ds.name} · نقاط البيانات الأصلية؛ تتحدث الرسوم عند تغيير البيانات أو الربط."))
    ui.note(tr("<b>Event-based vs continuous.</b> Graphs on scan records (1–2) are sampled once per scan step. Graphs on detection "
               "events (3–6, 9–12) hold one value per event: they show where Servo 2 was commanded and the project-defined "
               "corrected position (corrected position = measured position; angular error = corrected angle − scan angle). "
               "They are not a continuous Servo 2 time series, so no rise time, settling time or overshoot is derived from them. "
               "Graphs 7–8 appear only when an uploaded table has a time column with a response angle.",
               "<b>قائم على الأحداث مقابل المستمر.</b> رسوم سجلات المسح (1–2) تُؤخذ مرة لكل خطوة مسح. رسوم الأحداث (3–6، 9–12) "
               "تحمل قيمة واحدة لكل حدث (الموضع المصحح = الموضع المقاس؛ الخطأ الزاوي = المصححة − زاوية المسح). ليست سلسلة زمنية "
               "مستمرة للسيرفو 2، لذا لا يُشتق منها زمن صعود أو استقرار أو تجاوز. الرسمان 7–8 يظهران فقط عند وجود عمود زمن مع زاوية استجابة."))
    figs = build_figs(ds, ev)
    shown = [f for f in figs if f[1] is not None]
    missing = [f for f in figs if f[1] is None]
    for k in range(0, len(shown), 2):
        cols = st.columns(2)
        for c, (title, fig, _) in zip(cols, shown[k:k + 2]):
            with c:
                ui.plot(fig, key=f"clg_{title[:2]}")
    if missing:
        st.markdown("**" + tr("Graphs not shown for this dataset", "رسوم غير معروضة لهذه البيانات") + "**")
        for title, _, why in missing:
            st.caption(f"✕ {title}: " + tr("not generated, ", "لم يُنشأ، ") + why + ".")
    return figs


# ------------------------------------------------------------------ 7 comparison
def _ds_row(name: str, ds: xp.Dataset) -> dict:
    ev = xp.event_analysis(ds)
    s, cs = xp.scan_summary(ds), xp.correction_stats(ev)
    angle_units = sorted({v or "deg (assumed)" for (t, r), v in ds.units().items() if r in xp.ANGLE_ROLES})
    dist_units = sorted({v or "cm (assumed)" for (t, r), v in ds.units().items() if r == "distance"})
    return {"dataset": name, "type": "default" if ds.source == "default" else "upload",
            "records": s.get("records", np.nan), "valid": s.get("valid_readings", np.nan),
            "invalid": s.get("invalid_readings", np.nan), "events": np.nan if ev is None else len(ev),
            "mean distance": s.get("distance_mean", np.nan), "mean Δθ (°)": cs.get("mean", np.nan),
            "std Δθ (°)": cs.get("std", np.nan), "mean eθ (°)": cs.get("e_theta_mean", np.nan),
            "mean e (%)": cs.get("e_pct_mean", np.nan), "angle unit": ", ".join(angle_units) or "—",
            "distance unit": ", ".join(dist_units) or "—"}


def _section_compare(store: dict) -> None:
    ui.section(tr("7 · Experiment comparison", "7 · مقارنة التجارب"))
    names = list(store)
    if len(names) < 2:
        ui.empty(tr("UPLOAD AT LEAST ONE MORE EXPERIMENT TO COMPARE WITH THE DEFAULT DATASET",
                    "ارفع تجربة أخرى على الأقل للمقارنة مع البيانات الافتراضية"))
        return
    if "cl_cmp" in st.session_state:
        st.session_state["cl_cmp"] = [n for n in st.session_state["cl_cmp"] if n in names][:4]
    sel = st.multiselect(tr("Datasets to compare (2–4)", "مجموعات البيانات للمقارنة (2–4)"), names, default=names[:4],
                         max_selections=4, key="cl_cmp")
    if len(sel) < 2:
        st.caption(tr("Select at least two datasets.", "اختر مجموعتين على الأقل."))
        return
    ui.src_line("EXPERIMENTAL", tr("Each dataset keeps its own colour and name in every graph and table.",
                                   "تحتفظ كل مجموعة بلونها واسمها في كل رسم وجدول."))
    rows = pd.DataFrame([_ds_row(n, store[n]) for n in sel])
    st.dataframe(rows.round(3), hide_index=True)
    au = set(rows["angle unit"]) - {"—"}
    du = set(rows["distance unit"]) - {"—"}
    if len(au) > 1 or len(du) > 1:
        ui.note(tr(f"<b>Units differ between datasets</b> (angle: {sorted(au)}, distance: {sorted(du)}). Overlays below "
                   "only include datasets whose units match the first selected dataset; values are not converted.",
                   "<b>الوحدات مختلفة بين المجموعات</b>. تُعرض فقط المجموعات المتوافقة مع الأولى ولا تُحوّل القيم."))
    ref_au, ref_du = rows["angle unit"].iloc[0], rows["distance unit"].iloc[0]
    symbols = ["circle", "diamond", "square", "triangle-up"]
    f1, f2, f3 = go.Figure(), go.Figure(), go.Figure()
    skipped = []
    for k, n in enumerate(sel):
        ds, row = store[n], rows.iloc[k]
        col, sym = xc.DS_COLORS[k % 4], symbols[k % 4]
        mk = dict(size=8, color=col, symbol=sym, line=dict(color=PANEL, width=1))
        m = ds.scan_map
        if ds.scans is not None and m.get("scan_angle") and m.get("distance") and row["distance unit"] == ref_du and row["angle unit"] == ref_au:
            a, d = xp.num(ds.scans, m["scan_angle"]), xp.num(ds.scans, m["distance"])
            ok = d > 0
            f1.add_trace(go.Scatter(x=a[ok], y=d[ok], mode="markers", name=n, marker=mk,
                                    hovertemplate=f"{n}<br>%{{x}}° · %{{y:.2f}}<extra></extra>"))
        elif ds.scans is not None:
            skipped.append(n)
        ev = xp.event_analysis(ds)
        if ev is not None and "angular_correction" in ev and row["angle unit"] == ref_au:
            f2.add_trace(go.Bar(x=ev["event"], y=ev["angular_correction"], name=n, marker_color=col,
                                marker_line=dict(color=PANEL, width=1.5), hovertemplate=f"{n}<br>event %{{x}}: Δθ %{{y}}°<extra></extra>"))
            if "e_pct" in ev:
                f3.add_trace(go.Scatter(x=ev["event"], y=ev["e_pct"], mode="lines+markers", name=n, marker=mk,
                                        line=dict(color=col, width=2), hovertemplate=f"{n}<br>event %{{x}}: e %{{y:.2f}} %<extra></extra>"))
    c1, c2 = st.columns(2)
    with c1:
        if f1.data:
            f1.update_layout(title=tr("Distance vs scan angle · compared · EXPERIMENTAL", "المسافة مقابل الزاوية · مقارنة · تجريبي"),
                             xaxis_title=tr("Scan angle (°)", "زاوية المسح (°)"), yaxis_title=tr("Distance (cm)", "المسافة (سم)"),
                             height=380, showlegend=True)
            ui.plot(f1, key="clc_f1")
        else:
            ui.empty(tr("No compatible scan tables to overlay", "لا توجد جداول مسح متوافقة"))
    with c2:
        if f2.data:
            f2.update_layout(title=tr("Angular correction per event · compared", "التصحيح الزاوي لكل حدث · مقارنة"), barmode="group",
                             xaxis_title=tr("Event (#)", "الحدث"), yaxis_title="Δθ (°)", height=380, showlegend=True)
            f2.update_xaxes(dtick=1)
            ui.plot(f2, key="clc_f2")
        else:
            ui.empty(tr("No compatible event tables to compare", "لا توجد جداول أحداث متوافقة"))
    if f3.data:
        f3.update_layout(title=tr("Angular difference e% per event · compared (project-defined)", "e% لكل حدث · مقارنة"),
                         xaxis_title=tr("Event (#)", "الحدث"), yaxis_title="e (%)", height=340, showlegend=True)
        f3.update_xaxes(dtick=1)
        ui.plot(f3, key="clc_f3")
    if skipped:
        st.caption(tr("Left out of the distance overlay (missing columns or different units): ", "مستبعدة من التراكب: ") + ", ".join(skipped))


# ------------------------------------------------------------------ 8 export
def _section_export(ds: xp.Dataset, ev, val: pd.DataFrame, figs) -> None:
    ui.section(tr("8 · Export report", "8 · تصدير التقرير"))
    st.caption(tr("Exports are generated in memory as new files for download. Original uploads and the bundled "
                  "workbooks are never overwritten.",
                  "تُنشأ ملفات التصدير في الذاكرة كملفات جديدة. لا يُستبدل أي ملف أصلي."))
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in ds.name.rsplit(".", 1)[0])[:40]
    mapping = pd.DataFrame([{"table": t, "role": r, "column": str(c)} for t, mp in (("scans", ds.scan_map), ("events", ds.event_map))
                            for r, c in mp.items() if c is not None])
    if mapping.empty:
        mapping = pd.DataFrame([{"table": "—", "role": "—", "column": "—"}])
    summ = {**{f"scan · {k}": v for k, v in xp.scan_summary(ds).items()},
            **{f"Δθ · {k}": v for k, v in xp.correction_stats(ev).items() if k != "det_angles"}}
    summary = pd.DataFrame([{"quantity": k, "value": v} for k, v in summ.items()])
    if summary.empty:
        summary = pd.DataFrame([{"quantity": "—", "value": "—"}])
    sheets = {"README": pd.DataFrame({"note": [f"Dataset: {ds.name}", "Label: EXPERIMENTAL (recorded data)", PROJECT_NOTE,
                                               "Original values are copied unchanged; invalid readings are flagged, not replaced."]}),
              "Mapping": mapping, "Validation": val, "Results": summary}
    if ds.scans is not None:
        sheets["Original_scan_table"] = ds.scans
    if ds.events is not None:
        sheets["Original_event_table"] = ds.events
    if ev is not None:
        sheets["Event_analysis"] = ev
    c1, c2, c3, c4 = st.columns(4)
    c1.download_button(tr("Analyzed data · Excel", "البيانات المحللة · Excel"), to_excel(sheets), f"RASID_analysis_{safe}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch", key="clx_xlsx")
    c2.download_button(tr("Analyzed data · CSV (zip)", "البيانات المحللة · CSV"), to_csv_zip(sheets), f"RASID_analysis_{safe}_csv.zip",
                       mime="application/zip", width="stretch", key="clx_csv")
    c3.download_button(tr("Calculated results · CSV", "النتائج المحسوبة · CSV"), summary.to_csv(index=False).encode(),
                       f"RASID_results_{safe}.csv", mime="text/csv", width="stretch", key="clx_res")
    sig = (ds.name, tuple(sorted((k, str(v)) for k, v in {**ds.scan_map, **{f"e_{a}": b for a, b in ds.event_map.items()}}.items())))
    ready = st.session_state.get("clx_ready")
    if c4.button(tr("Prepare graph images & PDF report", "تجهيز صور الرسوم وتقرير PDF"), width="stretch", key="clx_prep"):
        with st.spinner(tr("Rendering graphs…", "جارٍ رسم الرسوم…")):
            pngs = [(t, xc.fig_to_png(f)) for t, f, _ in figs if f is not None]
            miss = [(t, w) for t, f, w in figs if f is None]
            zbuf = io.BytesIO()
            with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as z:
                for t, png in pngs:
                    z.writestr("".join(ch if ch.isalnum() else "_" for ch in t)[:50] + ".png", png)
            pdf = analysis_pdf(ds.name, mapping, val, summary, ev, pngs, miss)
            ready = st.session_state["clx_ready"] = {"sig": sig, "zip": zbuf.getvalue(), "pdf": pdf, "n": len(pngs)}
    if ready and ready["sig"] == sig:
        d1, d2 = st.columns(2)
        d1.download_button(tr(f"Graphs · PNG images ({ready['n']}, zip)", f"الرسوم · صور PNG ({ready['n']})"), ready["zip"],
                           f"RASID_graphs_{safe}.zip", mime="application/zip", width="stretch", key="clx_png")
        d2.download_button(tr("Analysis report · PDF", "تقرير التحليل · PDF"), ready["pdf"], f"RASID_report_{safe}.pdf",
                           mime="application/pdf", width="stretch", key="clx_pdf")


# ================================================================== legacy helpers (kept)
def _event_notes(events: pd.DataFrame) -> None:
    e = events.copy()
    for c in ("detected_angle", "corrected_angle", "final_servo2", "scan_record"):
        if c in e:
            e[c] = pd.to_numeric(e[c], errors="coerce")
    offsets = (e["corrected_angle"] - e["detected_angle"]).dropna()
    repeat = 0
    if "scan_record" in e:
        prev = e.shift(1)
        repeat = int(((e["detected_angle"] == prev["detected_angle"]) & (e["scan_record"] - prev["scan_record"] == 1)).sum())
    off_txt = ", ".join(f"{v:+g}°" for v in sorted(offsets.unique())) if len(offsets) else "—"
    ui.note(tr(
        f"<b>Feed-forward, not feedback.</b> Corrected − detected = {off_txt} in every event: the firmware adds "
        f"round(ESTIMATED_ERROR_DEG = {se.FIRMWARE_OFFSET_DEG}°) to the command. "
        "'Final Servo 2 angle' is the value the firmware <i>commanded</i>; no sensor measures Servo 2's real angle, so the "
        "error is never measured or fed back during operation."
        + (f" {repeat} event(s) re-detect at the same angle on the very next scan record: after a detection the sketch "
           "does not advance <code>scanAngle</code>, so a stationary target is detected repeatedly." if repeat else ""),
        f"<b>تعويض أمامي وليس تغذية راجعة.</b> الفرق بين الزاوية المصححة والمكتشفة = {off_txt} في كل حدث. "
        "زاوية السيرفو 2 النهائية قيمة مأمورة، ولا يوجد حساس يقيس الزاوية الفعلية."
        + (f" {repeat} حدث تكرر عند نفس الزاوية في السجل التالي لأن البرنامج لا يزيد زاوية المسح بعد الاكتشاف." if repeat else "")))


# ------------------------------------------------------------------ simulation
def _simulation() -> None:
    ui.src_line("SIMULATED", tr("Firmware state machine with a modelled sensor. Servo 2 landing angles are PREDICTED from the measured calibration.",
                                "آلة الحالات مع حساس منمذج. زوايا وصول السيرفو 2 متنبأ بها من المعايرة المقاسة."))
    c1, c2, c3, c4 = st.columns(4)
    th = c1.slider(tr("Detection threshold (cm)", "عتبة الاكتشاف (سم)"), 5.0, 200.0, 15.0, 1.0,
                   help=tr("Stock firmware: 15 cm", "البرنامج الأصلي: 15 سم"))
    off = c2.number_input(tr("Feed-forward offset (°)", "إزاحة التعويض (°)"), -20.0, 20.0, se.FIRMWARE_OFFSET_DEG, 0.1,
                          format="%.4f")
    tang = c3.slider(tr("Target angle (°)", "زاوية الهدف (°)"), 0, 180, 110, 5)
    tdist = c4.slider(tr("Target distance (cm)", "مسافة الهدف (سم)"), 3.0, 150.0, 10.0, 0.5)
    c5, c6, c7 = st.columns(3)
    steps = c5.slider(tr("Scan steps to simulate", "خطوات المسح"), 20, 200, 60, 10)
    move = c6.toggle(tr("Remove target after first detection", "إزالة الهدف بعد أول اكتشاف"), value=False)
    noise = c7.slider(tr("Noise σ (cm)", "الضوضاء σ (سم)"), 0.0, 5.0, 0.5, 0.1)

    an = se.analyse(servo_error_view.current_table())
    cfg = SweepConfig(step=10, interval_ms=250, noise_sd_cm=noise, background_cm=None,
                      targets=[SimTarget(float(tang), float(tdist), 10.0)], beam_half_deg=7.5)
    calib = lambda c: float(se.measured_from_command(an, [c])[0])
    if move:
        s1, e1 = simulate_closed_loop(cfg, th, off, max_steps=steps, calib_fn=calib)
        if len(e1):
            k = int(e1["scan_record"].iloc[0])
            cfg2 = SweepConfig(**{**cfg.__dict__, "targets": []})
            s2, _ = simulate_closed_loop(cfg2, th, off, max_steps=steps - k, calib_fn=calib)
            s2["record"] += k
            s2["time_s"] += float(s1["time_s"].iloc[k - 1]) + 1.5
            scans = pd.concat([s1.iloc[:k], s2], ignore_index=True)
            events = e1.iloc[:1]
        else:
            scans, events = s1, e1
    else:
        scans, events = simulate_closed_loop(cfg, th, off, max_steps=steps, calib_fn=calib)

    ui.cards([
        (tr("Scan records", "سجلات المسح"), str(len(scans)), ui.src_label_text("SIMULATED")),
        (tr("Detections", "الاكتشافات"), str(len(events)), tr(f"threshold {th:g} cm", f"العتبة {th:g} سم")),
        (tr("Servo 2 command", "أمر السيرفو 2"), ui.fmt(events["final_servo2"].iloc[0], 0, "°") if len(events) else "—",
         tr("round(detected + offset)", "round(المكتشفة + الإزاحة)")),
        (tr("Predicted landing error", "خطأ الوصول المتوقع"),
         ui.fmt(events["predicted_error"].iloc[0], 2, "°") if len(events) else "—",
         ui.src_label_text("PREDICTED")),
    ])
    if len(events) > 1 and not move:
        ui.note(tr("With a stationary target inside the threshold the firmware re-detects it at the same angle after "
                   "every 1.5 s correction/resume cycle and never resumes the sweep — the same pattern seen in the "
                   "recorded data (events 1 and 2 at 70°).",
                   "مع هدف ثابت داخل العتبة يعيد البرنامج اكتشافه عند الزاوية نفسها بعد كل دورة تصحيح ولا يستأنف المسح."))
    a, b = st.columns(2)
    with a:
        ui.plot(charts.scatter_xy(scans, "time_s", "angle", "SIMULATED", tr("Time (s)", "الزمن (ث)"),
                                  tr("Scanner angle (°)", "زاوية الماسح (°)"), tr("Scanner position vs time · SIMULATED", "موضع الماسح · محاكاة"),
                                  mode="lines+markers"), key="cls_pos")
    with b:
        v = scans[scans["distance"] > 0]
        ui.plot(charts.radar(v, "SIMULATED", rmax=max(50.0, tdist * 1.5), threshold=th,
                             events=events if len(events) else None,
                             title=tr("Sweep field · SIMULATED", "مجال المسح · محاكاة")), key="cls_radar")
    if len(events):
        st.dataframe(events, hide_index=True)
