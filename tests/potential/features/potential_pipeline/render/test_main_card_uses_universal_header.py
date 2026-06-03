"""`build_main_card_text` uses the unified `format_anketa_block` header (Bug 9).

The main card header is the shared обзвон-style anketa block: it starts with
the «📋 Анкета» title, phones on top, then label-per-line fields (name, city,
age, …). This test locks that layout: the rendered main card MUST start with
the «📋 Анкета» title and MUST NOT contain the legacy `👩 Маша, 28 лет` joined
form. Track-line and `<blockquote>` bodies are out of scope (covered in
`test_main_card_*`).
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _mk_minimal_card(*, name: str = "Маша", age: int = 28) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=1,
            name=name,
            age=age,
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


def test_main_card_starts_with_anketa_title() -> None:
    """Bug 9 — first line is the «📋 Анкета» title of the unified block."""
    card = _mk_minimal_card()
    text = build_main_card_text(card)
    first_line = text.split("\n", 1)[0]
    assert first_line == "📋 Анкета", (
        f"Main card must start with the unified anketa title; got {first_line!r}"
    )
    assert "👤 Маша" in text


def test_main_card_omits_legacy_two_line_header_form() -> None:
    """Legacy `👩 {name}, {age} лет` joined form must NOT appear."""
    card = _mk_minimal_card()
    text = build_main_card_text(card)
    assert "👩 Маша, 28 лет" not in text, (
        "Legacy 2-line header form leaked through — universal builder "
        "must split name and age across separate lines."
    )


def test_main_card_shows_age_label_line() -> None:
    """Unified block shows age as its own labelled line «🎂 Возраст: {age}»."""
    card = _mk_minimal_card()
    text = build_main_card_text(card)
    assert "🎂 Возраст: 28" in text, (
        f"Age belongs on its own labelled line in the unified block; got {text!r}"
    )
