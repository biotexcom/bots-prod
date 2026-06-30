"""Tests for /start batch-delete + drain legacy + ReplyKeyboardRemove (Phase S5c)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.types import ReplyKeyboardRemove
from fakeredis.aioredis import FakeRedis
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from apps.call_bot.errors import BatchExhaustedError
from apps.call_bot.features.trainee.handlers.start import handle_cmd_start
from apps.call_bot.models.batch_result import BatchResult
from apps.call_bot.models.contact import Contact
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService
from apps.call_bot.services.protocols import BatchFetcher
from libs.core.config import CallBotConfig, Settings


def _make_settings() -> Settings:
    return Settings(
        bot_token="x",
        database_url="postgresql://x",
        debug=True,
        call=CallBotConfig(webapp_url=""),
    )


def _make_contact(cid: int = 1) -> Contact:
    now = datetime.now(UTC)
    return Contact.model_validate(
        {"id": cid, "name": f"C{cid}", "created_at": now, "updated_at": now}
    )


def _make_bot_for_install_only() -> MagicMock:
    """Bot whose send_message yields anchor (888) then main (999) for install_main."""
    bot = MagicMock()
    bot.send_message = AsyncMock(
        side_effect=[
            MagicMock(message_id=888),
            MagicMock(message_id=999),
        ]
    )
    bot.delete_message = AsyncMock()
    bot.delete_messages = AsyncMock()
    bot.edit_message_text = AsyncMock()
    bot.pin_chat_message = AsyncMock()
    return bot


def _make_bot_with_legacy_wipe(wipe_id: int = 777) -> MagicMock:
    """Bot whose send_message yields wipe → anchor → main."""
    bot = MagicMock()
    bot.send_message = AsyncMock(
        side_effect=[
            MagicMock(message_id=wipe_id),
            MagicMock(message_id=888),
            MagicMock(message_id=999),
        ]
    )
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


def _service(
    session: RedisTraineeSession,
    bot: MagicMock,
) -> MainMessageService:
    return MainMessageService(session, bot)


async def _run(
    *,
    bot: MagicMock,
    tid: int,
    session: RedisTraineeSession,
    call_state: RedisCallState,
    contacts: list[Contact] | type[BatchExhaustedError] | None = None,
) -> None:
    bs = AsyncMock(spec=BatchFetcher)
    if contacts is BatchExhaustedError:
        bs.load_batch = AsyncMock(side_effect=BatchExhaustedError())
    else:
        contact_list = contacts if isinstance(contacts, list) else [_make_contact(1)]
        cursor = contact_list[-1].id if contact_list else 0
        bs.load_batch = AsyncMock(
            return_value=BatchResult(contacts=contact_list, cursor=cursor)
        )
    main_msg = _service(session, bot)
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = False
    await handle_cmd_start(
        bot=bot,
        telegram_id=tid,
        start_msg_id=10000,
        trainee_session=session,
        call_state=call_state,
        batch_service=bs,
        main_msg=main_msg,
        settings=_make_settings(),
        gate=gate,
        state=AsyncMock(),
    )


# ---------- batch-delete chunking ----------


async def test_batch_delete_no_cleanup_ids_silent(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    bot = _make_bot_for_install_only()
    await _run(bot=bot, tid=111, session=session, call_state=call_state)
    bot.delete_messages.assert_not_called()


async def test_batch_delete_single_chunk_under_100(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    for mid in range(1, 51):
        await session.track_cleanup_msg_id(tid, mid)

    bot = _make_bot_for_install_only()
    await _run(bot=bot, tid=tid, session=session, call_state=call_state)

    assert bot.delete_messages.await_count == 1
    bot.delete_messages.assert_awaited_with(tid, list(range(1, 51)))


async def test_batch_delete_chunked_at_100_and_remainder(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    for mid in range(1, 251):
        await session.track_cleanup_msg_id(tid, mid)

    bot = _make_bot_for_install_only()
    await _run(bot=bot, tid=tid, session=session, call_state=call_state)

    assert bot.delete_messages.await_count == 3
    bot.delete_messages.assert_any_await(tid, list(range(1, 101)))
    bot.delete_messages.assert_any_await(tid, list(range(101, 201)))
    bot.delete_messages.assert_any_await(tid, list(range(201, 251)))


async def test_batch_delete_exactly_100(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    for mid in range(1, 101):
        await session.track_cleanup_msg_id(tid, mid)

    bot = _make_bot_for_install_only()
    await _run(bot=bot, tid=tid, session=session, call_state=call_state)

    assert bot.delete_messages.await_count == 1


async def test_batch_delete_clears_cleanup_list_after(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    for mid in [10, 20]:
        await session.track_cleanup_msg_id(tid, mid)

    bot = _make_bot_for_install_only()
    await _run(bot=bot, tid=tid, session=session, call_state=call_state)

    # After cleanup + install, the list contains ONLY the new (anchor, main).
    assert await session.get_cleanup_msg_ids(tid) == [888, 999]


async def test_batch_delete_suppresses_telegram_bad_request(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    await session.track_cleanup_msg_id(tid, 1)
    bot = _make_bot_for_install_only()
    bot.delete_messages.side_effect = TelegramBadRequest(
        method=MagicMock(),
        message="message can't be deleted",
    )

    # Must NOT raise.
    await _run(bot=bot, tid=tid, session=session, call_state=call_state)
    assert await session.get_cleanup_msg_ids(tid) == [888, 999]


async def test_batch_delete_suppresses_telegram_not_found(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    await session.track_cleanup_msg_id(tid, 1)
    bot = _make_bot_for_install_only()
    bot.delete_messages.side_effect = TelegramNotFound(
        method=MagicMock(),
        message="not found",
    )

    await _run(bot=bot, tid=tid, session=session, call_state=call_state)
    assert await session.get_cleanup_msg_ids(tid) == [888, 999]


# ---------- drain legacy + ReplyKeyboardRemove ----------


async def test_drain_legacy_when_present_deletes_anchor_and_sends_remove(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    # Simulate S5b leftover: legacy anchor field is set in Redis directly.
    await session._redis.hset(  # type: ignore[misc]
        f"call:session:{tid}",
        "keyboard_anchor_msg_id",
        "555",
    )

    bot = _make_bot_with_legacy_wipe(wipe_id=777)
    await _run(bot=bot, tid=tid, session=session, call_state=call_state)

    bot.delete_message.assert_any_await(tid, 555)
    # The wipe send: 3 sends total (wipe + anchor + main).
    assert bot.send_message.await_count == 3
    # First call is the ReplyKeyboardRemove wipe.
    first_call = bot.send_message.await_args_list[0]
    assert isinstance(first_call.kwargs.get("reply_markup"), ReplyKeyboardRemove)
    # Wipe id tracked for next /start (along with anchor + main).
    assert await session.get_cleanup_msg_ids(tid) == [777, 888, 999]


async def test_drain_legacy_absent_no_wipe(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    bot = _make_bot_for_install_only()  # only anchor + main = 2 sends
    await _run(bot=bot, tid=tid, session=session, call_state=call_state)
    assert bot.send_message.await_count == 2
    assert bot.delete_message.await_count == 0


async def test_drain_legacy_delete_message_failure_suppressed(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    await session._redis.hset(  # type: ignore[misc]
        f"call:session:{tid}",
        "keyboard_anchor_msg_id",
        "555",
    )
    bot = _make_bot_with_legacy_wipe()
    bot.delete_message.side_effect = TelegramBadRequest(
        method=MagicMock(),
        message="message to delete not found",
    )

    # Must NOT raise; wipe + install still runs.
    await _run(bot=bot, tid=tid, session=session, call_state=call_state)
    assert bot.send_message.await_count == 3


# ---------- combined: cleanup + legacy + install ----------


async def test_drain_legacy_and_cleanup_combined(
    session: RedisTraineeSession, call_state: RedisCallState
) -> None:
    tid = 111
    # Both legacy field AND cleanup_msg_ids set.
    await session._redis.hset(  # type: ignore[misc]
        f"call:session:{tid}",
        "keyboard_anchor_msg_id",
        "555",
    )
    for mid in [10, 20, 30]:
        await session.track_cleanup_msg_id(tid, mid)

    bot = _make_bot_with_legacy_wipe()
    await _run(bot=bot, tid=tid, session=session, call_state=call_state)

    # 1) legacy anchor 555 deleted
    bot.delete_message.assert_any_await(tid, 555)
    # 2) batch-delete called for the tracked ids
    bot.delete_messages.assert_any_await(tid, [10, 20, 30])
    # 3) wipe + anchor + main sent
    assert bot.send_message.await_count == 3
    # 4) final cleanup list contains exactly wipe, anchor, main
    assert await session.get_cleanup_msg_ids(tid) == [777, 888, 999]


# ---------- property-based: chunking invariants ----------


@given(
    n=st.integers(min_value=1, max_value=300),
)
@settings(
    max_examples=30,
    suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow],
    deadline=None,
)
async def test_batch_delete_chunks_at_most_100_property(
    session: RedisTraineeSession,
    call_state: RedisCallState,
    n: int,
) -> None:
    """For ANY n in [1, 300]: each delete_messages call has ≤100 ids,
    every tracked id appears in exactly one chunk, total chunks = ceil(n/100)."""
    tid = 999_000 + n
    for mid in range(1, n + 1):
        await session.track_cleanup_msg_id(tid, mid)

    bot = _make_bot_for_install_only()
    await _run(bot=bot, tid=tid, session=session, call_state=call_state)

    expected_chunks = -(-n // 100)  # ceil division
    assert bot.delete_messages.await_count == expected_chunks
    seen: list[int] = []
    for call_ in bot.delete_messages.await_args_list:
        chunk = call_.args[1]
        assert len(chunk) <= 100
        seen.extend(chunk)
    assert seen == list(range(1, n + 1))
