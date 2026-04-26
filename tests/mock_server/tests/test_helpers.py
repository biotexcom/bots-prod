"""Meta-tests for the Phase S8 Task 2 helper API.

Each helper has positive + negative cases. PM-S8-3 mitigation: helpers
might assert against fields the mock doesn't record — meta-tests bind
the contract.
"""

from __future__ import annotations

import logging
from typing import Any
from unittest.mock import MagicMock

import pytest

from tests.mock_server.helpers import (
    assert_button_style,
    assert_callback_data_under_limit,
    assert_inline_button_styles,
    assert_inline_keyboard_grid,
    assert_message_html_bold,
    assert_no_button_styles_red_unless_zero,
    assert_no_unhandled_errors,
    last_edit_message,
)


def _msg(*buttons: dict[str, Any]) -> dict[str, Any]:
    return {"reply_markup": {"inline_keyboard": [list(buttons)]}}


def _btn(
    text: str, *, callback_data: str = "x", style: str | None = None
) -> dict[str, Any]:
    btn: dict[str, Any] = {"text": text, "callback_data": callback_data}
    if style is not None:
        btn["style"] = style
    return btn


# =============================================================================
# assert_button_style
# =============================================================================


def test_assert_button_style_passes_when_match() -> None:
    assert_button_style(
        _msg(_btn("📜 История", style="danger")),
        button_text="История",
        expected="danger",
    )


def test_assert_button_style_fails_when_mismatch() -> None:
    with pytest.raises(AssertionError, match="expected style 'success', got 'primary'"):
        assert_button_style(
            _msg(_btn("История", style="primary")),
            button_text="История",
            expected="success",
        )


def test_assert_button_style_fails_when_button_missing() -> None:
    with pytest.raises(AssertionError, match="no button matching 'Foo'"):
        assert_button_style(
            _msg(_btn("История", style="primary")),
            button_text="Foo",
            expected="primary",
        )


def test_assert_button_style_fails_when_style_absent() -> None:
    with pytest.raises(AssertionError, match="got None"):
        assert_button_style(
            _msg(_btn("История")),
            button_text="История",
            expected="primary",
        )


# =============================================================================
# assert_inline_button_styles
# =============================================================================


def test_assert_inline_button_styles_passes_when_all_match() -> None:
    msg = _msg(
        _btn("A", style="success"),
        _btn("B", style="danger"),
        _btn("C", style="primary"),
    )
    assert_inline_button_styles(
        msg, {"A": "success", "B": "danger", "C": "primary"}
    )


def test_assert_inline_button_styles_fails_on_mismatch() -> None:
    msg = _msg(_btn("A", style="primary"))
    with pytest.raises(AssertionError, match="style mismatches"):
        assert_inline_button_styles(msg, {"A": "success"})


def test_assert_inline_button_styles_fails_on_missing_label() -> None:
    msg = _msg(_btn("A", style="primary"))
    with pytest.raises(AssertionError, match="not found"):
        assert_inline_button_styles(msg, {"B": "primary"})


# =============================================================================
# assert_inline_keyboard_grid
# =============================================================================


def test_assert_inline_keyboard_grid_passes_5x2() -> None:
    rows = [
        [_btn("a"), _btn("b")],
        [_btn("c"), _btn("d")],
        [_btn("e"), _btn("f")],
        [_btn("g"), _btn("h")],
        [_btn("i"), _btn("j")],
        [_btn("reset")],  # extra trailing row tolerated
    ]
    payload = {"reply_markup": {"inline_keyboard": rows}}
    assert_inline_keyboard_grid(payload, rows=5, cols=2)


def test_assert_inline_keyboard_grid_fails_wrong_cols() -> None:
    payload = {
        "reply_markup": {"inline_keyboard": [[_btn("a"), _btn("b"), _btn("c")]]}
    }
    with pytest.raises(AssertionError, match="expected 2 cols, got 3 cols"):
        assert_inline_keyboard_grid(payload, rows=1, cols=2)


def test_assert_inline_keyboard_grid_fails_too_few_rows() -> None:
    payload = {"reply_markup": {"inline_keyboard": [[_btn("a")]]}}
    with pytest.raises(AssertionError, match="expected at least 5 rows, got 1"):
        assert_inline_keyboard_grid(payload, rows=5, cols=1)


# =============================================================================
# assert_no_button_styles_red_unless_zero
# =============================================================================


def test_assert_no_button_styles_red_unless_zero_passes() -> None:
    msg = _msg(
        _btn("NEW", style="danger"),
        _btn("HOT", style="success"),
        _btn("WAITING", style="primary"),
    )
    assert_no_button_styles_red_unless_zero(
        msg,
        expected={
            "NEW": {"count": 0, "active": False},
            "HOT": {"count": 5, "active": True},
            "WAITING": {"count": 3, "active": False},
        },
    )


def test_assert_no_button_styles_red_unless_zero_fails_when_active_not_green() -> None:
    msg = _msg(_btn("HOT", style="primary"))
    with pytest.raises(AssertionError, match="style mismatches"):
        assert_no_button_styles_red_unless_zero(
            msg, expected={"HOT": {"count": 5, "active": True}}
        )


# =============================================================================
# assert_callback_data_under_limit
# =============================================================================


