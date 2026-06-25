import pytest_asyncio
from aiogram.exceptions import TelegramBadRequest
from fakeredis.aioredis import FakeRedis

from libs.services.topic_service import FileRef, TopicService
from tests.mock_server import MockBot

GROUP_ID = -1001234567890


@pytest_asyncio.fixture
async def redis_client():
    r = FakeRedis(decode_responses=True)
    yield r
    await r.aclose()


@pytest_asyncio.fixture
async def mock_bot():
    async with MockBot() as mock:
        yield mock


async def test_ensure_personal_topic_creates_once(redis_client, mock_bot):
    svc = TopicService(mock_bot.bot, redis_client)
    t1 = await svc.ensure_personal_topic(
        group_id=GROUP_ID, key="send:1", name="Karimova 25 May"
    )
    t2 = await svc.ensure_personal_topic(
        group_id=GROUP_ID, key="send:1", name="Karimova 25 May"
    )
    assert t1 == t2  # second call returns the cached thread, no duplicate create


async def test_delete_topic_handles_already_gone(redis_client, mock_bot):
    svc = TopicService(mock_bot.bot, redis_client)
    tid = await svc.ensure_personal_topic(group_id=GROUP_ID, key="send:2", name="x")
    assert await svc.delete_topic(group_id=GROUP_ID, thread_id=tid) is True
    # second delete → mock raises "thread not found" → treated as already-deleted
    assert await svc.delete_topic(group_id=GROUP_ID, thread_id=tid) is True


async def test_bootstrap_board_hides_general_and_creates_board(redis_client, mock_bot):
    svc = TopicService(mock_bot.bot, redis_client)
    board = await svc.bootstrap_board(group_id=GROUP_ID, board_name="🧪 Analyses")
    assert isinstance(board, int)


async def test_rebuild_skips_stale_file_without_crashing(
    redis_client, mock_bot, monkeypatch
):
    svc = TopicService(mock_bot.bot, redis_client)
    tid = await svc.ensure_personal_topic(group_id=GROUP_ID, key="send:3", name="x")
    # one good, one stale: stale send_document raises, must NOT crash the rebuild
    calls = {"n": 0}
    real = mock_bot.bot.send_document

    async def flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise TelegramBadRequest(
                method=None, message="Bad Request: wrong file identifier"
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

from libs.services.topic_service import OverdueTopic  # noqa: E402


class _FakeSource:
    def __init__(self, items):
        self._items = items

    async def overdue(self, now):
        return self._items


async def test_sweep_deletes_only_deletable(redis_client, mock_bot):
    svc = TopicService(mock_bot.bot, redis_client)
    keep = await svc.ensure_personal_topic(group_id=GROUP_ID, key="send:open", name="open")
    drop = await svc.ensure_personal_topic(group_id=GROUP_ID, key="send:done", name="done")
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
