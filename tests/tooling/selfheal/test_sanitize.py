from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest

from tooling.selfheal.sanitize import (
    find_invisible,
    redact_phones,
    redact_secrets,
    sanitize_for_db,
    strip_invisible,
)


@pytest.mark.parametrize(
    "cp",
    [0x200B, 0x200C, 0x200D, 0xFEFF, 0x202E, 0x2066, 0xE0041, 0x00AD],
)
def test_detects_format_codepoints(cp: int) -> None:
    # Independent oracle: every probed char IS category Cf per unicodedata.
    assert unicodedata.category(chr(cp)) == "Cf"
    hits = find_invisible(f"a{chr(cp)}b")
    assert [h.codepoint for h in hits] == [f"U+{cp:04X}"]
    assert strip_invisible(f"a{chr(cp)}b") == "ab"


def test_keeps_tab_newline_cr_and_plain_text() -> None:
    text = "line1\n\tline2\r\nПривет — ok"
    assert find_invisible(text) == ()
    assert strip_invisible(text) == text


def test_strips_other_control_chars() -> None:
    assert strip_invisible("a\x00b\x1bc") == "abc"


@pytest.mark.parametrize(
    "secret",
    [
        "sk-ant-api03-" + "x" * 40,
        "123456789:" + "A" * 35,  # Telegram bot token shape
        "AKIA" + "Z" * 16,
        "ghp_" + "a" * 36,
        "xoxb-" + "1234567890-abc",  # Slack bot token shape
        "eyJ" + "h" * 20 + "." + "eyJ" + "p" * 20 + "." + "s" * 10,  # JWT
    ],
)
def test_redacts_token_shapes(secret: str) -> None:
    out = redact_secrets(f"failed with {secret} here")
    assert secret not in out
    assert "[REDACTED]" in out


def test_redacts_env_values(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = tmp_path / ".env"
    env.write_text("MY_TOKEN=supersecretvalue123\nSHORT=ab\n")
    monkeypatch.setattr("tooling.selfheal.sanitize._ENV_FILES", (env,))
    out = redact_secrets("log said supersecretvalue123 leaked; ab stays")
    assert "supersecretvalue123" not in out
    assert "ab stays" in out  # <8-char values never redacted


@pytest.mark.parametrize(
    "text, expected",
    [
        ("call +998 90 123 45 67 now", "call [PHONE] now"),
        ("wa +79161234567.", "wa [PHONE]."),
        ("bare 998901234567 too", "bare [PHONE] too"),
        ("date 2026-07-21 10:30 stays", "date 2026-07-21 10:30 stays"),
        ("sha 4a236c4d stays", "sha 4a236c4d stays"),
    ],
)
def test_phone_redaction_spares_dates_and_shas(
    text: str,
    expected: str,
) -> None:
    assert redact_phones(text) == expected


def test_sanitize_for_db_composes() -> None:
    dirty = "tok sk-ant-api03-" + "y" * 40 + " ph +998901234567​"
    clean = sanitize_for_db(dirty)
    assert "​" not in clean
    assert "sk-ant" not in clean
    assert "[PHONE]" in clean