def test_assert_callback_data_under_limit_passes() -> None:
    msg = _msg(_btn("a", callback_data="x" * 64))
    assert_callback_data_under_limit(msg)


def test_assert_callback_data_under_limit_fails_at_65() -> None:
    msg = _msg(_btn("a", callback_data="x" * 65))
    with pytest.raises(AssertionError, match="65 bytes > 64"):
        assert_callback_data_under_limit(msg)


# =============================================================================
# assert_message_html_bold
# =============================================================================


def test_assert_message_html_bold_passes() -> None:
    payload = {"text": "Hello <b>World</b>", "parse_mode": "HTML"}
    assert_message_html_bold(payload, "World")


def test_assert_message_html_bold_fails_when_text_missing() -> None:
    payload = {"text": "no bold", "parse_mode": "HTML"}
    with pytest.raises(AssertionError, match="<b>World</b>"):
        assert_message_html_bold(payload, "World")


def test_assert_message_html_bold_fails_when_parse_mode_missing() -> None:
    payload = {"text": "<b>X</b>"}  # parse_mode None
    with pytest.raises(AssertionError, match="parse_mode"):
        assert_message_html_bold(payload, "X")


# =============================================================================
# last_edit_message + assert_callback_answered_with_text
# =============================================================================


def _mock_bot_with_edits(edits: list[dict[str, Any]]) -> MagicMock:
    mb = MagicMock()
    mb._server.tracker.get_edit_message_text_requests.return_value = [
        MagicMock(data=d) for d in edits
    ]
    mb._server.tracker.get_answer_callback_query_requests.return_value = []
    return mb


def test_last_edit_message_returns_latest_payload() -> None:
    mb = _mock_bot_with_edits([{"text": "first"}, {"text": "second"}])
    assert last_edit_message(mb) == {"text": "second"}


def test_last_edit_message_returns_none_when_no_edits() -> None:
    mb = _mock_bot_with_edits([])
    assert last_edit_message(mb) is None


def test_assert_callback_answered_with_text_passes() -> None:
    from tests.mock_server.helpers import assert_callback_answered_with_text

    mb = MagicMock()
    mb._server.tracker.get_answer_callback_query_requests.return_value = [
        MagicMock(data={"text": "Эта вкладка уже активна"})
    ]
    assert_callback_answered_with_text(mb, "уже активна")


def test_assert_callback_answered_with_text_fails_when_substring_missing() -> None:
    from tests.mock_server.helpers import assert_callback_answered_with_text

    mb = MagicMock()
    mb._server.tracker.get_answer_callback_query_requests.return_value = [
        MagicMock(data={"text": "Что-то другое"})
    ]
    with pytest.raises(AssertionError, match="callback answer text mismatch"):
        assert_callback_answered_with_text(mb, "уже активна")


def test_assert_callback_answered_with_text_fails_when_no_answers() -> None:
    from tests.mock_server.helpers import assert_callback_answered_with_text

    mb = MagicMock()
    mb._server.tracker.get_answer_callback_query_requests.return_value = []
    with pytest.raises(AssertionError, match="no callback queries"):
        assert_callback_answered_with_text(mb, "anything")


# =============================================================================
# assert_no_unhandled_errors
# =============================================================================


def test_assert_no_unhandled_errors_passes_with_clean_caplog(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO):
        logging.getLogger("test").info("normal info")
    assert_no_unhandled_errors(caplog)


def test_assert_no_unhandled_errors_fails_on_error_record(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.ERROR):
        logging.getLogger("test").error("kaboom")
    with pytest.raises(AssertionError, match="kaboom"):
        assert_no_unhandled_errors(caplog)


# =============================================================================
# seed_fsm_state (FakeRedis round-trip — PM-S8-6)
# =============================================================================


@pytest.mark.asyncio
async def test_seed_fsm_state_round_trips_via_keybuilder() -> None:
    from aiogram.fsm.state import State, StatesGroup
    from fakeredis.aioredis import FakeRedis

    from tests.mock_server.helpers import seed_fsm_state

    class TestSG(StatesGroup):
        active = State()

    redis: Any = FakeRedis(decode_responses=True)
    await seed_fsm_state(
        redis,
        telegram_id=70_007,
        chat_id=70_007,
        state=TestSG.active,
        data={"contact_id": 42},
    )

    # Read back via the same key-builder rules — PM-S8-6 round-trip lock.
    from aiogram.fsm.storage.base import DefaultKeyBuilder, StorageKey

    kb = DefaultKeyBuilder(with_destiny=True, with_bot_id=True)
    key = StorageKey(bot_id=1234567890, chat_id=70_007, user_id=70_007)
    state_raw = await redis.get(kb.build(key, "state"))
    data_raw = await redis.get(kb.build(key, "data"))
    assert state_raw == "TestSG:active"
    assert data_raw is not None
    import json as _json

    assert _json.loads(data_raw) == {"contact_id": 42}


@pytest.mark.asyncio
async def test_simulate_legacy_s5b_session_seeds_legacy_field() -> None:
    from fakeredis.aioredis import FakeRedis

    from tests.mock_server.helpers import simulate_legacy_s5b_session

    redis: Any = FakeRedis(decode_responses=True)
    await simulate_legacy_s5b_session(redis, 70_007, anchor_msg_id=4242)
    raw = await redis.hget("call:session:70007", "keyboard_anchor_msg_id")
    assert raw == "4242"
