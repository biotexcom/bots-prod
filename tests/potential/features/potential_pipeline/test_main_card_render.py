"""render_main_card -- text + 8-button keyboard; modes 2-5 -> banner."""

from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
    build_main_card_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, FinalStatus, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.finality import FinalState


@pytest.fixture(autouse=True)
def _lang():
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _mk_card(
    mode: CardMode,
    *,
    final: FinalState | None = None,
) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=1,
            name="Маша",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=final,
        mode=mode,
    )


def test_normal_mode_shows_track_empty_lines() -> None:
    text = build_main_card_text(_mk_card(CardMode.NORMAL))
    assert "Цикл/Коки — не назначено" in text
    assert "Анализы — не назначено" in text


def test_in_program_mode_shows_banner() -> None:
    final = FinalState(status=FinalStatus.JOINED, at=date(2026, 4, 21))
    text = build_main_card_text(_mk_card(CardMode.IN_PROGRAM, final=final))
    assert "В программе" in text


def test_rejected_mode_shows_banner_with_reason() -> None:
    final = FinalState(
        status=FinalStatus.ARCHIVED,
        at=date(2026, 4, 21),
        reason="бесплодие",
    )
    text = build_main_card_text(_mk_card(CardMode.REJECTED, final=final))
    assert "Не подходит" in text
    assert "бесплодие" in text


def test_not_joined_mode_shows_banner() -> None:
    final = FinalState(
        status=FinalStatus.ARCHIVED,
        at=date(2026, 4, 21),
        reason="custom",
    )
    text = build_main_card_text(_mk_card(CardMode.NOT_JOINED, final=final))
    assert "Не попала" in text


def test_keyboard_normal_has_8_buttons_in_4_rows() -> None:
    kb = build_main_card_keyboard(
        _mk_card(CardMode.NORMAL),
        webapp_url="https://example.test",
    )
    assert len(kb.inline_keyboard) == 4
    for row in kb.inline_keyboard:
        assert len(row) == 2


def test_keyboard_normal_without_webapp_url_drops_edit_button() -> None:
    kb = build_main_card_keyboard(_mk_card(CardMode.NORMAL), webapp_url="")
    # Edit button row becomes 1-wide (history only), still 4 rows total.
    assert len(kb.inline_keyboard) == 4
    # Row with history only has 1 button now.
    history_row = kb.inline_keyboard[2]
    assert len(history_row) == 1
    assert "История" in history_row[0].text


def test_keyboard_in_program_has_edit_history_back() -> None:
    final = FinalState(status=FinalStatus.JOINED, at=date(2026, 4, 21))
    kb = build_main_card_keyboard(
        _mk_card(CardMode.IN_PROGRAM, final=final),
        webapp_url="https://example.test",
    )
    texts = [b.text for row in kb.inline_keyboard for b in row]
    assert any("Изменить" in t for t in texts)
    assert any("История" in t for t in texts)
    assert any("К списку" in t for t in texts)
    assert not any("Финал" in t for t in texts)


def test_keyboard_rejected_has_edit_archive_history_back() -> None:
    final = FinalState(
        status=FinalStatus.ARCHIVED,
        at=date(2026, 4, 21),
        reason="x",
    )
    kb = build_main_card_keyboard(
        _mk_card(CardMode.REJECTED, final=final),
        webapp_url="https://example.test",
    )
    texts = [b.text for row in kb.inline_keyboard for b in row]
    assert any("Изменить" in t for t in texts)
    assert any("архив" in t.lower() for t in texts)
    assert any("История" in t for t in texts)
    assert any("К списку" in t for t in texts)


def test_keyboard_not_joined_has_edit_return_history_back() -> None:
    kb = build_main_card_keyboard(
        _mk_card(CardMode.NOT_JOINED),
        webapp_url="https://example.test",
    )
    texts = [b.text for row in kb.inline_keyboard for b in row]
    assert any("Изменить" in t for t in texts)
    assert any("обзвон" in t.lower() for t in texts)
    assert any("История" in t for t in texts)
    assert any("К списку" in t for t in texts)
