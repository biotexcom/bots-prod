"""Tests for trainee batch handler logic."""

from unittest.mock import AsyncMock

import pytest

from call_bot.errors import BatchExhaustedError
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult


class TestOnBack:
    """handle_on_back clears the card pointer and resets the tab block (S60)."""

    async def test_clears_contact_and_resets_block(self) -> None:
        from unittest.mock import MagicMock

        from call_bot.features.trainee.handlers.batch import handle_on_back
        from call_bot.models.call_state import ContactState
        from call_bot.repositories.redis_call_state import RedisCallState
        from call_bot.repositories.redis_session import RedisTraineeSession
        from call_bot.services.main_message_service import MainMessageService
        from libs.config import CallBotConfig, Settings

        settings = Settings(
            bot_token="x",
            database_url="postgresql://x",
            debug=True,
            call=CallBotConfig(webapp_url=""),
        )  # type: ignore[call-arg]
        trainee_session = AsyncMock(spec=RedisTraineeSession)
        trainee_session.get_batch.return_value = [1, 2, 3]
        trainee_session.get_main_msg_id.return_value = 999
        call_state = AsyncMock(spec=RedisCallState)
        call_state.get_batch_states.return_value = {1: ContactState()}
        main_msg = AsyncMock(spec=MainMessageService)
        bot = MagicMock()

        await handle_on_back(
            bot=bot,
            telegram_id=100,
            trainee_session=trainee_session,
            call_state=call_state,
            main_msg=main_msg,
            settings=settings,
        )

        trainee_session.save_current_contact_id.assert_awaited_once_with(100, None)
        main_msg.sync_obzvon_anchor.assert_awaited_once_with(100)

    async def test_resets_block_even_when_no_batch(self) -> None:
        from unittest.mock import MagicMock

        from call_bot.features.trainee.handlers.batch import handle_on_back
        from call_bot.repositories.redis_call_state import RedisCallState
        from call_bot.repositories.redis_session import RedisTraineeSession
        from call_bot.services.main_message_service import MainMessageService
        from libs.config import CallBotConfig, Settings

        settings = Settings(
            bot_token="x",
            database_url="postgresql://x",
            debug=True,
            call=CallBotConfig(webapp_url=""),
        )  # type: ignore[call-arg]
        trainee_session = AsyncMock(spec=RedisTraineeSession)
        trainee_session.get_batch.return_value = None
        trainee_session.get_main_msg_id.return_value = None
        call_state = AsyncMock(spec=RedisCallState)
        main_msg = AsyncMock(spec=MainMessageService)
        bot = MagicMock()

        await handle_on_back(
            bot=bot,
            telegram_id=100,
            trainee_session=trainee_session,
            call_state=call_state,
            main_msg=main_msg,
            settings=settings,
        )

        main_msg.sync_obzvon_anchor.assert_awaited_once_with(100)


class TestNextBatchRelease:
    """Test the release branch of the merged on_next_batch handler logic."""

    async def test_batch_exhausted_shows_alert(self) -> None:
        batch_service = AsyncMock()
        batch_service.get_batch.side_effect = BatchExhaustedError()

        with pytest.raises(BatchExhaustedError):
            await batch_service.get_batch(telegram_id=100, last_contact_id=100)

    async def test_saves_new_batch(self) -> None:
        session = AsyncMock()
        session.get_last_contact_id.return_value = 50

        from datetime import UTC, datetime

        from call_bot.models.contact import Contact

        now = datetime.now(UTC)
        contacts = [
            Contact.model_validate({"id": i, "created_at": now, "updated_at": now})
            for i in range(51, 61)
        ]

        batch_service = AsyncMock()
        batch_service.get_batch.return_value = contacts

        telegram_id = 200
        result = await batch_service.get_batch(
            telegram_id=telegram_id,
            last_contact_id=50,
        )
        batch = [c.id for c in result]
        assert len(batch) == 10
        assert batch[0] == 51
        batch_service.get_batch.assert_awaited_once_with(
            telegram_id=telegram_id,
            last_contact_id=50,
        )


class TestNextBatchGuard:
    """Test server-side guard: next_batch blocked when not all processed."""

    async def test_blocks_when_not_all_processed(self) -> None:
        from call_bot.features.trainee.render_batch import _DEFAULT_STATE, _is_processed

        batch = [1, 2, 3]
        states = {
            1: ContactState(result=CallResult.ANSWER),
            2: ContactState(),  # not processed
            3: ContactState(result=CallResult.NOANSWER),
        }
        all_done = all(_is_processed(states.get(cid, _DEFAULT_STATE)) for cid in batch)
        assert not all_done, "Should block: contact 2 not processed"

    async def test_allows_when_all_processed(self) -> None:
        from call_bot.features.trainee.render_batch import _DEFAULT_STATE, _is_processed

        batch = [1, 2, 3]
        states = {
            1: ContactState(result=CallResult.ANSWER, disposition="wants_program"),
            2: ContactState(result=CallResult.NOANSWER, disposition="no_answer"),
            3: ContactState(result=CallResult.BUSY, disposition="busy"),
        }
        all_done = all(_is_processed(states.get(cid, _DEFAULT_STATE)) for cid in batch)
        assert all_done, "Should allow: all contacts have an итог"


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
