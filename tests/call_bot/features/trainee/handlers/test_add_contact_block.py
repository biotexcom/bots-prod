"""S60: add-contact flow sets the adding_contact flag and blocks the tabs."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from call_bot.features.trainee.handlers.add_contact import handle_on_add_contact
from call_bot.features.trainee.states import AddContactSG
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService


async def test_entry_sets_flag_and_blocks_tabs() -> None:
    state = AsyncMock()
    session = AsyncMock(spec=RedisTraineeSession)
    main_msg = AsyncMock(spec=MainMessageService)
    bot = AsyncMock()

    await handle_on_add_contact(
        bot=bot, telegram_id=100, message_id=999,
        state=state, session=session, main_msg=main_msg,
    )

    state.set_state.assert_awaited_once_with(AddContactSG.waiting_phone)
    session.save_adding_contact.assert_awaited_once_with(100, True)
    main_msg.set_anchor_block.assert_awaited_once_with(
        100, blocked_tabs=frozenset({"potential", "qa"})
    )
