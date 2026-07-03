"""Lab providers resolve the services + registry from a container."""

from unittest.mock import AsyncMock

import asyncpg
from aiogram import Bot
from dishka import Provider, Scope, make_async_container, provide
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from apps.lab.providers import get_all_providers
from apps.lab.services.board_service import BoardService
from apps.lab.services.lab_intake_service import LabIntakeService
from apps.lab.services.send_service import SendService
from libs.core.config import LabBindingConfig, Settings
from libs.core.lab_registry import LabConfig
from libs.files.capture import FileCaptureService
from libs.llm.engine.claude_process_manager import DENY_ALL_FS
from libs.providers.claude_pools import ClaudePoolProvider


class _TestInfra(Provider):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self._settings = settings

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings

    @provide(scope=Scope.APP)
    def bot(self) -> Bot:
        return AsyncMock(spec=Bot)

    @provide(scope=Scope.APP)
    def redis(self) -> Redis:
        return FakeRedis(decode_responses=True)

    @provide(scope=Scope.APP)
    def pool(self) -> asyncpg.Pool:
        return AsyncMock(spec=asyncpg.Pool)

    @provide(scope=Scope.APP)
    def capture(self) -> FileCaptureService:
        # The GCS/files boundary — mocked here (these tests check wiring, not
        # capture). The real chain (BlobStorageProvider/FilesProvider) is
        # exercised by tests/libs/providers/test_conduit_providers.py.
        return AsyncMock(spec=FileCaptureService)


async def test_container_resolves_lab_services(settings: Settings) -> None:
    bound = settings.model_copy(
        update={
            "lab": LabBindingConfig(
                lab_id=7,
                name="Lab",
                group_id=-100123,
                board_topic_id=2,
                panel="surrogate",
            )
        }
    )
    container = make_async_container(
        _TestInfra(bound), ClaudePoolProvider(), *get_all_providers()
    )
    try:
        registry = await container.get(dict[int, LabConfig])
        assert set(registry) == {7}
        async with container() as rc:
            assert isinstance(await rc.get(SendService), SendService)
            assert isinstance(await rc.get(BoardService), BoardService)
    finally:
        await container.close()


async def test_lab_intake_service_wires_operator_brain(settings: Settings) -> None:
    # Resolving LabIntakeService end-to-end exercises the provider's brain-flip:
    # it reads the lab-operator brain AND the real
    # `ai_root/common/rules/messaging.md` fragment at construction. A wrong path
    # would raise FileNotFoundError here — the config-builder test (fake path)
    # cannot catch that. Asserts brain-injection mode + the messaging common +
    # Read denied.
    bound = settings.model_copy(
        update={
            "lab": LabBindingConfig(
                lab_id=7,
                name="Lab",
                group_id=-100123,
                board_topic_id=2,
                panel="surrogate",
            )
        }
    )
    container = make_async_container(
        _TestInfra(bound), ClaudePoolProvider(), *get_all_providers()
    )
    try:
        svc = await container.get(LabIntakeService)
        assert svc._operator._system_prompt is not None  # brain injected
        assert svc._operator._disallowed == DENY_ALL_FS
        assert any("messaging.md" in c for c in svc._operator._common)
    finally:
        await container.close()
