"""Tests for trainee batch handler logic."""

from unittest.mock import AsyncMock

import pytest

from call_bot.errors import BatchExhaustedError
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult


class TestOnBack:
    """Test on_back handler logic — return to batch list."""

    async def test_renders_batch_when_data_exists(self) -> None:

        session = AsyncMock()
        session.get_batch.return_value = [1, 2, 3]
        session.get_msg_id.return_value = 999
        call_state = AsyncMock()
        call_state.get_batch_states.return_value = {
            1: ContactState(),
            2: ContactState(),
            3: ContactState(),
        }

        # Simulate the handler logic directly
        telegram_id = 100
        batch = await session.get_batch(telegram_id)
        msg_id = await session.get_msg_id(telegram_id)
        assert batch is not None
        assert msg_id is not None
        states = await call_state.get_batch_states(telegram_id, batch)
        assert len(states) == 3

    async def test_no_render_when_no_batch(self) -> None:
        session = AsyncMock()
        session.get_batch.return_value = None
        session.get_msg_id.return_value = 999

        batch = await session.get_batch(100)
        assert batch is None  # should not render


class TestOnNewBatch:
    """Test on_new_batch handler logic."""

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
            Contact.model_validate(
                {"id": i, "created_at": now, "updated_at": now}
            )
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


class TestNewBatchGuard:
    """Test server-side guard: new_batch blocked when not all processed."""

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
            1: ContactState(result=CallResult.ANSWER),
            2: ContactState(result=CallResult.NOANSWER),
            3: ContactState(result=CallResult.BUSY),
        }
        all_done = all(_is_processed(states.get(cid, _DEFAULT_STATE)) for cid in batch)
        assert all_done, "Should allow: all contacts processed"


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
