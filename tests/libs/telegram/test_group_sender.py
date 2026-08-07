"""GroupSender — per-chat FIFO queue over the bot (fix-1 §4.1)."""

import asyncio
from collections.abc import AsyncIterator
from typing import cast
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter
from aiogram.types import ReplyParameters

from libs.telegram.group_sender import DEDUP_CACHE_MAX, GroupSender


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
async def sender(bot: AsyncMock, clock: FakeClock) -> AsyncIterator[GroupSender]:
    async def instant_sleep(seconds: float) -> None:
        clock.now += seconds  # advance virtual time instead of waiting

    s = GroupSender(bot, clock=clock, sleeper=instant_sleep)
    yield s
    await s.stop()


async def test_send_returns_the_sent_message(
    sender: GroupSender, bot: AsyncMock
) -> None:
    msg = await sender.send_message(-100, message_thread_id=5, text="hi")
    assert msg.message_id == 7
    bot.send_message.assert_awaited_once_with(
        chat_id=-100,
        message_thread_id=5,
        text="hi",
        parse_mode=None,
        reply_markup=None,
        reply_parameters=None,
    )


async def test_fifo_order_within_a_chat(sender: GroupSender, bot: AsyncMock) -> None:
    order: list[str] = []

    async def record(**kwargs: object) -> MagicMock:
        order.append(cast(str, kwargs["text"]))
        return MagicMock(message_id=1)

    bot.send_message.side_effect = record
    await asyncio.gather(
        sender.send_message(-100, message_thread_id=1, text="a"),
        sender.send_message(-100, message_thread_id=1, text="b"),
        sender.send_message(-100, message_thread_id=1, text="c"),
    )
    assert order == ["a", "b", "c"]


async def test_bad_request_reraises_to_the_caller(
    sender: GroupSender, bot: AsyncMock
) -> None:
    bot.edit_message_text.side_effect = TelegramBadRequest(
        method=None,  # type: ignore[arg-type]
        message="Bad Request: message to edit not found",
    )
    with pytest.raises(TelegramBadRequest):
        await sender.edit_message_text(-100, 9, "x")


async def test_stop_drains_pending_items(bot: AsyncMock, clock: FakeClock) -> None:
    async def instant_sleep(seconds: float) -> None:
        clock.now += seconds

    s = GroupSender(bot, clock=clock, sleeper=instant_sleep)
    fut = asyncio.ensure_future(s.send_message(-100, message_thread_id=1, text="last"))
    await s.stop()
    assert (await fut).message_id == 7


async def test_pacing_caps_at_18_actions_per_minute(
    bot: AsyncMock, clock: FakeClock
) -> None:
    sleeps: list[float] = []

    async def recording_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        clock.now += seconds

    s = GroupSender(bot, clock=clock, sleeper=recording_sleep)
    for i in range(18):
        await s.send_message(-100, message_thread_id=1, text=f"m{i}")
    assert not sleeps, "the first 18 actions in one minute must NOT be paced"
    await s.send_message(-100, message_thread_id=1, text="m18")
    # the 19th crosses the 18/min cap → it waits out the rest of the window
    assert sleeps == [60.0], "action 19 waits the full window (no earlier action slept)"
    await s.stop()


async def test_large_retry_after_halves_the_drain_rate(
    bot: AsyncMock, clock: FakeClock
) -> None:
    # retry_after >= LARGE_RETRY_AFTER_S (10) drops the cap to 9/min for a minute —
    # so the 10th action in that window waits (it would not at the normal 18 cap).
    sleeps: list[float] = []

    async def recording_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        clock.now += seconds

    bot.send_message.side_effect = [
        TelegramRetryAfter(method=None, message="flood", retry_after=10),  # type: ignore[arg-type]
        *[MagicMock(message_id=i) for i in range(20)],
    ]
    s = GroupSender(bot, clock=clock, sleeper=recording_sleep)
    await s.send_message(-100, message_thread_id=1, text="m0")  # trips the 429 → halves
    sleeps.clear()  # drop the retry_after sleep; watch only pacing from here
    for i in range(1, 9):  # m1..m8 fill the 9-slot window (m0 already counts as 1)
        await s.send_message(-100, message_thread_id=1, text=f"m{i}")
    assert not sleeps, "9 actions fit the halved window"
    await s.send_message(-100, message_thread_id=1, text="m9")  # the 10th must wait
    assert sleeps, "with the drain rate halved to 9, the 10th action waits"
    await s.stop()


