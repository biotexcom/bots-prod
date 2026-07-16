"""Doctor board callback handlers — thin: parse `DoctorCardCb` → service → render.

`📂 Топик` (re)creates the personal topic and repaints the board keyboard; the
📋 toggle shows/hides the collected checklist on the board card. In ф4 there are
no arrival buttons (documents travel, not the girl). `CallbackAnswerMiddleware`
(pre=True) already answers every callback except the dynamic-text on_topic.
"""

from __future__ import annotations

from dataclasses import dataclass

import structlog
from aiogram import F, Router, flags
from aiogram.exceptions import TelegramRetryAfter
from aiogram.types import CallbackQuery, Message
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from apps.doctor.config import DoctorRegistry
from apps.doctor.features.board.callbacks import (
    DoctorCardAction,
    DoctorCardCb,
    DoctorVerdictAction,
    DoctorVerdictCb,
)
from apps.doctor.features.board.card_ops import edit_card_caption, edit_card_keyboard
from apps.doctor.features.board.render import ensure_verdict_keyboard, force_ru
from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import ChosenKind, DoctorCaseEventType
from apps.doctor.models.snapshot import CaseRound, DoctorCaseSnapshot, latest_round
from apps.doctor.repositories.case_repo import DoctorCaseRepository
from apps.doctor.repositories.registry_repo import DoctorRegistryRepository
from apps.doctor.services.board_service import DoctorBoardService
from apps.doctor.services.verdict_rights import resolve_verdict_actor
from libs.telegram.group_sender import GroupSender
from libs.templates.topic_group import TopicGroupTemplates

logger = structlog.get_logger(__name__)


def create_board_router() -> Router:
    """Build the doctor board router (name='doctor_board')."""
    router = Router(name="doctor_board")

    @router.callback_query(DoctorCardCb.filter(F.act == DoctorCardAction.TOPIC))
    @flags.callback_answer(pre=False)
    @inject
    async def on_topic(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        board: FromDishka[DoctorBoardService],
    ) -> None:
        await _open_topic(callback, callback_answer, board)

    @router.callback_query(
        DoctorCardCb.filter(
            F.act.in_({DoctorCardAction.LIST_SHOW, DoctorCardAction.LIST_HIDE})
        )
    )
    @inject
    async def on_list_toggle(
        callback: CallbackQuery,
        board: FromDishka[DoctorBoardService],
        sender: FromDishka[GroupSender],
    ) -> None:
        await _toggle_list(callback, board, sender)

    # ── ф5: the verdict-kind machine (§4.7). A tap IS pronouncing a verdict, so
    # every one of these re-checks the rights in CODE and re-checks whether the
    # round is already committed — never trusting the keyboard a client shows.

    @router.callback_query(DoctorVerdictCb.filter(F.act == DoctorVerdictAction.CHOOSE))
    @flags.callback_answer(pre=False)
    @inject
    async def on_verdict_choose(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        case_repo: FromDishka[DoctorCaseRepository],
        registry: FromDishka[DoctorRegistry],
        registry_repo: FromDishka[DoctorRegistryRepository],
        sender: FromDishka[GroupSender],
    ) -> None:
        ctx = await _verdict_ctx(callback, case_repo, registry, registry_repo)
        if ctx is None:
            callback_answer.text = TopicGroupTemplates.no_access()
            return
        await _paint_choice(callback, ctx, sender)

    @router.callback_query(DoctorVerdictCb.filter(F.act == DoctorVerdictAction.BACK))
    @flags.callback_answer(pre=False)
    @inject
    async def on_verdict_back(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        case_repo: FromDishka[DoctorCaseRepository],
        registry: FromDishka[DoctorRegistry],
        registry_repo: FromDishka[DoctorRegistryRepository],
        sender: FromDishka[GroupSender],
    ) -> None:
        ctx = await _verdict_ctx(callback, case_repo, registry, registry_repo)
        if ctx is None:
            callback_answer.text = TopicGroupTemplates.no_access()
            return
        # Pure re-derivation — state 1, 3 or 4, whatever the round now says.
        await _repaint(
            sender,
            callback,
            case_id=ctx.case.id,
            rnd=ctx.latest,
            committed=ctx.committed,
        )

    @router.callback_query(DoctorVerdictCb.filter(F.act == DoctorVerdictAction.CONFIRM))
    @flags.callback_answer(pre=False)
    @inject
    async def on_verdict_confirm(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        case_repo: FromDishka[DoctorCaseRepository],
        registry: FromDishka[DoctorRegistry],
        registry_repo: FromDishka[DoctorRegistryRepository],
        sender: FromDishka[GroupSender],
    ) -> None:
        ctx = await _verdict_ctx(callback, case_repo, registry, registry_repo)
        if ctx is None:
            callback_answer.text = TopicGroupTemplates.no_access()
            return
        await _persist_kind(callback, ctx, case_repo, sender)

    return router


