"""Lab Q&A composer DI (1d C5) — a DISTINCT `ClaudeProcessManager` key.

Unlike the memory-less intake operator, the composer keeps per-topic session
memory (`RedisSessionStore(surface="lab")` — the dialog's own continuity) and
runs on the SAME `LabOperatorPool` (the dialog never calls `read_file`, so no
nested-acquire deadlock; DI §15). Same lab-operator brain bundle + common
paths incl. `dialog-output.md`. Auto-discovered — zero edits elsewhere.
"""

from __future__ import annotations

from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from libs.core.config import Settings
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.engine.claude_pool import LabOperatorPool
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.normalizer_surface import build_lab_operator_config
from libs.llm.engine.redis_session_store import RedisSessionStore
from libs.models.enums import Surface


class LabDialogProcessManager(ClaudeProcessManager):
    """Distinct Dishka key for the composer (DI §15 — one subclass per
    surface manager; the intake operator manager stays untouched)."""


class LabDialogProvider(Provider):
    @provide(scope=Scope.APP)
    def dialog_manager(
        self,
        settings: Settings,
        redis: Redis,
        operator_pool: LabOperatorPool,
        recorder: DialogRecorder,
    ) -> LabDialogProcessManager:
        brain_dir = settings.lab_operator_project_path
        if not brain_dir:
            # Fail loudly at resolution (cf. LabIntakeProvider) — an empty cwd
            # would silently run the CLI outside the operator brain.
            raise ValueError(
                "lab_operator_project_path is empty — set "
                "LAB_OPERATOR_PROJECT_PATH to the lab-operator brain bundle"
            )
        cfg = build_lab_operator_config(
            brain_dir=brain_dir,
            operator_pool=operator_pool,
            common_paths=(
                str(settings.ai_root / "common/rules/messaging.md"),
                str(settings.ai_root / "common/rules/conductor.md"),
                str(settings.ai_root / "common/rules/dialog-output.md"),
                str(settings.ai_root / "common/rules/uzbek-latin.md"),  # ф1 §4.23-B1
            ),
        )
        return LabDialogProcessManager(
            cwd=cfg.brain_dir,
            brain_dir=cfg.brain_dir,
            common=cfg.common,
            disallowed_tools=cfg.disallowed_tools,
            tools=cfg.tools,
            model=cfg.model,
            session_store=RedisSessionStore(redis, surface="lab"),
            pool=cfg.pool,
            recorder=recorder,
            surface=Surface.LAB_OPERATOR,
        )
