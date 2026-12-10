"""Servo Error Analysis / تحليل أخطاء محرك السيرفو (MEN322-SERVO_ERROR.xlsx)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

import plotly.graph_objects as go

from rasid import charts, data_io, servo_error as se, servo_tests as stt, ui
from rasid.theme import CREAM, MUTED, PANEL
from rasid.i18n import tr


@st.cache_data
def _workbook():
    return data_io.load_servo_error(), data_io.load_servo_error_cached()


def current_table() -> pd.DataFrame:
    """The (possibly edited) calibration table, shared with other pages."""
    if "servo_table" in st.session_state:
        return st.session_state["servo_table"]
    return _workbook()[0]


def render() -> None:
    st.markdown('<div class="rs-title">Servo Error Analysis · <span dir="rtl">تحليل أخطاء محرك السيرفو</span></div>',
                unsafe_allow_html=True)
    ui.section(tr("Original calibration dataset · MEN322-SERVO_ERROR.xlsx", "بيانات المعايرة الأصلية · MEN322-SERVO_ERROR.xlsx"))
    ui.src_line("CALIBRATION", tr("MEN322-SERVO_ERROR.xlsx: Servo 2 commanded to 6 angles, 4 measured trials each. "
                                   "Error = commanded − measured average (workbook column G).",
                                   "السيرفو 2 بست زوايا وأربع محاولات لكل زاوية. الخطأ = المطلوب − متوسط المقاس."))
    base, cached = _workbook()
    c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
    with c2:
        if st.button(tr("Reset to workbook", "إعادة إلى المصنف"), width="stretch"):
            st.session_state.pop("servo_table", None)
            st.session_state.pop("servo_editor", None)
            st.session_state.pop("servo_base", None)
            st.rerun()
    with c1:
        st.caption(tr("Edit the table to add trials/angles; all results update. Edited values are no longer the workbook's.",
                      "عدّل الجدول لإضافة محاولات أو زوايا؛ تتحدث النتائج. القيم المعدلة لم تعد قيم المصنف."))
    if "servo_editor" not in st.session_state:  # fresh mount: start from the last committed table
        st.session_state["servo_base"] = current_table()
    edited = st.data_editor(st.session_state.get("servo_base", base), num_rows="dynamic", key="servo_editor", hide_index=True,
                            column_config={"commanded_deg": st.column_config.NumberColumn(tr("Commanded (°)", "المطلوب (°)"), min_value=0, max_value=180),
                                           **{f"trial_{i}": st.column_config.NumberColumn(tr(f"Trial {i} (°)", f"المحاولة {i} (°)"))
                                              for i in range(1, 5)}})
    edited = edited.dropna(subset=["commanded_deg"]).sort_values("commanded_deg").reset_index(drop=True)
    st.session_state["servo_table"] = edited
    is_original = edited.reset_index(drop=True).equals(base.reset_index(drop=True))
    if not is_original:
        ui.chips([(tr("Edited — differs from workbook", "معدّل — يختلف عن المصنف"), "warn")])
    if len(edited) < 2:
        ui.empty(tr("AT LEAST TWO COMMANDED ANGLES ARE NEEDED", "مطلوب زاويتان على الأقل"))
        return

    an = se.analyse(edited)
    s = se.summary(an)
    fit = se.linear_fit(an)
    ui.cards([
        ("MAE", f"{s['MAE_deg']:.4f}°", tr("mean |cmd − measured|", "متوسط الخطأ المطلق")),
        (tr("Full-scale error", "الخطأ نسبةً للمدى الكامل"), f"{s['full_scale_error_pct']:.3f}%", tr("MAE / 180° × 100", "MAE / 180° × 100")),
        ("RMSE", f"{s['RMSE_deg']:.3f}°", tr(f"max |e| = {s['max_abs_error_deg']:.2f}°", f"أقصى خطأ = {s['max_abs_error_deg']:.2f}°")),
        (tr("Mean signed error", "متوسط الخطأ بالإشارة"), f"{s['mean_signed_error_deg']:+.3f}°",
         tr("positive = servo undershoots", "موجب = السيرفو لا يصل للزاوية")),
    ])
    st.write("")
    ui.cards([
        (tr("Mean percent error", "متوسط الخطأ النسبي"), f"{s['mean_percent_error']:.2f}%", tr("|e| / commanded", "|e| / المطلوب")),
        (tr("Repeatability", "قابلية التكرار"), f"{s['mean_trial_std_deg']:.2f}°", tr("mean trial std-dev", "متوسط الانحراف المعياري")),
        (tr("Calibration slope", "ميل المعايرة"), f"{fit[0]:.4f}", tr(f"intercept {fit[1]:+.3f}°, R² {fit[2]:.4f}", f"المقطع {fit[1]:+.3f}°")),
        (tr("Firmware offset", "إزاحة البرنامج الثابت"), f"+{se.FIRMWARE_OFFSET_DEG}°", "ESTIMATED_ERROR_DEG"),
    ])

    if is_original:
        chk = an.merge(cached, on="commanded_deg")
        ok = (np.allclose(chk["measured_avg"], chk["avg_xlsx"]) and np.allclose(chk["signed_error"], chk["err_xlsx"])
              and np.allclose(chk["full_scale_pct"] / 100, chk["frac_xlsx"]))
        if ok:
            st.caption("✓ " + tr("Recomputed averages, errors and error/180 match the workbook's cached formula values.",
                                 "المتوسطات والأخطاء المعاد حسابها تطابق قيم صيغ المصنف."))
        else:
            st.warning(tr("Recomputed values differ from the workbook cache.", "القيم المعاد حسابها تختلف عن المصنف."))

    ui.section(tr("Per-angle results", "النتائج لكل زاوية"))
    show = an[["commanded_deg", "n_trials", "measured_avg", "trial_std", "signed_error", "abs_error",
               "percent_error", "full_scale_pct"]].rename(columns={
        "commanded_deg": tr("Commanded (°)", "المطلوب (°)"), "n_trials": "n",
        "measured_avg": tr("Measured avg (°)", "متوسط المقاس (°)"), "trial_std": tr("Trial SD (°)", "الانحراف (°)"),
        "signed_error": tr("Signed error (°)", "الخطأ بالإشارة (°)"), "abs_error": tr("Abs error (°)", "الخطأ المطلق (°)"),
        "percent_error": tr("% of command", "% من المطلوب"), "full_scale_pct": tr("% of 180°", "% من 180°")})
    st.dataframe(show.round(4), hide_index=True)

    pred_full = se.feedforward_prediction(an, np.arange(0, 181, 10))
    show_pred = st.toggle(tr("Overlay PREDICTED error after the firmware's fixed offset", "عرض الخطأ المتوقع بعد الإزاحة الثابتة"),
                          value=True, key="se_pred")
    a, b = st.columns(2)
    with a:
        ui.plot(charts.servo_error_bars(an, pred_full[pred_full["within_measured_range"]] if show_pred else None), key="se_bars")
    with b:
        gx = np.linspace(an["commanded_deg"].min(), an["commanded_deg"].max(), 200)
        ui.plot(charts.calibration_curve(an, fit, gx, se.measured_from_command(an, gx)), key="se_cal")

    ui.section(tr("Calibration interpolation", "استيفاء المعايرة"))
    i1, i2 = st.columns([1, 2])
    with i1:
        tgt = st.number_input(tr("Desired Servo 2 angle (°)", "زاوية السيرفو 2 المطلوبة (°)"), 0.0, 180.0, 90.0, 1.0)
        method = st.radio(tr("Model", "النموذج"), ["interp", "linear"], horizontal=True,
                          format_func=lambda m: tr("Piecewise-linear", "خطي متقطع") if m == "interp" else tr("LS line", "خط المربعات الصغرى"))
    with i2:
        raw_act = float(se.measured_from_command(an, [tgt], method)[0])
        ff_cmd = float(np.clip(np.round(tgt + se.FIRMWARE_OFFSET_DEG), 0, 180))
        ff_act = float(se.measured_from_command(an, [ff_cmd], method)[0])
        inv = float(se.command_for_target(an, [tgt], method)[0])
        inv_c = float(np.clip(inv, 0, 180))
        inside = bool(se.in_measured_range(an, [tgt])[0])
        ui.table(pd.DataFrame({
            tr("Strategy", "الاستراتيجية"): [tr("No correction", "بدون تصحيح"), tr("Firmware fixed offset", "إزاحة ثابتة (البرنامج)"),
                                              tr("Inverse calibration", "معايرة عكسية")],
            tr("Command sent (°)", "الأمر المرسل (°)"): [f"{tgt:.1f}", f"{ff_cmd:.0f}", f"{inv_c:.2f}" + (" ⚠ clipped" if inv != inv_c else "")],
            tr("Predicted actual (°)", "الفعلي المتوقع (°)"): [f"{raw_act:.2f}", f"{ff_act:.2f}",
                                                                f"{float(se.measured_from_command(an, [inv_c], method)[0]):.2f}"],
            tr("Predicted error (°)", "الخطأ المتوقع (°)"): [f"{tgt - raw_act:+.2f}", f"{tgt - ff_act:+.2f}",
                                                             f"{tgt - float(se.measured_from_command(an, [inv_c], method)[0]):+.2f}"],
        }))
        st.markdown(ui.src("PREDICTED") + ("" if inside else " ⚠ " + tr(
            f"{tgt:g}° is outside the measured range ({an['commanded_deg'].min():g}–{an['commanded_deg'].max():g}°): extrapolated.",
            f"{tgt:g}° خارج المدى المقاس: قيمة مستقرأة.")), unsafe_allow_html=True)

    with st.expander(tr("Predicted residual error table, 0–180° (from measured calibration)", "جدول الخطأ المتبقي المتوقع 0–180°")):
        st.dataframe(pred_full.round(2), hide_index=True)
        inr = pred_full[pred_full["within_measured_range"]]
        st.caption(tr(
            f"Within the measured range: predicted MAE without correction {inr['error_uncorrected'].abs().mean():.2f}°, "
            f"with the fixed offset {inr['error_fixed_offset'].abs().mean():.2f}°, with inverse calibration "
            f"{inr['error_inverse_cal'].abs().mean():.2f}°. These are model predictions, not measurements.",
            f"ضمن المدى المقاس: MAE المتوقع بدون تصحيح {inr['error_uncorrected'].abs().mean():.2f}°، مع الإزاحة الثابتة "
            f"{inr['error_fixed_offset'].abs().mean():.2f}°، مع المعايرة العكسية {inr['error_inverse_cal'].abs().mean():.2f}°. "
            "هذه تنبؤات وليست قياسات."))

    ui.note(tr(
        "<b>Why the firmware correction is feed-forward.</b> <code>ESTIMATED_ERROR_DEG = 8.7083</code> is this table's MAE, "
        "added as one constant to every command. The measured error is not constant (4.5° at 30° to 11.75° at 180°), "
        "so a fixed offset over-corrects small angles and under-corrects large ones. A true closed loop needs a sensor "
        "on Servo 2 (e.g. the pot wiper or an AS5600) feeding the measured angle back to C(s); the angle-dependent "
        "inverse calibration above is a better feed-forward until then. The residuals in the table above are predictions; "
        "the separate five-point protractor test below measured the +8° correction at its five angles only.",
        "<b>لماذا التصحيح تعويض أمامي.</b> القيمة 8.7083 هي متوسط الخطأ المطلق وتضاف كثابت لكل أمر. الخطأ المقاس غير ثابت "
        "(4.5° عند 30° إلى 11.75° عند 180°)، لذلك تزيد الإزاحة الثابتة التصحيح للزوايا الصغيرة وتنقصه للكبيرة. "
        "الحلقة المغلقة الحقيقية تحتاج حساساً على السيرفو 2. القيم المتبقية أعلاه تنبؤات؛ واختبار المنقلة أدناه قاس تصحيح +8° عند خمس زوايا فقط."))
    render_latest_tests(an, s)


# ------------------------------------------------------------------ latest five-point protractor tests
ORIG_C, BASE_C, CORR_C = "#d28e05", "#338ced", "#00a888"


def render_latest_tests(an: pd.DataFrame, s: dict) -> None:
    b, c, sm = stt.baseline(), stt.corrected(), stt.summary()
    ui.section(tr("Latest Servo 2 baseline experiment (5 reference angles)", "أحدث تجربة أساس للسيرفو 2 (5 زوايا مرجعية)"))
    ui.src_line("CALIBRATION", tr("Manual protractor readings, one reading per angle. A separate test: it does not replace the workbook above.",
                                  "قراءات يدوية بالمنقلة، قراءة واحدة لكل زاوية. اختبار منفصل لا يستبدل المصنف أعلاه."))
    st.dataframe(b.rename(columns={"reference_deg": tr("Reference (°)", "المرجع (°)"), "measured_deg": tr("Measured (°)", "المقاس (°)"),
                                   "error_deg": tr("Angular error (°)", "الخطأ الزاوي (°)"), "abs_error_deg": "|e| (°)"}), hide_index=True)
    ui.section(tr("Latest Servo 2 correction experiment (fixed +8° compensation)", "أحدث تجربة تصحيح للسيرفو 2 (تعويض ثابت +8°)"))
    ui.src_line("CALIBRATION", tr("Corrected servo command = reference angle + 8°. Manual protractor readings at the same five angles.",
                                  "أمر السيرفو المصحح = الزاوية المرجعية + 8°. قراءات يدوية بالمنقلة عند الزوايا الخمس نفسها."))
    st.dataframe(c.rename(columns={"reference_deg": tr("Reference (°)", "المرجع (°)"), "command_deg": tr("Corrected command (°)", "الأمر المصحح (°)"),
                                   "measured_deg": tr("Measured (°)", "المقاس (°)"), "remaining_error_deg": tr("Remaining error (°)", "الخطأ المتبقي (°)"),
                                   "abs_error_deg": "|e| (°)"}), hide_index=True)
    ui.cards([
        (tr("Original calibration MAE", "MAE المعايرة الأصلية"), f"{s['MAE_deg']:.6f}°", tr(f"{len(an)} angles × 4 trials · FS {s['full_scale_error_pct']:.6f} %", f"{len(an)} زوايا × 4 محاولات")),
        (tr("Baseline MAE (5-point)", "MAE الأساس (5 نقاط)"), f"{sm['baseline_mae']:g}°", tr("no correction", "بدون تصحيح")),
        (tr("MAE after +8° correction", "MAE بعد تصحيح +8°"), f"{sm['corrected_mae']:g}°", tr("same 5 points", "النقاط الخمس نفسها")),
        (tr("Recorded MAE reduction", "الانخفاض المسجل في MAE"), f"{sm['reduction_pct']:g} %", tr("5 tested points only", "النقاط الخمس المختبرة فقط")),
    ])
    ui.note(tr("<b>Scope.</b> The 0° remaining error applies only to the five tested angles (30°–150°) read by hand with a protractor. "
               "It does not show zero error at other angles or operating conditions, and the readings are not continuous sensor feedback.",
               "<b>النطاق.</b> الخطأ المتبقي 0° ينطبق فقط على الزوايا الخمس المختبرة (30°–150°) المقروءة يدويًا بالمنقلة، "
               "ولا يعني خطأً صفريًا عند زوايا أو ظروف أخرى، وليست القراءات تغذية راجعة مستمرة من حساس."))

    def base_fig(title, xt, yt, h=360):
        f = go.Figure()
        f.update_layout(title=title, xaxis_title=xt, yaxis_title=yt, height=h, showlegend=True)
        return f
    mk = lambda col, sym: dict(size=10, color=col, symbol=sym, line=dict(color=PANEL, width=1.2))
    o_lab = tr("Original calibration (avg of 4 trials)", "المعايرة الأصلية (متوسط 4 محاولات)")
    b_lab = tr("Baseline 5-point test", "اختبار الأساس 5 نقاط")
    c_lab = tr("+8° correction test", "اختبار تصحيح +8°")
    a1, a2 = st.columns(2)
    with a1:
        f = base_fig(tr("Commanded vs measured angle · SERVO CALIBRATION", "الزاوية المطلوبة مقابل المقاسة · معايرة"),
                     tr("Commanded angle (°)", "الزاوية المطلوبة (°)"), tr("Measured angle (°)", "الزاوية المقاسة (°)"))
        f.add_trace(go.Scatter(x=[0, 185], y=[0, 185], mode="lines", name="y = x", line=dict(color=MUTED, dash="dot", width=1), hoverinfo="skip"))
        f.add_trace(go.Scatter(x=an["commanded_deg"], y=an["measured_avg"], mode="lines+markers", name=o_lab, marker=mk(ORIG_C, "circle"),
                               line=dict(color=ORIG_C, width=1.6), hovertemplate="%{x}° → %{y:.2f}°<extra></extra>"))
        f.add_trace(go.Scatter(x=b["reference_deg"], y=b["measured_deg"], mode="lines+markers", name=b_lab, marker=mk(BASE_C, "diamond"),
                               line=dict(color=BASE_C, width=1.6), hovertemplate="%{x}° → %{y}°<extra></extra>"))
        f.add_trace(go.Scatter(x=c["command_deg"], y=c["measured_deg"], mode="lines+markers", name=c_lab + tr(" (command = ref + 8°)", " (الأمر = المرجع + 8°)"),
                               marker=mk(CORR_C, "square"), line=dict(color=CORR_C, width=1.6), hovertemplate="%{x}° → %{y}°<extra></extra>"))
        ui.plot(f, key="st_cmd_meas")
    with a2:
        f = base_fig(tr("Angular error vs reference angle · SERVO CALIBRATION", "الخطأ الزاوي مقابل الزاوية المرجعية · معايرة"),
                     tr("Reference / commanded angle (°)", "الزاوية المرجعية (°)"), tr("Error = reference − measured (°)", "الخطأ = المرجع − المقاس (°)"))
        f.add_hline(y=0, line=dict(color=MUTED, width=1))
        f.add_trace(go.Scatter(x=an["commanded_deg"], y=an["signed_error"], mode="lines+markers", name=o_lab, marker=mk(ORIG_C, "circle"), line=dict(color=ORIG_C, width=1.6)))
        f.add_trace(go.Scatter(x=b["reference_deg"], y=b["error_deg"], mode="lines+markers", name=b_lab, marker=mk(BASE_C, "diamond"), line=dict(color=BASE_C, width=1.6)))
        f.add_trace(go.Scatter(x=c["reference_deg"], y=c["remaining_error_deg"], mode="lines+markers", name=c_lab, marker=mk(CORR_C, "square"), line=dict(color=CORR_C, width=1.6)))
        ui.plot(f, key="st_err_ref")
    a3, a4 = st.columns(2)
    with a3:
        f = base_fig(tr("Before vs after +8° correction (5 tested angles)", "قبل وبعد تصحيح +8° (5 زوايا)"),
                     tr("Reference angle (°)", "الزاوية المرجعية (°)"), "|e| (°)")
        f.add_trace(go.Bar(x=b["reference_deg"].astype(str) + "°", y=b["abs_error_deg"], name=tr("Before (baseline)", "قبل (الأساس)"),
                           marker_color=BASE_C, marker_line=dict(color=PANEL, width=2)))
        f.add_trace(go.Bar(x=c["reference_deg"].astype(str) + "°", y=c["abs_error_deg"], name=tr("After (+8° correction)", "بعد (تصحيح +8°)"),
                           marker_color=CORR_C, marker_line=dict(color=PANEL, width=2), text=[f"{v:g}°" for v in c["abs_error_deg"]],
                           textposition="outside"))
        f.update_layout(barmode="group")
        ui.plot(f, key="st_before_after")
    with a4:
        names = [tr("Original calibration<br>(6 angles × 4 trials)", "المعايرة الأصلية"), tr("Baseline<br>(5 points)", "الأساس (5 نقاط)"),
                 tr("+8° correction<br>(5 points)", "تصحيح +8° (5 نقاط)")]
        vals = [s["MAE_deg"], sm["baseline_mae"], sm["corrected_mae"]]
        f = base_fig(tr("MAE comparison · SERVO CALIBRATION", "مقارنة MAE · معايرة"), "", "MAE (°)")
        f.add_trace(go.Bar(x=names, y=vals, marker_color=[ORIG_C, BASE_C, CORR_C], marker_line=dict(color=PANEL, width=2), width=0.5,
                           text=[f"{v:.4g}°" for v in vals], textposition="outside", name="MAE", showlegend=False,
                           hovertemplate="%{x}: %{y:.6g}°<extra></extra>"))
        f.update_yaxes(range=[0, max(vals) * 1.25])
        ui.plot(f, key="st_mae")
    st.caption(tr("The calibration curve (piecewise-linear and least-squares) for the original dataset is shown above. "
                  "Datasets keep their own colour: gold = original workbook, blue = baseline test, teal = correction test.",
                  "منحنى المعايرة للبيانات الأصلية معروض أعلاه. لكل مجموعة لونها: ذهبي = المصنف، أزرق = الأساس، أخضر = التصحيح."))
