"""Narrow per-consumer Protocol slices of the observer fate repo (DI §14).

`ObserverProposalsRepo` (in `observer_proposals.py`) satisfies all four; the
provider exposes them via `AnyOf` so every slice key resolves to the ONE repo
instance, and each consumer injects only the surface it uses. Kept in a
separate module so `observer_proposals.py` stays under the 1000-line
cap (the dry size ratchet); the
slices are re-exported from `observer_proposals` for a stable import path.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from datetime import datetime

    from libs.flows.observer_proposals import (
        DesignatedPresser,
        ObserverPayload,
        ObserverProposalKind,
        PresserCriterion,
        ProposalConfidence,
        ProposalFate,
        ProposalRow,
        TriggerSpan,
    )


class ProposalRaiseSide(Protocol):
    """The raise path (fate hook, propose_relay, the group runners)."""

    async def insert_raise(  # noqa: PLR0913 — mirrors the repo's raise signature
        self,
        *,
        contact_id: int | None,
        surface: str,
        chat_id: int,
        thread_id: int | None,
        kind: ObserverProposalKind,
        confidence: ProposalConfidence,
        summary: str,
        payload: ObserverPayload,
        trigger_span: TriggerSpan | None,
        model: str,
        designated_presser: DesignatedPresser | None = None,
        presser_criterion: PresserCriterion | None = None,
        presser_rationale: str | None = None,
    ) -> int:
        """Insert-before-post: persist the raised proposal, return its id."""

    async def set_msg_id(self, pid: int, msg_id: int) -> None:
        """Back-fill the posted proposal message id."""

    async def mark_superseded(self, old_id: int, new_id: int) -> None:
        """A newer raise of the same topic+kind supersedes the pending one."""

    async def pending_of_kind(
        self, chat_id: int, thread_id: int | None, kind: ObserverProposalKind
    ) -> ProposalRow | None:
        """The topic's pending proposal of one kind (the supersede subject)."""


class ProposalPressSide(Protocol):
    """The ✅ press path (press handlers, RelayExecutor) — ✏️/◀ retired in
    groups (F2-53 §5)."""

    async def get(self, pid: int) -> ProposalRow | None:
        """One proposal by id, or None."""

    async def latest_pending(
        self, chat_id: int, thread_id: int | None
    ) -> ProposalRow | None:
        """The topic's newest undecided proposal (press-handler fallback)."""

    async def pending_by_msg_id(
        self, chat_id: int, thread_id: int | None, msg_id: int
    ) -> ProposalRow | None:
        """The pending proposal whose keyboard carrier is `msg_id`."""

    async def set_fate(
        self,
        pid: int,
        fate: ProposalFate,
        *,
        actor_id: int | None = None,
        actor_role: str | None = None,
        edit_diff: dict[str, Any] | None = None,
        effect_event_id: int | None = None,
    ) -> None:
        """Write the first terminal fate (idempotent)."""

    async def bump_wrong_role(self, pid: int) -> None:
        """Count a rights-refused press on this proposal (analytics)."""

    async def chain_first_payload(self, pid: int) -> dict[str, Any]:
        """The FIRST payload of `pid`'s supersede chain (edit_diff base)."""

    async def record_relay_sent(self, pid: int, relay: dict[str, Any]) -> None:
        """Stamp the delivered relay's send facts."""

    async def record_relay_answered(self, pid: int, answer_msg_id: int) -> None:
        """Merge the answer facts into the relay jsonb."""

    async def record_relay_event_id(self, pid: int, event_id: int) -> None:
        """Stamp the produced doctor_message event id (resume-idempotent)."""


class ProposalStateReader(Protocol):
    """The STATE composers (dialog_service, lab runner)."""

    async def pending_for_topic(
        self, chat_id: int, thread_id: int | None
    ) -> list[ProposalRow]:
        """Every undecided proposal of the topic (the STATE `pending` line)."""

    async def open_relays(
        self, chat_id: int, thread_id: int | None
    ) -> list[ProposalRow]:
        """Delivered relays still awaiting an answer (STATE `open questions`)."""

    async def recent_confirmed_relays(
        self, chat_id: int, thread_id: int | None, *, limit: int = 5
    ) -> list[ProposalRow]:
        """The last N delivered relays — the brain's dedup source."""

    async def latest_confirmed_relay_at(
        self, chat_id: int, thread_id: int | None
    ) -> datetime | None:
        """The newest confirmed relay's fate instant (lab-one §4.1: the lab's
        «I answered» half of the unanswered-exchange predicate)."""


class ProposalSweepSide(Protocol):
    """The scheduled_jobs sweeps."""

    async def expire_pending_for_topic(
        self, chat_id: int, thread_id: int | None
    ) -> int:
        """Mark the swept topic's pending rows expired; returns the count."""
