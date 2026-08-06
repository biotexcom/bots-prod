"""Doctor board render layer — pure functions + hard-RU discipline (ф4 T7)."""

from __future__ import annotations

import subprocess
from datetime import date
from pathlib import Path
from typing import Literal

from apps.doctor.features.board.callbacks import DoctorCardAction, DoctorCardCb
from apps.doctor.features.board.render import (
    board_caption,
    card_keyboard,
    checklist_blocks,
    checklist_entries,
    doctor_status_line,
    force_ru,
    program_emoji,
    question_caption,
    short_name,
    topic_title,
)
from apps.doctor.features.board.templates import DoctorBoardTemplates
from libs.core.i18n import _lang_var
from libs.doctor_link import DoctorVerdictKind
from libs.lab_link import CollectedFile, CollectedSet, CollectedSlot


def _slot(
    slot_id: str,
    label: str,
    *,
    files: int = 1,
    kind: Literal["analysis", "ultrasound"] = "analysis",
    is_document: bool = False,
) -> CollectedSlot:
    return CollectedSlot(
        slot_id=slot_id,
        label_ru=label,
        kind=kind,
        is_document=is_document,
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


def _set(*slots: CollectedSlot) -> CollectedSet:
    return CollectedSet(
        send_id=1,
        program="surrogate",
        passport_file_id="p",
        passport_name=None,
        slots=slots,
    )


def _all_three_kinds() -> CollectedSet:
    return _set(
        _slot("cbc_esr", "Общий анализ крови + СОЭ"),
        _slot("us_pelvis", "УЗИ малого таза", kind="ultrasound"),
        _slot("uzi_video", "Видео УЗИ", kind="ultrasound"),
        _slot("anketa", "Анкета", is_document=True),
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


def test_board_caption_escapes_the_free_name_field() -> None:
    caption = board_caption(
        program="surrogate",
        girl_name="A<b>B",
        passport_name=None,
        dispatch_date=date(2026, 7, 10),
        status=DoctorBoardTemplates.status_waiting(),
    )
    assert "&lt;b&gt;" in caption  # her literal <b> is escaped
    assert caption.count("<b>") == 1  # the ONE header tag, nothing injected


def test_board_caption_uses_the_bold_header_geometry() -> None:
    # F2-60 §1: `🤰 **Фамилия И.О.** 22 июля`, then the status on its own block.
    cap = board_caption(
        program="surrogate",
        girl_name="Каримова Камила Руслановна",
        passport_name=None,
        dispatch_date=date(2026, 7, 22),
        status="🔵 Ждёт заключения",
    )
    assert cap.startswith("<b>🤰 Каримова К.Р. 22 июля</b>")
    assert "\n\n🔵 Ждёт заключения" in cap


def test_board_caption_prefers_the_passport_name() -> None:
    cap = board_caption(
        program="donor",
        girl_name="из анкеты",
        passport_name="Rahmonova Oygul Anvarovna",
        dispatch_date=date(2026, 7, 22),
        status="🟢 Подходит",
    )
    assert cap.startswith("<b>👶 Rahmonova O.A. 22 июля</b>")


def test_board_caption_puts_a_blank_line_before_each_block() -> None:
    cap = board_caption(
        program="surrogate",
        girl_name="X",
        passport_name=None,
        dispatch_date=date(2026, 7, 22),
        status="🟢 Подходит",
        blocks=("✅ Кровь", "✅ УЗИ"),
    )
    assert cap.endswith("🟢 Подходит\n\n✅ Кровь\n\n✅ УЗИ")


def test_status_line_is_exhaustive_over_the_verdict_kinds() -> None:
    assert doctor_status_line(None, has_treatment=False) == "🔵 Ждёт заключения"
    assert doctor_status_line(DoctorVerdictKind.APPROVED, has_treatment=False) == (
        "🟢 Подходит"
    )
    assert doctor_status_line(DoctorVerdictKind.APPROVED, has_treatment=True) == (
        "🟢 Подходит 💊 назначено лечение"
    )
    assert doctor_status_line(DoctorVerdictKind.CURE_FIRST, has_treatment=True) == (
        "💊 Сначала лечение"
    )
    assert doctor_status_line(DoctorVerdictKind.REJECTED, has_treatment=False) == (
        "🔴 Не подходит"
    )


def test_status_line_carries_no_date() -> None:
    # F2-60 §1: the date lives in the header alone.
    for kind in (None, *DoctorVerdictKind):
        line = doctor_status_line(kind, has_treatment=False)
        assert not any(ch.isdigit() for ch in line)


def test_question_caption_keeps_its_one_line_shape() -> None:
    # clarify #13: the question card is NOT the F2-60 layout — one line, no
    # bold header, no status block.
    cap = question_caption(
        program="surrogate", girl_name="Каримова Камила", ask_date=date(2026, 7, 9)
    )
    assert cap == "🤰 Каримова К. · 9 июля"


def test_every_human_facing_doctor_name_render_is_surname_plus_initials() -> None:
    """F2-57: «фамилия полностью … остальное инициалами — как в названии темы»,
    everywhere the girl's name reaches a group MESSAGE. The question card was
    the one caption still printing the full name while the topic title of the
    very same case shortened it."""
    full = "Каримова Камила Руслановна"
    short = "Каримова К.Р."
    assert short_name(full) == short
    assert (
        topic_title(passport_name=None, girl_name=full, manager=None) == f"🔵 {short}"
    )
    assert short in question_caption(
        program="surrogate", girl_name=full, ask_date=date(2026, 7, 9)
    )
    assert short in board_caption(
        program="surrogate",
        girl_name=full,
        passport_name=None,
        dispatch_date=date(2026, 7, 9),
        status=DoctorBoardTemplates.status_waiting(),
    )


def test_no_caps_name_render_in_doctor_or_lab() -> None:
    """The caps half of F2-57 («НЕ капсом»), as a drift-lock: the sweep found
    zero `.upper()` calls on a name today, and this is what keeps it that way."""
    hits = subprocess.run(
        [
            "grep",
            "-rn",
            r"girl_name\.upper\|passport_name\.upper\|name\.upper()",
            "apps/doctor/",
            "apps/lab/",
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=Path(__file__).resolve().parents[5],
    )
    assert hits.stdout == "", f"caps-name render found:\n{hits.stdout}"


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


def test_checklist_entries_skip_a_slot_with_no_files() -> None:
    cs = _set(_slot("cbc_esr", "Кровь"), _slot("us_pelvis", "УЗИ", files=0))
    assert [e.label_ru for e in checklist_entries(cs)] == ["Кровь"]


def test_checklist_blocks_groups_analyses_uzi_and_anketa() -> None:
    blocks = checklist_blocks(checklist_entries(_all_three_kinds()))
    assert blocks[0] == "✅ Общий анализ крови + СОЭ"
    assert blocks[1] == "✅ УЗИ малого таза\n✅ Видео УЗИ"
    assert blocks[2] == "✅ Анкета"


def test_checklist_blocks_omits_an_empty_block() -> None:
    entries = checklist_entries(_set(_slot("cbc_esr", "ОАК")))
    assert checklist_blocks(entries) == ("✅ ОАК",)


def test_doctor_and_lab_checklists_agree_on_order() -> None:
    """Two surfaces, two input types, ONE rule (F2-60 §3): analyses, УЗИ,
    анкета. `apps/doctor` may never IMPORT `apps/lab` in production code
    (architecture.md) — so the rule is mirrored, and this lock is what keeps the
    two mirrors from drifting. A test may import both apps.

    queue №10 changed the lab's SHAPE, not its rule: its three blank-line
    separated blocks became three collapsed rich groups, so the lock now reads
    `checklist_groups`. The doctor card is still an HTML caption and its half is
    untouched."""
    from apps.lab.features.board import intake_render
    from apps.lab.models.enums import LabProgram
    from apps.lab.models.snapshot import LabSnapshot, Slot

    doctor = checklist_blocks(checklist_entries(_all_three_kinds()))
    lab = intake_render.checklist_groups(
        LabSnapshot(
            program=LabProgram.SURROGATE,
            passport_name=None,
            slots=[
                Slot(panel_item=pid, filled=True)
                for pid in ("cbc_esr", "us_pelvis", "uzi_video", "anketa")
            ],
        )
    )
    assert len(doctor) == len(lab) == 3
    assert "Анкета" in doctor[2]
    # The group ROWS, not its title: a title is bilingual and this test runs in
    # RU, while the panel-item display is the hard-UZ name the operator reads.
    assert "Anketa" in [name for name, _filled in lab[2][1]]


def test_force_ru_overrides_uz_context() -> None:
    # Grill-1: dispatch runs in the lab operator's uz context — force_ru wins.
    _lang_var.set("uz")
    force_ru()
    assert DoctorBoardTemplates.list_show() == "📋 Список"
    _lang_var.set("ru")
