"""repost_main_card_fresh: deletes old card + clutter, sends new, persists id."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)

from call_bot.models.contact import Contact
from potential.features.potential_pipeline.render.repost import (
    repost_main_card_fresh,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode
from potential.models.track_state import (
    AnalysisTrackState,
    CokeState,
    OtherTrackState,
    PeriodState,
)

_NOW = datetime.now(UTC)


def _card(contact_id: int = 11) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(id=contact_id, created_at=_NOW, updated_at=_NOW),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(),
        track_c=OtherTrackState(),
        final=None,
        mode=CardMode.NORMAL,
    )


@pytest.fixture
def bot() -> AsyncMock:
    b = AsyncMock()
    b.send_message.return_value = type("M", (), {"message_id": 5000})()
    return b


async def test_repost_deletes_old_and_clutter_then_sends_and_persists(
    bot: AsyncMock,
) -> None:
    session = AsyncMock()
    new_id = await repost_main_card_fresh(
        bot,
        session,
        telegram_id=42,
        card=_card(),
        old_msg_id=4000,
        clutter_msg_ids=[4001, 4002],
        webapp_url="https://x",
    )
    assert new_id == 5000
    bot.delete_messages.assert_awaited_once_with(42, [4000, 4001, 4002])
    bot.send_message.assert_awaited_once()
    session.save_main_msg_id.assert_awaited_once_with(42, 5000)
    session.track_cleanup_msg_id.assert_awaited_once_with(42, 5000)


@pytest.mark.parametrize(
    "exc_cls",
    [TelegramBadRequest, TelegramNotFound, TelegramForbiddenError],
)
async def test_repost_survives_delete_failure(
    bot: AsyncMock, exc_cls: type[TelegramAPIError]
) -> None:
    # Every suppressed delete error (incl. bot-blocked TelegramForbiddenError)
    # must NOT abort the repost — the new card still posts and persists.
    bot.delete_messages.side_effect = exc_cls(method=AsyncMock(), message="gone")
    session = AsyncMock()
    new_id = await repost_main_card_fresh(
        bot,
        session,
        telegram_id=42,
        card=_card(),
        old_msg_id=4000,
        clutter_msg_ids=[],
        webapp_url="",
    )
    assert new_id == 5000  # new card still posted
    session.save_main_msg_id.assert_awaited_once_with(42, 5000)


async def test_repost_with_no_old_msg_id_skips_delete(bot: AsyncMock) -> None:
    session = AsyncMock()
    new_id = await repost_main_card_fresh(
        bot,
        session,
        telegram_id=42,
        card=_card(),
        old_msg_id=0,
        clutter_msg_ids=[],
        webapp_url="",
    )
    assert new_id == 5000
    bot.delete_messages.assert_not_awaited()


async def test_repost_with_no_old_msg_id_still_clears_clutter(bot: AsyncMock) -> None:
    # No old card to delete, but intermediate clutter MUST still be cleaned —
    # the delete list falls back to the clutter ids alone, not to empty.
    session = AsyncMock()
    new_id = await repost_main_card_fresh(
        bot,
        session,
        telegram_id=42,
        card=_card(),
        old_msg_id=0,
        clutter_msg_ids=[7001, 7002],
        webapp_url="",
    )
    assert new_id == 5000
    bot.delete_messages.assert_awaited_once_with(42, [7001, 7002])
