"""Sub-other render: header text, keyboard structure, bilingual (S14: hints removed)."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import (
    TrackCSub,
    TrackCSubAction,
)
from potential.features.potential_pipeline.render.sub_other import (
    build_sub_other_keyboard,
    build_sub_other_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)


def _state(
    *,
    description_ru: str = "Кредит закрыть",
    description_uz: str = "Kredit yopish",
    end_date: date,
    extension_count: int = 0,
    full_ru: str = "",
    full_uz: str = "",
) -> OtherTrackState:
    return OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        description_ru=description_ru,
        description_uz=description_uz,
        end_date=end_date,
        extension_count=extension_count,
        other_event_id=99,
        full_ru=full_ru,
        full_uz=full_uz,
    )


def _card(track_c: OtherTrackState) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=99,
            name="Маша",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[],
        events=[],
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=track_c,
        final=None,
        mode=CardMode.NORMAL,
    )


@pytest.fixture(autouse=True)
def _reset_lang() -> None:
    _lang_var.set("ru")


def test_header_includes_description_and_dd_mm_yyyy() -> None:
    now = date(2026, 4, 20)
    state = _state(end_date=date(2026, 4, 30))
    text = build_sub_other_text(card=_card(state), state=state, now=now)
    assert "Кредит закрыть" in text
    assert "30.04.2026" in text


def test_sub_other_renders_expandable_when_full_text_present() -> None:
    """S13 §4.1 — sub-other appends `<blockquote expandable>{full_*}</blockquote>`."""
    state = _state(
        end_date=date(2026, 4, 30),
        full_ru="Закрыть автокредит до 30 апреля.",
        full_uz="30-aprelgacha avtokreditni yopish.",
    )
    text = build_sub_other_text(card=_card(state), state=state, now=date(2026, 4, 20))
    assert (
        "<blockquote expandable>Закрыть автокредит до 30 апреля.</blockquote>" in text
    )


def test_sub_other_escapes_html_metachars_in_description() -> None:
    """S13 review-pr C1: description html.escape on parse_mode=HTML."""
    state = OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        description_ru="<script>alert(1)</script> & co",
        description_uz="x",
        end_date=date(2026, 4, 30),
        other_event_id=99,
    )
    text = build_sub_other_text(card=_card(state), state=state, now=date(2026, 4, 20))
    assert "<script>" not in text
    assert "&lt;script&gt;" in text
    assert "&amp;" in text


def test_sub_other_omits_expandable_when_full_text_empty() -> None:
    """No `<blockquote expandable>` when state.full_* are empty."""
    state = _state(end_date=date(2026, 4, 30))
    text = build_sub_other_text(card=_card(state), state=state, now=date(2026, 4, 20))
    assert "<blockquote expandable>" not in text


def test_extension_count_appends_suffix() -> None:
    now = date(2026, 4, 20)
    state = _state(
        end_date=date(2026, 5, 15),
        extension_count=1,
    )
    text = build_sub_other_text(card=_card(state), state=state, now=now)
    assert "(перенесено 1 раз)" in text


def test_uz_branch_differs_from_ru() -> None:
    now = date(2026, 4, 20)
    state = _state(end_date=date(2026, 4, 30))
    _lang_var.set("ru")
    ru_text = build_sub_other_text(card=_card(state), state=state, now=now)
    _lang_var.set("uz")
    uz_text = build_sub_other_text(card=_card(state), state=state, now=now)
    assert ru_text != uz_text
    # UZ branch picks description_uz.
    assert "Kredit yopish" in uz_text


def test_keyboard_2_1_1_layout_per_rule_6() -> None:
    """Phase S14 §7.7 Rule 6: sub_other renders 4 buttons in 2+1+1 layout.

    Row 1: [✅ Готово] [❌ Отменить]      (positive/negative pair)
    Row 2: [📅 Перенести]
    Row 3: [◀ Назад]
    """
    _lang_var.set("ru")
    cid = 12345
    kb = build_sub_other_keyboard(contact_id=cid)
    rows = kb.inline_keyboard
    assert len(rows) == 3, f"Expected 3 rows, got {len(rows)}"
    assert [b.text for b in rows[0]] == ["✅ Готово", "❌ Отменить"]
    assert [b.text for b in rows[1]] == ["📅 Перенести"]
    assert [b.text for b in rows[2]] == ["◀ Назад"]


def test_keyboard_each_button_carries_contact_id() -> None:
    cid = 12345
    kb = build_sub_other_keyboard(contact_id=cid)
    expected_actions = {
        TrackCSubAction.OTHER_DONE,
        TrackCSubAction.OTHER_CANCEL,
        TrackCSubAction.OTHER_RESCHEDULE,
        TrackCSubAction.OTHER_BACK,
    }
    seen: set[TrackCSubAction] = set()
    for row in kb.inline_keyboard:
        for btn in row:
            unpacked = TrackCSub.unpack(btn.callback_data or "")
            assert unpacked.contact_id == cid
            seen.add(unpacked.action)
    assert seen == expected_actions
