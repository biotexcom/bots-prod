"""Change 16 item 6 — the rejection accordion opens with its BOLD label.

Every SUCCESS outcome composes through `verdict_opener` + `compose_accordion_body`
and so opens with «Подходит» / «Сначала лечение» / …. Both CLOSED_NEGATIVE branches
bypassed that call, so `VerdictLabel.REJECTED` lived in the enum and reached no
screen — and the body opened with a 🔴 the red circle on the line already states.
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import date

import pytest

from apps.potential.features.potential_pipeline.render.track_b_doctor_1st_line import (
    build_doctor_1st_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_doctor_2nd_line import (
    build_doctor_2nd_lines,
)
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import TrackBStageKind
from apps.potential.models.treatment_state import TreatmentState
from libs.core.i18n import _lang_var

_TODAY = date(2026, 8, 9)
_CLOSED = date(2026, 8, 9)


@pytest.fixture(autouse=True)
def _ru() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def test_doctor_1st_rejection_opens_with_the_bold_label() -> None:
    state = Doctor1stState(
        kind=TrackBStageKind.CLOSED_NEGATIVE,
        closed_at=_CLOSED,
        verdict="rejected",
        full_ru="Диабет у матери и её показатели — риск слишком высокий.",
    )
    (line,) = build_doctor_1st_lines(state, TreatmentState(), today=_TODAY)
    assert line.text.startswith("🔴 🥼")
    assert line.full_ru.startswith("**Не подходит**\n\n")
    assert "Диабет у матери" in line.full_ru
    # The line already carries the red circle — the body must not repeat it.
    assert "🔴" not in line.full_ru


def test_doctor_2nd_rejection_opens_with_the_bold_label() -> None:
    state = Doctor2ndState(
        kind=TrackBStageKind.CLOSED_NEGATIVE,
        closed_at=_CLOSED,
        verdict="rejected",
        donor_full_ru="Овариальный резерв низкий, донором быть не может.",
    )
    (line,) = build_doctor_2nd_lines(state, today=_TODAY)
    assert line.text.startswith("🔴 🥼🥼")
    assert line.full_ru.startswith("**Не подходит**\n\n")
    assert "Овариальный резерв" in line.full_ru
    assert "🔴" not in line.full_ru


def test_a_rejection_without_words_is_the_label_alone() -> None:
    """An empty motivation is valid for the brain — the label then stands alone
    rather than leaving the manager an empty accordion."""
    state = Doctor1stState(
        kind=TrackBStageKind.CLOSED_NEGATIVE,
        closed_at=_CLOSED,
        verdict="rejected",
        full_ru="",
    )
    (line,) = build_doctor_1st_lines(state, TreatmentState(), today=_TODAY)
    assert line.full_ru == "**Не подходит**"


def test_the_uzbek_branch_speaks_uzbek() -> None:
    state = Doctor1stState(
        kind=TrackBStageKind.CLOSED_NEGATIVE,
        closed_at=_CLOSED,
        verdict="rejected",
        full_uz="Onasida qandli diabet bor.",
    )
    token = _lang_var.set("uz")
    try:
        (line,) = build_doctor_1st_lines(state, TreatmentState(), today=_TODAY)
        assert line.full_uz.startswith("**Mos emas**\n\n")
        assert "qandli diabet" in line.full_uz
    finally:
        _lang_var.reset(token)
