"""Shared lab-service test fixtures. `make_intake_service` builds a real
LabIntakeService over the real test-DB repo with a mocked Bot + operator + Redis,
returning (service, repo, send_id)."""

from collections.abc import AsyncIterator, Callable
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest_asyncio
from aiogram import Bot
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.lab_intake_service import LabIntakeService
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.telegram.group_sender import GroupSender
from libs.vision.reader import FileRef


async def _instant(_seconds: float) -> None:
    """Sender sleeper stub — never wait real time in tests (testing.md §14)."""


@pytest_asyncio.fixture(loop_scope="session")
async def make_intake_service(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> AsyncIterator[Callable[..., object]]:
    senders: list[GroupSender] = []

    async def _make(
        program: LabProgram,
    ) -> tuple[LabIntakeService, LabRepository, int]:
        repo = LabRepository(db_pool)
        send_id = await repo.create_send(
            lab_id=1, program=program, passport_file_id="p"
        )
        await repo.set_snapshot(send_id, build_initial_snapshot(program, "X"))
        bot = AsyncMock(spec=Bot)
        bot.send_message.return_value = MagicMock(message_id=555)
        # Default: a RELATIVE file_path (cloud-shaped) → not an absolute on-disk
        # copy → the photo/PDF path captures no server copy. Video tests + the
        # server-copy test override this with an absolute path.
        bot.get_file = AsyncMock(
            return_value=SimpleNamespace(file_path="photos/rel.jpg")
        )
        # Capture is mocked: it writes the files row + uploads to GCS in prod, but
        # the operator (also mocked here) resolves the FileRef from the DB by
        # file_id, so the unit tests need only a well-formed FileRef back.
        capture = AsyncMock()
        capture.capture.return_value = FileRef(
            gs_uri="gs://b/k", mime="application/pdf", file_id="x"
        )
        sender = GroupSender(bot, sleeper=_instant)  # real sender, mocked bot
        senders.append(sender)
        svc = LabIntakeService(
            repo=repo,
            operator=AsyncMock(spec=ClaudeProcessManager),
            bot=bot,
            redis=FakeRedis(server=FakeServer(), decode_responses=True),
            container=AsyncMock(),
            capture=capture,
            sender=sender,
        )
        return svc, repo, send_id

    yield _make
    for sender in senders:
        await sender.stop()
