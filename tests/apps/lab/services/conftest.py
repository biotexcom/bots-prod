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

from apps.lab.features.board.panels import UZI_VIDEO_SLOT_IDS, panel_items
from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.lab_intake_service import LabIntakeService
from libs.files.capture import CaptureResult
from libs.files.repo import FilesRepository
from libs.llm.engine.claude_pool import LabOperatorPool
from libs.llm.engine.document_reader import DocumentFacts, DocumentReaderService
from libs.models.enums import FileCategory
from libs.telegram.group_sender import GroupSender
from libs.vision.errors import InfraErrorCause
from libs.vision.prefetch import VisionPrefetchService
from libs.vision.prompt import DocType
from libs.vision.reader import FileRef


async def _instant(_seconds: float) -> None:
    """Sender sleeper stub — never wait real time in tests (testing.md §14)."""


# ------------------------------------------------------------------ #
# EYE stubs (lab-one §4.13 — intake reads, it no longer runs a turn). #
# ------------------------------------------------------------------ #
def _stub_eye_not_in_panel(svc: LabIntakeService) -> None:
    """A real analysis that is NOT on her list — a CERTAIN rejection, so the
    file DOES get a code-voice reply (lab-one §4.15: only accepted files are
    silent). The reply-shape tests need a postable verdict."""
    svc._prefetcher.claim = AsyncMock(  # type: ignore[method-assign,union-attr]
        return_value=DocumentFacts(
            doc_type=DocType.ANALYSIS_FORM.value,
            structured={
                "patient_name": "X",
                "analyses": [{"name": "Спермограмма"}],
            },
            parse_ok=True,
        )
    )


def _stub_eye_escalates(svc: LabIntakeService) -> None:
    """The eye could not read this file — BUSINESS unreadable, so the matcher
    escalates to the conversational operator (ask for a clearer photo)."""
    svc._prefetcher.claim = AsyncMock(  # type: ignore[method-assign,union-attr]
        return_value=DocumentFacts.unreadable()
    )


def _stub_eye_infra_error(svc: LabIntakeService, text: str = "gemini down") -> None:
    """The eye itself failed (INFRA) — the file was never looked at, so it
    parks and the poller retries. Distinct from business-unreadable above."""
    svc._prefetcher.claim = AsyncMock(  # type: ignore[method-assign,union-attr]
        return_value=DocumentFacts.unreadable(
            cause=InfraErrorCause.GEMINI_API, raw=text
        )
    )


def _facts_filling(slot_ids: list[str], program: LabProgram) -> DocumentFacts:
    """A reading the CODE matcher turns into fills for exactly `slot_ids`.

    lab-one §4.13: intake no longer runs a Claude turn, so the harness stubs
    what the EYE saw, not what the operator said. `X` is the fixture girl's
    passport name — a one-token name that matches itself exactly."""
    by_id = {item.id: item for item in panel_items(program)}
    return DocumentFacts(
        doc_type=DocType.ANALYSIS_FORM.value,
        structured={
            "patient_name": "X",
            "analyses": [{"name": by_id[s].display} for s in slot_ids],
        },
        parse_ok=True,
    )


def _stub_eye(
    svc: LabIntakeService,
    repo: LabRepository,
    send_id: int,
    *,
    every_slot: bool = False,
) -> None:
    """Every intake read returns a form filling the first slot — or all of them.

    Computed at CLAIM time, not at stub time: the snapshot the fills are built
    from must be the one the matcher is about to see."""

    async def _claim(*_a: object, **_k: object) -> DocumentFacts:
        snap = await repo.read_snapshot(send_id)
        if every_slot:
            # A paper form cannot fill the per-organ VIDEO slots (F2-56
            # evolved) — pre-fill them as «clips already sent», so the form
            # completing every remaining slot still triggers the completion
            # branch these tests exercise.
            snap = snap.model_copy(
                update={
                    "slots": [
                        s.model_copy(update={"filled": True})
                        if s.panel_item in UZI_VIDEO_SLOT_IDS
                        else s
                        for s in snap.slots
                    ]
                }
            )
            await repo.set_snapshot(send_id, snap)
        slots = [
            s.panel_item for s in snap.slots if s.panel_item not in UZI_VIDEO_SLOT_IDS
        ]
        return _facts_filling(slots if every_slot else slots[:1], snap.program)

    svc._prefetcher.claim = AsyncMock(side_effect=_claim)  # type: ignore[method-assign,union-attr]


def _stub_operator_records_trail(
    svc: LabIntakeService,
    repo: LabRepository,
    send_id: int,
    *,
    file_id: str = "f1",
) -> None:
    """The eye reads a form filling the FIRST panel slot; the matcher records
    it — the true snapshot write-path, so `_last_trail` finds the entry."""
    _stub_eye(svc, repo, send_id)


def _stub_operator_records_full_panel(
    svc: LabIntakeService,
    repo: LabRepository,
    send_id: int,
    *,
    file_id: str = "f1",
) -> None:
    """The eye reads a form filling EVERY panel slot (→ is_complete), so the
    completion branch runs."""
    _stub_eye(svc, repo, send_id, every_slot=True)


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
            # lab-one §4.13/§4.14: the eye's live fallback + the topic operator
            # that composes the all-normal summary. Both mocked at the boundary.
            reader=AsyncMock(spec=DocumentReaderService),
            dialog=AsyncMock(spec=LabDialogProcessManager),
        )
        # Default reading: a form of HERS filling the first slot, so a test that
        # is not about the eye gets the happy path. Override with `_stub_eye*`.
        _stub_eye(svc, repo, send_id)
        return svc, repo, send_id

    yield _make
    for sender in senders:
        await sender.stop()
