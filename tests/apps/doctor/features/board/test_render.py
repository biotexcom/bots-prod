"""Doctor board render layer — pure functions + hard-RU discipline (ф4 T7)."""

from __future__ import annotations

from datetime import date

from apps.doctor.features.board.callbacks import DoctorCardAction, DoctorCardCb
from apps.doctor.features.board.render import (
    board_caption,
    card_keyboard,
    checklist_block,
    force_ru,
    program_emoji,
    short_name,
    topic_title,
)
from apps.doctor.features.board.templates import DoctorBoardTemplates
from libs.core.i18n import _lang_var
from libs.lab_link import CollectedFile, CollectedSet, CollectedSlot


def _slot(slot_id: str, label: str, *, files: int = 1) -> CollectedSlot:
    return CollectedSlot(
        slot_id=slot_id,
        label_ru=label,
        kind="analysis",
        is_document=False,
        form_date=None,
        conclusion=None,
        recommendation=None,
        has_finding=False,
        parameters=(),
        files=tuple(
            CollectedFile(
                file_id=f"{slot_id}-{i}",
                file_kind="document",
                size_bytes=None,
                gs_uri=None,
            )
            for i in range(files)
        ),
    )


def test_program_emoji_crown_for_surrogate_donor() -> None:
    assert program_emoji("surrogate") == "🤰"
    assert program_emoji("surrogate_donor") == "👑"
    assert program_emoji("donor") == "👶"


def test_short_name_surname_plus_initials() -> None:
    assert short_name("Rahmonova Oygul Anvarovna") == "Rahmonova O.A."
    assert short_name("Solo") == "Solo"


def test_topic_title_composes_blue_glyph_and_manager() -> None:
    title = topic_title(
        passport_name="Rahmonova Oygul Anvarovna",
        girl_name="fallback",
        manager="Alisa",
    )
    assert title == "🔵 Rahmonova O.A. (Alisa)"


def test_topic_title_falls_back_to_girl_name_and_clamps() -> None:
    long_name = "X" * 300
    title = topic_title(passport_name=None, girl_name=long_name, manager=None)
    assert title.startswith("🔵 ")
    assert len(title) <= 128


def test_board_caption_escapes_free_field() -> None:
    caption = board_caption(
        program="surrogate", girl_name="A<b>B", dispatch_date=date(2026, 7, 10)
    )
    assert "<b>" not in caption.replace("A", "")  # the girl's literal <b> is escaped
    assert "&lt;b&gt;" in caption
    assert caption.startswith("🤰 ")


def test_card_keyboard_board_has_topic_button() -> None:
    kb = card_keyboard(case_id=5, place="board", jump_url=None, expanded=False)
    flat = [b for row in kb.inline_keyboard for b in row]
    assert any(b.text == DoctorBoardTemplates.topic_btn() for b in flat)
    # the topic button with no URL is a TOPIC callback
    topic = next(b for b in flat if b.text == DoctorBoardTemplates.topic_btn())
    assert topic.url is None
    assert topic.callback_data is not None
    assert DoctorCardCb.unpack(topic.callback_data).act is DoctorCardAction.TOPIC


def test_card_keyboard_topic_place_has_no_topic_button() -> None:
    kb = card_keyboard(case_id=5, place="topic", jump_url=None, expanded=False)
    flat = [b for row in kb.inline_keyboard for b in row]
    assert all(b.text != DoctorBoardTemplates.topic_btn() for b in flat)


def test_card_keyboard_board_topic_button_is_url_when_live() -> None:
    kb = card_keyboard(
        case_id=5, place="board", jump_url="https://t.me/c/1/2", expanded=False
    )
    flat = [b for row in kb.inline_keyboard for b in row]
    topic = next(b for b in flat if b.text == DoctorBoardTemplates.topic_btn())
    assert topic.url == "https://t.me/c/1/2"


def test_checklist_block_one_line_per_slot_with_files() -> None:
    cs = CollectedSet(
        send_id=1,
        program="surrogate",
        passport_file_id="p",
        passport_name=None,
        slots=(_slot("blood", "Кровь"), _slot("uzi", "УЗИ")),
    )
    block = checklist_block(cs)
    assert "✅ Кровь" in block
    assert "✅ УЗИ" in block


def test_force_ru_overrides_uz_context() -> None:
    # Grill-1: dispatch runs in the lab operator's uz context — force_ru wins.
    _lang_var.set("uz")
    force_ru()
    assert DoctorBoardTemplates.list_show() == "📋 Список"
    _lang_var.set("ru")
