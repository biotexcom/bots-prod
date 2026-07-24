"""F2-12 — the [[REPLY: #id]] whole-line marker: the brain asks, the engine
executes and validates (the [[PHOTO:]] precedent). Parse order stays the
F2-16 contract: value markers first, [[CONFIRM]] last."""

import pytest

from libs.flows.brain_markers import parse_reply_markers, split_reply_line


def test_reply_line_split_and_id() -> None:
    body, mid = split_reply_line("Вижу.\n[[REPLY: #211]]")
    assert body == "Вижу."
    assert mid == 211


@pytest.mark.parametrize("raw", ["[[REPLY: #211]]", "[[REPLY:#211]]", "[[REPLY: 211]]"])
def test_tolerant_value_forms(raw: str) -> None:
    _, mid = split_reply_line(f"x\n{raw}")
    assert mid == 211


def test_malformed_value_reads_none_but_line_is_stripped() -> None:
    body, mid = split_reply_line("x\n[[REPLY: банан]]")
    assert mid is None
    assert body == "x"


def test_parse_reply_markers_any_order_with_confirm() -> None:
    parsed = parse_reply_markers(
        "Записываю вердикт\n[[CONFIRM]]\n[[REPLY: #42]]\n[[TOAST: ок]]"
    )
    assert parsed.is_confirm is True
    assert parsed.reply_to_id == 42
    assert parsed.toast == "ок"
    assert "[[" not in parsed.body


def test_no_marker_reads_none() -> None:
    assert parse_reply_markers("привет").reply_to_id is None
