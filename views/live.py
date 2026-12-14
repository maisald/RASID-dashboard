"""01 / LIVE MODE - closed loop / hardware (PySerial)."""
from __future__ import annotations

import time

import pandas as pd
import streamlit as st

from rasid import charts, ui
from rasid.i18n import tr
from rasid.serial_link import BAUD, SerialLink, available_ports
from rasid.theme import SRC_COLORS

FIRMWARE_THRESHOLD_CM = 15.0  # DETECTION_MAX_CM in RASID_CLOSED_LOOP.ino


def _link() -> SerialLink:
    if "serial_link" not in st.session_state:
        st.session_state.serial_link = SerialLink()
    return st.session_state.serial_link


def render() -> None:
    link = _link()
    ui.header(tr("01 / Live mode — closed loop / hardware", "01 / الوضع المباشر — حلقة مغلقة / العتاد"),
              tr("Live system overview", "نظرة عامة مباشرة على النظام"),
              tr("Physical sensor and actuator telemetry from the Arduino UNO serial connection "
                 f"({BAUD} baud).",
                 f"بيانات الحساس والمشغلات من منفذ Arduino UNO التسلسلي ({BAUD} baud)."))

    _connection_panel(link)
    _radar_controls()
    _live_body(link)
    with st.expander(tr("Detection threshold (hardware acknowledgment required)",
                        "عتبة الاكتشاف (تتطلب تأكيداً من العتاد)"), expanded=False):
        _threshold_panel(link)


def _connection_panel(link: SerialLink) -> None:
    ports = available_ports()
    c1, c2, c3 = st.columns([3, 1.2, 1.2], vertical_alignment="bottom")
    with c1:
        opts = [p for p, _ in ports]
        labels = {p: f"{p} — {d}" if d else p for p, d in ports}
        manual = st.toggle(tr("Type port name manually", "إدخال اسم المنفذ يدوياً"), value=not opts,
                           key="live_manual_port")
        if manual or not opts:
            port = st.text_input(tr("Serial port", "المنفذ التسلسلي"),
                                 value=link.port_name or ("COM3" if not opts else opts[0]),
                                 help=tr("e.g. COM3 on Windows, /dev/ttyACM0 on Linux, /dev/cu.usbmodem… on macOS",
                                         "مثل COM3 في ويندوز أو ‎/dev/ttyACM0‎ في لينكس"))
        else:
            port = st.selectbox(tr("Serial port", "المنفذ التسلسلي"), opts, format_func=lambda p: labels[p])
    with c2:
        if st.button(tr("↻ Refresh ports", "↻ تحديث المنافذ"), width="stretch"):
            st.rerun()
    with c3:
        if link.is_connected:
            if st.button(tr("Disconnect", "قطع الاتصال"), width="stretch"):
                link.disconnect()
                st.rerun()
        else:
            if st.button(tr("Connect Arduino UNO", "اتصال Arduino UNO"), type="primary", width="stretch"):
                if link.connect(port):
                    st.rerun()
    if not ports:
        st.caption(tr("No serial ports detected on this computer. Plug in the UNO via USB, then refresh.",
                      "لم يتم العثور على منافذ تسلسلية. وصّل اللوحة عبر USB ثم حدّث."))
    if link.error:
        st.error(link.error)


RADAR_MIN_CM, RADAR_MAX_CM = 5, 30


def _radar_controls() -> None:
    """Display settings for the live radar only (they never change the data or the firmware)."""
    c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
    with c1:
        st.slider(tr("Radar view range (cm)", "مدى عرض الرادار (سم)"), RADAR_MIN_CM, RADAR_MAX_CM, step=1,
                  key=ui.keep("live_radar_range", RADAR_MAX_CM))
        ui.save("live_radar_range")
    with c2:
        st.segmented_control(tr("Radar screen", "شاشة الرادار"), [180, 360], format_func=lambda v: f"{v}°",
                             required=True, key=ui.keep("live_radar_view", 180))
        ui.save("live_radar_view")


def _radar_settings() -> tuple[float, int]:
    return (float(st.session_state.get("live_radar_range", RADAR_MAX_CM)),
            int(st.session_state.get("live_radar_view", 180) or 180))


