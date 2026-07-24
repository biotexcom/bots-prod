"""The doctor batch runner (ф5а §4.5) — the conductor's per-topic turn producer.

The conductor hands one topic's buffered lines here. A burst of N lines from any
number of writers becomes ONE brain turn on the full picture: each line is
`#id`-tagged and speaker-attributed, the first turn wraps them into the whole
PLACE / HISTORY / STATE picture, and a REBUILD outcome (newer lines landed while
the turn ran) re-runs on the grown batch. The doctor holds context across turns
via the Task-4 Redis session store. f7: this runner is also the observer's
write path — it builds the `on_reply_posted` fate hook (every posted raise
persists an `observer_proposals` row) and prepends the observer STATE lines
(pending / open questions / recent relays) on the first turn.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Mapping
from typing import Any
from uuid import uuid4

import structlog
from aiogram import Bot
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import BaseStorage, StorageKey
from dishka import AsyncContainer

from apps.doctor.features.board.render import force_ru
from apps.doctor.providers.operator import DoctorOperatorProcessManager
from apps.doctor.services.dialog_service import DoctorDialogService, TopicCase
from apps.doctor.services.speakers import Speaker
from libs.flows.brain_dialog import (
    BrainDialogSG,
    BrainTurnDeps,
    DialogTarget,
    ObserverSeam,
    run_topic_turn,
)
from libs.flows.group_confirm import run_turn_with_confirm_lift
from libs.flows.observer_proposals import (
    FateHookSeams,
    ProposalRaiseSide,
    TriggerSpan,
    build_reply_fate_hook,
    build_strip_keyboard_cb,
)
from libs.flows.observer_protocols import ProposalStateReader
from libs.flows.topic_turns import (
    BatchInfo,
    TopicBatchRunner,
    TopicKey,
    TopicLine,
    TopicTurnQueue,
    TurnOutcome,
)
from libs.llm.capture.model import DialogMeta
from libs.llm.engine.claude_process_manager import MODEL_SONNET
from libs.llm.mcp.registry import MessageId, TelegramUserId, ToolContext
from libs.models.enums import Surface
from libs.telegram.group_sender import GroupSender
from libs.telegram.media_albums import FilePair

logger = structlog.get_logger(__name__)


async def resolve_evidence_pairs(
    dialog: DoctorDialogService, topic: TopicCase, facts_raw: object
) -> list[FilePair]:
    """The confirm's `evidence_file_nos` → (file_id, kind) pairs (f8b §4.9,
    moved here at fix-2 F2-53 so the engine confirm resolves its OWN files).
    A missing / malformed facts stash yields no files — the confirm still posts."""
    if not isinstance(facts_raw, str) or not facts_raw:
        return []
    try:
        facts = json.loads(facts_raw)
    except (ValueError, TypeError):
        # An unparsable stash is an upstream brain/stash bug — leave a trace
        # (post-work reviewer finding: otherwise "no evidence cited" and
        # "citation corrupted" are indistinguishable after the fact).
        logger.warning("confirm_facts_unparsable", case_id=topic.case.id)
        return []
    if not isinstance(facts, dict):
        logger.warning("confirm_facts_unparsable", case_id=topic.case.id)
        return []
    nos = [n for n in facts.get("evidence_file_nos", []) if isinstance(n, int)]
    if not nos:
        return []
    return await dialog.evidence_pairs(topic, nos)


def _confirm_files_cb(
    dialog: DoctorDialogService, topic: TopicCase
) -> Callable[[str | None], Awaitable[list[FilePair]]]:
    """F2-53: the confirm's subject files — FACTS evidence_file_nos resolved
    through the case snapshot (the album now rides IN the confirm, F2-53 §3)."""

    async def _resolve(facts_raw: str | None) -> list[FilePair]:
        return await resolve_evidence_pairs(dialog, topic, facts_raw)

    return _resolve


def _deps(  # noqa: PLR0913 — one seam bundle per engine turn (f7 +2 observer args)
    topic: TopicCase,
    *,
    bot: Bot,
    manager: DoctorOperatorProcessManager,
    state: FSMContext,
    thread_id: int,
    flow_run_id: str,
    initiator_id: int,
    group_sender: GroupSender | None = None,
    expected: str = "",
    observer_seam: ObserverSeam | None = None,
) -> BrainTurnDeps:
    """The engine seams for one doctor turn (RU output, dialog keyed by case).
    The batch runner wires the ObserverSeam (fate hook + strip callback, f8b
    T2); the ✅ confirm path keeps the default (its replies are the commit
    chain's)."""
    case = topic.case
    context: dict[str, Any] = {"case_id": case.id}
    if expected:
        context["expected"] = expected  # ф6 T14: ОЖИДАЕТСЯ into brain_dialogs
    return BrainTurnDeps(
        bot=bot,
        manager=manager,
        state=state,
        target=DialogTarget(chat_id=topic.cfg.tg_group_id, thread_id=thread_id),
        dialog_key=case.id,
        output_language="ru",
        capture_meta=DialogMeta(
            surface=Surface.DOCTOR_OPERATOR,
            party="doctor",
            flow_run_id=flow_run_id,
            initiator_id=initiator_id,
            dialog_key=case.id,
            contact_id=case.contact_id,
            context=context,
        ),
        observer_seam=observer_seam,
        group_sender=group_sender,
    )


def _tool_context(
    *,
    bot: Bot,
    container: AsyncContainer,
    telegram_id: int,
    contact_id: int,
    case_id: int,
    confirmed: bool,
    speakers: Mapping[MessageId, TelegramUserId] | None = None,
    proposal_id: int | None = None,
) -> ToolContext:
    """`case_id` + `contact_id` + `speakers` + `proposal_id` are CODE-supplied
    here and nowhere else (F-Z8a / B1); `confirmed` unlocks `record_response`
    ONLY on the ✅ turn."""
    return ToolContext(
        telegram_id=telegram_id,
        role=None,  # a doctor has no managers row
        bot=bot,
        container=container.parent_container or container,
        surface=Surface.DOCTOR_OPERATOR,
        contact_id=contact_id,
        case_id=case_id,
        confirmed=confirmed,
        speakers=speakers,
        proposal_id=proposal_id,
    )


async def _enter_dialog(
    state: FSMContext, topic: TopicCase, *, initiator_id: int
) -> dict[str, Any]:
    """Seed the FSM on the first line of a dialog and log its start. `initiator_id`
    (the FIRST writer) fixes the capture identity for the whole topic-shared
    dialog; `speaker_map` accumulates message_id → author (the B1 cited-author
    check resolves the authorizing line through it)."""
    data = await state.get_data()
    if await state.get_state() is not None:
        return data
    flow_run_id = str(uuid4())
    await state.set_state(BrainDialogSG.in_dialog)
    data = {
        "case_id": topic.case.id,
        "contact_id": topic.case.contact_id,
        "first_turn_done": False,
        "flow_run_id": flow_run_id,
        "dialog_msg_ids": [],
        "initiator_id": initiator_id,
        "speaker_map": {},
    }
    await state.set_data(data)
    logger.info(
        "doctor_dialog_started",
        case_id=topic.case.id,
        contact_id=topic.case.contact_id,
        flow_run_id=flow_run_id,
    )
    return data


def _speakers_of(speaker_map: dict[str, Any]) -> dict[MessageId, TelegramUserId]:
    """FSM stores message_id keys as strings (JSON); the B1 citation check reads
    them as branded ints (`ToolContext.speakers`)."""
    return {
        MessageId(int(mid)): TelegramUserId(int(uid))
        for mid, uid in speaker_map.items()
    }


def build_doctor_batch_runner(container: AsyncContainer) -> TopicBatchRunner:
    """Register-per-surface runner: the conductor calls this with one topic's
    buffered lines → ONE batched brain turn."""

    async def run(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        async with container() as request:
            dialog = await request.get(DoctorDialogService)
            manager = await request.get(DoctorOperatorProcessManager)
            bot = await request.get(Bot)
            storage = await request.get(BaseStorage)
            queue = await request.get(TopicTurnQueue)
            topic = await dialog.case_for_topic(
                chat_id=key.chat_id, thread_id=key.thread_id
            )
            if topic is None:
                # error, not warning: DROPPED deletes a human's lines —
                # error-handling.md §3 requires the error-topic page.
                logger.error(
                    "topic_batch_dropped_no_case",
                    chat_id=key.chat_id,
                    thread_id=key.thread_id,
                    lines=[ln.text for ln in lines],
                )
                return TurnOutcome.DROPPED
            force_ru()
            state = FSMContext(
                storage=storage,
                key=StorageKey(
                    bot_id=bot.id,
                    chat_id=key.chat_id,
                    user_id=key.chat_id,
                    thread_id=key.thread_id,
                ),
            )
            data = await _enter_dialog(state, topic, initiator_id=lines[0].from_id)
            entries: list[tuple[Speaker, TopicLine]] = []
            for line in lines:
                speaker = await dialog.resolve_speaker_for(topic, line.from_id)
                if speaker is None:  # defence in depth — the guard already blocks
                    # error: this line is about to be committed away unanswered.
                    logger.error(
                        "doctor_dialog_speaker_unknown",
                        case_id=topic.case.id,
                        manager_id=line.from_id,
                    )
                    continue
                entries.append((speaker, line))
            if not entries:
                return TurnOutcome.DROPPED
            is_first = not data.get("first_turn_done")
            prompt = await dialog.compose_batch(
                topic,
                entries,
                first_turn=is_first,
                rebuild=info.rebuild_streak > 0,
                thread_id=key.thread_id,
            )
            # ф6 T14: compose ОЖИДАЕТСЯ once (first turn), then ride the FSM copy
            # so every captured turn of the dialog carries the same line.
            expected = (
                await dialog.expected_line_for(topic)
                if is_first
                else str(data.get("expected_line", ""))
            )
            speaker_map = dict(data.get("speaker_map", {}))
            speaker_map.update(
                {str(line.message_id): line.from_id for _, line in entries}
            )
            speaker_map = dict(list(speaker_map.items())[-500:])  # cap: newest 500
            # f8a T6 (clarify #5, design §4.3): dialog_msg_ids tracks BOT messages
            # ONLY (appended via append_dialog_msgs during the turn) so ✅/◀
            # cleanup never deletes what humans typed. The human ids stay in
            # speaker_map — the B1 citation check still resolves them.
            await state.update_data(
                first_turn_done=True,
                speaker_map=speaker_map,
                expected_line=expected,
            )
            flow_run_id = str(data["flow_run_id"])
            log_extra: dict[str, Any] = {
                "flow_run_id": flow_run_id,
                "case_id": topic.case.id,
                "contact_id": topic.case.contact_id,
            }
            logger.info(
                "doctor_dialog_turn", input=prompt, batch=len(entries), **log_extra
            )
            proposals = await request.get(ProposalRaiseSide)
            sender = await request.get(GroupSender)
            # f8a: the case duty doctor is the finger every decision confirm
            # waits for — stamped on the raise so the press gate reads it.
            decision_presser = await dialog.designated_presser_for(topic)
            # f8b T2: ONE strip callback feeds both the fate hook's seams and
            # the engine's observer seam.
            strip_cb = build_strip_keyboard_cb(sender, key.chat_id)
            fate_hook = build_reply_fate_hook(
                proposals=proposals,
                state=state,
                surface=dialog.observer_surface(topic),
                contact_id=topic.case.contact_id,
                topic=(key.chat_id, key.thread_id),
                model=MODEL_SONNET,
                trigger_span=TriggerSpan(
                    from_message_id=entries[0][1].message_id,
                    to_message_id=entries[-1][1].message_id,
                ),
                seams=FateHookSeams(
                    decision_presser=decision_presser,
                    strip_keyboard=strip_cb,
                ),
            )
            deps = _deps(
                topic,
                bot=bot,
                manager=manager,
                state=state,
                thread_id=key.thread_id or 0,
                flow_run_id=flow_run_id,
                initiator_id=int(data["initiator_id"]),
                group_sender=sender,
                expected=expected,
                observer_seam=ObserverSeam(
                    on_reply_posted=fate_hook,
                    # F2-53 §3: the engine confirm posts its OWN evidence files.
                    confirm_files=_confirm_files_cb(dialog, topic),
                    # F2-12: the doctor's known-id set is the speaker map.
                    reply_targets=frozenset(int(mid) for mid in speaker_map),
                ),
            )
            pending = (
                None
                if info.force_post
                else (lambda: queue.has_newer_than(key, len(lines)))
            )
            state_reader = await request.get(ProposalStateReader)
            outcome = await run_turn_with_confirm_lift(
                state_reader,
                sender,
                key.chat_id,
                key.thread_id,
                log_extra=log_extra,
                run=lambda: run_topic_turn(
                    deps,
                    prompt=prompt,
                    tool_context=_tool_context(
                        bot=bot,
                        container=request,
                        telegram_id=entries[-1][1].from_id,
                        contact_id=topic.case.contact_id,
                        case_id=topic.case.id,
                        confirmed=False,
                        speakers=_speakers_of(speaker_map),
                    ),
                    log_extra=log_extra,
                    pending_input=pending,
                    failure_streak=info.failure_streak,
                ),
            )
            await dialog.touch(topic.case.id)
            return outcome

    return run
