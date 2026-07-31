"""Tests that potential providers resolve all expected protocols."""

from __future__ import annotations

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock

import asyncpg
import pytest
from aiogram import Bot
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide
from redis.asyncio import Redis

from apps.potential.providers import get_all_providers
from apps.potential.repositories.protocols import (
    ContactPotentialReader,
    EventBulkReader,
    EventBulkWriter,
    EventReader,
    EventWriter,
)
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from libs.core.config import Settings
from libs.doctor_link import DoctorDispatcher
from libs.files.capture import FileCaptureService
from libs.providers.claude_pools import ClaudePoolProvider
from libs.providers.dialog_capture import DialogCaptureProvider
from libs.providers.link_tokens import LinkTokenProvider
from libs.repositories.protocols import (
    ContactArchiveWriter,
    ContactByIdReader,
    ContactInProgramWriter,
    ContactPhoneReader,
    ContactReturnToQueueWriter,
    ManagerAuthChecker,
    ManagerListReader,
    ManagerRoleReader,
)
from libs.vision.prefetch import VisionPrefetchService


class _StubInfra(Provider):
    """Minimal APP-scope provider to satisfy dependencies in tests."""

    @provide(scope=Scope.APP)
    def file_capture(self) -> FileCaptureService:
        # vision-speed T9: ProducerIntakeDeps bundles the two file-intake
        # services, and both are provided by libs (not by get_all_providers()).
        from unittest.mock import AsyncMock

        return AsyncMock(spec=FileCaptureService)

    @provide(scope=Scope.APP)
    def vision_prefetch(self) -> VisionPrefetchService:
        from unittest.mock import MagicMock

        return MagicMock(spec=VisionPrefetchService)

    @provide(scope=Scope.APP)
    def redis(self) -> Redis:
        from fakeredis.aioredis import FakeRedis

        return FakeRedis(decode_responses=True)

    @provide(scope=Scope.APP)
    def doctor_dispatcher(self) -> DoctorDispatcher:
        # ф4: get_all_providers() now includes DoctorDispatchProvider (needs the
        # DoctorDispatcher port) + LabSinkProvider (needs the dispatch service) —
        # a mocked port keeps this potential-only wiring test decoupled.
        return AsyncMock(spec=DoctorDispatcher)

    @provide(scope=Scope.APP)
    def pool(self) -> asyncpg.Pool:
        # Repos take `asyncpg.Pool`; AsyncMock suffices for DI wiring tests
        # (no SQL is executed here).
        return AsyncMock(spec=asyncpg.Pool)

    @provide(scope=Scope.APP)
    def bot(self) -> Bot:
        return AsyncMock(spec=Bot)

    @provide(scope=Scope.REQUEST)
    def contact_by_id_reader(self) -> ContactByIdReader:
        return AsyncMock(spec=ContactByIdReader)

    @provide(scope=Scope.REQUEST)
    def contact_phone_reader(self) -> ContactPhoneReader:
        return AsyncMock(spec=ContactPhoneReader)

    @provide(scope=Scope.REQUEST)
    def contact_return_to_queue_writer(self) -> ContactReturnToQueueWriter:
        return AsyncMock(spec=ContactReturnToQueueWriter)

    @provide(scope=Scope.REQUEST)
    def contact_in_program_writer(self) -> ContactInProgramWriter:
        return AsyncMock(spec=ContactInProgramWriter)

    @provide(scope=Scope.REQUEST)
    def contact_archive_writer(self) -> ContactArchiveWriter:
        return AsyncMock(spec=ContactArchiveWriter)

    @provide(scope=Scope.REQUEST)
    def manager_list_reader(self) -> ManagerListReader:
        return AsyncMock(spec=ManagerListReader)

    @provide(scope=Scope.REQUEST)
    def manager_auth_checker(self) -> ManagerAuthChecker:
        return AsyncMock(spec=ManagerAuthChecker)

    @provide(scope=Scope.REQUEST)
    def manager_role_reader(self) -> ManagerRoleReader:
        return AsyncMock(spec=ManagerRoleReader)

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return Settings(
            debug=True,
            bot_token="x",
            database_url="postgresql://bots:password@localhost:5432/bots_dev",
        )


@pytest.fixture
async def container() -> AsyncIterator[AsyncContainer]:
    c = make_async_container(
        LinkTokenProvider(),  # change 17: the sinks post the thread
        _StubInfra(),
        ClaudePoolProvider(),
        DialogCaptureProvider(),  # ф2 recorder dep (Pool from _StubInfra)
        *get_all_providers(),
    )
    yield c
    await c.close()


async def test_potential_session_resolves_at_app_scope(
    container: AsyncContainer,
) -> None:
    session = await container.get(RedisPotentialSession)
    assert isinstance(session, RedisPotentialSession)


async def test_event_protocols_resolve_at_request_scope(
    container: AsyncContainer,
) -> None:
    async with container() as request:
        assert isinstance(await request.get(EventReader), EventReader)
        assert isinstance(await request.get(EventWriter), EventWriter)
        assert isinstance(await request.get(EventBulkReader), EventBulkReader)
        assert isinstance(await request.get(EventBulkWriter), EventBulkWriter)


async def test_contact_potential_resolves(container: AsyncContainer) -> None:
    async with container() as request:
        reader = await request.get(ContactPotentialReader)
        assert isinstance(reader, ContactPotentialReader)


async def test_analysis_service_protocols_resolve_at_request_scope(
    container: AsyncContainer,
) -> None:
    """S5/S15a/S15b: AnalysisServiceProvider vends ISP protocols from one instance."""
    from apps.potential.services.analysis_service import AnalysisService
    from apps.potential.services.protocols import (
        AnalysisVerdictRecorder,
        ProgramTypeSetter,
        TreatmentCanceller,
        TreatmentProlonger,
    )

    async with container() as request:
        svc = await request.get(AnalysisService)
        assert isinstance(svc, AnalysisService)
        # All Protocol slices resolve to the same instance (the manual-flow
        # analyses slices died with D5b; the doctor/donor slices died with the
        # screens — owner's delete word 2026-07-29).
        assert await request.get(AnalysisVerdictRecorder) is svc
        assert await request.get(TreatmentProlonger) is svc
        assert await request.get(TreatmentCanceller) is svc
        assert await request.get(ProgramTypeSetter) is svc


async def test_filter_counts_service_resolves_at_request_scope(
    container: AsyncContainer,
) -> None:
    """S7: FilterCountsServiceProvider vends Service + FilterCountsReader Protocol."""
    from apps.potential.services.filter_counts_service import FilterCountsService
    from apps.potential.services.protocols import FilterCountsReader

    async with container() as request:
        svc = await request.get(FilterCountsService)
        assert isinstance(svc, FilterCountsService)
        assert await request.get(FilterCountsReader) is svc
