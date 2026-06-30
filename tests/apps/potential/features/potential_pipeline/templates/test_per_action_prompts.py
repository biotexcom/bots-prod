"""Per-action prompt tests (Bug 3) — RU wording + UZ branch + bold wrapping."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from apps.potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
)
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _reset_lang() -> None:
    _lang_var.set("ru")


# --- RU wording (verbatim from the Phase A design tables) ------------------

_RU_CASES = [
    (ActionPrompts.other_describe_text, "Опишите, чего ждём"),
    (ActionPrompts.other_until_date, "До какой даты ждём?"),
    (ActionPrompts.other_complete_date, "Дата завершения"),
    (ActionPrompts.other_cancel_text, "Укажите причину отмены"),
    (ActionPrompts.other_cancel_date, "Дата отмены"),
    (ActionPrompts.coke_start_date, "В какой день начала?"),
    (ActionPrompts.coke_finish_date, "Когда закончила Кок?"),
    (ActionPrompts.coke_extend_text, "Укажите причину продления Кок"),
    (ActionPrompts.coke_stop_text, "перестала пить Кок"),
    (ActionPrompts.period_waiting_date, "Когда должны прийти месячные?"),
    (ActionPrompts.period_started_date, "Когда начались месячные?"),
    (ActionPrompts.analyses_appointment_date, "В какой день придёт на анализы?"),
    (ActionPrompts.analyses_submit_date, "Когда сдала анализы?"),
    (ActionPrompts.analyses_cancel_text, "почему не пришла"),
    (ActionPrompts.analyses_cancel_date, "Не пришла в какой день?"),
    (ActionPrompts.doctor_1st_date, "Когда ждёшь ответ врача?"),
    (ActionPrompts.verdict_ok_date, "Когда врач одобрил?"),
    (ActionPrompts.treatment_describe_text, "Опишите лечение"),
    (ActionPrompts.treatment_supplement_text, "к текущему лечению"),
    (ActionPrompts.treatment_end_date, "До какой даты лечение?"),
    (ActionPrompts.verdict_rejected_text, "Укажите причину отказа"),
    (ActionPrompts.doctor_2nd_date, "Когда ждёшь ответ 2-го врача?"),
    (ActionPrompts.treatment_done_date, "Когда закончила лечение?"),
    (ActionPrompts.treatment_prolong_text, "что изменилось в лечении"),
    (ActionPrompts.treatment_cancel_text, "Почему не лечилась?"),
    (ActionPrompts.treatment_cancel_date, "Когда бросила лечение?"),
    (ActionPrompts.dif_entry_date, "Когда укол ДИФ?"),
    (ActionPrompts.dif_skip_text, "не укололи ДИФ"),
    (ActionPrompts.flight_entry_date, "Когда вылет?"),
    (ActionPrompts.not_flown_text, "почему не улетела"),
    (ActionPrompts.return_custom_text, "возврата в обзвон"),
    (ActionPrompts.archive_custom_text, "Укажите причину архива"),
    (ActionPrompts.doctor_1st_reschedule_text, "Укажите причину переноса врача"),
    (ActionPrompts.doctor_1st_reschedule_date, "На какую дату перенести?"),
    (ActionPrompts.doctor_2nd_reschedule_text, "причину переноса 2-го врача"),
    (ActionPrompts.doctor_2nd_reschedule_date, "На какую дату перенести?"),
]


@pytest.mark.parametrize(("method", "expected"), _RU_CASES)
def test_ru_wording(method: Callable[[], str], expected: str) -> None:
    text = method()
    assert expected in text
    assert text.startswith("<b>«") and text.endswith("»</b>")


# --- UZ branch: a representative method per category ------------------------

_UZ_METHODS = [
    ActionPrompts.other_describe_text,
    ActionPrompts.coke_stop_text,
    ActionPrompts.analyses_cancel_date,
    ActionPrompts.treatment_supplement_text,
    ActionPrompts.dif_skip_text,
    ActionPrompts.return_custom_text,
    ActionPrompts.doctor_1st_reschedule_text,
    ActionPrompts.doctor_2nd_reschedule_text,
    ActionPrompts.doctor_1st_reschedule_date,
]


@pytest.mark.parametrize("method", _UZ_METHODS)
def test_uz_branch_differs_and_is_bold(method: Callable[[], str]) -> None:
    ru = method()
    _lang_var.set("uz")
    uz = method()
    assert uz != ru
    assert uz.startswith("<b>«") and uz.endswith("»</b>")
    # No stray Russian Cyrillic outside intended code-literal labels — the UZ
    # branch must not leak the RU string.
    assert "Укажите" not in uz and "Когда" not in uz
