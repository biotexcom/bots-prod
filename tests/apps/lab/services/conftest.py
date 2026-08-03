"""Shared lab-service test fixtures. `make_intake_service` builds a real
LabIntakeService over the real test-DB repo with a mocked Bot + operator + Redis,
returning (service, repo, send_id)."""

import asyncio
from collections.abc import AsyncIterator, Callable
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest_asyncio
from aiogram import Bot
from aiogram.fsm.storage.memory import MemoryStorage
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.lab_intake_service import LabIntakeService
from apps.lab.services.slotting import SlotDecision, SlottingInput
from libs.files.capture import CaptureResult
from libs.files.repo import FilesRepository
from libs.llm.engine.claude_pool import LabOperatorPool
from libs.llm.engine.claude_process_manager import ClaudeProcessManager, StreamEvent
from libs.models.enums import FileCategory
from libs.telegram.group_sender import GroupSender
from libs.vision.prefetch import VisionPrefetchService
from libs.vision.reader import FileRef


async def _instant(_seconds: float) -> None:
    """Sender sleeper stub — never wait real time in tests (testing.md §14)."""


# ------------------------------------------------------------------ #
# Operator-stream stubs (shared by test_lab_intake_service + Task 20  #
# regressions). Each sets `svc._operator.send` to a MagicMock so the  #
# call count/`assert_not_called` still work AND calling it yields the #
# desired StreamEvents (records a trail as a side effect where noted).#
# ------------------------------------------------------------------ #
def _stub_operator_no_trail(svc: LabIntakeService) -> None:
    """Operator ends cleanly WITHOUT recording — no trail, no error."""

    async def _run(*_a: object, **_k: object) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="end", text="ok")

    svc._operator.send = MagicMock(side_effect=_run)  # type: ignore[method-assign]


def _stub_operator_error(svc: LabIntakeService, text: str) -> None:
    """Operator emits a real engine error (`error_text` non-empty)."""

    async def _run(*_a: object, **_k: object) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="error", text=text)

    svc._operator.send = MagicMock(side_effect=_run)  # type: ignore[method-assign]


def _stub_operator_records_trail(
    svc: LabIntakeService,
    repo: LabRepository,
    send_id: int,
    *,
    file_id: str = "f1",
) -> None:
    """Operator records a real trail (fills the FIRST panel slot) then ends —
    the true snapshot write-path, so `_last_trail` finds the entry."""

    async def _run(*_a: object, **_k: object) -> AsyncIterator[StreamEvent]:
        snap = await repo.read_snapshot(send_id)
        item = snap.slots[0].panel_item
        await svc.record(
            send_id=send_id,
            inp=SlottingInput(
                file_id=file_id,
                name_match=True,
                is_form=True,
                in_panel=True,
                form_date=None,
                decisions=[SlotDecision(panel_item=item, analysis_name="OAK")],
                seen_description="ok",
            ),
            operator_id=1,
        )
        yield StreamEvent(kind="end", text="done")

    svc._operator.send = MagicMock(side_effect=_run)  # type: ignore[method-assign]


def _stub_operator_records_full_panel(
    svc: LabIntakeService,
    repo: LabRepository,
    send_id: int,
    *,
    file_id: str = "f1",
) -> None:
    """Operator records a trail that fills EVERY panel slot (→ is_complete),
    then ends — used to exercise the final_check branch (Task 13)."""

    async def _run(*_a: object, **_k: object) -> AsyncIterator[StreamEvent]:
        snap = await repo.read_snapshot(send_id)
        await svc.record(
            send_id=send_id,
            inp=SlottingInput(
                file_id=file_id,
                name_match=True,
                is_form=True,
                in_panel=True,
                form_date=None,
                decisions=[
                    SlotDecision(panel_item=slot.panel_item, analysis_name="OAK")
                    for slot in snap.slots
                ],
                seen_description="ok",
            ),
            operator_id=1,
        )
        yield StreamEvent(kind="end", text="done")

    svc._operator.send = MagicMock(side_effect=_run)  # type: ignore[method-assign]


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
        _ref = FileRef(gs_uri="gs://b/k", mime="application/pdf", file_id="x")
        capture.capture.return_value = _ref
        # Default classify → ANALYSIS_FORM so every existing intake test keeps
        # taking the paid operator arm (f8c row 27 glance fork). Non-analysis
        # fork tests override this return value.
        capture.capture_and_classify.return_value = CaptureResult(
            _ref,
            1,
            FileCategory.ANALYSIS_FORM,
        )
        sender = GroupSender(bot, sleeper=_instant)  # real sender, mocked bot
        senders.append(sender)
        files = AsyncMock(spec=FilesRepository)
        # Default: no prior files row → capture runs (fix-2 idempotent-probe path).
        files.by_telegram_file_id.return_value = None
        # Default: the operator pool is free → no ⏳ contention icon.
        operator_pool = LabOperatorPool("lab-op", asyncio.Semaphore(2))
        svc = LabIntakeService(
            repo=repo,
            operator=AsyncMock(spec=ClaudeProcessManager),
            bot=bot,
            redis=FakeRedis(server=FakeServer(), decode_responses=True),
            container=AsyncMock(),
            storage=MemoryStorage(),
            capture=capture,
            sender=sender,
            files=files,
            operator_pool=operator_pool,
            # lab-one §4.11: the capture-time speculative read. A MagicMock (not
            # Async) — `start` is a plain method that fires a task.
            prefetcher=MagicMock(spec=VisionPrefetchService),
        )
        return svc, repo, send_id

    yield _make
    for sender in senders:
        await sender.stop()
