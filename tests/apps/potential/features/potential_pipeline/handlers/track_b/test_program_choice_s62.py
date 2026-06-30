"""Phase S62 — enter_program_choice derives donor_blocked from card.contact.age."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from apps.potential.features.potential_pipeline.handlers.track_b.program_choice import (
    enter_program_choice,
)


async def _fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=99, user_id=99, thread_id=0)
    return FSMContext(storage=storage, key=key)


def _callback() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 99
    cb.bot = MagicMock()
    cb.message.message_id = 555
    cb.message.message_thread_id = 0
    return cb


def _settings() -> MagicMock:
    s = MagicMock()
    s.call.webapp_url = "https://example.test"
    return s


async def test_donor_blocked_from_card_age_over_31() -> None:
    """card.contact.age > 31 → donor button 'danger', no contact_age param."""
    state = await _fsm()
    edit_message = AsyncMock()
    card_fetcher = AsyncMock()

    card_mock = MagicMock()
    card_mock.contact.age = 35
    card_mock.events = []
    card_fetcher.fetch_card.return_value = card_mock

    with patch(
        "apps.potential.features.potential_pipeline.handlers.track_b.program_choice.build_flow_screen_text",
        return_value="HEADER",
    ):
        await enter_program_choice(
            _callback(),
            state,
            contact_id=42,
            card_fetcher=card_fetcher,
            edit_message=edit_message,
            settings=_settings(),
        )

    assert edit_message.await_args is not None
    kwargs = edit_message.await_args.kwargs
    kb = kwargs["reply_markup"]
    donor_btn = kb.inline_keyboard[0][0]
    assert donor_btn.style == "danger"


async def test_donor_blocked_from_rejection_despite_young_age() -> None:
    """B10: latest 🥼🥼 verdict 'rejected' → BOTH donor buttons 'danger' on the
    choice screen even when the age gate passes (age 25)."""
    from apps.potential.models.enums import EventType

    state = await _fsm()
    edit_message = AsyncMock()
    card_fetcher = AsyncMock()

    card_mock = MagicMock()
    card_mock.contact.age = 25
    card_mock.events = [
        MagicMock(
            event_type=EventType.ANALYSIS_DONOR_RESULT,
            payload={"verdict": "rejected"},
        )
    ]
    card_fetcher.fetch_card.return_value = card_mock

    with patch(
        "apps.potential.features.potential_pipeline.handlers.track_b.program_choice.build_flow_screen_text",
        return_value="HEADER",
    ):
        await enter_program_choice(
            _callback(),
            state,
            contact_id=42,
            card_fetcher=card_fetcher,
            edit_message=edit_message,
            settings=_settings(),
        )

    assert edit_message.await_args is not None
    kb = edit_message.await_args.kwargs["reply_markup"]
    assert kb.inline_keyboard[0][0].style == "danger"  # 🤰🥚 Сурмама + донор
    assert kb.inline_keyboard[2][0].style == "danger"  # 🥚 Донор
    assert kb.inline_keyboard[1][0].style == "primary"  # 🤰 Сурмама stays


async def test_donor_not_blocked_when_age_31() -> None:
    """Age == 31 is within the limit → donor button 'primary'."""
    state = await _fsm()
    edit_message = AsyncMock()
    card_fetcher = AsyncMock()

    card_mock = MagicMock()
    card_mock.contact.age = 31
    card_mock.events = []
    card_fetcher.fetch_card.return_value = card_mock

    with patch(
        "apps.potential.features.potential_pipeline.handlers.track_b.program_choice.build_flow_screen_text",
        return_value="HEADER",
    ):
        await enter_program_choice(
            _callback(),
            state,
            contact_id=42,
            card_fetcher=card_fetcher,
            edit_message=edit_message,
            settings=_settings(),
        )

    assert edit_message.await_args is not None
    kwargs = edit_message.await_args.kwargs
    kb = kwargs["reply_markup"]
    donor_btn = kb.inline_keyboard[0][0]
    assert donor_btn.style == "primary"