@st.fragment(run_every=0.75)
def _live_body(link: SerialLink) -> None:
    connected = link.is_connected
    if connected:
        link.drain()
    a = link.assembler
    scans = pd.DataFrame(a.scans)
    events = pd.DataFrame([e.__dict__ for e in a.events])
    last_age = (time.time() - link.last_packet_at) if link.last_packet_at else None
    streaming = connected and last_age is not None and last_age < 3

    ui.chips([
        (tr("Hardware connected", "العتاد متصل") if connected else tr("Hardware disconnected", "العتاد غير متصل"),
         "on" if connected else ""),
        (tr("Serial stream live", "البث التسلسلي نشط") if streaming else tr("Serial stream offline", "البث متوقف"),
         "ok" if streaming else ""),
        (tr(f"Port {link.port_name}", f"المنفذ {link.port_name}") if connected else tr("No port", "لا يوجد منفذ"), ""),
    ])

    if not connected:
        ui.cards([
            (tr("Current scan angle", "زاوية المسح الحالية"), "—", tr("Measured / live · awaiting connection", "مقاس · بانتظار الاتصال")),
            (tr("Measured distance", "المسافة المقاسة"), "—", "HC-SR04"),
            (tr("Target angle", "زاوية الهدف"), "—", tr("no target", "لا يوجد هدف")),
            (tr("Servo 2 command", "أمر السيرفو 2"), "—", tr("actuator telemetry", "بيانات المشغل")),
        ])
        st.write("")
        l, r = st.columns([1.6, 1])
        with l:
            rng, view = _radar_settings()
            ui.plot(charts.radar(None, "EXPERIMENTAL", rng, view=view,
                                 title=tr(f"Radar / sweep field · 0–{rng:g} cm", f"مجال المسح · 0–{rng:g} سم")),
                    key="live_radar_empty")
            ui.empty(tr("WAITING FOR LIVE TELEMETRY — the sweep grid is a display guide, not a measurement.",
                        "بانتظار البيانات المباشرة — الشبكة دليل عرض وليست قياساً."))
        with r:
            ui.section(tr("Hardware & stream", "العتاد والبث"))
            ui.table(pd.DataFrame({
                tr("Component", "المكوّن"): ["Arduino UNO", tr("Serial stream", "البث التسلسلي"), "HC-SR04 (D2/D3)",
                                              tr("Servo 1 scanner (D5)", "سيرفو 1 الماسح (D5)"),
                                              tr("Servo 2 follower (D6)", "سيرفو 2 التابع (D6)")],
                tr("Status", "الحالة"): [tr("Disconnected", "غير متصل"), tr("Offline", "متوقف")] +
                                          [tr("Awaiting data", "بانتظار البيانات")] * 3}))
            ui.note(tr("Live values appear only when hardware is connected. Unrecognised serial lines are "
                       "ignored and never converted into data.",
                       "تظهر القيم فقط عند توصيل العتاد. الأسطر غير المعروفة تُتجاهل ولا تتحول إلى بيانات."))
        if len(scans):
            st.download_button(tr("Download last live session (CSV)", "تنزيل آخر جلسة مباشرة (CSV)"),
                               scans.to_csv(index=False).encode(), "rasid_live_scans.csv", "text/csv")
        return

    last = scans.iloc[-1] if len(scans) else None
    last_ev = a.events[-1] if a.events else None
    ui.cards([
        (tr("Current scan angle", "زاوية المسح الحالية"), ui.fmt(last["angle"], 0, "°") if last is not None else "—",
         tr("Measured / live · Servo 1 command", "مباشر · أمر السيرفو 1")),
        (tr("Measured distance", "المسافة المقاسة"),
         (tr("no echo", "لا صدى") if last is not None and last["distance"] < 0 else ui.fmt(last["distance"], 2, " cm"))
         if last is not None else "—", "HC-SR04"),
        (tr("Target angle", "زاوية الهدف"), ui.fmt(last_ev.detected_angle, 0, "°") if last_ev else "—",
         tr(f"{len(a.events)} detection(s) this session", f"{len(a.events)} اكتشاف في هذه الجلسة")),
        (tr("Servo 2 command", "أمر السيرفو 2"),
         ui.fmt(last_ev.final_servo2 if last_ev and last_ev.final_servo2 is not None
                else (last_ev.initial_servo2 if last_ev else None), 0, "°"),
         tr("commanded (no position sensor)", "قيمة مأمورة (لا يوجد حساس موضع)")),
    ])
    st.write("")

    th = link.assembler.threshold_acked or link.assembler.threshold_reported or FIRMWARE_THRESHOLD_CM
    valid = scans[scans["distance"] > 0] if len(scans) else scans
    l, r = st.columns([1.6, 1])
    with l:
        rmax, view = _radar_settings()
        recent = valid.tail(60) if len(valid) else valid
        shown = recent[recent["distance"] <= rmax] if len(recent) else recent
        ev_shown = events[events["distance_cm"] <= rmax] if len(events) and "distance_cm" in events else events
        ui.plot(charts.radar(shown if len(shown) else None, "EXPERIMENTAL", rmax,
                             beam_angle=float(last["angle"]) if last is not None else None,
                             threshold=th if th and th <= rmax else None,
                             events=ev_shown if len(ev_shown) else None, view=view,
                             title=tr(f"Radar / sweep field · 0–{rmax:g} cm (last 60 valid readings)",
                                      f"مجال المسح · 0–{rmax:g} سم (آخر 60 قراءة صالحة)")),
                key="live_radar")
        if len(recent) > len(shown):
            st.markdown(tr(f"{len(recent) - len(shown)} of the last {len(recent)} readings are farther than {rmax:g} cm "
                           "and are outside this radar view.",
                           f"{len(recent) - len(shown)} من آخر {len(recent)} قراءة أبعد من {rmax:g} سم وخارج مدى العرض."))
    with r:
        ui.section(tr("Hardware & stream", "العتاد والبث"))
        ui.table(pd.DataFrame({
            tr("Item", "البند"): [tr("Port", "المنفذ"), tr("Lines received", "الأسطر المستلمة"),
                                  tr("Scan records", "سجلات المسح"), tr("Target events", "أحداث الهدف"),
                                  tr("Unrecognised lines", "أسطر غير معروفة"), tr("Last packet", "آخر حزمة")],
            tr("Value", "القيمة"): [link.port_name, link.lines_received, len(scans), len(a.events), len(a.unknown),
                                    f"{last_age:.1f} s ago" if last_age is not None else "—"]}))
        ui.note(tr("Time is the PC receive time; the closed-loop firmware prints no timestamp. "
                   "Servo 2 angles are the commanded values the firmware prints, not a measured position.",
                   "الزمن هو زمن الاستقبال في الحاسوب. زوايا السيرفو 2 قيم مأمورة يطبعها البرنامج الثابت وليست موضعاً مقاساً."))

    if len(scans):
        t1, t2, t3, t4, t5 = st.tabs([tr("Distance vs angle", "المسافة مقابل الزاوية"),
                                      tr("Distance vs time", "المسافة مقابل الزمن"),
                                      tr("Detections vs angle", "الاكتشافات مقابل الزاوية"),
                                      tr("Scanner position vs time", "موضع الماسح مقابل الزمن"),
                                      tr("Serial console", "وحدة التحكم التسلسلية")])
        nv = scans[scans["distance"] <= 0]
        with t1:
            ui.plot(charts.scatter_xy(valid, "angle", "distance", "EXPERIMENTAL", tr("Angle (°)", "الزاوية (°)"),
                                      tr("Distance (cm)", "المسافة (سم)"), tr("Distance vs scan angle", "المسافة مقابل زاوية المسح")),
                    key="live_dva")
            st.caption(tr(f"{len(nv)} no-echo readings (-1) not plotted.", f"{len(nv)} قراءة بلا صدى (-1) غير مرسومة."))
        with t2:
            ui.plot(charts.scatter_xy(valid, "t", "distance", "EXPERIMENTAL", tr("Time since connect (s)", "الزمن منذ الاتصال (ث)"),
                                      tr("Distance (cm)", "المسافة (سم)"), tr("Distance vs time", "المسافة مقابل الزمن"),
                                      mode="lines+markers"), key="live_dvt")
        with t3:
            ui.plot(charts.detections_by_angle(events, "EXPERIMENTAL",
                                               tr("Firmware TARGET DETECTED events by angle", "أحداث اكتشاف الهدف حسب الزاوية")),
                    key="live_det")
        with t4:
            ui.plot(charts.scatter_xy(scans, "t", "angle", "EXPERIMENTAL", tr("Time since connect (s)", "الزمن منذ الاتصال (ث)"),
                                      tr("Scanner angle (°)", "زاوية الماسح (°)"),
                                      tr("Scanner (Servo 1) commanded position vs time", "موضع الماسح المأمور مقابل الزمن"),
                                      mode="lines+markers"), key="live_pos")
        with t5:
            st.code("\n".join(raw for _, _, raw in a.log[-60:]) or "—", language=None)
    else:
        ui.empty(tr("CONNECTED — WAITING FOR 'Scan Angle: … | Distance: …' LINES",
                    "متصل — بانتظار أسطر المسح"))

    if len(events):
        ui.section(tr("Target detection", "اكتشاف الهدف"))
        st.dataframe(events, hide_index=True)
    if len(scans):
        st.download_button(tr("Download live session (CSV)", "تنزيل الجلسة المباشرة (CSV)"),
                           scans.to_csv(index=False).encode(), "rasid_live_scans.csv", "text/csv",
                           key="live_dl")


