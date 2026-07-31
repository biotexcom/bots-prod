"""OtherServiceProvider DI wiring tests -- AnyOf invariant + REQUEST scope."""

from __future__ import annotations

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
from aiogram import Bot
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide
from redis.asyncio import Redis

from apps.potential.providers import get_all_providers
from apps.potential.services.other_service import OtherService
from apps.potential.services.protocols import (
    OtherCanceller,
    OtherCompleter,
    OtherRescheduler,
    OtherSaver,
)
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
        return AsyncMock(spec=FileCaptureService)

    @provide(scope=Scope.APP)
    def vision_prefetch(self) -> VisionPrefetchService:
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


async def test_other_service_resolves_at_request_scope(
    container: AsyncContainer,
) -> None:
    async with container() as request:
        svc = await request.get(OtherService)
        assert isinstance(svc, OtherService)


async def test_other_saver_protocol_resolves_to_same_instance(
    container: AsyncContainer,
) -> None:
    """AnyOf invariant: every Protocol slice resolves to the same instance."""
    async with container() as request:
        svc = await request.get(OtherService)
        assert await request.get(OtherSaver) is svc


async def test_other_completer_protocol_resolves_to_same_instance(
    container: AsyncContainer,
) -> None:
    async with container() as request:
        svc = await request.get(OtherService)
        assert await request.get(OtherCompleter) is svc


async def test_other_rescheduler_protocol_resolves_to_same_instance(
    container: AsyncContainer,
) -> None:
    async with container() as request:
        svc = await request.get(OtherService)
        assert await request.get(OtherRescheduler) is svc


async def test_other_canceller_protocol_resolves_to_same_instance(
    container: AsyncContainer,
) -> None:
    async with container() as request:
        svc = await request.get(OtherService)
        assert await request.get(OtherCanceller) is svc


async def test_all_four_protocols_share_one_instance(
    container: AsyncContainer,
) -> None:
    """Single @provide returns one instance vended via AnyOf for all 4 ISP slices."""
    async with container() as request:
        svc = await request.get(OtherService)
        saver = await request.get(OtherSaver)
        completer = await request.get(OtherCompleter)
        rescheduler = await request.get(OtherRescheduler)
        canceller = await request.get(OtherCanceller)
        assert saver is svc
        assert completer is svc
        assert rescheduler is svc
        assert canceller is svc
