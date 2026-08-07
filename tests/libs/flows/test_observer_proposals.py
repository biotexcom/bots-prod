"""ObserverProposalsRepo against a real worker DB (migration conduit/007) plus
the module's pure helpers (STATE lines, boot brain version).

observer_proposals is NOT in the cleanup TRUNCATE list (the brain_dialogs
precedent — analytics rows are append-forever), so every test uses its own
unique chat_id from the module counter and never collides."""

from __future__ import annotations

import itertools
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import asyncpg
import pytest
from pydantic import ValidationError

from libs.flows.brain_dialog import ReplyPosted
from libs.flows.fate_seams import FateHookSeams
from libs.flows.observer_proposals import (
    _DECISION_HOOK_KINDS,
    ClarifyPayload,
    DecisionPayload,
    DesignatedPresser,
    ObserverProposalKind,
    ObserverProposalsRepo,
    PendingGlanceFile,
    PressClass,
    PresserCriterion,
    ProposalConfidence,
    ProposalFate,
    ProposalRow,
    RelayOutPayload,
    TriggerSpan,
    _classify_reply,
    brain_version_at_boot,
    build_observer_state_lines,
    build_reply_fate_hook,
    parse_payload,
    write_confirmed_fate,
)

# The DB tests share the session-scoped test_pool → session loop scope; the
# pure-helper tests below stay sync (no module-wide asyncio mark on purpose).
_db_test = pytest.mark.asyncio(loop_scope="session")

# Unique per test — rows persist across tests in the worker's session DB.
_chat_ids = itertools.count(-1_007_000_001, -1)


def _repo(pool: asyncpg.Pool) -> ObserverProposalsRepo:
    return ObserverProposalsRepo(pool, brain_version="abc1234")


def _relay_payload(text: str = "hi") -> RelayOutPayload:
    return RelayOutPayload(
        recipient="manager", text=text, text_ru=text, press_class=PressClass.QA
    )


async def _raise(
    repo: ObserverProposalsRepo,
    chat_id: int,
    *,
    thread_id: int | None = 7,
    kind: ObserverProposalKind = ObserverProposalKind.RELAY_OUT,
    summary: str = "relay to manager",
    payload: RelayOutPayload | DecisionPayload | ClarifyPayload | None = None,
) -> int:
    return await repo.insert_raise(
        contact_id=None,
        surface="doctor_1st",
        chat_id=chat_id,
        thread_id=thread_id,
        kind=kind,
        confidence=ProposalConfidence.CONFIDENT,
        summary=summary,
        payload=payload if payload is not None else _relay_payload(),
        trigger_span=TriggerSpan(from_message_id=1, to_message_id=3),
        model="sonnet-5",
    )


@_db_test
async def test_insert_raise_then_set_fate_roundtrip(test_pool: asyncpg.Pool) -> None:
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    pid = await _raise(repo, chat)
    await repo.set_msg_id(pid, 555)
    row = await repo.get(pid)
    assert row is not None and row.fate is None and row.proposal_msg_id == 555
    assert row.kind is ObserverProposalKind.RELAY_OUT
    assert row.payload == _relay_payload().model_dump(mode="json")
    assert row.trigger_span == TriggerSpan(from_message_id=1, to_message_id=3)
    await repo.set_fate(pid, ProposalFate.CONFIRMED, actor_id=9, actor_role="doctor")
    await repo.set_fate(pid, ProposalFate.CANCELLED)  # second write must NO-OP
    row2 = await repo.get(pid)
    assert row2 is not None
    assert row2.fate is ProposalFate.CONFIRMED  # first terminal fate wins
    assert row2.fate_actor_id == 9 and row2.fate_actor_role == "doctor"
    assert row2.fate_at is not None


@_db_test
async def test_mark_superseded_sets_fate_and_pointer(test_pool: asyncpg.Pool) -> None:
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    old = await _raise(repo, chat)
    new = await _raise(repo, chat)
    await repo.mark_superseded(old, new)
    row = await repo.get(old)
    assert row is not None
    assert row.fate is ProposalFate.SUPERSEDED
    assert row.superseded_by == new


@_db_test
async def test_pending_of_kind_ignores_fated_rows(test_pool: asyncpg.Pool) -> None:
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    fated = await _raise(repo, chat, kind=ObserverProposalKind.VERDICT)
    await repo.set_fate(fated, ProposalFate.CANCELLED)
    live = await _raise(repo, chat, kind=ObserverProposalKind.VERDICT)
    other_kind = await _raise(repo, chat, kind=ObserverProposalKind.CLARIFY)
    found = await repo.pending_of_kind(chat, 7, ObserverProposalKind.VERDICT)
    assert found is not None and found.id == live
    latest = await repo.latest_pending(chat, 7)
    assert latest is not None and latest.id == other_kind  # newest pending wins
    all_pending = await repo.pending_for_topic(chat, 7)
    assert [r.id for r in all_pending] == [live, other_kind]


