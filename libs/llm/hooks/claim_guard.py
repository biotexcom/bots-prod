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
- THIS GUARD reads the CLI's `stop_hook_active` flag to cap the loop at
  exactly one retry — the flag itself is informational; the CLI never stops
  the loop on its own (a hook that always blocks would loop until
  `max_turns`).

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

import json
import re
from contextvars import ContextVar
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import structlog
from claude_agent_sdk import HookMatcher

from libs.flows.brain_markers import (
    SILENT_PREFIX,
    parse_reply_markers,
    split_self_line,
    split_silent_line,
)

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
    # a tool, so his set names it. The lab has no such call — there the REPLY
    # itself IS the outgoing message (T41: it posts directly, with no confirm
    # screen and no button), so it discharges by SAYING something instead of
    # passing silently. Was `relay_by_confirm` until the screen was deleted; the
    # rename is the whole point, because the old name described a mechanism that
    # no longer exists and the old CHECK read a marker the brain no longer emits.
    relay_tools: frozenset[str] = frozenset()
    relay_by_reply: bool = False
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

    def __post_init__(self) -> None:
        # The two discharge mechanics are ALTERNATIVES, never a pair — a third
        # surface setting both would silently have `relay_by_reply` win and
        # its `relay_tools` ignored. The config backstop lives in the type
        # (the `DoctorVerdictRecord.__post_init__` precedent).
        if self.relay_tools and self.relay_by_reply:
            raise ValueError(
                "SelfReportCheck: relay_tools and relay_by_reply are "
                "mutually exclusive — a surface discharges travels_out ONE way"
            )


@dataclass(frozen=True, slots=True)
class OpenQuestion:
    """The unanswered manager message(s) standing in this room right now.

    `message_ids` are the topic message ids the questions were delivered as —
    the same ids the brain reports in `[[SELF:]] rests_on`, which is what makes
    "this reply answers the open question" a comparison rather than a judgment.
    """

    message_ids: frozenset[int]


@dataclass(frozen=True, slots=True, kw_only=True)
class RelayDutyCheck:
    """A question is OPEN and this reply answers it — the answer must ride a
    relay card, anchored, of kind relay_out→manager (lab-one §4.6).

    Only the MECHANICAL half is checked here: that the answer leaves the room
    at all, that it names which question it answers, and that it is addressed
    to the manager. Whether the WORDING is a good answer is not mechanizable
    and stays with the brain's judge grades (design §4.6).

    The trigger is deliberately narrow — it fires only when the ContextVar
    carries an open question AND the reply's own `[[SELF:]] rests_on` names one
    of its ids. Worst case is one wasted redo, never a blocked room.
    """

    open_question_var: ContextVar[OpenQuestion | None]
    silent_retry_reason: str
    anchor_retry_reason: str
    kind_retry_reason: str
    alert_event: str


@dataclass(frozen=True, slots=True, kw_only=True)
class CandidateCoverageCheck:
    """`search_identity` returned N candidates — every one must be COVERED by
    the end of the turn: linked, or answered about (lab-one §4.21, case C39).

    The live failure this makes impossible to repeat silently: a search returned
    four candidates, the brain spoke about three, and the fourth vanished with
    no identity event and no word to the manager. Nobody could see it.

    Coverage is read from what the turn DID, not from what the reply says —
    PostToolUse gives both the search's RESULT and every covering call's
    arguments, so this is a comparison, never a judgment."""

    search_tool: str = "search_identity"
    covering_tools: frozenset[str] = frozenset(
        {"link_by_passport", "record_identity_answer"}
    )
    # Where each covering tool names the candidate it covers.
    covering_arg_names: frozenset[str] = frozenset(
        {"linked_contact_id", "other_contact_id"}
    )
    retry_reason: str
    alert_event: str = "identity_candidate_dropped"


