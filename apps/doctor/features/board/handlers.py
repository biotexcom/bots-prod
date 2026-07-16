"""Doctor board callback handlers — thin: parse `DoctorCardCb` → service → render.

`📂 Топик` (re)creates the personal topic and repaints the board keyboard; the
📋 toggle shows/hides the collected checklist on the board card. In ф4 there are
no arrival buttons (documents travel, not the girl). `CallbackAnswerMiddleware`
(pre=True) already answers every callback except the dynamic-text on_topic.
"""

from __future__ import annotations

import structlog
from aiogram import F, Router, flags
from aiogram.exceptions import TelegramRetryAfter
from aiogram.types import CallbackQuery, Message
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from apps.doctor.features.board.callbacks import DoctorCardAction, DoctorCardCb
from apps.doctor.features.board.card_ops import edit_card_caption
from apps.doctor.features.board.render import force_ru
from apps.doctor.services.board_service import DoctorBoardService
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


def _data(callback: CallbackQuery) -> str:
    assert callback.data is not None
    return callback.data