@_db_test
async def test_open_relays_requires_null_answered_at(test_pool: asyncpg.Pool) -> None:
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    pid = await _raise(repo, chat)
    await repo.set_fate(pid, ProposalFate.CONFIRMED, actor_id=9, actor_role="doctor")
    await repo.record_relay_sent(pid, {"recipient": "manager", "sent_msg_ids": [1]})
    assert [r.id for r in await repo.open_relays(chat, 7)] == [pid]
    assert [r.id for r in await repo.recent_confirmed_relays(chat, 7)] == [pid]
    await repo.record_relay_answered(pid, 777)
    assert await repo.open_relays(chat, 7) == []
    row = await repo.get(pid)
    assert row is not None and row.relay is not None
    assert row.relay["answer_msg_id"] == 777 and row.relay["answered_at"]
    # answered relays stay in the recent list (the dedup source)
    assert [r.id for r in await repo.recent_confirmed_relays(chat, 7)] == [pid]


@_db_test
async def test_relay_answered_before_sent_stamp_still_persists(
    test_pool: asyncpg.Pool,
) -> None:
    # relay is NULL until record_relay_sent; SQL `NULL || jsonb` is NULL, so
    # without the COALESCE the answer facts would vanish silently (db-audit f7).
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    pid = await _raise(repo, chat)
    await repo.record_relay_answered(pid, 777)
    row = await repo.get(pid)
    assert row is not None and row.relay is not None
    assert row.relay["answer_msg_id"] == 777 and row.relay["answered_at"]


@_db_test
async def test_expire_pending_marks_only_this_topic(test_pool: asyncpg.Pool) -> None:
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    here = await _raise(repo, chat, thread_id=7)
    other_thread = await _raise(repo, chat, thread_id=8)
    count = await repo.expire_pending_for_topic(chat, 7)
    assert count == 1
    swept = await repo.get(here)
    survivor = await repo.get(other_thread)
    assert swept is not None and swept.fate is ProposalFate.EXPIRED
    assert survivor is not None and survivor.fate is None


@_db_test
async def test_bump_wrong_role_increments(test_pool: asyncpg.Pool) -> None:
    repo = _repo(test_pool)
    pid = await _raise(repo, next(_chat_ids))
    await repo.bump_wrong_role(pid)
    await repo.bump_wrong_role(pid)
    row = await repo.get(pid)
    assert row is not None and row.wrong_role_presses == 2


@_db_test
async def test_chain_first_payload_walks_to_head(test_pool: asyncpg.Pool) -> None:
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    first = await _raise(repo, chat, payload=_relay_payload("v1"))
    second = await _raise(repo, chat, payload=_relay_payload("v2"))
    third = await _raise(repo, chat, payload=_relay_payload("v3"))
    await repo.mark_superseded(first, second)
    await repo.mark_superseded(second, third)
    head = _relay_payload("v1").model_dump(mode="json")
    assert await repo.chain_first_payload(third) == head
    assert await repo.chain_first_payload(first) == head


@_db_test
async def test_insert_raise_stores_designated_presser(test_pool: asyncpg.Pool) -> None:
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    pid = await repo.insert_raise(
        contact_id=None,
        surface="doctor_1st",
        chat_id=chat,
        thread_id=7,
        kind=ObserverProposalKind.VERDICT,
        confidence=ProposalConfidence.CONFIDENT,
        summary="s",
        payload=DecisionPayload(body="s"),
        trigger_span=None,
        model="sonnet-5",
        designated_presser=DesignatedPresser(
            telegram_id=500, role="doctor", name="Duty Doctor"
        ),
        presser_criterion=PresserCriterion.DOCTOR_DECISION,
        presser_rationale="case duty",
    )
    row = await repo.get(pid)
    assert row is not None
    assert row.designated_presser_id == 500
    assert row.designated_presser_role == "doctor"
    assert row.designated_presser_name == "Duty Doctor"
    assert row.presser_criterion is PresserCriterion.DOCTOR_DECISION
    assert row.presser_rationale == "case duty"


@_db_test
async def test_record_relay_event_id_merges_into_relay_jsonb(
    test_pool: asyncpg.Pool,
) -> None:
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    pid = await _raise(repo, chat, kind=ObserverProposalKind.RELAY_OUT)
    await repo.record_relay_event_id(pid, 7100)
    row = await repo.get(pid)
    assert row is not None
    assert row.relay == {"event_id": 7100}


@_db_test
async def test_write_confirmed_fate_unedited_chain(test_pool: asyncpg.Pool) -> None:
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    pid = await _raise(repo, chat, kind=ObserverProposalKind.VERDICT)
    row = await repo.get(pid)
    assert row is not None
    edited = await write_confirmed_fate(
        repo, row, presser_id=500, actor_role="doctor", effect_event_id=9001
    )
    assert edited is False
    after = await repo.get(pid)
    assert after is not None
    assert after.fate is ProposalFate.CONFIRMED
    assert after.fate_actor_id == 500
    assert after.effect_event_id == 9001


