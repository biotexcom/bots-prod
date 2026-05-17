"""DL-S14-8: worst-case main-card text must stay under 4096 characters.

Telegram enforces a 4096-char limit for message text (HTML tags counted).
This test builds the most expensive plausible card and asserts the render
stays within budget.
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from call_bot.models.contact_phone import ContactPhone
from call_bot.models.enums import BloodType, City
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.period_enums import PeriodKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)

_MAX_TELEGRAM_TEXT = 4096


@pytest.fixture(params=["ru", "uz"])
def lang(request: pytest.FixtureRequest) -> Generator[str]:
    token = _lang_var.set(request.param)
    yield request.param
    _lang_var.reset(token)


def _worst_case_card() -> PotentialCardData:
    """Build a card with all fields at maximum plausible length."""
    return PotentialCardData(
        contact=Contact(
            id=1,
            name="Абдурахмангаджи Мирзоахмедова",
            city=City.KARAKALPAKSTAN,
            age=45,
            height=180,
            weight=95,
            children_count=5,
            cesarean_count=3,
            blood_type=BloodType.UNKNOWN,
            created_at=datetime(2026, 1, 1),
            updated_at=datetime(2026, 5, 1),
        ),
        phones=[
            ContactPhone(
                id=i,
                contact_id=1,
                phone=f"+99890123456{i}",
                is_primary=(i == 1),
                has_telegram=(i == 1),
                telegram_username="very_long_username_example",
                created_at=datetime(2026, 1, 1),
            )
            for i in range(1, 6)
        ],
        events=[],
        period=PeriodState(
            kind=PeriodKind.CANCELLED,
            closed_at=date(2026, 4, 28),
            closed_reason_code="period_cancelled",
            closed_reason_ru="Отменила период",
            closed_reason_uz="Davrni bekor qildi",
            full_ru="А" * 500,
            full_uz="A" * 500,
        ),
        coke=CokeState(),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 4, 25),
            closed_reason_code="not_treated",
            closed_reason_ru="Не лечилась",
            closed_reason_uz="Davolanmadi",
            substage="treatment",
            full_ru="Б" * 500,
            full_uz="B" * 500,
        ),
        track_c=OtherTrackState(
            kind=TrackStateKind.CLOSED_NEGATIVE,
            closed_at=date(2026, 4, 20),
            closed_reason_code="other_cancelled",
            closed_reason_ru="Отменила другое",
            closed_reason_uz="Boshqani bekor qildi",
            full_ru="В" * 500,
            full_uz="V" * 500,
        ),
        final=None,
        mode=CardMode.NORMAL,
    )


def test_worst_case_main_card_text_under_4096(lang: str) -> None:
    card = _worst_case_card()
    text = build_main_card_text(card)
    assert len(text) < _MAX_TELEGRAM_TEXT, (
        f"Main card text ({lang}) is {len(text)} chars, exceeds {_MAX_TELEGRAM_TEXT}"
    )
