"""Doctor-operator DI (ф5 §4.3) — a DISTINCT `ClaudeProcessManager` key.

The brain that runs inside a girl's topic in a doctor's group: it interrogates
the doctor to a complete verdict and records it through `record_response`.
Memory-less (STATE/HISTORY are rebuilt from the DB at the first turn — the live
interrogation rides the process itself), RU output, own concurrency pool
(DI §15). Auto-discovered — zero edits elsewhere.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide

from libs.core.config import Settings
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.engine.claude_pool import DoctorOperatorPool
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.normalizer_surface import (
    SURFACES,
    build_doctor_operator_config,
    register_surface,
)
from libs.models.enums import Surface


class DoctorOperatorProcessManager(ClaudeProcessManager):
    """Distinct Dishka key (DI §15 — one subclass per surface manager)."""


class DoctorOperatorProvider(Provider):
    @provide(scope=Scope.APP)
    async def operator_manager(
        self,
        settings: Settings,
        operator_pool: DoctorOperatorPool,
        recorder: DialogRecorder,
    ) -> AsyncIterator[DoctorOperatorProcessManager]:
        brain_dir = settings.doctor_operator_project_path
        if not brain_dir:
            # Fail loudly at resolution (cf. LabDialogProvider) — an empty cwd
            # would silently run the CLI outside the doctor brain.
            raise ValueError(
                "doctor_operator_project_path is empty — set "
                "DOCTOR_OPERATOR_PROJECT_PATH to the doctor-operator brain bundle"
            )
        import apps.doctor.mcp_tools  # noqa: F401 — registers record_response
        cfg = build_doctor_operator_config(
            brain_dir=brain_dir,
            operator_pool=operator_pool,
            common_paths=(
                str(settings.ai_root / "common/rules/messaging.md"),
                str(settings.ai_root / "common/rules/conductor.md"),
                str(settings.ai_root / "common/rules/dialog-output.md"),
                # RU surface — deliberately NO uzbek-latin.md (design §4.2); the
                # one Uzbek output (plan[].text_uz) is code-guarded inside
                # record_response instead.
                str(settings.ai_root / "common/rules/refusal-tone.md"),
            ),
        )
        if Surface.DOCTOR_OPERATOR not in SURFACES:
            register_surface(cfg)
        manager = DoctorOperatorProcessManager(
            cwd=cfg.brain_dir,
            brain_dir=cfg.brain_dir,
            common=cfg.common,
            disallowed_tools=cfg.disallowed_tools,
            tools=cfg.tools,
            model=cfg.model,
            session_store=None,  # memory-less — design §4.3
            pool=cfg.pool,
            recorder=recorder,
            surface=Surface.DOCTOR_OPERATOR,
        )
        yield manager
        await manager.stop_all()