@_db_test
async def test_write_confirmed_fate_edited_chain_records_diff(
    test_pool: asyncpg.Pool,
) -> None:
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    first_pid = await _raise(repo, chat, kind=ObserverProposalKind.VERDICT)
    # An amended raise supersedes the first — the chain head's payload differs.
    second_pid = await repo.insert_raise(
        contact_id=None,
        surface="doctor_1st",
        chat_id=chat,
        thread_id=7,
        kind=ObserverProposalKind.VERDICT,
        confidence=ProposalConfidence.CONFIDENT,
        summary="s2",
        payload=DecisionPayload(body="final"),
        trigger_span=None,
        model="sonnet-5",
    )
    await repo.mark_superseded(first_pid, second_pid)
    row = await repo.get(second_pid)
    assert row is not None
    edited = await write_confirmed_fate(repo, row, presser_id=500)
    assert edited is True  # chain head (relay shape) != final (decision shape)
    after = await repo.get(second_pid)
    assert after is not None
    assert after.fate is ProposalFate.EDITED_CONFIRMED
    assert after.edit_diff is not None
    # C8: album_msg_ids is stripped from the stored diff on both sides.
    first_cmp = _relay_payload().model_dump(mode="json")
    first_cmp.pop("album_msg_ids", None)
    final_cmp = DecisionPayload(body="final").model_dump(mode="json")
    final_cmp.pop("album_msg_ids", None)
    assert after.edit_diff["first"] == first_cmp
    assert after.edit_diff["final"] == final_cmp


@_db_test
async def test_pending_by_msg_id_resolves_across_kinds(test_pool: asyncpg.Pool) -> None:
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    pid_v = await _raise(repo, chat, kind=ObserverProposalKind.VERDICT)
    pid_r = await _raise(repo, chat, kind=ObserverProposalKind.RELAY_OUT)
    await repo.set_msg_id(pid_v, 601)
    await repo.set_msg_id(pid_r, 602)
    found_r = await repo.pending_by_msg_id(chat, 7, 602)
    found_v = await repo.pending_by_msg_id(chat, 7, 601)
    assert found_r is not None and found_r.id == pid_r
    assert found_v is not None and found_v.id == pid_v
    assert await repo.pending_by_msg_id(chat, 7, 603) is None
    await repo.set_fate(pid_r, ProposalFate.CANCELLED, actor_id=1)
    assert await repo.pending_by_msg_id(chat, 7, 602) is None  # fated


# -- pure helpers -----------------------------------------------------------


def _row(pid: int, **over: Any) -> ProposalRow:
    base: dict[str, Any] = {
        "id": pid,
        "contact_id": None,
        "surface": "doctor_1st",
        "chat_id": -100,
        "thread_id": 7,
        "kind": ObserverProposalKind.RELAY_OUT,
        "confidence": ProposalConfidence.CONFIDENT,
        "summary": f"summary {pid}",
        "payload": {},
        "trigger_span": None,
        "brain_version": "abc1234",
        "model": "sonnet-5",
        "proposal_msg_id": None,
        "fate": None,
        "fate_at": None,
        "fate_actor_id": None,
        "fate_actor_role": None,
        "edit_diff": None,
        "superseded_by": None,
        "wrong_role_presses": 0,
        "effect_event_id": None,
        "relay": None,
        "created_at": None,
    }
    base.update(over)
    return ProposalRow(**base)


def test_build_observer_state_lines_shapes() -> None:
    lines = build_observer_state_lines(
        pending=[_row(1, kind=ObserverProposalKind.VERDICT)],
        open_relays=[_row(2)],
        recent=[_row(3)],
        incoming_open=("[m44] question from the manager",),
    )
    assert len(lines) == 3
    assert lines[0].startswith("pending proposal: ") and "[p1]" in lines[0]
    assert "verdict" in lines[0]
    assert lines[1].startswith("open questions: ")
    assert "[p2]" in lines[1] and "[m44]" in lines[1]
    assert lines[2].startswith("recent relays: ") and "[p3]" in lines[2]


def test_build_observer_state_lines_empty_inputs_emit_no_line() -> None:
    assert build_observer_state_lines(pending=[], open_relays=[], recent=[]) == []
    only_incoming = build_observer_state_lines(
        pending=[], open_relays=[], recent=[], incoming_open=("[m1] q",)
    )
    assert len(only_incoming) == 1 and only_incoming[0].startswith("open questions: ")


def test_brain_version_at_boot_falls_back_to_unknown(tmp_path: Path) -> None:
    assert brain_version_at_boot(tmp_path) == "unknown"


# ---- non-DB: the fate hook + the shared press-side row resolve --------------


def _mock_row(
    rid: int, *, fate: ProposalFate | None = None, proposal_msg_id: int | None = None
) -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(id=rid, fate=fate, proposal_msg_id=proposal_msg_id)


