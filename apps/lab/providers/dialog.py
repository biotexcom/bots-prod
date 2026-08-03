"""Lab Q&A composer DI (1d C5) — a DISTINCT `ClaudeProcessManager` key.

Unlike the memory-less intake operator, the composer keeps per-topic session
memory (`RedisSessionStore(surface="lab")` — the dialog's own continuity) and
runs on the SAME `LabOperatorPool` (the dialog never calls `read_file`, so no
nested-acquire deadlock; DI §15). Same lab-operator brain bundle + common
paths incl. `dialog-output.md`. Auto-discovered — zero edits elsewhere.
"""

from __future__ import annotations

from contextvars import ContextVar

from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from libs.core.config import Settings
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.engine.claude_pool import LabOperatorPool
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.normalizer_surface import build_lab_operator_config
from libs.llm.engine.redis_session_store import RedisSessionStore
from libs.llm.hooks.claim_guard import (
    ClaimGuard,
    OpenQuestion,
    RelayDutyCheck,
    SelfReportCheck,
)
from libs.models.enums import Surface


class LabDialogProcessManager(ClaudeProcessManager):
    """Distinct Dishka key for the composer (DI §15 — one subclass per
    surface manager; the intake operator manager stays untouched)."""


# lab-one §4.6: the runner stamps the room's unanswered manager question here
# immediately before the turn, and the Stop hook below reads it back. Proven at
# Execute (T10 step 0 probe): a ContextVar set by the caller IS visible inside
# the hook callback, so the check runs INSIDE the turn and can still redo it.
LAB_OPEN_QUESTION: ContextVar[OpenQuestion | None] = ContextVar(
    "LAB_OPEN_QUESTION", default=None
)


def lab_self_report_guard() -> ClaimGuard:
    """The lab room's ONLY seatbelt (owner 2026-07-28) — it had none at all.

    C13/F2-49 is the proven disease here: an answer meant for the manager is
    read as staff chatter and dies as a silent pass. The lab raises an outgoing
    message by SHOWING THE CONFIRM (there is no relay tool on this surface), so
    a `travels_out` id is discharged by a confirm, not by a call.
    """
    return ClaimGuard(
        (),
        surface="lab",
        relay_duty=RelayDutyCheck(
            open_question_var=LAB_OPEN_QUESTION,
            silent_retry_reason=(
                "The manager's question {ids} is still open, and you reported"
                " that this reply rests on it — but the answer never leaves this"
                " room, so she never gets it. Raise the confirm with the"
                " outgoing answer instead. If you misread and this reply is not"
                " her answer, correct your [[SELF:]] report."
            ),
            anchor_retry_reason=(
                "You are answering the manager's open question {ids}, but this"
                " reply carries no [[REPLY: …]] line naming it — she cannot tell"
                " which question you answered. Anchor it to the message you are"
                " answering."
            ),
            # The literal JSON braces are DOUBLED — this string goes through
            # `str.format(ids=…)`, where a bare `{"kind"` is a field reference
            # and raises KeyError at block time (caught at Execute).
            kind_retry_reason=(
                "You are answering the manager's open question {ids}, so the"
                " answer travels to HER: the confirm's [[FACTS:]] must be a"
                ' relay_out addressed to the manager ({{"kind": "relay_out",'
                ' "recipient": "manager", …}}).'
            ),
            alert_event="lab_relay_duty_unbacked",
        ),
        self_check=SelfReportCheck(
            relay_by_confirm=True,
            missing_retry_reason=(
                "Your reply has no [[SELF: …]] line. Every reply ends with one,"
                " as the last marker line before [[CONFIRM]] when there is one:"
                ' [[SELF: {"rests_on": [<the #ids from THIS INPUT your reply is'
                ' about>], "travels_out": [<the #ids whose words must leave this'
                " room>]}]]. Answer from the INPUT, not from what you have"
                " written. Use an empty list when there are none."
            ),
            anchor_retry_reason=(
                "You reported that your reply is about #{mid} alone, and a reply"
                " about one message is anchored to it — but this reply carries no"
                " [[REPLY: #{mid}]] line. Either add that anchor, or correct your"
                " [[SELF:]] report if the reply really covers several messages."
            ),
            relay_retry_reason=(
                "You reported that the words of {ids} must leave this room, yet"
                " this reply is a silent pass — so they reach nobody. Show the"
                " confirm with the outgoing text instead. If you misread and the"
                " words stay between staff, correct your [[SELF:]] report."
            ),
            shape_retry_reason=(
                "Your [[SELF:]] report carries {entries} where a MESSAGE id is"
                " expected. Each id is a plain number from a `[HH:MM #id]` line of"
                " THIS INPUT — bare, no `#`, no quotes: [1234, 5678]. A FILE marker"
                " id (f19) is not a message id; a file belongs in the report only"
                " through the message that carried it. Fix the line and finish."
            ),
            synthesis_retry_reason=(
                "You anchored this reply with [[REPLY:]], yet your [[SELF:]]"
                " report says it is about {ids} — not about that one line"
                " alone. An anchored reply is ABOUT one message, and rests_on"
                " names exactly it; anything else goes out PLAIN, with no"
                " anchor. Drop the anchor, or correct your [[SELF:]] report if"
                " the reply really is about that single message."
            ),
            alert_event="lab_self_report_unbacked",
        ),
    )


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
                # owner 2026-07-28: the self-report duty is shared by every
                # GROUP surface — one home, not a copy per bundle.
                str(settings.ai_root / "common/rules/self-report.md"),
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
            hooks=lab_self_report_guard().hooks(),
            # The one-retry loop replays the reply INSIDE the turn; the manager
            # default of 3 can cut a cured answer short (doctor precedent).
            # D9: compose ≤2 + 2 belt redos + margin 2. The one-retry loop
            # replays the reply INSIDE the turn, and the lab now carries TWO
            # blocking belts (self-report + relay duty), so the manager default
            # of 3 — and even the previous 5 — can cut a cured answer short.
            max_turns=6,
        )
