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
from libs.llm.hooks.claim_guard import (
    ClaimGuard,
    ExcuseClaim,
    SelfReportCheck,
    ToolClaim,
)
from libs.models.enums import Surface


class DoctorOperatorProcessManager(ClaudeProcessManager):
    """Distinct Dishka key (DI §15 — one subclass per surface manager)."""


# fix-1 R1 — the two retry reasons, verbatim from the plan (Execute never
# authors brain-facing wording).
_NARRATION_RETRY = (
    "Your reply NARRATES a propose_relay call as text, but no real"
    " propose_relay call was made this turn — a narrated call delivers"
    " nothing. Call propose_relay NOW with the exact outgoing text, or reply"
    " without pretending a call happened."
)

_EXCUSE_RETRY = (
    "Your reply blames a tool («инструмент недоступен» / «не получилось"
    " отправить»), but you made ZERO tool calls this turn — you cannot see"
    " the infrastructure, so never diagnose it. Call the tool you need NOW"
    " (e.g. propose_relay with the exact outgoing text); if you truly cannot"
    " proceed, say what exactly is unclear instead of blaming a tool."
)


def doctor_claim_guard() -> ClaimGuard:
    """The said-vs-done seatbelt — THREE shapes of the same lie: the naked
    claim, the narrated call, the invented excuse (F2-13/F2-22, both
    live-proven 2026-07-21/22).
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
            # fix-1 F2-13: the NARRATED call — the reply describes a
            # propose_relay call as prose while none was made. Each pattern
            # NAMES the real tool (grill §5.4).
            ToolClaim(
                claim_substring="[calling propose_relay",
                required_tools=frozenset({"propose_relay"}),
                retry_reason=_NARRATION_RETRY,
                alert_event="doctor_tool_call_narrated",
            ),
            ToolClaim(
                claim_substring='<invoke name="propose_relay"',
                required_tools=frozenset({"propose_relay"}),
                retry_reason=_NARRATION_RETRY,
                alert_event="doctor_tool_call_narrated",
            ),
        ),
        surface="doctor",
        # fix-1 F2-22: the INVENTED excuse — the reply blames a tool while the
        # turn made ZERO tool calls. The brain cannot see infrastructure.
        excuse_claims=(
            ExcuseClaim(
                substrings=("инструмент", "недоступен"),
                retry_reason=_EXCUSE_RETRY,
                alert_event="doctor_tool_excuse_without_attempt",
            ),
            ExcuseClaim(
                substrings=("не получилось отправить",),
                retry_reason=_EXCUSE_RETRY,
                alert_event="doctor_tool_excuse_without_attempt",
            ),
        ),
        # owner 2026-07-28: the self-report belt. The brain states two FACTS
        # about the INPUT on every reply; the duty follows from the fact by
        # rule, so this is a plain comparison — no Stop-time judgment.
        self_check=SelfReportCheck(
            relay_tools=frozenset({"propose_relay"}),
            missing_retry_reason=(
                "Your reply has no [[SELF: …]] line. Every reply ends with one,"
                " as the last marker line before [[CONFIRM]] when there is one:"
                ' [[SELF: {"rests_on": [<the #ids from THIS INPUT whose words'
                ' your answer is built on>], "travels_out": [<the #ids whose'
                " content is addressed to someone outside this room>]}]]."
                " Answer from the INPUT, not from what you have written. Use"
                " an empty list when there are none. Add the line and finish."
            ),
            anchor_retry_reason=(
                "You reported that your answer rests on #{mid} alone, and on a"
                " single line the reply is anchored to it — but this reply"
                " carries no [[REPLY: #{mid}]] line. Either add that anchor, or"
                " correct your [[SELF:]] report if the answer really draws on"
                " several messages (then it goes out plain, with no anchor)."
            ),
            relay_retry_reason=(
                "You reported that the content of {ids} is addressed to someone"
                " OUTSIDE this room, yet this turn made no propose_relay call —"
                " so those words reach nobody. Raise the relay now with the"
                " exact outgoing text, beside whatever else this turn"
                " produced. If you misread and nothing travels outside, correct"
                " your [[SELF:]] report instead."
            ),
            shape_retry_reason=(
                "Your [[SELF:]] report carries {entries} where a MESSAGE id is"
                " expected. Each id is a plain number from a `[HH:MM #id]` line of"
                " THIS INPUT — bare, no `#`, no quotes: [1234, 5678]. A FILE marker"
                " id (f19) is not a message id; a file belongs in the report only"
                " through the message that carried it. Fix the line and finish."
            ),
            selftalk_retry_reason=(
                "Your reply carries «{run}…» — that is you thinking out loud, in"
                " English, inside the text a Russian-speaking doctor reads. Work"
                " it out before you answer: the reply carries the answer only."
                " Rewrite it without the aside, in Russian."
            ),
            synthesis_retry_reason=(
                "You anchored this reply with [[REPLY:]], yet your [[SELF:]]"
                " report says it rests on {ids} — not on that one line alone."
                " An anchored reply is ABOUT one message, and rests_on names"
                " exactly it; anything else goes out PLAIN, with no anchor."
                " Drop the anchor, or correct your [[SELF:]] report if the"
                " answer really rests on that single message."
            ),
            alert_event="doctor_self_report_unbacked",
        ),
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
                # owner 2026-07-28: the self-report duty is shared by every
                # GROUP surface — one home, not a copy per bundle.
                str(settings.ai_root / "common/rules/self-report.md"),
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
