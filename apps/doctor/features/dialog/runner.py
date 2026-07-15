"""The doctor batch runner (ф5а §4.5) — the conductor's per-topic turn producer.

T6 bridge: this runs the buffered lines ONE-BY-ONE through the OLD per-line
`compose_turn` shape, awaiting `run_topic_turn` per line (so the conductor's
per-topic lock actually serializes the turns). Task 7 replaces the per-line loop
with a single batched prompt (`compose_batch`) + REBUILD handling.
"""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import structlog
from aiogram import Bot
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import BaseStorage, StorageKey
from dishka import AsyncContainer

from apps.doctor.features.board.render import force_ru
from apps.doctor.providers.operator import DoctorOperatorProcessManager
from apps.doctor.services.dialog_service import (
    DoctorDialogService,
    DoctorTurn,
    TopicCase,
)
from libs.flows.brain_dialog import (
    BrainDialogSG,
    BrainTurnDeps,
    DialogTarget,
    run_topic_turn,
)
from libs.flows.topic_turns import (
    BatchInfo,
    TopicBatchRunner,
    TopicKey,
    TopicLine,
    TurnOutcome,
)
from libs.llm.capture.model import DialogMeta
from libs.llm.mcp.registry import ToolContext
from libs.models.enums import Surface

logger = structlog.get_logger(__name__)


def _deps(
    topic: TopicCase,
    *,
    bot: Bot,
    manager: DoctorOperatorProcessManager,
    state: FSMContext,
    thread_id: int,
    flow_run_id: str,
    initiator_id: int,
) -> BrainTurnDeps:
    """The engine seams for one doctor turn (RU output, dialog keyed by case)."""
    case = topic.case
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
            context={"case_id": case.id},
        ),
    )


def _tool_context(
    *,
    bot: Bot,
    container: AsyncContainer,
    telegram_id: int,
    contact_id: int,
    case_id: int,
    confirmed: bool,
) -> ToolContext:
    """`case_id` + `contact_id` are CODE-supplied here and nowhere else (F-Z8a);
    `confirmed` unlocks `record_response` ONLY on the ✅ turn."""
    return ToolContext(
        telegram_id=telegram_id,
        role=None,  # a doctor has no managers row
        bot=bot,
        container=container.parent_container or container,
        surface=Surface.DOCTOR_OPERATOR,
        contact_id=contact_id,
        case_id=case_id,
        confirmed=confirmed,
    )


async def _enter_dialog(state: FSMContext, turn: DoctorTurn) -> dict[str, Any]:
    """Seed the FSM on the first line of a dialog and log its start."""
    data = await state.get_data()
    if await state.get_state() is not None:
        return data
    flow_run_id = str(uuid4())
    await state.set_state(BrainDialogSG.in_dialog)
    data = {
        "case_id": turn.case.id,
        "contact_id": turn.case.contact_id,
        "first_turn_done": False,
        "flow_run_id": flow_run_id,
        "dialog_msg_ids": [],
    }
    await state.set_data(data)
    logger.info(
        "doctor_dialog_started",
        case_id=turn.case.id,
        contact_id=turn.case.contact_id,
        flow_run_id=flow_run_id,
    )
    return data


def build_doctor_batch_runner(container: AsyncContainer) -> TopicBatchRunner:
    """Register-per-surface runner: the conductor calls this with one topic's
    buffered lines. T6 bridge — per-line, awaited (Task 7 batches the prompt)."""

    async def run(
        key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo
    ) -> TurnOutcome:
        async with container() as request:
            dialog = await request.get(DoctorDialogService)
            manager = await request.get(DoctorOperatorProcessManager)
            bot = await request.get(Bot)
            storage = await request.get(BaseStorage)
            topic = await dialog.case_for_topic(
                chat_id=key.chat_id, thread_id=key.thread_id
            )
            if topic is None:
                logger.warning(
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
            outcome = TurnOutcome.POSTED
            for line in lines:
                outcome = await _run_line_turn(
                    line,
                    key,
                    state=state,
                    request=request,
                    dialog=dialog,
                    manager=manager,
                    bot=bot,
                    topic=topic,
                )
            return outcome

    return run


async def _run_line_turn(
    line: TopicLine,
    key: TopicKey,
    *,
    state: FSMContext,
    request: AsyncContainer,
    dialog: DoctorDialogService,
    manager: DoctorOperatorProcessManager,
    bot: Bot,
    topic: TopicCase,
) -> TurnOutcome:
    """One buffered line → one brain turn (the first one carries the whole picture)."""
    data = await state.get_data()
    turn = await dialog.compose_turn(
        topic=topic,
        telegram_id=line.from_id,
        text=line.text,
        reply_quote=line.reply_quote,
        first_turn=not data.get("first_turn_done"),
    )
    if turn is None:
        return TurnOutcome.DROPPED
    data = await _enter_dialog(state, turn)
    flow_run_id = str(data.get("flow_run_id", ""))
    log_extra: dict[str, Any] = {
        "flow_run_id": flow_run_id,
        "case_id": turn.case.id,
        "contact_id": turn.case.contact_id,
    }
    await state.update_data(
        dialog_msg_ids=[*data.get("dialog_msg_ids", []), line.message_id],
        first_turn_done=True,
    )
    logger.info("doctor_dialog_turn", input=turn.input_line, **log_extra)
    await dialog.touch(turn.case.id)
    return await run_topic_turn(
        _deps(
            topic,
            bot=bot,
            manager=manager,
            state=state,
            thread_id=key.thread_id or 0,
            flow_run_id=flow_run_id,
            initiator_id=line.from_id,
        ),
        prompt=turn.prompt,
        tool_context=_tool_context(
            bot=bot,
            container=request,
            telegram_id=line.from_id,
            contact_id=turn.case.contact_id,
            case_id=turn.case.id,
            confirmed=False,
        ),
        log_extra=log_extra,
        pending_input=None,
    )
