"""Report surface handlers: Home [📊] → period picker → .xlsx document.

Two states edited in place on the assistant's main message (Home ↔ picker); the
file is ALWAYS a separate document message (text cannot be edited into a
document). The button path NEVER touches Claude — it calls the injected
`ReportFileBuilder` (a libs Protocol; the concrete builder lives in potential)
directly, so it works even when the Agent SDK pool is exhausted.
"""

from __future__ import annotations

from contextlib import suppress

import structlog
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from dishka.integrations.aiogram import FromDishka, inject
from redis.exceptions import RedisError

from apps.qa.features.qa_assistant.report_view import ReportOpenCb, build_home_keyboard
from apps.qa.features.qa_assistant.templates import QATemplates
from apps.qa.repositories.redis_qa_session import RedisQASession
from libs.core.errors import ReportBuildError
from libs.core.i18n import _t
from libs.reporting.builder import ReportFileBuilder
from libs.reporting.report_window import WindowKind, report_window
from libs.telegram.edit_message import edit_message
from libs.telegram.llm_message import send_llm_text
from libs.templates.report import ReportTemplates
from libs.templates.report_picker import (
    ReportPeriodCb,
    build_period_keyboard,
    period_picker_title,
)

logger = structlog.get_logger(__name__)


def _window_phrase(kind: WindowKind) -> str:
    match kind:
        case "today":
            return _t(ru="сегодня", uz="bugun")
        case "yesterday":
            return _t(ru="вчера", uz="kecha")
        case "last_7d":
            return _t(ru="7 дней", uz="7 kun")
        case "last_14d":
            return _t(ru="14 дней", uz="14 kun")
        case "this_month":
            return _t(ru="этот месяц", uz="shu oy")
        case "last_month":
            return _t(ru="прошлый месяц", uz="o'tgan oy")


async def show_picker(message: Message) -> None:
    # Edit-only surface: edit_message swallows stale-message errors (handlers.md
    # §18) so a deleted/stale main message never forwards a noisy false error.
    assert message.bot is not None
    await edit_message(
        message.bot,
        chat_id=message.chat.id,
        message_id=message.message_id,
        text=period_picker_title(),
        reply_markup=build_period_keyboard(),
    )


async def back_to_home(message: Message) -> None:
    assert message.bot is not None
    await edit_message(
        message.bot,
        chat_id=message.chat.id,
        message_id=message.message_id,
        text=QATemplates.enter_prompt(),
        reply_markup=build_home_keyboard(),
    )


async def build_and_send(
    *,
    telegram_id: int,
    kind: WindowKind,
    bot: Bot,
    message: Message,
    report_service: ReportFileBuilder,
    qa_session: RedisQASession,
) -> None:
    logger.info("report_requested", tid=telegram_id, kind=kind)
    await edit_message(
        bot,
        chat_id=message.chat.id,
        message_id=message.message_id,
        text=QATemplates.building_report(),
        reply_markup=None,
        parse_mode=None,
    )
    start, end = report_window(kind)
    try:
        report = await report_service.build_file(start, end, kind=kind)
        if report is None:
            await _send_tracked(
                bot, telegram_id, qa_session, QATemplates.empty_report()
            )
        else:
            sent = await bot.send_document(
                telegram_id,
                BufferedInputFile(report.data, filename=report.filename),
                caption=QATemplates.report_caption(_window_phrase(kind)),
            )
            await qa_session.add_msg_id(telegram_id, sent.message_id)
    except ReportBuildError:
        # The service wraps every infra/render failure (DB, openpyxl) into
        # ReportBuildError at its boundary. No silent failure (logging.md §5):
        # reply a bilingual fallback AND logger.exception so the topic forwards it.
        logger.exception("report_failed", tid=telegram_id, kind=kind)
        with suppress(TelegramAPIError, RedisError):
            await _send_tracked(
                bot, telegram_id, qa_session, ReportTemplates.build_failed()
            )
    except (TelegramAPIError, RedisError):
        # The send (or its msg-id bookkeeping) failed — don't strand the manager
        # on the «building…» placeholder; log so the topic sees it, then the
        # finally repaints Home.
        logger.exception("report_send_failed", tid=telegram_id, kind=kind)
    finally:
        # Always clear the «building…» placeholder, whatever happened above.
        await back_to_home(message)


async def _send_tracked(
    bot: Bot, telegram_id: int, qa_session: RedisQASession, text: str
) -> None:
    for msg in await send_llm_text(bot, telegram_id, text):
        await qa_session.add_msg_id(telegram_id, msg.message_id)


def create_report_router() -> Router:
    router = Router(name="qa_report")

    @router.callback_query(ReportOpenCb.filter())
    async def on_open(callback: CallbackQuery) -> None:
        if isinstance(callback.message, Message):
            await show_picker(callback.message)

    @router.callback_query(ReportPeriodCb.filter(F.kind == "back"))
    async def on_back(callback: CallbackQuery) -> None:
        if isinstance(callback.message, Message):
            await back_to_home(callback.message)

    @router.callback_query(ReportPeriodCb.filter())
    @inject
    async def on_pick(
        callback: CallbackQuery,
        callback_data: ReportPeriodCb,
        report_service: FromDishka[ReportFileBuilder],
        qa_session: FromDishka[RedisQASession],
    ) -> None:
        if not isinstance(callback.message, Message) or callback.bot is None:
            return
        kind = callback_data.kind
        if kind == "back":  # defensive — handled by on_back above
            await back_to_home(callback.message)
            return
        await build_and_send(
            telegram_id=callback.from_user.id,
            kind=kind,
            bot=callback.bot,
            message=callback.message,
            report_service=report_service,
            qa_session=qa_session,
        )

    return router
