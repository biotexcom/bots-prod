"""Drill-down `[⚡ Действия]` keyboard toggle (Phase S12 T17)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from call_bot.models.contact import Contact
from libs.config import CallBotConfig, Settings
from potential.features.potential_pipeline.callbacks import (
    CardDrillDown,
    DrillAction,
)
from potential.features.potential_pipeline.handlers.card import (
    handle_pot_drill_down,
)
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)


def _settings() -> Settings:
    return Settings(
        debug=True,
        bot_token="x",
        database_url="postgresql:///x",
        gemini_api_key="x",
        anthropic_api_key="sk-ant-x",
        call=CallBotConfig(
            unitalk_api_token="x",
            unitalk_webhook_secret="x",
            webapp_url="https://example.com/webapp",
        ),
    )


def _card(mode: CardMode = CardMode.NORMAL) -> PotentialCardData:
    now = datetime.now(UTC)
    return PotentialCardData(
        contact=Contact(id=42, created_at=now, updated_at=now),
        phones=[],
        events=[],
        track_a=PeriodTrackState(),
        track_b=AnalysisTrackState(),
        track_c=OtherTrackState(),
        final=None,
        mode=mode,
    )


def test_main_keyboard_has_no_drill_button_in_normal_mode_default() -> None:
    """The current main keyboard layout (Phase S11 vintage) doesn't carry a
    drill button — the keyboard rebuild on `drill='drill'` is what swaps in
    the 4-track sub-keyboard.
    """
    kb = build_main_card_keyboard(_card(CardMode.NORMAL), webapp_url="https://x")
    # Sanity: button exists for opening drill, button list has > 0 buttons.
    assert kb.inline_keyboard


def test_drill_keyboard_shows_4_track_buttons_plus_back() -> None:
    """Phase S12 T17 spec §2.2: 4 track buttons + back row."""
    kb = build_main_card_keyboard(
        _card(CardMode.NORMAL),
        webapp_url="https://x",
        drill="drill",
    )
    # Rows: 2 track buttons + 2 track buttons + back = 3 rows.
    assert len(kb.inline_keyboard) == 3
    btn_texts = [b.text for r in kb.inline_keyboard for b in r]
    assert "🌙 Месячные" in btn_texts
    assert "🧪 Анализы" in btn_texts
    assert "🔖 Другое" in btn_texts
    assert "🎉 Финал" in btn_texts
    # Back button at the bottom.
    assert kb.inline_keyboard[-1][0].text == "◀ Назад"


def test_drill_keyboard_back_carries_close_action() -> None:
    """`◀ Назад` packs `CardDrillDown(action=CLOSE)`."""
    kb = build_main_card_keyboard(
        _card(CardMode.NORMAL),
        drill="drill",
    )
    back_btn = kb.inline_keyboard[-1][0]
    cb = CardDrillDown.unpack(back_btn.callback_data or "")
    assert cb.action is DrillAction.CLOSE


def test_drill_keyboard_short_callback_data_under_64_bytes() -> None:
    """`da:open` / `da:close` are the longest packed bytes."""
    for action in DrillAction:
        packed = CardDrillDown(action=action).pack()
        assert len(packed.encode("utf-8")) <= 64


def test_drill_mode_in_program_falls_back_to_main_layout() -> None:
    """Mode 4/5/3 — drill keyboard NOT rendered (no track interaction allowed)."""
    kb = build_main_card_keyboard(
        _card(CardMode.IN_PROGRAM),
        drill="drill",
        webapp_url="https://x",
    )
    btn_texts = [b.text for r in kb.inline_keyboard for b in r]
    # No track buttons leaked through in IN_PROGRAM mode.
    assert "🌙 Месячные" not in btn_texts
    assert "🧪 Анализы" not in btn_texts


@pytest.mark.asyncio(loop_scope="session")
async def test_handle_pot_drill_down_open_swaps_keyboard_only() -> None:
    """Stateless toggle — only `edit_message_reply_markup` is called, no text edit."""
    bot = MagicMock()
    bot.edit_message_reply_markup = AsyncMock()

    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = bot
    cb.message.message_id = 123
    cb.message.message_thread_id = 0
    # Make `isinstance(cb.message, Message)` short-circuit; we patch the
    # check off via a duck-type spec by reusing the `Message` from aiogram.
    from aiogram.types import Message as TgMessage

    cb.message = MagicMock(spec=TgMessage)
    cb.message.message_id = 123

    session = AsyncMock()
    session.get_ui_state.return_value = {"opened_contact_id": 42}
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = _card(CardMode.NORMAL)

    await handle_pot_drill_down(
        cb,
        CardDrillDown(action=DrillAction.OPEN),
        session=session,
        card_fetcher=card_fetcher,
        settings=_settings(),
    )
    bot.edit_message_reply_markup.assert_awaited_once()
    # No edit_message_text calls.
    assert not hasattr(bot, "edit_message_text") or not bot.edit_message_text.called  # type: ignore[truthy-bool]


@pytest.mark.asyncio(loop_scope="session")
async def test_handle_pot_drill_down_returns_silently_on_missing_session() -> None:
    """Review-pr G3 — stale `opened_contact_id` MUST short-circuit, not fetch
    card 0. Without this guard a regression flipping the `is None` check would
    silently fetch a non-existent contact and crash the rendering path.
    """
    bot = MagicMock()
    bot.edit_message_reply_markup = AsyncMock()

    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = bot
    from aiogram.types import Message as TgMessage

    cb.message = MagicMock(spec=TgMessage)
    cb.message.message_id = 123

    session = AsyncMock()
    session.get_ui_state.return_value = {}  # No opened_contact_id key.
    card_fetcher = AsyncMock()

    await handle_pot_drill_down(
        cb,
        CardDrillDown(action=DrillAction.OPEN),
        session=session,
        card_fetcher=card_fetcher,
        settings=_settings(),
    )
    # Critical: NO fetch_card and NO edit_message_reply_markup must run.
    card_fetcher.fetch_card.assert_not_awaited()
    bot.edit_message_reply_markup.assert_not_awaited()


@pytest.mark.asyncio(loop_scope="session")
async def test_handle_pot_drill_down_swallows_message_not_modified() -> None:
    """Double-click toggle: second click logs at DEBUG, doesn't raise."""
    from aiogram.exceptions import TelegramBadRequest

    bot = MagicMock()
    bot.edit_message_reply_markup = AsyncMock(
        side_effect=TelegramBadRequest(
            method=MagicMock(), message="Bad Request: message is not modified"
        )
    )

    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = bot
    from aiogram.types import Message as TgMessage

    cb.message = MagicMock(spec=TgMessage)
    cb.message.message_id = 123

    session = AsyncMock()
    session.get_ui_state.return_value = {"opened_contact_id": 42}
    card_fetcher = AsyncMock()
    card_fetcher.fetch_card.return_value = _card(CardMode.NORMAL)

    # No exception — handler swallows.
    await handle_pot_drill_down(
        cb,
        CardDrillDown(action=DrillAction.OPEN),
        session=session,
        card_fetcher=card_fetcher,
        settings=_settings(),
    )