async def test_fate_hook_supersedes_previous_pending_of_same_kind() -> None:
    # Post-work CR gap 1: a second raise of the SAME kind must mark the
    # previous pending row superseded and stash the NEW id (never tested
    # through the hook before — only via the repo method directly).
    from libs.flows.brain_dialog import ReplyPosted
    from libs.flows.observer_proposals import build_reply_fate_hook

    repo = AsyncMock(spec=ObserverProposalsRepo)
    repo.pending_of_kind.return_value = _mock_row(5)
    repo.insert_raise.return_value = 6
    state = AsyncMock()
    hook = build_reply_fate_hook(
        proposals=repo,
        state=state,
        surface="doctor_1st",
        contact_id=1,
        topic=(-100, 7),
        model="m",
        trigger_span=None,
    )
    await hook(
        ReplyPosted(
            body="Вердикт: годна.",
            is_confirm=True,
            facts_raw='{"kind": "verdict"}',
            msg_ids=(11,),
        )
    )
    repo.mark_superseded.assert_awaited_once_with(5, 6)
    state.update_data.assert_awaited_once_with(pending_proposal_id=6)


async def test_fate_hook_strips_the_superseded_keyboard() -> None:
    # f8a §4.4: a second raise of the same kind strips the OLD proposal's
    # keyboard immediately, via the seams' strip_keyboard callback.
    from libs.flows.brain_dialog import ReplyPosted
    from libs.flows.observer_proposals import build_reply_fate_hook

    repo = AsyncMock(spec=ObserverProposalsRepo)
    repo.pending_of_kind.return_value = _mock_row(5, proposal_msg_id=610)
    repo.insert_raise.return_value = 6
    stripped: list[int] = []

    async def _strip(mid: int) -> None:
        stripped.append(mid)

    hook = build_reply_fate_hook(
        proposals=repo,
        state=AsyncMock(),
        surface="doctor_1st",
        contact_id=1,
        topic=(-100, 7),
        model="m",
        trigger_span=None,
        seams=FateHookSeams(strip_keyboard=_strip),
    )
    await hook(
        ReplyPosted(
            body="v", is_confirm=True, facts_raw='{"kind": "verdict"}', msg_ids=(11,)
        )
    )
    repo.mark_superseded.assert_awaited_once_with(5, 6)
    assert stripped == [610]  # the OLD proposal's keyboard carrier


async def test_build_strip_keyboard_cb_tolerates_a_telegram_error() -> None:
    # f8a §4.4: the strip callback owns its own Telegram errors — a failed strip
    # is a WARNING, never an exception (the fate row is the truth).
    import structlog.testing
    from aiogram.exceptions import TelegramBadRequest

    from libs.flows.observer_proposals import build_strip_keyboard_cb

    sender = AsyncMock()
    sender.edit_message_reply_markup.side_effect = TelegramBadRequest(
        method=None,  # type: ignore[arg-type]
        message="message to edit not found",
    )
    strip = build_strip_keyboard_cb(sender, -100)
    with structlog.testing.capture_logs() as logs:
        await strip(610)  # must not raise
    assert any(e["event"] == "observer_superseded_keyboard_strip_failed" for e in logs)


async def test_hook_stamps_decision_presser_on_decision_kinds() -> None:
    # f8a T3: a decision confirm (verdict/repeat_entry/program_switch) stamps
    # the designated duty-doctor presser + DOCTOR_DECISION criterion; the
    # press_rationale rides from the [[FACTS:]] block.
    from libs.flows.brain_dialog import ReplyPosted
    from libs.flows.observer_proposals import build_reply_fate_hook

    repo = AsyncMock(spec=ObserverProposalsRepo)
    repo.pending_of_kind.return_value = None
    repo.insert_raise.return_value = 7
    hook = build_reply_fate_hook(
        proposals=repo,
        state=AsyncMock(),
        surface="doctor_1st",
        contact_id=1,
        topic=(-100, 7),
        model="m",
        trigger_span=None,
        seams=FateHookSeams(decision_presser=DesignatedPresser(500, "doctor", "Duty")),
    )
    await hook(
        ReplyPosted(
            body="ruling",
            is_confirm=True,
            facts_raw='{"kind": "repeat_entry", "press_rationale": "duty rules"}',
            msg_ids=(11,),
        )
    )
    kw = repo.insert_raise.await_args.kwargs
    assert kw["designated_presser"] == DesignatedPresser(500, "doctor", "Duty")
    assert kw["presser_criterion"] is PresserCriterion.DOCTOR_DECISION
    assert kw["presser_rationale"] == "duty rules"


