# tests/potential/flows/test_normalizer_prompt.py
from __future__ import annotations

from datetime import date

import pytest

from apps.potential.common.calendar_strip import calendar_strip
from apps.potential.flows.text_input_cli import _build_normalizer_prompt


@pytest.fixture(autouse=True)
def _frozen_strip(monkeypatch: pytest.MonkeyPatch) -> None:
    # T13: the first-input prompt now carries the CALENDAR strip (clock-driven);
    # freeze the business clock so the exact-prompt assertions stay stable.
    monkeypatch.setattr(
        "apps.potential.common.calendar_strip.business_today",
        lambda: date(2026, 7, 13),
    )


_STRIP = calendar_strip(date(2026, 7, 13))


def test_first_input_action_and_input() -> None:
    p = _build_normalizer_prompt(
        action="reschedule analyses",
        advisor_block="",
        existing_text=None,
        raw_text="t",
        last_normalized="",
    )
    assert p == f"ACTION: reschedule analyses\n{_STRIP}\nINPUT: t"


def test_first_input_with_advisor_block() -> None:
    p = _build_normalizer_prompt(
        action="reschedule analyses",
        advisor_block="HISTORY:\nh\nCURRENT STATE:\ns",
        existing_text=None,
        raw_text="t",
        last_normalized="",
    )
    assert p == (
        f"ACTION: reschedule analyses\nHISTORY:\nh\nCURRENT STATE:\ns"
        f"\n{_STRIP}\nINPUT: t"
    )


def test_treatment_prompt_has_current_treatment_between_action_and_history() -> None:
    p = _build_normalizer_prompt(
        action="treatment addition",
        advisor_block="HISTORY:\nh\nCURRENT STATE:\ns",
        existing_text="Эутирокс 50",
        raw_text="t",
        last_normalized="",
    )
    lines = p.splitlines()
    assert lines[0] == "ACTION: treatment addition"
    assert lines[1] == "CURRENT TREATMENT: Эутирокс 50"
    assert p.index("CURRENT TREATMENT:") < p.index("HISTORY:")
    assert p.endswith("INPUT: t")


def test_correction_is_anchor_only_english_labels() -> None:
    # D11: memory has the chronology — the correction prompt carries ONLY the
    # request + the current-text anchor, English labels.
    p = _build_normalizer_prompt(
        action="reschedule analyses",
        advisor_block="HISTORY:\nh\nCURRENT STATE:\ns",
        existing_text=None,
        raw_text="убери дозу",
        last_normalized="Дюфастон 10 мг",
    )
    expected = "MANAGER REQUEST: убери дозу\nCURRENT TEXT (edit this): Дюфастон 10 мг"
    assert p == expected
    assert "HISTORY" not in p
