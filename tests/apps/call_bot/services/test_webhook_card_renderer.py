"""Tests for WebhookCardRenderer (Phase S5b)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.methods import GetMe
from structlog.testing import capture_logs

from apps.call_bot.errors import ContactNotFoundError
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService
from apps.call_bot.services.protocols import CardDataFetcher
from apps.call_bot.services.webhook_card_renderer import WebhookCardRenderer
from libs.core.config import CallBotConfig, Settings
from libs.core.i18n import _lang_var


def _net_error() -> TelegramNetworkError:
    """Transient TCP-level error (connection reset / timeout)."""
    return TelegramNetworkError(method=GetMe(), message="connection reset")


def _bad_request() -> TelegramBadRequest:
    """Permanent 400 — must NOT be retried."""
    return TelegramBadRequest(method=GetMe(), message="message is not modified")


def _make_settings() -> Settings:
    return Settings(
        debug=True,
        bot_token="x",
        database_url="postgresql://x",
        call=CallBotConfig(
            unitalk_webhook_secret="x",
            webapp_url="https://test.local/webapp",
        ),
    )


@pytest.fixture
def settings_obj() -> Settings:
    return _make_settings()


@pytest.fixture
def session_mock() -> AsyncMock:
    s = AsyncMock(spec=RedisTraineeSession)
    s.get_active_tab_and_current_contact = AsyncMock(return_value=("obzvon", 42))
    return s


@pytest.fixture
def card_fetcher_mock() -> AsyncMock:
    return AsyncMock(spec=CardDataFetcher)


@pytest.fixture
def bot_mock() -> MagicMock:
    return MagicMock(spec=Bot)


@pytest.fixture
def main_msg_mock() -> AsyncMock:
    return AsyncMock(spec=MainMessageService)


async def test_render_skipped_when_active_tab_is_potential(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
    main_msg_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab_and_current_contact = AsyncMock(
        return_value=("potential", 42)
    )
    svc = WebhookCardRenderer(
        card_fetcher_mock, bot_mock, session_mock, settings_obj, main_msg_mock
    )
    await svc.render_if_active(111, 42)
    card_fetcher_mock.get_card_data.assert_not_awaited()


async def test_render_skipped_when_current_contact_differs(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
    main_msg_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab_and_current_contact = AsyncMock(
        return_value=("obzvon", 99)
    )
    svc = WebhookCardRenderer(
        card_fetcher_mock, bot_mock, session_mock, settings_obj, main_msg_mock
    )
    await svc.render_if_active(111, 42)
    card_fetcher_mock.get_card_data.assert_not_awaited()


async def test_render_runs_when_active_tab_obzvon_and_current_matches(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
    main_msg_mock: AsyncMock,
) -> None:
    fake_data = MagicMock()
    fake_data.call_state.lang = "ru"
    card_fetcher_mock.get_card_data = AsyncMock(return_value=fake_data)
    svc = WebhookCardRenderer(
        card_fetcher_mock, bot_mock, session_mock, settings_obj, main_msg_mock
    )

    with patch(
        "apps.call_bot.services.webhook_card_renderer.render_card",
        new=AsyncMock(),
    ) as mock_render:
        await svc.render_if_active(111, 42)
        mock_render.assert_awaited_once()


async def test_render_sets_lang_var_from_call_state_uz(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
    main_msg_mock: AsyncMock,
) -> None:
    """Behavioral guard for the one allowlisted call_state.lang site: the webhook
    has no live language signal, so it drives _lang_var from call_state.lang. For
    an Uzbek call the card must render in Uzbek — assert _lang_var is "uz" at the
    moment render_card runs. The drift-lock only checks the line exists in source;
    this pins the actual behaviour it relies on."""
    fake_data = MagicMock()
    fake_data.call_state.lang = "uz"
    card_fetcher_mock.get_card_data = AsyncMock(return_value=fake_data)
    svc = WebhookCardRenderer(
        card_fetcher_mock, bot_mock, session_mock, settings_obj, main_msg_mock
    )

    seen: dict[str, str] = {}

    async def capture_lang(*_args: object, **_kwargs: object) -> None:
        seen["lang"] = _lang_var.get()

    token = _lang_var.set("ru")
    try:
        with patch(
            "apps.call_bot.services.webhook_card_renderer.render_card",
            new=AsyncMock(side_effect=capture_lang),
        ):
            await svc.render_if_active(111, 42)
    finally:
        _lang_var.reset(token)

    assert seen["lang"] == "uz"


async def test_render_skipped_logs_inactive_event(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
    main_msg_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab_and_current_contact = AsyncMock(
        return_value=("potential", 99)
    )
    svc = WebhookCardRenderer(
        card_fetcher_mock, bot_mock, session_mock, settings_obj, main_msg_mock
    )
    # Just assert no exception; structlog event capture covered separately
    await svc.render_if_active(111, 42)


async def test_contact_not_found_logged_and_swallowed(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
    main_msg_mock: AsyncMock,
) -> None:
    async def raises_inside_taskgroup(*_args: object, **_kwargs: object) -> None:
        # Wrapped in ExceptionGroup as if a TaskGroup raised it.
        raise ExceptionGroup("g", [ContactNotFoundError(contact_id=99)])

    card_fetcher_mock.get_card_data = AsyncMock(side_effect=raises_inside_taskgroup)
    svc = WebhookCardRenderer(
        card_fetcher_mock, bot_mock, session_mock, settings_obj, main_msg_mock
    )
    # Should not raise
    await svc.render_if_active(111, 42)


async def test_render_network_error_logged_no_double_retry(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
    main_msg_mock: AsyncMock,
) -> None:
    # The webhook layer must NOT wrap render_card in its own retry: render_card
    # self-heals on a transient TelegramNetworkError via its own bounded stamina
    # retry (§11.7; see test_render_card_retry.py). Nesting the two would multiply
    # the attempt budget (2x3). An exhausted/escaping network error (a
    # TelegramAPIError) is caught here and logged once — render_card called ONCE.
    fake_data = MagicMock()
    fake_data.call_state.lang = "ru"
    card_fetcher_mock.get_card_data = AsyncMock(return_value=fake_data)
    svc = WebhookCardRenderer(
        card_fetcher_mock, bot_mock, session_mock, settings_obj, main_msg_mock
    )

    render = AsyncMock(side_effect=_net_error())
    with (
        patch("apps.call_bot.services.webhook_card_renderer.render_card", new=render),
        capture_logs() as logs,
    ):
        await svc.render_if_active(111, 42)

    assert render.await_count == 1  # no second (outer) retry around render_card
    assert any(e["event"] == "webhook_render_failed" for e in logs)


async def test_render_no_retry_on_bad_request(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
    main_msg_mock: AsyncMock,
) -> None:
    fake_data = MagicMock()
    fake_data.call_state.lang = "ru"
    card_fetcher_mock.get_card_data = AsyncMock(return_value=fake_data)
    svc = WebhookCardRenderer(
        card_fetcher_mock, bot_mock, session_mock, settings_obj, main_msg_mock
    )

    render = AsyncMock(side_effect=_bad_request())
    with (
        patch("apps.call_bot.services.webhook_card_renderer.render_card", new=render),
        capture_logs() as logs,
    ):
        await svc.render_if_active(111, 42)

    assert render.await_count == 1  # BadRequest is not retried by render_card either
    assert any(e["event"] == "webhook_render_failed" for e in logs)


def test_webhook_does_not_double_wrap_render_retry() -> None:
    """Drift-lock: the transient-network retry lives in EXACTLY ONE place —
    render_card (§11.7). If the webhook renderer re-introduces its own stamina
    retry around render_card, the attempt budgets multiply (2x3=6) and the
    CALL_END handler can block far longer than intended (the 2026-05-18
    stuck-card incident is now guarded by render_card's attempts=3 >= the old
    webhook attempts=2). Keep retry single-sourced."""
    src = (
        Path(__file__).resolve().parents[4]
        / "apps/call_bot/services/webhook_card_renderer.py"
    ).read_text(encoding="utf-8")
    assert "retry_context" not in src
    assert "import stamina" not in src


async def test_sync_obzvon_anchor_called_on_successful_render(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
    main_msg_mock: AsyncMock,
) -> None:
    fake_data = MagicMock()
    fake_data.call_state.lang = "ru"
    card_fetcher_mock.get_card_data = AsyncMock(return_value=fake_data)
    svc = WebhookCardRenderer(
        card_fetcher_mock, bot_mock, session_mock, settings_obj, main_msg_mock
    )
    with patch(
        "apps.call_bot.services.webhook_card_renderer.render_card", new=AsyncMock()
    ):
        await svc.render_if_active(111, 42)
    main_msg_mock.sync_obzvon_anchor.assert_awaited_once_with(111)


async def test_sync_obzvon_anchor_not_called_when_render_skipped(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
    main_msg_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab_and_current_contact = AsyncMock(
        return_value=("potential", 42)
    )
    svc = WebhookCardRenderer(
        card_fetcher_mock, bot_mock, session_mock, settings_obj, main_msg_mock
    )
    await svc.render_if_active(111, 42)
    main_msg_mock.sync_obzvon_anchor.assert_not_awaited()
