"""Vision error taxonomy — the source + cause of an infra-level vision failure.

Shared by the readers (which PRODUCE the cause) and `VisionEscalator` (which
throttles/pages by source+cause). Closed sets, so a typo can't silently mint a
new throttle bucket and defeat the "one page per outage window" invariant.
"""

from __future__ import annotations

from enum import StrEnum


class VisionErrorSource(StrEnum):
    """WHICH eye/stage failed — the throttle-key namespace (`vision:err:{source}:…`)."""

    VISION = "vision"  # the kill-switch / pre-read gate
    GEMINI = "gemini"  # the primary Gemini reader
    CLAUDE = "claude"  # the Claude fallback reader


class InfraErrorCause(StrEnum):
    """WHY a vision read infra-failed (1d §D-4.14). None on the facts =
    a genuine BUSINESS unreadable (blurry photo) — never pages (owner F4)."""

    GEMINI_API = "gemini_api"
    GEMINI_BLOCKED = "gemini_blocked"
    CLAUDE_STREAM = "claude_stream"
    CREDIT = "credit"
    AUTH = "auth"
    KILLED = "killed"  # the kill-switch aborted the read before any adapter ran
