"""fix-2 ledger 6 — the ❓ era is over: the leading-icon strip."""

from __future__ import annotations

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
