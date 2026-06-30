"""S60: add-contact flow sets the adding_contact flag and blocks the tabs."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from apps.call_bot.features.trainee.handlers.add_contact import (
    handle_on_add_contact,
    handle_on_cancel_add,
)
from apps.call_bot.features.trainee.states import AddContactSG
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService
from libs.core.config import CallBotConfig, Settings


def _settings() -> Settings:
    return Settings(
        bot_token="x",
        database_url="postgresql://x",
        debug=True,
        call=CallBotConfig(webapp_url=""),
    )


async def test_entry_sets_flag_and_blocks_tabs() -> None:
    state = AsyncMock()
    session = AsyncMock(spec=RedisTraineeSession)
    main_msg = AsyncMock(spec=MainMessageService)
    bot = AsyncMock()

    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = False
    await handle_on_add_contact(
        bot=bot,
        telegram_id=100,
        message_id=999,
        state=state,
        session=session,
        main_msg=main_msg,
        callback_answer=type("A", (), {"text": None})(),
        gate=gate,
    )

    state.set_state.assert_awaited_once_with(AddContactSG.waiting_phone)
    session.save_adding_contact.assert_awaited_once_with(100, True)
    main_msg.sync_obzvon_anchor.assert_awaited_once_with(100)


async def test_cancel_clears_flag_and_resets_block() -> None:
    state = AsyncMock()
    session = AsyncMock(spec=RedisTraineeSession)
    session.get_batch.return_value = [1, 2]
    call_state = AsyncMock(spec=RedisCallState)
    call_state.get_batch_states.return_value = {1: ContactState()}
    main_msg = AsyncMock(spec=MainMessageService)
    bot = MagicMock()

    await handle_on_cancel_add(
        bot=bot,
        telegram_id=100,
        message_id=999,
        state=state,
        session=session,
        call_state=call_state,
        main_msg=main_msg,
        settings=_settings(),
    )

    state.clear.assert_awaited_once()
    session.save_adding_contact.assert_awaited_once_with(100, False)
    main_msg.sync_obzvon_anchor.assert_awaited_once_with(100)


async def test_cancel_resets_block_even_when_no_batch() -> None:
    state = AsyncMock()
    session = AsyncMock(spec=RedisTraineeSession)
    session.get_batch.return_value = None
    call_state = AsyncMock(spec=RedisCallState)
    main_msg = AsyncMock(spec=MainMessageService)
    bot = MagicMock()

    await handle_on_cancel_add(
        bot=bot,
        telegram_id=100,
        message_id=999,
        state=state,
        session=session,
        call_state=call_state,
        main_msg=main_msg,
        settings=_settings(),
    )

    session.save_adding_contact.assert_awaited_once_with(100, False)
    main_msg.sync_obzvon_anchor.assert_awaited_once_with(100)
