"""styled_button -- thin wrapper around InlineKeyboardButton with style field."""

from typing import Any, cast

import pytest
from aiogram.types import InlineKeyboardButton

from libs.telegram.colored_button import styled_button


def test_default_style_is_primary() -> None:
    btn = styled_button("x", "cb")
    assert btn.text == "x"
    assert btn.callback_data == "cb"
    assert isinstance(btn, InlineKeyboardButton)
    assert btn.style == "primary"


def test_success_style() -> None:
    btn = styled_button("ok", "cb2", style="success")
    assert btn.style == "success"


def test_danger_style() -> None:
    btn = styled_button("no", "cb3", style="danger")
    assert btn.style == "danger"


def test_default_sets_style_none() -> None:
    btn = styled_button("X", "cb:x", style="default")
    assert btn.style is None


def test_default_renders_text_and_callback_data() -> None:
    btn = styled_button("Поиск", "srch:open", style="default")
    assert btn.text == "Поиск"
    assert btn.callback_data == "srch:open"


def test_url_button() -> None:
    btn = styled_button("📂 Mavzu", url="https://t.me/c/1/2", style="success")
    assert btn.url == "https://t.me/c/1/2" and btn.callback_data is None
    assert btn.style == "success"


@pytest.mark.parametrize(("cb", "url"), [(None, None), ("x", "https://t.me/c/1/2")])
def test_exactly_one_action_field(cb: str | None, url: str | None) -> None:
    with pytest.raises(ValueError, match="exactly one"):
        # Deliberate overload violation — the runtime guard is the subject here.
        cast(Any, styled_button)("t", cb, url=url)
