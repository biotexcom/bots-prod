from __future__ import annotations

from potential.services.report.display_tokens import (
    COLUMN_HEADERS_RU,
    entry_token_ru,
    program_token_ru,
    source_token_ru,
)


def test_column_headers_match_spec():
    assert COLUMN_HEADERS_RU[0] == "Девушка"
    assert "Полный текст" in COLUMN_HEADERS_RU
    assert len(COLUMN_HEADERS_RU) == 14


def test_program_donor_token():
    assert program_token_ru("donor") == "🥚 Донор"
    assert program_token_ru("surrogate_donor") == "🤰🥚 Сурмама + донор"
    assert program_token_ru("surrogate") == "🤰 Сурмама"
    assert program_token_ru(None) == "—"


def test_source_tokens():
    assert source_token_ru("telegram_ad") == "📣 Реклама Telegram"
    assert source_token_ru("whatsapp") == "💬 Реклама WhatsApp"
    assert source_token_ru(None, manually_added=False) == "📞 Обзвон"
    assert source_token_ru(None, manually_added=True) == "—"


def test_entry_tokens():
    assert entry_token_ru("wants_program") == "🟢 Хочет в программу"
    assert entry_token_ru("thinking") == "💬 Думает"
    assert entry_token_ru("manually_added") == "➕ Добавлена вручную"
    assert entry_token_ru(None) == "🆕 нет действий"
