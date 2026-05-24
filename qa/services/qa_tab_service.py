from __future__ import annotations

from qa.features.qa_assistant.templates import QATemplates
from qa.repositories.redis_qa_session import RedisQASession
from libs.services.claude_process_manager import ClaudeProcessManager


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

    async def enter(self, telegram_id: int) -> str:
        await self._process_manager.start(telegram_id)
        return QATemplates.enter_prompt()

    async def cleanup(self, telegram_id: int) -> list[int]:
        self._process_manager.stop_background(telegram_id)
        msg_ids = await self._qa_session.get_msg_ids(telegram_id)
        await self._qa_session.clear(telegram_id)
        return msg_ids

    async def stop_all(self) -> None:
        await self._process_manager.stop_all()
