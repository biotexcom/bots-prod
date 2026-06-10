from __future__ import annotations

from typing import TYPE_CHECKING, Any

import structlog
from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from libs.services.claude_process_manager import ClaudeProcessManager
from libs.services.claude_runner import fire_and_forget_stream, run_once
from libs.telegram.llm_message import send_llm_text
from libs.templates.claude_streaming import ClaudeStreamingTemplates
from qa.features.qa_assistant.states import QASg
from qa.repositories.redis_qa_session import RedisQASession

if TYPE_CHECKING:
    from aiogram import Bot

logger = structlog.get_logger(__name__)

router = Router(name="qa_handler")


async def on_question_logic(
    *,
    telegram_id: int,
    question: str,
    bot: Bot,
    process_manager: ClaudeProcessManager,
    qa_session: RedisQASession,
    state: FSMContext,
) -> None:
    final_text, error_text = await run_once(
        bot,
        telegram_id,
        process_manager,
        question,
    )

    if error_text is not None:
        # ERROR: a Claude-process failure is prod-reachable infra and MUST reach
        # the Telegram error topic (.claude/rules/error-handling.md §3). The user
        # still gets a classified banner below — this is for operator visibility.
        logger.error(
            "qa_claude_error",
            tid=telegram_id,
            question=question,
            error=error_text,
        )
        final_text = ClaudeStreamingTemplates.classify_error(error_text).text
    else:
        final_text = final_text or "..."

    current = await state.get_state()
    if current != QASg.waiting_response.state:
        return

    final_msgs = await send_llm_text(bot, telegram_id, final_text)

    for msg in final_msgs:
        await qa_session.add_msg_id(telegram_id, msg.message_id)
    await state.set_state(QASg.waiting_question)
    logger.info("qa_answer_sent", tid=telegram_id, question=question, answer=final_text)


@router.message(StateFilter(QASg.waiting_question), F.text)
@inject
async def on_question(
    message: Message,
    state: FSMContext,
    qa_process_manager: FromDishka[ClaudeProcessManager],
    qa_session: FromDishka[RedisQASession],
) -> None:
    assert message.text is not None
    assert message.bot is not None
    tid = message.from_user.id  # type: ignore[union-attr]

    await qa_session.add_msg_id(tid, message.message_id)
    await state.set_state(QASg.waiting_response)

    fire_and_forget_stream(
        on_question_logic(
            telegram_id=tid,
            question=message.text,
            bot=message.bot,
            process_manager=qa_process_manager,
            qa_session=qa_session,
            state=state,
        ),
        tid=tid,
        name=f"qa-stream-{tid}",
    )


@router.shutdown()
async def on_shutdown(**kwargs: Any) -> None:
    container = kwargs["dispatcher"]["dishka_container"]
    pm: ClaudeProcessManager = await container.get(ClaudeProcessManager)
    await pm.stop_all()
    logger.info("qa_all_processes_stopped")
