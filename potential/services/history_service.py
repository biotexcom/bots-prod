"""HistoryService — facade over CardFetcher + ManagerListReader.

Phase S7. Bundles `card_fetcher.fetch_card` + `manager_reader.get_all` +
trainee-name resolution into one service call. The history handler injects
this service instead of the raw repo + fetcher (keeps Handler→Service→
Repository direction per layered-architecture SKILL).

PM-S7-12: uses `ManagerListReader.get_all()` (not `get_active_*`) so
deactivated trainees still have their pseudonym surface in history.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

from potential.models.history import HistoryViewData
from potential.services.safe_fetch import safe_fetch_card

if TYPE_CHECKING:
    from libs.repositories.protocols import ManagerListReader
    from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


class HistoryService:
    __slots__ = ("_card", "_managers")

    def __init__(
        self,
        *,
        card: CardFetcher,
        managers: ManagerListReader,
    ) -> None:
        self._card = card
        self._managers = managers

    async def fetch_history(
        self,
        *,
        contact_id: int,
        telegram_id: int,
    ) -> HistoryViewData | None:
        """Returns None if the contact was deleted between clicks (race)."""
        card = await safe_fetch_card(
            self._card,
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        if card is None:
            return None
        trainee_ids = {ev.created_by for ev in card.events if ev.created_by is not None}
        trainee_names = await self._resolve_trainee_names(trainee_ids)
        return HistoryViewData(card=card, trainee_names=trainee_names)

    async def _resolve_trainee_names(
        self,
        telegram_ids: set[int],
    ) -> dict[int, str]:
        """Bulk-fetch pseudonyms from call_bot.managers (single SQL).

        PM-S7-12: history outlives `is_active=false`, so we use `get_all()`
        (no filter). Falls back to `f"#{tid}"` only if a trainee was deleted
        from the table entirely.
        """
        if not telegram_ids:
            return {}
        managers = await self._managers.get_all()
        by_tid = {m.telegram_id: m.pseudonym for m in managers}
        return {tid: by_tid.get(tid, f"#{tid}") for tid in telegram_ids}
