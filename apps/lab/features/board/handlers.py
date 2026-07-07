"""Board callback handlers — thin: parse `LabCardCb` → service → render.

The confirm flow (`arr`/`nsh` → `arr_ok`/`nsh_ok`, `cxl` to back out) writes
nothing to the DB until commit; it only swaps the keyboard row in place. The
list toggle is stateless (the action encodes the direction). `📂 Топик` ensures
the personal topic (create / rebuild) and drops a transient self-deleting
jump-link into the board topic. `CallbackAnswerMiddleware(pre=True)` already
answers every callback, so handlers need no explicit `callback.answer()`.
"""

from __future__ import annotations

import asyncio

import structlog
from aiogram import F, Router
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dishka import AsyncContainer
from dishka.integrations.aiogram import FromDishka, inject

from apps.lab.config import LabConfig
from apps.lab.features.board.callbacks import LabCardAction, LabCardCb
from apps.lab.features.board.render import confirm_keyboard, force_uz
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import LabSendStatus
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
from apps.lab.services.lab_intake_service import LabIntakeService
from apps.lab.services.send_service import SendService
from libs.telegram.group_sender import GroupSender
from libs.telegram.schedule_delete import schedule_delete

logger = structlog.get_logger(__name__)

# Strong-ref set so fire-and-forget intake tasks aren't GC'd mid-flight
# (async-python-patterns); the done-callback discards + logs failures.
_INTAKE_TASKS: set[asyncio.Task[bool]] = set()


def _fire_and_forget_intake(intake: LabIntakeService, **kwargs: object) -> None:
    task = asyncio.create_task(intake.intake_file(**kwargs))  # type: ignore[arg-type]
    _INTAKE_TASKS.add(task)
    task.add_done_callback(_INTAKE_TASKS.discard)
    task.add_done_callback(_log_intake_task)


def _log_intake_task(task: asyncio.Task[bool]) -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        # intake_file is designed never to raise; this is a defensive net (a bug in
        # its own catch-all, or task cancellation). Attach the traceback so the sole
        # error-topic line is debuggable.
        logger.error("lab_intake_task_failed", error=str(exc), exc_info=exc)


def _extract_file(message: Message) -> tuple[str, str, str] | None:
    """The downloadable file + its kind + its mime, or None for an unsupported
    type. The mime is threaded into capture / Gemini `Part.from_uri` (1a D3)."""
    if message.photo:
        return message.photo[-1].file_id, "photo", "image/jpeg"
    if message.document is not None:
        mime = message.document.mime_type or "application/octet-stream"
        return message.document.file_id, "document", mime
    if message.video is not None:  # LAB2b: local Bot API + Gemini-native read
        mime = message.video.mime_type or "video/mp4"
        return message.video.file_id, "video", mime
    return None


