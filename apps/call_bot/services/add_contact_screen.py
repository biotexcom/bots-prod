"""What the manual-add screen says once a phone has been typed.

The screen branches on the girl's LIVE state, not on the stale `assigned_to`
stamp — that column means «who held her last», is never cleared, and is exactly
why the old screen lied. Six branches, first match wins (LOCKED §2 + the
owner's 2026-07-31 `in_program` ruling).

This is UX only. The SAVE is the guard: every refusal here is re-evaluated
in-transaction (design §4.7d), because between this screen and the save a call
can start, another manager can take her, or she can enter the program.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

import structlog

from apps.call_bot.features.trainee.templates import (
    BatchListTemplates,
    render_history_block,
)
from libs.core.phone import normalize_phone

if TYPE_CHECKING:
    from apps.call_bot.models.live_card import LiveCardByDigits
    from apps.call_bot.repositories.protocols import (
        LiveCardByDigitsReader,
        PhoneHistoryReader,
    )
    from apps.call_bot.repositories.redis_call_state import RedisCallState
    from libs.core.phone import ParsedPhone

logger = structlog.get_logger(__name__)

# `hot`/`warm` alone does NOT mean she is working the pipeline — the status
# survives her leaving it. `pipeline_added_at` + an owner is the live predicate
# the potential list itself uses.
_PIPELINE_STATUSES: Final[frozenset[str]] = frozenset({"hot", "warm"})


class AddScreenKind(StrEnum):
    """Which of the six screens the manager gets."""

    CALL_IN_PROGRESS = "call_in_progress"
    OWN_POTENTIAL = "own_potential"
    OTHER_POTENTIAL = "other_potential"
    IN_PROGRAM = "in_program"
    HISTORY = "history"
    FREE = "free"


@dataclass(frozen=True, slots=True)
class AddScreenDecision:
    """The rendered screen: its kind, its text, and whether ➕ is offered.

    `allow_create` is DERIVED from the kind so a future seventh branch cannot
    hand-set a create button onto a refusal screen (or forget one).
    """

    kind: AddScreenKind
    text: str

    @property
    def allow_create(self) -> bool:
        return self.kind in (AddScreenKind.HISTORY, AddScreenKind.FREE)


def _is_pipeline_active(card: LiveCardByDigits) -> bool:
    return (
        card.status in _PIPELINE_STATUSES
        and card.pipeline_added_at is not None
        and card.assigned_to is not None
    )


class AddContactScreenService:
    """Decides the post-phone screen from the girl's live state."""

    __slots__ = ("_call_state", "_history", "_live_cards")

    def __init__(
        self,
        *,
        live_cards: LiveCardByDigitsReader,
        history: PhoneHistoryReader,
        call_state: RedisCallState,
    ) -> None:
        self._live_cards = live_cards
        self._history = history
        self._call_state = call_state

    async def decide(self, adder_tid: int, parsed: ParsedPhone) -> AddScreenDecision:
        """Resolve the screen for a typed number. First match wins."""
        digits = normalize_phone(parsed.e164)
        cards = await self._live_cards.find_live_cards_by_digits([digits])
        card = cards[0] if cards else None

        decision = await self._refusal(adder_tid, card) if card else None
        if decision is None:
            decision = await self._offer(digits)

        logger.info(
            "add_contact_screen_decided",
            telegram_id=adder_tid,
            contact_id=card.contact_id if card else None,
            kind=decision.kind.value,
        )
        return decision

    async def _refusal(
        self, adder_tid: int, card: LiveCardByDigits
    ) -> AddScreenDecision | None:
        """The four «do not touch her» branches, in evaluation order."""
        if await self._is_on_a_call(card):
            return AddScreenDecision(
                kind=AddScreenKind.CALL_IN_PROGRESS,
                text=BatchListTemplates.phone_call_in_progress(card.pseudonym or ""),
            )
        if _is_pipeline_active(card):
            if card.assigned_to == adder_tid:
                return AddScreenDecision(
                    kind=AddScreenKind.OWN_POTENTIAL,
                    text=BatchListTemplates.phone_own(),
                )
            return AddScreenDecision(
                kind=AddScreenKind.OTHER_POTENTIAL,
                text=BatchListTemplates.phone_taken(card.pseudonym or ""),
            )
        if card.status == "in_program":
            return AddScreenDecision(
                kind=AddScreenKind.IN_PROGRAM,
                text=BatchListTemplates.phone_in_program(),
            )
        return None

    async def _offer(self, digits: str) -> AddScreenDecision:
        """She is addable — with her past shown when she has one."""
        entries = await self._history.get_phone_history([digits])
        if entries:
            return AddScreenDecision(
                kind=AddScreenKind.HISTORY,
                text=render_history_block(entries),
            )
        # Deliberately says NOTHING about a manager whose call list she sits in
        # (owner ruling) — a manager who reads about another manager's queue
        # hesitates and does not add the girl.
        return AddScreenDecision(
            kind=AddScreenKind.FREE,
            text=BatchListTemplates.phone_free(),
        )

    async def _is_on_a_call(self, card: LiveCardByDigits) -> bool:
        """A call is RUNNING on THIS girl right now.

        The per-contact blob is the only source that can say WHICH girl is on
        the line; `call:calling:{tid}` is per-MANAGER and cannot.
        """
        if card.assigned_to is None:
            return False
        state = await self._call_state.get_state(card.assigned_to, card.contact_id)
        return (
            state.started_at is not None
            and state.result is None
            and state.before_call_error is None
        )
