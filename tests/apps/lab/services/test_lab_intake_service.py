"""LabIntakeService orchestration — record write-path + intake_file flow."""

import asyncio
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import date, timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest
import structlog.testing
from aiogram.exceptions import TelegramNetworkError

from apps.lab.features.board.templates import BRAIN_WORDED_VERDICTS, SILENT_VERDICTS
from apps.lab.models.enums import FileVerdict, LabEventType, LabProgram
from apps.lab.models.snapshot import FileTrail, build_initial_snapshot
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services import lab_intake_service
from apps.lab.services.slot_matcher import EscalationReason, match_perception
from apps.lab.services.slotting import SlotDecision, SlottingInput
from libs.core.timezone import now_tashkent
from libs.files.capture import CaptureResult
from libs.flows.observer_proposals import PendingGlanceFile
from libs.llm.engine.claude_process_manager import StreamEvent
from libs.llm.engine.document_reader import DocumentFacts
from libs.models.enums import FileCategory, FileSource, Surface
from libs.vision.prompt import DocType
from libs.vision.reader import FileRef
from tests.apps.lab.services.conftest import (
    _stub_eye_escalates,
    _stub_eye_infra_error,
    _stub_eye_not_in_panel,
    _stub_operator_records_full_panel,
    _stub_operator_records_trail,
)

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


async def _aiter(events: list[StreamEvent]) -> AsyncIterator[StreamEvent]:
    for e in events:
        yield e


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