def create_board_router() -> Router:
    router = Router(name="lab_board")

    @router.callback_query(
        LabCardCb.filter(F.act.in_({LabCardAction.LIST_SHOW, LabCardAction.LIST_HIDE}))
    )
    @inject
    async def on_list_toggle(
        callback: CallbackQuery,
        board: FromDishka[BoardService],
        sender: FromDishka[GroupSender],
    ) -> None:
        data = LabCardCb.unpack(_data(callback))
        cap, kb = await board.toggle_list(
            data.sid, show=data.act == LabCardAction.LIST_SHOW
        )
        await _edit_card(sender, callback, cap, kb)

    @router.callback_query(
        LabCardCb.filter(
            F.act.in_(
                {LabCardAction.TOPIC_LIST_SHOW, LabCardAction.TOPIC_LIST_HIDE}
            )
        )
    )
    @inject
    async def on_topic_list_toggle(
        callback: CallbackQuery,
        board: FromDishka[BoardService],
        sender: FromDishka[GroupSender],
    ) -> None:
        # The pinned TOPIC card's [📋] toggle — edits the pinned card in place.
        data = LabCardCb.unpack(_data(callback))
        cap, kb = await board.toggle_topic_card(
            data.sid, show=data.act == LabCardAction.TOPIC_LIST_SHOW
        )
        await _edit_card(sender, callback, cap, kb)

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.ARRIVE))
    @inject
    async def on_arrive(
        callback: CallbackQuery, sender: FromDishka[GroupSender]
    ) -> None:
        data = LabCardCb.unpack(_data(callback))
        await _edit_markup(sender, callback, confirm_keyboard(data.sid, "came"))

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.NO_SHOW))
    @inject
    async def on_no_show(
        callback: CallbackQuery, sender: FromDishka[GroupSender]
    ) -> None:
        data = LabCardCb.unpack(_data(callback))
        await _edit_markup(sender, callback, confirm_keyboard(data.sid, "no_show"))

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.CANCEL))
    @inject
    async def on_cancel(
        callback: CallbackQuery,
        board: FromDishka[BoardService],
        sender: FromDishka[GroupSender],
    ) -> None:
        # Restore the action row (panel hidden); caption is left untouched.
        data = LabCardCb.unpack(_data(callback))
        _cap, kb = await board.toggle_list(data.sid, show=False)
        await _edit_markup(sender, callback, kb)

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.ARRIVE_OK))
    @inject
    async def on_arrive_confirm(
        callback: CallbackQuery, send_svc: FromDishka[SendService]
    ) -> None:
        data = LabCardCb.unpack(_data(callback))
        assert callback.from_user is not None
        await send_svc.mark_came(data.sid, operator_id=callback.from_user.id)

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.NO_SHOW_OK))
    @inject
    async def on_no_show_confirm(
        callback: CallbackQuery, send_svc: FromDishka[SendService]
    ) -> None:
        data = LabCardCb.unpack(_data(callback))
        assert callback.from_user is not None
        await send_svc.mark_no_show(data.sid, operator_id=callback.from_user.id)

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.TOPIC))
    @inject
    async def on_topic(
        callback: CallbackQuery,
        board: FromDishka[BoardService],
        registry: FromDishka[dict[int, LabConfig]],
        sender: FromDishka[GroupSender],
    ) -> None:
        data = LabCardCb.unpack(_data(callback))
        assert callback.from_user is not None
        thread = await board.open_topic(data.sid, operator_id=callback.from_user.id)
        message = callback.message
        if not isinstance(message, Message):
            return
        force_uz()
        link = board.jump_link(message.chat.id, thread)
        # The jump-link toast lands in the BOARD topic where the card lives (not
        # the personal `thread`); fix-2 replaces it with the green/blue button.
        cfg = next(
            (c for c in registry.values() if c.group_id == message.chat.id), None
        )
        board_thread = message.message_thread_id or (
            cfg.board_topic_id if cfg is not None else None
        )
        if board_thread is None:
            return
        sent = await sender.send_message(
            message.chat.id,
            message_thread_id=board_thread,
            text=BoardTemplates.topic_ready(),
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text=BoardTemplates.open_topic(), url=link)]
                ]
            ),
        )
        assert callback.bot is not None
        schedule_delete(callback.bot, sent.chat.id, [sent.message_id])

    @router.message(F.photo | F.document | F.video)
    @inject
    async def on_premature_file(
        message: Message,
        registry: FromDishka[dict[int, LabConfig]],
        repo: FromDishka[LabRepository],
        container: FromDishka[AsyncContainer],
        sender: FromDishka[GroupSender],
    ) -> None:
        # A file in a personal topic: BEFORE arrival → «mark her arrived first»;
        # AFTER arrival → route into the lab-operator intake (fire-and-forget, the
        # UI answers instantly). The board topic holds only bot cards (guard-owned).
        # LabIntakeService is resolved LAZILY (only post-arrival): it is APP-scoped
        # and fails loud if the operator bundle path is unset, so a pre-arrival drop
        # must not trigger its resolution.
        cfg = next(
            (c for c in registry.values() if c.group_id == message.chat.id), None
        )
        thread_id = message.message_thread_id
        if cfg is None or thread_id is None or thread_id == cfg.board_topic_id:
            return
        send = await repo.by_thread(thread_id)
        force_uz()
        if send is None or send.status is not LabSendStatus.ARRIVED:
            # Rides the sender (closes F-C3-kin); reply-anchoring returns in fix-2.
            await sender.send_message(
                message.chat.id,
                message_thread_id=thread_id,
                text=BoardTemplates.not_arrived_yet(),
                parse_mode=None,
            )
            return
        extracted = _extract_file(message)
        if extracted is None:
            return  # defensive: the F.photo|F.document|F.video filter excludes this
        file_id, file_kind, mime = extracted
        assert message.from_user is not None
        logger.info(
            "lab_intake_file_received",
            send_id=send.id,
            file_kind=file_kind,
            thread_id=thread_id,
        )
        intake = await container.get(LabIntakeService)
        _fire_and_forget_intake(
            intake,
            send_id=send.id,
            file_id=file_id,
            file_kind=file_kind,
            mime=mime,
            group_id=message.chat.id,
            thread_id=thread_id,
            operator_id=message.from_user.id,
            # Anchor the ladder reply on the file message (fix-2 §4.11A).
            source_message_id=message.message_id,
        )

    return router


def _data(callback: CallbackQuery) -> str:
    assert callback.data is not None
    return callback.data


async def _edit_card(
    sender: GroupSender,
    callback: CallbackQuery,
    caption: str,
    kb: InlineKeyboardMarkup,
) -> None:
    message = callback.message
    if not isinstance(message, Message):
        return
    try:
        await sender.edit_message_caption(
            message.chat.id,
            message.message_id,
            caption,
            reply_markup=kb,
            parse_mode=None,
        )
    except (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError) as exc:
        logger.warning("lab_board_edit_failed", error=exc.message)


async def _edit_markup(
    sender: GroupSender, callback: CallbackQuery, kb: InlineKeyboardMarkup
) -> None:
    message = callback.message
    if not isinstance(message, Message):
        return
    try:
        await sender.edit_message_reply_markup(
            message.chat.id, message.message_id, kb
        )
    except (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError) as exc:
        logger.warning("lab_board_edit_failed", error=exc.message)
