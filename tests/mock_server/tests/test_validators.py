"""Unit tests for mock_server validators (Phase S8 Task 1.1).

Each validator gets pos + neg cases. Hypothesis property tests cover the
exact-boundary invariant per `test-quality` SKILL §"Property → Invariant".
"""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.mock_server.validators import (
    ValidationError,
    validate_callback_data_size,
    validate_caption_length,
    validate_html_parse_mode,
    validate_message_thread_id,
    validate_text_length,
)


@pytest.mark.parametrize("raw", [1, "1"])
def test_validate_message_thread_id_rejects_general_myth(raw: Any) -> None:
    err = validate_message_thread_id(raw)
    assert err is not None
    assert err.error_code == 400
    assert "message thread not found" in err.description


@pytest.mark.parametrize("raw", [None, 2, 16, "16", "abc", ""])
def test_validate_message_thread_id_accepts_everything_else(raw: Any) -> None:
    assert validate_message_thread_id(raw) is None


def _kb(callback_data: str) -> dict[str, Any]:
    return {"inline_keyboard": [[{"text": "x", "callback_data": callback_data}]]}


# =============================================================================
# validate_callback_data_size
# =============================================================================


def test_validate_callback_data_size_accepts_64_bytes() -> None:
    assert validate_callback_data_size(_kb("a" * 64)) is None


def test_validate_callback_data_size_rejects_65_bytes() -> None:
    err = validate_callback_data_size(_kb("a" * 65))
    assert err == ValidationError(
        error_code=400, description="Bad Request: BUTTON_DATA_INVALID"
    )


def test_validate_callback_data_size_handles_utf8_multibyte() -> None:
    # 32 emoji chars × 4 bytes each = 128 bytes — must reject.
    assert validate_callback_data_size(_kb("🎯" * 32)) is not None


def test_validate_callback_data_size_skips_buttons_without_callback_data() -> None:
    kb = {"inline_keyboard": [[{"text": "url", "url": "https://t.me"}]]}
    assert validate_callback_data_size(kb) is None


def test_validate_callback_data_size_handles_none_reply_markup() -> None:
    assert validate_callback_data_size(None) is None


def test_validate_callback_data_size_handles_empty_keyboard() -> None:
    assert validate_callback_data_size({"inline_keyboard": []}) is None


def test_validate_callback_data_size_handles_no_inline_keyboard_key() -> None:
    # Reply keyboards (`{"keyboard": [...]}`) have no inline_keyboard — skip.
    assert validate_callback_data_size({"keyboard": [["Btn"]]}) is None


@given(st.text(min_size=0, max_size=200))
@settings(max_examples=200, deadline=None)
def test_validate_callback_data_property_boundary(payload: str) -> None:
    err = validate_callback_data_size(_kb(payload))
    expected_ok = len(payload.encode("utf-8")) <= 64
    assert (err is None) == expected_ok


# =============================================================================
# validate_text_length
# =============================================================================


def test_validate_text_length_accepts_4096() -> None:
    assert validate_text_length("a" * 4096) is None


def test_validate_text_length_rejects_4097() -> None:
    err = validate_text_length("a" * 4097)
    assert err == ValidationError(
        error_code=400, description="Bad Request: MESSAGE_TOO_LONG"
    )


def test_validate_text_length_accepts_none() -> None:
    assert validate_text_length(None) is None


def test_validate_text_length_accepts_empty() -> None:
    assert validate_text_length("") is None


@given(st.text(min_size=0, max_size=5000))
@settings(max_examples=200, deadline=None)
def test_validate_text_length_property_boundary(text: str) -> None:
    err = validate_text_length(text)
    expected_ok = len(text) <= 4096
    assert (err is None) == expected_ok


# =============================================================================
# validate_caption_length
# =============================================================================


def test_validate_caption_length_accepts_1024() -> None:
    assert validate_caption_length("a" * 1024) is None


def test_validate_caption_length_rejects_1025() -> None:
    err = validate_caption_length("a" * 1025)
    assert err == ValidationError(
        error_code=400, description="Bad Request: MEDIA_CAPTION_TOO_LONG"
    )


def test_validate_caption_length_accepts_none() -> None:
    assert validate_caption_length(None) is None


@given(st.text(min_size=0, max_size=1500))
@settings(max_examples=200, deadline=None)
def test_validate_caption_length_property_boundary(caption: str) -> None:
    err = validate_caption_length(caption)
    expected_ok = len(caption) <= 1024
    assert (err is None) == expected_ok


# =============================================================================
# validate_html_parse_mode
# =============================================================================


@pytest.mark.parametrize(
    "text,expected_ok",
    [
        ("plain text", True),
        ("<b>bold</b>", True),
        ("<i>italic</i>", True),
        ("&lt;not a tag&gt;", True),
        ("<i>nested <b>ok</b></i>", True),
        ('<a href="https://t.me">link</a>', True),
        ("<tg-emoji emoji-id='5377615870095512006'>🎯</tg-emoji>", True),
        ("<code>x = 1</code>", True),
        ("<blockquote>quote</blockquote>", True),
        ("&amp;", True),
        ("&#65;", True),  # numeric entity
        ("<script>alert(1)</script>", False),  # disallowed tag
        ("<b>unclosed", False),  # missing close
        ("plain &raw ampersand", False),  # bare &
        ("&unknownentity;", False),
        ("<div>div not allowed</div>", False),
    ],
)
def test_validate_html_parse_mode(text: str, expected_ok: bool) -> None:
    err = validate_html_parse_mode(text)
    assert (err is None) == expected_ok, (
        f"text={text!r} expected_ok={expected_ok} err={err}"
    )


def test_validate_html_parse_mode_skips_when_text_none() -> None:
    assert validate_html_parse_mode(None) is None


def test_validate_html_parse_mode_accepts_empty_string() -> None:
    assert validate_html_parse_mode("") is None
