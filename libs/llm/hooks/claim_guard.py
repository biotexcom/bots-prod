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
It can NOT catch the rarer collapse form (the brain calls a DIFFERENT tool
and folds the relay into it) — there is no said-vs-done contradiction there;
that form stays polygon material.
"""

from __future__ import annotations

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


def _satisfied(required: frozenset[str], called: set[str]) -> bool:
    # MCP tools arrive namespaced (`mcp__<server>__<tool>`); configs name the
    # bare tool so a server rename can't silently disarm the guard.
    return any(
        name == req or name.endswith(f"__{req}") for req in required for name in called
    )


class ClaimGuard:
    """Builds the SDK hook pair enforcing claim ↔ tool-call consistency."""

    __slots__ = ("_called", "_claims", "_excuses", "_surface")

    def __init__(
        self,
        claims: Sequence[ToolClaim],
        *,
        surface: str,
        excuse_claims: Sequence[ExcuseClaim] = (),
    ) -> None:
        self._claims = tuple(claims)
        self._excuses = tuple(excuse_claims)
        self._surface = surface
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
        violated = next(
            (
                claim
                for claim in self._claims
                if claim.claim_substring in text
                and not _satisfied(claim.required_tools, calls)
            ),
            None,
        )
        reason: str | None = None
        alert: str | None = None
        claim_label: str | None = None
        if violated is not None:
            reason, alert = violated.retry_reason, violated.alert_event
            claim_label = violated.claim_substring
        else:
            # F2-22: an invented unavailability excuse — the reply blames a
            # tool while the turn made ZERO tool calls.
            low = text.casefold()
            excuse = next(
                (
                    e
                    for e in self._excuses
                    if not calls and all(s.casefold() in low for s in e.substrings)
                ),
                None,
            )
            if excuse is not None:
                reason, alert = excuse.retry_reason, excuse.alert_event
                claim_label = " + ".join(excuse.substrings)
        if reason is None:
            self._called.pop(session, None)
            return {}
        if input_data.get("stop_hook_active"):
            # Already retried once and the claim is still unbacked — let the
            # turn end but page the developer (no silent drop, ever).
            logger.error(
                alert,
                surface=self._surface,
                session_id=session,
                claim=claim_label,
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
