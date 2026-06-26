"""Board render — captions, keyboards (blue), program panels."""

from lab.features.board.panels import PANELS
from lab.features.board.render import base_caption, caption, keyboard
from lab.models.enums import LabProgram


def test_panel_counts() -> None:
    # Transcribed from docs/potential/system/normalizer/program-panels.md at
    # individual-analysis granularity (ultrasound as one grouped line). The
    # design's "≈28/29/10" estimate is reconciled to these exact counts.
    assert len(PANELS[LabProgram.SURROGATE]) == 29
    assert len(PANELS[LabProgram.SURROGATE_DONOR]) == 32
    assert len(PANELS[LabProgram.DONOR]) == 11


def test_caption_with_largest_panel_fits_1024(make_lab_send) -> None:
    send = make_lab_send(program=LabProgram.SURROGATE_DONOR, status="arrived")
    assert len(caption(send, show_panel=True)) <= 1024


def test_base_caption_states(make_lab_send) -> None:
    waiting = base_caption(make_lab_send(status="announced"))
    assert waiting.startswith("🤰")
    arrived = base_caption(make_lab_send(status="arrived"))
    assert "✅" in arrived
    no_show = base_caption(make_lab_send(status="no_show"))
    assert "❌" in no_show


def test_state1_keyboard_has_three_blue_buttons(make_lab_send) -> None:
    send = make_lab_send(program=LabProgram.DONOR, status="announced")
    kb = keyboard(send, show_panel=False)
    flat = [b for row in kb.inline_keyboard for b in row]
    assert len(flat) == 3
    assert all(b.style == "primary" for b in flat if b.callback_data)


def test_confirm_came_row(make_lab_send) -> None:
    send = make_lab_send(status="announced")
    kb = keyboard(send, show_panel=False, confirm="came")
    texts = [b.text for row in kb.inline_keyboard for b in row]
    assert any("Да" in t or "Ha" in t for t in texts)


def test_arrived_keyboard_has_topic_button(make_lab_send) -> None:
    send = make_lab_send(status="arrived")
    kb = keyboard(send, show_panel=False)
    texts = [b.text for row in kb.inline_keyboard for b in row]
    assert any("📂" in t for t in texts)


def test_no_show_keyboard_topic_only_when_topic_existed(make_lab_send) -> None:
    send = make_lab_send(status="no_show")
    assert keyboard(send, show_panel=False, has_topic=False).inline_keyboard == []
    kb = keyboard(send, show_panel=False, has_topic=True)
    flat = [b for row in kb.inline_keyboard for b in row]
    assert len(flat) == 1 and "📂" in flat[0].text
