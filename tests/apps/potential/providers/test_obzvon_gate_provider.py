"""ObzvonGateProvider DI wiring — resolves to ObzvonGateService at REQUEST scope."""

from __future__ import annotations

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock

import asyncpg
import pytest
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide
from redis.asyncio import Redis

from apps.potential.providers.candidate_events import CandidateEventsProvider
from apps.potential.providers.contact_potential import ContactPotentialProvider
from apps.potential.providers.mirror import MirrorProvider
from apps.potential.providers.obzvon_gate import ObzvonGateProvider
from apps.potential.services.obzvon_gate_service import ObzvonGateService
from libs.repositories.protocols import ObzvonGateReader


class _StubInfra(Provider):
    """Minimal APP-scope deps the gate chain needs (Redis + asyncpg Pool)."""

    @provide(scope=Scope.APP)
    def redis(self) -> Redis:
        from fakeredis.aioredis import FakeRedis

        return FakeRedis(decode_responses=True)

    @provide(scope=Scope.APP)
    def pool(self) -> asyncpg.Pool:
        return AsyncMock(spec=asyncpg.Pool)


@pytest.fixture
async def container() -> AsyncIterator[AsyncContainer]:
    c = make_async_container(
        _StubInfra(),
        ContactPotentialProvider(),
        CandidateEventsProvider(),
        MirrorProvider(),  # fix-3 §4.8: the events writer's repaint hook
        ObzvonGateProvider(),
    )
    yield c
    await c.close()


async def test_container_resolves_gate(container: AsyncContainer) -> None:
    async with container() as request:
        gate = await request.get(ObzvonGateReader)
        assert isinstance(gate, ObzvonGateService)


async def test_protocol_and_concrete_share_instance(container: AsyncContainer) -> None:
    async with container() as request:
        concrete = await request.get(ObzvonGateService)
        assert await request.get(ObzvonGateReader) is concrete
