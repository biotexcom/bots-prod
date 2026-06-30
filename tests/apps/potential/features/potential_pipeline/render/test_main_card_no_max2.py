"""S36 — max-2 active limit removed + _is_doctor_rejected uses new model."""

from __future__ import annotations

from datetime import UTC, datetime

from apps.call_bot.models.contact import Contact
from apps.potential.features.potential_pipeline.render.main_card import (
    _action_btn_style,
    _is_doctor_rejected,
)
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.enums import CardMode, TrackBStageKind
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)

_NOW = datetime.now(UTC)


def _card(**kw: object) -> PotentialCardData:
    defaults = {
        "contact": Contact(id=1, created_at=_NOW, updated_at=_NOW),
        "phones": [],
        "events": [],
        "period": PeriodState(),
        "coke": CokeState(),
        "track_c": OtherTrackState(),
        "final": None,
        "mode": CardMode.NORMAL,
    }
    defaults.update(kw)
    return PotentialCardData(**defaults)  # type: ignore[arg-type]


def test_third_action_allowed_primary() -> None:
    """S36: active_count >= 2 no longer returns danger."""
    card = _card(
        period=PeriodState(kind=PeriodKind.WAITING),
        coke=CokeState(kind=CokeKind.ACTIVE),
    )
    style = _action_btn_style(card, is_active=False)
    assert style == "primary"


def test_is_doctor_rejected_uses_new_model() -> None:
    """S36: _is_doctor_rejected checks card.doctor_1st, not card.track_b."""
    card = _card(
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_NEGATIVE, verdict="rejected"
        ),
    )
    assert _is_doctor_rejected(card) is True


def test_is_doctor_rejected_false_for_empty() -> None:
    card = _card()
    assert _is_doctor_rejected(card) is False


def test_is_doctor_rejected_false_for_closed_success() -> None:
    card = _card(
        doctor_1st=Doctor1stState(kind=TrackBStageKind.CLOSED_SUCCESS, verdict="ok"),
    )
    assert _is_doctor_rejected(card) is False
