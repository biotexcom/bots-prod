from __future__ import annotations

from typing import TYPE_CHECKING, Any

import structlog
from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from dishka import AsyncContainer
from dishka.integrations.aiogram import FromDishka, inject

from libs.mcp import ToolContext, ToolSignals
from libs.models.manager import Manager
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


async def on_question_logic(
    *,
    telegram_id: int,
    question: str,
    bot: Bot,
    process_manager: ClaudeProcessManager,
    qa_session: RedisQASession,
    state: FSMContext,
    tool_context: ToolContext | None = None,
) -> None:
    reply_sent = False
    try:
        # The prompt is the bare question (design §2.1): conversational
        # continuity is the SDK session's own memory (Redis transcript +
        # resume), never a dialogue preamble.
        final_text, error_text = await run_once(
            bot, telegram_id, process_manager, question, tool_context=tool_context
        )

        if error_text is not None:
            # A Claude-process failure is prod-reachable infra: every category
            # routes to the error topic (design §2.5) and ALWAYS replies with a
            # banner — never a silent dead-end (error-handling.md §3).
            classified = ClaudeBannerTemplates.classify_error(error_text)
            log_claude_error(
                classified,
                "qa_claude_error",
                tid=telegram_id,
                question=question,
                error=error_text,
            )
            banner = classified.banner_or(QATemplates.could_not_answer())
            banner_msgs = await send_llm_text(bot, telegram_id, banner)
            reply_sent = True
            for msg in banner_msgs:
                await qa_session.add_msg_id(telegram_id, msg.message_id)
            return
        if not final_text:
            logger.error("qa_empty_answer", tid=telegram_id, question=question)
            banner_msgs = await send_llm_text(
                bot, telegram_id, QATemplates.could_not_answer()
            )
            reply_sent = True
            for msg in banner_msgs:
                await qa_session.add_msg_id(telegram_id, msg.message_id)
            return

        delivered = (
            tool_context.signals.delivered_message_id
            if tool_context is not None and tool_context.signals is not None
            else None
        )
        if delivered is not None:
            # The tool already delivered the file WITH its caption — that IS the
            # complete answer (§11.2). Track the file id for the §11.5 sweep; send
            # nothing more (no duplicate text bubble under the file).
            await qa_session.add_msg_id(telegram_id, delivered)
            reply_sent = True
            logger.info("qa_report_file_is_answer", tid=telegram_id, msg_id=delivered)
            return

        final_msgs = await send_llm_text(bot, telegram_id, final_text)
        reply_sent = True
        for msg in final_msgs:
            await qa_session.add_msg_id(telegram_id, msg.message_id)
        logger.info(
            "qa_answer_sent", tid=telegram_id, question=question, answer=final_text
        )
    except Exception:
        # Last-resort guard (logging.md §5 — no silent bot failure): run_once
        # converts known failures into error_text; anything unexpected raised in
        # the body would otherwise vanish into the fire-and-forget done-callback
        # and the manager's question would get dead silence. Log once, reply —
        # UNLESS the answer/banner already reached the manager (a failure in
        # post-send bookkeeping must not show «could not answer» under a
        # perfectly delivered answer).
        logger.exception("qa_task_failed", tid=telegram_id, question=question)
        if not reply_sent:
            await send_llm_text(bot, telegram_id, QATemplates.could_not_answer())
    finally:
        # Guarded reset (2026-06-09 design §2.5, self-healing lock): always free
        # the lock, but never clobber a concurrent /start that already moved
        # the shared FSM to None.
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
        trainee: Manager,
        dishka_container: AsyncContainer,
    ) -> None:
        assert message.text is not None
        assert message.bot is not None
        tid = message.from_user.id  # type: ignore[union-attr]

        await qa_session.add_msg_id(tid, message.message_id)
        await state.set_state(QASg.waiting_response)

        # The free-text path exposes the role-gated assistant tools (report_potential)
        # to Claude; the button path stays token-free. Hand the tool the long-lived
        # APP container (parent), NOT this per-update REQUEST sub-container — the
        # latter is closed once this handler returns, before the fire-and-forget
        # tool runs. Tools resolve APP-scoped services (PipelineReportService).
        app_container = dishka_container.parent_container or dishka_container
        tool_context = ToolContext(
            telegram_id=tid,
            role=trainee.role,
            bot=message.bot,
            container=app_container,
            signals=ToolSignals(),
        )

        fire_and_forget_stream(
            on_question_logic(
                telegram_id=tid,
                question=message.text,
                bot=message.bot,
                process_manager=qa_process_manager,
                qa_session=qa_session,
                state=state,
                tool_context=tool_context,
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
