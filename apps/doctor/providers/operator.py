"""Doctor-operator DI (ф5 §4.3) — a DISTINCT `ClaudeProcessManager` key.

The silent-observer brain that runs inside a girl's topic in a doctor's group
(f7): it recognizes final decisions, relays manager↔doctor content and answers
direct asks — recording through `record_response`/`record_decision`, raising
relays through `propose_relay`, deep-reading stored files via `read_case_file`.
STATE/HISTORY are rebuilt from the DB at the first turn; the live interrogation
resumes through the Redis session store (namespace "doctor", keyed by the
dialog's case id) — the engine is process-per-question, so resume happens ONLY
via a store (ф5а §4.4). RU output, own concurrency pool (DI §15).
Auto-discovered — zero edits elsewhere.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from libs.core.config import Settings
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.engine.claude_pool import DoctorOperatorPool
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.normalizer_surface import (
    SURFACES,
    build_doctor_operator_config,
    register_surface,
)
from libs.llm.engine.redis_session_store import RedisSessionStore
from libs.llm.hooks.claim_guard import ClaimGuard, ToolClaim
from libs.models.enums import Surface


class DoctorOperatorProcessManager(ClaudeProcessManager):
    """Distinct Dishka key (DI §15 — one subclass per surface manager)."""


def doctor_claim_guard() -> ClaimGuard:
    """The relay silent-drop seatbelt (f8b diagnostic, probes 06/15/16a):
    `[[SILENT: proposal posted]]` is valid ONLY after a returned
    `propose_relay` call (brain CLAUDE.md contract, drift-locked in
    tests/apps/doctor/providers/test_operator_claim_guard.py). A claim
    without the call is blocked once with the retry reason below; a repeat
    violation pages the error topic instead of dropping the hand-off
    silently."""
    return ClaimGuard(
        (
            ToolClaim(
                claim_substring="[[SILENT: proposal posted",
                required_tools=frozenset({"propose_relay"}),
                retry_reason=(
                    "Your reply claims a posted proposal ([[SILENT: proposal"
                    " posted]]), but no propose_relay call was made in this"
                    " turn — nothing was actually posted or delivered. If the"
                    " doctor handed something off or asked to send anything to"
                    " the manager or the lab, call propose_relay NOW with the"
                    " exact outgoing text; reply [[SILENT: proposal posted]]"
                    " only after the call returns. If no relay is needed,"
                    " reply with a silent pass stating the real reason"
                    " instead of claiming a posted proposal."
                ),
                alert_event="doctor_claim_without_tool_call",
            ),
        ),
        surface="doctor",
    )


class DoctorOperatorProvider(Provider):
    @provide(scope=Scope.APP)
    async def operator_manager(
        self,
        settings: Settings,
        operator_pool: DoctorOperatorPool,
        recorder: DialogRecorder,
        redis: Redis,
    ) -> AsyncIterator[DoctorOperatorProcessManager]:
        brain_dir = settings.doctor_operator_project_path
        if not brain_dir:
            # Fail loudly at resolution (cf. LabDialogProvider) — an empty cwd
            # would silently run the CLI outside the doctor brain.
            raise ValueError(
                "doctor_operator_project_path is empty — set "
                "DOCTOR_OPERATOR_PROJECT_PATH to the doctor-operator brain bundle"
            )
        import apps.doctor.mcp_tools
        import apps.doctor.mcp_tools_decision
        import apps.doctor.mcp_tools_donor
        import apps.doctor.mcp_tools_observer  # noqa: F401 — registers propose_relay + read_case_file (f7)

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
            # ф5а D6: the doctor holds session memory now (namespace "doctor",
            # keyed by the dialog's case id) — resume across turns of one
            # interrogation happens ONLY via the store (process-per-question).
            session_store=RedisSessionStore(redis, surface="doctor"),
            pool=cfg.pool,
            recorder=recorder,
            surface=Surface.DOCTOR_OPERATOR,
            hooks=doctor_claim_guard().hooks(),
            # The claim-guard retry replays tool-call + reply INSIDE the same
            # turn — the default cap (3) can cut the cured call short; 5 gives
            # the one-retry loop headroom (belt-proven 2026-07-21).
            max_turns=5,
        )
        yield manager
        await manager.stop_all()
