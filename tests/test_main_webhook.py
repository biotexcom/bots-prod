"""Webhook setup must never crash startup (DuckDNS-outage resilience).

A transient `set_webhook` failure (Telegram cannot resolve the webhook host) must
not bubble out of startup — the app comes up `healthy` and a supervised background
task keeps retrying until the webhook sticks. These are sync-fixture async tests
under pytest-asyncio auto mode.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from fastapi import FastAPI

import main


def test_prod_dns_error_is_a_caught_type() -> None:
    # The real prod failure is TelegramBadRequest("bad webhook: Failed to resolve
    # host"). Lock that it is a TelegramAPIError, i.e. inside _setup_webhook's
    # except tuple — otherwise the resilience would not apply to the actual error.
    assert issubclass(TelegramBadRequest, TelegramAPIError)


async def test_setup_webhook_success_schedules_no_task() -> None:
    bot = AsyncMock()
    app = FastAPI()
    await main._setup_webhook(app, bot, "https://x/webhook/telegram", "sec")
    bot.set_webhook.assert_awaited_once()
    assert getattr(app.state, "webhook_task", None) is None


async def test_setup_webhook_defers_on_failure_without_raising() -> None:
    bot = AsyncMock()
    bot.set_webhook.side_effect = OSError("Temporary failure in name resolution")
    app = FastAPI()
    # MUST NOT raise — startup continues.
    await main._setup_webhook(app, bot, "https://x/webhook/telegram", "sec")
    task = app.state.webhook_task
    assert isinstance(task, asyncio.Task)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_set_webhook_forever_retries_then_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())  # no real backoff wait
    bot = AsyncMock()
    boom = OSError("Temporary failure in name resolution")
    bot.set_webhook.side_effect = [boom, boom, None]  # two failures, then success
    await main._set_webhook_forever(bot, "https://x/webhook/telegram", "sec")
    assert bot.set_webhook.await_count == 3


async def test_set_webhook_forever_is_cancellable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Never succeeds; cancellation (shutdown) must propagate cleanly.
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    bot = AsyncMock()
    bot.set_webhook.side_effect = OSError("boom")
    task = asyncio.create_task(
        main._set_webhook_forever(bot, "https://x/webhook/telegram", "sec")
    )
    await asyncio.sleep(0)  # let it run an iteration
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


def test_resolve_webhook_ip_prod_returns_pin() -> None:
    s = SimpleNamespace(telegram_webhook_ip="3.66.137.254")
    assert main._resolve_webhook_ip(s, use_ngrok=False) == "3.66.137.254"


def test_resolve_webhook_ip_empty_returns_none() -> None:
    s = SimpleNamespace(telegram_webhook_ip="")
    assert main._resolve_webhook_ip(s, use_ngrok=False) is None


def test_resolve_webhook_ip_ngrok_forces_none() -> None:
    s = SimpleNamespace(telegram_webhook_ip="3.66.137.254")
    assert main._resolve_webhook_ip(s, use_ngrok=True) is None


def test_resolve_webhook_ip_missing_attr_falls_back_to_none() -> None:
    # The duck-typed getattr default the docstring advertises: a settings object
    # without the attribute degrades safely to None (DNS fallback), never raises.
    assert main._resolve_webhook_ip(object(), use_ngrok=False) is None


async def test_setup_webhook_passes_ip_address() -> None:
    bot = AsyncMock()
    app = FastAPI()
    await main._setup_webhook(
        app, bot, "https://x/webhook/telegram", "sec", ip="1.2.3.4"
    )
    bot.set_webhook.assert_awaited_once_with(
        "https://x/webhook/telegram", secret_token="sec", ip_address="1.2.3.4"
    )


async def test_setup_webhook_default_ip_is_none() -> None:
    bot = AsyncMock()
    app = FastAPI()
    await main._setup_webhook(app, bot, "https://x/webhook/telegram", "sec")
    bot.set_webhook.assert_awaited_once_with(
        "https://x/webhook/telegram", secret_token="sec", ip_address=None
    )


async def test_set_webhook_forever_passes_ip_each_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(asyncio, "sleep", AsyncMock())
    bot = AsyncMock()
    bot.set_webhook.side_effect = [OSError("dns"), None]  # one failure, then success
    await main._set_webhook_forever(
        bot, "https://x/webhook/telegram", "sec", ip="1.2.3.4"
    )
    assert bot.set_webhook.await_count == 2
    for call in bot.set_webhook.await_args_list:
        assert call.kwargs["ip_address"] == "1.2.3.4"
