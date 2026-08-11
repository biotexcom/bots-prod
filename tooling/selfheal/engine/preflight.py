"""Is the machine's environment alive at all? (design ee25a8030 §4.1)

Run 72 paid $6.73 for the Saturday works and only then discovered it could
not repair anything; run 71 launched twelve fixers into an environment that
killed every one of them at spawn. The probe answers that question FIRST, for
cents, through the real fixer launch path.

NECESSARY, never sufficient: it covers the launch-path classes (flags, env,
auth, limits) that killed runs 71 and 73. A mid-run death is the env-death
fuse's business (design ee25a8030 §4.3), never this probe's.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import structlog

from libs.templates.claude_banners import ClaudeBannerTemplates
from tooling.selfheal.engine.claude_proc import ClaudeOutcome, run_claude
from tooling.selfheal.engine.launchers import build_preflight_launch

logger = structlog.get_logger(__name__)

#: A network blip must not cost a week: one retry, then the verdict stands.
PREFLIGHT_RETRY_DELAY_S = 30
#: The classifier's categories that mean WAIT rather than BROKEN.
_RATE_LIMITED_CATEGORIES = frozenset({"rate_limit", "credit_limit"})


@dataclass(frozen=True, slots=True)
class PreflightVerdict:
    """What the probe learned, and the text that proves it."""

    kind: Literal["ok", "rate_limited", "dead"]
    detail: str


async def run_preflight(
    *, repo_root: Path, claude_bin: str
) -> tuple[PreflightVerdict, ClaudeOutcome]:
    """Probe the fixer launch path; return the verdict AND the last outcome.

    The outcome comes back so the caller charges the probe's real spend to the
    run's tally — the probe is the repair loop's gatekeeper, and its cents are
    part of what the loop cost.
    """
    launch = build_preflight_launch(repo_root=repo_root)
    outcome = await run_claude(launch, claude_bin=claude_bin)
    if outcome.ok:
        return PreflightVerdict(kind="ok", detail="probe answered"), outcome
    logger.warning("preflight_retrying", detail=outcome.error)
    await asyncio.sleep(PREFLIGHT_RETRY_DELAY_S)
    outcome = await run_claude(launch, claude_bin=claude_bin)
    if outcome.ok:
        return PreflightVerdict(kind="ok", detail="probe answered on retry"), outcome
    return _classify(outcome), outcome


def _classify(outcome: ClaudeOutcome) -> PreflightVerdict:
    """A limit means WAIT; anything else means the environment is dead.

    Shares the bot surfaces' one classifier: a dead credential (`auth`) is a
    dead environment, not a wait — only the two limit categories defer to a
    night when the allowance has refreshed.
    """
    detail = f"{outcome.error or ''} {outcome.result_text}".strip()
    category = ClaudeBannerTemplates.classify_error(detail).category
    kind: Literal["rate_limited", "dead"] = (
        "rate_limited" if category in _RATE_LIMITED_CATEGORIES else "dead"
    )
    return PreflightVerdict(kind=kind, detail=f"{category}: {detail}"[:500])
