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
        # 🔵 press: (re)create the topic, repaint the 📂 button to 🟢, toast.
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
        data = DoctorCardCb.unpack(_data(callback))
        caption, kb = await board.toggle_list(
            data.cid, show=data.act == DoctorCardAction.LIST_SHOW, cs=None
        )
        message = callback.message
        if isinstance(message, Message):
            await edit_card_caption(
                sender, message.chat.id, message.message_id, caption, kb
            )

    return router


def _data(callback: CallbackQuery) -> str:
    assert callback.data is not None
    return callback.data
