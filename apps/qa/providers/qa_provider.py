from __future__ import annotations

import redis.asyncio as redis
from dishka import AnyOf, Provider, Scope, provide

from apps.call_bot.services.protocols import QATabHandler
from apps.qa.repositories.redis_qa_session import RedisQASession
from apps.qa.services.qa_tab_service import QATabService
from libs.core.config import Settings
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.engine.claude_process_manager import (
    DENY_ALL_FS,
    MODEL_OPUS,
    ClaudeProcessManager,
)
from libs.llm.engine.redis_session_store import RedisSessionStore
from libs.models.enums import Surface


class QAProvider(Provider):
    @provide(scope=Scope.APP)
    def process_manager(
        self, settings: Settings, r: redis.Redis, recorder: DialogRecorder
    ) -> ClaudeProcessManager:
        # Manager knowledge ships as Claude Code Skills, one LOCAL PLUGIN per
        # project (auto-namespaced <proj>:<feature>). The assistant brain is
        # injected as system_prompt with setting_sources=[] (disk isolation), the
        # Skill tool is enabled, `skills="all"` exposes every plugin skill, and the
        # deny list reproduces the old settings.json. No turn cap — the multi-step
        # Skills flow needs the room.
        brain_dir = settings.qa_project_path
        skills_roots = tuple(
            f"{brain_dir}/{proj}"
            for proj in ("call", "potential", "qa", "webapp", "ad_telegram", "lab")
        )
        return ClaudeProcessManager(
            cwd=brain_dir,
            brain_dir=brain_dir,
            skills_roots=skills_roots,
            disallowed_tools=DENY_ALL_FS,
            # §4.23-H item 2: the assistant answers Uzbek managers in Uzbek —
            # it carries the shared Latin-script rule like every Uzbek-writing
            # surface (the belt does not cover QA; pinned by the equality test).
            common=(str(settings.ai_root / "common/rules/uzbek-latin.md"),),
            max_turns=None,
            tools="Skill",
            model=MODEL_OPUS,
            session_store=RedisSessionStore(r, surface="qa"),
            recorder=recorder,
            surface=Surface.QA,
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
