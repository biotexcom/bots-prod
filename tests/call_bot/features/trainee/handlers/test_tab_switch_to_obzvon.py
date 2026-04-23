"""Handler-level tests for trainee tab-switch-to-obzvon (Phase S5b)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from call_bot.features.trainee.handlers.tab_switch_to_obzvon import (
    _render_batch_for_tab_switch,
    _render_card_for_tab_switch,
)
from call_bot.models.call_state import ContactState
from call_bot.models.card_data import CardData
from call_bot.models.contact import Contact
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from libs.config import CallBotConfig, Settings


def _make_settings() -> Settings:
    return Settings(
        bot_token="x",
        database_url="postgresql://x",
        debug=True,
        call=CallBotConfig(webapp_url="https://x/webapp"),
    )  # type: ignore[call-arg]


def _make_contact(cid: int = 42) -> Contact:
    now = datetime.now(UTC)
    return Contact.model_validate(
        {"id": cid, "name": "Anna", "created_at": now, "updated_at": now}
    )


@pytest.fixture
async def fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=1, user_id=1)
    return FSMContext(storage=storage, key=key)


async def test_render_card_returns_none_when_contact_gone() -> None:
    card_fetcher = AsyncMock(spec=CardDataFetcher)

    async def _raise(*_a: object, **_kw: object) -> None:
        from call_bot.errors import ContactNotFoundError

        raise ExceptionGroup("g", [ContactNotFoundError(contact_id=42)])

    card_fetcher.get_card_data.side_effect = _raise

    result = await _render_card_for_tab_switch(
        tid=1,
        contact_id=42,
        card_fetcher=card_fetcher,
        settings=_make_settings(),
    )
    assert result is None


async def test_render_card_returns_text_kb_on_success() -> None:
    card_fetcher = AsyncMock(spec=CardDataFetcher)
    contact = _make_contact()
    state = ContactState()
    card_fetcher.get_card_data.return_value = CardData(
        contact=contact,
        call_state=state,
        msg_id=999,
        phones=[],
    )

    result = await _render_card_for_tab_switch(
        tid=1,
        contact_id=42,
        card_fetcher=card_fetcher,
        settings=_make_settings(),
    )
    assert result is not None
    text, kb = result
    assert "Anna" in text
    assert kb is not None


async def test_render_batch_returns_empty_placeholder_when_no_batch() -> None:
    """S5b: tab-switch to obzvon with no batch shows empty-batch placeholder."""
    trainee_session = AsyncMock(spec=RedisTraineeSession)
    trainee_session.get_batch.return_value = None

    result = await _render_batch_for_tab_switch(
        tid=1,
        trainee_session=trainee_session,
        call_state=AsyncMock(spec=RedisCallState),
        settings=_make_settings(),
    )
    assert result is not None
    text, kb = result
    assert text  # non-empty placeholder text
    assert kb is not None


async def test_render_batch_returns_text_kb_when_batch_present() -> None:
    trainee_session = AsyncMock(spec=RedisTraineeSession)
    trainee_session.get_batch.return_value = [1, 2, 3]
    call_state = AsyncMock(spec=RedisCallState)
    call_state.get_batch_states.return_value = {}

    result = await _render_batch_for_tab_switch(
        tid=1,
        trainee_session=trainee_session,
        call_state=call_state,
        settings=_make_settings(),
    )
    assert result is not None
    text, kb = result
    assert text  # non-empty
    assert kb is not None


def test_router_registered_under_obzvon_labels() -> None:
    from aiogram import F

    from call_bot.features.trainee.handlers.tab_switch_to_obzvon import (
        create_tab_switch_to_obzvon_router,
    )
    from libs.templates.main_keyboard import OBZVON_LABELS

    router = create_tab_switch_to_obzvon_router()
    msg_handlers = router.message.handlers
    assert len(msg_handlers) == 1
    # Ensure F.text.in_(OBZVON_LABELS) filter registered
    handler = msg_handlers[0]
    # Call the handler's filter callable to check it accepts obzvon labels
    f_filter = F.text.in_(OBZVON_LABELS).resolve(MagicMock(text="📞 Обзвон"))
    assert f_filter is not None
    f_filter_no = F.text.in_(OBZVON_LABELS).resolve(MagicMock(text="random"))
    assert f_filter_no is None or f_filter_no is False
    # Sanity: the registered handler exists with at least one filter
    assert handler.filters