async def test_small_retry_after_does_not_halve(
    bot: AsyncMock, clock: FakeClock
) -> None:
    # retry_after below the threshold pauses but keeps the full 18/min cap.
    sleeps: list[float] = []

    async def recording_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        clock.now += seconds

    bot.send_message.side_effect = [
        TelegramRetryAfter(method=None, message="flood", retry_after=9),  # type: ignore[arg-type]
        *[MagicMock(message_id=i) for i in range(20)],
    ]
    s = GroupSender(bot, clock=clock, sleeper=recording_sleep)
    await s.send_message(-100, message_thread_id=1, text="m0")  # 429 < 10 → NO halving
    sleeps.clear()
    for i in range(1, 10):  # m1..m9 — 10 total, still under the un-halved 18 cap
        await s.send_message(-100, message_thread_id=1, text=f"m{i}")
    assert not sleeps, "the 18/min cap is intact — 10 actions do not pace"
    await s.stop()


async def test_retry_after_pauses_and_retries_transparently(
    bot: AsyncMock, clock: FakeClock
) -> None:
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


async def test_same_message_edits_are_spaced(bot: AsyncMock, clock: FakeClock) -> None:
    sleeps: list[float] = []

    async def recording_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        clock.now += seconds

    s = GroupSender(bot, clock=clock, sleeper=recording_sleep)
    await s.edit_message_text(-100, 9, "v1")
    await s.edit_message_text(-100, 9, "v2")  # same message — must be spaced
    assert any(s_ >= 1.0 for s_ in sleeps)
    await s.stop()


async def test_noop_edit_is_suppressed_locally(
    sender: GroupSender, bot: AsyncMock
) -> None:
    await sender.edit_message_text(-100, 9, "same")
    await sender.edit_message_text(-100, 9, "same")  # identical — never sent
    assert bot.edit_message_text.await_count == 1


async def test_a_photo_carrying_rich_edit_never_crashes_the_dedup_hash(
    sender: GroupSender, bot: AsyncMock
) -> None:
    """Live 2026-08-07 (fix 6, owner's run): a rich card WITH a photo block
    carries aiogram's `Default` sentinel inside `InputMediaPhoto` — a plain
    `model_dump_json()` on it raises PydanticSerializationError, which killed
    EVERY card repaint and outcome reply on the stand. The dedup hash must
    swallow the sentinel (exclude unset fields), and an identical repaint must
    still coalesce."""
    from aiogram.types import (
        InputMediaPhoto,
        InputRichBlockParagraph,
        InputRichBlockPhoto,
        InputRichMessage,
    )

    tree = InputRichMessage(
        blocks=[
            InputRichBlockPhoto(photo=InputMediaPhoto(media="passport-file-id")),
            InputRichBlockParagraph(text="👤 Majidova Muslima Rajab Qizi"),
        ]
    )
    await sender.edit_message_text(-100, 9, rich_message=tree)  # must not raise
    await sender.edit_message_text(-100, 9, rich_message=tree)  # identical — deduped
    assert bot.edit_message_text.await_count == 1


async def test_newer_edit_coalesces_the_waiting_one(
    bot: AsyncMock, clock: FakeClock
) -> None:
    release = asyncio.Event()

    async def slow_first_call(**kwargs: object) -> MagicMock:
        await release.wait()
        return MagicMock(message_id=1)

    bot.send_message.side_effect = slow_first_call
    bot.edit_message_text.return_value = MagicMock()

    async def instant_sleep(seconds: float) -> None:
        clock.now += seconds

    s = GroupSender(bot, clock=clock, sleeper=instant_sleep)
    blocker = asyncio.ensure_future(
        s.send_message(-100, message_thread_id=1, text="blocker")
    )
    await asyncio.sleep(0)  # let the worker pick up the blocker
    e1 = asyncio.ensure_future(s.edit_message_text(-100, 9, "v1"))
    await asyncio.sleep(0)
    e2 = asyncio.ensure_future(s.edit_message_text(-100, 9, "v2"))
    await asyncio.sleep(0)
    release.set()
    await asyncio.gather(blocker, e1, e2)
    # v1 was superseded while waiting; only v2 reached Telegram
    assert bot.edit_message_text.await_count == 1
    assert bot.edit_message_text.call_args.kwargs["text"] == "v2"
    await s.stop()


async def test_sends_never_coalesce(sender: GroupSender, bot: AsyncMock) -> None:
    await sender.send_message(-100, message_thread_id=1, text="a")
    await sender.send_message(-100, message_thread_id=1, text="a")
    assert bot.send_message.await_count == 2


