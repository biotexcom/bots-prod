"""Tests for potential card re-render after webapp form save."""

from unittest.mock import AsyncMock, MagicMock, patch

from apps.potential.repositories.redis_potential_session import (
    PotentialUIState,
    RedisPotentialSession,
)
from apps.potential.services.protocols import CardFetcher
from apps.potential.services.webapp_card_rerender import try_rerender_potential_card

_MODULE = "apps.potential.services.webapp_card_rerender"


def _make_ui_state(opened_contact_id: int | None = None) -> PotentialUIState:
    return PotentialUIState(
        page=0,
        filter=None,
        opened_contact_id=opened_contact_id,
        search_query=None,
        sub_filter=None,
        current_screen=None,
    )


class TestTryRerenderPotentialCard:
    async def test_renders_when_contact_on_screen(self) -> None:
        card_fetcher = AsyncMock(spec=CardFetcher)
        session = AsyncMock(spec=RedisPotentialSession)
        bot = MagicMock()
        session.get_handler_state.return_value = (
            999,
            _make_ui_state(opened_contact_id=42),
        )
        card_fetcher.fetch_card.return_value = MagicMock()

        with patch(f"{_MODULE}.fire_and_forget_card_render") as mock_render:
            await try_rerender_potential_card(
                telegram_id=111,
                contact_id=42,
                card_fetcher=card_fetcher,
                session=session,
                bot=bot,
                webapp_url="https://example.com",
            )

        card_fetcher.fetch_card.assert_awaited_once_with(42, 111)
        mock_render.assert_called_once()

    async def test_skips_when_different_contact(self) -> None:
        card_fetcher = AsyncMock(spec=CardFetcher)
        session = AsyncMock(spec=RedisPotentialSession)
        bot = MagicMock()
        session.get_handler_state.return_value = (
            999,
            _make_ui_state(opened_contact_id=99),
        )

        with patch(f"{_MODULE}.fire_and_forget_card_render") as mock_render:
            await try_rerender_potential_card(
                telegram_id=111,
                contact_id=42,
                card_fetcher=card_fetcher,
                session=session,
                bot=bot,
                webapp_url="https://example.com",
            )

        card_fetcher.fetch_card.assert_not_awaited()
        mock_render.assert_not_called()

    async def test_skips_when_no_msg_id(self) -> None:
        card_fetcher = AsyncMock(spec=CardFetcher)
        session = AsyncMock(spec=RedisPotentialSession)
        bot = MagicMock()
        session.get_handler_state.return_value = (
            None,
            _make_ui_state(opened_contact_id=42),
        )

        with patch(f"{_MODULE}.fire_and_forget_card_render") as mock_render:
            await try_rerender_potential_card(
                telegram_id=111,
                contact_id=42,
                card_fetcher=card_fetcher,
                session=session,
                bot=bot,
                webapp_url="https://example.com",
            )

        card_fetcher.fetch_card.assert_not_awaited()
        mock_render.assert_not_called()

    async def test_skips_when_no_opened_contact(self) -> None:
        card_fetcher = AsyncMock(spec=CardFetcher)
        session = AsyncMock(spec=RedisPotentialSession)
        bot = MagicMock()
        session.get_handler_state.return_value = (
            999,
            _make_ui_state(opened_contact_id=None),
        )

        with patch(f"{_MODULE}.fire_and_forget_card_render") as mock_render:
            await try_rerender_potential_card(
                telegram_id=111,
                contact_id=42,
                card_fetcher=card_fetcher,
                session=session,
                bot=bot,
                webapp_url="https://example.com",
            )

        card_fetcher.fetch_card.assert_not_awaited()
        mock_render.assert_not_called()

    async def test_swallows_exceptions_and_logs(self) -> None:
        card_fetcher = AsyncMock(spec=CardFetcher)
        session = AsyncMock(spec=RedisPotentialSession)
        bot = MagicMock()
        session.get_handler_state.side_effect = RuntimeError("redis down")

        with patch(f"{_MODULE}.logger") as mock_logger:
            await try_rerender_potential_card(
                telegram_id=111,
                contact_id=42,
                card_fetcher=card_fetcher,
                session=session,
                bot=bot,
                webapp_url="https://example.com",
            )
        mock_logger.exception.assert_called_once()
        assert mock_logger.exception.call_args[0][0] == "form_rerender_potential_failed"
