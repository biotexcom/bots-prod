"""The ONE brain-reply marker grammar — parse family + display scrubber.

Split out of `brain_dialog` at fix-1 T3 (the engine crossed the 1000-line
file cap): every whole-line `[[NAME…]]` marker the brains emit is DEFINED,
PARSED and SCRUBBED here, so the parser and the scrubber can never drift
apart (grill §5.3). `brain_dialog` re-imports only the names it itself uses
(`parse_reply_markers`, `scrub_marker_fragments`, `split_silent_line`) —
every other consumer imports the marker symbols from HERE.

Order matters and is the point (F2-16 + F2-46): value markers are stripped
FIRST, the CONFIRM sentinel is checked LAST, so a `[[CONFIRM]]` sitting
above `[[TOAST:]]`/`[[FACTS:]]` is still a confirm. Three live confirms were
lost on 2026-07-21/22 to the old CONFIRM-first order.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

CONFIRM_SENTINEL = "[[CONFIRM]]"
# The brain pre-composes the ✅ toast ON the confirm turn (owner decision
# 2026-07-04): the callback answer-window is open only seconds after the
# press, while the outcome arrives a full model-turn later — so the intent
# text («Отправляю в лабораторию…») is prepared in advance and flashed the
# instant ✅ is pressed; the redrawn card is the "all done" signal.
TOAST_PREFIX = "[[TOAST:"
TOAST_SUFFIX = "]]"
# 1d structural markers (dialog-output.md contracts, whole-line only):
# [[FACTS: {json}]] on a dispatch confirm — the ✅ outcome cross-check anchor;
# [[PHOTO: <file_id>]] — a code-whitelisted passport photo on the identity
# confrontation screen;
# [[SILENT: <reason>]] (ф5 §4.18-A5) — an explicit silent pass in a GROUP room:
# the people are talking to each other, the brain deliberately stays out. The
# turn posts nothing; the reason is logged (a miss must be auditable, not
# invisible) and capture has already recorded the turn.
FACTS_PREFIX = "[[FACTS:"
PHOTO_PREFIX = "[[PHOTO:"
SILENT_PREFIX = "[[SILENT:"
# [[REPLY: #<message_id>]] (F2-12) — the brain anchors THIS reply to one concrete
# earlier message; the engine validates the id against the topic's known ids and
# sets reply_parameters. Tolerant value forms: optional '#', optional spaces.
REPLY_PREFIX = "[[REPLY:"
# [[SELF: {json}]] — the brain's own SELF-REPORT of the two facts its duties
# hang on, stated BEFORE it can know anyone will check:
#   {"rests_on": [<#ids this reply is built on>], "travels_out": [<#ids whose
#    content is addressed outside this room>]}
# It exists to CREATE the missing said-vs-done half. Asking a model afterwards
# «should you have anchored?» invites a defence («I judged it unnecessary»);
# asking it up front for a FACT, and deriving the duty from that fact by rule,
# leaves nothing to rationalise — `libs/llm/hooks/claim_guard.py` then does a
# plain mechanical comparison, exactly like the tool-call belt.
SELF_PREFIX = "[[SELF:"


def split_confirm_sentinel(text: str) -> tuple[str, bool]:
    """Strip the sentinel when the LAST non-empty line is exactly the marker.
    Returns (text_without_marker, is_confirm). Structural — never regex free
    text (C5): a mid-line `[[CONFIRM]]` is NOT a confirm."""
    lines = text.split("\n")
    for i in range(len(lines) - 1, -1, -1):
        if not lines[i].strip():
            continue
        if lines[i].strip() == CONFIRM_SENTINEL:
            return "\n".join(lines[:i]).rstrip(), True
        return text, False
    return text, False


def _split_marker_line(text: str, prefix: str) -> tuple[str, str | None]:
    """Strip the FIRST whole `{prefix} …]]` line; return (text, value|None).
    Structural like the confirm sentinel — the line must be exactly the
    marker (never mid-line); the raw marker must never reach the user."""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith(prefix) and stripped.endswith(TOAST_SUFFIX):
            value = stripped[len(prefix) : -len(TOAST_SUFFIX)].strip()
            rest = "\n".join(lines[:i] + lines[i + 1 :]).strip("\n")
            return rest, value or None
    return text, None


def split_toast_line(text: str) -> tuple[str, str | None]:
    """Strip the FIRST whole `[[TOAST: …]]` line; return (text, toast|None)."""
    return _split_marker_line(text, TOAST_PREFIX)


def split_self_line(text: str) -> tuple[str, str | None]:
    """Strip the FIRST whole `[[SELF: {json}]]` line; return (text, raw json).
    The VALUE is read only by the Stop-time guard; the display path also calls
    this (via `parse_reply_markers`) but only to strip the line out of what a
    human sees — a self-report is machine-only."""
    return _split_marker_line(text, SELF_PREFIX)


def split_facts_line(text: str) -> tuple[str, str | None]:
    """Strip the FIRST whole `[[FACTS: {json}]]` line; return (text, raw json).
    The value is NOT parsed here — the consumer adapter owns the comparison
    (a bad JSON on a dispatch is a contract violation it must surface)."""
    return _split_marker_line(text, FACTS_PREFIX)


def split_photo_line(text: str) -> tuple[str, tuple[str, ...]]:
    """Strip the FIRST whole `[[PHOTO: <id>[, <id>…]]]` line; return (text, ids).

    Comma- or whitespace-separated inside the ONE marker line — the identity
    confrontation shows every candidate's face in one album (case-bank C37
    principle 3). No marker, or an empty value, is an empty tuple."""
    body, value = _split_marker_line(text, PHOTO_PREFIX)
    if value is None:
        return body, ()
    # str.split() with no separator already collapses runs of whitespace and
    # drops empty results — no extra empty-string filter is needed.
    return body, tuple(value.replace(",", " ").split())


def split_silent_line(text: str) -> tuple[str, str | None]:
    """Strip the FIRST whole `[[SILENT: <reason>]]` line; return (text, reason)."""
    return _split_marker_line(text, SILENT_PREFIX)


def split_reply_line(text: str) -> tuple[str, int | None]:
    """Strip the FIRST whole `[[REPLY: …]]` line; return (text, message_id|None).
    A malformed value still strips the line (no raw marker to humans) and reads
    None — the engine then posts un-anchored."""
    body, value = _split_marker_line(text, REPLY_PREFIX)
    if value is None:
        return body, None
    digits = value.lstrip("#").strip()
    return body, int(digits) if digits.isdigit() else None


# The ONE marker grammar shared by the parser family and the display
# scrubber (grill §5.3): a marker line opens `[[NAME` with an UPPERCASE
# token, continued by `:` (value markers) or closed by `]]` (bare CONFIRM).
# A human line like `[[«quote»…` does NOT match — no over-stripping.
MARKER_LINE_RE = re.compile(r"^\[\[[A-Z][A-Z0-9_]*(?::|\]\])")


@dataclass(frozen=True, slots=True, kw_only=True)
class ParsedReply:
    """The turn's whole-line markers, parsed BEFORE any display concern."""

    body: str
    toast: str | None
    facts: str | None
    photo_ids: tuple[str, ...]
    reply_to_id: int | None
    self_report: str | None
    is_confirm: bool


