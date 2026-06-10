# tests/libs/services/test_redis_session_store.py
from __future__ import annotations

from fakeredis.aioredis import FakeRedis

from libs.services.redis_session_store import RedisSessionStore, _TTL


def _store() -> tuple[RedisSessionStore, FakeRedis]:
    r = FakeRedis(decode_responses=True)
    return RedisSessionStore(r, surface="norm"), r


async def test_append_load_roundtrip() -> None:
    store, _ = _store()
    key = {"project_key": "ignored", "session_id": "sid-1"}
    entries = [{"type": "user", "uuid": "u1"}, {"type": "assistant", "uuid": "u2"}]
    await store.append(key, entries)
    assert await store.load(key) == entries


async def test_load_never_written_returns_none() -> None:
    store, _ = _store()
    assert await store.load({"project_key": "x", "session_id": "nope"}) is None


async def test_append_sets_and_refreshes_ttl() -> None:
    store, r = _store()
    key = {"project_key": "x", "session_id": "sid-1"}
    await store.append(key, [{"type": "user"}])
    ttl = await r.ttl("claude:tr:norm:sid-1:-")
    assert 0 < ttl <= _TTL


async def test_subpath_keys_are_separate() -> None:
    store, _ = _store()
    main = {"project_key": "x", "session_id": "sid-1"}
    sub = {"project_key": "x", "session_id": "sid-1", "subpath": "subagents/a-1"}
    await store.append(main, [{"type": "user", "n": 1}])
    await store.append(sub, [{"type": "user", "n": 2}])
    assert await store.load(main) == [{"type": "user", "n": 1}]
    assert await store.load(sub) == [{"type": "user", "n": 2}]


async def test_delete_removes_one_key() -> None:
    store, _ = _store()
    key = {"project_key": "x", "session_id": "sid-1"}
    await store.append(key, [{"type": "user"}])
    await store.delete(key)
    assert await store.load(key) is None


async def test_pointer_set_get_overwrite() -> None:
    store, r = _store()
    assert await store.get_pointer(42) is None
    await store.set_pointer(42, "sid-1")
    assert await store.get_pointer(42) == "sid-1"
    await store.set_pointer(42, "sid-2")  # rotation overwrite (design §2.1)
    assert await store.get_pointer(42) == "sid-2"
    assert 0 < await r.ttl("claude:sid:norm:42") <= _TTL


async def test_clear_deletes_pointer_and_all_transcripts_of_current_sid() -> None:
    store, _ = _store()
    await store.set_pointer(42, "sid-1")
    await store.append({"project_key": "x", "session_id": "sid-1"}, [{"type": "u"}])
    await store.append(
        {"project_key": "x", "session_id": "sid-1", "subpath": "subagents/a"},
        [{"type": "u"}],
    )
    await store.clear(42)
    assert await store.get_pointer(42) is None
    assert await store.load({"project_key": "x", "session_id": "sid-1"}) is None
    assert (
        await store.load(
            {"project_key": "x", "session_id": "sid-1", "subpath": "subagents/a"}
        )
        is None
    )


async def test_clear_without_pointer_is_noop() -> None:
    store, _ = _store()
    await store.clear(42)  # must not raise