@dataclass(frozen=True, slots=True, kw_only=True)
class _Violation:
    """One matched violation. `required_tools` is None when nothing was
    required of the turn — an excuse, or any self-report violation."""

    retry_reason: str
    alert_event: str
    claim_label: str
    required_tools: tuple[str, ...] | None = None


def _ids(value: object) -> tuple[tuple[int, ...], tuple[str, ...]]:
    """Split a self-report field into (parsed ids, unparseable entries).

    `123` and `"#123"` both parse — the brain writes both shapes live. Anything
    else (a FILE id like `"f19"`, prose) is returned as REJECTED rather than
    silently dropped: swallowing it would quietly disarm the duty it feeds.
    """
    if not isinstance(value, list):
        # A wrong-shaped FIELD (`"rests_on": 712601`, null, prose) is rejected
        # like a bad entry — reading it as empty would be the same silent
        # disarm one level up.
        return (), (str(value),)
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

    def _bad_shape(shown: str, detail: str) -> _Violation:
        # The line EXISTS but its value is the wrong shape — the SHAPE reason,
        # not `missing_…`: telling the model «no [[SELF:]] line» when the line
        # is there steers the retry toward ADDING a second one.
        return _Violation(
            retry_reason=check.shape_retry_reason.format(entries=shown),
            alert_event=check.alert_event,
            claim_label=detail,
        )

    _, raw = split_self_line(text)
    if raw is None:
        return _Violation(
            retry_reason=check.missing_retry_reason,
            alert_event=check.alert_event,
            claim_label="[[SELF:]] missing",
        )
    try:
        report = json.loads(raw)
    except ValueError:
        return _bad_shape(f"«{raw}»", "[[SELF:]] bad json")
    if not isinstance(report, dict):
        return _bad_shape(f"«{raw}»", "[[SELF:]] bad shape")
    rests_on, bad_rests = _ids(report.get("rests_on"))
    travels_out, bad_travels = _ids(report.get("travels_out"))
    if bad_rests or bad_travels:
        entries = ", ".join(f"«{b}»" for b in (*bad_rests, *bad_travels))
        return _bad_shape(entries, f"[[SELF:]] unparseable ids {entries}")
    return rests_on, travels_out


def _anchor_violation(
    check: SelfReportCheck, text: str, rests_on: tuple[int, ...]
) -> _Violation | None:
    """The anchor duty, BOTH ways — exactly one reported id demands the
    MATCHING anchor; any other report (zero or several) forbids one. The
    second direction slipped through live on 2026-07-28, and a substring
    check once counted malformed and wrong-id `[[REPLY:]]` lines as anchors.

    A silent pass POSTS nothing, so no anchor can hang on it; demanding one
    there would be a duty the surface cannot discharge (caught by its own unit
    test, not by reasoning).
    """
    if SILENT_PREFIX in text:
        return None
    # The PARSED anchor: a malformed / non-numeric `[[REPLY:]]` value posts
    # UN-anchored (`split_reply_line`'s contract), so it must not count as one.
    anchor = parse_reply_markers(text).reply_to_id
    if len(rests_on) == 1:
        if anchor == rests_on[0]:
            return None
        return _Violation(
            retry_reason=check.anchor_retry_reason.format(mid=rests_on[0]),
            alert_event=check.alert_event,
            claim_label=f"rests_on=#{rests_on[0]} anchored={anchor}",
        )
    if anchor is not None:
        ids = ", ".join(f"#{i}" for i in rests_on) or "no particular line"
        return _Violation(
            retry_reason=check.synthesis_retry_reason.format(ids=ids),
            alert_event=check.alert_event,
            claim_label=f"rests_on={rests_on} WITH an anchor",
        )
    return None