def parse_reply_markers(final_text: str) -> ParsedReply:
    """Parse whole-line markers FIRST, in ANY order (F2-16 + F2-46): strip
    every value marker, THEN check the CONFIRM sentinel — a confirm followed
    only by other marker lines is a legal confirm (three live losses on
    2026-07-21/22 were exactly this ordering whim)."""
    body, toast = split_toast_line(final_text)
    body, facts = split_facts_line(body)
    body, photo_ids = split_photo_line(body)
    body, reply_to_id = split_reply_line(body)
    body, self_report = split_self_line(body)
    body, is_confirm = split_confirm_sentinel(body)
    return ParsedReply(
        body=body,
        toast=toast,
        facts=facts,
        photo_ids=photo_ids,
        reply_to_id=reply_to_id,
        self_report=self_report,
        is_confirm=is_confirm,
    )


def scrub_marker_fragments(text: str, log_extra: dict[str, Any]) -> str:
    """Engine-wide safety net (ф5а carried finding 1): after the well-formed
    whole-line marker splits have run, drop any SURVIVING marker fragment so a
    raw `[[…` can never reach a person on ANY surface. A line whose stripped form
    matches the marker grammar is dropped; if it does NOT close with `]]` (the
    reason wrapped onto the next line — the split-marker leak, PROBE1), every
    following line through the first that ends with `]]` is dropped too. Pure but
    for one WARNING (`brain_dialog_marker_scrubbed`) logged once when it drops."""
    lines = text.split("\n")
    kept: list[str] = []
    dropped = False
    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if MARKER_LINE_RE.match(stripped):
            dropped = True
            if stripped.endswith(TOAST_SUFFIX):
                i += 1
                continue
            i += 1  # unterminated — consume through the line that closes it
            while i < len(lines) and not lines[i].strip().endswith(TOAST_SUFFIX):
                i += 1
            i += 1  # include the closing line
            continue
        kept.append(lines[i])
        i += 1
    if dropped:
        logger.warning("brain_dialog_marker_scrubbed", **log_extra)
    return "\n".join(kept)


__all__ = [
    "CONFIRM_SENTINEL",
    "FACTS_PREFIX",
    "MARKER_LINE_RE",
    "PHOTO_PREFIX",
    "REPLY_PREFIX",
    "SELF_PREFIX",
    "SILENT_PREFIX",
    "TOAST_PREFIX",
    "TOAST_SUFFIX",
    "ParsedReply",
    "parse_reply_markers",
    "scrub_marker_fragments",
    "split_confirm_sentinel",
    "split_facts_line",
    "split_photo_line",
    "split_reply_line",
    "split_self_line",
    "split_silent_line",
    "split_toast_line",
]


def strip_leading_question_icon(body: str, log_extra: dict[str, Any]) -> str:
    """Drop a leading ❓ from a reply body (and say so in the log).

    fix-2 ledger 6 — the ❓ era is over on EVERY surface: a question is plain
    human text now. This is DETERMINISTIC on purpose. The producer surface's
    own CLAUDE.md already said «In the 🧪 producer dialog there is no icon at
    all: just ask», and the owner still saw the icon live — wording alone is
    proven insufficient here, exactly as it was for `guard_uzbek_latin`.

    Safe repo-wide: no surface wants a leading ❓ (the groups treat questions as
    plain messages too), and a ❓ anywhere else in the body is untouched.
    """
    stripped = body.lstrip()
    if not stripped.startswith("❓"):
        return body
    logger.info("brain_dialog_question_icon_stripped", **log_extra)
    return stripped.removeprefix("❓").lstrip()
