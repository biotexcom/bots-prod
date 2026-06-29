# tests/libs/llm/engine/test_redis_session_store.py
from __future__ import annotations

from typing import cast

from claude_agent_sdk.types import SessionKey, SessionStoreEntry
from fakeredis.aioredis import FakeRedis
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.llm.engine.redis_session_store import _TTL, RedisSessionStore


def _store() -> tuple[RedisSessionStore, FakeRedis]:
    r = FakeRedis(decode_responses=True)
    return RedisSessionStore(r, surface="norm"), r


def _key(sid: str, subpath: str | None = None) -> SessionKey:
    key: SessionKey = {"project_key": "ignored", "session_id": sid}
    if subpath is not None:
        key["subpath"] = subpath
    return key


async def test_append_load_roundtrip() -> None:
    store, _ = _store()
    key = _key("sid-1")
    entries: list[SessionStoreEntry] = [
        {"type": "user", "uuid": "u1"},
        {"type": "assistant", "uuid": "u2"},
    ]
    await store.append(key, entries)
    assert await store.load(key) == entries


async def test_load_never_written_returns_none() -> None:
    store, _ = _store()
    assert await store.load(_key("nope")) is None


async def test_append_sets_and_refreshes_ttl() -> None:
    store, r = _store()
    await store.append(_key("sid-1"), [{"type": "user"}])
    ttl = await r.ttl("claude:tr:norm:sid-1:-")
    assert 0 < ttl <= _TTL


async def test_subpath_keys_are_separate() -> None:
    store, _ = _store()
    main = _key("sid-1")
    sub = _key("sid-1", subpath="subagents/a-1")
    await store.append(main, [{"type": "user", "uuid": "u1"}])
    await store.append(sub, [{"type": "user", "uuid": "u2"}])
    assert await store.load(main) == [{"type": "user", "uuid": "u1"}]
    assert await store.load(sub) == [{"type": "user", "uuid": "u2"}]


async def test_delete_removes_one_key() -> None:
    store, _ = _store()
    key = _key("sid-1")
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
    await store.append(_key("sid-1"), [{"type": "u"}])
    await store.append(_key("sid-1", subpath="subagents/a"), [{"type": "u"}])
    await store.clear(42)
    assert await store.get_pointer(42) is None
    assert await store.load(_key("sid-1")) is None
    assert await store.load(_key("sid-1", subpath="subagents/a")) is None


async def test_clear_without_pointer_is_noop() -> None:
    store, _ = _store()
    await store.clear(42)  # must not raise


# Property: append→load roundtrips ANY JSON-shaped transcript entries — the SDK
# treats entries as opaque pass-through blobs (json.dumps/loads is the only
# required invariant), so the adapter must never lose or reshape a field.
_json_scalar = (
    st.none()
    | st.booleans()
    | st.integers(min_value=-(2**53), max_value=2**53)
    | st.text(max_size=40)
)
_entries = st.lists(
    st.fixed_dictionaries(
        {"type": st.sampled_from(["user", "assistant", "system"])},
        optional={
            "uuid": st.text(max_size=16),
            "payload": st.dictionaries(
                st.text(min_size=1, max_size=10), _json_scalar, max_size=4
            ),
        },
    ),
    min_size=1,
    max_size=8,
)


@given(entries=_entries)
@settings(max_examples=30, deadline=None)
async def test_append_load_roundtrip_property(entries: list[dict[str, object]]) -> None:
    store, _ = _store()
    key = _key("sid-prop")
    typed = cast("list[SessionStoreEntry]", entries)
    await store.append(key, typed)
    assert await store.load(key) == entries


def test_store_signatures_match_sdk_protocol() -> None:
    # Drift-lock for the deliberate duck-typing: RedisSessionStore is NOT a
    # SessionStore subclass (the SDK probes optional methods at runtime), so
    # mypy never checks conformance — an SDK upgrade changing append/load/
    # delete parameters would surface only as runtime mirror noise. Lock the
    # parameter names instead.
    import inspect

    from claude_agent_sdk.types import SessionStore

    for method in ("append", "load", "delete"):
        ours = inspect.signature(getattr(RedisSessionStore, method))
        sdk = inspect.signature(getattr(SessionStore, method))
        assert list(ours.parameters) == list(sdk.parameters), method
