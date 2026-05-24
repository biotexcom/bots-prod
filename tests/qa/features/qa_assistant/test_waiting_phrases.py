from __future__ import annotations

from libs.i18n import _lang_var
from qa.features.qa_assistant.waiting_phrases import _PHRASES, get_random_phrase


def test_get_random_phrase_returns_nonempty_string() -> None:
    phrase = get_random_phrase()
    assert isinstance(phrase, str)
    assert len(phrase) > 0


def test_all_phrases_are_nonempty() -> None:
    for ru, uz in _PHRASES:
        assert ru.strip(), f"Empty RU phrase: {ru!r}"
        assert uz.strip(), f"Empty UZ phrase: {uz!r}"


def test_bilingual_uz_phrase() -> None:
    token = _lang_var.set("uz")
    try:
        phrase = get_random_phrase()
        assert isinstance(phrase, str)
        assert len(phrase) > 0
        uz_phrases = {uz for _, uz in _PHRASES}
        assert phrase in uz_phrases
    finally:
        _lang_var.reset(token)
