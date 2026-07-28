"""fix-6 T5: the CLI reply carrier — the brain's `important` judgment rides a
whole `[[FACTS: …]]` line, and the ❓ clarification icon is this surface's
MACHINE protocol: detection reads the RAW reply first, the icon is stripped at
DISPLAY only (F2-37 п.5).
"""

from __future__ import annotations

import pytest

from apps.potential.flows.text_input_cli import _parse_normalizer_reply


def test_the_facts_line_carries_the_flag_and_never_reaches_a_human() -> None:
    parsed = _parse_normalizer_reply(
        'Перенесла на пятницу.\n[[FACTS: {"important": false}]]'
    )
    assert parsed.important is False
    assert parsed.stored_text == "Перенесла на пятницу."
    assert "[[FACTS:" not in parsed.display_text
    assert "important" not in parsed.display_text


def test_a_true_flag_is_read_as_true() -> None:
    parsed = _parse_normalizer_reply(
        'Легла в больницу с аппендицитом.\n[[FACTS: {"important": true}]]'
    )
    assert parsed.important is True


def test_no_facts_line_leaves_the_judgment_to_the_legacy_fallback() -> None:
    parsed = _parse_normalizer_reply("Перенесла на пятницу.")
    assert parsed.important is None
    assert parsed.stored_text == "Перенесла на пятницу."


def test_the_clarification_icon_is_detected_raw_and_stripped_for_display() -> None:
    # Precedence PIN: detection runs on the RAW reply (the icon is the CLI's
    # machine protocol); only the DISPLAY drops it.
    parsed = _parse_normalizer_reply("❓ Чем именно она болеет?")
    assert parsed.is_clarification is True
    assert parsed.display_text.startswith("Чем именно")
    assert "❓" not in parsed.display_text


def test_a_clarification_may_also_carry_the_flag() -> None:
    parsed = _parse_normalizer_reply(
        '❓ Чем болеет?\n[[FACTS: {"important": true}]]'
    )
    assert parsed.is_clarification is True
    assert parsed.important is True
    assert "[[FACTS:" not in parsed.display_text


@pytest.mark.parametrize(
    "facts",
    ['[[FACTS: {not json}]]', "[[FACTS: 123]]", '[[FACTS: ["a"]]]'],
)
def test_malformed_facts_degrade_to_the_legacy_fallback(facts: str) -> None:
    # A cosmetic display flag must never cost the manager her note: the text
    # survives whole and the judgment falls back to the shipped derivation.
    parsed = _parse_normalizer_reply(f"Перенесла на пятницу.\n{facts}")
    assert parsed.important is None
    assert "Перенесла на пятницу." in parsed.stored_text


def test_malformed_facts_are_logged_at_warning() -> None:
    # structlog renders its own output, so capture at the structlog layer.
    import structlog

    with structlog.testing.capture_logs() as logs:
        _parse_normalizer_reply("Текст.\n[[FACTS: {not json}]]")
    invalid = [e for e in logs if e["event"] == "normalizer_important_facts_invalid"]
    assert invalid and invalid[0]["log_level"] == "warning"
