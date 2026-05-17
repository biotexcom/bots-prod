"""S14 Phase 7 Task 7.2 — `build_main_card_text` uses `build_main_card_header`.

The legacy `format_card_header` produced a 2-block layout
(`👩 Name, age лет` / `🏙 city ...`). The new universal header builder
produces the bold-name 7-line block from Phase 2 — flat lines, BMI on
its own line, phones inline, optional program line at the bottom.

This test locks the migration: the rendered main card MUST contain the
new bold-name marker `<b>👩 Маша</b>` AND MUST NOT contain the legacy
`👩 Маша, 28 лет` joined form. Track-line and `<blockquote>` bodies are
out of scope for this test (covered separately in `test_main_card_*`).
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
    OtherTrackState,
    CokeState,
    PeriodState,
    CokeState,
    PeriodState,
    PeriodTrackState,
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
        period=PeriodState(), coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )


def test_main_card_starts_with_universal_bold_name_header() -> None:
    """Rule 14 — first line is `<b>👩 {name}</b>` (bold)."""
    card = _mk_minimal_card()
    text = build_main_card_text(card)
    first_line = text.split("\n", 1)[0]
    assert first_line == "<b>👩 Маша</b>", (
        f"Main card must start with bold-name header per Rule 14; got {first_line!r}"
    )


def test_main_card_omits_legacy_two_line_header_form() -> None:
    """Legacy `👩 {name}, {age} лет` joined form must NOT appear."""
    card = _mk_minimal_card()
    text = build_main_card_text(card)
    assert "👩 Маша, 28 лет" not in text, (
        "Legacy 2-line header form leaked through — universal builder "
        "must split name and age across separate lines."
    )


def test_main_card_age_on_second_line() -> None:
    """Universal header puts `{age} лет` on line 2 (with optional city)."""
    card = _mk_minimal_card()
    text = build_main_card_text(card)
    lines = text.split("\n")
    assert len(lines) >= 2, "Header must produce at least 2 lines"
    assert "28 лет" in lines[1], (
        f"Age belongs on the second header line per Rule 14; got {lines[1]!r}"
    )
