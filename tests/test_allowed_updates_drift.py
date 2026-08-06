"""T36 / C9: the webhook asks Telegram for exactly the updates the bot handles.

`setWebhook`'s `allowed_updates` REPLACES Telegram's default set, and that
default omits `message_reaction` and `chat_join_request` — the two the rooms
half runs on. Naming the list by hand would be a second source of truth that
rots the day a handler is added; it is computed from the dispatcher's own
registrations instead.

This drift-lock is the only thing standing between a refactor and a dead
surface: an update type Telegram is not asked for simply never arrives, and
nothing anywhere logs an error about it.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

import pytest
from aiogram import Router

from apps.lab.features.rooms.handlers import create_room_mirror_router
from apps.lab.features.rooms.join import create_rooms_router
from main import _set_webhook_forever, _setup_webhook

pytestmark = [pytest.mark.asyncio]

_ROOMS_UPDATES = frozenset(
    {"message", "edited_message", "message_reaction", "chat_join_request"}
)


def _rooms_router() -> Router:
    router = create_rooms_router()
    router.include_router(create_room_mirror_router())
    return router


def test_the_rooms_feature_registers_every_update_the_two_rooms_run_on() -> None:
    resolved = set(_rooms_router().resolve_used_update_types())

    missing = _ROOMS_UPDATES - resolved
    assert not missing, (
        f"the rooms router stopped handling {sorted(missing)} — Telegram is asked "
        "for exactly what the dispatcher resolves, so a dropped handler here "
        "silently switches that update type off in production"
    )


async def test_set_webhook_names_the_updates_it_was_given() -> None:
    bot = AsyncMock()
    app = AsyncMock()

    await _setup_webhook(
        app, bot, "https://x/webhook", "sec", allowed_updates=["message"]
    )

    assert bot.set_webhook.await_args.kwargs["allowed_updates"] == ["message"]


async def test_the_retry_loop_carries_the_same_list() -> None:
    """A retry that omitted it would silently narrow the set back to Telegram's
    default — and the retry loop is exactly the path a DNS blip takes."""
    bot = AsyncMock()

    await _set_webhook_forever(
        bot, "https://x/webhook", "sec", allowed_updates=["message", "message_reaction"]
    )

    assert bot.set_webhook.await_args.kwargs["allowed_updates"] == [
        "message",
        "message_reaction",
    ]


def test_the_lifespan_computes_the_list_from_the_dispatcher() -> None:
    """After feature discovery, never before: the list has to be what the
    REGISTERED routers handle, and `create_dp` alone knows none of them."""
    from pathlib import Path

    source = Path("main.py").read_text(encoding="utf-8")
    discover = source.index("_discover_and_include_features(dp, container)")
    resolve = source.index("allowed_updates=sorted(dp.resolve_used_update_types())")
    assert discover < resolve


async def test_a_deferred_webhook_still_gets_the_list() -> None:
    """The failure path hands off to the background task — with the list."""
    bot = AsyncMock()
    bot.set_webhook.side_effect = [TimeoutError(), None]
    app = _App()

    await _setup_webhook(
        app, bot, "https://x/webhook", "sec", allowed_updates=["message"]
    )
    assert app.state.webhook_task is not None
    await app.state.webhook_task

    assert bot.set_webhook.await_args.kwargs["allowed_updates"] == ["message"]


class _State:
    webhook_task: Any = None


class _App:
    """The two attributes `_setup_webhook` touches — a real FastAPI is not
    needed to prove the deferred branch carries its arguments."""

    def __init__(self) -> None:
        self.state = _State()
