"""Integration tests for /start handler (Phase S5b)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramBadRequest
from fakeredis.aioredis import FakeRedis

from call_bot.errors import BatchExhaustedError
from call_bot.features.trainee.handlers.start import handle_cmd_start
from call_bot.models.contact import Contact
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService
from call_bot.services.protocols import BatchFetcher
from libs.config import CallBotConfig, Settings


def _make_settings() -> Settings:
    return Settings(
        bot_token="x",
        database_url="postgresql://x",
        debug=True,
        call=CallBotConfig(webapp_url=""),
    )  # type: ignore[call-arg]


def _make_contact(cid: int = 42) -> Contact:
    now = datetime.now(UTC)
    return Contact.model_validate(
        {"id": cid, "name": f"C{cid}", "created_at": now, "updated_at": now}
    )


def _make_bot() -> MagicMock:
    bot = MagicMock()
    anchor_msg = MagicMock(message_id=888)
    main_msg = MagicMock(message_id=999)
    bot.send_message = AsyncMock(side_effect=[anchor_msg, main_msg])
    bot.delete_message = AsyncMock()
    bot.edit_message_text = AsyncMock()
    return bot


@pytest.fixture
async def session() -> RedisTraineeSession:
    return RedisTraineeSession(FakeRedis(decode_responses=True))


@pytest.fixture
async def call_state() -> RedisCallState:
    return RedisCallState(FakeRedis(decode_responses=True))


async def test_start_happy_path_installs_main_message(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    bot = _make_bot()
    batch_service = AsyncMock(spec=BatchFetcher)
    batch_service.reconcile = AsyncMock(return_value=0)
    batch_service.load_batch = AsyncMock(
        return_value=[_make_contact(1), _make_contact(2)]
    )
    main_msg = MainMessageService(session, bot)

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
    )

    assert await session.get_batch(tid) == [1, 2]
    assert await session.get_main_msg_id(tid) == 999
    assert await session.get_active_tab(tid) == "obzvon"
    assert await session.get_current_contact_id(tid) is None
    batch_service.reconcile.assert_awaited_once_with(tid)
    batch_service.load_batch.assert_awaited_once()


async def test_start_empty_batch_renders_refresh_placeholder(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    bot = _make_bot()
    batch_service = AsyncMock(spec=BatchFetcher)
    batch_service.reconcile = AsyncMock(return_value=0)
    batch_service.load_batch = AsyncMock(side_effect=BatchExhaustedError())
    main_msg = MainMessageService(session, bot)

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
    )

    assert await session.get_active_tab(tid) == "obzvon"
    assert await session.get_main_msg_id(tid) == 999


async def test_start_deletes_old_main_message_best_effort(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    await session.save_main_msg_id(tid, 555)

    bot = _make_bot()
    batch_service = AsyncMock(spec=BatchFetcher)
    batch_service.reconcile = AsyncMock(return_value=0)
    batch_service.load_batch = AsyncMock(return_value=[_make_contact(1)])
    main_msg = MainMessageService(session, bot)

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
    )

    bot.delete_message.assert_awaited_once_with(tid, 555)


async def test_start_suppresses_stale_delete_error(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    await session.save_main_msg_id(tid, 555)
    bot = _make_bot()
    bot.delete_message.side_effect = TelegramBadRequest(
        method=None,  # type: ignore[arg-type]
        message="message to delete not found",
    )
    batch_service = AsyncMock(spec=BatchFetcher)
    batch_service.reconcile = AsyncMock(return_value=0)
    batch_service.load_batch = AsyncMock(return_value=[_make_contact(1)])
    main_msg = MainMessageService(session, bot)

    # Must NOT raise
    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
    )


async def test_start_clears_current_contact_id(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    await session.save_current_contact_id(tid, 77)
    bot = _make_bot()
    batch_service = AsyncMock(spec=BatchFetcher)
    batch_service.reconcile = AsyncMock(return_value=0)
    batch_service.load_batch = AsyncMock(return_value=[_make_contact(1)])
    main_msg = MainMessageService(session, bot)

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
    )
    assert await session.get_current_contact_id(tid) is None


async def test_start_preserves_last_contact_id_cursor(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    """clear_batch preserves the cursor, not the batch."""
    tid = 111
    await session.save_batch(tid, [10, 20], last_contact_id=20)
    bot = _make_bot()
    batch_service = AsyncMock(spec=BatchFetcher)
    batch_service.reconcile = AsyncMock(return_value=0)
    batch_service.load_batch = AsyncMock(return_value=[_make_contact(1)])
    main_msg = MainMessageService(session, bot)

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
    )
    batch_service.load_batch.assert_awaited_once_with(tid, 20)
