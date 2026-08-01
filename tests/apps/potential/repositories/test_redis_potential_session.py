"""Tests for RedisPotentialSession using fakeredis."""

from __future__ import annotations

import pytest
from fakeredis.aioredis import FakeRedis
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from apps.potential.repositories.redis_potential_session import RedisPotentialSession


@pytest.fixture
async def session() -> RedisPotentialSession:
    redis = FakeRedis(decode_responses=True)
    return RedisPotentialSession(redis)


async def test_page_filter_opened_contact_id(session: RedisPotentialSession) -> None:
    await session.save_ui_state(
        42,
        page=3,
        filter_key="waiting_period",
        opened_contact_id=None,
    )
    state = await session.get_ui_state(42)
    assert state == {
        "page": 3,
        "filter": "waiting_period",
        "opened_contact_id": None,
        "search_query": None,
        "sub_filter": None,
        "current_screen": None,
        "lang": "ru",
    }


async def test_ui_state_with_opened_contact_id(
    session: RedisPotentialSession,
) -> None:
    await session.save_ui_state(
        42,
        page=0,
        filter_key=None,
        opened_contact_id=12345,
    )
    state = await session.get_ui_state(42)
    assert state == {
        "page": 0,
        "filter": None,
        "opened_contact_id": 12345,
        "search_query": None,
        "sub_filter": None,
        "current_screen": None,
        "lang": "ru",
    }


async def test_ttl_is_30_days(session: RedisPotentialSession) -> None:
    await session.save_ui_state(42, page=1, filter_key=None, opened_contact_id=None)
    redis = session._redis
    ttl = await redis.ttl("pot:session:42")
    assert 29 * 86400 < ttl <= 30 * 86400


async def test_unlink_removes_key(session: RedisPotentialSession) -> None:
    await session.save_ui_state(42, page=1, filter_key=None, opened_contact_id=None)
    await session.unlink(42)
    state = await session.get_ui_state(42)
    assert state == {
        "page": 0,
        "filter": None,
        "opened_contact_id": None,
        "search_query": None,
        "sub_filter": None,
        "current_screen": None,
        "lang": "ru",
    }


def test_redis_potential_session_does_not_expose_legacy_accessors() -> None:
    """S5b regression: thread_id / msg_id moved to RedisTraineeSession."""
    forbidden = {
        "save_thread_id",
        "get_thread_id",
        "clear_thread_id",
        "save_msg_id",
        "get_msg_id",
        "clear_msg_id",
    }
    public = {n for n in dir(RedisPotentialSession) if not n.startswith("_")}
    leaked = forbidden & public
    assert not leaked, f"these accessors must be removed in S5b: {leaked}"


