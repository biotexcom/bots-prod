"""Lab providers resolve the services + registry from a container."""

from unittest.mock import AsyncMock

import asyncpg
from aiogram import Bot
from dishka import Provider, Scope, make_async_container, provide
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis

from apps.lab.config import LabConfig
from apps.lab.providers import get_all_providers
from apps.lab.services.board_service import BoardService
from apps.lab.services.lab_intake_service import LabIntakeService
from apps.lab.services.send_service import SendService
from apps.potential.providers.lab_sink import LabSinkProvider
from libs.core.config import Settings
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
    container = make_async_container(
        _TestInfra(settings),
        ClaudePoolProvider(),
        LabSinkProvider(),  # C-Exec-4
        *get_all_providers(),
    )
    try:
        # 1c §4.9: the registry is DB-backed — one lab_partners row via the
        # mocked pool becomes the LabConfig snapshot.
        pool = await container.get(asyncpg.Pool)
        pool.fetch.return_value = [
            {
                "id": 7,
                "name": "Lab",
                "address": None,
                "language": "uz",
                "group_id": -100123,
                "board_topic_id": 2,
                "panel": "surrogate",
                "is_active": True,
            }
        ]
        registry = await container.get(dict[int, LabConfig])
        assert set(registry) == {7}
        assert registry[7].group_id == -100123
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
    container = make_async_container(
        _TestInfra(settings),
        ClaudePoolProvider(),
        LabSinkProvider(),  # C-Exec-4
        *get_all_providers(),
    )
    try:
        pool = await container.get(asyncpg.Pool)
        pool.fetch.return_value = []  # registry not under test here
        svc = await container.get(LabIntakeService)
        assert svc._operator._system_prompt is not None  # brain injected
        assert svc._operator._disallowed == DENY_ALL_FS
        assert any("messaging.md" in c for c in svc._operator._common)
        # 1c §4.11: the lab-operator also loads conductor + dialog-output.
        assert any("conductor.md" in c for c in svc._operator._common)
        assert any("dialog-output.md" in c for c in svc._operator._common)
    finally:
        await container.close()
