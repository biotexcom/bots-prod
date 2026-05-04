"""Bilingual template tests for analysis_templates.py (Phase S5).

Per `.claude/rules/templates.md §11`, every template class must have at
least one test that asserts the UZ branch via `_lang_var.set("uz")`.
"""

from __future__ import annotations

import pytest

from libs.i18n import _lang_var
from potential.common.hints import compute_hint
from potential.features.potential_pipeline.templates.analysis_templates import (
    ANALYSES_RESULT_HINTS_RU,
    ANALYSES_RESULT_HINTS_UZ,
    ANALYSES_WAITING_HINTS_RU,
    ANALYSES_WAITING_HINTS_UZ,
    TREATMENT_HINTS_RU,
    TREATMENT_HINTS_UZ,
    AnalysesCancelTemplates,
    AnalysisMainLineTemplates,
    RejectedBannerTemplates,
    SubAnalysesResultTemplates,
    SubAnalysesWaitingTemplates,
    SubTreatmentTemplates,
    TreatmentCancelTemplates,
    TreatmentProlongTemplates,
    VerdictRejectedTemplates,
    VerdictTreatmentTemplates,
)


@pytest.fixture(autouse=True)
def _reset_lang() -> None:
    _lang_var.set("ru")


# ===== AnalysisMainLineTemplates (Y-format per S14 Rule 10) =====


def test_track_b_appointment_ru_uz() -> None:
    _lang_var.set("ru")
    assert (
        AnalysisMainLineTemplates.track_b_appointment(day_month="22 апреля")
        == "🧪 <b>Анализы</b> 22 апреля"
    )
    _lang_var.set("uz")
    assert "<b>Tahlillar</b>" in AnalysisMainLineTemplates.track_b_appointment(
        day_month="22 aprel",
    )


def test_track_b_doctor_1st_waiting_ru_uz() -> None:
    _lang_var.set("ru")
    assert (
        AnalysisMainLineTemplates.track_b_doctor_1st_waiting(day_month="15 мая")
        == "🥼 <b>1-й врач</b> 15 мая"
    )
    _lang_var.set("uz")
    out = AnalysisMainLineTemplates.track_b_doctor_1st_waiting(day_month="15 may")
    assert "<b>1-shifokor</b>" in out


def test_track_b_treatment_active_with_short_ru_uz() -> None:
    _lang_var.set("ru")
    out_ru = AnalysisMainLineTemplates.track_b_treatment_active(
        day_month="14 июня",
        short="Хламидиоз",
    )
    assert out_ru == "🤒 <b>Лечение</b> 14 июня\n«Хламидиоз»"
    _lang_var.set("uz")
    out_uz = AnalysisMainLineTemplates.track_b_treatment_active(
        day_month="14 iyun",
        short="Xlamidioz",
    )
    assert "<b>Davolash</b>" in out_uz
    assert "«Xlamidioz»" in out_uz


def test_track_b_treatment_active_no_short_ru() -> None:
    _lang_var.set("ru")
    assert (
        AnalysisMainLineTemplates.track_b_treatment_active(
            day_month="14 июня",
            short="",
        )
        == "🤒 <b>Лечение</b> 14 июня"
    )


def test_track_b_closed_doctor_1st_ok_ru_uz() -> None:
    _lang_var.set("ru")
    assert (
        AnalysisMainLineTemplates.track_b_closed_doctor_1st_ok(day_month="18 мая")
        == "✅ <b>1-й врач</b> 18 мая"
    )
    _lang_var.set("uz")
    out = AnalysisMainLineTemplates.track_b_closed_doctor_1st_ok(day_month="18 may")
    assert "✅ <b>1-shifokor</b>" in out


def test_track_b_closed_appointment_no_show_ru_uz() -> None:
    _lang_var.set("ru")
    out_ru = AnalysisMainLineTemplates.track_b_closed_appointment_no_show(
        day_month="22 апреля",
        short="Не пришла",
    )
    assert out_ru == "❌ <b>Анализы</b> 22 апреля\n«Не пришла»"
    _lang_var.set("uz")
    out_uz = AnalysisMainLineTemplates.track_b_closed_appointment_no_show(
        day_month="22 aprel",
        short="Kelmadi",
    )
    assert "❌ <b>Tahlillar</b>" in out_uz
    assert "«Kelmadi»" in out_uz


