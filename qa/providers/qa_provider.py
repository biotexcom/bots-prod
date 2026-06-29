from __future__ import annotations

import redis.asyncio as redis
from dishka import AnyOf, Provider, Scope, provide

from call_bot.services.protocols import QATabHandler
from libs.core.config import Settings
from libs.llm.engine.claude_process_manager import MODEL_OPUS, ClaudeProcessManager
from libs.llm.engine.redis_session_store import RedisSessionStore
from qa.repositories.redis_qa_session import RedisQASession
from qa.services.qa_tab_service import QATabService


class QAProvider(Provider):
    @provide(scope=Scope.APP)
    def process_manager(
        self, settings: Settings, r: redis.Redis
    ) -> ClaudeProcessManager:
        # Обзвон knowledge ships as Claude Code Skills, so the assistant MUST be
        # able to call the Skill tool (specs-index → topic skill → answer). Enable
        # only Skill (settings.json still denies Read/Bash/etc) and drop the turn
        # cap so the multi-step Skills flow can finish.
        return ClaudeProcessManager(
            cwd=settings.qa_project_path,
            max_turns=None,
            tools="Skill",
            model=MODEL_OPUS,
            session_store=RedisSessionStore(r, surface="qa"),
        )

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
