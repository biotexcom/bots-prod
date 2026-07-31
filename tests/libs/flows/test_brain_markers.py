"""fix-2 ledger 6 — the ❓ era is over: the leading-icon strip."""

from __future__ import annotations

import pytest

from libs.flows.brain_markers import strip_leading_question_icon


def test_the_question_icon_strip_is_leading_only() -> None:
    """A ❓ inside the body is the brain's own words — untouched."""
    assert strip_leading_question_icon("❓ Зачем?", {}) == "Зачем?"
    assert strip_leading_question_icon("  ❓Зачем?", {}) == "Зачем?"
    assert strip_leading_question_icon("Вопрос ❓ тут", {}) == "Вопрос ❓ тут"
    assert strip_leading_question_icon("обычный текст", {}) == "обычный текст"
    assert strip_leading_question_icon("", {}) == ""


def test_the_strip_says_so_in_the_log() -> None:
    import structlog.testing

    with structlog.testing.capture_logs() as logs:
        strip_leading_question_icon("❓ Зачем?", {"flow_run_id": "t"})
        strip_leading_question_icon("нет иконки", {"flow_run_id": "t"})
    events = [e["event"] for e in logs]
    assert events == ["brain_dialog_question_icon_stripped"]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("a1", ("a1",)),
        ("a1, b2, c3", ("a1", "b2", "c3")),
        ("a1 b2", ("a1", "b2")),
        ("a1,,b2", ("a1", "b2")),
        ("", ()),
    ],
)
def test_the_photo_marker_carries_one_or_many_ids(
    value: str, expected: tuple[str, ...]
) -> None:
    # C37 principle 3: N candidates → N photos in ONE album, one message.
    from libs.flows.brain_markers import split_photo_line

    assert split_photo_line(f"body\n[[PHOTO: {value}]]") == ("body", expected)


def test_a_reply_without_the_marker_carries_no_ids() -> None:
    from libs.flows.brain_markers import parse_reply_markers

    assert parse_reply_markers("just words").photo_ids == ()
