"""E2E intake flow — handler-to-DB through a stub lab-operator that drives the
real `record_analysis` write-path via the tool container (the MCP1 seam), real
slotting, real snapshot/event persistence, real reply edits. Only the Claude
process + Telegram transport are mocked.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramNetworkError
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis
from google.genai import types

from apps.lab.config import LabConfig
from apps.lab.models.enums import FileVerdict, LabEventType, LabProgram
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.intake_queue_poller import _poll_due
from apps.lab.services.lab_intake_service import LabIntakeService
from libs.core.timezone import now_tashkent
from libs.files.capture import CaptureResult
from libs.files.repo import FilesRepository
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.engine.claude_pool import LabOperatorPool
from libs.llm.engine.document_reader import DocumentFacts
from libs.models.enums import FileCategory
from libs.telegram.group_sender import GroupSender
from libs.vision.errors import InfraErrorCause
from libs.vision.prompt import DocType
from libs.vision.reader import FileRef
from tests.apps.lab.conftest import one_room

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


async def _instant(_seconds: float) -> None:
    """Sender sleeper stub — never wait real time (testing.md §14)."""


LAB_ID = 7
GROUP_ID = -100
THREAD_ID = 5
REGISTRY = {LAB_ID: LabConfig(lab_id=LAB_ID, name="L", rooms=one_room(GROUP_ID))}


# Printed names the DONOR panel knows, one per read (see `_StubEye.read`).
_ANALYSES: tuple[str, ...] = ("AMG (AMH)", "ВИЧ (HIV)", "Гепатит B", "Сифилис")


class _StubEye:
    """A controllable stand-in for the vision reader (lab-one §4.13).

    Intake no longer drives a brain: it READS, and CODE routes the reading. The
    modes below shape what the eye saw, and the real `slot_matcher` +
    `apply_slotting` do the rest — so the e2e still exercises the true path.
    """

    def __init__(self, mode: str = "accept", girl_name: str = "Rahmonova M.") -> None:
        self.mode = mode
        self.girl_name = girl_name
        self.reads = 0
        # Typed, not `object`: the schema's CONTENT is what the queue §8 wiring
        # test asserts, and an untyped capture would hide a wrong shape.
        self.last_schema: types.Schema | None = None

    async def read(
        self,
        *,
        telegram_id: int,
        prompt: str,
        file_id: str,
        surface: object,
        response_schema: types.Schema | None = None,
    ) -> DocumentFacts:
        self.reads += 1
        self.last_schema = response_schema
        if self.mode == "error":
            return DocumentFacts.unreadable(
                cause=InfraErrorCause.GEMINI_API, raw="credit_limit reached"
            )
        if self.mode in ("video_accept", "video_reject"):
            doc_type = (
                DocType.ULTRASOUND_VIDEO.value
                if self.mode == "video_accept"
                else DocType.OTHER.value
            )
            # F2-56 evolved: the clip's named organ routes it to the zone's
            # video twin — an organ-less recording has no slot to fill.
            return DocumentFacts(
                doc_type=doc_type,
                structured={"organs": ["малый таз"]},
                parse_ok=True,
            )
        # `foreign` = a form printed with ANOTHER girl's name: the matcher's
        # name gate escalates it, exactly as a wrong bланк should be handled.
        name = "Boshqa Odam" if self.mode == "foreign" else self.girl_name
        # A DIFFERENT analysis per read, so two files in one burst fill two
        # slots — the old stub picked the first unfilled slot itself; the
        # matcher decides now, and it decides from the printed name.
        printed = _ANALYSES[(self.reads - 1) % len(_ANALYSES)]
        return DocumentFacts(
            doc_type=DocType.ANALYSIS_FORM.value,
            structured={
                "patient_name": name,
                "analyses": [{"name": printed}],
            },
            parse_ok=True,
        )


class _IntakeProvider(Provider):
    def __init__(
        self,
        *,
        pool: asyncpg.Pool,
        eye: _StubEye,
        bot: Bot,
        redis: object,
        recorder: DialogRecorder | None = None,
    ) -> None:
        super().__init__()
        self._pool = pool
        self._eye = eye
        self._bot = bot
        self._redis = redis
        self._recorder = recorder

    @provide(scope=Scope.APP)
    def intake(self, container: AsyncContainer) -> LabIntakeService:
        # Capture is an external boundary here (files row + GCS) → mocked per
        # testing.md #25; the operator resolves the FileRef from the DB by file_id.
        capture = AsyncMock()
        _ref = FileRef(gs_uri="gs://b/k", mime="application/pdf", file_id="x")
        capture.capture.return_value = _ref
        # f8c row 27: the intake glances via capture_and_classify → default
        # ANALYSIS_FORM so the e2e flows keep taking the paid operator arm.
        capture.capture_and_classify.return_value = CaptureResult(
            _ref,
            1,
            FileCategory.ANALYSIS_FORM,
        )
        return LabIntakeService(
            repo=LabRepository(self._pool),
            bot=self._bot,
            redis=self._redis,  # type: ignore[arg-type]
            container=container,
            storage=MemoryStorage(),
            capture=capture,
            sender=GroupSender(self._bot, sleeper=_instant),
            files=FilesRepository(self._pool),
            operator_pool=LabOperatorPool("lab-op", asyncio.Semaphore(2)),
            recorder=self._recorder,
            # lab-one §4.13: no prefetch in the harness — every read goes live
            # to the stub eye, so `reads` counts exactly what intake asked for.
            reader=self._eye,  # type: ignore[arg-type]
            dialog=AsyncMock(spec=LabDialogProcessManager),
        )


async def _harness(
    db_pool: asyncpg.Pool, mode: str, *, recorder: DialogRecorder | None = None
) -> tuple[LabIntakeService, LabRepository, AsyncMock, _StubEye, int]:
    from apps.lab.models.snapshot import build_initial_snapshot

    repo = LabRepository(db_pool)
    send_id = await repo.create_send(
        lab_id=LAB_ID, program=LabProgram.DONOR, passport_file_id="p"
    )
    await repo.set_snapshot(
        send_id, build_initial_snapshot(LabProgram.DONOR, "Rahmonova M.")
    )
    await repo.set_topic_thread(send_id, THREAD_ID, restored=False, created_by=1)
    await repo.mark_came(send_id, created_by=1)
    eye = _StubEye(mode)
    bot = AsyncMock(spec=Bot)
    bot.send_message.return_value = MagicMock(message_id=999)
    # Default cloud-shaped (relative) file_path → the photo/PDF path captures no
    # server copy; video tests override this with an absolute path.
    bot.get_file = AsyncMock(return_value=SimpleNamespace(file_path="photos/rel.jpg"))
    container = make_async_container(
        _IntakeProvider(
            pool=db_pool,
            eye=eye,
            bot=bot,
            redis=FakeRedis(server=FakeServer(), decode_responses=True),
            recorder=recorder,
        )
    )
    svc = await container.get(LabIntakeService)
    return svc, repo, bot, eye, send_id


async def test_happy_path_slots_and_stays_silent(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    svc, repo, bot, eye, send_id = await _harness(db_pool, "accept")
    await svc.intake_file(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=GROUP_ID,
        thread_id=THREAD_ID,
        operator_id=9,
    )
    snap = await repo.read_snapshot(send_id)
    assert any(s.filled and s.file_id == "f1" for s in snap.slots)
    assert await repo.has_event(send_id, LabEventType.ANALYSIS_SLOTTED)
    posts = [c.kwargs.get("text", "") for c in bot.send_message.await_args_list]
    # lab-one §4.15 (owner): an accepted file produces NO reply — the slot
    # card is the whole confirmation.
    assert not any("🟢 Qabul" in t or "🟢 Принято" in t for t in posts)
    # queue §8 (2026-08-05): the lab read carries the response schema again —
    # this time one that DECLARES every field the matcher reads. The 2026-08-04
    # revert was against a schema declaring `doc_type` alone, which truncated
    # Gemini's answer to the type and escalated every file; the assertion is
    # therefore about what the schema CONTAINS, never merely that one was sent.
    schema = eye.last_schema
    assert schema is not None
    assert {"patient_name", "patient_date_of_birth", "analyses"} <= set(
        schema.properties or {}
    )


async def test_intake_tolerates_missing_header_before_background_post(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # F2-29/F2-32: the initial board-card post backgrounds via fire_lab_surface, and
    # mark_came can lazily bind the topic thread before that background post lands
    # header_message_id. A file dropped in that window resolves the send by_thread;
    # _sync_card tolerates the missing header (no 404, no crash) and the verdict
    # still posts.
    svc, repo, _bot, _op, send_id = await _harness(db_pool, "accept")
    # the mid-flight state: thread bound (in _harness) but no anchor card yet
    snap = await repo.read_snapshot(send_id)
    assert snap.header_message_id is None
    found = await repo.by_thread(THREAD_ID)  # resolved purely from the bound thread
    assert found is not None and found.id == send_id

    await svc.intake_file(  # must not raise despite the missing header
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=GROUP_ID,
        thread_id=THREAD_ID,
        operator_id=9,
    )
    snap = await repo.read_snapshot(send_id)
    assert any(s.filled and s.file_id == "f1" for s in snap.slots)  # verdict posted


async def test_a_foreign_name_escalates_instead_of_slotting(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    """lab-one §4.12: a form printed with ANOTHER name does not silently reject
    — the matcher cannot know whose it is, so it asks. Nothing is filled and no
    verdict is invented; the conversational operator gets the question.

    (`REJECTED_FOREIGN` stays in `apply_slotting` for the code write-path; the
    matcher simply never claims a name it could not match.)"""
    from libs.flows.topic_turns import TopicTurnConductor

    svc, repo, _bot, _eye, send_id = await _harness(db_pool, "foreign")
    svc._conductor = AsyncMock(spec=TopicTurnConductor)
    await svc.intake_file(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=GROUP_ID,
        thread_id=THREAD_ID,
        operator_id=9,
    )
    snap = await repo.read_snapshot(send_id)
    assert all(not s.filled for s in snap.slots)
    svc._conductor.submit.assert_awaited_once()
    _key, line = svc._conductor.submit.await_args.args
    assert "unknown_whose" not in line.text or "printed_name" in line.text


async def test_queue_then_retry_resolves(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    svc, repo, _bot, operator, send_id = await _harness(db_pool, "error")
    # Claude down → enqueued, no crash
    await svc.intake_file(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=GROUP_ID,
        thread_id=THREAD_ID,
        operator_id=9,
    )
    assert await repo.has_event(send_id, LabEventType.FILE_QUEUED)
    # journal-first (Change D): the row is re-dued into the future on the engine
    # error, so it comes due only after the retry interval — poll at a future now.
    retry_at = now_tashkent() + timedelta(hours=2)
    queued = await repo.claim_due(now=retry_at)
    assert any(r.file_id == "f1" for r in queued)
    # Claude back → the poller re-runs and resolves it
    operator.mode = "accept"
    await _poll_due(repo, REGISTRY, svc, now=retry_at)
    snap = await repo.read_snapshot(send_id)
    assert any(s.filled and s.file_id == "f1" for s in snap.slots)
    assert not await repo.claim_due(now=now_tashkent() + timedelta(days=1))


async def test_video_happy_path_slots_and_stores_video_id(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
) -> None:
    svc, repo, bot, _op, send_id = await _harness(db_pool, "video_accept")
    # 1a: the RAW video is captured (Gemini reads gs:// natively) — no montage.
    bot.get_file = AsyncMock(return_value=SimpleNamespace(file_path="/data/v1.mp4"))
    await svc.intake_file(
        send_id=send_id,
        file_id="v1",
        file_kind="video",
        mime="video/mp4",
        group_id=GROUP_ID,
        thread_id=THREAD_ID,
        operator_id=9,
    )
    snap = await repo.read_snapshot(send_id)
    assert any(s.filled and s.file_id == "v1" for s in snap.slots)
    assert snap.trail[-1].file_id == "v1"  # the VIDEO id stored
    assert await repo.has_event(send_id, LabEventType.ANALYSIS_SLOTTED)
    posts = [c.kwargs.get("text", "") for c in bot.send_message.await_args_list]
    # lab-one §4.15 (owner): an accepted file produces NO reply — the slot
    # card is the whole confirmation.
    assert not any("🟢 Qabul" in t or "🟢 Принято" in t for t in posts)


async def test_video_not_an_ultrasound_rejected(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
) -> None:
    svc, repo, bot, _op, send_id = await _harness(db_pool, "video_reject")
    bot.get_file = AsyncMock(return_value=SimpleNamespace(file_path="/data/v1.mp4"))
    await svc.intake_file(
        send_id=send_id,
        file_id="v1",
        file_kind="video",
        mime="video/mp4",
        group_id=GROUP_ID,
        thread_id=THREAD_ID,
        operator_id=9,
    )
    snap = await repo.read_snapshot(send_id)
    assert all(not s.filled for s in snap.slots)
    assert snap.trail[-1].verdict is FileVerdict.NOT_AN_ULTRASOUND
    assert await repo.has_event(send_id, LabEventType.ANALYSIS_REJECTED)


async def test_video_queue_then_retry_resolves(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
) -> None:
    # Claude down on the first pass → parked; the poller re-runs the video branch
    # (mime re-derived from file_kind) → resolved. Montage no longer gates video.
    svc, repo, _bot, operator, send_id = await _harness(db_pool, "error")
    _bot.get_file = AsyncMock(return_value=SimpleNamespace(file_path="/data/v1.mp4"))
    await svc.intake_file(
        send_id=send_id,
        file_id="v1",
        file_kind="video",
        mime="video/mp4",
        group_id=GROUP_ID,
        thread_id=THREAD_ID,
        operator_id=9,
    )
    retry_at = now_tashkent() + timedelta(hours=2)
    queued = await repo.claim_due(now=retry_at)
    assert any(r.file_id == "v1" and r.file_kind == "video" for r in queued)
    # Claude back → the poller re-runs the video branch → resolved.
    operator.mode = "video_accept"
    await _poll_due(repo, REGISTRY, svc, now=retry_at)
    snap = await repo.read_snapshot(send_id)
    assert any(s.filled and s.file_id == "v1" for s in snap.slots)
    assert not await repo.claim_due(now=now_tashkent() + timedelta(days=1))


async def test_download_failure_then_poller_resolves(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # f8c end-to-end: the download dies at attempt 0 → the «retrying» notice is
    # POSTED as a reply to the file and the row is parked; a poller pass (download
    # recovers) runs the operator and the file reaches its verdict — never lost.
    from libs.core.timezone import now_tashkent

    svc, repo, bot, _op, send_id = await _harness(db_pool, "accept")
    bot.get_file.side_effect = TelegramNetworkError(
        method=None,  # type: ignore[arg-type]
        message="down",
    )
    ok = await svc.intake_file(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=GROUP_ID,
        thread_id=THREAD_ID,
        operator_id=9,
        source_message_id=77,
    )
    assert ok is False
    posts = [c.kwargs.get("text", "") for c in bot.send_message.await_args_list]
    # lab-one §4.16: the retry is SILENT — no «retrying» notice any more.
    assert posts == [] or all("⚠️" not in p for p in posts)
    (row,) = await repo.claim_due(now=now_tashkent() + timedelta(seconds=61))
    assert row.status == "queued"

    # poller pass: the download recovers → operator runs → the slot fills.
    bot.get_file.side_effect = None
    bot.get_file.return_value = SimpleNamespace(file_path="photos/rel.jpg")
    await _poll_due(repo, REGISTRY, svc, now=now_tashkent() + timedelta(seconds=61))
    snap = await repo.read_snapshot(send_id)
    assert any(s.filled and s.file_id == "f1" for s in snap.slots)


async def test_two_files_parallel_independent_outcome_replies(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # Two files run independently: A blocks in the operator while B completes → B
    # fills its slot while A is still mid-flight; releasing A completes it. Each
    # file has its OWN reply anchor (distinct message ids).
    from apps.lab.models.snapshot import build_initial_snapshot

    repo = LabRepository(db_pool)
    send_id = await repo.create_send(
        lab_id=LAB_ID, program=LabProgram.DONOR, passport_file_id="p"
    )
    await repo.set_snapshot(send_id, build_initial_snapshot(LabProgram.DONOR, "X"))
    await repo.set_topic_thread(send_id, THREAD_ID, restored=False, created_by=1)
    await repo.mark_came(send_id, created_by=1)
    # Two DIFFERENT printed analyses → two different slots, decided by the
    # matcher from what the eye read (the old stub picked slots itself).
    names = {"A": "AMG (AMH)", "B": "ВИЧ (HIV)"}
    gate = asyncio.Event()

    class _GatedEye:
        """lab-one §4.13: A blocks in its READ while B runs to completion."""

        def __init__(self) -> None:
            self.reads = 0

        async def read(
            self,
            *,
            telegram_id: int,
            prompt: str,
            file_id: str,
            surface: object,
            response_schema: object | None = None,
        ) -> DocumentFacts:
            self.reads += 1
            if file_id == "A":
                await gate.wait()  # A parks in the eye until released
            return DocumentFacts(
                doc_type=DocType.ANALYSIS_FORM.value,
                structured={
                    "patient_name": "X",
                    "analyses": [{"name": names[file_id]}],
                },
                parse_ok=True,
            )

    bot = AsyncMock(spec=Bot)
    reply_ids = iter([1001, 1002, 1003, 1004])
    bot.send_message.side_effect = lambda **_k: MagicMock(message_id=next(reply_ids))
    bot.get_file = AsyncMock(return_value=SimpleNamespace(file_path="photos/rel.jpg"))
    container = make_async_container(
        _IntakeProvider(
            pool=db_pool,
            eye=_GatedEye(),  # type: ignore[arg-type]
            bot=bot,
            redis=FakeRedis(server=FakeServer(), decode_responses=True),
        )
    )
    svc = await container.get(LabIntakeService)

    task_a = asyncio.ensure_future(
        svc.intake_file(
            send_id=send_id,
            file_id="A",
            file_kind="photo",
            group_id=GROUP_ID,
            thread_id=THREAD_ID,
            operator_id=9,
            source_message_id=501,
        )
    )
    for _ in range(5):  # let A start and park in the eye
        await asyncio.sleep(0)
    # B runs to completion while A is blocked.
    await svc.intake_file(
        send_id=send_id,
        file_id="B",
        file_kind="photo",
        group_id=GROUP_ID,
        thread_id=THREAD_ID,
        operator_id=9,
        source_message_id=502,
    )
    mid = await repo.read_snapshot(send_id)
    assert any(s.filled and s.file_id == "B" for s in mid.slots)  # B done
    assert not any(s.filled and s.file_id == "A" for s in mid.slots)  # A still blocked
    gate.set()
    await task_a
    done = await repo.read_snapshot(send_id)
    assert any(s.filled and s.file_id == "A" for s in done.slots)  # A now done
    await svc._sender.stop()
