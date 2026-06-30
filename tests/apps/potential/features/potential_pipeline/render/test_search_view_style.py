"""S22a §1 — three-state search submenu color: default / default / success."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from apps.potential.features.potential_pipeline.render.search_view import (
    build_search_keyboard,
)
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _lang() -> Iterator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _status_button_style(query: str | None) -> str | None:
    kb = build_search_keyboard(query=query)
    return kb.inline_keyboard[0][0].style


def test_submenu_no_query_uses_default_style() -> None:
    assert _status_button_style(query=None) is None


def test_submenu_with_query_uses_success_style() -> None:
    assert _status_button_style(query="мама") == "success"


def test_submenu_empty_string_query_uses_default_style() -> None:
    assert _status_button_style(query="") is None


def test_submenu_reset_button_red_when_no_query() -> None:
    kb = build_search_keyboard(query=None)
    reset = kb.inline_keyboard[1][1]
    assert reset.style == "danger"


def test_submenu_reset_button_blue_when_query_active() -> None:
    kb = build_search_keyboard(query="x")
    reset = kb.inline_keyboard[1][1]
    assert reset.style == "primary"