async def _open_topic(
    callback: CallbackQuery,
    callback_answer: CallbackAnswer,
    board: DoctorBoardService,
) -> None:
    """🔵 press: (re)create the topic, repaint the 📂 button to 🟢, toast."""
    data = DoctorCardCb.unpack(_data(callback))
    assert callback.from_user is not None
    force_ru()
    try:
        await board.ensure_topic(data.cid, operator_id=callback.from_user.id)
    except TelegramRetryAfter as exc:
        logger.warning(
            "doctor_topic_open_flood_wait",
            case_id=data.cid,
            retry_after=exc.retry_after,
        )
        callback_answer.text = TopicGroupTemplates.flood_wait(exc.retry_after)
        return
    await board.refresh_board_keyboard(data.cid)  # 🔵 → 🟢
    callback_answer.text = TopicGroupTemplates.topic_opened()


async def _toggle_list(
    callback: CallbackQuery, board: DoctorBoardService, sender: GroupSender
) -> None:
    """📋 show/hide the collected checklist on the card that was tapped."""
    data = DoctorCardCb.unpack(_data(callback))
    message = callback.message
    if not isinstance(message, Message):
        return
    caption, kb = await board.toggle_list(
        data.cid,
        show=data.act == DoctorCardAction.LIST_SHOW,
        cs=None,
        # ф5 G6: inside the girl's topic the 📋 toggle must keep the verdict
        # keyboard — repainting it as a board card would drop the kind buttons.
        thread_id=message.message_thread_id,
    )
    await edit_card_caption(sender, message.chat.id, message.message_id, caption, kb)


async def _paint_choice(
    callback: CallbackQuery, ctx: _VerdictCtx, sender: GroupSender
) -> None:
    """A kind tap → the naming confirm row; a decided round → state 4 (G6)."""
    data = DoctorVerdictCb.unpack(_data(callback))
    await _repaint(
        sender,
        callback,
        case_id=ctx.case.id,
        rnd=ctx.latest,
        committed=ctx.committed,
        pending_choice=None if ctx.committed else data.kind,
    )


async def _persist_kind(
    callback: CallbackQuery,
    ctx: _VerdictCtx,
    case_repo: DoctorCaseRepository,
    sender: GroupSender,
) -> None:
    """Write the tapped kind onto the latest round + the KIND_CHOSEN event, then
    repaint. A round already decided is only repainted (G6) — the verdict stands."""
    case, latest, committed = ctx.case, ctx.latest, ctx.committed
    data = DoctorVerdictCb.unpack(_data(callback))
    assert callback.from_user is not None
    if committed or latest is None:
        await _repaint(
            sender, callback, case_id=case.id, rnd=latest, committed=committed
        )
        return

    def _set_kind(snap: DoctorCaseSnapshot) -> DoctorCaseSnapshot:
        # Idempotent latest-wins (G2): the tap only ever re-stamps the kind on the
        # LAST round; the doctor's later words may still supersede it.
        rounds = list(snap.rounds)
        rounds[-1] = rounds[-1].model_copy(update={"chosen_kind": data.kind})
        return snap.model_copy(update={"rounds": rounds})

    new_snapshot = await case_repo.apply_to_snapshot(case.id, _set_kind)
    await case_repo.insert_event(
        case.id,
        DoctorCaseEventType.KIND_CHOSEN,
        {"round_no": latest.no, "chosen_kind": data.kind.value},
        callback.from_user.id,
    )
    logger.info(
        "doctor_kind_chosen",
        case_id=case.id,
        round_no=latest.no,
        chosen_kind=data.kind.value,
        manager_id=callback.from_user.id,
    )
    await _repaint(
        sender,
        callback,
        case_id=case.id,
        rnd=latest_round(new_snapshot) or latest,
        committed=False,
    )


