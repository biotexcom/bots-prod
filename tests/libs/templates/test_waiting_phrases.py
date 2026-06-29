from libs.core.i18n import _lang_var
from libs.templates.waiting_phrases import get_random_phrase


def test_get_random_phrase_returns_string() -> None:
    phrase = get_random_phrase()
    assert isinstance(phrase, str)
    assert len(phrase) > 0


def test_get_random_phrase_uz() -> None:
    token = _lang_var.set("uz")
    try:
        phrase = get_random_phrase()
        assert isinstance(phrase, str)
        assert len(phrase) > 0
    finally:
        _lang_var.reset(token)
