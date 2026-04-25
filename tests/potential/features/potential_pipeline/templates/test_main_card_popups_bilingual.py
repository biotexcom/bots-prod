"""S6 Phase 2: bilingual popup templates -- exclusivity (Track C vs A/B).

Asserts that RU and UZ branches differ via `_lang_var.set(...)` and that the
texts fit within Telegram's `callback.answer(text=...)` limit (200 UTF-16
code units).
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)


@pytest.fixture(autouse=True)
def _lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _utf16_len(s: str) -> int:
    """Telegram counts text length in UTF-16 code units."""
    return len(s.encode("utf-16-le")) // 2


def test_popup_other_blocked_by_active_tracks_ru_vs_uz_differ() -> None:
    _lang_var.set("ru")
    ru = MainCardTemplates.popup_other_blocked_by_active_tracks()
    _lang_var.set("uz")
    uz = MainCardTemplates.popup_other_blocked_by_active_tracks()
    assert ru != uz
    assert "отмени активные" in ru
    assert "faol harakatlarni" in uz


def test_popup_track_blocked_by_other_ru_vs_uz_differ() -> None:
    _lang_var.set("ru")
    ru = MainCardTemplates.popup_track_blocked_by_other()
    _lang_var.set("uz")
    uz = MainCardTemplates.popup_track_blocked_by_other()
    assert ru != uz
    assert "Сначала закрой" in ru
    assert "Другое" in ru
    assert "Avval" in uz
    assert "Boshqa" in uz


def test_popup_other_blocked_by_active_tracks_within_telegram_limit() -> None:
    for lang in ("ru", "uz"):
        _lang_var.set(lang)
        text = MainCardTemplates.popup_other_blocked_by_active_tracks()
        assert _utf16_len(text) <= 200, (
            f"popup_other_blocked_by_active_tracks too long for {lang}: "
            f"{_utf16_len(text)} > 200"
        )


def test_popup_track_blocked_by_other_within_telegram_limit() -> None:
    for lang in ("ru", "uz"):
        _lang_var.set(lang)
        text = MainCardTemplates.popup_track_blocked_by_other()
        assert _utf16_len(text) <= 200, (
            f"popup_track_blocked_by_other too long for {lang}: "
            f"{_utf16_len(text)} > 200"
        )