async def test_hook_leaves_clarify_unstamped() -> None:
    # A plain (unsure) raise is a CLARIFY — no designated presser is stamped.
    from libs.flows.brain_dialog import ReplyPosted
    from libs.flows.observer_proposals import build_reply_fate_hook

    repo = AsyncMock(spec=ObserverProposalsRepo)
    repo.pending_of_kind.return_value = None
    repo.insert_raise.return_value = 8
    hook = build_reply_fate_hook(
        proposals=repo,
        state=AsyncMock(),
        surface="doctor_1st",
        contact_id=1,
        topic=(-100, 7),
        model="m",
        trigger_span=None,
        seams=FateHookSeams(decision_presser=DesignatedPresser(500, "doctor", "Duty")),
    )
    await hook(
        ReplyPosted(body="hmm?", is_confirm=False, facts_raw=None, msg_ids=(12,))
    )
    kw = repo.insert_raise.await_args.kwargs
    assert kw["designated_presser"] is None
    assert kw["presser_criterion"] is None


async def test_resolve_pending_row_stash_fallback_and_stale() -> None:
    # Post-work CR gap 4: the shared press-side resolve — a fated stash falls
    # back to the topic's latest pending; nothing pending resolves to None.
    from libs.flows.observer_proposals import resolve_pending_row

    repo = AsyncMock(spec=ObserverProposalsRepo)
    repo.get.return_value = _mock_row(3, fate=ProposalFate.SUPERSEDED)
    repo.latest_pending.return_value = _mock_row(9)
    row = await resolve_pending_row(
        repo, {"pending_proposal_id": 3}, chat_id=-100, thread_id=7
    )
    assert row is not None and row.id == 9

    repo.latest_pending.return_value = None
    assert (
        await resolve_pending_row(
            repo, {"pending_proposal_id": 3}, chat_id=-100, thread_id=7
        )
        is None
    )


# ---- f8b T1: typed per-kind payloads + TriggerSpan ---------------------------


def test_parse_payload_relay_roundtrip() -> None:
    payload = RelayOutPayload(
        recipient="lab", text="t", text_ru="tr", press_class=PressClass.QA
    )
    parsed = parse_payload(
        ObserverProposalKind.RELAY_OUT, payload.model_dump(mode="json")
    )
    assert isinstance(parsed, RelayOutPayload)
    assert parsed.recipient == "lab"


def test_parse_payload_unknown_recipient_is_loud() -> None:
    # An unknown recipient must be a LOUD parse failure — never a silent
    # lab-route (design §4.7).
    bad = {"recipient": "girl", "text": "t", "text_ru": "t", "press_class": "qa"}
    with pytest.raises(ValidationError):
        parse_payload(ObserverProposalKind.RELAY_OUT, bad)


def test_trigger_span_roundtrip_and_empty() -> None:
    span = TriggerSpan(from_message_id=1, to_message_id=9)
    assert TriggerSpan.parse(span.dump()) == span
    assert TriggerSpan.parse({}) is None


# ---- f8b T8: evidence albums + album-aware cleanup --------------------------


@_db_test
async def test_hook_warns_on_confident_decision_without_evidence() -> None:
    # F2-53 §3: the evidence album retired (files ride IN the confirm), but the
    # C11 «cited nothing» WARN stayed inline — a confident decision with no
    # `evidence_file_nos` is still analytics-visible.
    import structlog.testing

    from libs.flows.brain_dialog import ReplyPosted
    from libs.flows.observer_proposals import build_reply_fate_hook

    repo = AsyncMock(spec=ObserverProposalsRepo)
    repo.pending_of_kind.return_value = None
    repo.insert_raise.return_value = 6

    hook = build_reply_fate_hook(
        proposals=repo,
        state=AsyncMock(),
        surface="doctor_1st",
        contact_id=1,
        topic=(-100, 7),
        model="m",
        trigger_span=None,
        seams=FateHookSeams(),
    )
    with structlog.testing.capture_logs() as logs:
        await hook(
            ReplyPosted(
                body="Вердикт: годна.",
                is_confirm=True,
                facts_raw='{"kind": "verdict"}',
                msg_ids=(11,),
            )
        )
    assert any(e["event"] == "observer_confirm_no_evidence" for e in logs)


@_db_test
async def test_write_confirmed_fate_ignores_album_ids_in_compare(
    test_pool: asyncpg.Pool,
) -> None:
    # C8: album_msg_ids differing along the chain must NOT read as an edit.
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    first = await _raise(
        repo, chat, kind=ObserverProposalKind.VERDICT, payload=DecisionPayload(body="v")
    )
    second = await repo.insert_raise(
        contact_id=None,
        surface="doctor_1st",
        chat_id=chat,
        thread_id=7,
        kind=ObserverProposalKind.VERDICT,
        confidence=ProposalConfidence.CONFIDENT,
        summary="v",
        payload=DecisionPayload(body="v"),  # SAME body, album ids will differ
        trigger_span=None,
        model="sonnet-5",
    )
    await repo.mark_superseded(first, second)
    # F2-53 §3: `record_album_msg_ids` retired, but OLD rows still carry the key —
    # inject it directly to prove the C8 compare (`_without_album_ids`) still
    # ignores it on a legacy row.
    await test_pool.execute(
        "UPDATE call_bot.observer_proposals"
        " SET payload = payload || jsonb_build_object('album_msg_ids', $2::jsonb)"
        " WHERE id = $1",
        second,
        [55, 56],
    )
    row = await repo.get(second)
    assert row is not None
    edited = await write_confirmed_fate(repo, row, presser_id=1)
    assert edited is False  # album-id-only difference is NOT an edit
    after = await repo.get(second)
    assert after is not None and after.fate is ProposalFate.CONFIRMED


