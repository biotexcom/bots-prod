"""ThreadSpeech — the thread message's own words, both languages."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from libs.core.i18n import _lang_var
from libs.templates.thread_speech import ThreadSpeech


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def test_ru_branch() -> None:
    _lang_var.set("ru")
    assert ThreadSpeech.you() == "Ты"
    assert ThreadSpeech.role_lab() == "лаборатория"
    assert ThreadSpeech.role_doctor() == "врач"
    assert ThreadSpeech.fallback_lab_name() == "Лаборатория"
    assert ThreadSpeech.fallback_doctor_name() == "Врач"
    assert ThreadSpeech.file_photo() == "📎 фото"
    assert ThreadSpeech.file_video() == "🎥 видео"
    assert ThreadSpeech.file_document() == "📎 документ"


def test_uz_branch(uz_lang: None) -> None:
    _ = uz_lang
    assert ThreadSpeech.you() == "Sen"
    assert ThreadSpeech.role_lab() == "laboratoriya"
    assert ThreadSpeech.role_doctor() == "shifokor"
    assert ThreadSpeech.fallback_lab_name() == "Laboratoriya"
    assert ThreadSpeech.fallback_doctor_name() == "Shifokor"
    assert ThreadSpeech.file_photo() == "📎 rasm"
    assert ThreadSpeech.file_video() == "🎥 video"
    assert ThreadSpeech.file_document() == "📎 hujjat"