async def test_send_message_passes_reply_parameters(
    sender: GroupSender, bot: AsyncMock
) -> None:
    rp = ReplyParameters(message_id=42, allow_sending_without_reply=True)
    await sender.send_message(-100, message_thread_id=7, text="📥", reply_parameters=rp)
    assert bot.send_message.call_args.kwargs["reply_parameters"] is rp


async def test_file_sends_pass_keyboard_and_reply_parameters(
    sender: GroupSender, bot: AsyncMock
) -> None:
    # F2-53: a single-file confirm carries the blue button ON the file, and an
    # anchored confirm quotes its target — both must reach the wire call.
    rp = ReplyParameters(message_id=42, allow_sending_without_reply=True)
    kb = MagicMock()
    await sender.send_document(
        -100, "d1", message_thread_id=7, reply_markup=kb, reply_parameters=rp
    )
    await sender.send_video(
        -100, "v1", message_thread_id=7, reply_markup=kb, reply_parameters=rp
    )
    for call in (bot.send_document.await_args, bot.send_video.await_args):
        assert call.kwargs["reply_markup"] is kb
        assert call.kwargs["reply_parameters"] is rp


async def test_send_media_group_passes_reply_parameters(
    sender: GroupSender, bot: AsyncMock
) -> None:
    from aiogram.types import InputMediaDocument

    bot.send_media_group.return_value = [MagicMock(message_id=11)]
    rp = ReplyParameters(message_id=42, allow_sending_without_reply=True)
    await sender.send_media_group(
        -100, [InputMediaDocument(media="a")], message_thread_id=7, reply_parameters=rp
    )
    assert bot.send_media_group.await_args.kwargs["reply_parameters"] is rp


async def test_dedup_dicts_capped_at_512(sender: GroupSender, bot: AsyncMock) -> None:
    for i in range(DEDUP_CACHE_MAX + 1):
        await sender.edit_message_text(-100, i, f"t{i}")
    assert len(sender._last_content) == DEDUP_CACHE_MAX
    assert len(sender._last_edit_at) == DEDUP_CACHE_MAX
    assert (-100, 0) not in sender._last_content  # oldest evicted


async def test_dedup_still_suppresses_within_window(
    sender: GroupSender, bot: AsyncMock
) -> None:
    await sender.edit_message_text(-100, 1, "same")
    await sender.edit_message_text(-100, 1, "same")  # no-op dropped locally
    assert bot.edit_message_text.await_count == 1


@pytest.mark.parametrize(
    ("given", "sent"),
    [(1, None), (5, 5), (16, 16)],
    ids=["general_1_to_none", "real_topic_5", "real_topic_16"],
)
async def test_general_sentinel_1_goes_out_as_none(
    sender: GroupSender, bot: AsyncMock, given: int, sent: int | None
) -> None:
    # F-2A-1: Telegram's General has no thread id — the sentinel 1 must leave as
    # message_thread_id=None (real API rejects an explicit 1). Real ids pass through.
    bot.send_photo.return_value = MagicMock(message_id=8)
    await sender.send_message(-100, message_thread_id=given, text="x")
    assert bot.send_message.await_args.kwargs["message_thread_id"] == sent
    await sender.send_photo(-100, message_thread_id=given, photo="p", caption=None)
    assert bot.send_photo.await_args.kwargs["message_thread_id"] == sent


async def test_send_media_group_paces_and_translates_sentinel(
    sender: GroupSender, bot: AsyncMock
) -> None:
    from aiogram.types import InputMediaDocument

    bot.send_media_group.return_value = [
        MagicMock(message_id=11),
        MagicMock(message_id=12),
    ]
    media = [InputMediaDocument(media="a"), InputMediaDocument(media="b")]
    msgs = await sender.send_media_group(-100, media, message_thread_id=1)
    assert [m.message_id for m in msgs] == [11, 12]
    assert bot.send_media_group.await_args.kwargs["message_thread_id"] is None


def test_every_wire_send_translates_the_general_sentinel() -> None:
    # Drift-lock: every wire-send method must route message_thread_id through
    # _general_to_none, or the General myth (thread 1) resurrects on that path.
    # SIX since queue №10 added `send_rich_message` (the lab checklist card).
    import inspect

    from libs.telegram import group_sender

    src = inspect.getsource(group_sender)
    assert src.count("message_thread_id=self._general_to_none(message_thread_id)") == 6
