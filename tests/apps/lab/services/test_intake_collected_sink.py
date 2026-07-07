"""mark_collected → CandidateLabSink.analyses_collected with the serialized
deviations payload (1d Task 7) — real repo + snapshot, mocked sink."""

from __future__ import annotations

import asyncio
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import asyncpg
import pytest
import structlog
from aiogram import Bot
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.lab.models.enums import LabProgram
from apps.lab.models.snapshot import Parameter, build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.lab_intake_service import LabIntakeService
from libs.files.repo import FilesRepository
from libs.llm.engine.claude_pool import LabOperatorPool
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.telegram.group_sender import GroupSender
from tests.apps.lab.services.conftest import _instant
from tests.conftest import create_test_contact_pg

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_TODAY = date(2026, 7, 8)


async def _make_service(
    db_pool: asyncpg.Pool, *, contact_id: int | None, sink: AsyncMock
) -> tuple[LabIntakeService, LabRepository, int]:
    repo = LabRepository(db_pool)
    send_id = await repo.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=contact_id,
    )
    snap = build_initial_snapshot(LabProgram.DONOR, "X")
    deviant = Parameter(
        name="ТТГ",
        value="9.1",
        unit="мкМЕ/мл",
        reference="0.4–4.0",
        flag="above",
        ref_version="DiaLab-2026",
        extraction_confidence="low",
        needs_review=True,
    )
    slots = [
        s.model_copy(
            update={
                "filled": True,
                "parameters": [deviant] if i == 0 else list(s.parameters),
            }
        )
        for i, s in enumerate(snap.slots)
    ]
    await repo.set_snapshot(send_id, snap.model_copy(update={"slots": slots}))
    bot = AsyncMock(spec=Bot)
    bot.send_message.return_value = MagicMock(message_id=555)
    bot.get_file = AsyncMock(return_value=SimpleNamespace(file_path="p/rel.jpg"))
    files = AsyncMock(spec=FilesRepository)
    files.by_telegram_file_id.return_value = None
    svc = LabIntakeService(
        repo=repo,
        operator=AsyncMock(spec=ClaudeProcessManager),
        bot=bot,
        redis=FakeRedis(server=FakeServer(), decode_responses=True),
        container=AsyncMock(),
        capture=AsyncMock(),
        sender=GroupSender(bot, sleeper=_instant),
        files=files,
        operator_pool=LabOperatorPool("lab-op", asyncio.Semaphore(2)),
        sink=sink,
    )
    return svc, repo, send_id


async def test_mark_collected_passes_deviations(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    contact = await create_test_contact_pg(db_pool, name="Collected Girl")
    sink = AsyncMock()
    with patch(
        "apps.lab.services.lab_intake_service.business_today",
        return_value=_TODAY,
    ):
        svc, _repo, send_id = await _make_service(
            db_pool, contact_id=contact.id, sink=sink
        )
        out = await svc.mark_collected(send_id, operator_id=9)

    assert out == {"ok": True}
    sink.analyses_collected.assert_awaited_once()
    kwargs = sink.analyses_collected.await_args.kwargs
    assert kwargs["contact_id"] == contact.id
    assert kwargs["send_id"] == send_id
    assert kwargs["collected_on"] == _TODAY
    assert kwargs["deviations"] == [
        {
            "panel_item": kwargs["deviations"][0]["panel_item"],
            "name": "ТТГ",
            "value": "9.1",
            "unit": "мкМЕ/мл",
            "reference": "0.4–4.0",
            "flag": "above",
            # Task 17: §9А(в) provenance rides the manager-facing payload too.
            "ref_version": "DiaLab-2026",
            "extraction_confidence": "low",
            "needs_review": True,
        }
    ]


async def test_mark_collected_null_contact_skips_sink(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
) -> None:
    sink = AsyncMock()
    svc, _repo, send_id = await _make_service(db_pool, contact_id=None, sink=sink)

    out = await svc.mark_collected(send_id, operator_id=9)

    assert out == {"ok": True}
    sink.analyses_collected.assert_not_awaited()


async def test_mark_collected_sink_failure_never_breaks_lab_ui(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    contact = await create_test_contact_pg(db_pool, name="Sink Down Girl")
    sink = AsyncMock()
    # H2: an INFRA failure (connection down) is swallowed — the lab UI keeps
    # working and the milestone replays; a BUG would propagate (separate test).
    sink.analyses_collected.side_effect = ConnectionError("potential db down")
    svc, _repo, send_id = await _make_service(db_pool, contact_id=contact.id, sink=sink)

    with structlog.testing.capture_logs() as logs:
        out = await svc.mark_collected(send_id, operator_id=9)  # must not raise

    assert out == {"ok": True}
    assert any(
        e["event"] == "lab_sink_write_failed" and e["log_level"] == "error"
        for e in logs
    )


async def test_already_collected_does_not_resink(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    contact = await create_test_contact_pg(db_pool, name="Twice Girl")
    sink = AsyncMock()
    svc, _repo, send_id = await _make_service(db_pool, contact_id=contact.id, sink=sink)

    await svc.mark_collected(send_id, operator_id=9)
    await svc.mark_collected(send_id, operator_id=9)  # idempotent repeat

    sink.analyses_collected.assert_awaited_once()


async def test_sink_failure_keeps_flag_false_then_replays(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
) -> None:
    # H2: a sink infra failure leaves collected_reported False → the NEXT
    # mark_collected (already_collected) replays the report and sets the flag.
    contact = await create_test_contact_pg(db_pool, name="Replay Girl")
    sink = AsyncMock()
    sink.analyses_collected.side_effect = [ConnectionError("down"), None]
    svc, repo, send_id = await _make_service(db_pool, contact_id=contact.id, sink=sink)

    await svc.mark_collected(send_id, operator_id=9)  # collects; sink fails
    assert (await repo.read_snapshot(send_id)).collected_reported is False

    await svc.mark_collected(send_id, operator_id=9)  # already_collected → replay
    assert sink.analyses_collected.await_count == 2
    assert (await repo.read_snapshot(send_id)).collected_reported is True


async def test_deviations_bug_propagates_not_swallowed(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # H2: a BUG in the deviations build (not infra) must PROPAGATE, never be
    # masked as a swallowed sink failure.
    contact = await create_test_contact_pg(db_pool, name="Bug Girl")
    sink = AsyncMock()
    svc, _repo, send_id = await _make_service(db_pool, contact_id=contact.id, sink=sink)

    def _boom(_snap: object) -> list[object]:
        raise KeyError("deviations bug")

    monkeypatch.setattr(
        "apps.lab.services.lab_intake_service.snapshot_deviations", _boom
    )
    with pytest.raises(KeyError):
        await svc.mark_collected(send_id, operator_id=9)
