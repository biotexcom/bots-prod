"""MainMessageService.repost_main: delete old, send fresh, persist + track,
flip anchor colours WITHOUT re-pinning (Bug #1).

The repost contract lives here (not in render/repost.py): the anchor is edited,
never re-pinned (no new "X закрепил(а)" service line), and active_tab is persisted
via update_anchor_tab. These are asserted directly with a real session.
"""

from __future__ import annotations

from typing import cast
from unittest.mock import AsyncMock

import pytest
from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramNotFound,
)
from fakeredis.aioredis import FakeRedis

from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


@pytest.fixture
def session(redis: FakeRedis) -> RedisTraineeSession:
    return RedisTraineeSession(redis)


@pytest.fixture
def bot() -> AsyncMock:
    b = AsyncMock()
    b.send_message.return_value = type("M", (), {"message_id": 6000})()
    return b


def _svc(session: RedisTraineeSession, bot: AsyncMock) -> MainMessageService:
    return MainMessageService(session, cast(Bot, bot))


async def test_repost_main_deletes_persists_tracks_and_flips_anchor(
    session: RedisTraineeSession, bot: AsyncMock
) -> None:
    tid = 42
    await session.save_active_tab(tid, "obzvon")
    await session.save_anchor_msg_id(tid, 100)
    svc = _svc(session, bot)

    new_id = await svc.repost_main(
        tid,
        active_tab="potential",
        old_main_msg_id=4000,
        content_text="list",
        content_kb=None,
    )

    assert new_id == 6000
    bot.delete_message.assert_awaited_once_with(chat_id=tid, message_id=4000)
    bot.send_message.assert_awaited_once()
    # new id persisted as the single main message + tracked for /start cleanup
    assert await session.get_main_msg_id(tid) == 6000
    assert 6000 in await session.get_cleanup_msg_ids(tid)
    # anchor colours flip via edit — NEVER re-pinned
    bot.edit_message_reply_markup.assert_awaited_once()
    bot.pin_chat_message.assert_not_awaited()
    # active tab now persisted (via update_anchor_tab)
    assert await session.get_active_tab(tid) == "potential"


@pytest.mark.parametrize("exc_cls", [TelegramBadRequest, TelegramNotFound])
async def test_repost_main_survives_delete_failure(
    session: RedisTraineeSession, bot: AsyncMock, exc_cls: type[TelegramAPIError]
) -> None:
    # A delete that fails (message already gone) must NOT abort the repost —
    # the fresh message still posts and persists.
    tid = 42
    await session.save_anchor_msg_id(tid, 100)
    bot.delete_message.side_effect = exc_cls(method=AsyncMock(), message="gone")
    svc = _svc(session, bot)

    new_id = await svc.repost_main(
        tid,
        active_tab="potential",
        old_main_msg_id=4000,
        content_text="list",
        content_kb=None,
    )

    assert new_id == 6000
    assert await session.get_main_msg_id(tid) == 6000
