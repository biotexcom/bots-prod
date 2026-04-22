"""TextInputWithLLMFlow -- full-cycle scenarios + restart resilience."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

import pytest
from aiogram import Dispatcher
from aiogram.filters import Filter
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.strategy import FSMStrategy
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from fakeredis import FakeServer
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from libs.flows import (
    SaveContext,
    TextInputLLMConfig,
    create_text_input_llm_router,
)
from potential.models.llm import NormalizedResult
from tests.libs.flows.conftest import FlowCallbacks, FlowStates, make_redis_storage
from tests.mock_server.client import MockTelegramBot

_ENTRY_CALLBACK = "flow_entry:42"


class _EntryFilter(Filter):
    async def __call__(self, cb: CallbackQuery) -> bool:
        return (cb.data or "").startswith("flow_entry:")


def _build_config(
    states: type[FlowStates],
    cb: FlowCallbacks,
) -> TextInputLLMConfig:
    return TextInputLLMConfig(
        states=states,
        entry_filter=_EntryFilter(),
        prompt_text=cb.prompt_text,
        confirm_text=cb.confirm_text,
        manual_prompt_text=cb.manual_prompt_text,
        llm_failed_text=cb.llm_failed_text,
        on_save=cb.on_save,
        cancel_to=cb.cancel_to,
        btn_save_label="✅ Сохранить",
        btn_edit_label="✏️ Исправить",
        btn_cancel_label="◀ Отмена",
    )


async def _seed_entry_message(bot: MockTelegramBot) -> int:
    """Pre-seed a bot message with entry button + prime FSM data."""
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Start flow",
                    callback_data=_ENTRY_CALLBACK,
                ),
            ],
        ],
    )
    sent = await bot.bot.send_message(
        chat_id=bot.chat_id,
        text="pre-entry card",
        reply_markup=kb,
    )
    return sent.message_id


async def _prime_fsm(
    dp: Dispatcher,
    bot: MockTelegramBot,
    *,
    contact_id: int = 42,
) -> None:
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.base import StorageKey

    storage = dp.fsm.storage
    key = StorageKey(
        bot_id=bot.bot.id,
        chat_id=bot.chat_id,
        user_id=bot.user_id,
        thread_id=bot.message_thread_id,
    )
    fsm = FSMContext(storage=storage, key=key)
    await fsm.update_data(contact_id=contact_id)


async def _fsm_state_name(dp: Dispatcher, bot: MockTelegramBot) -> str | None:
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.base import StorageKey

    storage = dp.fsm.storage
    key = StorageKey(
        bot_id=bot.bot.id,
        chat_id=bot.chat_id,
        user_id=bot.user_id,
        thread_id=bot.message_thread_id,
    )
    fsm = FSMContext(storage=storage, key=key)
    return await fsm.get_state()


async def _fsm_data(dp: Dispatcher, bot: MockTelegramBot) -> dict[str, Any]:
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.base import StorageKey

    storage = dp.fsm.storage
    key = StorageKey(
        bot_id=bot.bot.id,
        chat_id=bot.chat_id,
        user_id=bot.user_id,
        thread_id=bot.message_thread_id,
    )
    fsm = FSMContext(storage=storage, key=key)
    return await fsm.get_data()


@pytest.mark.parametrize("_source_lang", ["ru", "uz"])
async def test_full_cycle_save_llm_version(
    _source_lang: str,
    dp: Dispatcher,
    flow_states: type[FlowStates],
    callbacks: FlowCallbacks,
    llm: AsyncMock,
) -> None:
    """Entry -> text -> save -> on_save fires with LLM payload."""
    config = _build_config(flow_states, callbacks)
    dp.include_router(create_text_input_llm_router(config, llm=llm))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime_fsm(dp, bot)
        await _seed_entry_message(bot)
        await bot.click_button(_ENTRY_CALLBACK)

        # Entry landed on waiting_input
        assert (await _fsm_state_name(dp, bot)) == "FlowStates:waiting_input"

        await bot.send_message("плохо себя чувствую")
        assert (await _fsm_state_name(dp, bot)) == "FlowStates:waiting_confirm"

        # Click "✅ Сохранить"
        await bot.click_button_by_text("✅ Сохранить")

    callbacks.on_save.assert_awaited_once()
    ctx: SaveContext = callbacks.on_save.call_args.args[0]
    assert ctx.reason_ru == "исправленный текст"
    assert ctx.reason_uz == "tuzatilgan matn"
    assert ctx.normalized_by_llm is True
    assert ctx.entity_id == 42


async def test_llm_failed_renders_manual_hint(
    dp: Dispatcher,
    flow_states: type[FlowStates],
    callbacks: FlowCallbacks,
    llm: AsyncMock,
) -> None:
    llm.normalize_bilingual.return_value = NormalizedResult(
        reason_ru="оригинал",
        reason_uz="оригинал",
        original_lang="ru",
        normalized_by_llm=False,
        llm_failed=True,
    )
    config = _build_config(flow_states, callbacks)
    dp.include_router(create_text_input_llm_router(config, llm=llm))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime_fsm(dp, bot)
        await _seed_entry_message(bot)
        await bot.click_button(_ENTRY_CALLBACK)
        await bot.send_message("оригинал")

        last = bot.get_last_bot_message()
        assert last is not None
        assert "FAILED" in (last.text or "")


async def test_edit_then_manual_save_sets_normalized_by_llm_false(
    dp: Dispatcher,
    flow_states: type[FlowStates],
    callbacks: FlowCallbacks,
    llm: AsyncMock,
) -> None:
    config = _build_config(flow_states, callbacks)
    dp.include_router(create_text_input_llm_router(config, llm=llm))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime_fsm(dp, bot)
        await _seed_entry_message(bot)
        await bot.click_button(_ENTRY_CALLBACK)
        await bot.send_message("первый текст")
        await bot.click_button_by_text("✏️ Исправить")
        assert (await _fsm_state_name(dp, bot)) == "FlowStates:waiting_manual"
        await bot.send_message("моя ручная версия")
        assert (await _fsm_state_name(dp, bot)) == "FlowStates:waiting_manual_confirm"
        await bot.click_button_by_text("✅ Сохранить")

    callbacks.on_save.assert_awaited_once()
    ctx: SaveContext = callbacks.on_save.call_args.args[0]
    assert ctx.reason_ru == "моя ручная версия"
    assert ctx.reason_uz == "моя ручная версия"
    assert ctx.normalized_by_llm is False


async def test_cancel_from_waiting_input_calls_cancel_to(
    dp: Dispatcher,
    flow_states: type[FlowStates],
    callbacks: FlowCallbacks,
    llm: AsyncMock,
) -> None:
    config = _build_config(flow_states, callbacks)
    dp.include_router(create_text_input_llm_router(config, llm=llm))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime_fsm(dp, bot)
        await _seed_entry_message(bot)
        await bot.click_button(_ENTRY_CALLBACK)
        await bot.click_button_by_text("◀ Отмена")

    callbacks.cancel_to.assert_awaited_once()
    callbacks.on_save.assert_not_awaited()


async def test_cancel_from_waiting_confirm_preserves_data(
    dp: Dispatcher,
    flow_states: type[FlowStates],
    callbacks: FlowCallbacks,
    llm: AsyncMock,
) -> None:
    """PM-S4-3: cancel path must preserve FSM data (including `contact_id`)
    so the consumer's cancel_to can re-render a sub-card that reads it."""
    config = _build_config(flow_states, callbacks)
    dp.include_router(create_text_input_llm_router(config, llm=llm))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime_fsm(dp, bot)
        await _seed_entry_message(bot)
        await bot.click_button(_ENTRY_CALLBACK)
        await bot.send_message("какой-то текст")
        await bot.click_button_by_text("◀ Отмена")
        assert (await _fsm_state_name(dp, bot)) is None
        data = await _fsm_data(dp, bot)
        # contact_id preserved (PM-S4-3); non-empty data kept.
        assert data.get("contact_id") == 42

    callbacks.cancel_to.assert_awaited_once()
    callbacks.on_save.assert_not_awaited()


