"""GroupSender — per-chat FIFO queue over the bot (fix-1 §4.1)."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter

from libs.telegram.group_sender import GroupSender


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def bot() -> AsyncMock:
    b = AsyncMock(spec=Bot)
    b.send_message.return_value = MagicMock(message_id=7)
    return b


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest_asyncio.fixture
async def sender(bot: AsyncMock, clock: FakeClock):
    async def instant_sleep(seconds: float) -> None:
        clock.now += seconds  # advance virtual time instead of waiting

    s = GroupSender(bot, clock=clock, sleeper=instant_sleep)
    yield s
    await s.stop()


async def test_send_returns_the_sent_message(sender, bot) -> None:
    msg = await sender.send_message(-100, message_thread_id=5, text="hi")
    assert msg.message_id == 7
    bot.send_message.assert_awaited_once_with(
        chat_id=-100,
        message_thread_id=5,
        text="hi",
        parse_mode=None,
        reply_markup=None,
    )


async def test_fifo_order_within_a_chat(sender, bot) -> None:
    order: list[str] = []

    async def record(**kwargs) -> MagicMock:
        order.append(kwargs["text"])
        return MagicMock(message_id=1)

    bot.send_message.side_effect = record
    await asyncio.gather(
        sender.send_message(-100, message_thread_id=1, text="a"),
        sender.send_message(-100, message_thread_id=1, text="b"),
        sender.send_message(-100, message_thread_id=1, text="c"),
    )
    assert order == ["a", "b", "c"]


async def test_bad_request_reraises_to_the_caller(sender, bot) -> None:
    bot.edit_message_text.side_effect = TelegramBadRequest(
        method=None,  # type: ignore[arg-type]
        message="Bad Request: message to edit not found",
    )
    with pytest.raises(TelegramBadRequest):
        await sender.edit_message_text(-100, 9, "x")


async def test_stop_drains_pending_items(bot, clock) -> None:
    async def instant_sleep(seconds: float) -> None:
        clock.now += seconds

    s = GroupSender(bot, clock=clock, sleeper=instant_sleep)
    fut = asyncio.ensure_future(
        s.send_message(-100, message_thread_id=1, text="last")
    )
    await s.stop()
    assert (await fut).message_id == 7


async def test_pacing_caps_at_18_actions_per_minute(bot, clock) -> None:
    sleeps: list[float] = []

    async def recording_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        clock.now += seconds

    s = GroupSender(bot, clock=clock, sleeper=recording_sleep)
    for i in range(19):
        await s.send_message(-100, message_thread_id=1, text=f"m{i}")
    # the 19th action must have waited for the window to free up
    assert sleeps, "action 19 within one minute must sleep"
    await s.stop()


async def test_retry_after_pauses_and_retries_transparently(bot, clock) -> None:
    sleeps: list[float] = []

    async def recording_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        clock.now += seconds

    bot.send_message.side_effect = [
        TelegramRetryAfter(method=None, message="flood", retry_after=34),  # type: ignore[arg-type]
        MagicMock(message_id=42),
    ]
    s = GroupSender(bot, clock=clock, sleeper=recording_sleep)
    msg = await s.send_message(-100, message_thread_id=1, text="x")
    assert msg.message_id == 42  # delivered after the pause, no exception
    assert 34 in sleeps
    await s.stop()


async def test_same_message_edits_are_spaced(bot, clock) -> None:
    sleeps: list[float] = []

    async def recording_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        clock.now += seconds

    s = GroupSender(bot, clock=clock, sleeper=recording_sleep)
    await s.edit_message_text(-100, 9, "v1")
    await s.edit_message_text(-100, 9, "v2")  # same message — must be spaced
    assert any(s_ >= 1.0 for s_ in sleeps)
    await s.stop()
