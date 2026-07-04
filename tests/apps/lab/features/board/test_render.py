"""Board render — captions, keyboards (blue), program panels."""

from collections.abc import Callable

from apps.lab.features.board.callbacks import LabCardCb
from apps.lab.features.board.panels import panel_items
from apps.lab.features.board.render import (
    base_caption,
    caption,
    confirm_keyboard,
    keyboard,
)
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from libs.core.i18n import _lang_var


def test_panel_counts() -> None:
    # Transcribed from docs/system/apps/potential/normalizer/program-panels.md at
    # individual-analysis granularity. LAB2 (design §2.2) splits the surrogate
    # ultrasound battery into 5 specific УЗИ sub-slots (was one grouped line),
    # so surrogate +4 (29→33) and surrogate_donor +4 (32→36); donor's 2
    # ultrasounds were already separate lines (count unchanged).
    assert len(panel_items(LabProgram.SURROGATE)) == 33
    assert len(panel_items(LabProgram.SURROGATE_DONOR)) == 36
    assert len(panel_items(LabProgram.DONOR)) == 11


def test_caption_with_largest_panel_fits_1024(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = make_lab_send(program=LabProgram.SURROGATE_DONOR, status="arrived")
    assert len(caption(send, show_panel=True)) <= 1024


def test_base_caption_states(make_lab_send: Callable[..., LabSend]) -> None:
    waiting = base_caption(make_lab_send(status="announced"))
    assert waiting.startswith("🤰")
    arrived = base_caption(make_lab_send(status="arrived"))
    assert "✅" in arrived
    no_show = base_caption(make_lab_send(status="no_show"))
    assert "❌" in no_show


def test_state1_keyboard_has_three_blue_buttons(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = make_lab_send(program=LabProgram.DONOR, status="announced")
    kb = keyboard(send, show_panel=False)
    flat = [b for row in kb.inline_keyboard for b in row]
    assert len(flat) == 3
    assert all(b.style == "primary" for b in flat if b.callback_data)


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


def test_list_button_label_and_action_flip_with_panel_state(
    make_lab_send: Callable[..., LabSend],
) -> None:
    # The list button encodes its direction: hidden → 📋 Show/`lshow`,
    # shown → 📋 Hide/`lhide`. Guards the show_panel ternary against a swap.
    _lang_var.set("uz")
    send = make_lab_send(status="announced")
    hidden = keyboard(send, show_panel=False).inline_keyboard[0][0]
    shown = keyboard(send, show_panel=True).inline_keyboard[0][0]
    assert hidden.callback_data is not None and shown.callback_data is not None
    assert hidden.text == BoardTemplates.list_show()
    assert shown.text == BoardTemplates.list_hide()
    assert LabCardCb.unpack(hidden.callback_data).act == "lshow"
    assert LabCardCb.unpack(shown.callback_data).act == "lhide"


def test_arrived_keyboard_has_topic_button(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = make_lab_send(status="arrived")
    kb = keyboard(send, show_panel=False)
    texts = [b.text for row in kb.inline_keyboard for b in row]
    assert any("📂" in t for t in texts)


def test_no_show_keyboard_topic_only_when_topic_existed(
    make_lab_send: Callable[..., LabSend],
) -> None:
    send = make_lab_send(status="no_show")
    assert keyboard(send, show_panel=False, has_topic=False).inline_keyboard == []
    kb = keyboard(send, show_panel=False, has_topic=True)
    flat = [b for row in kb.inline_keyboard for b in row]
    assert len(flat) == 1 and "📂" in flat[0].text


def test_caption_appends_note_line_when_set(
    make_lab_send: "Callable[..., LabSend]",
) -> None:
    # 1c §4.10: the manager's lab note rides the board caption.
    send = make_lab_send(note_uz="och qoringa keling")
    assert "\U0001f4dd och qoringa keling" in caption(send, show_panel=False)


def test_caption_no_note_line_when_absent(
    make_lab_send: "Callable[..., LabSend]",
) -> None:
    send = make_lab_send()
    assert "\U0001f4dd" not in caption(send, show_panel=False)
