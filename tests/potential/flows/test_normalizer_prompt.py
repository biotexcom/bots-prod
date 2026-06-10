# tests/potential/flows/test_normalizer_prompt.py
from __future__ import annotations

from potential.flows.text_input_cli import _build_normalizer_prompt


def test_first_input_plain_context() -> None:
    p = _build_normalizer_prompt(
        event_context="ctx", existing_text=None, raw_text="t", last_normalized=""
    )
    assert p == "КОНТЕКСТ: ctx\nВВОД: t"


def test_first_input_treatment_supplement() -> None:
    p = _build_normalizer_prompt(
        event_context="ctx", existing_text="old", raw_text="t", last_normalized=""
    )
    assert p.startswith("ДЕЙСТВИЕ: дополнение лечения\nТЕКУЩЕЕ ЛЕЧЕНИЕ: old")


def test_correction_is_anchor_only_no_chronology() -> None:
    # Design §3.1: memory has the chronology — the correction prompt carries
    # ONLY the request + the current-text anchor (resume-failure fallback guard).
    p = _build_normalizer_prompt(
        event_context="ctx",
        existing_text=None,
        raw_text="убери дозу",
        last_normalized="Дюфастон 10 мг",
    )
    expected = "Менеджер просит: убери дозу\nТЕКУЩИЙ ТЕКСТ (правим его): Дюфастон 10 мг"
    assert p == expected
    assert "ИСТОРИЯ ПРАВОК" not in p
