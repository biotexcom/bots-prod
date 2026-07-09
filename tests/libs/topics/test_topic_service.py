from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from fakeredis.aioredis import FakeRedis

from libs.topics.topic_service import FileRef, TopicService
from tests.mock_server import MockBot

GROUP_ID = -1001234567890


@pytest_asyncio.fixture
async def redis_client() -> AsyncIterator[FakeRedis]:
    r = FakeRedis(decode_responses=True)
    yield r
    await r.aclose()


@pytest_asyncio.fixture
async def mock_bot() -> AsyncIterator[MockBot]:
    async with MockBot() as mock:
        yield mock


async def test_ensure_personal_topic_creates_once(
    redis_client: FakeRedis, mock_bot: MockBot
) -> None:
    svc = TopicService(mock_bot.bot, redis_client)
    t1 = await svc.ensure_personal_topic(
        group_id=GROUP_ID, key="send:1", name="Karimova 25 May"
    )
    t2 = await svc.ensure_personal_topic(
        group_id=GROUP_ID, key="send:1", name="Karimova 25 May"
    )
    assert t1 == t2  # second call returns the cached thread, no duplicate create


async def test_ensure_personal_topic_threads_icon(
    redis_client: FakeRedis, mock_bot: MockBot
) -> None:
    # fix-2 §4.12: the program icon reaches createForumTopic.
    svc = TopicService(mock_bot.bot, redis_client)
    await svc.ensure_personal_topic(
        group_id=GROUP_ID,
        key="send:ic",
        name="X",
        icon_custom_emoji_id="5377675010259297233",
    )
    reqs = mock_bot.tracker.get_create_forum_topic_requests()
    assert reqs[-1].data.get("icon_custom_emoji_id") == "5377675010259297233"


async def test_delete_topic_handles_already_gone(
    redis_client: FakeRedis, mock_bot: MockBot
) -> None:
    svc = TopicService(mock_bot.bot, redis_client)
    tid = await svc.ensure_personal_topic(group_id=GROUP_ID, key="send:2", name="x")
    assert await svc.delete_topic(group_id=GROUP_ID, thread_id=tid) is True
    # second delete → mock raises "thread not found" → treated as already-deleted
    assert await svc.delete_topic(group_id=GROUP_ID, thread_id=tid) is True


def test_is_thread_gone_is_public() -> None:
    from libs.topics.topic_service import is_thread_gone

    exc = TelegramBadRequest(
        method=MagicMock(), message="Bad Request: message thread not found"
    )
    assert is_thread_gone(exc) is True


@pytest.mark.parametrize(
    "exc",
    [
        TelegramBadRequest(
            method=MagicMock(), message="Bad Request: CHAT_ADMIN_REQUIRED"
        ),
        # kicked / lost rights raises 403, NOT BadRequest — the docstring's
        # "keep the mark, retry" case; must be caught, not propagated.
        TelegramForbiddenError(method=MagicMock(), message="Forbidden: bot was kicked"),
    ],
)
async def test_delete_topic_real_failure_keeps_mark(
    redis_client: FakeRedis,
    mock_bot: MockBot,
    monkeypatch: pytest.MonkeyPatch,
    exc: Exception,
) -> None:
    svc = TopicService(mock_bot.bot, redis_client)
    tid = await svc.ensure_personal_topic(group_id=GROUP_ID, key="send:f", name="x")

    async def boom(*a: object, **k: object) -> None:
        raise exc

    monkeypatch.setattr(mock_bot.bot, "delete_forum_topic", boom)
    # a non-thread-gone failure → False so the caller KEEPS the mark + retries
    assert await svc.delete_topic(group_id=GROUP_ID, thread_id=tid) is False


