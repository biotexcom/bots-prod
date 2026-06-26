"""Board callback handlers — thin: parse `LabCardCb` → service → render.

The confirm flow (`arr`/`nsh` → `arr_ok`/`nsh_ok`, `cxl` to back out) writes
nothing to the DB until commit; it only swaps the keyboard row in place. The
list toggle is stateless (the action encodes the direction). `📂 Топик` ensures
the personal topic (create / rebuild) and drops a transient self-deleting
jump-link into the board topic. `CallbackAnswerMiddleware(pre=True)` already
answers every callback, so handlers need no explicit `callback.answer()`.
"""

from __future__ import annotations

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
from dishka.integrations.aiogram import FromDishka, inject

from lab.features.board.callbacks import LabCardCb
from lab.features.board.render import confirm_keyboard, force_uz
from lab.features.board.templates import BoardTemplates
from lab.services.board_service import BoardService
from lab.services.send_service import SendService
from libs.common.schedule_delete import schedule_delete
from libs.lab_registry import LabConfig

logger = structlog.get_logger(__name__)


def create_board_router() -> Router:
    router = Router(name="lab_board")

    @router.callback_query(LabCardCb.filter(F.act.in_({"lshow", "lhide"})))
    @inject
    async def on_list_toggle(
        callback: CallbackQuery, board: FromDishka[BoardService]
    ) -> None:
        data = LabCardCb.unpack(_data(callback))
        cap, kb = await board.toggle_list(data.sid, show=data.act == "lshow")
        await _edit_card(callback, cap, kb)

    @router.callback_query(LabCardCb.filter(F.act == "arr"))
    @inject
    async def on_arrive(callback: CallbackQuery) -> None:
        data = LabCardCb.unpack(_data(callback))
        await _edit_markup(callback, confirm_keyboard(data.sid, "came"))

    @router.callback_query(LabCardCb.filter(F.act == "nsh"))
    @inject
    async def on_no_show(callback: CallbackQuery) -> None:
        data = LabCardCb.unpack(_data(callback))
        await _edit_markup(callback, confirm_keyboard(data.sid, "no_show"))

    @router.callback_query(LabCardCb.filter(F.act == "cxl"))
    @inject
    async def on_cancel(
        callback: CallbackQuery, board: FromDishka[BoardService]
    ) -> None:
        # Restore the action row (panel hidden); caption is left untouched.
        data = LabCardCb.unpack(_data(callback))
        _cap, kb = await board.toggle_list(data.sid, show=False)
        await _edit_markup(callback, kb)

    @router.callback_query(LabCardCb.filter(F.act == "arr_ok"))
    @inject
    async def on_arrive_confirm(
        callback: CallbackQuery, send_svc: FromDishka[SendService]
    ) -> None:
        data = LabCardCb.unpack(_data(callback))
        assert callback.from_user is not None
        await send_svc.mark_came(data.sid, operator_id=callback.from_user.id)

    @router.callback_query(LabCardCb.filter(F.act == "nsh_ok"))
    @inject
    async def on_no_show_confirm(
        callback: CallbackQuery, send_svc: FromDishka[SendService]
    ) -> None:
        data = LabCardCb.unpack(_data(callback))
        assert callback.from_user is not None
        await send_svc.mark_no_show(data.sid, operator_id=callback.from_user.id)

    @router.callback_query(LabCardCb.filter(F.act == "topic"))
    @inject
    async def on_topic(
        callback: CallbackQuery, board: FromDishka[BoardService]
    ) -> None:
        data = LabCardCb.unpack(_data(callback))
        assert callback.from_user is not None
        thread = await board.open_topic(data.sid, operator_id=callback.from_user.id)
        message = callback.message
        if not isinstance(message, Message):
            return
        force_uz()
        link = board.jump_link(message.chat.id, thread)
        sent = await message.answer(
            BoardTemplates.topic_ready(),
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
        message: Message, registry: FromDishka[dict[int, LabConfig]]
    ) -> None:
        # A file landed in a personal topic before «Пришла» (LAB1 has no intake —
        # that is LAB2). The board topic itself only ever holds bot cards and is
        # owned by the guard, so skip it here.
        cfg = next(
            (c for c in registry.values() if c.group_id == message.chat.id), None
        )
        if cfg is None or message.message_thread_id == cfg.board_topic_id:
            return
        force_uz()
        await message.reply(BoardTemplates.not_arrived_yet())

    return router


def _data(callback: CallbackQuery) -> str:
    assert callback.data is not None
    return callback.data


async def _edit_card(
    callback: CallbackQuery, caption: str, kb: InlineKeyboardMarkup
) -> None:
    message = callback.message
    if not isinstance(message, Message):
        return
    try:
        await message.edit_caption(caption=caption, reply_markup=kb, parse_mode=None)
    except (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError) as exc:
        logger.warning("lab_board_edit_failed", error=exc.message)


async def _edit_markup(callback: CallbackQuery, kb: InlineKeyboardMarkup) -> None:
    message = callback.message
    if not isinstance(message, Message):
        return
    try:
        await message.edit_reply_markup(reply_markup=kb)
    except (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError) as exc:
        logger.warning("lab_board_edit_failed", error=exc.message)
