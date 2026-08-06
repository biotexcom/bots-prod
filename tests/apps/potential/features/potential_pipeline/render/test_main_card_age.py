"""№4 (queue §4): the anketa-age warning LINE is gone from the card, while the
`soft_age_warning` FLAG stays alive for everyone else who reads it.

The owner rejected the line on 2026-08-04: an anketa-only girl over 40 renders
like any other girl. What did NOT change — the passport tier (`full_stop` →
AGE_STOP keyboard + toast), the advisor's block line, and the producer tool's
refusal — all three still derive from the same flag.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Generator
from datetime import date, datetime

import pytest

from apps.potential.features.potential_pipeline.callbacks import CardAction, PotCard
from apps.potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
    build_main_card_text,
)
from apps.potential.mcp_producer_tools import _age_blocked
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import CardMode, TrackStateKind
from apps.potential.models.track_state import CokeState, OtherTrackState, PeriodState
from apps.potential.services.advisor_context import _blocks_part
from apps.potential.services.program_age_block import (
    ProgramAgeBlock,
    compute_program_age_block,
)
from libs.core.i18n import _lang_var
from libs.models.contact import Contact

_TODAY = date(2026, 7, 8)


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _card(*, mode: CardMode = CardMode.NORMAL) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=1,
            name="Маша",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=mode,
    )


def _blk(*, dob: date | None = None, anketa_age: int | None = None) -> ProgramAgeBlock:
    return compute_program_age_block(
        dob=dob,
        anketa_age=anketa_age,
        effective_program=None,
        donor_rejected=False,
        today=_TODAY,
    )


def test_anketa_only_over_40_renders_like_any_other_girl() -> None:
    warned = _blk(anketa_age=42)
    assert warned.soft_age_warning is True
    flagged = dataclasses.replace(_card(), age_block=warned)
    plain = dataclasses.replace(
        _card(), age_block=dataclasses.replace(warned, soft_age_warning=False)
    )

    text = build_main_card_text(flagged)

    assert "подтвердите возраст паспортом" not in text
    assert "⚠️" not in text
    assert text == build_main_card_text(plain)


def test_passport_age_stop_is_untouched() -> None:
    """The HARD tier survives: a passport DOB over 40 keeps `full_stop`, and the
    AGE_STOP card keeps its stop grid — only the soft LINE was deleted."""
    passport = _blk(dob=date(1980, 1, 1))
    assert passport.full_stop is True
    assert passport.soft_age_warning is False

    card = dataclasses.replace(_card(mode=CardMode.AGE_STOP), age_block=passport)
    kb = build_main_card_keyboard(card)

    blocked = PotCard(action=CardAction.PERIOD_MENU).pack()
    painted = [
        b for row in kb.inline_keyboard for b in row if b.callback_data == blocked
    ]
    assert [b.style for b in painted] == ["danger"]


def test_soft_age_warning_flag_still_reaches_the_advisor_and_the_producer_state() -> (
    None
):
    """The flag has three non-UI readers (design §2.2 (5)) — the line's deletion
    must not touch any of them."""
    warned = _blk(anketa_age=42)
    card = dataclasses.replace(_card(), age_block=warned)

    advisor = _blocks_part(card)
    assert advisor is not None
    assert "anketa age 42 unconfirmed" in advisor

    refusal = _age_blocked(None, 42)
    assert refusal is not None
    assert "42" in refusal
