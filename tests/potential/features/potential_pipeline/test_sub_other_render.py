"""Sub-other render: header text, dynamic hints, keyboard structure, bilingual."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import (
    TrackCSub,
    TrackCSubAction,
)
from potential.features.potential_pipeline.render.sub_other import (
    build_sub_other_keyboard,
    build_sub_other_text,
)
from potential.models.enums import TrackStateKind
from potential.models.track_state import OtherTrackState


def _state(
    *,
    description_ru: str = "Кредит закрыть",
    description_uz: str = "Kredit yopish",
    end_date: date,
    extension_count: int = 0,
) -> OtherTrackState:
    return OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        description_ru=description_ru,
        description_uz=description_uz,
        end_date=end_date,
        extension_count=extension_count,
        other_event_id=99,
    )


@pytest.fixture(autouse=True)
def _reset_lang() -> None:
    _lang_var.set("ru")


def test_header_includes_description_and_dd_mm_yyyy() -> None:
    now = date(2026, 4, 20)
    state = _state(end_date=date(2026, 4, 30))
    text = build_sub_other_text(state, now=now)
    assert "Кредит закрыть" in text
    assert "30.04.2026" in text


def test_sub_other_renders_expandable_when_full_text_present() -> None:
    """S13 §4.1 — sub-other appends `<blockquote expandable>{full_*}</blockquote>`."""
    state = OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        description_ru="Кредит",
        description_uz="Kredit",
        end_date=date(2026, 4, 30),
        full_ru="Закрыть автокредит до 30 апреля.",
        full_uz="30-aprelgacha avtokreditni yopish.",
        other_event_id=99,
    )
    text = build_sub_other_text(state, now=date(2026, 4, 20))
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
    text = build_sub_other_text(state, now=date(2026, 4, 20))
    assert "<script>" not in text
    assert "&lt;script&gt;" in text
    assert "&amp;" in text


def test_sub_other_omits_expandable_when_full_text_empty() -> None:
    """No `<blockquote expandable>` when state.full_* are empty."""
    state = _state(end_date=date(2026, 4, 30))
    text = build_sub_other_text(state, now=date(2026, 4, 20))
    assert "<blockquote expandable>" not in text


def test_hint_more_than_3_days() -> None:
    # 10 days remaining
    now = date(2026, 4, 20)
    state = _state(end_date=date(2026, 4, 30))
    text = build_sub_other_text(state, now=now)
    assert "💡 Осталось 10 дней" in text


def test_hint_1_to_2_days_uses_few_plural() -> None:
    # 2 days remaining -> "дня" (few)
    now = date(2026, 4, 28)
    state = _state(end_date=date(2026, 4, 30))
    text = build_sub_other_text(state, now=now)
    assert "⏰ Осталось 2 дня" in text


def test_hint_today() -> None:
    now = date(2026, 4, 30)
    state = _state(end_date=date(2026, 4, 30))
    text = build_sub_other_text(state, now=now)
    assert "Сегодня срок" in text


def test_hint_overdue_1_to_7() -> None:
    now = date(2026, 5, 3)
    state = _state(end_date=date(2026, 4, 30))
    text = build_sub_other_text(state, now=now)
    # 3 days overdue -> "дня" (few)
    assert "⚠️ Срок прошёл 3 дня назад" in text


def test_hint_overdue_8_plus() -> None:
    now = date(2026, 5, 11)
    state = _state(end_date=date(2026, 4, 30))
    text = build_sub_other_text(state, now=now)
    assert "🔴 Срок прошёл 11 дней — определись" in text


def test_extension_count_appends_suffix() -> None:
    now = date(2026, 4, 20)
    state = _state(
        end_date=date(2026, 5, 15),
        extension_count=1,
    )
    text = build_sub_other_text(state, now=now)
    assert "(перенесено 1 раз)" in text


def test_uz_branch_differs_from_ru() -> None:
    now = date(2026, 4, 20)
    state = _state(end_date=date(2026, 4, 30))
    _lang_var.set("ru")
    ru_text = build_sub_other_text(state, now=now)
    _lang_var.set("uz")
    uz_text = build_sub_other_text(state, now=now)
    assert ru_text != uz_text
    # UZ branch picks description_uz.
    assert "Kredit yopish" in uz_text
    # UZ hint differs.
    assert "qoldi" in uz_text


def test_keyboard_has_4_rows_each_with_contact_id() -> None:
    cid = 12345
    kb = build_sub_other_keyboard(contact_id=cid)
    rows = kb.inline_keyboard
    assert len(rows) == 4

    expected_actions = [
        TrackCSubAction.OTHER_DONE,
        TrackCSubAction.OTHER_RESCHEDULE,
        TrackCSubAction.OTHER_CANCEL,
        TrackCSubAction.OTHER_BACK,
    ]
    for row, expected_action in zip(rows, expected_actions, strict=True):
        assert len(row) == 1
        btn = row[0]
        unpacked = TrackCSub.unpack(btn.callback_data or "")
        assert unpacked.action is expected_action
        assert unpacked.contact_id == cid


@pytest.mark.parametrize(
    ("days_offset", "expected_substr"),
    [
        (timedelta(days=5), "Осталось 5 дней"),  # >=3
        (timedelta(days=1), "Осталось 1 день"),  # 1-2 (one)
        (timedelta(days=0), "Сегодня срок"),
        (timedelta(days=-1), "Срок прошёл 1 день"),  # -1..-7 (one)
        (timedelta(days=-7), "Срок прошёл 7 дней"),  # -1..-7 (many)
        (timedelta(days=-8), "Срок прошёл 8 дней — определись"),  # -8+
    ],
)
def test_hint_buckets_parametrized(
    days_offset: timedelta, expected_substr: str
) -> None:
    now = date(2026, 4, 20)
    state = _state(end_date=now + days_offset)
    text = build_sub_other_text(state, now=now)
    assert expected_substr in text
