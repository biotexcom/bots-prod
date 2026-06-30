"""Owner /start installs the qa-only surface (MCP1) — no anchor, no obzvon batch."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from fakeredis.aioredis import FakeRedis

from apps.call_bot.features.trainee.handlers.start import handle_cmd_start
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.protocols import BatchFetcher
from apps.qa.features.qa_assistant.states import QASg
from libs.core.config import CallBotConfig, Settings
from libs.models.enums import ManagerRole
from libs.models.qa_surface import QaSurface


def _settings() -> Settings:
    return Settings(
        bot_token="x",
        database_url="postgresql://x",
        debug=True,
        call=CallBotConfig(webapp_url=""),
    )


def _clean_gate() -> AsyncMock:
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = False
    gate.recompute.return_value = False
    return gate


@pytest.fixture
async def session() -> RedisTraineeSession:
    return RedisTraineeSession(FakeRedis(decode_responses=True))


@pytest.fixture
async def call_state() -> RedisCallState:
    return RedisCallState(FakeRedis(decode_responses=True))


async def test_owner_start_installs_qa_only_surface(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 7001
    bot = MagicMock()
    sent = MagicMock(message_id=4242)
    bot.send_message = AsyncMock(return_value=sent)
    bot.delete_message = AsyncMock()
    bot.delete_messages = AsyncMock()
    bot.pin_chat_message = AsyncMock()

    batch_service = AsyncMock(spec=BatchFetcher)
    qa_handler = AsyncMock()
    qa_handler.enter.return_value = QaSurface(
        text="❓ <b>Помощник</b>", keyboard=MagicMock()
    )
    state = AsyncMock()

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        start_msg_id=1,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=AsyncMock(),
        settings=_settings(),
        gate=_clean_gate(),
        state=state,
        role=ManagerRole.OWNER,
        qa_handler=qa_handler,
    )

    # ONE message (the assistant Home) — no anchor, no obzvon batch.
    qa_handler.enter.assert_awaited_once_with(tid)
    bot.send_message.assert_awaited_once()
    batch_service.load_batch.assert_not_called()
    assert await session.get_main_msg_id(tid) == 4242
    assert await session.get_active_tab(tid) == "qa"
    assert await session.get_anchor_msg_id(tid) is None
    # The owner lands on ❓ directly — the input state MUST be set, or the global
    # content filter blocks every message he types (state=None → default block).
    state.set_state.assert_awaited_with(QASg.waiting_question)


async def test_owner_start_pins_home(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 7004
    bot = MagicMock()
    bot.send_message = AsyncMock(return_value=MagicMock(message_id=4242))
    bot.delete_message = AsyncMock()
    bot.delete_messages = AsyncMock()
    bot.pin_chat_message = AsyncMock()

    qa_handler = AsyncMock()
    qa_handler.enter.return_value = QaSurface(text="❓", keyboard=MagicMock())

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        start_msg_id=1,
        trainee_session=session,
        call_state=call_state,
        batch_service=AsyncMock(spec=BatchFetcher),
        main_msg=AsyncMock(),
        settings=_settings(),
        gate=_clean_gate(),
        state=AsyncMock(),
        role=ManagerRole.OWNER,
        qa_handler=qa_handler,
    )

    bot.pin_chat_message.assert_awaited_once_with(
        chat_id=tid, message_id=4242, disable_notification=True
    )


async def test_owner_start_pin_failure_does_not_crash(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    from aiogram.exceptions import TelegramBadRequest

    tid = 7005
    bot = MagicMock()
    bot.send_message = AsyncMock(return_value=MagicMock(message_id=4242))
    bot.delete_message = AsyncMock()
    bot.delete_messages = AsyncMock()
    bot.pin_chat_message = AsyncMock(
        side_effect=TelegramBadRequest(method=MagicMock(), message="not enough rights")
    )

    qa_handler = AsyncMock()
    qa_handler.enter.return_value = QaSurface(text="❓", keyboard=MagicMock())

    await handle_cmd_start(  # must NOT raise
        bot=bot,
        telegram_id=tid,
        start_msg_id=1,
        trainee_session=session,
        call_state=call_state,
        batch_service=AsyncMock(spec=BatchFetcher),
        main_msg=AsyncMock(),
        settings=_settings(),
        gate=_clean_gate(),
        state=AsyncMock(),
        role=ManagerRole.OWNER,
        qa_handler=qa_handler,
    )

    assert await session.get_main_msg_id(tid) == 4242  # surface still installed


async def test_owner_start_enter_failure_sends_fallback_not_blank(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    # enter() failing must NOT leave the owner on a blank screen — a bilingual
    # fallback is sent and no main message id is saved.
    tid = 7003
    bot = MagicMock()
    bot.send_message = AsyncMock(return_value=MagicMock(message_id=99))
    bot.delete_message = AsyncMock()
    bot.delete_messages = AsyncMock()

    qa_handler = AsyncMock()
    qa_handler.enter.side_effect = FileNotFoundError("no transcript dir")

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        start_msg_id=1,
        trainee_session=session,
        call_state=call_state,
        batch_service=AsyncMock(spec=BatchFetcher),
        main_msg=AsyncMock(),
        settings=_settings(),
        gate=_clean_gate(),
        state=AsyncMock(),
        role=ManagerRole.OWNER,
        qa_handler=qa_handler,
    )

    bot.send_message.assert_awaited_once()  # the fallback — never silent/blank
    assert await session.get_main_msg_id(tid) is None  # no broken surface saved


async def test_trainee_start_unaffected_by_owner_branch(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    """role defaults to TRAINEE → the owner branch is skipped (no qa_handler use)."""
    tid = 7002
    bot = MagicMock()
    bot.send_message = AsyncMock(
        side_effect=[MagicMock(message_id=1), MagicMock(message_id=2)]
    )
    bot.delete_message = AsyncMock()
    bot.delete_messages = AsyncMock()
    bot.pin_chat_message = AsyncMock()

    from apps.call_bot.services.main_message_service import MainMessageService

    batch_service = AsyncMock(spec=BatchFetcher)
    batch_service.load_batch.side_effect = __import__(
        "apps.call_bot.errors", fromlist=["BatchExhaustedError"]
    ).BatchExhaustedError()

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        start_msg_id=1,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=MainMessageService(session, bot),
        settings=_settings(),
        gate=_clean_gate(),
        state=AsyncMock(),
    )

    assert await session.get_active_tab(tid) == "obzvon"