async def test_cancel_from_manual_confirm(
    dp: Dispatcher,
    flow_states: type[FlowStates],
    callbacks: FlowCallbacks,
    llm: AsyncMock,
) -> None:
    config = _build_config(flow_states, callbacks)
    dp.include_router(create_text_input_llm_router(config, llm=llm))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime_fsm(dp, bot)
        await _seed_entry_message(bot)
        await bot.click_button(_ENTRY_CALLBACK)
        await bot.send_message("llm text")
        await bot.click_button_by_text("✏️ Исправить")
        await bot.send_message("my manual")
        await bot.click_button_by_text("◀ Отмена")

    callbacks.cancel_to.assert_awaited_once()
    callbacks.on_save.assert_not_awaited()


def test_config_rejects_incomplete_states_group(
    callbacks: FlowCallbacks,
) -> None:
    from aiogram.fsm.state import State as AiogramState
    from aiogram.fsm.state import StatesGroup

    class Incomplete(StatesGroup):
        waiting_input = AiogramState()
        waiting_confirm = AiogramState()
        waiting_manual = AiogramState()
        # missing waiting_manual_confirm

    with pytest.raises(ValueError, match="waiting_manual_confirm"):
        _build_config(Incomplete, callbacks)  # type: ignore[arg-type]


async def test_empty_text_short_circuits_via_llm(
    dp: Dispatcher,
    flow_states: type[FlowStates],
    callbacks: FlowCallbacks,
    llm: AsyncMock,
) -> None:
    """LLM short-circuits empty -- NormalizedResult(reason_ru='', reason_uz='')."""
    llm.normalize_bilingual.return_value = NormalizedResult(
        reason_ru="",
        reason_uz="",
        original_lang="ru",
        normalized_by_llm=False,
        llm_failed=False,
    )
    config = _build_config(flow_states, callbacks)
    dp.include_router(create_text_input_llm_router(config, llm=llm))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime_fsm(dp, bot)
        await _seed_entry_message(bot)
        await bot.click_button(_ENTRY_CALLBACK)
        await bot.send_message("   ")
        last = bot.get_last_bot_message()
        assert last is not None
        # Render path still fires confirm_text (not llm_failed).
        assert "CONFIRM" in (last.text or "")


