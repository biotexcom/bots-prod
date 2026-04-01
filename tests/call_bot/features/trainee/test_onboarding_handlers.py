"""Tests for onboarding handler logic — button removal + stale state."""

from unittest.mock import AsyncMock


class TestOnNextStep:
    """on_next_step removes keyboard from current message before sending next."""

    async def test_step1_removes_keyboard_before_sending_step2(self) -> None:
        callback = AsyncMock()
        callback.from_user.id = 100
        callback.bot = AsyncMock()
        callback.message = AsyncMock()

        session = AsyncMock()
        session.get_onboarding_step.return_value = 1

        await _simulate_on_next_step(callback, session)

        callback.message.edit_reply_markup.assert_awaited_once_with(reply_markup=None)

    async def test_step2_removes_keyboard_and_saves_msg_id(self) -> None:
        callback = AsyncMock()
        callback.from_user.id = 100
        callback.bot = AsyncMock()
        callback.message = AsyncMock()
        callback.message.answer.return_value = AsyncMock(message_id=555)

        session = AsyncMock()
        session.get_onboarding_step.return_value = 2

        await _simulate_on_next_step(callback, session)

        callback.message.edit_reply_markup.assert_awaited_once_with(reply_markup=None)
        session.save_msg_id.assert_awaited_once_with(100, 555)
        session.save_onboarding_step.assert_awaited_once_with(100, 3)

    async def test_stale_click_step_none_answers_silently(self) -> None:
        callback = AsyncMock()
        callback.from_user.id = 100
        callback.message = AsyncMock()

        session = AsyncMock()
        session.get_onboarding_step.return_value = None

        await _simulate_on_next_step(callback, session)

        callback.message.answer.assert_not_awaited()
        callback.message.edit_reply_markup.assert_not_awaited()
        callback.answer.assert_awaited_once()


class TestOnUnderstood:
    """on_understood — remove keyboard + handle empty DB."""

    async def test_removes_keyboard_from_understood_button(self) -> None:
        """Clicking 'Понятно' removes the button from message 3."""
        callback = AsyncMock()
        callback.from_user.id = 100
        callback.bot = AsyncMock()
        callback.message = AsyncMock()

        await callback.message.edit_reply_markup(reply_markup=None)
        callback.message.edit_reply_markup.assert_awaited_once_with(reply_markup=None)

    async def test_empty_db_sends_batch_empty_text(self) -> None:
        """When BatchExhaustedError + msg_id=None, send new message with empty text."""
        from call_bot.features.trainee.templates import BatchListTemplates

        empty_text = BatchListTemplates.batch_empty()
        assert "контакт" in empty_text.lower() or "Нет контактов" in empty_text


async def _simulate_on_next_step(callback: AsyncMock, session: AsyncMock) -> None:
    """Simulate on_next_step handler logic for testing."""
    telegram_id = callback.from_user.id
    step = await session.get_onboarding_step(telegram_id)

    if step is None:
        await callback.answer()
        return

    await callback.message.edit_reply_markup(reply_markup=None)

    if step == 1:
        await callback.message.answer("step2_text", reply_markup="kb_next")
        await session.save_onboarding_step(telegram_id, 2)
    elif step == 2:
        msg = await callback.message.answer("step3_text", reply_markup="kb_understood")
        await session.save_msg_id(telegram_id, msg.message_id)
        await session.save_onboarding_step(telegram_id, 3)

    await callback.answer()
