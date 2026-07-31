"""Integration tests for /start handler — happy path + batch-delete (Phase S5c)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from fakeredis.aioredis import FakeRedis

from apps.call_bot.errors import BatchExhaustedError
from apps.call_bot.features.trainee.handlers.start import handle_cmd_start
from apps.call_bot.models.batch_result import BatchResult
from apps.call_bot.models.contact import Contact
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService
from apps.call_bot.services.protocols import BatchFetcher
from libs.core.config import CallBotConfig, Settings
from libs.core.i18n import _lang_var


def _make_settings() -> Settings:
    return Settings(
        bot_token="x",
        database_url="postgresql://x",
        debug=True,
        call=CallBotConfig(webapp_url=""),
    )


def _clean_gate() -> AsyncMock:
    """Obzvon gate stub: roster clean (unlocked) by default."""
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = False
    gate.recompute.return_value = False
    return gate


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
    bot.delete_messages = AsyncMock()
    bot.edit_message_text = AsyncMock()
    bot.pin_chat_message = AsyncMock()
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
    batch_service.load_batch = AsyncMock(
        return_value=BatchResult(
            contacts=[_make_contact(1), _make_contact(2)], cursor=2
        )
    )
    main_msg = MainMessageService(session, bot)

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        start_msg_id=10000,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
        gate=_clean_gate(),
        state=AsyncMock(),
    )

    assert await session.get_batch(tid) == [1, 2]
    assert await session.get_main_msg_id(tid) == 999
    assert await session.get_anchor_msg_id(tid) == 888
    assert await session.get_active_tab(tid) == "obzvon"
    assert await session.get_current_contact_id(tid) is None
    batch_service.load_batch.assert_awaited_once()
    # both ids tracked for next /start cleanup
    assert await session.get_cleanup_msg_ids(tid) == [888, 999]


async def test_start_empty_batch_renders_refresh_placeholder(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    bot = _make_bot()
    batch_service = AsyncMock(spec=BatchFetcher)
    batch_service.load_batch = AsyncMock(side_effect=BatchExhaustedError())
    main_msg = MainMessageService(session, bot)

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        start_msg_id=10000,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
        gate=_clean_gate(),
        state=AsyncMock(),
    )

    assert await session.get_active_tab(tid) == "obzvon"
    assert await session.get_main_msg_id(tid) == 999
    # PM-S5c-2: install_main must track ids in cleanup_msg_ids on the empty
    # branch too — otherwise a /start that hits BatchExhausted leaks anchor +
    # main forever.
    assert await session.get_cleanup_msg_ids(tid) == [888, 999]


async def test_start_clears_current_contact_id(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    await session.save_current_contact_id(tid, 77)
    bot = _make_bot()
    batch_service = AsyncMock(spec=BatchFetcher)
    batch_service.load_batch = AsyncMock(
        return_value=BatchResult(contacts=[_make_contact(1)], cursor=1)
    )
    main_msg = MainMessageService(session, bot)

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        start_msg_id=10000,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
        gate=_clean_gate(),
        state=AsyncMock(),
    )
    assert await session.get_current_contact_id(tid) is None


async def test_start_stores_the_trainees_ui_language(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    # A render made FOR this trainee from ANOTHER manager's request reads this
    # field — a ContextVar would carry the adopter's language instead.
    tid = 112
    token = _lang_var.set("uz")
    try:
        bot = _make_bot()
        batch_service = AsyncMock(spec=BatchFetcher)
        batch_service.load_batch = AsyncMock(
            return_value=BatchResult(contacts=[_make_contact(1)], cursor=1)
        )
        await handle_cmd_start(
            bot=bot,
            telegram_id=tid,
            start_msg_id=10000,
            trainee_session=session,
            call_state=call_state,
            batch_service=batch_service,
            main_msg=MainMessageService(session, bot),
            settings=_make_settings(),
            gate=_clean_gate(),
            state=AsyncMock(),
        )
    finally:
        _lang_var.reset(token)

    assert await session.get_lang(tid) == "uz"


async def test_start_deletes_previous_start_user_message(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    """Trainee re-runs /start: bot deletes the previous /start user message and
    overwrites the saved id with the current one (no accumulation)."""
    tid = 111
    await session.save_last_start_msg_id(tid, 555)  # previous /start
    bot = _make_bot()
    batch_service = AsyncMock(spec=BatchFetcher)
    batch_service.load_batch = AsyncMock(
        return_value=BatchResult(contacts=[_make_contact(1)], cursor=1)
    )
    main_msg = MainMessageService(session, bot)

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        start_msg_id=666,  # current /start
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
        gate=_clean_gate(),
        state=AsyncMock(),
    )

    bot.delete_message.assert_any_await(tid, 555)
    # current id overwrites previous — no accumulation possible.
    assert await session.get_last_start_msg_id(tid) == 666


async def test_start_first_ever_no_previous_start_to_delete(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    """Fresh trainee: no previous /start id → no delete_message call."""
    tid = 111
    bot = _make_bot()
    batch_service = AsyncMock(spec=BatchFetcher)
    batch_service.load_batch = AsyncMock(
        return_value=BatchResult(contacts=[_make_contact(1)], cursor=1)
    )
    main_msg = MainMessageService(session, bot)

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        start_msg_id=666,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
        gate=_clean_gate(),
        state=AsyncMock(),
    )

    bot.delete_message.assert_not_awaited()
    assert await session.get_last_start_msg_id(tid) == 666


async def test_start_suppresses_telegram_error_on_old_start_delete(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    """If previous /start is older than 48h Telegram returns BadRequest;
    handler must not crash."""
    from aiogram.exceptions import TelegramBadRequest

    tid = 111
    await session.save_last_start_msg_id(tid, 555)
    bot = _make_bot()
    bot.delete_message.side_effect = TelegramBadRequest(
        method=MagicMock(), message="message can't be deleted"
    )
    batch_service = AsyncMock(spec=BatchFetcher)
    batch_service.load_batch = AsyncMock(
        return_value=BatchResult(contacts=[_make_contact(1)], cursor=1)
    )
    main_msg = MainMessageService(session, bot)

    # Must NOT raise.
    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        start_msg_id=666,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
        gate=_clean_gate(),
        state=AsyncMock(),
    )
    assert await session.get_last_start_msg_id(tid) == 666


async def test_start_rerenders_existing_batch_without_db(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    """A stable batch (incl. a called-without-итог id) is re-rendered, NOT rebuilt."""
    tid = 111
    await session.save_batch(tid, [10, 11], last_contact_id=11)
    await call_state.set_disposition(tid, 10, "no_answer")
    await call_state.set_result(tid, 11, "ANSWER", seconds_talk=12, cause=16)  # no итог
    bot = _make_bot()
    batch_service = AsyncMock(spec=BatchFetcher)
    main_msg = MainMessageService(session, bot)

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        start_msg_id=10000,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
        gate=_clean_gate(),
        state=AsyncMock(),
    )

    # Stable list: build branch never touched the DB.
    batch_service.load_batch.assert_not_called()
    assert await session.get_main_msg_id(tid) == 999
    # The called-without-итог id stays — batch was not cleared/rebuilt.
    assert await session.get_batch(tid) == [10, 11]


async def test_start_empty_batch_present_shows_refresh_screen(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    """Present-but-empty batch ('all closed') → 🔄 screen, no DB build."""
    tid = 111
    await session.save_batch(tid, [], last_contact_id=20)
    bot = _make_bot()
    batch_service = AsyncMock(spec=BatchFetcher)
    main_msg = MainMessageService(session, bot)

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        start_msg_id=10000,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
        gate=_clean_gate(),
        state=AsyncMock(),
    )

    batch_service.load_batch.assert_not_called()
    assert await session.get_main_msg_id(tid) == 999


async def test_start_builds_first_batch_when_none(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    """No batch in Redis (first /start ever) → build one from DB."""
    tid = 111
    bot = _make_bot()
    batch_service = AsyncMock(spec=BatchFetcher)
    batch_service.load_batch = AsyncMock(
        return_value=BatchResult(contacts=[_make_contact(1)], cursor=1)
    )
    main_msg = MainMessageService(session, bot)

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        start_msg_id=10000,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
        gate=_clean_gate(),
        state=AsyncMock(),
    )

    batch_service.load_batch.assert_awaited_once()
    assert await session.get_main_msg_id(tid) == 999
    assert await session.get_batch(tid) == [1]


async def test_start_frees_stranded_claude_lock(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    # /start must cancel an in-flight Claude runner (its send() finally reaps the
    # OS process) and reset the shared FSM busy flag — the self-healing lock.
    import asyncio

    from libs.llm.engine import claude_runner

    tid = 222
    bot = _make_bot()
    batch_service = AsyncMock(spec=BatchFetcher)
    batch_service.load_batch = AsyncMock(side_effect=BatchExhaustedError())
    main_msg = MainMessageService(session, bot)
    state = AsyncMock()

    started = asyncio.Event()

    async def _never() -> None:
        started.set()
        await asyncio.Event().wait()

    claude_runner.fire_and_forget_stream(_never(), tid=tid, name=f"stuck-{tid}")
    await started.wait()
    task = claude_runner._pending[tid]

    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        start_msg_id=1,
        trainee_session=session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=_make_settings(),
        gate=_clean_gate(),
        state=state,
    )

    state.set_state.assert_awaited_once_with(None)
    await asyncio.gather(task, return_exceptions=True)
    assert task.cancelled()
