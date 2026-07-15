"""High-level assertion helpers for E2E scenarios (Phase S8 Task 2).

Each helper exists in two shapes (per Skill #1 + #11 diff in the plan):
1. Free function in this module — operates on a plain `dict` payload or
   primitive args. Unit-testable in isolation (`tests/mock_server/tests/
   test_helpers.py`), no MockTelegramBot boot needed.
2. Bound method on `MockTelegramBot` (in `client.py`) that delegates to
   the free function with the right slice of mock state.

Helpers prefer ChatState ("what did the user see?") over Tracker ("what
API call did the bot make?") per `mock-telegram-server` SKILL §"Edit vs
Send Detection".
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from typing import Any, Literal

import pytest
from aiogram.fsm.state import State
from aiogram.fsm.storage.base import DefaultKeyBuilder, StorageKey

# Bot id returned by FakeTelegramServer._handle_get_me — must match for
# FSM key-builder parity in tests that round-trip Redis state.
_BOT_ID_FOR_TEST = 1234567890

# Production wiring uses these settings — tests must match for FSM keys to
# round-trip via the real RedisStorage path.
_KEY_BUILDER = DefaultKeyBuilder(with_destiny=True, with_bot_id=True)

ButtonStyle = Literal["primary", "secondary", "success", "danger"]


# =============================================================================
# Button + keyboard assertions
# =============================================================================


def _walk_buttons(reply_markup: dict[str, Any] | None) -> Iterable[dict[str, Any]]:
    if reply_markup is None:
        return
    for row in reply_markup.get("inline_keyboard", []):
        yield from row


def assert_button_style(
    message_payload: dict[str, Any],
    *,
    button_text: str,
    expected: ButtonStyle,
) -> None:
    """Assert a button matching `button_text` has the given Bot API 9.4 `style`."""
    rm = message_payload.get("reply_markup")
    for btn in _walk_buttons(rm):
        if button_text in btn.get("text", ""):
            actual = btn.get("style")
            assert actual == expected, (
                f"button {btn['text']!r}: expected style {expected!r}, got {actual!r}"
            )
            return
    raise AssertionError(f"no button matching {button_text!r} in keyboard")


def assert_inline_button_styles(
    message_payload: dict[str, Any], mapping: dict[str, ButtonStyle]
) -> None:
    """Batch-assert multiple buttons' colored styles in one keyboard."""
    rm = message_payload.get("reply_markup")
    found: dict[str, str | None] = {}
    for btn in _walk_buttons(rm):
        text = btn.get("text", "")
        for label in mapping:
            if label in text and label not in found:
                found[label] = btn.get("style")
    missing = set(mapping) - set(found)
    assert not missing, f"buttons not found: {sorted(missing)}"
    mismatches = {
        label: (found[label], mapping[label])
        for label in mapping
        if found[label] != mapping[label]
    }
    assert not mismatches, f"style mismatches (got, expected): {mismatches}"


def assert_inline_keyboard_grid(
    message_payload: dict[str, Any], *, rows: int, cols: int
) -> None:
    """Validate the inline keyboard has at least `rows` rows of `cols` cols.

    Extra rows after the first `rows` are tolerated (e.g. a reset/back row
    appended to a 5x2 filter menu).
    """
    rm = message_payload.get("reply_markup") or {}
    grid = rm.get("inline_keyboard") or []
    assert len(grid) >= rows, f"expected at least {rows} rows, got {len(grid)}"
    for i, row in enumerate(grid[:rows]):
        assert len(row) == cols, f"row {i}: expected {cols} cols, got {len(row)} cols"


def assert_no_button_styles_red_unless_zero(
    message_payload: dict[str, Any],
    *,
    expected: dict[str, dict[str, Any]],
) -> None:
    """Filter-menu invariant: each label maps to expected style by count + active flag.

    `expected` shape: `{label: {"count": int, "active": bool}}`. Derived rule:
    - count == 0 → "danger"
    - active is True → "success"
    - otherwise → "primary"
    """
    derived: dict[str, ButtonStyle] = {}
    for label, info in expected.items():
        if info.get("count", 0) == 0:
            derived[label] = "danger"
        elif info.get("active"):
            derived[label] = "success"
        else:
            derived[label] = "primary"
    assert_inline_button_styles(message_payload, derived)


def assert_callback_data_under_limit(message_payload: dict[str, Any]) -> None:
    """Defense in depth — assert every callback_data ≤ 64 UTF-8 bytes."""
    for btn in _walk_buttons(message_payload.get("reply_markup")):
        cb = btn.get("callback_data")
        if cb is None:
            continue
        size = len(cb.encode("utf-8"))
        assert size <= 64, (
            f"button {btn.get('text')!r}: callback_data {size} bytes > 64"
        )


