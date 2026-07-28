"""Board render — captions, keyboards (blue/green URL), program panels."""

from collections.abc import Callable
from datetime import UTC, datetime

import pytest

from apps.lab.features.board.callbacks import LabCardAction, LabCardCb
from apps.lab.features.board.intake_render import card_caption
from apps.lab.features.board.panels import panel_items
from apps.lab.features.board.render import (
    base_caption,
    card_keyboard,
    confirm_keyboard,
    jump_link,
    program_emoji,
    short_name,
    status_glyph,
    topic_title,
)
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import LabProgram, LabSendStatus
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from libs.core.i18n import _lang_var


def test_panel_counts() -> None:
    # Transcribed from docs/system/apps/potential/normalizer/program-panels.md at
    # individual-analysis granularity. LAB2 (design §2.2) splits the surrogate
    # ultrasound battery into 5 specific УЗИ sub-slots (was one grouped line),
    # so surrogate +4 (29→33) and surrogate_donor +4 (32→36); donor's 2
    # ultrasounds were already separate lines (count unchanged). F2-56 adds ONE
    # mandatory uzi_video slot to every program (+1 each: 34/36/11 → 35/37/12).
    assert len(panel_items(LabProgram.SURROGATE)) == 35
    assert len(panel_items(LabProgram.SURROGATE_DONOR)) == 37
    assert len(panel_items(LabProgram.DONOR)) == 12


def test_base_caption_states(make_lab_send: Callable[..., LabSend]) -> None:
    waiting = base_caption(make_lab_send(status="announced"))
    assert waiting.startswith("🤰")
    arrived = base_caption(make_lab_send(status="arrived"))
    assert "✅" in arrived
    no_show = base_caption(make_lab_send(status="no_show"))
    assert "❌" in no_show


def test_confirm_came_row(make_lab_send: Callable[..., LabSend]) -> None:
    send = make_lab_send(status="announced")
    kb = confirm_keyboard(send.id, "came")
    texts = [b.text for row in kb.inline_keyboard for b in row]
    assert any("Да" in t or "Ha" in t for t in texts)


