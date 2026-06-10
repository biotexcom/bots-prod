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
from libs.templates.claude_banners import ClaudeBannerTemplates, log_claude_error
from qa.features.qa_assistant.states import QASg
from qa.features.qa_assistant.templates import QATemplates
from qa.repositories.redis_qa_session import RedisQASession

if TYPE_CHECKING:
    from aiogram import Bot

logger = structlog.get_logger(__name__)


def build_qa_prompt(pairs: list[tuple[str, str]], question: str) -> str:
    """Feed the within-visit history into each fresh process (design §2.1/§2.2):
    no pairs → just the question; otherwise a compact prior-dialogue block + the
    new question. Conversational continuity comes from THIS, not a warm process."""
    if not pairs:
        return question
    dialogue = "\n".join(f"Менеджер: {q}\nАссистент: {a}" for q, a in pairs)
    return f"ПРЕДЫДУЩИЙ ДИАЛОГ:\n{dialogue}\n\nНОВЫЙ ВОПРОС: {question}"


async def on_question_logic(
    *,
    telegram_id: int,
    question: str,
    bot: Bot,
    process_manager: ClaudeProcessManager,
    qa_session: RedisQASession,
    state: FSMContext,
) -> None:
    try:
        pairs = await qa_session.get_pairs(telegram_id)
        prompt = build_qa_prompt(pairs, question)
        final_text, error_text = await run_once(
            bot, telegram_id, process_manager, prompt
        )

        if error_text is not None:
            # A Claude-process failure is prod-reachable infra: route by severity
            # (serious → error topic) and ALWAYS reply with a banner — never a
            # silent dead-end (.claude/rules/error-handling.md §3, logging.md §5).
            classified = ClaudeBannerTemplates.classify_error(error_text)
            log_claude_error(
                classified,
                "qa_claude_error",
                tid=telegram_id,
                question=question,
                error=error_text,
            )
            banner = classified.banner_or(QATemplates.could_not_answer())
            await send_llm_text(bot, telegram_id, banner)
            return
        if not final_text:
            logger.error("qa_empty_answer", tid=telegram_id, question=question)
            await send_llm_text(bot, telegram_id, QATemplates.could_not_answer())
            return

        final_msgs = await send_llm_text(bot, telegram_id, final_text)
        for msg in final_msgs:
            await qa_session.add_msg_id(telegram_id, msg.message_id)
        await qa_session.add_pair(telegram_id, question, final_text)
        logger.info(
            "qa_answer_sent", tid=telegram_id, question=question, answer=final_text
        )
    except Exception:
        # Last-resort guard (logging.md §5 — no silent bot failure): run_once
        # converts known failures into error_text; anything unexpected raised in
        # the body would otherwise vanish into the fire-and-forget done-callback
        # and the manager's question would get dead silence. Log once, reply.
        logger.exception("qa_task_failed", tid=telegram_id, question=question)
        await send_llm_text(bot, telegram_id, QATemplates.could_not_answer())
    finally:
        # Guarded reset (design §2.5): always free the lock, but never clobber a
        # concurrent /start that already moved the shared FSM to None.
        if (await state.get_state()) == QASg.waiting_response.state:
            await state.set_state(QASg.waiting_question)


def create_qa_router() -> Router:
    # Factory, not a module-level Router: a Router instance can be attached to
    # only ONE parent — module scope breaks repeated dispatcher builds (E2E).
    router = Router(name="qa_handler")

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

    return router
