"""E2E intake flow — handler-to-DB through a stub lab-operator that drives the
real `record_analysis` write-path via the tool container (the MCP1 seam), real
slotting, real snapshot/event persistence, real reply edits. Only the Claude
process + Telegram transport are mocked.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator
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

from apps.lab.config import LabConfig
from apps.lab.models.enums import FileVerdict, LabEventType, LabProgram
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.intake_queue_poller import _poll_due
from apps.lab.services.lab_intake_service import LabIntakeService
from apps.lab.services.slotting import SlotDecision, SlottingInput
from libs.core.timezone import now_tashkent
from libs.files.capture import CaptureResult
from libs.files.repo import FilesRepository
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.capture.repo import BrainDialogsRepo
from libs.llm.engine.claude_pool import LabOperatorPool
from libs.llm.engine.claude_process_manager import StreamEvent
from libs.models.enums import FileCategory
from libs.telegram.group_sender import GroupSender
from libs.vision.reader import FileRef

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


async def _instant(_seconds: float) -> None:
    """Sender sleeper stub — never wait real time (testing.md §14)."""


LAB_ID = 7
GROUP_ID = -100
THREAD_ID = 5
REGISTRY = {LAB_ID: LabConfig(lab_id=LAB_ID, name="L", group_id=GROUP_ID)}


class _StubOperator:
    """A controllable stand-in for the lab-operator CLI: on `send` it drives the
    real `record_analysis` / `mark_collected` service path via the tool container."""

    def __init__(self, mode: str = "accept") -> None:
        self.mode = mode

    def send(
        self,
        tid: int,
        prompt: str,
        *,
        remember: bool,
        tool_context: object,
        capture: object = None,  # ф2 mock parity — the stub drives the svc directly
    ) -> AsyncIterator[StreamEvent]:
        return self._gen(tid, prompt, tool_context, capture)

    async def _gen(
        self, tid: int, prompt: str, ctx: object, capture: object = None
    ) -> AsyncIterator[StreamEvent]:
        if self.mode == "error":
            yield StreamEvent(kind="error", text="credit_limit reached")
            return
        # Mimic the real engine's signal injection + the tool's dialog_id pass so
        # the two-way link is exercised faithfully when a recorder is wired.
        if capture is not None:
            ctx.signals.capture = capture  # type: ignore[attr-defined]
            ctx.signals.dialog_id = capture.dialog_id  # type: ignore[attr-defined]
        dialog_id = ctx.signals.dialog_id  # type: ignore[attr-defined]
        svc: LabIntakeService = await ctx.container.get(LabIntakeService)  # type: ignore[attr-defined]
        send_id = int(re.search(r"send_id=(\d+)", prompt).group(1))  # type: ignore[union-attr]
        if "FINAL completeness" in prompt:
            await svc.mark_collected(send_id, operator_id=tid, dialog_id=dialog_id)
            yield StreamEvent(kind="end", text="collected")
            return
        file_id = re.search(r"file_id=([\w-]+)", prompt).group(1)  # type: ignore[union-attr]
        snap = await svc._repo.read_snapshot(send_id)
        target = next(
            (s.panel_item for s in snap.slots if not s.filled),
            snap.slots[0].panel_item,
        )
        # LAB2b: a video prompt carries an is_ultrasound judgment. "video_reject"
        # records is_ultrasound=False → the VIDEO-only CODE gate rejects as
        # NOT_AN_ULTRASOUND. Thread ctx.file_kind exactly as production `_run_record`
        # does, so the file_kind-keyed gate is exercised faithfully.
        is_ultrasound: bool | None = None
        if self.mode in ("video_accept", "video_reject"):
            is_ultrasound = self.mode == "video_accept"
        await svc.record(
            send_id=send_id,
            inp=SlottingInput(
                file_id=file_id,
                name_match=self.mode != "foreign",
                is_form=True,
                in_panel=True,
                form_date=None,
                decisions=[
                    SlotDecision(panel_item=target, analysis_name="AMH", parameters=[])
                ],
                seen_description="AMH ko'rdim",
                is_ultrasound=is_ultrasound,
            ),
            operator_id=tid,
            file_kind=ctx.file_kind,  # type: ignore[attr-defined]
            dialog_id=dialog_id,
        )
        yield StreamEvent(kind="end", text="done")


class _IntakeProvider(Provider):
    def __init__(
        self,
        *,
        pool: asyncpg.Pool,
        operator: _StubOperator,
        bot: Bot,
        redis: object,
        recorder: DialogRecorder | None = None,
    ) -> None:
        super().__init__()
        self._pool = pool
        self._operator = operator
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
            operator=self._operator,  # type: ignore[arg-type]
            bot=self._bot,
            redis=self._redis,  # type: ignore[arg-type]
            container=container,
            storage=MemoryStorage(),
            capture=capture,
            sender=GroupSender(self._bot, sleeper=_instant),
            files=FilesRepository(self._pool),
            operator_pool=LabOperatorPool("lab-op", asyncio.Semaphore(2)),
            recorder=self._recorder,
        )


async def _harness(
    db_pool: asyncpg.Pool, mode: str, *, recorder: DialogRecorder | None = None
) -> tuple[LabIntakeService, LabRepository, AsyncMock, _StubOperator, int]:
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
    operator = _StubOperator(mode)
    bot = AsyncMock(spec=Bot)
    bot.send_message.return_value = MagicMock(message_id=999)
    # Default cloud-shaped (relative) file_path → the photo/PDF path captures no
    # server copy; video tests override this with an absolute path.
    bot.get_file = AsyncMock(return_value=SimpleNamespace(file_path="photos/rel.jpg"))
    container = make_async_container(
        _IntakeProvider(
            pool=db_pool,
            operator=operator,
            bot=bot,
            redis=FakeRedis(server=FakeServer(), decode_responses=True),
            recorder=recorder,
        )
    )
    svc = await container.get(LabIntakeService)
    return svc, repo, bot, operator, send_id


async def test_happy_path_slots_and_posts_reply(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    svc, repo, bot, _op, send_id = await _harness(db_pool, "accept")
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
    assert any("🟢" in t for t in posts)  # accepted status line posted


async def test_capture_records_lab_dialog_and_links_event(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> None:
    # ф2 (§4.8/§4.9): a wired recorder → _run_operator opens ONE lab_operator
    # dialog (unregistered, per-file) closed 'answered', and the ANALYSIS_SLOTTED
    # event payload carries dialog_id — the two-way link. recorder=None (every
    # other test) proves the no-op path.
    recorder = DialogRecorder(BrainDialogsRepo(db_pool))
    svc, _repo, _bot, _op, send_id = await _harness(
        db_pool, "accept", recorder=recorder
    )
    await svc.intake_file(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=GROUP_ID,
        thread_id=THREAD_ID,
        operator_id=9,
    )
    await recorder.drain()
    row = await db_pool.fetchrow(
        "SELECT id, outcome, context FROM call_bot.brain_dialogs"
        " WHERE surface = 'lab_operator' AND initiator_id = 9 ORDER BY id DESC LIMIT 1"
    )
    assert row is not None
    assert row["outcome"] == "answered"
    assert row["context"]["send_id"] == send_id
    ev = await db_pool.fetchrow(
        "SELECT payload FROM call_bot.lab_events"
        " WHERE send_id = $1 AND event_type = $2 ORDER BY id DESC LIMIT 1",
        send_id,
        LabEventType.ANALYSIS_SLOTTED.value,
    )
    assert ev is not None
    assert ev["payload"]["dialog_id"] == row["id"]  # two-way link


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


async def test_foreign_name_rejected(db_pool: asyncpg.Pool, cleanup_lab: None) -> None:
    svc, repo, _bot, _op, send_id = await _harness(db_pool, "foreign")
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
    assert await repo.has_event(send_id, LabEventType.ANALYSIS_REJECTED)
    assert snap.trail[-1].verdict is FileVerdict.REJECTED_FOREIGN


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
    assert any("🟢" in t for t in posts)  # accepted status line posted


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
    from apps.lab.features.board.templates import BoardTemplates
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
    assert BoardTemplates.download_retrying() in posts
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
    slots = (await repo.read_snapshot(send_id)).slots
    targets = {"A": slots[0].panel_item, "B": slots[1].panel_item}
    gate = asyncio.Event()

    class _GatedOp:
        def send(
            self,
            tid: int,
            prompt: str,
            *,
            remember: bool,
            tool_context: object,
            capture: object = None,  # ф2 mock parity
        ) -> AsyncIterator[StreamEvent]:
            return self._gen(tid, prompt, tool_context)

        async def _gen(
            self, tid: int, prompt: str, ctx: object
        ) -> AsyncIterator[StreamEvent]:
            svc: LabIntakeService = await ctx.container.get(LabIntakeService)  # type: ignore[attr-defined]
            sid = int(re.search(r"send_id=(\d+)", prompt).group(1))  # type: ignore[union-attr]
            file_id = re.search(r"file_id=([\w-]+)", prompt).group(1)  # type: ignore[union-attr]
            if file_id == "A":
                await gate.wait()  # A parks in the operator until released
            await svc.record(
                send_id=sid,
                inp=SlottingInput(
                    file_id=file_id,
                    name_match=True,
                    is_form=True,
                    in_panel=True,
                    form_date=None,
                    decisions=[
                        SlotDecision(panel_item=targets[file_id], analysis_name="x")
                    ],
                    seen_description="ok",
                ),
                operator_id=tid,
                file_kind=ctx.file_kind,  # type: ignore[attr-defined]
            )
            yield StreamEvent(kind="end", text="done")

    bot = AsyncMock(spec=Bot)
    reply_ids = iter([1001, 1002, 1003, 1004])
    bot.send_message.side_effect = lambda **_k: MagicMock(message_id=next(reply_ids))
    bot.get_file = AsyncMock(return_value=SimpleNamespace(file_path="photos/rel.jpg"))
    container = make_async_container(
        _IntakeProvider(
            pool=db_pool,
            operator=_GatedOp(),  # type: ignore[arg-type]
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
    for _ in range(5):  # let A start and park in the operator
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