def _threshold_panel(link: SerialLink) -> None:
    a = link.assembler
    c1, c2 = st.columns([1, 1.3])
    with c1:
        req = st.number_input(tr("Requested detection threshold (cm)", "عتبة الاكتشاف المطلوبة (سم)"),
                              min_value=10.0, max_value=200.0, value=100.0, step=5.0, key="live_threshold")
        if st.button(tr("Send to Arduino", "إرسال إلى الأردوينو"), disabled=not link.is_connected):
            if link.send_threshold(req):
                st.toast(tr("Sent SET_THRESHOLD. Waiting for ACK…", "تم الإرسال. بانتظار التأكيد…"))
    with c2:
        _threshold_status(link)
    ui.note(tr(
        "The stock sketch <code>RASID_CLOSED_LOOP.ino</code> hard-codes <code>DETECTION_MAX_CM = 15.0</code> and "
        "reads nothing from serial, so it will never acknowledge a new value. Upload "
        "<code>firmware/RASID_CLOSED_LOOP_THRESHOLD.ino</code> (accepts <code>SET_THRESHOLD &lt;cm&gt;</code>, "
        "replies <code>ACK THRESHOLD: &lt;cm&gt;</code>) to change it from here. Note: the HC-SR04 is "
        "reliable to roughly its rated range; values above ~200 cm in the recorded data look like multipath.",
        "البرنامج الأصلي يثبّت العتبة على 15 سم ولا يقرأ أي أوامر تسلسلية، لذلك لن يؤكد أي قيمة جديدة. "
        "ارفع <code>RASID_CLOSED_LOOP_THRESHOLD.ino</code> الذي يقبل <code>SET_THRESHOLD</code> ويرد بـ "
        "<code>ACK THRESHOLD</code>."))