# Property-based round-trip — catches TypedDict field drift.
@given(
    page=st.integers(min_value=0, max_value=10_000),
    filter_key=st.one_of(
        st.none(),
        st.sampled_from(["today", "overdue", "waiting_period"]),
    ),
    opened_contact_id=st.one_of(
        st.none(),
        st.integers(min_value=1, max_value=10**12),
    ),
)
@settings(
    max_examples=50,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
async def test_ui_state_round_trip(
    session: RedisPotentialSession,
    page: int,
    filter_key: str | None,
    opened_contact_id: int | None,
) -> None:
    await session.save_ui_state(
        42,
        page=page,
        filter_key=filter_key,
        opened_contact_id=opened_contact_id,
    )
    state = await session.get_ui_state(42)
    assert state["page"] == page
    assert state["filter"] == filter_key
    assert state["opened_contact_id"] == opened_contact_id
    assert state["search_query"] is None


# ---- S10 PM-S10-2/4/6: lifecycle + isolation + TTL ------------------------


async def test_opened_contact_id_lifecycle(
    session: RedisPotentialSession,
) -> None:
    """S10 PM-S10-6: PotListOpen sets -> PotCard reads -> BACK clears."""
    tid = 1

    # 1. PotListOpen writes opened_contact_id.
    await session.save_ui_state(tid, page=1, filter_key=None, opened_contact_id=42)

    # 2. PotCard reads (the new code path).
    state = await session.get_ui_state(tid)
    assert state["opened_contact_id"] == 42

    # 3. BACK_TO_LIST clears.
    await session.save_ui_state(tid, page=1, filter_key=None, opened_contact_id=None)
    state = await session.get_ui_state(tid)
    assert state["opened_contact_id"] is None


async def test_opened_contact_id_per_trainee_isolation(
    session: RedisPotentialSession,
) -> None:
    """S10 PM-S10-4: opened_contact_id key includes tid; no cross-leak."""
    await session.save_ui_state(1, page=1, filter_key=None, opened_contact_id=10)
    await session.save_ui_state(2, page=1, filter_key=None, opened_contact_id=20)

    s1 = await session.get_ui_state(1)
    s2 = await session.get_ui_state(2)

    assert s1["opened_contact_id"] == 10
    assert s2["opened_contact_id"] == 20


# ---- Bug #1: write THE shared call:session main_msg_id + cleanup list --------


async def test_save_main_msg_id_writes_trainee_key(
    session: RedisPotentialSession,
) -> None:
    await session.save_main_msg_id(42, 9001)
    raw = await session._redis.hget("call:session:42", "main_msg_id")  # type: ignore[misc]
    assert raw == "9001"


async def test_save_main_msg_id_is_read_by_get_handler_state(
    session: RedisPotentialSession,
) -> None:
    await session.save_main_msg_id(42, 9001)
    msg_id, _ = await session.get_handler_state(42)
    assert msg_id == 9001


async def test_track_cleanup_msg_id_appends(
    session: RedisPotentialSession,
) -> None:
    await session.track_cleanup_msg_id(42, 9001)
    await session.track_cleanup_msg_id(42, 9002)
    raw = await session._redis.lrange("call:session:42:cleanup", 0, -1)  # type: ignore[misc]
    assert raw == ["9001", "9002"]


def test_opened_contact_id_ttl_constant_is_30_days() -> None:
    """S10 PM-S10-2: TTL constant is 30 days -- well above the 7-day
    minimum required by the State persistence rule (CLAUDE.md / S9
    persistent rule). Asserts the constant directly, not via Redis EXPIRE
    (existing `test_ttl_is_30_days` already covers the EXPIRE side).
    """
    from apps.potential.repositories.redis_potential_session import _TTL_SECONDS

    assert _TTL_SECONDS == 30 * 86400, (
        "opened_contact_id must outlive any plausible compound flow"
    )


async def test_save_ui_state_stamps_the_ambient_language(
    session: RedisPotentialSession,
) -> None:
    # The mirror repaints with THIS stamp (2026-08-01: a lab-group press must
    # not repaint the owner's card in the lab's language).
    from libs.core.i18n import _lang_var

    token = _lang_var.set("uz")
    try:
        await session.save_ui_state(42, page=0, filter_key=None, opened_contact_id=7)
    finally:
        _lang_var.reset(token)
    state = await session.get_ui_state(42)
    assert state["lang"] == "uz"


async def test_set_current_screen_restamps_the_language(
    session: RedisPotentialSession,
) -> None:
    from libs.core.i18n import _lang_var

    await session.save_ui_state(42, page=0, filter_key=None, opened_contact_id=7)
    token = _lang_var.set("uz")
    try:
        await session.set_current_screen(42, "card")
    finally:
        _lang_var.reset(token)
    state = await session.get_ui_state(42)
    assert state["lang"] == "uz"


async def test_a_pre_lang_row_parses_as_russian(
    session: RedisPotentialSession,
) -> None:
    # Rows written before this field existed carry no lang — default ru.
    state = await session.get_ui_state(4242)
    assert state["lang"] == "ru"
