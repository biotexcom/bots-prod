"""Safe wrapper around CardFetcher.fetch_card for TaskGroup-wrapped errors.

`TraineeCardService.fetch_card` runs three queries in parallel via
`asyncio.TaskGroup`. A `ContactNotFoundError` raised inside is wrapped in
`ExceptionGroup` (Python 3.11+ behaviour); naked `except ContactNotFoundError`
does NOT match. Use `safe_fetch_card` to get a graceful `None` instead.
"""

from __future__ import annotations

from apps.potential.models.card_data import PotentialCardData
from apps.potential.services.protocols import CardFetcher
from libs.core.errors import ContactNotFoundError


async def safe_fetch_card(
    fetcher: CardFetcher,
    *,
    contact_id: int,
    telegram_id: int,
) -> PotentialCardData | None:
    """Returns None if the contact was deleted between clicks (graceful no-op).

    Other exceptions (asyncpg failures, Redis outages, programmer bugs) still
    propagate to `TelegramErrorMiddleware` — the helper catches ONLY the
    user-recoverable "contact gone" race, not every error in the fetch path.
    """
    card: PotentialCardData | None = None
    try:
        card = await fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
    except* ContactNotFoundError:
        card = None
    return card


__all__ = ["safe_fetch_card"]
