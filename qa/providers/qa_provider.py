from __future__ import annotations

import redis.asyncio as redis
from dishka import AnyOf, Provider, Scope, provide

from call_bot.services.protocols import QATabHandler
from libs.config import Settings
from qa.repositories.redis_qa_session import RedisQASession
from libs.services.claude_process_manager import ClaudeProcessManager
from qa.services.qa_tab_service import QATabService


class QAProvider(Provider):
    @provide(scope=Scope.APP)
    def process_manager(self, settings: Settings) -> ClaudeProcessManager:
        return ClaudeProcessManager(cwd=settings.qa_project_path)

    @provide(scope=Scope.APP)
    def qa_session(self, r: redis.Redis) -> RedisQASession:
        return RedisQASession(r)

    @provide(scope=Scope.APP)
    def qa_tab_service(
        self,
        process_manager: ClaudeProcessManager,
        qa_session: RedisQASession,
    ) -> AnyOf[QATabService, QATabHandler]:
        return QATabService(
            process_manager=process_manager,
            qa_session=qa_session,
        )
