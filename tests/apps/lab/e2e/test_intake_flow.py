"""E2E intake flow — handler-to-DB through a stub lab-operator that drives the
real `record_analysis` write-path via the tool container (the MCP1 seam), real
slotting, real snapshot/event persistence, real reply edits. Only the Claude
process + Telegram transport are mocked.
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
from aiogram import Bot
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.lab.models.enums import FileVerdict, LabEventType, LabProgram
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.intake_queue_poller import _poll_due
from apps.lab.services.lab_intake_service import LabIntakeService
from apps.lab.services.slotting import SlotDecision, SlottingInput
from libs.core.lab_registry import LabConfig
from libs.core.timezone import now_tashkent
from libs.llm.engine.claude_process_manager import StreamEvent

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

LAB_ID = 7
GROUP_ID = -100
THREAD_ID = 5
REGISTRY = {
    LAB_ID: LabConfig(
        lab_id=LAB_ID, name="L", group_id=GROUP_ID, board_topic_id=2, panel="donor"
    )
}


class _StubOperator:
    """A controllable stand-in for the lab-operator CLI: on `send` it drives the
    real `record_analysis` / `mark_collected` service path via the tool container."""

    def __init__(self, mode: str = "accept") -> None:
        self.mode = mode

    def send(
        self, tid: int, prompt: str, *, remember: bool, tool_context: object
    ) -> AsyncIterator[StreamEvent]:
        return self._gen(tid, prompt, tool_context)

    async def _gen(
        self, tid: int, prompt: str, ctx: object
    ) -> AsyncIterator[StreamEvent]:
        if self.mode == "error":
            yield StreamEvent(kind="error", text="credit_limit reached")
            return
        svc: LabIntakeService = await ctx.container.get(LabIntakeService)  # type: ignore[attr-defined]
        send_id = int(re.search(r"send_id=(\d+)", prompt).group(1))  # type: ignore[union-attr]
        if "FINAL completeness" in prompt:
            await svc.mark_collected(send_id, operator_id=tid)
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
    ) -> None:
        super().__init__()
        self._pool = pool
        self._operator = operator
        self._bot = bot
        self._redis = redis

    @provide(scope=Scope.APP)
    def intake(self, container: AsyncContainer) -> LabIntakeService:
        return LabIntakeService(
            repo=LabRepository(self._pool),
            operator=self._operator,  # type: ignore[arg-type]
            bot=self._bot,
            redis=self._redis,  # type: ignore[arg-type]
            container=container,
        )


async def _harness(
    db_pool: asyncpg.Pool, mode: str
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
        )
    )
    svc = await container.get(LabIntakeService)
    return svc, repo, bot, operator, send_id


async def test_happy_path_slots_and_edits_reply(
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
    edits = [c.kwargs.get("text", "") for c in bot.edit_message_text.await_args_list]
    assert any("🟢" in t for t in edits)  # accepted status line shown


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
    queued = await repo.claim_due(now=now_tashkent())
    assert any(r.file_id == "f1" for r in queued)
    # Claude back → the poller re-runs and resolves it
    operator.mode = "accept"
    await _poll_due(repo, REGISTRY, svc, now=now_tashkent())
    snap = await repo.read_snapshot(send_id)
    assert any(s.filled and s.file_id == "f1" for s in snap.slots)
    assert not await repo.claim_due(now=now_tashkent() + timedelta(days=1))


def _montage_file(tmp_path: Path) -> Path:
    """A real on-disk montage (extract_montage always writes one) so the byte-size
    log can stat it; the service deletes it in `finally`."""
    montage = tmp_path / "montage.jpg"
    montage.write_bytes(b"\xff\xd8\xff montage")
    return montage


async def test_video_happy_path_slots_and_stores_video_id(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    svc, repo, bot, _op, send_id = await _harness(db_pool, "video_accept")
    bot.get_file = AsyncMock(return_value=SimpleNamespace(file_path="/data/v1.mp4"))
    monkeypatch.setattr(
        "apps.lab.services.lab_intake_service.extract_montage",
        AsyncMock(return_value=_montage_file(tmp_path)),
    )
    await svc.intake_file(
        send_id=send_id,
        file_id="v1",
        file_kind="video",
        group_id=GROUP_ID,
        thread_id=THREAD_ID,
        operator_id=9,
    )
    snap = await repo.read_snapshot(send_id)
    assert any(s.filled and s.file_id == "v1" for s in snap.slots)
    assert snap.trail[-1].file_id == "v1"  # the VIDEO id stored, not the montage
    assert await repo.has_event(send_id, LabEventType.ANALYSIS_SLOTTED)
    edits = [c.kwargs.get("text", "") for c in bot.edit_message_text.await_args_list]
    assert any("🟢" in t for t in edits)  # accepted status line


async def test_video_not_an_ultrasound_rejected(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    svc, repo, bot, _op, send_id = await _harness(db_pool, "video_reject")
    bot.get_file = AsyncMock(return_value=SimpleNamespace(file_path="/data/v1.mp4"))
    monkeypatch.setattr(
        "apps.lab.services.lab_intake_service.extract_montage",
        AsyncMock(return_value=_montage_file(tmp_path)),
    )
    await svc.intake_file(
        send_id=send_id,
        file_id="v1",
        file_kind="video",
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
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    from apps.lab.services.video_frames import VideoExtractError

    svc, repo, _bot, _op, send_id = await _harness(db_pool, "video_accept")
    _bot.get_file = AsyncMock(return_value=SimpleNamespace(file_path="/data/v1.mp4"))
    # First pass: ffmpeg fails → parked. Retry: succeeds → slotted.
    monkeypatch.setattr(
        "apps.lab.services.lab_intake_service.extract_montage",
        AsyncMock(
            side_effect=[VideoExtractError("ffmpeg exit 1"), _montage_file(tmp_path)]
        ),
    )
    await svc.intake_file(
        send_id=send_id,
        file_id="v1",
        file_kind="video",
        group_id=GROUP_ID,
        thread_id=THREAD_ID,
        operator_id=9,
    )
    queued = await repo.claim_due(now=now_tashkent())
    assert any(r.file_id == "v1" and r.file_kind == "video" for r in queued)
    # The poller re-runs the video branch with a now-healthy ffmpeg → resolved.
    await _poll_due(repo, REGISTRY, svc, now=now_tashkent())
    snap = await repo.read_snapshot(send_id)
    assert any(s.filled and s.file_id == "v1" for s in snap.slots)
    assert not await repo.claim_due(now=now_tashkent() + timedelta(days=1))
