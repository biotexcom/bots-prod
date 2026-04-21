"""Service-layer Protocols -- consumers depend on these, not concrete classes."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from potential.models.card_data import PotentialCardData
    from potential.models.enums import FilterCategory
    from potential.models.list_page import ListPageData


@runtime_checkable
class ListPageFetcher(Protocol):
    async def fetch_page(
        self,
        telegram_id: int,
        *,
        filter_: "FilterCategory | None",
        page: int,
    ) -> "ListPageData": ...


@runtime_checkable
class CardFetcher(Protocol):
    async def fetch_card(
        self,
        contact_id: int,
        telegram_id: int,
    ) -> "PotentialCardData": ...
