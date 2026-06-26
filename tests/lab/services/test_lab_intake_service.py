"""LabIntakeService orchestration — record write-path + intake_file flow."""

import asyncio
from collections.abc import AsyncIterator, Callable
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
import pytest_asyncio
from aiogram import Bot
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from lab.models.enums import FileVerdict, LabEventType, LabProgram
from lab.models.snapshot import build_initial_snapshot
from lab.repositories.lab_repo import LabRepository
from lab.services.lab_intake_service import LabIntakeService
from lab.services.slotting import SlotDecision, SlottingInput
from libs.common.timezone import now_tashkent
from libs.services.claude_process_manager import ClaudeProcessManager, StreamEvent

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


async def _aiter(events: list[StreamEvent]) -> AsyncIterator[StreamEvent]:
    for e in events:
        yield e


@pytest_asyncio.fixture(loop_scope="session")
async def make_intake_service(
    db_pool: asyncpg.Pool, cleanup_lab: None
) -> Callable[[LabProgram], object]:
    async def _make(program: LabProgram) -> tuple[LabIntakeService, LabRepository, int]:
        repo = LabRepository(db_pool)
        send_id = await repo.create_send(
            lab_id=1, program=program, passport_file_id="p"
        )
        from lab.models.snapshot import build_initial_snapshot

        await repo.set_snapshot(send_id, build_initial_snapshot(program, "X"))
        bot = AsyncMock(spec=Bot)
        bot.send_message.return_value = MagicMock(message_id=555)
        svc = LabIntakeService(
            repo=repo,
            operator=AsyncMock(spec=ClaudeProcessManager),
            bot=bot,
            redis=FakeRedis(server=FakeServer(), decode_responses=True),
            container=AsyncMock(),
        )
        return svc, repo, send_id

    return _make


async def test_record_writes_snapshot_and_returns_counts(
    make_intake_service: Callable[..., object],
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    item = (await repo.read_snapshot(sid)).slots[0].panel_item
    out = await svc.record(
        send_id=sid,
        inp=SlottingInput(
            file_id="f1",
            name_match=True,
            is_form=True,
            in_panel=True,
            form_date=None,
            decisions=[
                SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])
            ],
            seen_description="AMH",
        ),
        operator_id=9,
    )
    assert out["verdict"] == FileVerdict.ACCEPTED.value
    assert out["filled"] == 1


async def test_intake_file_queues_on_claude_error(
    make_intake_service: Callable[..., object],
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._operator.send = lambda *a, **k: _aiter(
        [StreamEvent(kind="error", text="credit_limit reached")]
    )
    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    rows = await repo.claim_due(now=now_tashkent())
    assert any(r.file_id == "f1" for r in rows)  # enqueued, not crashed


async def test_intake_file_success_edits_reply_and_header(
    make_intake_service: Callable[..., object],
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    item = (await repo.read_snapshot(sid)).slots[0].panel_item

    async def _op(*_a: object, **_k: object) -> AsyncIterator[StreamEvent]:
        await svc.record(
            send_id=sid,
            inp=SlottingInput(
                file_id="f1",
                name_match=True,
                is_form=True,
                in_panel=True,
                form_date=None,
                decisions=[
                    SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])
                ],
                seen_description="AMH ko'rdim",
            ),
            operator_id=9,
        )
        yield StreamEvent(kind="end", text="done")

    svc._operator.send = lambda *a, **k: _op()
    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    snap = await repo.read_snapshot(sid)
    assert any(s.filled and s.file_id == "f1" for s in snap.slots)
    # the reply was edited to the accepted status line (green), not a queue line
    edits = [c.kwargs["text"] for c in svc._bot.edit_message_text.await_args_list]
    assert any("🟢" in text for text in edits)


def _decision(item: str) -> SlottingInput:
    return SlottingInput(
        file_id=item,
        name_match=True,
        is_form=True,
        in_panel=True,
        form_date=None,
        decisions=[SlotDecision(panel_item=item, analysis_name="x", parameters=[])],
        seen_description="x",
    )


async def test_concurrent_records_on_same_send_keep_both_fills(
    make_intake_service: Callable[..., object],
) -> None:
    # Regression for the lost-update: two files for the SAME send fill DIFFERENT
    # slots concurrently. The atomic read-under-lock must preserve BOTH fills.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    slots = (await repo.read_snapshot(sid)).slots
    item_a, item_b = slots[0].panel_item, slots[1].panel_item
    await asyncio.gather(
        svc.record(send_id=sid, inp=_decision(item_a), operator_id=1),
        svc.record(send_id=sid, inp=_decision(item_b), operator_id=2),
    )
    filled = {s.panel_item for s in (await repo.read_snapshot(sid)).slots if s.filled}
    assert {item_a, item_b} <= filled  # neither fill was clobbered


async def test_mark_collected_gating(
    make_intake_service: Callable[..., object], db_pool: asyncpg.Pool
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    # incomplete panel → refused, no COLLECTED event
    out = await svc.mark_collected(sid, operator_id=9)
    assert out == {"ok": False, "reason": "not_all_slots_filled"}
    assert not await repo.has_event(sid, LabEventType.COLLECTED)
    # fill every slot, then collect → ok
    snap = build_initial_snapshot(LabProgram.DONOR, "X")
    full = snap.model_copy(
        update={"slots": [s.model_copy(update={"filled": True}) for s in snap.slots]}
    )
    await repo.set_snapshot(sid, full)
    assert (await svc.mark_collected(sid, operator_id=9)) == {"ok": True}
    # second call is idempotent — no duplicate COLLECTED event
    assert (await svc.mark_collected(sid, operator_id=9)) == {
        "ok": True,
        "reason": "already_collected",
    }
    count = await db_pool.fetchval(
        "SELECT count(*) FROM call_bot.lab_events WHERE send_id=$1 AND event_type=$2",
        sid,
        LabEventType.COLLECTED.value,
    )
    assert count == 1


async def test_intake_file_queues_when_operator_ends_without_recording(
    make_intake_service: Callable[..., object],
) -> None:
    # no_trail defensive path: operator ends cleanly but never called
    # record_analysis → the file must be parked, never silently dropped.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._operator.send = lambda *a, **k: _aiter([StreamEvent(kind="end", text="ok")])
    resolved = await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    assert resolved is False
    assert any(r.file_id == "f1" for r in await repo.claim_due(now=now_tashkent()))
    assert await repo.has_event(sid, LabEventType.FILE_QUEUED)


async def test_intake_file_parks_on_unexpected_error(
    make_intake_service: Callable[..., object],
) -> None:
    # An unexpected infra error (download blows up) must NOT raise, NOT leave a
    # stuck reply, and NOT lose the file — it is parked for the poller.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._bot.download.side_effect = RuntimeError("network blip")
    resolved = await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    assert resolved is False  # never raised
    rows = await repo.claim_due(now=now_tashkent())
    assert any(r.file_id == "f1" and r.category == "transient" for r in rows)
