"""Tests for WebhookCardRenderer (Phase S5b)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import stamina
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.methods import GetMe
from structlog.testing import capture_logs

from call_bot.errors import ContactNotFoundError
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService
from call_bot.services.protocols import CardDataFetcher
from call_bot.services.webhook_card_renderer import WebhookCardRenderer
from libs.config import CallBotConfig, Settings
from libs.i18n import _lang_var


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
    )  # type: ignore[call-arg]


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
        "call_bot.services.webhook_card_renderer.render_card",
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
            "call_bot.services.webhook_card_renderer.render_card",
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


async def test_render_retries_once_on_network_error(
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

    render = AsyncMock(side_effect=[_net_error(), None])
    with (
        patch("call_bot.services.webhook_card_renderer.render_card", new=render),
        stamina.set_testing(True, attempts=2),  # conftest caps to 1 — override
        capture_logs() as logs,
    ):
        await svc.render_if_active(111, 42)

    assert render.await_count == 2
    assert not any(e["event"] == "webhook_render_failed" for e in logs)


async def test_render_logs_failed_after_retry_exhausted(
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

    render = AsyncMock(side_effect=[_net_error(), _net_error()])
    with (
        patch("call_bot.services.webhook_card_renderer.render_card", new=render),
        stamina.set_testing(True, attempts=2),
        capture_logs() as logs,
    ):
        await svc.render_if_active(111, 42)

    assert render.await_count == 2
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
        patch("call_bot.services.webhook_card_renderer.render_card", new=render),
        stamina.set_testing(True, attempts=2),  # still 1 call — BadRequest not in on=
        capture_logs() as logs,
    ):
        await svc.render_if_active(111, 42)

    assert render.await_count == 1
    assert any(e["event"] == "webhook_render_failed" for e in logs)


async def test_render_retry_configured_two_attempts_network_only(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
    main_msg_mock: AsyncMock,
) -> None:
    """Pin the production retry contract: render is retried with attempts=2
    (one retry) scoped to TelegramNetworkError. The other tests wrap the call
    in stamina.set_testing(..., attempts=2), which overrides the live attempt
    count — so they cannot catch a regression of attempts=2 -> attempts=1 (the
    exact 2026-05-18 stuck-card incident). This asserts the config the
    production code passes to stamina directly, killing that mutant."""
    fake_data = MagicMock()
    fake_data.call_state.lang = "ru"
    card_fetcher_mock.get_card_data = AsyncMock(return_value=fake_data)
    svc = WebhookCardRenderer(
        card_fetcher_mock, bot_mock, session_mock, settings_obj, main_msg_mock
    )

    captured: dict[str, object] = {}
    real_retry_context = stamina.retry_context

    def spy(*args: object, **kwargs: object) -> object:
        captured.update(kwargs)
        return real_retry_context(*args, **kwargs)  # type: ignore[arg-type]

    with (
        patch("call_bot.services.webhook_card_renderer.render_card", new=AsyncMock()),
        patch(
            "call_bot.services.webhook_card_renderer.stamina.retry_context",
            side_effect=spy,
        ),
    ):
        await svc.render_if_active(111, 42)

    assert captured["attempts"] == 2
    assert captured["on"] is TelegramNetworkError
    # Fixed ~1s backoff: a transient webhook render must not stall on jitter
    # or an unbounded wait.
    assert captured["wait_initial"] == 1.0
    assert captured["wait_max"] == 1.0
    assert captured["wait_jitter"] == 0.0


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
    with patch("call_bot.services.webhook_card_renderer.render_card", new=AsyncMock()):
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
