"""Locked obzvon: every content action is toast-blocked, nothing runs (Task 10)."""

from __future__ import annotations

from typing import cast
from unittest.mock import AsyncMock

from aiogram.utils.callback_answer import CallbackAnswer

from apps.call_bot.features.trainee.handlers import add_contact as add_mod
from apps.call_bot.features.trainee.handlers import batch as batch_mod
from apps.call_bot.features.trainee.handlers import card as card_mod
from apps.call_bot.features.trainee.templates import BatchListTemplates


def _answer() -> CallbackAnswer:
    stub = type("A", (), {"text": None, "show_alert": False})()
    return cast(CallbackAnswer, stub)


def _locked_gate() -> AsyncMock:
    g = AsyncMock()
    g.is_obzvon_locked.return_value = True
    return g


async def test_on_contact_blocked_when_locked() -> None:
    fetcher = AsyncMock()
    session = AsyncMock()
    answer = _answer()
    await card_mod.handle_on_contact(
        bot=AsyncMock(),
        telegram_id=1,
        contact_id=5,
        callback_answer=answer,
        card_fetcher=fetcher,
        trainee_session=session,
        main_msg=AsyncMock(),
        settings=AsyncMock(),
        gate=_locked_gate(),
    )
    assert answer.text == BatchListTemplates.obzvon_locked()
    fetcher.get_card_data.assert_not_awaited()
    session.save_current_contact_id.assert_not_awaited()


async def test_on_call_blocked_when_locked() -> None:
    caller = AsyncMock()
    fetcher = AsyncMock()
    answer = _answer()
    await card_mod.handle_on_call(
        bot=AsyncMock(),
        telegram_id=1,
        contact_id=5,
        callback_answer=answer,
        contact_caller=caller,
        card_fetcher=fetcher,
        webapp_url="http://x",
        gate=_locked_gate(),
    )
    assert answer.text == BatchListTemplates.obzvon_locked()
    caller.call.assert_not_awaited()
    fetcher.get_card_data.assert_not_awaited()


async def test_add_contact_blocked_when_locked() -> None:
    state = AsyncMock()
    session = AsyncMock()
    answer = _answer()
    await add_mod.handle_on_add_contact(
        bot=AsyncMock(),
        telegram_id=1,
        message_id=10,
        state=state,
        session=session,
        main_msg=AsyncMock(),
        callback_answer=answer,
        gate=_locked_gate(),
    )
    assert answer.text == BatchListTemplates.obzvon_locked()
    state.set_state.assert_not_awaited()
    session.save_adding_contact.assert_not_awaited()


async def test_next_batch_blocked_when_locked() -> None:
    session = AsyncMock()
    call_state = AsyncMock()
    bs = AsyncMock()
    answer = _answer()
    await batch_mod.handle_next_batch(
        bot=AsyncMock(),
        telegram_id=1,
        callback_answer=answer,
        trainee_session=session,
        call_state=call_state,
        batch_service=bs,
        webapp_url="http://x",
        gate=_locked_gate(),
    )
    assert answer.text == BatchListTemplates.obzvon_locked()
    bs.release_and_get_batch.assert_not_awaited()
    bs.load_batch.assert_not_awaited()