async def test_llm_exception_propagates(
    dp: Dispatcher,
    flow_states: type[FlowStates],
    callbacks: FlowCallbacks,
    llm: AsyncMock,
) -> None:
    """Unexpected RuntimeError from LLM bubbles up (TelegramErrorMiddleware catches)."""
    llm.normalize_bilingual.side_effect = RuntimeError("boom")
    config = _build_config(flow_states, callbacks)
    dp.include_router(create_text_input_llm_router(config, llm=llm))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime_fsm(dp, bot)
        await _seed_entry_message(bot)
        await bot.click_button(_ENTRY_CALLBACK)
        with pytest.raises(RuntimeError, match="boom"):
            await bot.send_message("anything")


async def test_restart_resilience_state_preserved(
    flow_states: type[FlowStates],
    callbacks: FlowCallbacks,
    llm: AsyncMock,
    fake_redis_server: FakeServer,
) -> None:
    """State persists across Dispatcher "restart" when backed by shared FakeRedis."""
    # Dispatcher #1 -- user enters flow, advances to waiting_confirm
    storage_a = make_redis_storage(fake_redis_server)
    dp_a = Dispatcher(
        storage=storage_a,
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
    )
    config = _build_config(flow_states, callbacks)
    dp_a.include_router(create_text_input_llm_router(config, llm=llm))

    async with MockTelegramBot(dispatcher=dp_a) as bot_a:
        await _prime_fsm(dp_a, bot_a)
        await _seed_entry_message(bot_a)
        await bot_a.click_button(_ENTRY_CALLBACK)
        await bot_a.send_message("persist me")
        assert (await _fsm_state_name(dp_a, bot_a)) == "FlowStates:waiting_confirm"

    # Dispatcher #2 -- brand-new storage pointing at the SAME fake server.
    storage_b = make_redis_storage(fake_redis_server)
    dp_b = Dispatcher(
        storage=storage_b,
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
    )
    dp_b.include_router(create_text_input_llm_router(config, llm=llm))

    async with MockTelegramBot(dispatcher=dp_b) as bot_b:
        # Bot session is NEW -- chat_state is empty. Re-seed the message
        # with the save button; storage still has our FSM state from dp_a.
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="✅ Сохранить",
                        callback_data="fls:save",
                    ),
                    InlineKeyboardButton(
                        text="✏️ Исправить",
                        callback_data="fls:edit",
                    ),
                ],
                [
                    InlineKeyboardButton(
                        text="◀ Отмена",
                        callback_data="fls:cancel",
                    ),
                ],
            ],
        )
        await bot_b.bot.send_message(
            chat_id=bot_b.chat_id,
            text="confirm?",
            reply_markup=kb,
        )
        assert (await _fsm_state_name(dp_b, bot_b)) == "FlowStates:waiting_confirm"
        await bot_b.click_button("fls:save")

    callbacks.on_save.assert_awaited_once()


@settings(
    max_examples=10,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(text=st.text(min_size=1, max_size=500))
async def test_property_save_context_reason_ru_matches_llm(
    text: str,
    dp: Dispatcher,
    flow_states: type[FlowStates],
    callbacks: FlowCallbacks,
    llm: AsyncMock,
) -> None:
    """For any input text, SaveContext.reason_ru equals the LLM's reason_ru."""
    # Fresh echoing llm per example to avoid cross-test pollution.
    callbacks.on_save.reset_mock()

    async def echo(t: str, *, source_lang: str) -> NormalizedResult:
        return NormalizedResult(
            reason_ru=f"ru:{t}",
            reason_uz=f"uz:{t}",
            original_lang=source_lang,  # type: ignore[arg-type]
            normalized_by_llm=True,
        )

    llm.normalize_bilingual.side_effect = echo
    llm.normalize_bilingual.return_value = None  # clear any previous

    # Separate Dispatcher per hypothesis example (clean FSM state).
    local_dp = Dispatcher(
        storage=MemoryStorage(),
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
    )
    config = _build_config(flow_states, callbacks)
    local_dp.include_router(create_text_input_llm_router(config, llm=llm))

    async with MockTelegramBot(dispatcher=local_dp) as bot:
        await _prime_fsm(local_dp, bot)
        await _seed_entry_message(bot)
        await bot.click_button(_ENTRY_CALLBACK)
        await bot.send_message(text)
        await bot.click_button_by_text("✅ Сохранить")

    ctx: SaveContext = callbacks.on_save.call_args.args[0]
    assert ctx.reason_ru == f"ru:{text}"
