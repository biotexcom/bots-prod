from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock

import pytest

from potential.features.potential_pipeline.handlers.track_d.dif_ok_picker import (
    handle_dif_ok_save,
)


async def test_dif_ok_save_calls_mark_dif_injected() -> None:
    injector = AsyncMock()
    injector.mark_dif_injected.return_value = 200
    card_fetcher = AsyncMock()
    card = MagicMock()
    card.track_a.coke_event_id = 50
    card2 = MagicMock()
    card_fetcher.fetch_card.side_effect = [card, card2]

    with pytest.MonkeyPatch.context() as mp:
        mock_render = MagicMock()
        mp.setattr(
            "potential.features.potential_pipeline.handlers.track_d"
            ".dif_ok_picker.fire_and_forget_card_render",
            mock_render,
        )
        await handle_dif_ok_save(
            contact_id=42,
            telegram_id=999,
            dif_date=date(2026, 5, 10),
            entry_msg_id=100,
            injector=injector,
            card_fetcher=card_fetcher,
            bot=MagicMock(),
            settings=MagicMock(),
        )
    injector.mark_dif_injected.assert_called_once_with(
        contact_id=42,
        telegram_id=999,
        dif_date=date(2026, 5, 10),
        previous_coke_event_id=50,
    )
    mock_render.assert_called_once()


async def test_dif_ok_save_without_coke() -> None:
    injector = AsyncMock()
    injector.mark_dif_injected.return_value = 200
    card_fetcher = AsyncMock()
    card = MagicMock()
    card.track_a.coke_event_id = None
    card2 = MagicMock()
    card_fetcher.fetch_card.side_effect = [card, card2]

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(
            "potential.features.potential_pipeline.handlers.track_d"
            ".dif_ok_picker.fire_and_forget_card_render",
            MagicMock(),
        )
        await handle_dif_ok_save(
            contact_id=42,
            telegram_id=999,
            dif_date=date(2026, 5, 10),
            entry_msg_id=100,
            injector=injector,
            card_fetcher=card_fetcher,
            bot=MagicMock(),
            settings=MagicMock(),
        )
    injector.mark_dif_injected.assert_called_once_with(
        contact_id=42,
        telegram_id=999,
        dif_date=date(2026, 5, 10),
        previous_coke_event_id=None,
    )


async def test_dif_ok_save_already_exists() -> None:
    from potential.errors import DifEventAlreadyExists

    injector = AsyncMock()
    injector.mark_dif_injected.side_effect = DifEventAlreadyExists("dup")
    card_fetcher = AsyncMock()
    card = MagicMock()
    card.track_a.coke_event_id = None
    card_fetcher.fetch_card.return_value = card
    callback_answer = MagicMock()

    await handle_dif_ok_save(
        contact_id=42,
        telegram_id=999,
        dif_date=date(2026, 5, 10),
        entry_msg_id=100,
        injector=injector,
        card_fetcher=card_fetcher,
        bot=MagicMock(),
        settings=MagicMock(),
        callback_answer=callback_answer,
    )
    assert callback_answer.text is not None
