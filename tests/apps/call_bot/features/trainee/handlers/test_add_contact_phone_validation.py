"""Phase B: bot phone parsing (Bug 1 no-'+', Bug 2 country split, 2 messages)."""

from __future__ import annotations

import pytest

from apps.call_bot.features.trainee.handlers.add_contact import classify_phone
from libs.core.i18n import _lang_var
from libs.core.phone import SUPPORTED_COUNTRY_FLAGS, ParsedPhone, PhoneFormError


def test_accepts_uz_without_plus() -> None:
    assert classify_phone("998901234567") == ParsedPhone(
        iso="UZ", national="901234567", e164="+998901234567"
    )


def test_accepts_bare_uz_local() -> None:
    parsed = classify_phone("901234567")
    assert isinstance(parsed, ParsedPhone)
    assert parsed.iso == "UZ"


def test_accepts_supported_foreign() -> None:
    parsed = classify_phone("+79161234567")
    assert isinstance(parsed, ParsedPhone)
    assert parsed.iso == "RU"


def test_accepts_georgian() -> None:
    parsed = classify_phone("+995 571 07 85 22")
    assert isinstance(parsed, ParsedPhone)
    assert parsed.iso == "GE"
    assert parsed.national == "571078522"


def test_invalid_number() -> None:
    assert classify_phone("garbage") is PhoneFormError.INVALID


def test_unsupported_country() -> None:
    assert classify_phone("+4915123456789") is PhoneFormError.UNSUPPORTED_COUNTRY


@pytest.mark.parametrize("lang", ["ru", "uz"])
def test_reject_messages_bilingual(lang: str) -> None:
    from apps.call_bot.features.trainee.templates import BatchListTemplates

    token = _lang_var.set(lang)
    try:
        assert BatchListTemplates.phone_invalid()
        msg = BatchListTemplates.phone_unsupported_country()
        assert "🇺🇿" in msg and "🇰🇬" in msg and "🇬🇪" in msg
        assert SUPPORTED_COUNTRY_FLAGS in msg
        assert len(SUPPORTED_COUNTRY_FLAGS.split()) == 8
    finally:
        _lang_var.reset(token)
