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


async def test_group_sender_resolves_at_app_scope(settings: Settings) -> None:
    from libs.telegram.group_sender import GroupSender

    container = make_async_container(
        _TestInfra(settings),
        ClaudePoolProvider(),
        LabSinkProvider(),
        *get_all_providers(),
    )
    try:
        sender = await container.get(GroupSender)
        assert isinstance(sender, GroupSender)
    finally:
        await container.close()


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
        # ф1 §4.23-B1: the Uzbek-Latin home is a common fragment — every surface
        # that writes Uzbek includes it (the lab group is hard-UZ).
        assert any("uzbek-latin.md" in c for c in svc._operator._common)
    finally:
        await container.close()


async def test_lab_dialog_manager_distinct_key_lab_namespace(
    settings: Settings,
) -> None:
    # 1d C5: the Q&A composer manager is a DISTINCT Dishka key with per-topic
    # session memory (surface "lab") on the LabOperatorPool — the memory-less
    # intake operator stays untouched.
    from apps.lab.providers.dialog import LabDialogProcessManager
    from libs.llm.engine.claude_pool import LabOperatorPool

    container = make_async_container(
        _TestInfra(settings),
        ClaudePoolProvider(),
        LabSinkProvider(),  # C-Exec-4
        *get_all_providers(),
    )
    try:
        pool = await container.get(asyncpg.Pool)
        pool.fetch.return_value = []
        mgr = await container.get(LabDialogProcessManager)
        assert mgr.session_store is not None
        assert mgr.session_store._surface == "lab"
        assert mgr._pool is await container.get(LabOperatorPool)
        assert mgr._disallowed == DENY_ALL_FS
        assert any("dialog-output.md" in c for c in mgr._common)
        assert any("uzbek-latin.md" in c for c in mgr._common)  # ф1 §4.23-B1
        svc = await container.get(LabIntakeService)
        assert svc._operator is not mgr  # distinct instances
        assert svc._operator.session_store is None  # intake stays memory-less
    finally:
        await container.close()


def test_lab_operator_brain_carries_composer_contract() -> None:
    # 1d Task 23: the composer confirm contract (RU translation rides
    # [[FACTS: {"text_ru": ...}]]) lives in the lab-operator CLAUDE.md;
    # the per-file intake protocol stays untouched.
    from pathlib import Path

    text = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text(encoding="utf-8")
    assert "[[FACTS:" in text
    assert "text_ru" in text
    assert "[[CONFIRM]]" in text