def test_track_b_closed_doctor_1st_rejected_ru_uz() -> None:
    _lang_var.set("ru")
    out_ru = AnalysisMainLineTemplates.track_b_closed_doctor_1st_rejected(
        day_month="18 мая",
        short="Бесплодие",
    )
    assert out_ru == "❌ <b>1-й врач</b> 18 мая\n«Бесплодие»"
    _lang_var.set("uz")
    out_uz = AnalysisMainLineTemplates.track_b_closed_doctor_1st_rejected(
        day_month="18 may",
        short="Bepushtlik",
    )
    assert "❌ <b>1-shifokor</b>" in out_uz
    assert "«Bepushtlik»" in out_uz


def test_track_b_closed_treatment_failed_ru_uz() -> None:
    _lang_var.set("ru")
    out_ru = AnalysisMainLineTemplates.track_b_closed_treatment_failed(
        day_month="2 мая",
        short="Бросила",
    )
    assert out_ru == "❌ <b>Лечение</b> 2 мая\n«Бросила»"
    _lang_var.set("uz")
    out_uz = AnalysisMainLineTemplates.track_b_closed_treatment_failed(
        day_month="2 may",
        short="Tashladi",
    )
    assert "❌ <b>Davolash</b>" in out_uz
    assert "«Tashladi»" in out_uz


# ===== Hint tables =====


def test_analyses_waiting_hints_ru_uz() -> None:
    assert "Осталось 5 дней" in compute_hint(5, ANALYSES_WAITING_HINTS_RU)
    assert "Сегодня день сдачи" in compute_hint(0, ANALYSES_WAITING_HINTS_RU)
    assert "Завтра" in compute_hint(1, ANALYSES_WAITING_HINTS_RU)
    assert "Срок прошёл 1 день" in compute_hint(-1, ANALYSES_WAITING_HINTS_RU)
    assert "Срок прошёл 3 дней" in compute_hint(-3, ANALYSES_WAITING_HINTS_RU)
    # UZ
    assert "5 kun qoldi" in compute_hint(5, ANALYSES_WAITING_HINTS_UZ)
    assert "Bugun" in compute_hint(0, ANALYSES_WAITING_HINTS_UZ)


def test_analyses_result_hints_ru_uz() -> None:
    assert "Обычный срок" in compute_hint(1, ANALYSES_RESULT_HINTS_RU)
    assert "Уже можно узнать" in compute_hint(3, ANALYSES_RESULT_HINTS_RU)
    assert "5 дней без результата" in compute_hint(5, ANALYSES_RESULT_HINTS_RU)
    assert "Прошло 8 дней" in compute_hint(8, ANALYSES_RESULT_HINTS_RU)
    # UZ
    assert "Odatdagi muddat" in compute_hint(1, ANALYSES_RESULT_HINTS_UZ)
    assert "Natijani bilish mumkin" in compute_hint(3, ANALYSES_RESULT_HINTS_UZ)


def test_treatment_hints_ru_uz() -> None:
    assert "Осталось 5 дней" in compute_hint(5, TREATMENT_HINTS_RU)
    assert "Сегодня последний день" in compute_hint(0, TREATMENT_HINTS_RU)
    assert "закончилось 3 дней назад" in compute_hint(-3, TREATMENT_HINTS_RU)
    assert "Прошло 10 дней" in compute_hint(-10, TREATMENT_HINTS_RU)
    # UZ
    assert "5 kun qoldi" in compute_hint(5, TREATMENT_HINTS_UZ)
    assert "Bugun oxirgi kun" in compute_hint(0, TREATMENT_HINTS_UZ)


# ===== SubAnalysesWaitingTemplates =====


def test_sub_analyses_waiting_picker_titles_ru_uz() -> None:
    _lang_var.set("ru")
    assert "Назначить анализы" in SubAnalysesWaitingTemplates.picker_title_initial()
    assert "Пересдача" in SubAnalysesWaitingTemplates.picker_title_retake()
    assert "Перенести" in SubAnalysesWaitingTemplates.picker_title_reschedule()
    _lang_var.set("uz")
    assert "Tahlillarni tayinlash" in SubAnalysesWaitingTemplates.picker_title_initial()
    assert "qayta topshirish" in SubAnalysesWaitingTemplates.picker_title_retake()


def test_sub_analyses_waiting_header_ru_uz() -> None:
    _lang_var.set("ru")
    assert "придёт на анализы" in SubAnalysesWaitingTemplates.header(
        appointment_iso="22.04.2026",
        is_retake=False,
    )
    assert "пересдачу" in SubAnalysesWaitingTemplates.header(
        appointment_iso="05.05.2026",
        is_retake=True,
    )
    _lang_var.set("uz")
    assert "tahlilga keladi" in SubAnalysesWaitingTemplates.header(
        appointment_iso="22.04.2026",
        is_retake=False,
    )


