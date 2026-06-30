"""Tests for trainee batch handler logic."""

from unittest.mock import AsyncMock

from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.enums import CallResult


class TestOnBack:
    """handle_on_back clears the card pointer and resets the tab block (S60)."""

    async def test_clears_contact_and_resets_block(self) -> None:
        from unittest.mock import MagicMock

        from apps.call_bot.features.trainee.handlers.batch import handle_on_back
        from apps.call_bot.models.call_state import ContactState
        from apps.call_bot.repositories.redis_call_state import RedisCallState
        from apps.call_bot.repositories.redis_session import RedisTraineeSession
        from apps.call_bot.services.main_message_service import MainMessageService
        from libs.core.config import CallBotConfig, Settings

        settings = Settings(
            bot_token="x",
            database_url="postgresql://x",
            debug=True,
            call=CallBotConfig(webapp_url=""),
        )
        trainee_session = AsyncMock(spec=RedisTraineeSession)
        trainee_session.get_batch.return_value = [1, 2, 3]
        trainee_session.get_main_msg_id.return_value = 999
        call_state = AsyncMock(spec=RedisCallState)
        call_state.get_batch_states.return_value = {1: ContactState()}
        main_msg = AsyncMock(spec=MainMessageService)
        bot = MagicMock()
        gate = AsyncMock()
        gate.is_obzvon_locked.return_value = False

        await handle_on_back(
            bot=bot,
            telegram_id=100,
            trainee_session=trainee_session,
            call_state=call_state,
            main_msg=main_msg,
            settings=settings,
            gate=gate,
        )

        trainee_session.save_current_contact_id.assert_awaited_once_with(100, None)
        main_msg.sync_obzvon_anchor.assert_awaited_once_with(100)

    async def test_resets_block_even_when_no_batch(self) -> None:
        from unittest.mock import MagicMock

        from apps.call_bot.features.trainee.handlers.batch import handle_on_back
        from apps.call_bot.repositories.redis_call_state import RedisCallState
        from apps.call_bot.repositories.redis_session import RedisTraineeSession
        from apps.call_bot.services.main_message_service import MainMessageService
        from libs.core.config import CallBotConfig, Settings

        settings = Settings(
            bot_token="x",
            database_url="postgresql://x",
            debug=True,
            call=CallBotConfig(webapp_url=""),
        )
        trainee_session = AsyncMock(spec=RedisTraineeSession)
        trainee_session.get_batch.return_value = None
        trainee_session.get_main_msg_id.return_value = None
        call_state = AsyncMock(spec=RedisCallState)
        main_msg = AsyncMock(spec=MainMessageService)
        bot = MagicMock()
        gate = AsyncMock()
        gate.is_obzvon_locked.return_value = False

        await handle_on_back(
            bot=bot,
            telegram_id=100,
            trainee_session=trainee_session,
            call_state=call_state,
            main_msg=main_msg,
            settings=settings,
            gate=gate,
        )

        main_msg.sync_obzvon_anchor.assert_awaited_once_with(100)


# NOTE: the merged on_next_batch handler — its three-state dispatch (toast /
# release / load), the "all processed" guard, and the populated-render path —
# is covered directly against handle_next_batch in
# tests/call_bot/features/trainee/handlers/test_next_batch.py. The former
# TestNextBatchRelease / TestNextBatchGuard classes here only exercised bare
# AsyncMocks (and a method the handler never calls), so they were removed as
# redundant tautologies.


class TestGetBatchStates:
    """Test RedisCallState.get_batch_states."""

    async def test_empty_list_returns_empty_dict(self) -> None:
        call_state = AsyncMock()
        call_state.get_batch_states.return_value = {}

        result = await call_state.get_batch_states(100, [])
        assert result == {}

    async def test_returns_states_for_all_contacts(self) -> None:
        expected = {
            1: ContactState(),
            2: ContactState(result=CallResult.ANSWER),
            3: ContactState(result=CallResult.NOANSWER),
        }
        call_state = AsyncMock()
        call_state.get_batch_states.return_value = expected

        result = await call_state.get_batch_states(100, [1, 2, 3])
        assert result == expected
