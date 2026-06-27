"""Shared lab-service test fixtures. `make_intake_service` builds a real
LabIntakeService over the real test-DB repo with a mocked Bot + operator + Redis,
returning (service, repo, send_id). `video_enabled` toggles the LAB2b video path."""

from collections.abc import Callable

import asyncpg
import pytest_asyncio
from aiogram import Bot
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis
from unittest.mock import AsyncMock, MagicMock

from lab.models.enums import LabProgram
from lab.models.snapshot import build_initial_snapshot
from lab.repositories.lab_repo import LabRepository
from lab.services.lab_intake_service import LabIntakeService
from libs.services.claude_process_manager import ClaudeProcessManager


@pytest_asyncio.fixture(loop_scope="session")
async def make_intake_service(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> Callable[..., object]:
    async def _make(
        program: LabProgram, *, video_enabled: bool = False
    ) -> tuple[LabIntakeService, LabRepository, int]:
        repo = LabRepository(db_pool)
        send_id = await repo.create_send(
            lab_id=1, program=program, passport_file_id="p"
        )
        await repo.set_snapshot(send_id, build_initial_snapshot(program, "X"))
        bot = AsyncMock(spec=Bot)
        bot.send_message.return_value = MagicMock(message_id=555)
        svc = LabIntakeService(
            repo=repo,
            operator=AsyncMock(spec=ClaudeProcessManager),
            bot=bot,
            redis=FakeRedis(server=FakeServer(), decode_responses=True),
            container=AsyncMock(),
            video_enabled=video_enabled,
        )
        return svc, repo, send_id

    return _make