def _selftalk_violation(check: SelfReportCheck, text: str) -> _Violation | None:
    """Deliberation reaching a human line. Only for a surface whose output is
    not latin-scripted — see `SelfReportCheck.selftalk_retry_reason`."""
    if not check.selftalk_retry_reason:
        return None
    run = _selftalk_run(parse_reply_markers(text).body)
    if not run:
        return None
    return _Violation(
        retry_reason=check.selftalk_retry_reason.format(run=run),
        alert_event=check.alert_event,
        claim_label=f"self-talk in the body: «{run}…»",
    )


def _is_silent_pass(text: str) -> bool:
    """Whether this reply says NOTHING to the room (T42).

    Two shapes are the same thing: an explicit `[[SILENT: <reason>]]` line, and
    a reply whose body is empty once every marker line is stripped. Both leave
    the room with no words, which is what «the outgoing message never left»
    means on a surface where the reply IS the outgoing message."""
    _, reason = split_silent_line(text)
    return reason is not None or not parse_reply_markers(text).body.strip()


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
    if isinstance(facts, _Violation):
        return facts
    rests_on, travels_out = facts
    if (talk := _selftalk_violation(check, text)) is not None:
        return talk
    if (anchor := _anchor_violation(check, text, rests_on)) is not None:
        return anchor
    discharged = (
        # T41/T42: the reply IS the outgoing message on such a surface, so
        # anything that is not a silent pass carries the words out. Reading
        # `is_confirm` here would red every correct reply the moment the confirm
        # marker left the brain.
        not _is_silent_pass(text)
        if check.relay_by_reply
        else _satisfied(check.relay_tools, calls)
    )
    if travels_out and not discharged:
        return _Violation(
            retry_reason=check.relay_retry_reason.format(
                ids=", ".join(f"#{i}" for i in travels_out)
            ),
            alert_event=check.alert_event,
            claim_label=f"travels_out={travels_out} without a relay call",
            required_tools=tuple(sorted(check.relay_tools)),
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
    return _Violation(
        retry_reason=claim.retry_reason,
        alert_event=claim.alert_event,
        claim_label=claim.claim_substring,
        required_tools=tuple(sorted(claim.required_tools)),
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
    return _Violation(
        retry_reason=excuse.retry_reason,
        alert_event=excuse.alert_event,
        claim_label=" + ".join(excuse.substrings),
    )


def _relay_duty_violation(check: RelayDutyCheck | None, text: str) -> _Violation | None:
    """lab-one §4.6: an answer to an OPEN manager question must leave the room.

    Three mechanical rules, in order — each one only reachable once the reply
    has admitted (in its own `[[SELF:]]` report) that it rests on the open
    question:
    1. it must not be a silent pass, and it must carry the question's words out;
    2. it must anchor to the message it answers;
    3. it must be addressed to the manager, as a relay.
    """
    if check is None:
        return None
    question = check.open_question_var.get()
    if question is None or not question.message_ids:
        return None
    parsed = parse_reply_markers(text)
    if parsed.self_report is None:
        # The self-report belt owns that failure and reports it better.
        return None
    try:
        report = json.loads(parsed.self_report)
    except (TypeError, ValueError, json.JSONDecodeError):
        return None
    if not isinstance(report, dict):
        return None
    rests_on, _ = _ids(report.get("rests_on", []))
    answered = question.message_ids & set(rests_on)
    if not answered:
        # This reply is not about the open question — nothing is owed.
        return None
    shown = ", ".join(f"#{i}" for i in sorted(answered))
    travels_out, _ = _ids(report.get("travels_out", []))
    if text.strip().startswith(SILENT_PREFIX) or not travels_out:
        return _Violation(
            retry_reason=check.silent_retry_reason.format(ids=shown),
            alert_event=check.alert_event,
            claim_label=f"open question {shown} answered without a relay",
        )
    if parsed.reply_to_id is None or parsed.reply_to_id not in question.message_ids:
        return _Violation(
            retry_reason=check.anchor_retry_reason.format(ids=shown),
            alert_event=check.alert_event,
            claim_label=f"open question {shown} answered without an anchor",
        )
    if not _is_relay_to_manager(parsed.facts):
        return _Violation(
            retry_reason=check.kind_retry_reason.format(ids=shown),
            alert_event=check.alert_event,
            claim_label=f"open question {shown} answered off-channel",
        )
    return None


def _is_relay_to_manager(facts_raw: str | None) -> bool:
    """`[[FACTS:]]` says this is a relay_out addressed to the manager."""
    if facts_raw is None:
        return False
    try:
        facts = json.loads(facts_raw)
    except (TypeError, ValueError, json.JSONDecodeError):
        return False
    if not isinstance(facts, dict):
        return False
    return facts.get("kind") == "relay_out" and facts.get("recipient") == "manager"


def _content_text(response: object) -> str:
    """The text an MCP tool returned, from whatever shape the CLI delivered.

    Proven at Execute (lab-one T2 probe): for an in-process MCP tool the
    PostToolUse `tool_response` is the tool's CONTENT BLOCK LIST —
    `[{"type": "text", "text": …}]` — NOT the dict the tool function returned.
    A plain str or a {"content": [...]} envelope are accepted too, so a CLI
    change of shape degrades to «no ids found» (the guard goes quiet) rather
    than crashing a turn."""
    if isinstance(response, str):
        return response
    blocks = response
    if isinstance(response, dict):
        blocks = response.get("content", [])
    if not isinstance(blocks, list):
        return ""
    return "\n".join(
        str(b.get("text", "")) for b in blocks if isinstance(b, dict)
    )


def _candidate_ids(response: object) -> frozenset[int]:
    """The contact ids `search_identity` returned, or empty."""
    text = _content_text(response)
    if not text.strip().startswith("["):
        return frozenset()  # «no matches» is prose, not a payload
    try:
        rows = json.loads(text)
    except (TypeError, ValueError):
        # A payload-shaped reply that does not parse is envelope DRIFT, not a
        # quiet «nothing found» — say so, or the C39 coverage belt goes dark
        # with no signal anywhere (post-work silent-failure review).
        logger.warning("claim_guard_candidates_unparsed", head=text[:80])
        return frozenset()
    if not isinstance(rows, list):
        logger.warning("claim_guard_candidates_unparsed", head=text[:80])
        return frozenset()
    out: set[int] = set()
    for row in rows:
        if isinstance(row, dict) and "contact_id" in row:
            try:
                out.add(int(row["contact_id"]))
            except (TypeError, ValueError):
                continue
    return frozenset(out)


def _coverage_violation(
    check: CandidateCoverageCheck | None,
    found: frozenset[int],
    covered: frozenset[int],
) -> _Violation | None:
    if check is None or not found:
        return None
    missing = sorted(found - covered)
    if not missing:
        return None
    shown = ", ".join(f"#{i}" for i in missing)
    return _Violation(
        retry_reason=check.retry_reason.format(
            count=len(found), ids=shown
        ),
        alert_event=check.alert_event,
        claim_label=f"identity candidates {shown} left uncovered",
    )


class ClaimGuard:
    """Builds the SDK hook pair enforcing claim ↔ tool-call consistency."""

    __slots__ = (
        "_called",
        "_claims",
        "_coverage",
        "_covered",
        "_excuses",
        "_found",
        "_relay_duty",
        "_self_check",
        "_surface",
    )

    def __init__(
        self,
        claims: Sequence[ToolClaim],
        *,
        surface: str,
        excuse_claims: Sequence[ExcuseClaim] = (),
        self_check: SelfReportCheck | None = None,
        relay_duty: RelayDutyCheck | None = None,
        candidate_coverage: CandidateCoverageCheck | None = None,
    ) -> None:
        self._claims = tuple(claims)
        self._excuses = tuple(excuse_claims)
        self._surface = surface
        # owner 2026-07-28: None = the surface has no self-report duty (its
        # replies carry no room ids), so nothing is demanded of it.
        self._self_check = self_check
        # lab-one §4.6: None = this surface has no relay duty (only the lab's
        # room can hold an unanswered manager question).
        if relay_duty is not None and self_check is None:
            # The relay belt READS the [[SELF:]] line and treats a malformed
            # one as «no violation» — without SelfReportCheck enforcing that
            # line, the belt is silently dark (post-work silent-failure
            # review). Fail at wiring time, not at the first missed relay.
            msg = "relay_duty requires self_check — the belt reads [[SELF:]]"
            raise ValueError(msg)
        self._relay_duty = relay_duty
        # lab-one §4.21: None = this surface runs no identity search.
        self._coverage = candidate_coverage
        self._called: dict[str, set[str]] = {}
        # Per-session identity bookkeeping for the coverage check.
        self._found: dict[str, set[int]] = {}
        self._covered: dict[str, set[int]] = {}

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
        if self._coverage is not None:
            self._track_identity(session, name, input_data)
        return {}

    def _track_identity(
        self, session: str, name: str, input_data: Mapping[str, Any]
    ) -> None:
        """lab-one §4.21: remember what the search FOUND and what the turn
        COVERED, so Stop can compare the two."""
        assert self._coverage is not None
        if name == self._coverage.search_tool:
            if session not in self._found and len(self._found) >= (
                _MAX_TRACKED_SESSIONS
            ):
                # The _called eviction, mirrored — a session that dies between
                # PostToolUse and Stop must not leak its entry forever
                # (post-work code review).
                self._found.pop(next(iter(self._found)))
            found = self._found.setdefault(session, set())
            found |= _candidate_ids(input_data.get("tool_response"))
            return
        if name not in self._coverage.covering_tools:
            return
        args = input_data.get("tool_input")
        if not isinstance(args, dict):
            return
        if session not in self._covered and len(self._covered) >= (
            _MAX_TRACKED_SESSIONS
        ):
            self._covered.pop(next(iter(self._covered)))
        covered = self._covered.setdefault(session, set())
        for key in self._coverage.covering_arg_names:
            if key in args:
                try:
                    covered.add(int(args[key]))
                except (TypeError, ValueError):
                    continue

    def _forget_session(self, session: str) -> None:
        """Drop every per-session tracking dict once its turn is resolved."""
        self._called.pop(session, None)
        self._found.pop(session, None)
        self._covered.pop(session, None)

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
            # CLI 2.1.216 sends the field; if a CLI upgrade drops it, EVERY
            # belt on this surface is dark from that moment — ERROR so the
            # error topic pages a developer (a WARNING never reaches it).
            logger.error(
                "claim_guard_no_final_text",
                surface=self._surface,
                session_id=session,
            )
            self._forget_session(session)
            return {}
        calls = self._called.get(session, set())
        match = (
            _violated_claim(self._claims, text, calls)
            or _invented_excuse(self._excuses, text, calls)
            or _self_report_violation(self._self_check, text, calls)
            or _relay_duty_violation(self._relay_duty, text)
            or _coverage_violation(
                self._coverage,
                frozenset(self._found.get(session, set())),
                frozenset(self._covered.get(session, set())),
            )
        )
        if match is None:
            self._forget_session(session)
            return {}
        if input_data.get("stop_hook_active"):
            # Already retried once and the claim is still unbacked — let the
            # turn end but page the developer (no silent drop, ever).
            logger.error(
                match.alert_event,
                surface=self._surface,
                session_id=session,
                claim=match.claim_label,
                required_tools=match.required_tools,
                tools_called=sorted(calls),
                final_text=text,
            )
            self._forget_session(session)
            return {}
        logger.info(
            "claim_guard_retry",
            surface=self._surface,
            session_id=session,
            claim=match.claim_label,
            tools_called=sorted(calls),
        )
        return {"decision": "block", "reason": match.retry_reason}
