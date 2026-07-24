"""fix-1 T1 — session-level transient retry (F2-38 + доп).

The four live 2026-07-22 failures (10:27, 10:58, 11:54, 15:19) were all
edit-class calls dying on «Connection reset by peer» — the retry layer must
absorb exactly that class and NOTHING send-shaped."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import stamina
from aiogram.exceptions import (
    TelegramEntityTooLarge,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from aiogram.methods import DeleteMessage, EditMessageText, SendMessage
from aiogram.methods.base import TelegramMethod

from libs.telegram.transient_retry import (
    RETRY_ATTEMPTS,
    RETRYABLE_API_METHODS,
    TelegramTransientRetryMiddleware,
)

# asyncio_mode = "auto" (testing.md §1) — async tests need no marker, and a
# module-level one would warn on the two sync assertions below.


def _edit() -> EditMessageText:
    return EditMessageText(chat_id=1, message_id=2, text="x")


def _send() -> SendMessage:
    return SendMessage(chat_id=1, text="x")


class _FakeRequest:
    """Scripted make_request: raises/returns per the outcomes list."""

    def __init__(self, outcomes: list[object]) -> None:
        self.calls = 0
        self._outcomes = outcomes

    async def __call__(self, bot: object, method: object) -> object:
        self.calls += 1
        out = self._outcomes[min(self.calls - 1, len(self._outcomes) - 1)]
        if isinstance(out, BaseException):
            raise out
        return out


def _net(method: TelegramMethod[Any]) -> TelegramNetworkError:
    return TelegramNetworkError(
        method=method, message="ClientOSError: Connection reset by peer"
    )


async def test_edit_survives_two_network_resets() -> None:
    mw = TelegramTransientRetryMiddleware()
    method = _edit()
    fake = _FakeRequest([_net(method), _net(method), "ok"])
    with stamina.set_testing(True, attempts=3):
        result = await mw(fake, None, method)  # type: ignore[arg-type]
    assert result == "ok"  # type: ignore[comparison-overlap]
    assert fake.calls == 3


async def test_server_error_is_retried() -> None:
    mw = TelegramTransientRetryMiddleware()
    method = _edit()
    err = TelegramServerError(method=method, message="Bad Gateway")
    fake = _FakeRequest([err, "ok"])
    with stamina.set_testing(True, attempts=3):
        assert await mw(fake, None, method) == "ok"  # type: ignore[arg-type, comparison-overlap]
    assert fake.calls == 2


async def test_send_is_never_retried() -> None:
    """A retried send after an ambiguous death can duplicate a confirm
    screen — sends are OUT of the retry set by design."""
    mw = TelegramTransientRetryMiddleware()
    method = _send()
    fake = _FakeRequest([_net(method)])
    with stamina.set_testing(True, attempts=3), pytest.raises(TelegramNetworkError):
        await mw(fake, None, method)  # type: ignore[arg-type]
    assert fake.calls == 1


async def test_retry_after_propagates_untouched() -> None:
    """Flood control is GroupSender's alone (hand-off gotcha)."""
    mw = TelegramTransientRetryMiddleware()
    method = _edit()
    err = TelegramRetryAfter(
        method=method, message="Too Many Requests: retry after 3", retry_after=3
    )
    fake = _FakeRequest([err])
    with stamina.set_testing(True, attempts=3), pytest.raises(TelegramRetryAfter):
        await mw(fake, None, method)  # type: ignore[arg-type]
    assert fake.calls == 1


async def test_entity_too_large_is_not_retried() -> None:
    """413 subclasses TelegramNetworkError but is a hard failure."""
    mw = TelegramTransientRetryMiddleware()
    method = _edit()
    err = TelegramEntityTooLarge(method=method, message="Request Entity Too Large")
    fake = _FakeRequest([err])
    with stamina.set_testing(True, attempts=3), pytest.raises(TelegramEntityTooLarge):
        await mw(fake, None, method)  # type: ignore[arg-type]
    assert fake.calls == 1


async def test_delete_is_retryable() -> None:
    mw = TelegramTransientRetryMiddleware()
    method = DeleteMessage(chat_id=1, message_id=2)
    fake = _FakeRequest([_net(method), "ok"])
    with stamina.set_testing(True, attempts=3):
        assert await mw(fake, None, method) == "ok"  # type: ignore[arg-type, comparison-overlap]
    assert fake.calls == 2


def test_retry_set_contains_no_send_class_method() -> None:
    banned_prefixes = ("send", "create", "copy", "forward")
    assert not {m for m in RETRYABLE_API_METHODS if m.startswith(banned_prefixes)}


def test_bot_provider_registers_the_middleware() -> None:
    """The layer only exists if the ONE Bot construction site wires it."""
    src = Path("libs/providers/infra.py").read_text(encoding="utf-8")
    assert "TelegramTransientRetryMiddleware" in src


def test_retry_attempts_constant_is_pinned() -> None:
    """Post-work mutation gap: `stamina.set_testing(True, attempts=3)` in every
    behaviour test OVERRIDES whatever `attempts` production passes, so the
    configured constant itself is otherwise never red — pin it. 1 disables the
    feature; a big value hammers Telegram after a real outage (owner: «пару
    раз», F2-38)."""
    assert RETRY_ATTEMPTS == 3
