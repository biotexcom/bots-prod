from __future__ import annotations

from apps.qa.features.qa_assistant.report_view import build_home_keyboard
from apps.qa.features.qa_assistant.templates import QATemplates
from apps.qa.repositories.redis_qa_session import RedisQASession
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.claude_runner import leave_claude_surface
from libs.models.qa_surface import QaSurface


class QATabService:
    __slots__ = ("_process_manager", "_qa_session")

    def __init__(
        self,
        *,
        process_manager: ClaudeProcessManager,
        qa_session: RedisQASession,
    ) -> None:
        self._process_manager = process_manager
        self._qa_session = qa_session

    async def enter(self, telegram_id: int) -> QaSurface:
        # Process-per-question: no long-lived process to pre-spawn. Entry is the
        # catch-all cleanup (design §4.1) — cancels any stray runner, reaps an
        # orphan process, and clears stale within-visit history so a crashed or
        # /start-interrupted previous visit can't bleed into this one.
        await leave_claude_surface(
            telegram_id,
            (self._process_manager,),
            operator_id=telegram_id,  # QA: dialog_key == initiator == tid
            after=lambda: self._qa_session.clear(telegram_id),
        )
        return QaSurface(
            text=QATemplates.enter_prompt(), keyboard=build_home_keyboard()
        )

    async def cleanup(self, telegram_id: int) -> list[int]:
        msg_ids = await self._qa_session.get_msg_ids(telegram_id)
        await leave_claude_surface(
            telegram_id,
            (self._process_manager,),
            operator_id=telegram_id,  # QA: dialog_key == initiator == tid
            after=lambda: self._qa_session.clear(telegram_id),
        )
        return msg_ids

    async def stop_all(self) -> None:
        await self._process_manager.stop_all()