# ---- f8b T10: narrow repo Protocol slices ----------------------------------


def _protocol_members(proto: Any) -> list[str]:
    return [m for m in dir(proto) if not m.startswith("_")]


def test_repo_satisfies_every_slice() -> None:
    from libs.flows.observer_proposals import (
        ProposalPressSide,
        ProposalRaiseSide,
        ProposalStateReader,
        ProposalSweepSide,
    )

    for proto in (
        ProposalRaiseSide,
        ProposalPressSide,
        ProposalStateReader,
        ProposalSweepSide,
    ):
        missing = [
            m for m in _protocol_members(proto) if not hasattr(ObserverProposalsRepo, m)
        ]
        assert not missing, (proto, missing)


async def test_container_resolves_each_slice_to_the_same_repo() -> None:
    import asyncpg
    from dishka import Provider, Scope, make_async_container, provide

    from libs.flows.observer_proposals import (
        ProposalPressSide,
        ProposalRaiseSide,
        ProposalStateReader,
        ProposalSweepSide,
    )
    from libs.providers.observer_proposals import ObserverProposalsProvider

    class _Pool(Provider):
        @provide(scope=Scope.APP)
        def pool(self) -> asyncpg.Pool:
            return AsyncMock(spec=asyncpg.Pool)

    container = make_async_container(_Pool(), ObserverProposalsProvider())
    try:
        raise_side = await container.get(ProposalRaiseSide)
        press_side = await container.get(ProposalPressSide)
        state_side = await container.get(ProposalStateReader)
        sweep_side = await container.get(ProposalSweepSide)
        repo = await container.get(ObserverProposalsRepo)
        assert raise_side is press_side is state_side is sweep_side is repo
    finally:
        await container.close()


def test_parse_payload_accepts_doctor_recipient() -> None:
    # f8c row 29 (P3 inverse): recipient="doctor" is now a valid RELAY_OUT payload
    # (a lab answering a doctor's question); it was a ValidationError before.
    payload = parse_payload(
        ObserverProposalKind.RELAY_OUT,
        {"recipient": "doctor", "text": "hi", "text_ru": "привет", "press_class": "qa"},
    )
    assert isinstance(payload, RelayOutPayload)
    assert payload.recipient == "doctor"


async def test_fate_hook_builds_relay_out_payload_with_stash() -> None:
    # f8c row 29 (P2 inverse): a lab RELAY_OUT confirm builds a RelayOutPayload
    # carrying the glance files from the topic FSM stash (via the pending_files seam).
    from libs.flows.brain_dialog import ReplyPosted
    from libs.flows.observer_proposals import build_reply_fate_hook

    repo = AsyncMock(spec=ObserverProposalsRepo)
    repo.pending_of_kind.return_value = None
    repo.insert_raise.return_value = 9

    async def _stash() -> list[PendingGlanceFile]:
        return [
            PendingGlanceFile(
                file_id="G1", file_kind="document", category="receipt", marker="[f]"
            )
        ]

    hook = build_reply_fate_hook(
        proposals=repo,
        state=AsyncMock(),
        surface="lab",
        contact_id=None,
        topic=(-100, None),
        model="m",
        trigger_span=None,
        seams=FateHookSeams(pending_files=_stash),
    )
    await hook(
        ReplyPosted(
            body="Готово, передал врачу",
            is_confirm=True,
            facts_raw=(
                '{"kind": "relay_out", "recipient": "doctor", "text_ru": "готово"}'
            ),
            msg_ids=(11,),
        )
    )
    payload = repo.insert_raise.await_args.kwargs["payload"]
    assert isinstance(payload, RelayOutPayload)
    assert payload.recipient == "doctor"
    assert payload.text_ru == "готово"
    assert payload.file_ids == ["G1"] and payload.file_kinds == ["document"]
    assert payload.press_class is PressClass.QA


async def test_fate_hook_relay_out_unknown_recipient_writes_no_row() -> None:
    # f8c row 29: an unknown/absent recipient is a LOUD ValidationError caught by
    # the blanket guard — no row is inserted (the press gate refuses stale later).
    import structlog.testing

    from libs.flows.brain_dialog import ReplyPosted
    from libs.flows.observer_proposals import build_reply_fate_hook

    repo = AsyncMock(spec=ObserverProposalsRepo)
    repo.pending_of_kind.return_value = None
    hook = build_reply_fate_hook(
        proposals=repo,
        state=AsyncMock(),
        surface="lab",
        contact_id=None,
        topic=(-100, None),
        model="m",
        trigger_span=None,
    )
    with structlog.testing.capture_logs() as logs:
        await hook(
            ReplyPosted(
                body="x",
                is_confirm=True,
                facts_raw='{"kind": "relay_out", "text_ru": "x"}',  # no recipient
                msg_ids=(11,),
            )
        )
    repo.insert_raise.assert_not_called()
    assert any(e["event"] == "observer_fate_write_failed" for e in logs)


