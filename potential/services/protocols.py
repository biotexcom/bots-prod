"""Service-layer Protocols -- consumers depend on these, not concrete classes."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, Protocol, runtime_checkable

if TYPE_CHECKING:
    from potential.models.card_data import PotentialCardData
    from potential.models.enums import FilterCategory
    from potential.models.list_page import ListPageData
    from potential.models.llm import NormalizedResult


@runtime_checkable
class ListPageFetcher(Protocol):
    async def fetch_page(
        self,
        telegram_id: int,
        *,
        filter_: FilterCategory | None,
        page: int,
    ) -> ListPageData: ...


@runtime_checkable
class CardFetcher(Protocol):
    async def fetch_card(
        self,
        contact_id: int,
        telegram_id: int,
    ) -> PotentialCardData: ...


@runtime_checkable
class LLMNormalizer(Protocol):
    """Bilingual phrase normalizer -- structural interface per architecture §14.4.

    Implementations: `GeminiLLMNormalizer` (default, Flash-Lite). Future
    fallbacks (`FullFlashLLMNormalizer`, `ClaudeHaikuLLMNormalizer`) swap in
    via `LLMNormalizerProvider` without touching consumers.
    """

    async def normalize_bilingual(
        self,
        text: str,
        *,
        source_lang: Literal["ru", "uz"],
    ) -> NormalizedResult: ...
