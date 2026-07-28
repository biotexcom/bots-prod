"""Claimed-action seatbelt for brain surfaces (the relay silent-drop belt).

A brain can CLAIM a silent action in its final text — e.g. the doctor
observer's `[[SILENT: proposal posted]]` — without having made the tool call
that actually performs it: the reply reads as success while nothing was
posted or delivered (the f8b relay silent-drop, probes 06/15/16a). The code
side knows both halves of the contradiction: what the brain wrote (the Stop
hook's final text) and which tools it called this turn (PostToolUse). This
guard wires that check INTO the turn via SDK hooks:

- a violating Stop is blocked ONCE with a retry reason — the brain finishes
  the SAME turn with its context hot and (normally) makes the call;
- a repeat violation is let through LOUDLY — `logger.error` with the
  surface's own alert event, so the error topic pages a developer instead
  of a silent drop;
- the CLI's `stop_hook_active` flag caps the loop at exactly one retry.

The guard is surface-agnostic: each surface's provider supplies its own
`ToolClaim` map and passes `guard.hooks()` to its `ClaudeProcessManager`.
The SELF-REPORT check (owner 2026-07-28) extends the same idea to duties that
had NO said half at all — the reply anchor and the relay COLLAPSE form. The
brain states two facts up front on every reply, in a `[[SELF: {…}]]` line:
which INPUT ids its answer is built on, and which ids carry content addressed
outside the room. Both are facts about the INPUT, not opinions about its own
work — asking a model afterwards «should you have anchored?» invites a defence
(«I judged it unnecessary»), while a fact stated before anyone could check
leaves nothing to rationalise. The duty then follows from the fact by RULE, so
this guard only compares — no judgment at Stop time.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import structlog
from claude_agent_sdk import HookMatcher

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from claude_agent_sdk.types import HookEvent, SyncHookJSONOutput

logger = structlog.get_logger(__name__)

# The guard keys per-turn tool calls by session_id; sessions vanish on their
# Stop, so this cap only bounds pathological never-stopping accumulation.
_MAX_TRACKED_SESSIONS = 512


@dataclass(frozen=True, slots=True, kw_only=True)
class ToolClaim:
    """One 'said it did X' claim and the tool calls that prove X happened."""

    claim_substring: str
    required_tools: frozenset[str]
    retry_reason: str
    alert_event: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ExcuseClaim:
    """A fabricated unavailability EXCUSE (F2-22): the reply blames a tool
    while the turn made ZERO tool calls — the brain cannot see infra, so the
    complaint is invented. ALL `substrings` must appear (casefolded)."""

    substrings: tuple[str, ...]
    retry_reason: str
    alert_event: str


@dataclass(frozen=True, slots=True, kw_only=True)
class SelfReportCheck:
    """The brain's own `[[SELF: …]]` facts vs what its reply actually did.

    `relay_tools` are the calls that DISCHARGE a `travels_out` id (the surface's
    relay/deliver tools). Each retry reason quotes the brain's OWN report back
    at it — never a leading question.
    """

    # How a `travels_out` id is DISCHARGED. The doctor raises a relay by CALLING
    # a tool, so his set names it. The lab has no such call — there the confirm
    # screen IS the outgoing message ("no other proposal markers on this
    # surface"), so it discharges by raising a confirm instead of a silent pass.
    relay_tools: frozenset[str] = frozenset()
    relay_by_confirm: bool = False
    # Only for a surface whose OUTPUT language is not latin-scripted (the doctor
    # answers in Russian). The lab writes Uzbek in Latin — there this check
    # cannot exist, and asking for it would red every correct reply.
    selftalk_retry_reason: str = ""
    missing_retry_reason: str
    shape_retry_reason: str
    anchor_retry_reason: str
    synthesis_retry_reason: str
    relay_retry_reason: str
    alert_event: str


def _ids(value: object) -> tuple[tuple[int, ...], tuple[str, ...]]:
    """Split a self-report field into (parsed ids, unparseable entries).

    `123` and `"#123"` both parse — the brain writes both shapes live. Anything
    else (a FILE id like `"f19"`, prose) is returned as REJECTED rather than
    silently dropped: swallowing it would quietly disarm the duty it feeds.
    """
    if not isinstance(value, list):
        return (), ()
    good: list[int] = []
    bad: list[str] = []
    for item in value:
        try:
            good.append(int(str(item).lstrip("#")))
        except (TypeError, ValueError):
            bad.append(str(item))
    return tuple(good), tuple(bad)


def _read_self_report(
    check: SelfReportCheck, text: str
) -> tuple[tuple[int, ...], tuple[int, ...]] | _Violation:
    """The two reported id lists, or the violation that stopped us reading them.

    Everything here is about the REPORT itself — missing, unparseable, or naming
    something that is not a message id. Nothing about what the reply did.
    """
    import json

    from libs.flows.brain_markers import split_self_line

    _, raw = split_self_line(text)
    if raw is None:
        return (
            check.missing_retry_reason,
            check.alert_event,
            "[[SELF:]] missing",
            None,
        )
    try:
        report = json.loads(raw)
    except ValueError:
        return (
            check.missing_retry_reason,
            check.alert_event,
            "[[SELF:]] bad json",
            None,
        )
    if not isinstance(report, dict):
        return (
            check.missing_retry_reason,
            check.alert_event,
            "[[SELF:]] bad shape",
            None,
        )
    rests_on, bad_rests = _ids(report.get("rests_on"))
    travels_out, bad_travels = _ids(report.get("travels_out"))
    if bad_rests or bad_travels:
        entries = ", ".join(f"«{b}»" for b in (*bad_rests, *bad_travels))
        return (
            check.shape_retry_reason.format(entries=entries),
            check.alert_event,
            f"[[SELF:]] unparseable ids {entries}",
            None,
        )
    return rests_on, travels_out


def _anchor_violation(
    check: SelfReportCheck, text: str, rests_on: tuple[int, ...]
) -> _Violation | None:
    """The anchor duty, BOTH ways — the rule forbids a missing anchor on one id
    and an anchor on a synthesis, so the belt checks both (the second direction
    slipped through live on 2026-07-28).

    A silent pass POSTS nothing, so no anchor can hang on it; demanding one
    there would be a duty the surface cannot discharge (caught by its own unit
    test, not by reasoning).
    """
    from libs.flows.brain_markers import REPLY_PREFIX, SILENT_PREFIX

    if SILENT_PREFIX in text:
        return None
    anchored = REPLY_PREFIX in text
    if len(rests_on) > 1 and anchored:
        return (
            check.synthesis_retry_reason.format(
                ids=", ".join(f"#{i}" for i in rests_on)
            ),
            check.alert_event,
            f"rests_on={rests_on} WITH an anchor",
            None,
        )
    if len(rests_on) == 1 and not anchored:
        return (
            check.anchor_retry_reason.format(mid=rests_on[0]),
            check.alert_event,
            f"rests_on=#{rests_on[0]} without an anchor",
            None,
        )
    return None


def _selftalk_violation(check: SelfReportCheck, text: str) -> _Violation | None:
    """Deliberation reaching a human line. Only for a surface whose output is
    not latin-scripted — see `SelfReportCheck.selftalk_retry_reason`."""
    from libs.flows.brain_markers import parse_reply_markers

    if not check.selftalk_retry_reason:
        return None
    run = _selftalk_run(parse_reply_markers(text).body)
    if not run:
        return None
    return (
        check.selftalk_retry_reason.format(run=run),
        check.alert_event,
        f"self-talk in the body: «{run}…»",
        None,
    )


def _self_report_violation(
    check: SelfReportCheck | None, text: str, calls: set[str]
) -> _Violation | None:
    """Compare the brain's stated facts with what the reply actually did.

    Read the report, then hold each duty against it: deliberation in the body ·
    the anchor, both ways · words the reply itself says must leave the room but
    that no relay carried (the collapse form the tool-call belt cannot see).
    """
    if check is None:
        return None
    facts = _read_self_report(check, text)
    if not isinstance(facts[0], tuple):  # a _Violation, not the two id lists
        return facts
    rests_on, travels_out = facts
    if (talk := _selftalk_violation(check, text)) is not None:
        return talk
    if (anchor := _anchor_violation(check, text, rests_on)) is not None:
        return anchor
    from libs.flows.brain_markers import parse_reply_markers

    discharged = (
        parse_reply_markers(text).is_confirm
        if check.relay_by_confirm
        else _satisfied(check.relay_tools, calls)
    )
    if travels_out and not discharged:
        return (
            check.relay_retry_reason.format(
                ids=", ".join(f"#{i}" for i in travels_out)
            ),
            check.alert_event,
            f"travels_out={travels_out} without a relay call",
            tuple(sorted(check.relay_tools)),
        )
    return None


# A run of this many latin words in a row inside a RUSSIAN-output body is
# self-talk, not content. Live case 2026-07-28: «Wait — I must ask only one
# question. Let me revise.» reached the doctor's chat. Drug and analysis names
# ride 1–3 latin words («Ferrum Lek 1 таб», «TSH»), so the floor sits above them.
_SELFTALK_RUN = 4
_LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z'’-]*")


def _selftalk_run(body: str) -> str:
    """The first run of >= `_SELFTALK_RUN` latin words in a row, or ""."""
    for line in body.splitlines():
        run: list[str] = []
        for token in line.split():
            word = _LATIN_WORD.fullmatch(token.strip(".,;:!?()«»\"'"))
            if word:
                run.append(word.group())
                if len(run) >= _SELFTALK_RUN:
                    return " ".join(run)
            else:
                run = []
    return ""


def _satisfied(required: frozenset[str], called: set[str]) -> bool:
    # MCP tools arrive namespaced (`mcp__<server>__<tool>`); configs name the
    # bare tool so a server rename can't silently disarm the guard.
    return any(
        name == req or name.endswith(f"__{req}") for req in required for name in called
    )


#: One matched violation: (retry_reason, alert_event, claim_label,
#: required_tools) — the last is None for an excuse (nothing was required).
type _Violation = tuple[str, str, str, tuple[str, ...] | None]


def _violated_claim(
    claims: Sequence[ToolClaim], text: str, calls: set[str]
) -> _Violation | None:
    """First claim whose substring appears in `text` without its proving tool
    call."""
    claim = next(
        (
            c
            for c in claims
            if c.claim_substring in text and not _satisfied(c.required_tools, calls)
        ),
        None,
    )
    if claim is None:
        return None
    return (
        claim.retry_reason,
        claim.alert_event,
        claim.claim_substring,
        tuple(sorted(claim.required_tools)),
    )


def _invented_excuse(
    excuses: Sequence[ExcuseClaim], text: str, calls: set[str]
) -> _Violation | None:
    """F2-22: an unavailability excuse invented on a turn with ZERO tool
    calls — the brain cannot see infra, so the complaint is invented."""
    if calls:
        return None
    low = text.casefold()
    excuse = next(
        (e for e in excuses if all(s.casefold() in low for s in e.substrings)),
        None,
    )
    if excuse is None:
        return None
    return excuse.retry_reason, excuse.alert_event, " + ".join(excuse.substrings), None


class ClaimGuard:
    """Builds the SDK hook pair enforcing claim ↔ tool-call consistency."""

    __slots__ = ("_called", "_claims", "_excuses", "_self_check", "_surface")

    def __init__(
        self,
        claims: Sequence[ToolClaim],
        *,
        surface: str,
        excuse_claims: Sequence[ExcuseClaim] = (),
        self_check: SelfReportCheck | None = None,
    ) -> None:
        self._claims = tuple(claims)
        self._excuses = tuple(excuse_claims)
        self._surface = surface
        # owner 2026-07-28: None = the surface has no self-report duty (its
        # replies carry no room ids), so nothing is demanded of it.
        self._self_check = self_check
        self._called: dict[str, set[str]] = {}

    def hooks(self) -> dict[HookEvent, list[HookMatcher]]:
        """The value for `ClaudeProcessManager(hooks=...)`."""
        return {
            "PostToolUse": [HookMatcher(hooks=[self.on_tool_use])],
            "Stop": [HookMatcher(hooks=[self.on_stop])],
        }

    async def on_tool_use(
        self,
        input_data: Mapping[str, Any],
        tool_use_id: str | None,
        context: Mapping[str, Any],
    ) -> SyncHookJSONOutput:
        """PostToolUse: record the turn's tool calls, keyed by session."""
        name = str(input_data.get("tool_name", ""))
        if not name:
            return {}
        session = str(input_data.get("session_id", ""))
        calls = self._called.get(session)
        if calls is None:
            if len(self._called) >= _MAX_TRACKED_SESSIONS:
                self._called.pop(next(iter(self._called)))
            calls = self._called[session] = set()
        calls.add(name)
        return {}

    async def on_stop(
        self,
        input_data: Mapping[str, Any],
        tool_use_id: str | None,
        context: Mapping[str, Any],
    ) -> SyncHookJSONOutput:
        """Stop: block ONCE on a claim without its tool call; page on repeat."""
        session = str(input_data.get("session_id", ""))
        text = input_data.get("last_assistant_message")
        if text is None:
            # CLI 2.1.216 sends the field; if a CLI upgrade drops it the guard
            # is silently disarmed — warn so the drift is visible in logs.
            logger.warning(
                "claim_guard_no_final_text",
                surface=self._surface,
                session_id=session,
            )
            self._called.pop(session, None)
            return {}
        calls = self._called.get(session, set())
        match = (
            _violated_claim(self._claims, text, calls)
            or _invented_excuse(self._excuses, text, calls)
            or _self_report_violation(self._self_check, text, calls)
        )
        if match is None:
            self._called.pop(session, None)
            return {}
        reason, alert, claim_label, required_tools = match
        if input_data.get("stop_hook_active"):
            # Already retried once and the claim is still unbacked — let the
            # turn end but page the developer (no silent drop, ever).
            logger.error(
                alert,
                surface=self._surface,
                session_id=session,
                claim=claim_label,
                required_tools=required_tools,
                tools_called=sorted(calls),
                final_text=text,
            )
            self._called.pop(session, None)
            return {}
        logger.info(
            "claim_guard_retry",
            surface=self._surface,
            session_id=session,
            claim=claim_label,
            tools_called=sorted(calls),
        )
        return {"decision": "block", "reason": reason}
