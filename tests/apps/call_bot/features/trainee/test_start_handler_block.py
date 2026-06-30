"""S60: /start clears the adding_contact flag (fresh anchor is already blue)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from apps.call_bot.errors import BatchExhaustedError
from apps.call_bot.features.trainee.handlers.start import handle_cmd_start
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService
from apps.call_bot.services.protocols import BatchFetcher
from libs.core.config import CallBotConfig, Settings


async def test_start_clears_adding_contact_flag() -> None:
    settings = Settings(
        bot_token="x",
        database_url="postgresql://x",
        debug=True,
        call=CallBotConfig(webapp_url=""),
    )
    trainee_session = AsyncMock(spec=RedisTraineeSession)
    trainee_session.get_last_start_msg_id.return_value = None
    trainee_session.drain_legacy_keyboard_anchor.return_value = None
    trainee_session.get_cleanup_msg_ids.return_value = []
    trainee_session.get_last_contact_id.return_value = None
    call_state = AsyncMock(spec=RedisCallState)
    batch_service = AsyncMock(spec=BatchFetcher)
    batch_service.load_batch.side_effect = BatchExhaustedError()
    main_msg = AsyncMock(spec=MainMessageService)
    main_msg.install_main.return_value = (1, 2)
    bot = MagicMock()
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = False

    await handle_cmd_start(
        bot=bot,
        telegram_id=100,
        start_msg_id=5,
        trainee_session=trainee_session,
        call_state=call_state,
        batch_service=batch_service,
        main_msg=main_msg,
        settings=settings,
        gate=gate,
        state=AsyncMock(),
    )

    trainee_session.save_adding_contact.assert_awaited_once_with(100, False)