@st.fragment(run_every=1.0)
def _threshold_status(link: SerialLink) -> None:
    a = link.assembler
    status = link.threshold_status
    label = {"acknowledged": (tr("Acknowledged by Arduino", "مؤكَّد من الأردوينو"), "ok"),
             "pending": (tr("Pending — no ACK received", "قيد الانتظار — لم يصل تأكيد"), "warn"),
             "rejected": (tr("Rejected by Arduino", "رفضه الأردوينو"), "bad"),
             "not_sent": (tr("Not sent", "لم يُرسل"), "")}[status]
    ui.chips([label])
    active = (ui.fmt(a.threshold_acked, 1, " cm") if a.threshold_acked is not None
              else tr("unconfirmed", "غير مؤكد"))
    ui.table(pd.DataFrame({
        tr("Threshold", "العتبة"): [tr("Active on hardware (ACK only)", "الفعّالة على العتاد (بعد التأكيد فقط)"),
                                    tr("Requested from dashboard", "المطلوبة من اللوحة"),
                                    tr("Last value reported by board", "آخر قيمة أبلغت عنها اللوحة"),
                                    tr("Stock firmware constant", "الثابت في البرنامج الأصلي")],
        tr("Value", "القيمة"): [active, ui.fmt(link.threshold_requested, 1, " cm"),
                                ui.fmt(a.threshold_reported, 1, " cm"),
                                "15.0 cm (DETECTION_MAX_CM)"]}))
