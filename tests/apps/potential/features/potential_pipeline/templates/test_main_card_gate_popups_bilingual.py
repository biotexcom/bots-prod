"""ф6 T5 — gate cause toasts: verbatim RU (§4.16-D) + UZ branch + selector."""

from __future__ import annotations

from collections.abc import Generator

import pytest

from apps.potential.common.constants import POPUP_MAX_LEN
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
    popup_for_cause,
)
from libs.core.i18n import _lang_var


@pytest.fixture
def _uz() -> Generator[None]:
    token = _lang_var.set("uz")
    yield
    _lang_var.reset(token)


def test_dif_surrogate_donor_verbatim() -> None:
    assert (
        MainCardTemplates.popup_dif_blocked_surrogate_donor()
        == "⚠️ При «сурмама и донор» ДИФ не назначаем — его сделают позже в клинике"
    )


def test_doctor_rejected_verbatim() -> None:
    assert (
        MainCardTemplates.popup_doctor_rejected()
        == "🔴 Врач отказал — девушку можно только в архив"
    )


def test_cure_first_dif_verbatim() -> None:
    assert (
        MainCardTemplates.popup_dif_cure_first()
        == "⚠️ Врач назначил лечение — ДИФ откроется после его «подходит»"
    )


def test_cure_first_flight_verbatim() -> None:
    assert (
        MainCardTemplates.popup_flight_cure_first()
        == "⚠️ Врач назначил лечение — вылет откроется после его «подходит»"
    )


def test_flight_doctor2_pending_verbatim() -> None:
    assert (
        MainCardTemplates.popup_flight_doctor2_pending()
        == "⚠️ Вылет откроется после заключения 2-го врача"
    )


def test_flight_doctor2_rejected_verbatim() -> None:
    # f7 T14 bug #3 (owner Q5 verbatim).
    assert (
        MainCardTemplates.popup_flight_doctor2_rejected()
        == "🔴 2-й врач отказал — вылет закрыт"
    )


def test_flight_both_doctors_verbatim() -> None:
    assert (
        MainCardTemplates.popup_flight_both_doctors()
        == "⚠️ Вылет откроется, когда решат оба врача"
    )


def test_verdict_pending_dif_verbatim() -> None:
    assert (
        MainCardTemplates.popup_dif_verdict_pending()
        == "⚠️ Ждём заключение врача — ДИФ пока закрыт"
    )


def test_verdict_pending_flight_verbatim() -> None:
    assert (
        MainCardTemplates.popup_flight_verdict_pending()
        == "⚠️ Ждём заключение врача — вылет пока закрыт"
    )


@pytest.mark.parametrize(
    ("cause", "gate", "expected"),
    [
        ("rejected_stop", "dif", MainCardTemplates.popup_doctor_rejected()),
        ("donor_program", "dif", MainCardTemplates.popup_dif_blocked_donor()),
        (
            "surrogate_donor_program",
            "dif",
            MainCardTemplates.popup_dif_blocked_surrogate_donor(),
        ),
        ("cure_first", "dif", MainCardTemplates.popup_dif_cure_first()),
        ("cure_first", "flight", MainCardTemplates.popup_flight_cure_first()),
        ("verdict_pending", "dif", MainCardTemplates.popup_dif_verdict_pending()),
        ("verdict_pending", "flight", MainCardTemplates.popup_flight_verdict_pending()),
        ("doctor2_pending", "flight", MainCardTemplates.popup_flight_doctor2_pending()),
        (
            "doctor2_rejected",
            "flight",
            MainCardTemplates.popup_flight_doctor2_rejected(),
        ),
        ("both_doctors", "flight", MainCardTemplates.popup_flight_both_doctors()),
    ],
)
def test_popup_for_cause_maps(cause: str, gate: str, expected: str) -> None:
    assert popup_for_cause(cause, gate=gate) == expected  # type: ignore[arg-type]


def test_door_popups_uz_branch(_uz: None) -> None:
    """fix-5 F2-65: the door toast owes a UZ branch like every other string
    (templates.md §11). The doctor's own words are NOT translated — they are his
    text, substituted verbatim into the UZ frame."""
    assert MainCardTemplates.popup_door_doctor_refused("Гидросальпинкс") == (
        "⚠️ Shifokor rad etdi: Гидросальпинкс"
    )


def test_door_doctor_refused_clips_to_the_transport_limit() -> None:
    """The words are the payload, the 200-char cap is the transport
    (`answerCallbackQuery.text`) — a long motivation must not make the toast fail."""
    assert len(MainCardTemplates.popup_door_doctor_refused("я" * 500)) == POPUP_MAX_LEN


def test_uz_branch_differs_for_new_popups(_uz: None) -> None:
    # UZ mirror is a faithful translation — non-empty and NOT the RU text.
    assert MainCardTemplates.popup_dif_cure_first()
    assert "лечение" not in MainCardTemplates.popup_flight_both_doctors()
    assert (
        MainCardTemplates.popup_flight_doctor2_rejected()
        == "🔴 2-shifokor rad etdi — uchish yopiq"
    )