def test_sub_analyses_waiting_header_with_extension() -> None:
    _lang_var.set("ru")
    text = SubAnalysesWaitingTemplates.header_with_extension(
        appointment_iso="22.04.2026",
        count_word="2 раза",
        is_retake=False,
    )
    assert "перенесено 2 раза" in text


def test_sub_analyses_waiting_buttons_ru_uz() -> None:
    _lang_var.set("ru")
    assert "Пришла" in SubAnalysesWaitingTemplates.btn_arrived()
    assert "Перенести" in SubAnalysesWaitingTemplates.btn_reschedule()
    assert "Не пришла" in SubAnalysesWaitingTemplates.btn_no_show()
    assert "Назад" in SubAnalysesWaitingTemplates.btn_back()
    assert "Отмена" in SubAnalysesWaitingTemplates.btn_cancel_step()
    _lang_var.set("uz")
    assert "Keldi" in SubAnalysesWaitingTemplates.btn_arrived()
    assert "Kelmadi" in SubAnalysesWaitingTemplates.btn_no_show()


# ===== SubAnalysesResultTemplates =====


def test_sub_analyses_result_header_ru_uz() -> None:
    _lang_var.set("ru")
    assert "сдала" in SubAnalysesResultTemplates.header_submitted(
        submitted_iso="18.04",
        is_retake=False,
    )
    assert "Пересдала" in SubAnalysesResultTemplates.header_submitted(
        submitted_iso="05.05",
        is_retake=True,
    )
    _lang_var.set("uz")
    assert "topshirgan" in SubAnalysesResultTemplates.header_submitted(
        submitted_iso="18.04",
        is_retake=False,
    )


def test_sub_analyses_result_buttons_ru_uz() -> None:
    _lang_var.set("ru")
    assert "Всё ок" in SubAnalysesResultTemplates.btn_verdict_ok()
    assert "Лечение" in SubAnalysesResultTemplates.btn_verdict_treatment()
    assert "Не подходит" in SubAnalysesResultTemplates.btn_verdict_rejected()
    assert "Назад" in SubAnalysesResultTemplates.btn_back()
    _lang_var.set("uz")
    assert "Hammasi yaxshi" in SubAnalysesResultTemplates.btn_verdict_ok()
    assert "Davolash" in SubAnalysesResultTemplates.btn_verdict_treatment()
    assert "Mos emas" in SubAnalysesResultTemplates.btn_verdict_rejected()


# ===== SubTreatmentTemplates =====


def test_sub_treatment_header_ru_uz() -> None:
    _lang_var.set("ru")
    assert "Лечится до 02.05" in SubTreatmentTemplates.header(
        end_iso="02.05.2026",
        description="антибиотики",
    )
    _lang_var.set("uz")
    assert "Davolanmoqda" in SubTreatmentTemplates.header(
        end_iso="02.05.2026",
        description="antibiotik",
    )


def test_sub_treatment_header_with_extension() -> None:
    _lang_var.set("ru")
    text = SubTreatmentTemplates.header_with_extension(
        end_iso="15.05.2026",
        description="антибиотики + еще неделя",
        count_word="1 раз",
    )
    assert "продлено 1 раз" in text


def test_sub_treatment_buttons_ru_uz() -> None:
    _lang_var.set("ru")
    assert "Пересдача" in SubTreatmentTemplates.btn_retake()
    assert "Продлить" in SubTreatmentTemplates.btn_prolong()
    assert "Не лечилась" in SubTreatmentTemplates.btn_cancel()
    assert "Назад" in SubTreatmentTemplates.btn_back()
    _lang_var.set("uz")
    assert "Qayta topshirish" in SubTreatmentTemplates.btn_retake()
    assert "Uzaytirish" in SubTreatmentTemplates.btn_prolong()
    assert "Davolanmagan" in SubTreatmentTemplates.btn_cancel()


def test_sub_treatment_picker_titles_ru_uz() -> None:
    _lang_var.set("ru")
    assert "Пересдача после лечения" in SubTreatmentTemplates.picker_title_retake()
    _lang_var.set("uz")
    assert (
        "Davolanishdan keyin qayta topshirish"
        in SubTreatmentTemplates.picker_title_retake()
    )


