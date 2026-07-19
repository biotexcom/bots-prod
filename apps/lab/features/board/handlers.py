"""Board callback handlers — thin: parse `LabCardCb` → service → render.

The confirm flow (`arr`/`nsh` → `arr_ok`/`nsh_ok`, `cxl` to back out) writes
nothing to the DB until commit; it only swaps the keyboard row in place. The
list toggle is stateless (the action encodes the direction). `📂 Топик` ensures
the personal topic (create / rebuild) and repaints the board keyboard — no
transient jump-post (fix-2 §4.10: the button IS the link).
`CallbackAnswerMiddleware(pre=True)` already answers every callback, so handlers
need no explicit `callback.answer()`.
"""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine

import structlog
from aiogram import F, Router, flags
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
    TelegramRetryAfter,
)
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardMarkup,
    Message,
)
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import AsyncContainer
from dishka.integrations.aiogram import FromDishka, inject

from apps.lab.config import LabConfig
from apps.lab.features.board.callbacks import LabCardAction, LabCardCb
from apps.lab.features.board.card_ops import edit_card_caption_raw
from apps.lab.features.board.intake_batch import submit_file
from apps.lab.features.board.render import confirm_keyboard, force_uz
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import LabSendStatus
from apps.lab.repositories.lab_repo import FileKind, LabRepository
from apps.lab.services.board_service import BoardService
from apps.lab.services.lab_intake_service import LabIntakeService
from apps.lab.services.send_service import SendService
from libs.core.timezone import now_tashkent
from libs.telegram.group_sender import GroupSender
from libs.templates.topic_group import TopicGroupTemplates
from libs.topics.topic_service import GENERAL_THREAD_ID

logger = structlog.get_logger(__name__)

# Row 30: supervised fire-and-forget for the General-thread file glance (the UI
# never waits) — strong-ref set + a done-callback that pages an escaped fault.
_GENERAL_FILE_TASKS: set[asyncio.Task[None]] = set()


def _spawn_general_file(coro: Coroutine[object, object, None]) -> None:
    task = asyncio.create_task(coro)
    _GENERAL_FILE_TASKS.add(task)
    task.add_done_callback(_GENERAL_FILE_TASKS.discard)
    task.add_done_callback(_log_general_file_task)


def _log_general_file_task(task: asyncio.Task[None]) -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        logger.error("lab_general_file_task_failed", error=str(exc), exc_info=exc)


def _extract_file(message: Message) -> tuple[str, FileKind, str] | None:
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


def create_board_router() -> Router:  # noqa: C901, PLR0915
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
            F.act.in_({LabCardAction.TOPIC_LIST_SHOW, LabCardAction.TOPIC_LIST_HIDE})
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
    @flags.callback_answer(pre=False)
    @inject
    async def on_topic(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        board: FromDishka[BoardService],
    ) -> None:
        # 🔵 press: (re)create the topic, repaint the board card's Mavzu button to
        # 🟢, and toast. No transient jump-post (fix-2 §4.10 — the button IS the
        # link). A late/flooded press toasts «try in N s»; the sender normally
        # absorbs 429s, so TelegramRetryAfter here is defensive.
        data = LabCardCb.unpack(_data(callback))
        assert callback.from_user is not None
        force_uz()
        try:
            await board.open_topic(data.sid, operator_id=callback.from_user.id)
        except TelegramRetryAfter as e:
            callback_answer.text = TopicGroupTemplates.flood_wait(e.retry_after)
            return
        await board.refresh_board_keyboard(data.sid)  # 🔵 → 🟢
        callback_answer.text = TopicGroupTemplates.topic_opened()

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
        if cfg is None:
            return
        # Row 30: a file in the General thread is captured + glanced (girl-less) and
        # lands as a marker line in the General observer — NOT the girl-topic intake.
        # Supervised fire-and-forget (the UI never waits); never journaled.
        if thread_id is None or thread_id == GENERAL_THREAD_ID:
            extracted = _extract_file(message)
            if extracted is None:
                return  # defensive: the F.photo|F.document|F.video filter excludes
            file_id, file_kind, mime = extracted
            assert message.from_user is not None
            logger.info(
                "lab_general_file_received", file_id=file_id, file_kind=file_kind
            )
            intake = await container.get(LabIntakeService)
            _spawn_general_file(
                intake.intake_general_file(
                    group_id=message.chat.id,
                    message_id=message.message_id,
                    from_id=message.from_user.id,
                    file_id=file_id,
                    file_kind=file_kind,
                    mime=mime,
                    caption=message.caption,
                    ts=now_tashkent().isoformat(),
                )
            )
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
        # item 12 (owner 2026-07-08): the burst collector waits out the pack
        # (quiet window — album or ungrouped run alike), then puts ONE anchor
        # reply under EACH file and processes them strictly in arrival order.
        # No batch header, no «received» frame — each anchor is the file's
        # single dynamic reply (⏳ → 👀 → verdict, fix-2 §4.11A).
        # journal-at-arrival is awaited (one INSERT, ms) — durability before ACK
        await submit_file(
            intake,
            sender,
            send_id=send.id,
            group_id=message.chat.id,
            thread_id=thread_id,
            file_id=file_id,
            file_kind=file_kind,
            mime=mime,
            source_message_id=message.message_id,
            operator_id=message.from_user.id,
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
    await edit_card_caption_raw(
        sender, message.chat.id, message.message_id, caption, kb
    )


async def _edit_markup(
    sender: GroupSender, callback: CallbackQuery, kb: InlineKeyboardMarkup
) -> None:
    message = callback.message
    if not isinstance(message, Message):
        return
    try:
        await sender.edit_message_reply_markup(message.chat.id, message.message_id, kb)
    except (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError) as exc:
        logger.warning("lab_board_edit_failed", error=exc.message)