def test_confirm_no_show_row_commits_via_nsh_ok(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # The no-show confirm row carries its own commit action `nsh_ok` (and the
    # cancel `cxl`), never the arrival commit `arr_ok`.
    _lang_var.set("uz")
    send = make_lab_send(status="announced")
    kb = confirm_keyboard(send.id, "no_show")
    acts = [
        LabCardCb.unpack(b.callback_data).act
        for row in kb.inline_keyboard
        for b in row
        if b.callback_data
    ]
    assert "nsh_ok" in acts and "arr_ok" not in acts


def test_announced_card_keyboard_blue_buttons_and_mavzu(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # item 6: ANNOUNCED now carries list + Mavzu (blue callback, no topic yet) +
    # came/not_came — four blue buttons.
    send = make_lab_send(program=LabProgram.DONOR, status="announced")
    kb = card_keyboard(
        send, place="board", expanded=False, collected=False, jump_url=None
    )
    flat = [b for row in kb.inline_keyboard for b in row]
    assert len(flat) == 4
    assert all(b.style == "primary" for b in flat if b.callback_data)
    assert any(b.text == BoardTemplates.topic() for b in flat)  # Mavzu present


def test_announced_card_keyboard_greens_mavzu_with_jump_url(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # item 6: once an earlier lazy trigger (F2-32) has opened the topic, the
    # ANNOUNCED card's Mavzu is a 🟢 URL.
    send = make_lab_send(status="announced")
    kb = card_keyboard(
        send,
        place="board",
        expanded=False,
        collected=False,
        jump_url="https://t.me/c/1/2",
    )
    mavzu = kb.inline_keyboard[0][1]
    assert mavzu.url == "https://t.me/c/1/2" and mavzu.style == "success"
    assert mavzu.callback_data is None


def test_list_button_label_and_action_flip_with_panel_state(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # The list button encodes its direction: hidden → 📋 Show/`lshow`,
    # shown → 📋 Hide/`lhide`. Guards the expanded ternary against a swap.
    _lang_var.set("uz")
    send = make_lab_send(status="announced")
    hidden = card_keyboard(
        send, place="board", expanded=False, collected=False, jump_url=None
    ).inline_keyboard[0][0]
    shown = card_keyboard(
        send, place="board", expanded=True, collected=False, jump_url=None
    ).inline_keyboard[0][0]
    assert hidden.callback_data is not None and shown.callback_data is not None
    assert hidden.text == BoardTemplates.list_show()
    assert shown.text == BoardTemplates.list_hide()
    assert LabCardCb.unpack(hidden.callback_data).act == "lshow"
    assert LabCardCb.unpack(shown.callback_data).act == "lhide"


def test_arrived_board_keyboard_green_url_when_topic_live(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = make_lab_send(status=LabSendStatus.ARRIVED)
    kb = card_keyboard(
        send,
        place="board",
        expanded=False,
        collected=False,
        jump_url="https://t.me/c/1/2",
    )
    mavzu = kb.inline_keyboard[0][1]
    assert mavzu.url == "https://t.me/c/1/2" and mavzu.style == "success"
    assert mavzu.callback_data is None


def test_arrived_board_keyboard_blue_callback_without_topic(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = make_lab_send(status=LabSendStatus.ARRIVED)
    kb = card_keyboard(
        send, place="board", expanded=False, collected=False, jump_url=None
    )
    mavzu = kb.inline_keyboard[0][1]
    assert mavzu.url is None and mavzu.style == "primary"
    assert mavzu.callback_data is not None
    assert LabCardCb.unpack(mavzu.callback_data).act is LabCardAction.TOPIC


def test_topic_place_has_no_mavzu_and_own_toggle_scope(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = make_lab_send(status=LabSendStatus.ARRIVED)
    kb = card_keyboard(
        send, place="topic", expanded=True, collected=False, jump_url=None
    )
    (toggle,) = kb.inline_keyboard[0]
    assert toggle.callback_data is not None
    assert LabCardCb.unpack(toggle.callback_data).act is (LabCardAction.TOPIC_LIST_HIDE)


def test_list_button_goes_green_on_collected(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = make_lab_send(status=LabSendStatus.ARRIVED)
    kb = card_keyboard(
        send, place="board", expanded=False, collected=True, jump_url=None
    )
    assert kb.inline_keyboard[0][0].style == "success"


def test_no_show_card_never_shows_the_topic_button(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # F2-40: a NO_SHOW/CANCELLED send's topic is deleted for good — a stale
    # topic_created event (append-only, never cleared) must never resurrect the
    # Mavzu button (the reproduced thread-442 bug: a press re-created an empty
    # topic after the sweep had already NULLed topic_thread_id).
    send = make_lab_send(status="no_show", board_message_id=1)
    kb = card_keyboard(
        send, place="board", expanded=False, collected=False, jump_url=None
    )
    buttons = [b.text for row in kb.inline_keyboard for b in row]
    assert not any("Mavzu" in t or "Топик" in t for t in buttons)


def test_cancelled_card_never_shows_the_topic_button(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = make_lab_send(status="cancelled", board_message_id=1)
    kb = card_keyboard(
        send, place="board", expanded=False, collected=False, jump_url=None
    )
    assert kb.inline_keyboard == []


def test_jump_link_strips_supergroup_prefix() -> None:
    assert jump_link(-1001234567890, 55) == "https://t.me/c/1234567890/55"


def test_short_name_surname_plus_initials() -> None:
    assert short_name("Rahmonova Oygul Anvarovna") == "Rahmonova O.A."
    assert short_name("Rahmonova") == "Rahmonova"  # single token as-is


def test_status_glyph_reads_status_and_completeness() -> None:
    # item 10: the topic-title glyph keys on arrival status AND slot completeness.
    assert status_glyph(LabSendStatus.ANNOUNCED, collected=False) == "⏳"
    assert status_glyph(LabSendStatus.ARRIVED, collected=False) == "🔵"
    assert status_glyph(LabSendStatus.ARRIVED, collected=True) == "🟢"
    assert status_glyph(LabSendStatus.NO_SHOW, collected=False) == "❌"
    assert status_glyph(LabSendStatus.CANCELLED, collected=False) == "❌"


@pytest.mark.parametrize(
    ("status", "collected", "glyph"),
    [
        (LabSendStatus.ANNOUNCED, False, "⏳"),
        (LabSendStatus.ARRIVED, False, "🔵"),
        (LabSendStatus.ARRIVED, True, "🟢"),
        (LabSendStatus.NO_SHOW, False, "❌"),
        (LabSendStatus.CANCELLED, False, "❌"),
    ],
)
def test_topic_title_glyph_name_manager(
    make_lab_send: Callable[..., LabSend],
    status: LabSendStatus,
    collected: bool,
    glyph: str,
) -> None:
    send = make_lab_send(status=status)
    title = topic_title(
        send,
        passport_name="Rahmonova Oygul Anvarovna",
        manager="Aynura",
        collected=collected,
    )
    assert title == f"{glyph} Rahmonova O.A. (Aynura)"


def test_topic_title_clamps_128_and_survives_missing_parts(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = make_lab_send(status=LabSendStatus.ARRIVED)
    assert (
        len(topic_title(send, passport_name="R" * 300, manager=None, collected=False))
        <= 128
    )
    dated = topic_title(send, passport_name=None, manager=None, collected=False)
    assert dated.startswith("🔵 ") and "(" not in dated  # date fallback, no "()"


@pytest.mark.parametrize(
    ("program", "expected"),
    [
        (LabProgram.DONOR, "👶"),
        (LabProgram.SURROGATE_DONOR, "👑"),
        (LabProgram.SURROGATE, "🤰"),
    ],
)
def test_program_emoji_is_baby_not_egg(program: LabProgram, expected: str) -> None:
    # Positive counterpart to the 🥚-absent drift-lock: a regression mapping DONOR
    # to the wrong glyph would pass test_no_egg_emoji but not this.
    # (fix-6 T2b briefly retired the per-program glyph here; the owner asked for
    # it BACK on 2026-07-28 — the prompt-side program strip stands.)
    assert program_emoji(program) == expected


def test_glyph_maps_cover_every_enum_member() -> None:
    # Exhaustiveness drift-lock (type-review #5): status_glyph is total over
    # LabSendStatus (assert_never on a new member) and PROGRAM_TOPIC_ICON /
    # program_emoji stay total too — every member resolves, no runtime miss.
    from apps.lab.features.board.render import PROGRAM_TOPIC_ICON

    assert all(status_glyph(s, collected=False) for s in LabSendStatus)
    assert all(status_glyph(s, collected=True) for s in LabSendStatus)
    assert set(PROGRAM_TOPIC_ICON) == set(LabProgram)
    assert all(program_emoji(p) for p in LabProgram)


def test_card_caption_appends_note_line_when_set(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # 1c §4.10: the manager's lab note rides the card caption.
    send = make_lab_send(note_uz="och qoringa keling")
    snap = build_initial_snapshot(send.program, None)
    cap = card_caption(send, snap, expanded=False, manager=None)
    assert "\U0001f4dd och qoringa keling" in cap


def test_card_caption_no_note_line_when_absent(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = make_lab_send()
    snap = build_initial_snapshot(send.program, None)
    assert "\U0001f4dd" not in card_caption(send, snap, expanded=False, manager=None)


def test_topic_title_fallback_date_is_tashkent_not_utc(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # timezone.md #1: no passport name yet → the title shows the round date —
    # an early-morning Tashkent send must not show the previous UTC day.
    send = make_lab_send(status="announced").model_copy(
        update={"created_at": datetime(2026, 6, 11, 21, 0, tzinfo=UTC)}
    )
    title = topic_title(send, passport_name=None, manager=None, collected=False)
    assert "12" in title  # 2026-06-12 in Tashkent
    assert "11" not in title
