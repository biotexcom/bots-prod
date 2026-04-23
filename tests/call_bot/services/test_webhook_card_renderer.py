"""Tests for WebhookCardRenderer (Phase S5b)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Bot

from call_bot.errors import ContactNotFoundError
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from call_bot.services.webhook_card_renderer import WebhookCardRenderer
from libs.config import CallBotConfig, Settings


def _make_settings() -> Settings:
    return Settings(
        debug=True,
        bot_token="x",
        database_url="postgresql://x",
        call=CallBotConfig(
            unitalk_webhook_secret="x",
            webapp_url="https://test.local/webapp",
        ),
    )  # type: ignore[call-arg]


@pytest.fixture
def settings_obj() -> Settings:
    return _make_settings()


@pytest.fixture
def session_mock() -> AsyncMock:
    s = AsyncMock(spec=RedisTraineeSession)
    s.get_active_tab_and_current_contact = AsyncMock(
        return_value=("obzvon", 42)
    )
    return s


@pytest.fixture
def card_fetcher_mock() -> AsyncMock:
    return AsyncMock(spec=CardDataFetcher)


@pytest.fixture
def bot_mock() -> MagicMock:
    return MagicMock(spec=Bot)


async def test_render_skipped_when_active_tab_is_potential(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
) -> None:
    session_mock.get_active_tab_and_current_contact = AsyncMock(
        return_value=("potential", 42)
    )
    svc = WebhookCardRenderer(card_fetcher_mock, bot_mock, session_mock, settings_obj)
    await svc.render_if_active(111, 42)
    card_fetcher_mock.get_card_data.assert_not_awaited()


async def test_render_skipped_when_current_contact_differs(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
) -> None:
    session_mock.get_active_tab_and_current_contact = AsyncMock(
        return_value=("obzvon", 99)
    )
    svc = WebhookCardRenderer(card_fetcher_mock, bot_mock, session_mock, settings_obj)
    await svc.render_if_active(111, 42)
    card_fetcher_mock.get_card_data.assert_not_awaited()


async def test_render_runs_when_active_tab_obzvon_and_current_matches(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
) -> None:
    fake_data = MagicMock()
    fake_data.call_state.lang = "ru"
    card_fetcher_mock.get_card_data = AsyncMock(return_value=fake_data)
    svc = WebhookCardRenderer(card_fetcher_mock, bot_mock, session_mock, settings_obj)

    with patch(
        "call_bot.services.webhook_card_renderer.render_card",
        new=AsyncMock(),
    ) as mock_render:
        await svc.render_if_active(111, 42)
        mock_render.assert_awaited_once()


async def test_render_skipped_logs_inactive_event(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
) -> None:
    session_mock.get_active_tab_and_current_contact = AsyncMock(
        return_value=("potential", 99)
    )
    svc = WebhookCardRenderer(card_fetcher_mock, bot_mock, session_mock, settings_obj)
    # Just assert no exception; structlog event capture covered separately
    await svc.render_if_active(111, 42)


async def test_contact_not_found_logged_and_swallowed(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
) -> None:
    async def raises_inside_taskgroup(*_args: object, **_kwargs: object) -> None:
        # Wrapped in ExceptionGroup as if a TaskGroup raised it.
        raise ExceptionGroup("g", [ContactNotFoundError(contact_id=99)])

    card_fetcher_mock.get_card_data = AsyncMock(side_effect=raises_inside_taskgroup)
    svc = WebhookCardRenderer(card_fetcher_mock, bot_mock, session_mock, settings_obj)
    # Should not raise
    await svc.render_if_active(111, 42)
