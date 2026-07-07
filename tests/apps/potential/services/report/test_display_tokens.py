from __future__ import annotations

from apps.potential.models.enums import ProgramType
from apps.potential.services.report.display_tokens import (
    column_headers,
    entry_token,
    program_token,
    source_token,
)
from libs.core.i18n import _lang_var


def test_column_headers_ru() -> None:
    _lang_var.set("ru")
    headers = column_headers()
    assert headers[0] == "Девушка"
    assert "Полный текст" in headers
    assert len(headers) == 14


def test_column_headers_uz() -> None:
    token = _lang_var.set("uz")
    try:
        headers = column_headers()
        assert headers[0] == "Qiz"
        assert "To'liq matn" in headers
        assert len(headers) == 14
    finally:
        _lang_var.reset(token)


def test_program_donor_token_ru() -> None:
    _lang_var.set("ru")
    assert program_token(ProgramType.DONOR) == "👶 Донор"
    assert program_token(ProgramType.SURROGATE_DONOR) == "🤰👶 Сурмама + донор"
    assert program_token(ProgramType.SURROGATE) == "🤰 Сурмама"
    assert program_token(None) == "—"


def test_program_token_uz() -> None:
    token = _lang_var.set("uz")
    try:
        assert program_token(ProgramType.DONOR) == "👶 Donor"
        assert program_token(ProgramType.SURROGATE) == "🤰 Surma'ma"
    finally:
        _lang_var.reset(token)


def test_program_token_covers_every_program_type() -> None:
    # Exhaustiveness: every ProgramType renders a distinct non-dash token.
    _lang_var.set("ru")
    tokens = {program_token(p) for p in ProgramType}
    assert len(tokens) == len(ProgramType)
    assert "—" not in tokens


def test_source_tokens_ru() -> None:
    _lang_var.set("ru")
    assert source_token("telegram_ad") == "📣 Реклама Telegram"
    assert source_token("whatsapp") == "💬 Реклама WhatsApp"
    assert source_token(None, manually_added=False) == "📞 Обзвон"
    assert source_token(None, manually_added=True) == "—"


def test_source_token_uz() -> None:
    token = _lang_var.set("uz")
    try:
        assert source_token(None, manually_added=False) == "📞 Obzvon"
    finally:
        _lang_var.reset(token)


def test_entry_tokens_ru() -> None:
    _lang_var.set("ru")
    assert entry_token("wants_program") == "🟢 Хочет в программу"
    assert entry_token("thinking") == "💬 Думает"
    assert entry_token("manually_added") == "➕ Добавлена вручную"
    assert entry_token(None) == "🆕 нет действий"


def test_entry_token_uz() -> None:
    token = _lang_var.set("uz")
    try:
        assert entry_token("wants_program") == "🟢 Dasturga xohlaydi"
    finally:
        _lang_var.reset(token)
