from __future__ import annotations

import asyncio
import random
from typing import TYPE_CHECKING

import structlog
from aiogram import F, Router
from aiogram.enums import ChatAction, ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from qa.features.qa_assistant.states import QASg
from qa.features.qa_assistant.templates import QATemplates
from qa.repositories.redis_qa_session import RedisQASession
from qa.services.qa_process_manager import ClaudeProcessManager

if TYPE_CHECKING:
    from aiogram import Bot

logger = structlog.get_logger(__name__)

_DRAFT_INTERVAL: float = 0.5
_DRAFT_MIN_CHARS: int = 30
_THINKING_TAIL: int = 300
_MAX_MESSAGE_LEN: int = 4096

router = Router(name="qa_handler")


async def on_question_logic(
    *,
    telegram_id: int,
    question: str,
    bot: Bot,
    process_manager: ClaudeProcessManager,
    qa_session: RedisQASession,
) -> None:
    await bot.send_chat_action(chat_id=telegram_id, action=ChatAction.TYPING)

    draft_id = random.randint(1, 2**31 - 1)
    accumulated = ""
    last_draft_len = 0
    last_draft_time = 0.0
    error_text: str | None = None
    loop = asyncio.get_event_loop()

    async for event in process_manager.send(telegram_id, question):
        if event.kind == "end":
            accumulated = event.text or accumulated
            break

        if event.kind == "error":
            error_text = event.text
            break

        now = loop.time()

        if event.kind == "thinking":
            tail = event.text[-_THINKING_TAIL:]
            draft_text = f"{QATemplates.thinking_prefix()}{tail}"
        elif event.kind == "text":
            draft_text = event.text
            accumulated = event.text
        elif event.kind == "retry":
            draft_text = QATemplates.retry_message(event.text)
        elif event.kind == "compacting":
            draft_text = QATemplates.compacting_message()
        else:
            continue

        since_last = now - last_draft_time
        chars_since = len(draft_text) - last_draft_len
        if since_last < _DRAFT_INTERVAL or chars_since < _DRAFT_MIN_CHARS:
            continue

        try:
            await bot.send_message_draft(
                chat_id=telegram_id,
                draft_id=draft_id,
                text=draft_text,
                parse_mode=ParseMode.HTML,
            )
        except TelegramBadRequest:
            await bot.send_message_draft(
                chat_id=telegram_id,
                draft_id=draft_id,
                text=draft_text,
            )

        last_draft_time = now
        last_draft_len = len(draft_text)

    if error_text is not None:
        if "timeout" in error_text:
            final_text = QATemplates.error_timeout()
        elif "limit" in error_text.lower():
            final_text = QATemplates.error_limit()
        else:
            final_text = QATemplates.error_server()
    else:
        final_text = accumulated or "..."

    if len(final_text) > _MAX_MESSAGE_LEN:
        suffix = QATemplates.truncated_suffix()
        final_text = final_text[: _MAX_MESSAGE_LEN - len(suffix)] + suffix

    try:
        final_msg = await bot.send_message(
            chat_id=telegram_id,
            text=final_text,
            parse_mode=ParseMode.HTML,
        )
    except TelegramBadRequest:
        final_msg = await bot.send_message(
            chat_id=telegram_id,
            text=final_text,
        )

    await qa_session.add_msg_id(telegram_id, final_msg.message_id)
    logger.info("qa_answer_sent", tid=telegram_id, length=len(final_text))


@router.message(StateFilter(QASg.waiting_question), F.text)
@inject
async def on_question(
    message: Message,
    qa_process_manager: FromDishka[ClaudeProcessManager],
    qa_session: FromDishka[RedisQASession],
) -> None:
    assert message.text is not None
    assert message.bot is not None
    tid = message.from_user.id  # type: ignore[union-attr]

    await qa_session.add_msg_id(tid, message.message_id)

    await on_question_logic(
        telegram_id=tid,
        question=message.text,
        bot=message.bot,
        process_manager=qa_process_manager,
        qa_session=qa_session,
    )


@router.shutdown()
async def on_shutdown(**kwargs: object) -> None:
    container = kwargs["dispatcher"]["dishka_container"]
    pm: ClaudeProcessManager = await container.get(ClaudeProcessManager)
    await pm.stop_all()
    logger.info("qa_all_processes_stopped")