def _posted(facts: str | None) -> ReplyPosted:
    return ReplyPosted(body="x", is_confirm=True, facts_raw=facts, msg_ids=(1,))


def test_a_retired_donor_answer_kind_files_as_clarify_unsure() -> None:
    # fix-6 T5b (owner 2026-07-28): the kind LEFT the engine vocabulary, so a
    # stray `donor_answer` FACTS is now just an unknown kind — and the unknown
    # default is the safe one: CLARIFY/unsure, never a confident VERDICT.
    kind, conf = _classify_reply(_posted('{"kind": "donor_answer", "answer": "no"}'))
    assert kind is ObserverProposalKind.CLARIFY
    assert conf is ProposalConfidence.UNSURE


def test_unknown_kind_defaults_to_clarify_unsure() -> None:
    # F2-06 item 3: the next forgotten kind must never file a confident VERDICT
    # (RED probe 2026-07-24: returned (VERDICT, CONFIDENT)).
    kind, conf = _classify_reply(_posted('{"kind": "made_up_tomorrow"}'))
    assert kind is ObserverProposalKind.CLARIFY
    assert conf is ProposalConfidence.UNSURE


def test_no_retired_kind_lingers_in_the_decision_hook_set() -> None:
    # fix-6 T5b: the hook set follows the vocabulary — nothing named
    # `donor_answer` survives anywhere in it.
    assert "donor_answer" not in {k.value for k in _DECISION_HOOK_KINDS}


@_db_test
async def test_latest_confirmed_relay_at_returns_the_newest_fate_instant(
    test_pool: asyncpg.Pool,
) -> None:
    """lab-one §4.1: the other half of the unanswered-exchange predicate — the
    lab's last confirmed relay OUT. A manager message newer than this instant
    means the exchange is still open and the topic must not be swept."""
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    older = await _raise(repo, chat)
    await repo.record_relay_sent(older, {"recipient": "manager", "sent_msg_ids": [1]})
    await repo.set_fate(older, ProposalFate.CONFIRMED, actor_id=9, actor_role="lab")
    newer = await _raise(repo, chat)
    await repo.record_relay_sent(newer, {"recipient": "manager", "sent_msg_ids": [2]})
    await repo.set_fate(
        newer, ProposalFate.EDITED_CONFIRMED, actor_id=9, actor_role="lab"
    )
    at = await repo.latest_confirmed_relay_at(chat, 7)
    row = await repo.get(newer)
    assert row is not None
    assert at == row.fate_at


@_db_test
async def test_latest_confirmed_relay_at_ignores_pending_and_cancelled(
    test_pool: asyncpg.Pool,
) -> None:
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    pending = await _raise(repo, chat)
    await repo.record_relay_sent(pending, {"recipient": "manager"})
    cancelled = await _raise(repo, chat)
    await repo.record_relay_sent(cancelled, {"recipient": "manager"})
    await repo.set_fate(cancelled, ProposalFate.CANCELLED, actor_id=9, actor_role="lab")
    assert await repo.latest_confirmed_relay_at(chat, 7) is None


@_db_test
async def test_latest_confirmed_relay_at_ignores_a_confirmed_row_never_sent(
    test_pool: asyncpg.Pool,
) -> None:
    """`relay IS NULL` = the proposal was confirmed but never delivered — it
    never opened an exchange, so it cannot close one (the
    `recent_confirmed_relays` precedent)."""
    repo = _repo(test_pool)
    chat = next(_chat_ids)
    pid = await _raise(repo, chat)
    await repo.set_fate(pid, ProposalFate.CONFIRMED, actor_id=9, actor_role="lab")
    assert await repo.latest_confirmed_relay_at(chat, 7) is None


# ---- lab-dob-cross-check: the sibling-belt discriminator -------------------


def test_pending_glance_file_round_trips_its_sibling_names() -> None:
    """NON-EMPTY `sibling_names` is what marks the mix-up belt's OWN stash entry
    — all four escalation reasons stash, and DISPUTED_MATCH also fires for a
    two-slot analysis name, so no marker-string parsing could tell them apart."""
    entry = PendingGlanceFile(
        file_id="G1",
        file_kind="document",
        category="analysis_form",
        marker="[file f42] analysis_form",
        sibling_names=("Enderbayeva Muslima",),
    )

    assert PendingGlanceFile.parse(entry.dump()) == entry


def test_a_legacy_four_key_stash_entry_parses_with_no_sibling_names() -> None:
    legacy = {
        "file_id": "G1",
        "file_kind": "document",
        "category": "receipt",
        "marker": "[f]",
    }

    parsed = PendingGlanceFile.parse(legacy)

    assert parsed is not None
    assert parsed.sibling_names == ()


