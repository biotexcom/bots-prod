"""LabIntakeService orchestration — record write-path + intake_file flow."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any
from unittest.mock import MagicMock

import asyncpg
import pytest
from aiogram.exceptions import TelegramRetryAfter

from apps.lab.models.enums import FileVerdict, LabEventType, LabProgram
from apps.lab.models.snapshot import build_initial_snapshot
from apps.lab.services.slotting import SlotDecision, SlottingInput
from libs.core.timezone import now_tashkent
from libs.llm.engine.claude_process_manager import StreamEvent
from libs.models.enums import FileSource

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


async def _aiter(events: list[StreamEvent]) -> AsyncIterator[StreamEvent]:
    for e in events:
        yield e


async def test_reply_edit_survives_retry_after(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # A group edit rides the sender: a 429 is absorbed + retried transparently,
    # never raised into the intake helper.
    svc, _repo, _send_id = await make_intake_service(LabProgram.DONOR)
    svc._bot.edit_message_text.side_effect = [
        TelegramRetryAfter(method=None, message="flood", retry_after=1),  # type: ignore[arg-type]
        MagicMock(),
    ]
    await svc._edit(-100, 5, "text")
    assert svc._bot.edit_message_text.await_count == 2


async def test_record_writes_snapshot_and_returns_counts(
    make_intake_service: Callable[..., Awaitable[Any]],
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


async def test_record_video_omitted_is_ultrasound_rejected_via_file_kind(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # Proves file_kind="video" reaches apply_slotting: a video with an OMITTED
    # is_ultrasound (None) is rejected NOT_AN_ULTRASOUND — only the video gate,
    # keyed on the CODE-supplied file_kind, produces that verdict for None.
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    out = await svc.record(
        send_id=sid,
        inp=SlottingInput(
            file_id="v1",
            name_match=True,
            is_form=False,
            in_panel=True,
            form_date=None,
            decisions=[],
            seen_description="uzi",
            is_ultrasound=None,
        ),
        operator_id=7,
        file_kind="video",
    )
    assert out["verdict"] == FileVerdict.NOT_AN_ULTRASOUND.value


async def test_intake_file_captures_before_operator_with_file_id(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # 1a seam: every inbound file is captured (one files row + GCS blob) BEFORE the
    # operator runs, and the operator's ToolContext carries the code-supplied
    # file_id so read_file resolves the FileRef deterministically.
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    seen: dict[str, object] = {}

    def _send(*_a: object, **k: object) -> AsyncIterator[StreamEvent]:
        seen["ctx"] = k.get("tool_context")
        return _aiter([StreamEvent(kind="end", text="ok")])

    svc._operator.send = _send
    await svc.intake_file(
        send_id=sid,
        file_id="F1",
        file_kind="photo",
        mime="application/pdf",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    svc._capture.capture.assert_awaited_once()
    ckw = svc._capture.capture.call_args.kwargs
    assert ckw["file_id"] == "F1"
    assert ckw["source"] is FileSource.LAB
    assert ckw["contact_id"] is None
    assert ckw["mime"] == "application/pdf"
    assert seen["ctx"].file_id == "F1"  # type: ignore[attr-defined]


async def test_intake_file_retry_does_not_recapture(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # A poller re-run (attempt > 0) must NOT re-capture. Re-inserting a files row +
    # GCS blob would duplicate the archive AND a fresh row shadows the attempt-0 row
    # (by_telegram_file_id ORDER BY id DESC), so a retry whose GCS put fails would
    # mask an already-archived good blob and turn a readable file unreadable. Capture
    # happens exactly once, on attempt 0.
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._operator.send = lambda *a, **k: _aiter([StreamEvent(kind="end", text="ok")])
    for attempt in (0, 1):
        await svc.intake_file(
            send_id=sid,
            file_id="F1",
            file_kind="photo",
            mime="application/pdf",
            group_id=-100,
            thread_id=5,
            operator_id=9,
            attempt=attempt,
        )
    svc._capture.capture.assert_awaited_once()


async def test_intake_file_queues_on_claude_error(
    make_intake_service: Callable[..., Awaitable[Any]],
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
    make_intake_service: Callable[..., Awaitable[Any]],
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
    make_intake_service: Callable[..., Awaitable[Any]],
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
    make_intake_service: Callable[..., Awaitable[Any]], db_pool: asyncpg.Pool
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
    make_intake_service: Callable[..., Awaitable[Any]],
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
    make_intake_service: Callable[..., Awaitable[Any]],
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