async def test_sweep_keeps_mark_when_delete_fails(
    redis_client: FakeRedis, mock_bot: MockBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    svc = TopicService(mock_bot.bot, redis_client)
    tid = await svc.ensure_personal_topic(group_id=GROUP_ID, key="send:x", name="x")

    async def boom(*a: object, **k: object) -> None:
        raise TelegramForbiddenError(
            method=MagicMock(), message="Forbidden: bot was kicked"
        )

    monkeypatch.setattr(mock_bot.bot, "delete_forum_topic", boom)
    source = _FakeSource(
        [
            OverdueTopic(
                group_id=GROUP_ID, thread_id=tid, key="send:x", is_deletable=True
            )
        ]
    )
    deleted = await svc.sweep(source, now=datetime(2026, 6, 25, 12))
    assert deleted == 0  # delete failed → not counted
    # mark (thread cache) is KEPT so the next sweep retries
    assert await redis_client.get(svc._thread_key(GROUP_ID, "send:x")) is not None


async def test_ensure_personal_topic_race_returns_winner_thread(
    redis_client: FakeRedis, mock_bot: MockBot
) -> None:
    svc = TopicService(mock_bot.bot, redis_client)
    # simulate a concurrent create: lock already held + the winner's thread write
    # already landed → the loser must return the existing thread, never create.
    await redis_client.set(svc._lock_key(GROUP_ID, "send:r"), "1")
    await redis_client.set(svc._thread_key(GROUP_ID, "send:r"), "777")
    got = await svc.ensure_personal_topic(group_id=GROUP_ID, key="send:r", name="x")
    assert got == 777


async def test_ensure_personal_topic_race_lost_falls_back_to_create(
    redis_client: FakeRedis, mock_bot: MockBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    import libs.topics.topic_service as ts

    monkeypatch.setattr(ts, "_RACE_POLL_INTERVAL", 0.0)
    monkeypatch.setattr(ts, "_RACE_POLL_ATTEMPTS", 2)
    svc = TopicService(mock_bot.bot, redis_client)
    # lock held but the winner never writes a thread → after polling, create.
    await redis_client.set(svc._lock_key(GROUP_ID, "send:r2"), "1")
    got = await svc.ensure_personal_topic(group_id=GROUP_ID, key="send:r2", name="x")
    assert isinstance(got, int)
    assert await redis_client.get(svc._thread_key(GROUP_ID, "send:r2")) == str(got)


async def test_bootstrap_board_renames_general(
    redis_client: FakeRedis, mock_bot: MockBot
) -> None:
    # item 13: bootstrap RENAMES the built-in General topic to the board name and
    # returns thread 1 — the board lives in General (no separate board topic).
    from tests.mock_server.chat_state import GENERAL_THREAD_ID

    svc = TopicService(mock_bot.bot, redis_client)
    board = await svc.bootstrap_board(group_id=GROUP_ID, board_name="🧪 Analyses")

    assert board == GENERAL_THREAD_ID
    general = mock_bot.chat_state.get_forum_topic(GROUP_ID, GENERAL_THREAD_ID)
    assert general is not None and general.name == "🧪 Analyses"


async def test_bootstrap_board_swallows_not_modified(
    redis_client: FakeRedis,
) -> None:
    # Every boot after the first renames General to the SAME name — Telegram
    # 400s a no-change edit. The noop must not abort the caller's bootstrap
    # (it would skip the header re-post behind one isolation catch).
    bot = AsyncMock()
    bot.edit_general_forum_topic.side_effect = TelegramBadRequest(
        method=MagicMock(), message="Bad Request: TOPIC_NOT_MODIFIED"
    )
    svc = TopicService(bot, redis_client)
    board = await svc.bootstrap_board(group_id=GROUP_ID, board_name="🧪 Analyses")
    assert board == 1  # GENERAL_THREAD_ID — the noop is benign


async def test_bootstrap_board_reraises_real_bad_request(
    redis_client: FakeRedis,
) -> None:
    # A REAL failure (not the benign noop) must reach the caller's isolation
    # catch so it lands in the error topic — never silently swallowed here.
    bot = AsyncMock()
    bot.edit_general_forum_topic.side_effect = TelegramBadRequest(
        method=MagicMock(), message="Bad Request: chat is not a forum"
    )
    svc = TopicService(bot, redis_client)
    with pytest.raises(TelegramBadRequest):
        await svc.bootstrap_board(group_id=GROUP_ID, board_name="🧪 Analyses")


async def test_arm_delete_timer_sets_marker_with_ttl(
    redis_client: FakeRedis, mock_bot: MockBot
) -> None:
    svc = TopicService(mock_bot.bot, redis_client)
    await svc.arm_delete_timer(group_id=GROUP_ID, key="send:t", seconds=60)
    marker = f"topic:dueat:{GROUP_ID}:send:t"
    assert await redis_client.get(marker) == "1"
    ttl = await redis_client.ttl(marker)
    assert 0 < ttl <= 60


async def test_rebuild_skips_stale_file_without_crashing(
    redis_client: FakeRedis, mock_bot: MockBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    svc = TopicService(mock_bot.bot, redis_client)
    tid = await svc.ensure_personal_topic(group_id=GROUP_ID, key="send:3", name="x")
    # one good, one stale: stale send_document raises, must NOT crash the rebuild
    calls = {"n": 0}
    real = mock_bot.bot.send_document

    async def flaky(*a: Any, **k: Any) -> Any:
        calls["n"] += 1
        if calls["n"] == 1:
            raise TelegramBadRequest(
                method=MagicMock(), message="Bad Request: wrong file identifier"
            )
        return await real(*a, **k)

    monkeypatch.setattr(mock_bot.bot, "send_document", flaky)
    await svc.rebuild_from_files(
        group_id=GROUP_ID,
        thread_id=tid,
        files=[FileRef("stale", "document", "a"), FileRef("ok", "document", "b")],
    )
    assert calls["n"] == 2  # both attempted; stale handled


# ---- MED0 D6: sweep ------------------------------------------------------------

from datetime import datetime  # noqa: E402

from libs.topics.topic_service import OverdueTopic  # noqa: E402


class _FakeSource:
    def __init__(self, items: list[OverdueTopic]) -> None:
        self._items = items

    async def overdue(self, now: datetime) -> list[OverdueTopic]:
        return self._items


async def test_sweep_deletes_only_deletable(
    redis_client: FakeRedis, mock_bot: MockBot
) -> None:
    svc = TopicService(mock_bot.bot, redis_client)
    keep = await svc.ensure_personal_topic(
        group_id=GROUP_ID, key="send:open", name="open"
    )
    drop = await svc.ensure_personal_topic(
        group_id=GROUP_ID, key="send:done", name="done"
    )
    source = _FakeSource(
        [
            OverdueTopic(
                group_id=GROUP_ID, thread_id=keep, key="send:open", is_deletable=False
            ),
            OverdueTopic(
                group_id=GROUP_ID, thread_id=drop, key="send:done", is_deletable=True
            ),
        ]
    )
    deleted = await svc.sweep(source, now=datetime(2026, 6, 25, 12))
    assert deleted == 1
    # the kept (round still open) topic is untouched
    assert await redis_client.get(svc._thread_key(GROUP_ID, "send:open")) is not None
    # the deleted topic's thread cache is cleared
    assert await redis_client.get(svc._thread_key(GROUP_ID, "send:done")) is None


async def test_sweep_invokes_on_deleted_per_deletion(
    redis_client: FakeRedis, mock_bot: MockBot
) -> None:
    svc = TopicService(mock_bot.bot, redis_client)
    tid = await svc.ensure_personal_topic(group_id=GROUP_ID, key="send:1", name="x")
    source = _FakeSource(
        [
            OverdueTopic(
                group_id=GROUP_ID, thread_id=tid, key="send:1", is_deletable=True
            )
        ]
    )
    seen: list[str] = []

    async def cb(item: OverdueTopic) -> None:
        seen.append(item.key)

    n = await svc.sweep(source, now=datetime(2026, 6, 25, 12), on_deleted=cb)
    assert n == 1
    assert seen == ["send:1"]


async def test_sweep_no_callback_when_not_deletable(
    redis_client: FakeRedis, mock_bot: MockBot
) -> None:
    svc = TopicService(mock_bot.bot, redis_client)
    source = _FakeSource(
        [OverdueTopic(group_id=GROUP_ID, thread_id=7, key="send:1", is_deletable=False)]
    )
    seen: list[str] = []

    async def cb(item: OverdueTopic) -> None:
        seen.append(item.key)

    await svc.sweep(source, now=datetime(2026, 6, 25, 12), on_deleted=cb)
    assert seen == []


async def test_forget_thread_clears_cache(
    redis_client: FakeRedis, mock_bot: MockBot
) -> None:
    svc = TopicService(mock_bot.bot, redis_client)
    await svc.ensure_personal_topic(group_id=GROUP_ID, key="send:9", name="x")
    assert await redis_client.get(svc._thread_key(GROUP_ID, "send:9")) is not None
    await svc.forget_thread(group_id=GROUP_ID, key="send:9")
    assert await redis_client.get(svc._thread_key(GROUP_ID, "send:9")) is None
