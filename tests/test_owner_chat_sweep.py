"""§11.5: the owner-chat idle sweep deletes everything but the pinned Home once a
chat has been idle ≥ 60 min; an active or empty chat is untouched; one owner's
failure does not abort the batch."""

from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Bot

from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.qa.repositories.redis_qa_session import RedisQASession
from libs.core.timezone import TASHKENT
from libs.repositories.protocols import ManagerRoleReader

_NOW = datetime(2026, 6, 16, 12, 0, tzinfo=TASHKENT)


def _app(
    bot: object,
    qa_session: object,
    trainee_session: object,
    managers: object,
) -> MagicMock:
    async def _get(t: type) -> object:
        return {
            Bot: bot,
            RedisQASession: qa_session,
            RedisTraineeSession: trainee_session,
            ManagerRoleReader: managers,
        }[t]

    request = MagicMock()
    request.get = AsyncMock(side_effect=_get)
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=request)
    cm.__aexit__ = AsyncMock(return_value=False)
    container = MagicMock(return_value=cm)
    app = MagicMock()
    app.state.dishka_container = container
    return app


def _owners(*tids: int) -> AsyncMock:
    managers = AsyncMock()
    managers.get_active_by_role.return_value = [MagicMock(telegram_id=t) for t in tids]
    return managers


@pytest.mark.asyncio
async def test_idle_owner_swept_keeping_home() -> None:
    from scheduled_jobs import _run_owner_chat_sweep_once

    bot = AsyncMock()
    qa_session = AsyncMock()
    qa_session.get_msg_ids.return_value = [10, 11, 12]
    qa_session.get_last_activity.return_value = _NOW - timedelta(minutes=90)
    trainee_session = AsyncMock()
    trainee_session.get_main_msg_id.return_value = 11  # the pinned Home
    app = _app(bot, qa_session, trainee_session, _owners(7))

    with (
        patch("scheduled_jobs.now_tashkent", return_value=_NOW),
        patch(
            "libs.telegram.delete_messages.delete_messages_chunked", AsyncMock()
        ) as delete_chunked,
    ):
        await _run_owner_chat_sweep_once(app)

    delete_chunked.assert_awaited_once_with(bot, 7, [10, 12])  # not the Home (11)
    qa_session.clear.assert_awaited_once_with(7)
    qa_session.clear_activity.assert_awaited_once_with(7)


@pytest.mark.asyncio
async def test_active_owner_not_swept() -> None:
    from scheduled_jobs import _run_owner_chat_sweep_once

    bot = AsyncMock()
    qa_session = AsyncMock()
    qa_session.get_msg_ids.return_value = [10, 11, 12]
    qa_session.get_last_activity.return_value = _NOW - timedelta(minutes=10)
    trainee_session = AsyncMock()
    trainee_session.get_main_msg_id.return_value = 11
    app = _app(bot, qa_session, trainee_session, _owners(7))

    with (
        patch("scheduled_jobs.now_tashkent", return_value=_NOW),
        patch(
            "libs.telegram.delete_messages.delete_messages_chunked", AsyncMock()
        ) as delete_chunked,
    ):
        await _run_owner_chat_sweep_once(app)

    delete_chunked.assert_not_awaited()
    qa_session.clear.assert_not_awaited()


@pytest.mark.asyncio
async def test_empty_owner_chat_noop() -> None:
    from scheduled_jobs import _run_owner_chat_sweep_once

    bot = AsyncMock()
    qa_session = AsyncMock()
    qa_session.get_msg_ids.return_value = []
    trainee_session = AsyncMock()
    app = _app(bot, qa_session, trainee_session, _owners(7))

    with (
        patch("scheduled_jobs.now_tashkent", return_value=_NOW),
        patch(
            "libs.telegram.delete_messages.delete_messages_chunked", AsyncMock()
        ) as delete_chunked,
    ):
        await _run_owner_chat_sweep_once(app)

    delete_chunked.assert_not_awaited()
    qa_session.clear.assert_not_awaited()


@pytest.mark.asyncio
async def test_one_owner_error_does_not_abort_batch() -> None:
    from scheduled_jobs import _run_owner_chat_sweep_once

    bot = AsyncMock()
    qa_session = AsyncMock()

    def _ids(tid: int) -> list[int]:
        if tid == 7:
            raise RuntimeError("owner 7 blew up")
        return [20, 21]

    qa_session.get_msg_ids.side_effect = _ids
    qa_session.get_last_activity.return_value = _NOW - timedelta(minutes=90)
    trainee_session = AsyncMock()
    trainee_session.get_main_msg_id.return_value = 21
    app = _app(bot, qa_session, trainee_session, _owners(7, 8))

    with (
        patch("scheduled_jobs.now_tashkent", return_value=_NOW),
        patch(
            "libs.telegram.delete_messages.delete_messages_chunked", AsyncMock()
        ) as delete_chunked,
    ):
        await _run_owner_chat_sweep_once(app)

    delete_chunked.assert_awaited_once_with(bot, 8, [20])  # owner 8 still swept
    qa_session.clear.assert_awaited_once_with(8)