def assert_message_html_bold(message_payload: dict[str, Any], text: str) -> None:
    """Assert the message text contains `<b>{text}</b>` AND parse_mode is HTML."""
    body = message_payload.get("text") or message_payload.get("caption") or ""
    assert f"<b>{text}</b>" in body, (
        f"<b>{text}</b> not found in message body: {body[:200]!r}"
    )
    parse_mode = message_payload.get("parse_mode")
    assert parse_mode == "HTML", f"expected parse_mode='HTML', got {parse_mode!r}"


# =============================================================================
# Tracker-based accessors
# =============================================================================


def last_edit_message(mock_bot: Any) -> dict[str, Any] | None:
    """Return the last `editMessageText` request payload (raw dict), or None."""
    edits = mock_bot._server.tracker.get_edit_message_text_requests()
    return edits[-1].data if edits else None


def assert_last_edit_parse_mode(mock_bot: Any, expected: str = "HTML") -> None:
    last = last_edit_message(mock_bot)
    assert last is not None, "no editMessageText calls were made"
    actual = last.get("parse_mode")
    assert actual == expected, (
        f"last editMessageText parse_mode: expected {expected!r}, got {actual!r}"
    )


def assert_callback_answered_with_text(mock_bot: Any, expected_text: str) -> None:
    """Assert most recent answerCallbackQuery had text containing `expected_text`."""
    answers = mock_bot._server.tracker.get_answer_callback_query_requests()
    assert answers, "no callback queries were answered"
    actual = answers[-1].data.get("text", "") or ""
    assert expected_text in actual, (
        f"callback answer text mismatch: expected substring "
        f"{expected_text!r}, got {actual!r}"
    )


# =============================================================================
# Logging helpers
# =============================================================================


def assert_no_unhandled_errors(caplog: pytest.LogCaptureFixture) -> None:
    """Scan caplog for ERROR-level entries; fail with a list of offenders.

    Project's `libs/core/logging_config.py` uses ProcessorFormatter to forward
    structlog events to stdlib's `caplog`, so this captures both.
    """
    bad = [
        r
        for r in caplog.records
        if r.levelno >= logging.ERROR
        or "unhandled_error" in (r.message or "")
        or r.exc_info is not None
    ]
    assert not bad, "unhandled errors during scenario: " + ", ".join(
        f"{r.levelname} {r.message}" for r in bad
    )


# =============================================================================
# FSM seeding (for restart-survival tests)
# =============================================================================


async def seed_fsm_state(
    redis: Any,
    *,
    telegram_id: int,
    chat_id: int,
    state: State,
    data: dict[str, Any],
    bot_id: int = _BOT_ID_FOR_TEST,
) -> None:
    """Pre-seed RedisStorage state directly. Mirrors production wiring exactly.

    Used by 1.H.4 `e2e_state_survives_bot_restart` — boots a fresh
    Dispatcher and asserts the seeded state survives.
    """
    key = StorageKey(bot_id=bot_id, chat_id=chat_id, user_id=telegram_id)
    state_key = _KEY_BUILDER.build(key, "state")
    data_key = _KEY_BUILDER.build(key, "data")
    if state.state is not None:
        await redis.set(state_key, state.state)
    if data:
        await redis.set(data_key, json.dumps(data))


def topic_storage_key(
    chat_id: int,
    thread_id: int | None,
    bot_id: int = _BOT_ID_FOR_TEST,
) -> StorageKey:
    """The CHAT_TOPIC storage key of a group topic (ф5а D1): the dispatcher
    keys group dialog state by (chat, chat, thread) — user_id IS chat_id. A
    group test that seeds/reads FSM state through a (chat, user) key would
    silently address a context production no longer writes."""
    return StorageKey(
        bot_id=bot_id, chat_id=chat_id, user_id=chat_id, thread_id=thread_id
    )


async def simulate_legacy_s5b_session(
    redis: Any, telegram_id: int, *, anchor_msg_id: int
) -> None:
    """Pre-seed the legacy `keyboard_anchor_msg_id` field directly in Redis.

    Used by 1.A.4 `e2e_start_legacy_drain` — drives `RedisTraineeSession.
    drain_legacy_keyboard_anchor` from a state matching the pre-S5c codebase.

    Field name mirrors `_LEGACY_ANCHOR_FIELD` in `redis_session.py:42` —
    intentionally a string literal here to keep the helper independent of
    production module layout.
    """
    await redis.hset(
        f"call:session:{telegram_id}",
        "keyboard_anchor_msg_id",
        str(anchor_msg_id),
    )
