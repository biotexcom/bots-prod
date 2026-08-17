"""Doctor-operator DI (ф5 §4.3) — a DISTINCT `ClaudeProcessManager` key.

The silent-reader brain that runs inside a girl's topic in a doctor's group
(the no-button rework): it recognizes a rights holder's final decision and
records it at once through `record_response`/`record_decision`, deep-reading
stored files via `read_case_file`; nothing else — no confirm screens, no
relays. STATE/HISTORY are rebuilt from the DB at the first turn; the live
conversation resumes through the Redis session store (namespace "doctor",
keyed by the dialog's case id) — the engine is process-per-question, so resume
happens ONLY via a store (ф5а §4.4). RU output, own concurrency pool (DI §15).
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
    SelfReportCheck,
    ToolClaim,
)
from libs.models.enums import Surface


class DoctorOperatorProcessManager(ClaudeProcessManager):
    """Distinct Dishka key (DI §15 — one subclass per surface manager)."""


# fix-1 R1 — the retry reasons the seatbelt replays (Execute never authors
# brain-facing wording lightly; reworked with the no-button flow).
_RECORD_TOOLS = frozenset({"record_response", "record_decision"})

_NARRATION_RETRY = (
    "Your reply NARRATES a recording tool call as text, but no real"
    " record_response / record_decision call was made this turn — a narrated"
    " call records nothing. Call the tool NOW with the decision's real"
    " arguments, or reply without pretending a call happened."
)


def doctor_claim_guard() -> ClaimGuard:
    """The said-vs-done seatbelt, fully language-free (owner 2026-08-18).

    A belt compares MACHINE facts, never natural-language words: the brain's
    `[[SELF:]]` line states `"recorded"` (verdict/decision/none) and the hook
    holds it against the turn's real recording calls, both directions — the
    naked claim AND the silent under-report, in any reply language. The two
    narration shapes below stay because their triggers are code tokens, not
    words. The fix-1 Russian word lists (claim stems, excuse phrases) are
    deleted — a word list is brittle, language-bound and grows forever. A
    violation is blocked once with its retry reason; a repeat pages the error
    topic instead of dropping the decision silently."""
    return ClaimGuard(
        (
            # fix-1 F2-13: the NARRATED call — the reply describes a recording
            # call as prose while none was made. Each trigger is a CODE token
            # (grill §5.4), not a natural-language word.
            ToolClaim(
                claim_substring="[calling record_",
                required_tools=_RECORD_TOOLS,
                retry_reason=_NARRATION_RETRY,
                alert_event="doctor_tool_call_narrated",
            ),
            ToolClaim(
                claim_substring='<invoke name="record_',
                required_tools=_RECORD_TOOLS,
                retry_reason=_NARRATION_RETRY,
                alert_event="doctor_tool_call_narrated",
            ),
        ),
        surface="doctor",
        # fix-1 F2-22's Russian excuse word-list is DELETED (owner 2026-08-18:
        # no natural-language word lists in a belt) — the said-vs-done floor
        # is the `recorded` machine-fact comparison below, which catches the
        # same lie in any language.
        # owner 2026-07-28: the self-report belt. The brain states FACTS about
        # the INPUT on every reply; the duty follows from the fact by rule, so
        # this is a plain comparison — no Stop-time judgment.
        self_check=SelfReportCheck(
            # No transport exists from this room (the relay hand is deleted) —
            # the reply itself is the only discharge (the lab precedent), and
            # the brain reports travels_out as [] because nothing travels.
            relay_by_reply=True,
            # Owner 2026-08-18 — the universal said-vs-done belt: the brain
            # states the RECORDED fact in machine form and the hook compares
            # it with the turn's real calls, both directions, in any language.
            record_tools=_RECORD_TOOLS,
            record_claim_retry_reason=(
                "Your [[SELF:]] line claims recorded={claimed}, but no"
                " record_response / record_decision call was made this turn —"
                " nothing was actually recorded. Call the right tool NOW with"
                " the decision's real arguments and then close; if nothing was"
                " decided, correct the report to recorded: none and reply"
                " without claiming a recording."
            ),
            record_underreport_retry_reason=(
                "This turn MADE a recording call, but your [[SELF:]] line says"
                " recorded: none — the room would not learn what happened."
                " Correct the report to the recording you made (verdict or"
                " decision) and close with the one-line acknowledgement."
            ),
            missing_retry_reason=(
                "Your reply has no [[SELF: …]] line. Every reply ends with one,"
                " as the last marker line:"
                ' [[SELF: {"rests_on": [<the #ids from THIS INPUT whose words'
                ' your answer is built on>], "travels_out": [<the #ids whose'
                " content is addressed to someone outside this room>],"
                ' "recorded": "<verdict|decision|none — which recording this'
                ' reply made>"}]].'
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
                " OUTSIDE this room — but nothing travels from this room: no"
                " transport exists, people write to each other directly."
                " Correct your [[SELF:]] report to travels_out: [] and finish."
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
        import apps.doctor.mcp_tools_observer  # noqa: F401 — registers read_case_file (f7)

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