def test_sub_treatment_truncation_hint_ru_uz() -> None:
    _lang_var.set("ru")
    assert "полная история" in SubTreatmentTemplates.truncation_hint()
    _lang_var.set("uz")
    assert "to'liq tarix" in SubTreatmentTemplates.truncation_hint()


# ===== AnalysesCancelTemplates =====


def test_analyses_cancel_prompt_ru_uz() -> None:
    _lang_var.set("ru")
    assert "Не пришла на анализы" in AnalysesCancelTemplates.prompt()
    assert "Напиши причину" in AnalysesCancelTemplates.prompt()
    _lang_var.set("uz")
    assert "Tahlilga kelmadi" in AnalysesCancelTemplates.prompt()


def test_analyses_cancel_confirm_ru_uz() -> None:
    _lang_var.set("ru")
    text = AnalysesCancelTemplates.confirm(original="orig", normalized="norm")
    assert "Так правильно" in text
    assert "Ты написала: orig" in text
    _lang_var.set("uz")
    text_uz = AnalysesCancelTemplates.confirm(original="orig", normalized="norm")
    assert "Shunday to'g'rimi" in text_uz


def test_analyses_cancel_buttons_ru_uz() -> None:
    _lang_var.set("ru")
    assert "Сохранить" in AnalysesCancelTemplates.btn_save()
    _lang_var.set("uz")
    assert "Saqlash" in AnalysesCancelTemplates.btn_save()


# ===== VerdictTreatmentTemplates =====


def test_verdict_treatment_prompt_ru_uz() -> None:
    _lang_var.set("ru")
    assert "Лечение" in VerdictTreatmentTemplates.prompt_description()
    _lang_var.set("uz")
    assert "Davolash" in VerdictTreatmentTemplates.prompt_description()


def test_verdict_treatment_picker_title_ru_uz() -> None:
    _lang_var.set("ru")
    assert "До какой даты" in VerdictTreatmentTemplates.picker_title_end_date(
        "антибиотики",
    )
    _lang_var.set("uz")
    assert "Qaysi kungacha" in VerdictTreatmentTemplates.picker_title_end_date(
        "antibiotik",
    )


# ===== VerdictRejectedTemplates =====


def test_verdict_rejected_prompt_ru_uz() -> None:
    _lang_var.set("ru")
    assert "Не подходит" in VerdictRejectedTemplates.prompt()
    _lang_var.set("uz")
    assert "Mos emas" in VerdictRejectedTemplates.prompt()


def test_verdict_rejected_buttons_ru_uz() -> None:
    _lang_var.set("ru")
    assert "Сохранить" in VerdictRejectedTemplates.btn_save()
    _lang_var.set("uz")
    assert "Saqlash" in VerdictRejectedTemplates.btn_save()


# ===== TreatmentProlongTemplates =====


def test_treatment_prolong_prompt_addition_ru_uz() -> None:
    _lang_var.set("ru")
    assert "Что добавляем" in TreatmentProlongTemplates.prompt_addition("антибиотики")
    _lang_var.set("uz")
    assert "Nima qo'shamiz" in TreatmentProlongTemplates.prompt_addition("antibiotik")


def test_treatment_prolong_picker_title_ru_uz() -> None:
    _lang_var.set("ru")
    assert "новой даты" in TreatmentProlongTemplates.picker_title_new_end("еще")
    _lang_var.set("uz")
    assert "Yangi qaysi kungacha" in TreatmentProlongTemplates.picker_title_new_end(
        "yana",
    )


# ===== TreatmentCancelTemplates =====


def test_treatment_cancel_prompt_ru_uz() -> None:
    _lang_var.set("ru")
    assert "Не лечилась" in TreatmentCancelTemplates.prompt()
    _lang_var.set("uz")
    assert "Davolanmagan" in TreatmentCancelTemplates.prompt()


# ===== RejectedBannerTemplates (Mode 3) =====


def test_rejected_banner_ru_uz() -> None:
    _lang_var.set("ru")
    text = RejectedBannerTemplates.banner(
        rejection_date="21.04.2026",
        reason_truncated="бесплодие 2 степени",
    )
    assert "Не подходит" in text
    assert "21.04.2026" in text
    assert "бесплодие 2 степени" in text
    _lang_var.set("uz")
    text_uz = RejectedBannerTemplates.banner(
        rejection_date="21.04.2026",
        reason_truncated="bepushtlik",
    )
    assert "Mos emas" in text_uz
    assert "Sababi" in text_uz