@dataclass(frozen=True, slots=True)
class _VerdictCtx:
    """A resolved tap: whose case it is, its latest round, and whether that round
    is already decided (the G6 re-check every handler shares)."""

    case: DoctorCase
    latest: CaseRound | None
    committed: bool


async def _verdict_ctx(
    callback: CallbackQuery,
    case_repo: DoctorCaseRepository,
    registry: DoctorRegistry,
    registry_repo: DoctorRegistryRepository,
) -> _VerdictCtx | None:
    """Resolve the case + the tapper's verdict rights. None = no right to act
    (the caller shows the plain no-access toast and touches nothing)."""
    force_ru()
    data = DoctorVerdictCb.unpack(_data(callback))
    assert callback.from_user is not None
    case = await case_repo.get(data.cid)
    if case is None:
        logger.warning("doctor_verdict_case_missing", case_id=data.cid)
        return None
    # ф5а §4.9: resolve rights through the case's OWN group (a doctor may serve
    # two groups); legacy NULL rows fall back to his first-duty row.
    row = (
        registry.duty_for(case.doctor_id, case.group_db_id)
        if case.group_db_id is not None
        else None
    ) or registry.duty_row_for_doctor(case.doctor_id)
    if row is None:
        logger.error("doctor_verdict_registry_mis_seed", case_id=case.id)
        return None
    actor = await resolve_verdict_actor(
        registry,
        registry_repo,
        duty=row.duty.value,  # type: ignore[arg-type]  # the case doctor's routed duty
        tg_group_id=row.tg_group_id,
        group_db_id=row.group_db_id,
        telegram_id=callback.from_user.id,
    )
    if actor is None:
        logger.info(
            "doctor_verdict_tap_refused",
            case_id=case.id,
            manager_id=callback.from_user.id,
            act=data.act.value,
        )
        return None
    snapshot = await case_repo.read_snapshot(case.id)
    latest = latest_round(snapshot)
    committed = (
        await case_repo.has_verdict_committed(case.id, latest.no)
        if latest is not None
        else False
    )
    logger.info(
        "doctor_verdict_tap",
        case_id=case.id,
        act=data.act.value,
        kind=data.kind.value,
        actor=actor.clinician_kind,
        manager_id=callback.from_user.id,
    )
    return _VerdictCtx(case=case, latest=latest, committed=committed)


async def _repaint(
    sender: GroupSender,
    callback: CallbackQuery,
    *,
    case_id: int,
    rnd: CaseRound | None,
    committed: bool,
    pending_choice: ChosenKind | None = None,
) -> None:
    """Keyboard-only edit through the ONE derivation (G6). The card TEXT never
    changes between the verdict states — only its buttons."""
    message = callback.message
    if not isinstance(message, Message):
        return
    await edit_card_keyboard(
        sender,
        message.chat.id,
        message.message_id,
        ensure_verdict_keyboard(
            case_id=case_id,
            rnd=rnd,
            committed=committed,
            pending_choice=pending_choice,
        ),
    )


def _data(callback: CallbackQuery) -> str:
    assert callback.data is not None
    return callback.data