async def test_intake_file_captures_before_the_read_with_file_id(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # 1a seam, lab-one §4.13: every inbound file is captured (one files row +
    # GCS blob) BEFORE it is read, and the read is claimed by the CODE-supplied
    # file_id so the FileRef resolves deterministically.
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    _stub_eye_escalates(svc)

    await svc.intake_file(
        send_id=sid,
        file_id="f-abc",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )

    svc._capture.capture_and_classify.assert_awaited_once()
    svc._prefetcher.claim.assert_awaited_once_with("f-abc")


async def test_perceive_falls_back_to_a_live_read_on_a_prefetch_miss(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # `_perceive`'s own contract: "a miss is only slower, never wrong". Every
    # OTHER test in this file stubs `_prefetcher.claim` to return the desired
    # DocumentFacts directly (a HIT) — none exercises a genuine MISS (no entry,
    # TTL evicted, or a crashed read all return None), which must still fall
    # through to a LIVE read via `self._reader`, never degrade to unreadable().
    svc, _repo, _sid = await make_intake_service(LabProgram.DONOR)
    svc._prefetcher.claim = AsyncMock(return_value=None)
    live_facts = DocumentFacts(
        doc_type=DocType.ANALYSIS_FORM.value,
        structured={"patient_name": "X", "analyses": []},
        parse_ok=True,
    )
    svc._reader.read = AsyncMock(return_value=live_facts)

    facts = await svc._perceive("f-miss", mime="image/jpeg", operator_id=9)

    svc._reader.read.assert_awaited_once()
    assert facts is live_facts


async def test_recapture_skipped_when_files_row_exists(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # fix-2 §4.11а B2: capture is idempotent by PROBE, not attempt counter. A files
    # row already exists for this telegram file_id → skip capture (a NULL-gs_uri row
    # is repaired by the hourly gcs-reupload job); a re-run never duplicates.
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._files.by_telegram_file_id.return_value = MagicMock(
        gs_uri="gs://x", category=FileCategory.ANALYSIS_FORM, content_hash=None
    )
    _stub_eye_escalates(svc)
    await svc.intake_file(
        send_id=sid,
        file_id="F1",
        file_kind="photo",
        mime="application/pdf",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    svc._capture.capture_and_classify.assert_not_awaited()


async def test_intake_file_queues_on_a_vision_infra_error(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # lab-one §4.13: the paid operator is gone, but the PARK path survives for
    # the eye being down — the file was never really looked at, so retrying it
    # can still work. (A business-unreadable file escalates instead.)
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    _stub_eye_infra_error(svc)
    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    # journal-first: the row is re-dued into the future on the engine error.
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert any(r.file_id == "f1" for r in rows)  # journaled, not crashed


async def test_an_accepted_file_fills_its_slot_and_says_NOTHING(
    make_intake_service: Callable[..., Awaitable[Any]], db_pool: asyncpg.Pool
) -> None:
    # f8c row 24: exactly ONE outcome reply is POSTED (not edited) as a native
    # reply to the file message; no edit_message_text; set_queue_reply stores the
    # posted id against the row.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)

    _stub_operator_records_trail(svc, repo, sid, file_id="f1")

    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
        source_message_id=333,
    )
    snap = await repo.read_snapshot(sid)
    assert any(s.filled and s.file_id == "f1" for s in snap.slots)
    # lab-one §4.15 (owner): the slot card is the whole confirmation —
    # an accepted file produces NO message at all.
    svc._bot.send_message.assert_not_awaited()
    # the posted id (555, the fixture default) is persisted against the row
    reply_id = await db_pool.fetchval(
        "SELECT reply_message_id FROM call_bot.lab_intake_queue "
        "WHERE send_id=$1 AND file_id='f1'",
        sid,
    )
    # …and nothing is persisted against the row either: there is no reply id
    # to remember (lab-one §4.15).
    assert reply_id is None


async def test_an_accepted_file_never_calls_set_queue_reply(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The row above (test_an_accepted_file_fills_its_slot_and_says_NOTHING)
    # asserts `reply_message_id IS NULL` — but that column starts NULL, so it
    # reads the same whether `_finalize_recorded` skips the write or writes
    # NULL itself (lab_intake_service.py's `mid is not None` guard). Spy on
    # the repo call directly: a silent verdict must never reach it at all.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    _stub_operator_records_trail(svc, repo, sid, file_id="f1")
    spy = AsyncMock()
    monkeypatch.setattr(LabRepository, "set_queue_reply", spy)

    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
        source_message_id=333,
    )

    spy.assert_not_awaited()


async def test_sync_card_edits_both_copies_with_keyboards(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # _sync_card repaints BOTH the pinned topic card and the board card, each
    # edit carrying its keyboard (an edit without reply_markup would strip the
    # buttons). queue №10: the edit sends a block tree, not a caption.
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    await repo.set_board_message_id(send_id, 42)
    await repo.set_header_message_id(send_id, 99)
    snap = await repo.read_snapshot(send_id)
    await svc._sync_card(send_id, group_id=-100, snapshot=snap)
    calls = svc._bot.edit_message_text.await_args_list
    assert len(calls) == 2  # pinned card + board card
    assert all(c.kwargs.get("reply_markup") is not None for c in calls)


async def test_sync_card_always_repaints_the_full_collapsed_checklist(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """queue №10 replaced F2-54 («repaint in the operator's persisted view»)
    with something simpler: there IS no bot-side view any more. Every repaint
    carries all three groups, collapsed, and the client remembers what it had
    open — so an accepted file can no longer close a list the operator opened,
    nor pop one open that he had shut."""
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    await repo.set_board_message_id(send_id, 42)
    snap = await repo.read_snapshot(send_id)

    await svc._sync_card(send_id, group_id=-100, snapshot=snap)

    (board_call,) = svc._bot.edit_message_text.await_args_list
    tree = board_call.kwargs["rich_message"].model_dump(exclude_none=True)
    groups = [b for b in tree["blocks"] if b.get("type") == "details"]
    assert groups and all(g["is_open"] is False for g in groups)


async def test_sync_card_logs_when_edit_fails(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # F1 (silent-failure): a card repaint that raises a non-benign BadRequest must
    # NOT be swallowed silently — otherwise the operator sees a frozen card (no 🟢
    # flip) with zero trace. The failure surfaces at warning (→ error topic).
    import structlog
    from aiogram.exceptions import TelegramBadRequest

    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    await repo.set_board_message_id(send_id, 42)
    await repo.set_header_message_id(send_id, 99)
    snap = await repo.read_snapshot(send_id)
    svc._bot.edit_message_text.side_effect = TelegramBadRequest(
        method=MagicMock(), message="Bad Request: BLOCKS_TOO_LONG"
    )
    with structlog.testing.capture_logs() as logs:
        await svc._sync_card(send_id, group_id=-100, snapshot=snap)
    assert any(e["event"] == "lab_card_sync_failed" for e in logs)


async def test_a_lost_lab_twin_is_paged_and_recreated(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """fix-4 F2-62, the lab half the owner asked to check: «сегодняшняя
    подавленная-«benign» ветка `lab_card_sync_failed` на WARNING — кандидат на
    то же правило "пересоздать, не пропустить"». A vanished card is now paged
    at ERROR and re-posted, and the fresh id is rebound."""
    import structlog
    from aiogram.exceptions import TelegramNotFound

    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    await repo.set_board_message_id(send_id, 42)
    await repo.set_header_message_id(send_id, 99)
    await repo.set_topic_thread(send_id, 500, restored=False, created_by=0)
    snap = await repo.read_snapshot(send_id)
    # the pinned topic card is gone; the board card still edits. T32 paints the
    # BOARD copy first (the topic card's 🗂 link carries its message id), so the
    # board's edit is the first side effect and the topic's is the second.
    svc._bot.edit_message_text.side_effect = [
        None,
        TelegramNotFound(method=MagicMock(), message="message to edit not found"),
    ]

    with structlog.testing.capture_logs() as logs:
        await svc._sync_card(send_id, group_id=-100, snapshot=snap)

    lost = [e for e in logs if e["event"] == "lab_card_copy_lost"]
    assert [e["copy"] for e in lost] == ["topic"]
    svc._bot.send_rich_message.assert_awaited_once()
    svc._bot.pin_chat_message.assert_awaited_once()
    fresh = await repo.read_snapshot(send_id)
    assert fresh.header_message_id not in (None, 99)  # rebound to the new card


async def test_a_recreate_pin_failure_still_binds_the_fresh_card(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """fix-4 post-work (silent-failure review): the fresh post is bound BEFORE
    the pin — a pin refusal (no rights, transient) must not orphan the card, or
    every later sync would post yet another duplicate."""
    import structlog
    from aiogram.exceptions import TelegramForbiddenError, TelegramNotFound

    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    await repo.set_header_message_id(send_id, 99)
    await repo.set_topic_thread(send_id, 500, restored=False, created_by=0)
    snap = await repo.read_snapshot(send_id)
    svc._bot.edit_message_text.side_effect = TelegramNotFound(
        method=MagicMock(), message="message to edit not found"
    )
    svc._bot.pin_chat_message.side_effect = TelegramForbiddenError(
        method=MagicMock(), message="not enough rights"
    )

    with structlog.testing.capture_logs() as logs:
        await svc._sync_card(send_id, group_id=-100, snapshot=snap)  # no raise

    assert any(e["event"] == "lab_card_recreate_pin_failed" for e in logs)
    fresh = await repo.read_snapshot(send_id)
    assert fresh.header_message_id not in (None, 99)  # bound despite the pin


async def test_a_failed_topic_recreate_never_skips_the_board_one(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """fix-4 post-work (silent-failure review): each recreate degrades on its
    own — a topic recreate that dies must still let the board twin recover."""
    import structlog
    from aiogram.exceptions import TelegramBadRequest, TelegramNotFound

    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    await repo.set_board_message_id(send_id, 42)
    await repo.set_header_message_id(send_id, 99)
    await repo.set_topic_thread(send_id, 500, restored=False, created_by=0)
    snap = await repo.read_snapshot(send_id)
    # BOTH twins are lost; the topic RE-POST itself then dies
    svc._bot.edit_message_text.side_effect = TelegramNotFound(
        method=MagicMock(), message="message to edit not found"
    )
    # T32 order: the BOARD copy is recreated first, then the topic one.
    svc._bot.send_rich_message.side_effect = [
        MagicMock(message_id=777),
        TelegramBadRequest(method=MagicMock(), message="thread is gone"),
    ]

    with structlog.testing.capture_logs() as logs:
        await svc._sync_card(send_id, group_id=-100, snapshot=snap)  # no raise

    failed = [e for e in logs if e["event"] == "lab_card_copy_recreate_failed"]
    assert [e["copy"] for e in failed] == ["topic"]
    fresh_send = await repo.get(send_id)
    assert fresh_send is not None
    assert fresh_send.board_message_id == 777  # the sibling still recovered


async def test_stage_machinery_is_gone() -> None:
    # The ladder-stage hook, its strong-ref set and edit_reply are deleted (f8c
    # row 24) — pin their absence so nothing resurrects the ticker.
    from apps.lab.services.lab_intake_service import LabIntakeService

    for gone in ("_make_stage_hook", "_on_stage_done", "edit_reply", "_ensure_reply"):
        assert not hasattr(LabIntakeService, gone)
    assert "_stage_tasks" not in LabIntakeService.__slots__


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
    # fix-1 F2-59: this panel is ALL-NORMAL, so the belt now requires the
    # operator's live manager-card summary before anything is written.
    collect = {"composed_ru": "Все в норме.", "composed_uz": "Hammasi normada."}
    assert (await svc.mark_collected(sid, operator_id=9, **collect)) == {"ok": True}
    # second call is idempotent — no duplicate COLLECTED event
    assert (await svc.mark_collected(sid, operator_id=9, **collect)) == {
        "ok": True,
        "reason": "already_collected",
    }
    count = await db_pool.fetchval(
        "SELECT count(*) FROM call_bot.lab_events WHERE send_id=$1 AND event_type=$2",
        sid,
        LabEventType.COLLECTED.value,
    )
    assert count == 1


async def test_render_failure_after_record_never_parks(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # F-C4: the outcome POST blowing up must NOT queue a re-run (false Dublikat).
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    _stub_operator_records_trail(svc, repo, send_id, file_id="f1")
    svc._bot.send_message.side_effect = RuntimeError("post bug")
    resolved = await svc.intake_file(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )
    assert resolved is True  # a RENDER failure ≠ processing
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert not [r for r in rows if r.file_id == "f1"]  # done, not re-dued


async def test_an_unreadable_file_forks_and_never_queues(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # lab-one §4.13: an unreadable file is an EXCEPTION — it goes to the
    # conversational operator as a marker line and the row is closed. It is not
    # queued (retrying identical bytes would read the same blur) and it gets no
    # code-voice reply: the operator's own sentence is the answer.
    from libs.flows.topic_turns import TopicTurnConductor

    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock(spec=TopicTurnConductor)
    _stub_eye_escalates(svc)
    resolved = await svc.intake_file(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )
    assert resolved is True
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert not [r for r in rows if r.file_id == "f1"]
    svc._conductor.submit.assert_awaited_once()
    svc._bot.send_message.assert_not_awaited()


async def _write_trail(svc: Any, repo: Any, send_id: int, *, file_id: str) -> None:
    """Write a real ACCEPTED trail via the record write-path (no operator run)."""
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


async def test_repaint_from_trail_repaints_without_operator(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    await _write_trail(svc, repo, send_id, file_id="f1")  # via svc.record(...)
    outcome = await svc.repaint_from_trail(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        reply_id=None,
        operator_id=0,
    )
    assert outcome.repainted is True
    svc._prefetcher.claim.assert_not_awaited()  # NO second paid read
    # lab-one §4.15: the repaint honours the silence too — without this the
    # deleted «🟢 Принято» would come back on any crash-recovery repaint.
    svc._bot.send_message.assert_not_awaited()


async def test_repaint_returns_false_without_trail(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, _repo, send_id = await make_intake_service(LabProgram.DONOR)
    outcome = await svc.repaint_from_trail(
        send_id=send_id,
        file_id="ghost",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        reply_id=5,
        operator_id=0,
    )
    assert outcome.repainted is False


async def test_completion_runs_even_when_render_fails(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # self-review find §4.2: the LAST file records; the outcome POST crashes; the
    # completeness check must still fire (no more files are coming).
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    _stub_operator_records_full_panel(svc, repo, send_id, file_id="f1")
    svc._bot.send_message.side_effect = RuntimeError("post bug")
    complete_collection = AsyncMock()
    # __slots__ forbids shadowing the bound method on the instance — patch the
    # class attribute (an AsyncMock is not a descriptor, so `self` is not bound).
    monkeypatch.setattr(svc.__class__, "complete_collection", complete_collection)
    await svc.intake_file(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )
    complete_collection.assert_awaited_once()


async def test_completion_raise_redues_but_does_not_reread(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # F3: the LAST file records (trail written), then the completeness turn RAISES.
    # A RAISED completion is treated like a RETURNED error — re-due (so the poller
    # re-attempts the check and the 🟢 flip is never stranded), bounded by MAX_ATTEMPTS
    # and loud each time. #11 still holds: the recorded file is NEVER re-read / parked —
    # only the completeness CHECK retries, so the reply keeps its verdict line.
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    _stub_operator_records_full_panel(svc, repo, send_id, file_id="f1")

    async def _boom(*_a: object, **_kw: object) -> None:
        raise RuntimeError("completion turn died")

    # __slots__ forbids shadowing the bound method on the instance — patch the class.
    monkeypatch.setattr(svc.__class__, "complete_collection", _boom)
    resolved = await svc.intake_file(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )
    assert resolved is False  # re-dued → poller re-attempts the check
    (row,) = await repo.claim_due(now=now_tashkent() + timedelta(seconds=61))
    assert row.status == "queued"  # re-dued, NOT marked done
    # lab-one §4.15: the file was ACCEPTED, so nothing was posted at all — the
    # point that survives is that it is not parked or re-read.
    svc._bot.send_message.assert_not_awaited()


async def test_completion_error_redues_not_done(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # H1: the LAST file records (full panel), then the completeness turn errors.
    # The row is RE-DUED (queued), never marked done, and the error surfaces at
    # ERROR (→ error topic via the choke point) — never a silent stall.
    import structlog

    svc, repo, sid = await make_intake_service(LabProgram.DONOR)

    _stub_operator_records_full_panel(svc, repo, sid, file_id="f1")
    # lab-one §4.14: the completion turn is the TOPIC operator, and it fails.
    svc._dialog.send = MagicMock(
        side_effect=lambda *a, **k: _aiter(
            [StreamEvent(kind="error", text="Claude down")]
        )
    )
    with structlog.testing.capture_logs() as logs:
        ok = await svc.intake_file(
            send_id=sid,
            file_id="f1",
            file_kind="photo",
            group_id=-100,
            thread_id=7,
            operator_id=5,
        )
    assert ok is False  # completion failed → not done
    (row,) = await repo.claim_due(now=now_tashkent() + timedelta(seconds=61))
    assert row.status == "queued"  # re-dued, NOT done
    assert any(
        e["event"] == "lab_intake_error" and e["log_level"] == "error" for e in logs
    )


async def test_completion_error_on_poller_retry_returns_false(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # code-review #1: on a poller RETRY (attempt>0 → intake_file holds NO queue_id)
    # that records the file for the FIRST time then hits a final_check error, the H1
    # re-due was gated on `queue_id is not None`, so it returned True → the poller
    # marked the row done → the card never went 🟢 and the girl was never notified.
    # The return MUST be False so the poller bumps + re-attempts (bounded by cap).
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)

    _stub_operator_records_full_panel(svc, repo, sid, file_id="f1")
    # lab-one §4.14: the completion turn is the TOPIC operator, and it fails.
    svc._dialog.send = MagicMock(
        side_effect=lambda *a, **k: _aiter(
            [StreamEvent(kind="error", text="Claude down")]
        )
    )
    ok = await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=7,
        operator_id=5,
        attempt=1,  # poller retry: intake_file holds NO queue_id of its own
    )
    assert ok is False  # → poller bumps + re-attempts, never mark_done


async def test_poller_retry_forks_the_refusal_and_persists_no_reply_id(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # Owner 2026-08-09: a refusal is worded by the brain — the fork returns no
    # message id, so the poller's row keeps reply_message_id NULL (a repaint may
    # legitimately restate the fact once, the wrong-dob precedent).
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock()
    qid = await repo.enqueue(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        thread_id=9,
        category="transient",
        next_attempt_at=now_tashkent(),
        status="queued",
    )
    _stub_eye_not_in_panel(svc)
    resolved = await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=5,
        attempt=1,
        queue_row_id=qid,
    )
    assert resolved is True
    svc._conductor.submit.assert_awaited_once()
    (row,) = await repo.claim_due(now=now_tashkent() + timedelta(hours=3))
    assert row.id == qid and row.reply_message_id is None


async def test_intake_file_parks_on_unexpected_error(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # An unexpected infra error AFTER the journal row exists must NOT raise and must
    # re-due the existing row (never lose the file). SILENT in-topic (f8c clarify 5):
    # nothing is posted — the error-topic traceback is the record.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._capture.capture_and_classify.side_effect = RuntimeError("blip")  # catch-all
    resolved = await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    assert resolved is False  # never raised
    svc._bot.send_message.assert_not_awaited()  # silent in-topic
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert any(r.file_id == "f1" and r.category == "transient" for r in rows)


_FILE_REF = FileRef(gs_uri="gs://b/k", mime="application/pdf", file_id="x")


async def test_journal_precedes_the_download_and_engine_error_is_silent(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # fix-2 §4.11а: the journal row is FIRST OF ALL (born before download+capture).
    # f8c clarify 5: an engine error posts NOTHING in-topic — only re-dues + pages.
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    order: list[str] = []

    async def record_classify(**kw: object) -> tuple[FileRef, int, FileCategory]:
        order.append("capture")
        return _FILE_REF, 1, FileCategory.ANALYSIS_FORM

    svc._capture.capture_and_classify.side_effect = record_classify
    _stub_eye_infra_error(svc)
    await svc.intake_file(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=1,
        source_message_id=333,
    )
    assert order == ["capture"]  # capture ran
    svc._bot.send_message.assert_not_awaited()  # engine error → silent in-topic
    # the journal row was born processing FIRST, re-dued, no anchor persisted
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1), limit=10)
    assert any(r.file_id == "f1" and r.reply_message_id is None for r in rows)


async def test_download_failure_redues_SILENTLY(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # lab-one §4.16: at most ONE visible outcome per file. A download failure at
    # attempt 0 re-dues the journal row (queued, claimable at 60 s not 900) and
    # says NOTHING — a retry that will probably succeed is not an outcome, and
    # the poller's dead-letter line is the single terminal notice if the
    # retries really run out. The file is never lost.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._bot.get_file.side_effect = TelegramNetworkError(
        method=None,  # type: ignore[arg-type]
        message="timeout",
    )
    ok = await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=7,
        operator_id=5,
        source_message_id=333,
    )
    assert ok is False
    svc._bot.send_message.assert_not_awaited()
    (row,) = await repo.claim_due(now=now_tashkent() + timedelta(seconds=61))
    assert row.status == "queued"  # re-dued, claimable at 60 s not 900


async def test_network_blips_resolve_without_redue(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # fix-2 §4.11а: two transient blips then success — the stamina mini-retry
    # resolves inline, the row is marked done (never claimable), no redue.
    import stamina

    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    good = SimpleNamespace(file_path="photos/rel.jpg")
    svc._bot.get_file.side_effect = [
        TelegramNetworkError(method=None, message="blip"),  # type: ignore[arg-type]
        TelegramNetworkError(method=None, message="blip"),  # type: ignore[arg-type]
        good,
    ]
    _stub_operator_records_trail(svc, repo, sid, file_id="f1")
    with stamina.set_testing(True, attempts=3):
        ok = await svc.intake_file(
            send_id=sid,
            file_id="f1",
            file_kind="photo",
            group_id=-100,
            thread_id=7,
            operator_id=5,
        )
    assert ok is True
    assert await repo.claim_due(now=now_tashkent() + timedelta(seconds=901)) == []


async def test_a_refusal_fork_is_anchored_on_the_source_message(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # Owner 2026-08-09: a refusal is worded by the BRAIN — the fork carries the
    # file message id so the brain's reply can anchor on the file.
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock()
    _stub_eye_not_in_panel(svc)
    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=7,
        operator_id=5,
        source_message_id=333,
    )
    svc._bot.send_message.assert_not_awaited()  # no template reply
    _key, line = svc._conductor.submit.await_args.args
    assert line.message_id == 333
    assert "[refused: reason=not_in_panel]" in line.text


async def test_success_marks_the_journal_row_done(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    _stub_operator_records_trail(svc, repo, send_id, file_id="f1")
    resolved = await svc.intake_file(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )
    assert resolved is True
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1), limit=10)
    assert not [r for r in rows if r.file_id == "f1"]  # done, never due


async def test_engine_failure_redues_the_same_row(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    _stub_eye_infra_error(svc)  # the eye is down → park + retry
    await svc.intake_file(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1), limit=10)
    assert len([r for r in rows if r.file_id == "f1"]) == 1  # ONE row, re-dued


async def test_poller_rerun_never_touches_the_queue(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # attempt > 0: the poller owns the row — intake must not insert/mark.
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    _stub_eye_escalates(svc)
    await svc.intake_file(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=1,
        attempt=1,
    )
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert not [r for r in rows if r.file_id == "f1"]


async def test_intake_file_reuses_arrival_journal_row(
    make_intake_service: Callable[..., Awaitable[Any]], db_pool: asyncpg.Pool
) -> None:
    # Restart-loss fix (owner 2026-07-08): the burst collector journals the
    # drop at arrival (journal_drop) and hands the row in — intake_file must
    # REUSE it (no second INSERT) and drive it to 'done' as its own.
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    qid = await svc.journal_drop(
        send_id=sid, file_id="f1", file_kind="photo", thread_id=5
    )
    assert await svc.claim_buffered(qid) is True  # unclaimed → flush may run it
    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
        queue_row_id=qid,
    )
    rows = await db_pool.fetch(
        "SELECT id, status FROM call_bot.lab_intake_queue "
        "WHERE send_id=$1 AND file_id='f1'",
        sid,
    )
    assert len(rows) == 1  # the arrival-time row, no duplicate journal
    assert rows[0]["id"] == qid and rows[0]["status"] == "done"


async def _seed_foreign_duplicate(
    svc: Any, repo: Any, db_pool: asyncpg.Pool
) -> tuple[int, Any]:
    """Girl A's bytes are already SLOTTED; return girl B's send + girl A.

    The CURRENT file is a FRESH telegram_file_id carrying the SAME content_hash
    (a re-upload of the same photo) — the shape real fraud takes.
    """
    from libs.files.model import FileRecord
    from libs.files.repo import FilesRepository
    from libs.models.enums import FileCategory, FileSource
    from tests.conftest import create_test_contact_pg

    girl_a = await create_test_contact_pg(db_pool, name="Karimova Aziza")
    girl_b = await create_test_contact_pg(db_pool, name="Umarova Bibi")
    # A's slotted history: a REAL files row (the SQL joins call_bot.files) +
    # a slotted event on A's send.
    await FilesRepository(db_pool).insert(
        contact_id=None,
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id="TG_A",
        content_hash="H_FRAUD",
        mime="image/jpeg",
        size_bytes=1,
        source=FileSource.LAB,
        created_by=1,
    )
    send_a = await repo.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=girl_a.id,
    )
    await db_pool.execute(
        "INSERT INTO call_bot.lab_events (send_id, event_type, payload) "
        "VALUES ($1, 'analysis_slotted', $2)",
        send_a,
        {"file_id": "TG_A", "panel_item": "oak", "verdict": "accepted"},
    )
    send_b = await repo.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=girl_b.id,
    )
    await repo.set_snapshot(send_b, build_initial_snapshot(LabProgram.DONOR, "B"))
    svc._files.by_telegram_file_id.return_value = FileRecord(
        id=999,
        contact_id=None,
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id="TG_NEW",
        gs_uri="gs://b/k",
        content_hash="H_FRAUD",
        mime="image/jpeg",
        size_bytes=1,
        source=FileSource.LAB,
        created_by=1,
    )
    return send_b, girl_a


async def test_record_rejects_foreign_duplicate_and_writes_payload(
    make_intake_service: Callable[..., Awaitable[Any]],
    db_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    # fix-2b §4.3 wiring: girl A's bytes already SLOTTED; the same bytes drop
    # into girl B's send → REJECTED_DUPLICATE_FOREIGN, trail names A, the
    # analysis_rejected event carries duplicate_of_contact_id.
    #
    # The decisions list is VALID and in-panel — i.e. this file would slot
    # CLEANLY if the guard were absent. Without that, an empty `decisions=[]`
    # would be rejected anyway (NOT_IN_PANEL) and the test would pass for the
    # wrong reason.
    svc, repo, _sid = await make_intake_service(LabProgram.DONOR)
    send_b, girl_a = await _seed_foreign_duplicate(svc, repo, db_pool)
    item = (await repo.read_snapshot(send_b)).slots[0].panel_item
    out = await svc.record(
        send_id=send_b,
        inp=SlottingInput(
            file_id="TG_NEW",
            name_match=True,
            is_form=True,
            in_panel=True,
            form_date=None,
            decisions=[
                SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])
            ],
            seen_description="qon tahlili",
        ),
        operator_id=9,
    )
    assert out["verdict"] == "rejected_duplicate_foreign"
    snap = await repo.read_snapshot(send_b)
    assert snap.trail[-1].duplicate_of_contact_id == girl_a.id
    assert snap.trail[-1].duplicate_of_name == "Karimova Aziza"
    # the fraud must touch NO slot and write NO slotted event for girl B
    assert all(not s.filled for s in snap.slots)
    slotted_for_b = await db_pool.fetchval(
        "SELECT count(*) FROM call_bot.lab_events "
        "WHERE send_id=$1 AND event_type='analysis_slotted'",
        send_b,
    )
    assert slotted_for_b == 0
    payload = await db_pool.fetchval(
        "SELECT payload FROM call_bot.lab_events "
        "WHERE send_id=$1 AND event_type='analysis_rejected' "
        "ORDER BY id DESC LIMIT 1",
        send_b,
    )
    assert payload["duplicate_of_contact_id"] == girl_a.id


async def test_repaint_forks_the_other_girls_name_to_the_brain(
    make_intake_service: Callable[..., Awaitable[Any]],
    db_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    # The NAME is the whole point of §4.3 — an unattributable refusal is
    # useless to the operator. Owner 2026-08-09: the sentence is the brain's,
    # so the name must survive the trail → fork MARKER hop instead of the old
    # template line. The poller REPAINT path is the one that silently rots.
    svc, repo, _sid = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock()
    send_b, _girl_a = await _seed_foreign_duplicate(svc, repo, db_pool)
    item = (await repo.read_snapshot(send_b)).slots[0].panel_item
    await svc.record(
        send_id=send_b,
        inp=SlottingInput(
            file_id="TG_NEW",
            name_match=True,
            is_form=True,
            in_panel=True,
            form_date=None,
            decisions=[
                SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])
            ],
            seen_description="qon tahlili",
        ),
        operator_id=9,
    )
    svc._conductor.submit.reset_mock()
    outcome = await svc.repaint_from_trail(
        send_id=send_b,
        file_id="TG_NEW",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        reply_id=None,
        operator_id=0,
    )
    assert outcome.repainted is True
    _key, line = svc._conductor.submit.await_args.args
    assert "reason=rejected_duplicate_foreign" in line.text
    assert "other_girl=Karimova Aziza" in line.text


async def test_record_guard_skips_loudly_without_contact(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # Pre-1c send (contact_id NULL): the guard skips with a WARNING and the
    # normal gates run — never blocks intake. make_intake_service creates the
    # send WITHOUT a contact, so every pre-existing record test already walks
    # this path; here we pin the log.
    import structlog

    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    item = (await repo.read_snapshot(sid)).slots[0].panel_item
    with structlog.testing.capture_logs() as logs:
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
    skipped = [e for e in logs if e["event"] == "lab_duplicate_guard_skipped"]
    assert skipped and skipped[0]["reason"] == "no_contact"


async def test_record_ignores_caller_supplied_duplicate_of(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # fix-2b §4.3 CODE authority: `duplicate_of` is written ONLY by the repo
    # lookup. A caller (a future tool arg, a model-echoed field) that pre-sets
    # it must NOT be able to forge a rejection — record() overwrites the field
    # with the guard's own result (here: a skip → None → the normal gates run).
    from apps.lab.models.duplicate import ForeignDuplicate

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
            duplicate_of=ForeignDuplicate(contact_id=666, display_name="Forged"),
        ),
        operator_id=9,
    )
    assert out["verdict"] == FileVerdict.ACCEPTED.value
    trail = (await repo.read_snapshot(sid)).trail[-1]
    assert trail.duplicate_of_contact_id is None
    assert trail.duplicate_of_name is None


async def test_record_guard_skips_loudly_without_files_row(
    make_intake_service: Callable[..., Awaitable[Any]],
    db_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    import structlog

    from tests.conftest import create_test_contact_pg

    svc, repo, _sid = await make_intake_service(LabProgram.DONOR)
    girl = await create_test_contact_pg(db_pool, name="G")
    send_id = await repo.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=girl.id,
    )
    await repo.set_snapshot(send_id, build_initial_snapshot(LabProgram.DONOR, "G"))
    svc._files.by_telegram_file_id.return_value = None  # capture bug signal
    item = (await repo.read_snapshot(send_id)).slots[0].panel_item
    with structlog.testing.capture_logs() as logs:
        out = await svc.record(
            send_id=send_id,
            inp=SlottingInput(
                file_id="ghost",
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
    skipped = [e for e in logs if e["event"] == "lab_duplicate_guard_skipped"]
    assert skipped and skipped[0]["reason"] == "no_files_row"


async def test_intake_file_captures_with_send_contact_id(
    make_intake_service: Callable[..., Awaitable[Any]],
    db_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    # fix-2b §4.3 attribution fix: capture carries the send's girl, not None.
    from tests.conftest import create_test_contact_pg

    svc, repo, _sid = await make_intake_service(LabProgram.DONOR)
    girl = await create_test_contact_pg(db_pool, name="G")
    send_id = await repo.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=girl.id,
    )
    await repo.set_snapshot(send_id, build_initial_snapshot(LabProgram.DONOR, "G"))
    _stub_operator_records_trail(svc, repo, send_id, file_id="f-cap")
    await svc.intake_file(
        send_id=send_id,
        file_id="f-cap",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    assert svc._capture.capture_and_classify.await_count == 1
    assert svc._capture.capture_and_classify.call_args.kwargs["contact_id"] == girl.id


async def test_record_stores_latin_only_seen_description(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # §4.23-H item 8: the operator brain leaks a Cyrillic char into its Uzbek
    # line ≈1/3 of runs (measured live) and prompt wording cannot stop it —
    # record() is the ONE seam every verdict passes through, so the guard
    # lives here (same CODE-overwrite pattern as lab_source/duplicate_of).
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    item = (await repo.read_snapshot(sid)).slots[0].panel_item
    await svc.record(
        send_id=sid,
        inp=SlottingInput(
            file_id="f-cyr",
            name_match=True,
            is_form=True,
            in_panel=True,
            form_date=None,
            decisions=[
                SlotDecision(panel_item=item, analysis_name="UQT", parameters=[])
            ],
            seen_description="UQT (ОАК) + ESR bланki — barcha ko'rsatkichlar me'yorda",
        ),
        operator_id=9,
    )
    trail = (await repo.read_snapshot(sid)).trail[-1]
    assert (
        trail.seen_description
        == "UQT (OAK) + ESR blanki — barcha ko'rsatkichlar me'yorda"
    )


async def test_record_guards_seen_description_on_a_REJECTED_file(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # A rejected file keeps a trail row too (`slotting.reject` stamps
    # seen_description on it) and the board renders that row like any other —
    # so the guard must hold on EVERY verdict, not just the accepted one.
    # Post-work mutation probe: gating the guard on `inp.decisions` left all 50
    # tests green, because only the accept path was pinned.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await svc.record(
        send_id=sid,
        inp=SlottingInput(
            file_id="f-rejected",
            name_match=True,
            is_form=False,  # → NOT_A_FORM, the reject branch
            in_panel=False,
            form_date=None,
            decisions=[],
            seen_description="ОАК bланki — hujjat emas",
        ),
        operator_id=9,
    )
    trail = (await repo.read_snapshot(sid)).trail[-1]
    assert trail.seen_description == "OAK blanki — hujjat emas"


async def test_record_logs_the_guard_event_with_both_texts(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # `uzbek_latin_guard_fired` is the ONLY production signal of how often the
    # brain still leaks Cyrillic (the ≈1/3 rate the design rests on). Deleting
    # the log call left all 50 tests green — so the event is pinned here.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    item = (await repo.read_snapshot(sid)).slots[0].panel_item
    with structlog.testing.capture_logs() as logs:
        await svc.record(
            send_id=sid,
            inp=SlottingInput(
                file_id="f-log",
                name_match=True,
                is_form=True,
                in_panel=True,
                form_date=None,
                decisions=[
                    SlotDecision(panel_item=item, analysis_name="UQT", parameters=[])
                ],
                seen_description="bланki",
            ),
            operator_id=9,
        )
    fired = [e for e in logs if e["event"] == "uzbek_latin_guard_fired"]
    assert len(fired) == 1
    assert fired[0]["original"] == "bланki"
    assert fired[0]["latinized"] == "blanki"
    assert fired[0]["log_level"] == "info"


async def test_record_keeps_quiet_when_the_line_is_already_latin(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # The event must mean «the brain leaked», not «record() ran». Firing the
    # guard unconditionally also left all 50 tests green, and would turn the
    # leak-rate metric into a per-call counter — so the silence is pinned too.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    item = (await repo.read_snapshot(sid)).slots[0].panel_item
    clean = "UQT — barcha ko'rsatkichlar me'yorda"
    with structlog.testing.capture_logs() as logs:
        await svc.record(
            send_id=sid,
            inp=SlottingInput(
                file_id="f-clean",
                name_match=True,
                is_form=True,
                in_panel=True,
                form_date=None,
                decisions=[
                    SlotDecision(panel_item=item, analysis_name="UQT", parameters=[])
                ],
                seen_description=clean,
            ),
            operator_id=9,
        )
    assert not [e for e in logs if e["event"].startswith("uzbek_latin_guard")]
    assert (await repo.read_snapshot(sid)).trail[-1].seen_description == clean


async def test_record_shouts_when_the_guard_DROPS_a_character(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # Transliteration is lossless; dropping an unmapped codepoint is not. That
    # one lossy path gets its own WARNING event, so a mangled word can never
    # look like a clean fix in the log (silent-failure review, Post-work).
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    item = (await repo.read_snapshot(sid)).slots[0].panel_item
    with structlog.testing.capture_logs() as logs:
        await svc.record(
            send_id=sid,
            inp=SlottingInput(
                file_id="f-drop",
                name_match=True,
                is_form=True,
                in_panel=True,
                form_date=None,
                decisions=[
                    SlotDecision(panel_item=item, analysis_name="UQT", parameters=[])
                ],
                seen_description="UQT ԁ blanki",  # U+0501 — Cyrillic, unmapped
            ),
            operator_id=9,
        )
    dropped = [e for e in logs if e["event"] == "uzbek_latin_guard_dropped_char"]
    assert len(dropped) == 1
    assert dropped[0]["dropped"] == "ԁ"
    assert dropped[0]["log_level"] == "warning"
    assert (await repo.read_snapshot(sid)).trail[-1].seen_description == "UQT  blanki"


def _captured_record(tg: str) -> Any:
    """A files row shaped like a fresh capture of hash 'H' (the reuse probe reads
    content_hash off the captured row, not a re-hash of the scratch file)."""
    from libs.files.model import FileRecord
    from libs.models.enums import FileCategory

    return FileRecord(
        id=1,
        contact_id=None,
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id=tg,
        gs_uri="gs://b/k",
        content_hash="H",
        mime="image/jpeg",
        size_bytes=1,
        source=FileSource.LAB,
        created_by=1,
    )


async def _seed_trail(
    repo: Any, sid: int, *, verdict: FileVerdict, tg: str, slotted: bool = False
) -> None:
    """Give the girl a prior trail entry (verdict) for telegram id `tg`.

    `slotted=True` also writes the analysis_slotted JOURNAL row — the evidence
    the reuse belt now requires before copying an ACCEPTED outcome (an accept
    whose fill was undone must fall through to a fresh read, proven live
    2026-08-07)."""
    from apps.lab.models.snapshot import FileTrail

    snap = await repo.read_snapshot(sid)
    await repo.set_snapshot(
        sid,
        snap.model_copy(
            update={
                "trail": [
                    FileTrail(
                        file_id=tg,
                        verdict=verdict,
                        form_date=None,
                        seen_description="AMH ko'rdim",
                        processed_at=now_tashkent(),
                    )
                ]
            }
        ),
    )
    if slotted:
        await repo._pool.execute(
            """
            INSERT INTO call_bot.lab_events (send_id, event_type, payload)
            VALUES ($1, 'analysis_slotted', jsonb_build_object('file_id', $2::text))
            """,
            sid,
            tg,
        )


async def test_known_file_reuse_forks_duplicate_without_operator(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # Row 26: the girl re-sends bytes she already sent (accepted). No paid vision;
    # a DUPLICATE fork with her stored description; a trail row for the new id.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock()
    await _seed_trail(repo, sid, verdict=FileVerdict.ACCEPTED, tg="OLD", slotted=True)
    # probe → no row → capture runs → re-read returns the captured hash-H record;
    # the refusal FORK re-reads the row once more for its marker head.
    svc._files.by_telegram_file_id.side_effect = [
        None,
        _captured_record("NEW"),
        _captured_record("NEW"),
    ]
    svc._files.telegram_ids_by_hash.return_value = ["OLD"]

    resolved = await svc.intake_file(
        send_id=sid,
        file_id="NEW",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=1,
        source_message_id=333,
    )
    assert resolved is True
    svc._prefetcher.claim.assert_not_awaited()  # zero vision
    svc._capture.capture_and_classify.assert_awaited_once()  # total capture still ran
    svc._bot.send_message.assert_not_awaited()  # no template — the brain speaks
    _key, line = svc._conductor.submit.await_args.args
    assert "[refused: reason=duplicate]" in line.text
    assert "AMH ko'rdim" in line.text  # stored description copied into the fork
    assert line.message_id == 333
    snap = await repo.read_snapshot(sid)
    assert snap.trail[-1].file_id == "NEW"
    assert snap.trail[-1].verdict is FileVerdict.DUPLICATE
    assert not await repo.claim_due(now=now_tashkent() + timedelta(days=1))  # done


async def test_a_rejected_originals_resend_is_re_read_not_copied(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # Owner 2026-08-09: every rejection is brain-worded now, and the reuse belt
    # never copies a brain-worded outcome (the wrong-dob staleness precedent —
    # the facts may have changed since, e.g. the freshness window or the panel).
    # A rejected original re-sent runs the MATCHER afresh.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _seed_trail(repo, sid, verdict=FileVerdict.REJECTED_OLD, tg="OLD")
    svc._files.by_telegram_file_id.side_effect = [None, _captured_record("NEW")]
    svc._files.telegram_ids_by_hash.return_value = ["OLD"]
    _stub_operator_records_trail(svc, repo, sid, file_id="f1")

    await svc.intake_file(
        send_id=sid,
        file_id="NEW",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=1,
        source_message_id=333,
    )
    svc._prefetcher.claim.assert_awaited()  # reuse refused → fresh read


async def test_a_stale_accept_without_a_journal_row_re_reads_instead_of_duplicate(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # Live 2026-08-07: an anketa page's fill was undone (slot + journal cleared)
    # but its «accepted» trail row survived — the reuse belt then answered
    # 🔁 DUPLICATE about an EMPTY slot. The belt now demands the accept's
    # surviving evidence (an analysis_slotted journal row); without it the file
    # falls through to a fresh read.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _seed_trail(repo, sid, verdict=FileVerdict.ACCEPTED, tg="OLD")  # NO journal
    svc._files.by_telegram_file_id.side_effect = [None, _captured_record("NEW")]
    svc._files.telegram_ids_by_hash.return_value = ["OLD"]
    _stub_operator_records_trail(svc, repo, sid, file_id="f1")

    await svc.intake_file(
        send_id=sid,
        file_id="NEW",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )
    svc._prefetcher.claim.assert_awaited()  # reuse refused → the matcher ran


async def test_foreign_bytes_do_not_reuse_and_run_the_matcher(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # Guard: bytes hash-matching ANOTHER girl's file only (not in HER trail) miss the
    # reuse probe → the MATCHER path runs (the foreign-duplicate guard fires in
    # record(), lab-one §4.13 — the paid operator is gone).
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._files.by_telegram_file_id.side_effect = [None, _captured_record("NEW")]
    # hash H maps to a telegram id THIS girl never sent → no trail match
    svc._files.telegram_ids_by_hash.return_value = ["OTHER_GIRL"]
    _stub_operator_records_trail(svc, repo, sid, file_id="f1")
    await svc.intake_file(
        send_id=sid,
        file_id="NEW",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )
    svc._prefetcher.claim.assert_awaited()  # reuse missed → the matcher ran


def _fsm_storage_for(svc: Any, group_id: int, thread_id: int | None) -> Any:
    """Swap the service's injected FSM store for a real in-memory one and return
    an FSMContext on the same StorageKey the service stashes under (so the test
    can read `pending_files` back)."""
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.base import StorageKey
    from aiogram.fsm.storage.memory import MemoryStorage

    storage = MemoryStorage()
    svc._storage = storage
    svc._bot.id = 77
    return FSMContext(
        storage=storage,
        key=StorageKey(
            bot_id=77, chat_id=group_id, user_id=group_id, thread_id=thread_id
        ),
    )


async def test_non_analysis_file_forks_to_the_observer(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # Row 27, re-seated by lab-one §4.13: a NON-ANALYSIS file (the EYE's
    # doc_type, not the classifier's category) never reaches a slot — its
    # marker line goes to the conductor, its entry is stashed, the row is done.
    from libs.files.markers import file_marker_line
    from libs.flows.topic_turns import TopicKey, TopicTurnConductor

    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock(spec=TopicTurnConductor)
    svc._files.by_telegram_file_id.side_effect = [None, _captured_record("NEW")]
    svc._capture.capture_and_classify.return_value = CaptureResult(
        FileRef(gs_uri="gs://b/k", mime="image/jpeg", file_id="x"),
        1,
        FileCategory.RECEIPT,
    )
    svc._prefetcher.claim = AsyncMock(
        return_value=DocumentFacts(
            doc_type=DocType.RECEIPT.value, structured={}, parse_ok=True
        )
    )
    state = _fsm_storage_for(svc, -100, 9)

    with structlog.testing.capture_logs() as logs:
        resolved = await svc.intake_file(
            send_id=sid,
            file_id="NEW",
            file_kind="photo",
            group_id=-100,
            thread_id=9,
            operator_id=5,
            source_message_id=333,
        )
    assert resolved is True
    svc._bot.send_message.assert_not_awaited()  # no per-file reply
    # the marker line was submitted to the girl's topic
    key, line = svc._conductor.submit.await_args.args
    assert key == TopicKey(chat_id=-100, thread_id=9)
    # lab-one §4.13: the marker keeps its shape and gains the machine REASON,
    # its evidence detail, and what the eye saw — the three parts the design
    # names, so the brain can answer without a second paid read.
    assert line.text.startswith(file_marker_line(1, FileCategory.OTHER))
    assert EscalationReason.NON_ANALYSIS.value in line.text
    assert "doc_type=receipt" in line.text
    assert line.file_id == "NEW" and line.file_kind == "photo"
    # the pending-file stash gained one entry with the fork shape
    pending = (await state.get_data())["pending_files"]
    assert pending == [
        {
            "file_id": "NEW",
            "file_kind": "photo",
            # lab-one §4.13: the label the OPERATOR reads comes from the
            # escalation, not the classifier — a non-analysis reads as `other`.
            "category": FileCategory.OTHER.value,
            "marker": (
                f"{file_marker_line(1, FileCategory.OTHER)} "
                f"[{EscalationReason.NON_ANALYSIS.value}: doc_type=receipt] receipt"
            ),
            # lab-dob-cross-check: EMPTY for every escalation but the mix-up
            # belt's own — this is what tells the belt's entries from the other
            # three reasons' when the answer round reads the stash back.
            "sibling_names": [],
        }
    ]
    assert any(e["event"] == "lab_glance_forked" for e in logs)
    assert not await repo.claim_due(now=now_tashkent() + timedelta(days=1))  # done


@pytest.mark.parametrize(
    "category",
    [FileCategory.ANALYSIS_FORM, FileCategory.UNCLASSIFIED, FileCategory.CONCLUSION],
)
async def test_analysis_and_unclassified_files_take_the_operator_arm(
    make_intake_service: Callable[..., Awaitable[Any]],
    category: FileCategory,
) -> None:
    # Twin (clarify 7) + F2-51: ANALYSIS_FORM, the UNCLASSIFIED fail-safe, and
    # CONCLUSION (a УЗИ protocol IS a form for a slot, same as blood/urine —
    # never the observer's job) all take the paid operator arm.
    from libs.flows.topic_turns import TopicTurnConductor

    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock(spec=TopicTurnConductor)
    svc._capture.capture_and_classify.return_value = CaptureResult(
        FileRef(gs_uri="gs://b/k", mime="image/jpeg", file_id="x"),
        1,
        category,
    )
    _stub_operator_records_trail(svc, repo, sid, file_id="f1")
    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=5,
    )
    svc._prefetcher.claim.assert_awaited()  # the matcher path ran, no fork
    svc._conductor.submit.assert_not_called()


async def test_non_analysis_without_conductor_parks_loudly(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # lab-one §4.13: no conductor wired (legacy) → the exception has nowhere to
    # be answered. The paid operator it used to fall back to is GONE, so the
    # file must PARK with a WARNING and be retried — never marked handled,
    # which would drop it silently.
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    assert svc._conductor is None  # the fixture builds without one
    svc._capture.capture_and_classify.return_value = CaptureResult(
        FileRef(gs_uri="gs://b/k", mime="image/jpeg", file_id="x"),
        1,
        FileCategory.RECEIPT,
    )
    _stub_eye_escalates(svc)  # unreadable → an EXCEPTION with nowhere to go
    with structlog.testing.capture_logs() as logs:
        await svc.intake_file(
            send_id=sid,
            file_id="f1",
            file_kind="photo",
            group_id=-100,
            thread_id=9,
            operator_id=5,
        )
    svc._prefetcher.claim.assert_awaited()  # the file WAS read
    assert any(e["event"] == "lab_glance_no_conductor" for e in logs)
    assert any(
        e["event"] == "lab_intake_error" and e["log_level"] == "error" for e in logs
    )


async def test_repaint_skips_repost_when_outcome_already_persisted(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # Coverage review #1 (mutation-probed): reply_id set = the outcome reply was
    # already posted on a prior pass — a poller repaint must NOT post a duplicate
    # outcome reply (visible spam to the lab on every retry).
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    await _write_trail(svc, repo, send_id, file_id="f1")
    outcome = await svc.repaint_from_trail(
        send_id=send_id,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        reply_id=555,
        operator_id=0,
    )
    assert outcome.repainted is True
    assert outcome.posted_message_id is None  # nothing new to persist
    svc._bot.send_message.assert_not_awaited()  # no duplicate outcome reply


async def test_legacy_null_source_message_id_forks_with_zero_anchor(
    make_intake_service: Callable[..., Awaitable[Any]], db_pool: asyncpg.Pool
) -> None:
    # Coverage review #4, re-shaped for the brain-worded refusals (owner
    # 2026-08-09): a pre-mig-lab/009 row has no source_message_id — the fork
    # degrades its anchor to 0 (the wrong-dob precedent) and still submits.
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock()
    _stub_eye_not_in_panel(svc)

    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
        source_message_id=None,
    )
    svc._bot.send_message.assert_not_awaited()
    _key, line = svc._conductor.submit.await_args.args
    assert line.message_id == 0


async def test_poller_retry_landing_on_the_glance_fork(
    make_intake_service: Callable[..., Awaitable[Any]], db_pool: asyncpg.Pool
) -> None:
    # Owner-proposals follow-up (coverage review #7): a POLLER retry (attempt>0,
    # queue_row_id set) whose READING is non-analysis takes the fork —
    # no paid operator, no posted reply, marker submitted, resolved=True so the
    # POLLER closes the claimed row (_finish_retry owns retry-row closure; the
    # fork itself closes only its own attempt-0 journal row via queue_id).
    from libs.flows.topic_turns import TopicKey, TopicTurnConductor

    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock(spec=TopicTurnConductor)
    svc._files.by_telegram_file_id.side_effect = [None, _captured_record("NEW")]
    svc._capture.capture_and_classify.return_value = CaptureResult(
        FileRef(gs_uri="gs://b/k", mime="image/jpeg", file_id="x"),
        1,
        FileCategory.RECEIPT,
    )
    svc._prefetcher.claim = AsyncMock(
        return_value=DocumentFacts(
            doc_type=DocType.RECEIPT.value, structured={}, parse_ok=True
        )
    )
    qid = await repo.enqueue(
        send_id=sid, file_id="NEW", file_kind="photo", thread_id=9, category="transient"
    )
    _fsm_storage_for(svc, -100, 9)
    resolved = await svc.intake_file(
        send_id=sid,
        file_id="NEW",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=5,
        source_message_id=333,
        attempt=1,
        queue_row_id=qid,
    )
    assert resolved is True  # the poller layer closes the claimed row on True
    # lab-one §4.13: the fork now routes on the EYE's doc_type, so the read
    # DOES happen — what it never costs is a Claude turn.
    svc._prefetcher.claim.assert_awaited_once()
    svc._bot.send_message.assert_not_awaited()  # fork stays silent on retry too
    key, _line = svc._conductor.submit.await_args.args
    assert key == TopicKey(chat_id=-100, thread_id=9)
    # the claimed row is untouched by the service — closure is _finish_retry's
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert qid in {r.id for r in rows}


# ---- fix-1 T16: the composed-text belt on an all-normal panel (F2-59) ---------


async def _full_panel(repo: Any, sid: int) -> None:
    snap = build_initial_snapshot(LabProgram.DONOR, "X")
    await repo.set_snapshot(
        sid,
        snap.model_copy(
            update={
                "slots": [s.model_copy(update={"filled": True}) for s in snap.slots]
            }
        ),
    )


async def test_all_normal_collection_requires_composed_summary(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """F2-59: every result normal → the manager's card would carry nothing
    human, so the operator's live summary is mandatory. NO event is written."""
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _full_panel(repo, sid)

    out = await svc.mark_collected(sid, operator_id=1)

    assert out == {"ok": False, "reason": "composed_summary_required"}
    assert not await repo.has_event(sid, LabEventType.COLLECTED)


async def test_all_normal_with_summary_collects_and_threads_it(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _full_panel(repo, sid)

    out = await svc.mark_collected(
        sid,
        operator_id=1,
        composed_ru="Все анализы в норме.",
        composed_uz="Hamma tahlillar normada.",
    )

    assert out["ok"] is True
    assert await repo.has_event(sid, LabEventType.COLLECTED)


@pytest.mark.parametrize(
    "half",
    [
        {"composed_ru": "Все в норме."},
        {"composed_uz": "Hammasi normada."},
    ],
    ids=["ru_only", "uz_only"],
)
async def test_all_normal_half_bilingual_summary_is_refused(
    make_intake_service: Callable[..., Awaitable[Any]],
    half: dict[str, str],
) -> None:
    """Post-work mutation gap: the belt's `and` — ONE language alone must
    still refuse, or the manager's card ships with a blank half."""
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _full_panel(repo, sid)

    out = await svc.mark_collected(sid, operator_id=1, **half)

    assert out == {"ok": False, "reason": "composed_summary_required"}
    assert not await repo.has_event(sid, LabEventType.COLLECTED)


async def test_collected_summary_uz_is_latinized(
    make_intake_service: Callable[..., Awaitable[Any]],
    db_pool: Any,
) -> None:
    """Post-work mutation gap: the guard_uzbek_latin call on composed_uz —
    a Cyrillic leak from the operator must be transliterated before the
    payload is persisted (deleting the call kept the suite green)."""
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _full_panel(repo, sid)

    out = await svc.mark_collected(
        sid,
        operator_id=1,
        composed_ru="Все в норме.",
        composed_uz="Ҳаммаси нормада.",  # Cyrillic Uzbek leak
    )

    assert out["ok"] is True
    payload = await db_pool.fetchval(
        "SELECT payload FROM call_bot.lab_events "
        "WHERE send_id=$1 AND event_type='collected' ORDER BY id DESC LIMIT 1",
        sid,
    )
    from libs.core.uzbek_latin import contains_cyrillic

    assert not contains_cyrillic(payload["composed_uz"])
    assert payload["composed_ru"] == "Все в норме."  # RU untouched


async def test_a_new_capture_starts_the_lab_prefetch(
    make_intake_service: Callable[..., Any],
) -> None:
    """lab-one §4.11: the eye starts when the file LANDS. Attribution is the
    lab surface, so the read runs the lab contract and its usage row is the
    lab's."""
    svc, _repo, send_id = await make_intake_service(LabProgram.DONOR)
    await svc.intake_file(
        send_id=send_id,
        file_id="f-new",
        file_kind="document",
        group_id=-100,
        thread_id=7,
        operator_id=42,
        mime="application/pdf",
    )
    svc._prefetcher.start.assert_called_once()
    kwargs = svc._prefetcher.start.call_args.kwargs
    assert kwargs["file_id"] == "f-new"
    assert kwargs["surface"] is Surface.LAB_OPERATOR


async def test_a_reused_files_row_never_re_reads(
    make_intake_service: Callable[..., Any],
) -> None:
    """The probe that keeps capture idempotent keeps the EYE idempotent too —
    a file already captured was already read on that turn."""
    svc, _repo, send_id = await make_intake_service(LabProgram.DONOR)
    svc._files.by_telegram_file_id.return_value = SimpleNamespace(
        category=FileCategory.ANALYSIS_FORM, gs_uri="gs://b/k", id=1
    )
    await svc.intake_file(
        send_id=send_id,
        file_id="f-old",
        file_kind="document",
        group_id=-100,
        thread_id=7,
        operator_id=42,
        mime="application/pdf",
    )
    svc._prefetcher.start.assert_not_called()


# ---- lab-one §4.13: exceptions-only Claude -------------------------------


async def test_a_clean_file_costs_ZERO_claude_turns(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """The phase's headline guarantee: a file that lands correctly is recorded
    by CODE. Nothing on the intake path may talk to a brain."""
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    _stub_operator_records_trail(svc, repo, sid, file_id="f1")

    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=7,
        operator_id=5,
    )

    svc._dialog.send.assert_not_called()
    snap = await repo.read_snapshot(sid)
    assert any(s.filled and s.file_id == "f1" for s in snap.slots)


@pytest.mark.parametrize(
    ("doc_type", "reason"),
    [
        ("unreadable", "unreadable"),
        ("receipt", "non_analysis"),
    ],
)
async def test_each_escalation_reaches_the_conductor(
    make_intake_service: Callable[..., Awaitable[Any]],
    doc_type: str,
    reason: str,
) -> None:
    from libs.flows.topic_turns import TopicTurnConductor

    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock(spec=TopicTurnConductor)
    svc._prefetcher.claim = AsyncMock(
        return_value=DocumentFacts(doc_type=doc_type, structured={}, parse_ok=True)
    )

    resolved = await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=7,
        operator_id=5,
    )

    assert resolved is True
    svc._conductor.submit.assert_awaited_once()
    _key, line = svc._conductor.submit.await_args.args
    assert reason in line.text or "doc_type" in line.text
    svc._dialog.send.assert_not_called()  # the FORK is not a turn either


async def test_the_retired_operator_machinery_is_gone() -> None:
    """lab-one §4.13: `_run_operator` / `_build_prompt` / the intake brain are
    deleted, not merely unused — a future reader must not find a second path."""
    from apps.lab.features.board.templates import BoardTemplates
    from apps.lab.services import lab_intake_service as mod

    assert not hasattr(mod.LabIntakeService, "_run_operator")
    assert not hasattr(mod.LabIntakeService, "final_check")
    assert not hasattr(mod, "_build_prompt")
    # §4.13 / §4.16: the per-file notices die with the machinery that posted
    # them — at most ONE visible outcome per file, and none on the happy path.
    for retired in ("could_not_process", "download_retrying", "queued_line"):
        assert not hasattr(BoardTemplates, retired), retired


# ---- lab-one §4.15: the ONE seam that decides whether a file speaks -------


def _seam_ctx() -> Any:
    """The seam takes `_FileCtx` since lab-dob-cross-check: the wrong-dob branch
    needs the send, the operator and the file kind, and `_FileCtx` exists for
    exactly this (its own docstring: bundled so the helpers stay below the
    argument cap)."""
    from apps.lab.services.lab_intake_service import _FileCtx

    return _FileCtx(
        send_id=1,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=7,
        operator_id=9,
        source_message_id=None,
        queue_id=None,
        queue_row_id=None,
    )


@pytest.mark.parametrize("verdict", sorted(BRAIN_WORDED_VERDICTS, key=str))
async def test_the_seam_forks_every_refusal_to_the_brain(
    make_intake_service: Callable[..., Awaitable[Any]], verdict: FileVerdict
) -> None:
    """Owner 2026-08-09: every refusal's sentence is Claude's — the seam forks
    a `[refused: reason=…]` marker and posts NO template line for ANY of them.
    QUEUED (legacy, no writer) stays silent — pinned separately below."""
    svc, _repo, _sid = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock()
    trail = FileTrail(
        file_id="f1",
        verdict=verdict,
        form_date=None,
        seen_description="x",
        panel_items=[],
        processed_at=now_tashkent(),
    )

    mid = await svc._post_trail_outcome(trail, ctx=_seam_ctx())

    assert mid is None
    svc._bot.send_message.assert_not_awaited()
    _key, line = svc._conductor.submit.await_args.args
    assert f"[refused: reason={verdict.value}" in line.text


async def test_the_legacy_queued_stamp_stays_silent(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, _repo, _sid = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock()
    trail = FileTrail(
        file_id="f1",
        verdict=FileVerdict.QUEUED,
        form_date=None,
        seen_description="x",
        panel_items=[],
        processed_at=now_tashkent(),
    )

    with structlog.testing.capture_logs() as logs:
        mid = await svc._post_trail_outcome(trail, ctx=_seam_ctx())

    assert mid is None
    svc._bot.send_message.assert_not_awaited()
    svc._conductor.submit.assert_not_awaited()
    assert any(e["event"] == "lab_intake_outcome_legacy_silent" for e in logs)


@pytest.mark.parametrize("verdict", sorted(SILENT_VERDICTS, key=str))
async def test_the_seam_stays_silent_for_the_silent_set(
    make_intake_service: Callable[..., Awaitable[Any]], verdict: FileVerdict
) -> None:
    svc, _repo, _sid = await make_intake_service(LabProgram.DONOR)
    trail = FileTrail(
        file_id="f1",
        verdict=verdict,
        form_date=None,
        seen_description="x",
        panel_items=[],
        processed_at=now_tashkent(),
    )

    with structlog.testing.capture_logs() as logs:
        mid = await svc._post_trail_outcome(trail, ctx=_seam_ctx())

    assert mid is None
    svc._bot.send_message.assert_not_awaited()
    # The trail still records WHICH file and why — that is what this event is for.
    assert any(e["event"] == "lab_intake_outcome_silent" for e in logs)


async def test_a_byte_identical_resend_forks_its_duplicate_to_the_brain(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """The third caller is routed through the seam ON PURPOSE even though its
    verdict is already DUPLICATE — «one place», and that place now forks to
    the brain instead of posting the old 🔁 template (owner 2026-08-09)."""
    svc, _repo, _sid = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock()
    trail = FileTrail(
        file_id="f1",
        verdict=FileVerdict.DUPLICATE,
        form_date=None,
        seen_description="x",
        panel_items=[],
        processed_at=now_tashkent(),
    )

    mid = await svc._post_trail_outcome(trail, ctx=_seam_ctx())

    assert mid is None
    svc._bot.send_message.assert_not_awaited()
    _key, line = svc._conductor.submit.await_args.args
    assert "[refused: reason=duplicate]" in line.text


async def test_the_fork_marker_carries_the_reason_AND_what_the_eye_saw(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """lab-one §4.13 promised the marker three parts, and it shipped with one.

    The design says the escalated file rides `[file f<id>] <category>` + a
    machine reason + the perception one-liner. Only the evidence detail was
    there. Both gaps cost real money at runtime: without the REASON the brain
    infers which of the four cases it is from a debug string, and without the
    ONE-LINER it knows nothing about the document — so to say anything specific
    it must call `read_file` and pay for a second read of a file the eye has
    already read. That is the exact expense this phase exists to remove.
    """
    from libs.flows.topic_turns import TopicKey, TopicTurnConductor

    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    svc._conductor = AsyncMock(spec=TopicTurnConductor)
    svc._files.by_telegram_file_id.side_effect = [None, _captured_record("F")]
    svc._capture.capture_and_classify.return_value = CaptureResult(
        FileRef(gs_uri="gs://b/k", mime="image/jpeg", file_id="x"),
        1,
        FileCategory.ANALYSIS_FORM,
    )
    # A real analysis form printed with ANOTHER girl's name — the matcher
    # escalates `unknown_whose`, and the brain has to ask the room whose it is.
    svc._prefetcher.claim = AsyncMock(
        return_value=DocumentFacts(
            doc_type=DocType.ANALYSIS_FORM.value,
            structured={
                "patient_name": "Boshqa Odam",
                "analyses": [{"name": "ВИЧ (HIV)"}],
            },
            parse_ok=True,
        )
    )

    await svc.intake_file(
        send_id=sid,
        file_id="F",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=5,
        source_message_id=1,
    )

    _key, line = svc._conductor.submit.await_args.args
    assert isinstance(_key, TopicKey)
    # 1. the REASON, byte-identical to the enum the code decided with
    assert EscalationReason.UNKNOWN_WHOSE.value in line.text
    # 2. what the EYE saw — so a sentence about this file can be specific
    #    without paying for a second read
    assert "Boshqa Odam" in line.text
    assert "ВИЧ (HIV)" in line.text


def test_every_escalation_reason_has_its_own_category_row() -> None:
    """`_ESCALATION_CATEGORY` falls back to OTHER via `.get` — a 5th
    `EscalationReason` member would silently mis-categorize every one of its
    files (post-work type-design review). Exhaustiveness is pinned here."""
    from apps.lab.services.lab_intake_service import _ESCALATION_CATEGORY

    assert set(_ESCALATION_CATEGORY) == set(EscalationReason)


# ---- lab-dob-cross-check: the intake wiring -------------------------------


_PASSPORT_DOB = date(1989, 11, 12)


def _stub_eye_with_printed_dob(svc: Any, printed: str) -> None:
    """A form of HERS (the fixture girl's one-token name «X») that ALSO prints a
    birthdate — the only reading shape the DOB gate can act on."""
    svc._prefetcher.claim = AsyncMock(
        return_value=DocumentFacts(
            doc_type=DocType.ANALYSIS_FORM.value,
            structured={
                "patient_name": "X",
                "patient_date_of_birth": printed,
                "analyses": [{"name": "ВИЧ (HIV)"}],
            },
            parse_ok=True,
        )
    )


def _stub_dob_reads(
    monkeypatch: pytest.MonkeyPatch,
    *,
    passport: date | None,
    siblings: list[str] | None = None,
) -> tuple[AsyncMock, AsyncMock]:
    """Patch the two reads on the CLASS — `LabRepository` carries `__slots__`,
    so an instance attribute cannot be assigned. Returns both spies."""
    dob = AsyncMock(return_value=passport)
    names = AsyncMock(return_value=siblings or [])
    monkeypatch.setattr(LabRepository, "contact_dob", dob, raising=False)
    monkeypatch.setattr(LabRepository, "arrived_sibling_names", names, raising=False)
    return dob, names


async def _give_her_a_dob(svc: Any, send_id: int, dob: date) -> None:
    """The REAL road: a contacts row with a birthdate, bound to her send. The
    two reads then run their real SQL inside the real service."""
    from tests.conftest import create_test_contact_pg

    pool = svc._repo._pool
    contact = await create_test_contact_pg(pool, name="X")
    await pool.execute(
        "UPDATE call_bot.contacts SET date_of_birth=$2 WHERE id=$1", contact.id, dob
    )
    await pool.execute(
        "UPDATE call_bot.lab_sends SET contact_id=$2 WHERE id=$1", send_id, contact.id
    )


async def test_the_matcher_receives_her_fresh_passport_dob(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    _stub_dob_reads(monkeypatch, passport=_PASSPORT_DOB, siblings=["Karimova Aziza"])
    seen: dict[str, Any] = {}
    # Imported from its OWN module, not read back off the service: mypy runs
    # with implicit re-export off, so `lab_intake_service.match_perception` is
    # not an exported name even though the service imports it.
    real = match_perception

    def _spy(*args: Any, **kwargs: Any) -> Any:
        seen.update(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(lab_intake_service, "match_perception", _spy)

    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )

    assert seen["passport_dob"] == _PASSPORT_DOB
    assert seen["arrived_sibling_names"] == ("Karimova Aziza",)


async def test_a_video_file_skips_both_reads(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A clip prints neither a name nor a date, so paying for two queries per
    # video would buy nothing.
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    dob, names = _stub_dob_reads(monkeypatch, passport=_PASSPORT_DOB)
    svc._prefetcher.claim = AsyncMock(
        return_value=DocumentFacts(
            doc_type=DocType.ULTRASOUND_VIDEO.value, structured={}, parse_ok=True
        )
    )

    await svc.intake_file(
        send_id=sid,
        file_id="v1",
        file_kind="video",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )

    dob.assert_not_awaited()
    names.assert_not_awaited()


async def test_a_dob_mismatch_writes_the_trail_and_the_rejection_event(
    make_intake_service: Callable[..., Awaitable[Any]],
    cleanup_pg: None,
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _give_her_a_dob(svc, sid, _PASSPORT_DOB)
    _stub_eye_with_printed_dob(svc, "1990-01-02")

    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )

    snap = await repo.read_snapshot(sid)
    assert snap.trail[-1].verdict is FileVerdict.REJECTED_WRONG_DOB
    assert snap.trail[-1].printed_dob == date(1990, 1, 2)
    assert all(not s.filled for s in snap.slots)
    payload = await _rejection_payload(svc, sid)
    assert payload["verdict"] == "rejected_wrong_dob"
    assert payload["printed_dob"] == "1990-01-02"
    assert payload["passport_dob"] == "1989-11-12"


async def _rejection_payload(svc: Any, send_id: int) -> dict[str, Any]:
    row = await svc._repo._pool.fetchrow(
        "SELECT payload FROM call_bot.lab_events "
        "WHERE send_id=$1 AND event_type='analysis_rejected' ORDER BY id DESC LIMIT 1",
        send_id,
    )
    assert row is not None
    return dict(row["payload"])


async def test_the_mismatch_is_logged_once_with_both_dates(
    make_intake_service: Callable[..., Awaitable[Any]],
    cleanup_pg: None,
) -> None:
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    await _give_her_a_dob(svc, sid, _PASSPORT_DOB)
    _stub_eye_with_printed_dob(svc, "1990-01-02")

    with structlog.testing.capture_logs() as logs:
        await svc.intake_file(
            send_id=sid,
            file_id="f1",
            file_kind="photo",
            group_id=-100,
            thread_id=5,
            operator_id=9,
        )

    mismatches = [e for e in logs if e["event"] == "lab_dob_mismatch"]
    assert len(mismatches) == 1
    assert mismatches[0]["printed"] == "1990-01-02"
    assert mismatches[0]["passport"] == "1989-11-12"
    assert mismatches[0]["send_id"] == sid
    assert mismatches[0]["file_id"] == "f1"


async def test_a_matching_printed_dob_still_slots(
    make_intake_service: Callable[..., Awaitable[Any]],
    cleanup_pg: None,
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _give_her_a_dob(svc, sid, _PASSPORT_DOB)
    _stub_eye_with_printed_dob(svc, "1989-11-12")

    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )

    snap = await repo.read_snapshot(sid)
    assert snap.trail[-1].verdict is FileVerdict.ACCEPTED
    assert snap.trail[-1].printed_dob is None


async def test_disarm_sibling_belt_reaches_the_matcher(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    _stub_dob_reads(monkeypatch, passport=None)
    seen: dict[str, Any] = {}
    # Imported from its OWN module, not read back off the service: mypy runs
    # with implicit re-export off, so `lab_intake_service.match_perception` is
    # not an exported name even though the service imports it.
    real = match_perception

    def _spy(*args: Any, **kwargs: Any) -> Any:
        seen.update(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(lab_intake_service, "match_perception", _spy)

    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
        disarm_sibling_belt=True,
    )

    assert seen["disarm_sibling_belt"] is True


# ---- lab-dob-cross-check: ONE mix-up question per pack --------------------


TWIN = "Endirbayeva Muslima"
SIBLING = "Enderbayeva Muslima"


async def _twin_send(svc: Any, repo: LabRepository, send_id: int) -> None:
    """Her passport name becomes a near-twin of SIBLING, so the belt can arm."""
    snap = await repo.read_snapshot(send_id)
    await repo.set_snapshot(send_id, snap.model_copy(update={"passport_name": TWIN}))


def _stub_eye_twin_form(svc: Any) -> None:
    svc._prefetcher.claim = AsyncMock(
        return_value=DocumentFacts(
            doc_type=DocType.ANALYSIS_FORM.value,
            structured={"patient_name": TWIN, "analyses": [{"name": "ВИЧ (HIV)"}]},
            parse_ok=True,
        )
    )


async def _stashed(svc: Any, group_id: int, thread_id: int) -> list[PendingGlanceFile]:
    entries: list[PendingGlanceFile] = await svc._read_pending_files(
        group_id, thread_id
    )
    return entries


async def _drop(svc: Any, send_id: int, file_id: str) -> bool:
    resolved: bool = await svc.intake_file(
        send_id=send_id,
        file_id=file_id,
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    return resolved


async def test_the_first_sibling_ambiguous_file_asks_and_stashes_its_sibling_names(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _twin_send(svc, repo, sid)
    _stub_dob_reads(monkeypatch, passport=None, siblings=[SIBLING])
    _stub_eye_twin_form(svc)
    svc._conductor = AsyncMock()

    await _drop(svc, sid, "f1")

    svc._conductor.submit.assert_awaited_once()
    entries = await _stashed(svc, -100, 5)
    assert len(entries) == 1
    assert entries[0].sibling_names == (SIBLING,)


async def test_a_second_sibling_ambiguous_file_of_the_same_send_joins_silently(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """owner 2026-08-05: ONE question per PACK, asked on the FIRST form. Gemini
    still READS every file — only the QUESTION is deduplicated."""
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _twin_send(svc, repo, sid)
    _stub_dob_reads(monkeypatch, passport=None, siblings=[SIBLING])
    _stub_eye_twin_form(svc)
    svc._conductor = AsyncMock()

    await _drop(svc, sid, "f1")
    with structlog.testing.capture_logs() as logs:
        await _drop(svc, sid, "f2")

    assert svc._conductor.submit.await_count == 1
    entries = await _stashed(svc, -100, 5)
    assert [e.file_id for e in entries] == ["f1", "f2"]
    assert all(e.sibling_names == (SIBLING,) for e in entries)
    assert any(e["event"] == "lab_sibling_question_deduplicated" for e in logs)
    # The eye read BOTH files — the dedup is at the FORK, after the read.
    assert svc._prefetcher.claim.await_count == 2


async def test_only_the_flagged_sibling_is_stashed_and_cleared_not_every_arrival(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Post-work finding (two reviewers independently): the stash used to carry
    the WHOLE arrived-sibling read, so one «no mix-up» answer cleared girls the
    worker was never asked about — and a later misfiled form of an unasked
    near-name pair would slot silently, the matcher's one unacceptable error.
    Only the FLAGGED name may ride the stash and the cleared mark."""
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _twin_send(svc, repo, sid)
    # SIBLING is one edit from TWIN (the belt's target); Karimova is merely
    # arrived at the same lab and must NOT be cleared by the answer.
    _stub_dob_reads(monkeypatch, passport=None, siblings=[SIBLING, "Karimova Aziza"])
    _stub_eye_twin_form(svc)
    svc._conductor = AsyncMock()
    # A files row exists so the marker carries `f42` — the answer's token.
    # The full `_wrong_dob_file` shape: `content_hash=None` keeps the row-26
    # reuse shortcut out of the way, `gs_uri`/`category` keep the prior-row
    # probe path walking.
    svc._files.by_telegram_file_id.return_value = SimpleNamespace(
        id=42,
        content_hash=None,
        gs_uri="gs://b/k",
        category=FileCategory.ANALYSIS_FORM,
    )

    await _drop(svc, sid, "f1")

    entries = await _stashed(svc, -100, 5)
    assert [e.sibling_names for e in entries] == [(SIBLING,)]

    outcome = await _resolve(svc, sid, _mixup_facts(file="f42"))

    assert outcome.files == (("f1", "photo"),)
    assert (await repo.read_snapshot(sid)).mixup_cleared_names == (SIBLING,)


async def test_the_deduplicated_file_still_marks_its_queue_row_done(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without `mark_done` the second file's journal row stays `processing`, the
    poller reclaims it at the crash deadline, finds no trail, re-runs the whole
    intake — and asks a SECOND question about a pack the worker has already
    been asked about."""
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _twin_send(svc, repo, sid)
    _stub_dob_reads(monkeypatch, passport=None, siblings=[SIBLING])
    _stub_eye_twin_form(svc)
    svc._conductor = AsyncMock()

    await _drop(svc, sid, "f1")
    await _drop(svc, sid, "f2")

    rows = await repo._pool.fetch(
        "SELECT file_id, status FROM call_bot.lab_intake_queue WHERE send_id=$1",
        sid,
    )
    assert {r["file_id"]: r["status"] for r in rows} == {"f1": "done", "f2": "done"}


async def test_a_non_sibling_escalation_still_asks_while_a_question_hangs(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The dedup is scoped to the belt's OWN entries: an unreadable file is a
    # different question and still deserves its own reply.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _twin_send(svc, repo, sid)
    _stub_dob_reads(monkeypatch, passport=None, siblings=[SIBLING])
    _stub_eye_twin_form(svc)
    svc._conductor = AsyncMock()

    await _drop(svc, sid, "f1")
    _stub_eye_escalates(svc)
    await _drop(svc, sid, "f2")

    assert svc._conductor.submit.await_count == 2


async def test_the_dedup_is_scoped_to_this_send(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Two girls, two topics, therefore two FSM keys — a question hanging on one
    # must never mute the other.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _twin_send(svc, repo, sid)
    other = await repo.create_send(
        lab_id=1, program=LabProgram.DONOR, passport_file_id="p"
    )
    await repo.set_snapshot(other, build_initial_snapshot(LabProgram.DONOR, TWIN))
    _stub_dob_reads(monkeypatch, passport=None, siblings=[SIBLING])
    _stub_eye_twin_form(svc)
    svc._conductor = AsyncMock()

    await _drop(svc, sid, "f1")
    await svc.intake_file(
        send_id=other,
        file_id="f2",
        file_kind="photo",
        group_id=-100,
        thread_id=6,
        operator_id=9,
    )

    assert svc._conductor.submit.await_count == 2


def test_the_belt_escalation_detail_is_the_one_the_service_keys_on() -> None:
    """A CODE-to-CODE contract inside one module pair: `_match_and_record` tells
    the belt's escalation from any OTHER `DISPUTED_MATCH` (which also fires for
    a two-slot analysis name) by this substring. Both sides are asserted HERE,
    in one place, so a reword breaks loudly instead of silently disabling the
    once-per-pack question."""
    from pathlib import Path

    matcher = Path("apps/lab/services/slot_matcher.py").read_text(encoding="utf-8")
    service = Path("apps/lab/services/lab_intake_service.py").read_text(
        encoding="utf-8"
    )

    assert "also matches arrived " in matcher
    assert '"also matches arrived sibling" in' in service


# ---- lab-dob-cross-check: the brain-worded reply seam ---------------------


_WRONG_DOB_MARKER = re.compile(
    r"^\[file f\d+\] analysis_form "
    r"\[refused: reason=rejected_wrong_dob"
    r" printed=\d{4}-\d{2}-\d{2} passport=\d{4}-\d{2}-\d{2}\]"
)


async def _wrong_dob_file(svc: Any, sid: int, *, printed: str = "1990-01-02") -> None:
    await _give_her_a_dob(svc, sid, _PASSPORT_DOB)
    _stub_eye_with_printed_dob(svc, printed)
    # A files row EXISTS, so the marker can carry `f<record_id>` — which is how
    # the brain knows which file the statement is about. `content_hash=None`
    # keeps the row-26 reuse shortcut out of the way.
    svc._files.by_telegram_file_id.return_value = SimpleNamespace(
        id=42,
        content_hash=None,
        gs_uri="gs://b/k",
        category=FileCategory.ANALYSIS_FORM,
    )


async def test_a_wrong_dob_trail_forks_a_statement_and_posts_no_template_reply(
    make_intake_service: Callable[..., Awaitable[Any]],
    cleanup_pg: None,
) -> None:
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    await _wrong_dob_file(svc, sid)
    svc._conductor = AsyncMock()

    await _drop(svc, sid, "f1")

    svc._conductor.submit.assert_awaited_once()
    _key, line = svc._conductor.submit.await_args.args
    assert _WRONG_DOB_MARKER.match(line.text), line.text
    assert "printed=1990-01-02" in line.text
    assert "passport=1989-11-12" in line.text
    # The FACT is code's, the SENTENCE is Claude's — no template line at all.
    svc._bot.send_message.assert_not_awaited()


async def test_the_wrong_dob_marker_is_anchored_on_the_file_message(
    make_intake_service: Callable[..., Awaitable[Any]],
    cleanup_pg: None,
) -> None:
    # queue §9's anchor rule: the answer about a file is a REPLY to that file,
    # and the CODE sets it.
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    await _wrong_dob_file(svc, sid)
    svc._conductor = AsyncMock()

    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
        source_message_id=777,
    )

    _key, line = svc._conductor.submit.await_args.args
    assert line.message_id == 777


async def test_a_wrong_dob_fork_with_no_files_row_degrades_the_marker_head(
    make_intake_service: Callable[..., Awaitable[Any]],
    cleanup_pg: None,
) -> None:
    """The `record is None` arm the fork's own comment promises («degrades to
    «[file] …»») had no direct proof (Post-work reviewer finding): a fork whose
    files-row lookup misses — a very fresh capture race — must still fork a
    well-formed statement, only without the `f<id>` token."""
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    await _wrong_dob_file(svc, sid)
    svc._conductor = AsyncMock()
    svc._files.by_telegram_file_id.return_value = None

    await _drop(svc, sid, "f1")

    _key, line = svc._conductor.submit.await_args.args
    assert line.text.startswith("[file] ")
    assert "[refused: reason=rejected_wrong_dob printed=1990-01-02" in line.text


async def test_the_wrong_dob_fork_reads_the_passport_date_fresh_at_fork_time(
    make_intake_service: Callable[..., Awaitable[Any]],
    cleanup_pg: None,
) -> None:
    """The self-heal §2.1 buys: a passport DOB corrected between the match and
    the fork is the one the room is told about."""
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    await _wrong_dob_file(svc, sid)
    svc._conductor = AsyncMock()
    # What a mid-flight passport correction looks like from the service: the
    # match-time read returns the old date, the fork-time read the corrected one.
    dob = AsyncMock(side_effect=[_PASSPORT_DOB, date(1991, 3, 4)])
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(LabRepository, "contact_dob", dob, raising=False)
        await _drop(svc, sid, "f1")

    assert dob.await_count == 2
    _key, line = svc._conductor.submit.await_args.args
    assert "passport=1991-03-04" in line.text


async def test_no_conductor_wired_logs_a_warning_and_leaves_the_file_recorded(
    make_intake_service: Callable[..., Awaitable[Any]],
    cleanup_pg: None,
) -> None:
    """Deliberately NOT `_fork_exception`'s park-and-page: that protects an
    UNDECIDED file. This one is already recorded — only the sentence is
    missing, and parking it would re-run a decided file forever."""
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _wrong_dob_file(svc, sid)
    svc._conductor = None

    with structlog.testing.capture_logs() as logs:
        resolved = await _drop(svc, sid, "f1")

    assert resolved is not False
    assert any(e["event"] == "lab_refusal_no_conductor" for e in logs)
    snap = await repo.read_snapshot(sid)
    assert snap.trail[-1].verdict is FileVerdict.REJECTED_WRONG_DOB
    rows = await repo._pool.fetch(
        "SELECT status FROM call_bot.lab_intake_queue WHERE send_id=$1", sid
    )
    assert [r["status"] for r in rows] == ["done"]


async def test_the_wrong_dob_path_persists_no_reply_id(
    make_intake_service: Callable[..., Awaitable[Any]],
    cleanup_pg: None,
) -> None:
    # The fork returns no message id, so there is nothing to persist against the
    # queue row (and a repaint may legitimately restate the fact once).
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _wrong_dob_file(svc, sid)
    svc._conductor = AsyncMock()

    await _drop(svc, sid, "f1")

    rows = await repo._pool.fetch(
        "SELECT reply_message_id FROM call_bot.lab_intake_queue WHERE send_id=$1", sid
    )
    assert [r["reply_message_id"] for r in rows] == [None]


async def test_the_repaint_restates_a_wrong_dob_fact_from_the_trail(
    make_intake_service: Callable[..., Awaitable[Any]],
    cleanup_pg: None,
) -> None:
    # `trail.printed_dob` is what makes this possible with no second paid read.
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    await _wrong_dob_file(svc, sid)
    svc._conductor = AsyncMock()
    await _drop(svc, sid, "f1")
    svc._conductor.reset_mock()
    svc._prefetcher.claim.reset_mock()

    outcome = await svc.repaint_from_trail(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        reply_id=None,
        operator_id=9,
    )

    assert outcome.repainted is True
    assert outcome.posted_message_id is None
    svc._conductor.submit.assert_awaited_once()
    _key, line = svc._conductor.submit.await_args.args
    assert "printed=1990-01-02" in line.text
    svc._prefetcher.claim.assert_not_awaited()


# ---- lab-dob-cross-check: the answer round --------------------------------


def _mixup_facts(*, file: str = "f42", mixed_up: object = False) -> dict[str, Any]:
    return {"kind": "mixup_answer", "file": file, "mixed_up": mixed_up}


async def _stash(
    svc: Any, *, file_id: str, record_id: int, siblings: tuple[str, ...]
) -> None:
    await svc._stash_pending_file(
        group_id=-100,
        thread_id=5,
        entry=PendingGlanceFile(
            file_id=file_id,
            file_kind="photo",
            category=FileCategory.ANALYSIS_FORM.value,
            marker=f"[file f{record_id}] analysis_form [disputed_match: …]",
            sibling_names=siblings,
        ),
    )


async def _resolve(svc: Any, sid: int, facts: dict[str, Any]) -> Any:
    return await svc.resolve_mixup_answer(
        send_id=sid, group_id=-100, thread_id=5, facts=facts
    )


async def test_a_no_mixup_answer_returns_every_stashed_belt_file_and_clears_them(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    await _stash(svc, file_id="f1", record_id=42, siblings=(SIBLING,))
    await _stash(svc, file_id="f2", record_id=43, siblings=(SIBLING,))

    outcome = await _resolve(svc, sid, _mixup_facts())

    assert outcome.mixed_up is False
    assert outcome.files == (("f1", "photo"), ("f2", "photo"))
    assert await _stashed(svc, -100, 5) == []


async def test_a_no_mixup_answer_writes_the_cleared_sibling_names_to_the_snapshot(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # So later files of the pack pass the belt without asking again.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _stash(svc, file_id="f1", record_id=42, siblings=(SIBLING,))

    await _resolve(svc, sid, _mixup_facts())

    assert (await repo.read_snapshot(sid)).mixup_cleared_names == (SIBLING,)


async def test_a_failing_cleared_mark_write_still_returns_the_files(
    make_intake_service: Callable[..., Awaitable[Any]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Post-work reviewer finding: the stash is already cleared by the time the
    snapshot mark is written, so an infra error there must DEGRADE (a later
    file of the pack may ask again) — never swallow the resubmit, which would
    drop the pack tail from every durable record."""
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    await _stash(svc, file_id="f1", record_id=42, siblings=(SIBLING,))

    async def _boom(self: Any, *a: Any, **kw: Any) -> None:
        raise asyncpg.PostgresError("connection dropped")

    monkeypatch.setattr(LabRepository, "apply_to_snapshot", _boom, raising=False)

    outcome = await _resolve(svc, sid, _mixup_facts())

    assert outcome.mixed_up is False
    assert outcome.files == (("f1", "photo"),)
    assert await _stashed(svc, -100, 5) == []


async def test_a_mixed_up_answer_clears_the_stash_and_returns_nothing(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # «Mixed up» → the whole tail is NOT counted; nothing is written.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _stash(svc, file_id="f1", record_id=42, siblings=(SIBLING,))

    outcome = await _resolve(svc, sid, _mixup_facts(mixed_up=True))

    assert outcome.mixed_up is True
    assert outcome.files == ()
    assert await _stashed(svc, -100, 5) == []
    assert (await repo.read_snapshot(sid)).mixup_cleared_names == ()


async def test_both_branches_clear_the_belt_stash_entries(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """Leaving them would keep the once-per-pack check permanently true, so a
    genuinely NEW sibling could never be asked about — and a later RELAY_OUT
    confirm would carry them as «the glance files it answers»."""
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    await _stash(svc, file_id="f1", record_id=42, siblings=(SIBLING,))
    await _resolve(svc, sid, _mixup_facts(mixed_up=True))
    await _stash(svc, file_id="f2", record_id=43, siblings=(SIBLING,))
    await _resolve(svc, sid, _mixup_facts(file="f43"))

    assert await _stashed(svc, -100, 5) == []


async def test_only_the_belt_entries_are_taken(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    await _stash(svc, file_id="f1", record_id=42, siblings=(SIBLING,))
    await _stash(svc, file_id="unreadable", record_id=99, siblings=())

    outcome = await _resolve(svc, sid, _mixup_facts())

    assert outcome.files == (("f1", "photo"),)
    survivors = await _stashed(svc, -100, 5)
    assert [e.file_id for e in survivors] == ["unreadable"]


async def test_a_facts_line_naming_no_stashed_file_is_refused_and_logged(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """§5.11's hallucination bound: the token is used ONLY to validate that the
    answer belongs to a hanging question, never to select which files re-run."""
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    await _stash(svc, file_id="f1", record_id=42, siblings=(SIBLING,))

    with structlog.testing.capture_logs() as logs:
        outcome = await _resolve(svc, sid, _mixup_facts(file="f999"))

    assert outcome.mixed_up is False
    assert outcome.files == ()
    assert any(e["event"] == "lab_mixup_answer_unmatched" for e in logs)
    assert await _stashed(svc, -100, 5) != []  # nothing cleared


async def test_an_answer_with_no_belt_entry_at_all_is_refused(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)

    with structlog.testing.capture_logs() as logs:
        outcome = await _resolve(svc, sid, _mixup_facts())

    assert outcome.files == ()
    assert any(e["event"] == "lab_mixup_answer_unmatched" for e in logs)


@pytest.mark.parametrize("value", ["yes", 1, 0, None, "false"])
async def test_a_malformed_mixed_up_value_is_refused(
    make_intake_service: Callable[..., Awaitable[Any]], value: object
) -> None:
    # Only a real bool counts — `isinstance(v, bool)`, so an int 1 is refused
    # too. A brain that answers in prose must not accidentally count a file.
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    await _stash(svc, file_id="f1", record_id=42, siblings=(SIBLING,))

    with structlog.testing.capture_logs() as logs:
        outcome = await _resolve(svc, sid, _mixup_facts(mixed_up=value))

    assert outcome.files == ()
    assert any(e["event"] == "lab_mixup_answer_unmatched" for e in logs)
    assert await _stashed(svc, -100, 5) != []


async def test_the_cleared_names_union_with_what_is_already_there(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    snap = await repo.read_snapshot(sid)
    await repo.set_snapshot(
        sid, snap.model_copy(update={"mixup_cleared_names": ("Karimova Aziza",)})
    )
    await _stash(svc, file_id="f1", record_id=42, siblings=(SIBLING,))

    await _resolve(svc, sid, _mixup_facts())

    assert (await repo.read_snapshot(sid)).mixup_cleared_names == (
        "Karimova Aziza",
        SIBLING,
    )


async def test_a_disarmed_accepted_file_records_the_audit_mark(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # The audit mark that a HUMAN'S WORD, not a birthdate, separated the twins.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)

    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
        disarm_sibling_belt=True,
    )

    row = await repo._pool.fetchrow(
        "SELECT payload FROM call_bot.lab_events "
        "WHERE send_id=$1 AND event_type='analysis_slotted' ORDER BY id DESC LIMIT 1",
        sid,
    )
    assert row is not None
    assert dict(row["payload"])["sibling_belt_disarmed"] is True


async def test_an_ordinary_run_carries_no_disarmed_mark(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)

    await _drop(svc, sid, "f1")

    row = await repo._pool.fetchrow(
        "SELECT payload FROM call_bot.lab_events "
        "WHERE send_id=$1 AND event_type='analysis_slotted' ORDER BY id DESC LIMIT 1",
        sid,
    )
    assert row is not None
    assert "sibling_belt_disarmed" not in dict(row["payload"])


async def test_a_disarmed_run_still_honours_the_dob_gate(
    make_intake_service: Callable[..., Awaitable[Any]],
    cleanup_pg: None,
) -> None:
    # Belt-only disarm: the human's word replaces the MISSING second signature,
    # never a present one.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _give_her_a_dob(svc, sid, _PASSPORT_DOB)
    _stub_eye_with_printed_dob(svc, "1990-01-02")
    svc._conductor = AsyncMock()

    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
        disarm_sibling_belt=True,
    )

    snap = await repo.read_snapshot(sid)
    assert snap.trail[-1].verdict is FileVerdict.REJECTED_WRONG_DOB


# ---- lab-dob-cross-check: the known-file reuse exclusion ------------------


async def test_a_wrong_dob_trail_is_never_reused_for_a_byte_identical_resend(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """The stored outcome can be STALE — her passport DOB may have been
    corrected since (the exact self-heal §2.1 buys), and copying the old
    rejection would re-reject a now-valid form forever. One paid read is the
    price of correctness here."""
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _seed_trail(repo, sid, verdict=FileVerdict.REJECTED_WRONG_DOB, tg="OLD")
    svc._files.by_telegram_file_id.side_effect = [None, _captured_record("NEW")]
    svc._files.telegram_ids_by_hash.return_value = ["OLD"]

    await svc.intake_file(
        send_id=sid,
        file_id="NEW",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )

    # The MATCHER ran — the verdict was not copied.
    svc._prefetcher.claim.assert_awaited_once()


async def test_no_rejection_is_ever_copied_from_the_trail(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # Owner 2026-08-09: the whole rejection family is brain-worded, and the
    # belt copies none of them — the facts behind ANY refusal may have changed
    # (panel, freshness, the matcher's own cures). Fresh read instead.
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    await _seed_trail(repo, sid, verdict=FileVerdict.NOT_IN_PANEL, tg="OLD")
    svc._files.by_telegram_file_id.side_effect = [None, _captured_record("NEW")]
    svc._files.telegram_ids_by_hash.return_value = ["OLD"]
    _stub_operator_records_trail(svc, repo, sid, file_id="f1")

    await svc.intake_file(
        send_id=sid,
        file_id="NEW",
        file_kind="photo",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )

    svc._prefetcher.claim.assert_awaited()  # fresh read, no copy


# ---- owner 2026-08-09: the hybrid — unresolved rows resolved by the brain --


def _stub_eye_with_unmatched_row(svc: Any) -> None:
    """A biochem-style form: АЛТ matches, «Гликолизированный гемоглобин» (the
    lab's misspelling) matches nothing by dictionary."""
    facts = DocumentFacts(
        doc_type="analysis_form",
        structured={
            "patient_name": "X",
            "analyses": [
                {
                    "name": "БИОХИМИЧЕСКИЕ АНАЛИЗЫ",
                    "rows": [
                        {"name": "АЛТ", "value": "24", "unit": "U/l"},
                        {
                            "name": "Гликолизированный гемоглобин",
                            "value": "5.9",
                            "unit": "%",
                        },
                    ],
                }
            ],
        },
        parse_ok=True,
    )
    svc._prefetcher.claim = AsyncMock(return_value=facts)


def _dialog_answering(text: str) -> Any:
    async def _gen(*_a: Any, **_kw: Any):
        yield SimpleNamespace(kind="end", text=text)

    dialog = MagicMock()
    dialog.send = _gen
    return dialog


async def test_an_unmatched_row_is_placed_by_the_brains_mapping(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.SURROGATE)
    _stub_eye_with_unmatched_row(svc)
    svc._dialog = _dialog_answering(
        '[[FACTS: {"kind": "row_mapping", "mappings": '
        '[{"row": 1, "slot": "hba1c", "note": ""}]}]]'
    )
    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="document",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )
    snap = await repo.read_snapshot(sid)
    filled = {s.panel_item for s in snap.slots if s.filled}
    assert "alt" in filled  # the dictionary's own hit
    assert "hba1c" in filled  # the brain's meaning-hit


async def test_a_refused_mapping_forks_a_rows_note_and_files_the_rest(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.SURROGATE)
    svc._conductor = AsyncMock()
    _stub_eye_with_unmatched_row(svc)
    svc._dialog = _dialog_answering(
        '[[FACTS: {"kind": "row_mapping", "mappings": '
        '[{"row": 1, "slot": null, "note": "another test"}]}]]'
    )
    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="document",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )
    snap = await repo.read_snapshot(sid)
    filled = {s.panel_item for s in snap.slots if s.filled}
    assert "alt" in filled and "hba1c" not in filled
    _key, line = svc._conductor.submit.await_args.args
    assert "reason=rows_unmatched" in line.text
    assert "another test" in line.text


async def test_a_dead_brain_degrades_loudly_and_still_files_the_matched_part(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.SURROGATE)
    _stub_eye_with_unmatched_row(svc)
    svc._dialog = None  # no dialog manager wired
    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="document",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )
    snap = await repo.read_snapshot(sid)
    filled = {s.panel_item for s in snap.slots if s.filled}
    assert "alt" in filled  # degraded to the dictionary result, never blocked


# ---- fixes 1b/2/6 (owner 2026-08-09): mapping by number, no silence --------


async def test_a_same_cell_brain_answer_merges_quietly(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """The CMV IgM case: the brain maps a second row into a cell THIS file
    already filled → its values merge in, NO rows_unmatched fork, no reply."""
    svc, repo, sid = await make_intake_service(LabProgram.SURROGATE)
    svc._conductor = AsyncMock()
    facts = DocumentFacts(
        doc_type="analysis_form",
        structured={
            "patient_name": "X",
            "analyses": [
                {"name": "ЦМВ IgG", "rows": [{"name": "ЦМВ IgG", "value": "1.0"}]},
                {
                    "name": "Cytomegalovirus IgM",
                    "rows": [{"name": "Cytomegalovirus IgM", "value": "2.0"}],
                },
            ],
        },
        parse_ok=True,
    )
    svc._prefetcher.claim = AsyncMock(return_value=facts)
    svc._dialog = _dialog_answering(
        '[[FACTS: {"kind": "row_mapping", "mappings": '
        '[{"row": 1, "slot": "cmv", "note": ""}]}]]'
    )
    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="document",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )
    snap = await repo.read_snapshot(sid)
    cmv = next(s for s in snap.slots if s.panel_item == "cmv")
    assert cmv.filled
    assert sorted(p.value for p in cmv.parameters) == ["1.0", "2.0"]
    svc._conductor.submit.assert_not_awaited()  # no fork — nothing was lost


async def test_an_unanswered_row_still_reaches_the_room(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """Fix 2: the brain skipping a row (or answering an unusable number) is NOT
    silence — the row rides the rows_unmatched fork, and the mismatch pages the
    error topic (fix 6, LAB-MISMATCH)."""
    import structlog.testing

    svc, repo, sid = await make_intake_service(LabProgram.SURROGATE)
    svc._conductor = AsyncMock()
    _stub_eye_with_unmatched_row(svc)
    svc._dialog = _dialog_answering(
        '[[FACTS: {"kind": "row_mapping", "mappings": '
        '[{"row": 99, "slot": "hba1c", "note": ""}]}]]'
    )
    with structlog.testing.capture_logs() as logs:
        await svc.intake_file(
            send_id=sid,
            file_id="f1",
            file_kind="document",
            group_id=-100,
            thread_id=9,
            operator_id=1,
        )
    snap = await repo.read_snapshot(sid)
    filled = {s.panel_item for s in snap.slots if s.filled}
    assert "hba1c" not in filled  # index 99 names no row — nothing guessed
    _key, line = svc._conductor.submit.await_args.args
    assert "reason=rows_unmatched" in line.text
    assert any(
        e["event"].startswith("LAB-MISMATCH") for e in logs
    )  # fix 6: the error topic sees it


# ---- fix 4 (owner 2026-08-09): pack-wide warm-up ---------------------------


async def test_warm_pack_captures_every_file_and_swallows_failures(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    svc, _repo, sid = await make_intake_service(LabProgram.SURROGATE)
    svc._capture.capture_and_classify.side_effect = [
        MagicMock(category=FileCategory.ANALYSIS_FORM),
        RuntimeError("classify down"),
    ]
    await svc.warm_pack(
        sid,
        [
            ("wf1", "document", "application/pdf", 1),
            ("wf2", "document", "application/pdf", 1),
        ],
    )
    # Both files were attempted; the failure was swallowed (speculative pass).
    assert svc._capture.capture_and_classify.await_count == 2


# ---- the funnel end-to-end (owner 2026-08-17) ------------------------------


async def test_a_rowless_conclusion_is_placed_by_the_brain_with_its_text(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """The cytology case end-to-end: descriptive conclusion, zero rows → the
    brain maps it by meaning → the cell holds the whole conclusion text."""
    svc, repo, sid = await make_intake_service(LabProgram.SURROGATE)
    svc._conductor = AsyncMock()
    facts = DocumentFacts(
        doc_type="conclusion",
        structured={
            "patient_name": "X",
            "analyses": [],
            "conclusion_text": "Результат цитологического исследования. NILM.",
        },
        parse_ok=True,
    )
    svc._prefetcher.claim = AsyncMock(return_value=facts)
    svc._dialog = _dialog_answering(
        '[[FACTS: {"kind": "row_mapping", "mappings": '
        '[{"row": 1, "slot": "pap_smear", "note": ""}]}]]'
    )
    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="document",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )
    snap = await repo.read_snapshot(sid)
    pap = next(s for s in snap.slots if s.panel_item == "pap_smear")
    assert pap.filled
    assert pap.conclusion is not None and "NILM" in pap.conclusion
    svc._conductor.submit.assert_not_awaited()  # mapped cleanly — no fork


async def test_a_fully_refused_mapping_speaks_once_not_twice(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    """When the brain maps NOTHING, the record path's not-in-panel refusal is
    the single voice — no extra rows_unmatched fork saying the same thing."""
    svc, repo, sid = await make_intake_service(LabProgram.SURROGATE)
    svc._conductor = AsyncMock()
    facts = DocumentFacts(
        doc_type="conclusion",
        structured={
            "patient_name": "X",
            "analyses": [],
            "conclusion_text": "Заключение стоматолога: кариеса нет.",
        },
        parse_ok=True,
    )
    svc._prefetcher.claim = AsyncMock(return_value=facts)
    svc._dialog = _dialog_answering(
        '[[FACTS: {"kind": "row_mapping", "mappings": '
        '[{"row": 1, "slot": null, "note": "not a panel test"}]}]]'
    )
    await svc.intake_file(
        send_id=sid,
        file_id="f1",
        file_kind="document",
        group_id=-100,
        thread_id=9,
        operator_id=1,
    )
    snap = await repo.read_snapshot(sid)
    assert not any(s.filled for s in snap.slots)
    # exactly ONE conductor line for this file (the not-in-panel refusal),
    # never a second rows_unmatched fork on top
    forks = [
        c.args[1].text
        for c in svc._conductor.submit.await_args_list
        if "[file" in c.args[1].text or "refused" in c.args[1].text
    ]
    assert len(forks) == 1, forks
    assert "rows_unmatched" not in forks[0]


def test_slotted_payload_carries_the_anketa_page_stamp() -> None:
    """Owner 2026-08-17: the sheet's shape + printed page number ride from the
    matcher into the ANALYSIS_SLOTTED payload — the delivery reads them back to
    lay the листы in true order. Absent stamps write NO keys (old journals stay
    byte-identical)."""
    import dataclasses

    from apps.lab.models.enums import FileVerdict, LabEventType
    from apps.lab.services.lab_intake_service import _record_events
    from apps.lab.services.slotting import SlottingInput

    snap = build_initial_snapshot(LabProgram.SURROGATE, "X")
    snap = snap.model_copy(
        update={
            "slots": [
                s.model_copy(update={"filled": True, "file_id": "pg1"})
                if s.panel_item == "anketa"
                else s
                for s in snap.slots
            ]
        }
    )
    inp = SlottingInput(
        file_id="pg1",
        name_match=True,
        is_form=True,
        in_panel=True,
        form_date=None,
        decisions=[],
        seen_description="",
        anketa_page_kind="question",
        anketa_page_no=2,
    )
    rows = _record_events(
        snap,
        inp,
        verdict=FileVerdict.ACCEPTED,
        dialog_id=None,
        operator_id=1,
        sibling_belt_disarmed=False,
    )
    assert len(rows) == 1
    event_type, payload, _by = rows[0]
    assert event_type is LabEventType.ANALYSIS_SLOTTED
    assert payload["page_kind"] == "question"
    assert payload["page_no"] == 2

    bare = _record_events(
        snap,
        dataclasses.replace(inp, anketa_page_kind="", anketa_page_no=None),
        verdict=FileVerdict.ACCEPTED,
        dialog_id=None,
        operator_id=1,
        sibling_belt_disarmed=False,
    )
    assert "page_kind" not in bare[0][1] and "page_no" not in bare[0][1]
