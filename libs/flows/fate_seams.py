"""The fate hook's per-surface seams, and the guarded dispatch of each (T41).

Extracted from `observer_proposals` when that module crossed the 1000-line cap
(norms §9: an over-cap file is fixed by extraction, never a suppression). They
belong together anyway: every entry here is the same shape — an optional
callback a runner wires, dispatched by the shared hook, owning its own errors so
a reply the room can already read is never un-recorded because something
downstream raised.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import structlog

if TYPE_CHECKING:
    from libs.flows.observer_proposals import DesignatedPresser, PendingGlanceFile

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class FateHookSeams:
    """The runner's per-raise customization of the shared fate hook (f8a/f8b):
    the decision presser stamped on a decision raise, the strip-keyboard
    callback that pulls a SUPERSEDED proposal's buttons the moment the newer
    raise lands (§4.4), and the lab-only readers. All default off. The
    evidence-album seam is GONE (fix-2 F2-53 §3: evidence files ride IN the
    confirm via `group_confirm.post_group_confirm`, not a separate
    under-proposal album)."""

    decision_presser: DesignatedPresser | None = None
    strip_keyboard: Callable[[int], Awaitable[None]] | None = None
    # f8c row 27/29: an async reader of the topic FSM's `pending_files` stash — the
    # hook reads it at RAISE time (after the turn's updates landed) so a lab RELAY_OUT
    # carries the glance files it answers. Lab-only; None elsewhere.
    pending_files: Callable[[], Awaitable[list[PendingGlanceFile]]] | None = None
    # lab-dob-cross-check §4.6a: the worker's own-words answer to the ONE mix-up
    # question, arriving as a whole-line `[[FACTS: {"kind": "mixup_answer", …}]]`.
    # The CALLBACK owns its errors (the `strip_keyboard` contract). Lab-only;
    # None elsewhere, so the doctor surface is byte-identical.
    mixup_answer: Callable[[dict[str, Any]], Awaitable[None]] | None = None
    # T41: the answer is POSTED — tell whoever is waiting for it. The lab wires
    # this to the sink write that lights the manager's card badge, which used to
    # happen at the ✅ press; with the press gone, «posted» is the moment.
    # Lab-only; None elsewhere.
    #
    # 2026-08-07: the seam also receives the POSTED MESSAGE IDS. The lab needs
    # them because its second job here is carrying the answer into the other
    # room, and a copy has to point back at the original it copies — the ids are
    # in `ReplyPosted` at the dispatch site anyway, so the seam takes them rather
    # than making the lab guess.
    answer_posted: (
        Callable[[str, dict[str, Any], tuple[int, ...]], Awaitable[None]] | None
    ) = None


# The default no-op seams (frozen singleton — B008: no call in an arg default).
NO_SEAMS = FateHookSeams()


async def dispatch_answer_posted(
    seams: FateHookSeams,
    body: str,
    facts: dict[str, Any],
    msg_ids: tuple[int, ...] = (),
) -> None:
    """T41: hand a posted answer to its seam, and never let that seam's failure
    reach the fate write.

    The seam OWNS its errors by contract (the `strip_keyboard` precedent), but
    this guard is the belt: an answer the room can already read must not be
    un-recorded because somebody downstream raised."""
    if seams.answer_posted is None:
        return
    try:
        await seams.answer_posted(body, facts, msg_ids)
    except Exception:
        logger.exception("observer_answer_posted_seam_failed")


async def dispatch_mixup_answer(seams: FateHookSeams, facts: dict[str, Any]) -> None:
    """lab-dob-cross-check §4.6a: hand a `mixup_answer` FACTS line to its seam."""
    if seams.mixup_answer is not None and facts.get("kind") == "mixup_answer":
        await seams.mixup_answer(facts)
