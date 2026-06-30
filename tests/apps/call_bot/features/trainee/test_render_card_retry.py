"""§11.7: a transient TelegramNetworkError on the card render is retried and
self-heals; a persistent one propagates AFTER retries (the fire-and-forget
done-callback logs background_render_failed once); a non-network error
(TelegramBadRequest) is NOT retried."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import stamina
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError

from apps.call_bot.features.trainee.render_card import render_card

_RENDER_SRC = (
    Path(__file__).resolve().parents[5]
    / "apps/call_bot/features/trainee/render_card.py"
).read_text(encoding="utf-8")


def _data() -> MagicMock:
    data = MagicMock()
    data.msg_id = 5
    return data


@pytest.mark.asyncio
async def test_render_retries_then_succeeds() -> None:
    edit = AsyncMock(
        side_effect=[TelegramNetworkError(method=MagicMock(), message="timeout"), None]
    )
    with (
        stamina.set_testing(True, attempts=3),
        patch(
            "apps.call_bot.features.trainee.render_card.build_card_content",
            return_value=("text", MagicMock()),
        ),
        patch("apps.call_bot.features.trainee.render_card._edit_message", edit),
    ):
        await render_card(AsyncMock(), 7, _data())  # must NOT raise
    assert edit.await_count == 2


@pytest.mark.asyncio
async def test_render_retries_exhausted_raises() -> None:
    edit = AsyncMock(
        side_effect=TelegramNetworkError(method=MagicMock(), message="timeout")
    )
    with (
        stamina.set_testing(True, attempts=3),
        patch(
            "apps.call_bot.features.trainee.render_card.build_card_content",
            return_value=("text", MagicMock()),
        ),
        patch("apps.call_bot.features.trainee.render_card._edit_message", edit),
        pytest.raises(TelegramNetworkError),
    ):
        await render_card(AsyncMock(), 7, _data())  # fire-and-forget cb logs it
    assert edit.await_count == 3


@pytest.mark.asyncio
async def test_non_network_error_not_retried() -> None:
    edit = AsyncMock(
        side_effect=TelegramBadRequest(method=MagicMock(), message="bad")
    )
    with (
        stamina.set_testing(True, attempts=3),
        patch(
            "apps.call_bot.features.trainee.render_card.build_card_content",
            return_value=("text", MagicMock()),
        ),
        patch("apps.call_bot.features.trainee.render_card._edit_message", edit),
        pytest.raises(TelegramBadRequest),
    ):
        await render_card(AsyncMock(), 7, _data())
    assert edit.await_count == 1  # not in on= → not retried


def test_retry_wiring_present_in_source() -> None:
    # drift-lock: the render keeps a stamina retry scoped to TelegramNetworkError.
    assert "TelegramNetworkError" in _RENDER_SRC
    assert "retry" in _RENDER_SRC and "stamina" in _RENDER_SRC
