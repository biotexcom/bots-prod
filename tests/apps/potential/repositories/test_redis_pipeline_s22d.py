"""S22d §19 — Redis pipeline get_handler_state."""

from __future__ import annotations

import pytest
from fakeredis.aioredis import FakeRedis

from apps.potential.repositories.redis_potential_session import RedisPotentialSession


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


@pytest.fixture
def session(redis: FakeRedis) -> RedisPotentialSession:
    return RedisPotentialSession(redis)


class TestGetHandlerState:
    async def test_reads_msg_id_and_ui_in_one_call(
        self,
        session: RedisPotentialSession,
        redis: FakeRedis,
    ) -> None:
        await redis.hset("call:session:123", "main_msg_id", "999")  # type: ignore[misc]
        await session.save_ui_state(
            123,
            page=2,
            filter_key="track_a",
            opened_contact_id=42,
            search_query="test",
            sub_filter="coke",
        )
        msg_id, ui = await session.get_handler_state(123)
        assert msg_id == 999
        assert ui["page"] == 2
        assert ui["filter"] == "track_a"
        assert ui["opened_contact_id"] == 42
        assert ui["search_query"] == "test"
        assert ui["sub_filter"] == "coke"

    async def test_missing_trainee_session_returns_none_msg_id(
        self,
        session: RedisPotentialSession,
    ) -> None:
        await session.save_ui_state(
            123,
            page=1,
            filter_key=None,
            opened_contact_id=None,
        )
        msg_id, ui = await session.get_handler_state(123)
        assert msg_id is None
        assert ui["page"] == 1

    async def test_empty_session_returns_defaults(
        self,
        session: RedisPotentialSession,
    ) -> None:
        msg_id, ui = await session.get_handler_state(999)
        assert msg_id is None
        assert ui["page"] == 0
        assert ui["filter"] is None
        assert ui["sub_filter"] is None

    async def test_sub_filter_persists_roundtrip(
        self,
        session: RedisPotentialSession,
    ) -> None:
        await session.save_ui_state(
            123,
            page=1,
            filter_key="track_b",
            opened_contact_id=None,
            sub_filter="doctor",
        )
        ui = await session.get_ui_state(123)
        assert ui["sub_filter"] == "doctor"

    async def test_sub_filter_none_when_empty(
        self,
        session: RedisPotentialSession,
    ) -> None:
        await session.save_ui_state(
            123,
            page=1,
            filter_key="track_a",
            opened_contact_id=None,
            sub_filter=None,
        )
        ui = await session.get_ui_state(123)
        assert ui["sub_filter"] is None