@pytest.mark.parametrize(
    "value", ["Enderbayeva", 7, None, ["Enderbayeva", 7], [None], {"a": "b"}]
)
def test_a_malformed_sibling_names_value_parses_as_empty(value: object) -> None:
    """Defensive on the FIFTH key only: the four str keys stay strict (a
    malformed entry there still reads as None and never blocks a raise), but a
    junk `sibling_names` must degrade to «not a belt entry», never crash the
    stash read."""
    raw = {
        "file_id": "G1",
        "file_kind": "document",
        "category": "receipt",
        "marker": "[f]",
        "sibling_names": value,
    }

    parsed = PendingGlanceFile.parse(raw)

    assert parsed is not None
    assert parsed.sibling_names == ()


# ---- lab-dob-cross-check: the mixup_answer seam ---------------------------


_MIXUP_LINE = '{"kind": "mixup_answer", "file": "f42", "mixed_up": false}'


def _mixup_hook(
    repo: object, seams: FateHookSeams
) -> Callable[[ReplyPosted], Awaitable[None]]:
    return build_reply_fate_hook(
        proposals=repo,  # type: ignore[arg-type]
        state=AsyncMock(),
        surface="lab",
        contact_id=None,
        topic=(-100, None),
        model="m",
        trigger_span=None,
        seams=seams,
    )


def _answer(facts_raw: str) -> ReplyPosted:
    # NOT a confirm: the worker answers in their own words, no button, no
    # confirm screen (owner 2026-08-05). `_classify_reply` short-circuits such a
    # reply to CLARIFY/UNSURE, which is exactly the row a lab question deserves.
    return ReplyPosted(
        body="Yo'q, almashtirmadim",
        is_confirm=False,
        facts_raw=facts_raw,
        msg_ids=(501,),
    )


@_db_test
async def test_the_hook_dispatches_a_mixup_answer_to_its_seam(
    test_pool: asyncpg.Pool,
) -> None:
    seen: list[dict[str, Any]] = []

    async def _mixup(facts: dict[str, Any]) -> None:
        seen.append(facts)

    hook = _mixup_hook(_repo(test_pool), FateHookSeams(mixup_answer=_mixup))
    await hook(_answer(_MIXUP_LINE))

    assert seen == [{"kind": "mixup_answer", "file": "f42", "mixed_up": False}]


async def test_the_mixup_answer_still_dispatches_when_the_fate_write_fails() -> None:
    """The dispatch runs BEFORE the fate-row analytics on purpose — the
    human's answer must be acted on even when the insert later fails. That
    ordering was a comment's promise with no test (Post-work reviewer
    finding: moving the dispatch to the end of the try block stayed green),
    so a readability refactor could ship the regression silently."""
    seen: list[dict[str, Any]] = []

    async def _mixup(facts: dict[str, Any]) -> None:
        seen.append(facts)

    repo = AsyncMock()
    repo.pending_of_kind.side_effect = RuntimeError("db down")
    repo.insert_raise.side_effect = RuntimeError("db down")

    hook = _mixup_hook(repo, FateHookSeams(mixup_answer=_mixup))
    await hook(_answer(_MIXUP_LINE))

    assert seen == [{"kind": "mixup_answer", "file": "f42", "mixed_up": False}]


@_db_test
async def test_the_hook_ignores_a_facts_line_of_another_kind(
    test_pool: asyncpg.Pool,
) -> None:
    seen: list[dict[str, Any]] = []

    async def _mixup(facts: dict[str, Any]) -> None:
        seen.append(facts)

    hook = _mixup_hook(_repo(test_pool), FateHookSeams(mixup_answer=_mixup))
    await hook(_answer('{"kind": "relay_out", "recipient": "doctor"}'))

    assert seen == []


@_db_test
async def test_the_hook_still_writes_its_fate_row_when_a_mixup_answer_is_present(
    test_pool: asyncpg.Pool,
) -> None:
    async def _mixup(_facts: dict[str, Any]) -> None:
        return None

    repo = _repo(test_pool)
    chat = next(_chat_ids)
    hook = build_reply_fate_hook(
        proposals=repo,
        state=AsyncMock(),
        surface="lab",
        contact_id=None,
        topic=(chat, None),
        model="m",
        trigger_span=None,
        seams=FateHookSeams(mixup_answer=_mixup),
    )

    await hook(_answer(_MIXUP_LINE))

    assert await repo.pending_of_kind(chat, None, ObserverProposalKind.CLARIFY)


@_db_test
async def test_the_doctor_surface_is_unaffected(test_pool: asyncpg.Pool) -> None:
    """`mixup_answer` defaults to None, so a surface that never wires it is
    byte-identical to today even when a mixup line somehow arrives."""
    hook = _mixup_hook(_repo(test_pool), FateHookSeams())

    await hook(_answer(_MIXUP_LINE))  # no crash, row still written
