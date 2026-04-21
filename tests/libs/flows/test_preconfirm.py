"""PreconfirmTextInputFlow -- step-0 suggestions + nested TextInputWithLLMFlow."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from aiogram import Dispatcher
from aiogram.filters import Filter
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.strategy import FSMStrategy
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup

from libs.flows import (
    PreconfirmConfig,
    SaveContext,
    Suggestion,
    TextInputLLMConfig,
    create_preconfirm_router,
)
from potential.models.llm import NormalizedResult
from tests.mock_server.client import MockTelegramBot

_ENTRY = "pc_entry:42"


class PreStates(StatesGroup):
    step0_suggestions = State()
    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()


class _Entry(Filter):
    async def __call__(self, cb: CallbackQuery) -> bool:
        return (cb.data or "").startswith("pc_entry:")


class _InnerEntry(Filter):
    # Inner flow's entry_filter is never reached by step-0; use a no-match
    # filter to avoid collision with step-0 handler.
    async def __call__(self, cb: CallbackQuery) -> bool:
        return False


async def _prime(dp: Dispatcher, bot: MockTelegramBot) -> None:
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.base import StorageKey

    key = StorageKey(
        bot_id=bot.bot.id,
        chat_id=bot.chat_id,
        user_id=bot.user_id,
        thread_id=bot.message_thread_id,
    )
    fsm = FSMContext(storage=dp.fsm.storage, key=key)
    await fsm.update_data(contact_id=42)


async def _fsm_state(dp: Dispatcher, bot: MockTelegramBot) -> str | None:
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.base import StorageKey

    key = StorageKey(
        bot_id=bot.bot.id,
        chat_id=bot.chat_id,
        user_id=bot.user_id,
        thread_id=bot.message_thread_id,
    )
    fsm = FSMContext(storage=dp.fsm.storage, key=key)
    return await fsm.get_state()


async def _seed_entry(bot: MockTelegramBot) -> None:
    kb = InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(text="Enter", callback_data=_ENTRY),
        ]],
    )
    await bot.bot.send_message(
        chat_id=bot.chat_id, text="pre-entry", reply_markup=kb,
    )


def _build_config(
    suggestions: list[Suggestion],
    *,
    on_pick: AsyncMock,
    cancel_to: AsyncMock,
    on_save: AsyncMock | None = None,
) -> PreconfirmConfig:
    async def suggestion_builder(
        _tid: int, _cid: int, _lang: str,
    ) -> list[Suggestion]:
        return suggestions

    async def prompt(_tid: int, _cid: int, _lang: str) -> str:
        return "Choose reason"

    async def inner_prompt(_tid: int, _cid: int, _lang: str) -> str:
        return "Write custom"

    async def inner_confirm(
        _tid: int, _cid: int, _lang: str, *, original: str, normalized: str,
    ) -> str:
        return f"CONFIRM {normalized}"

    async def inner_manual(_tid: int, _cid: int, _lang: str) -> str:
        return "MANUAL"

    async def inner_failed(
        _tid: int, _cid: int, _lang: str, *, original: str, normalized: str,
    ) -> str:
        return f"FAILED {original}"

    async def inner_cancel(
        _bot: object, _tid: int, _thread: int, _msg: int,
    ) -> None:
        pass

    text_input = TextInputLLMConfig(
        states=PreStates,
        entry_filter=_InnerEntry(),
        prompt_text=inner_prompt,
        confirm_text=inner_confirm,
        manual_prompt_text=inner_manual,
        llm_failed_text=inner_failed,
        on_save=on_save or AsyncMock(),
        cancel_to=inner_cancel,
        btn_save_label="✅ Сохранить",
        btn_edit_label="✏️ Исправить",
        btn_cancel_label="◀ Отмена",
    )
    return PreconfirmConfig(
        states=PreStates,
        entry_filter=_Entry(),
        prompt_text=prompt,
        suggestion_builder=suggestion_builder,
        manual_button_label="✏️ Своя причина",
        btn_cancel_label="◀ Отмена",
        on_suggestion_picked=on_pick,
        text_input=text_input,
        cancel_to=cancel_to,
    )


def _make_llm_mock() -> AsyncMock:
    from potential.services.llm_normalizer import GeminiLLMNormalizer

    mock = AsyncMock(spec=GeminiLLMNormalizer)
    mock.normalize_bilingual.return_value = NormalizedResult(
        reason_ru="isp", reason_uz="tuz",
        original_lang="ru", normalized_by_llm=True,
    )
    return mock


async def test_step0_renders_suggestions_plus_manual_plus_cancel() -> None:
    suggestions = [
        Suggestion(code="a", label="A", reason_ru="a_ru", reason_uz="a_uz"),
        Suggestion(code="b", label="B", reason_ru="b_ru", reason_uz="b_uz"),
    ]
    on_pick = AsyncMock()
    cancel_to = AsyncMock()
    dp = Dispatcher(fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    config = _build_config(suggestions, on_pick=on_pick, cancel_to=cancel_to)
    dp.include_router(create_preconfirm_router(config, llm=_make_llm_mock()))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime(dp, bot)
        await _seed_entry(bot)
        await bot.click_button(_ENTRY)

        last = bot.get_last_bot_message()
        assert last is not None
        assert last.text == "Choose reason"
        rows = last.reply_markup["inline_keyboard"]
        # 2 suggestions + manual + cancel = 4 rows
        assert len(rows) == 4
        assert rows[0][0]["text"] == "A"
        assert rows[1][0]["text"] == "B"
        assert rows[2][0]["text"] == "✏️ Своя причина"
        assert rows[3][0]["text"] == "◀ Отмена"


async def test_pick_suggestion_triggers_fast_save_no_llm() -> None:
    suggestions = [
        Suggestion(code="auto", label="Auto", reason_ru="a_ru", reason_uz="a_uz"),
    ]
    on_pick = AsyncMock()
    cancel_to = AsyncMock()
    llm = _make_llm_mock()
    dp = Dispatcher(fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    config = _build_config(suggestions, on_pick=on_pick, cancel_to=cancel_to)
    dp.include_router(create_preconfirm_router(config, llm=llm))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime(dp, bot)
        await _seed_entry(bot)
        await bot.click_button(_ENTRY)
        await bot.click_button_by_text("Auto")

    on_pick.assert_awaited_once()
    args = on_pick.call_args.args
    ctx: SaveContext = args[0]
    assert ctx.reason_ru == "a_ru"
    assert ctx.reason_uz == "a_uz"
    assert ctx.normalized_by_llm is False
    picked_suggestion: Suggestion = args[1]
    assert picked_suggestion.code == "auto"
    llm.normalize_bilingual.assert_not_awaited()


async def test_manual_click_transitions_to_waiting_input() -> None:
    suggestions = [
        Suggestion(code="a", label="A", reason_ru="a_ru", reason_uz="a_uz"),
    ]
    on_pick = AsyncMock()
    cancel_to = AsyncMock()
    dp = Dispatcher(fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    config = _build_config(suggestions, on_pick=on_pick, cancel_to=cancel_to)
    dp.include_router(create_preconfirm_router(config, llm=_make_llm_mock()))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime(dp, bot)
        await _seed_entry(bot)
        await bot.click_button(_ENTRY)
        await bot.click_button_by_text("✏️ Своя причина")
        assert (await _fsm_state(dp, bot)) == "PreStates:waiting_input"

    on_pick.assert_not_awaited()


async def test_cancel_from_step0_calls_cancel_to() -> None:
    suggestions = [
        Suggestion(code="a", label="A", reason_ru="a_ru", reason_uz="a_uz"),
    ]
    on_pick = AsyncMock()
    cancel_to = AsyncMock()
    llm = _make_llm_mock()
    dp = Dispatcher(fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    config = _build_config(suggestions, on_pick=on_pick, cancel_to=cancel_to)
    dp.include_router(create_preconfirm_router(config, llm=llm))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime(dp, bot)
        await _seed_entry(bot)
        await bot.click_button(_ENTRY)
        await bot.click_button_by_text("◀ Отмена")

    cancel_to.assert_awaited_once()
    on_pick.assert_not_awaited()
    llm.normalize_bilingual.assert_not_awaited()


async def test_stale_pick_is_swallowed() -> None:
    """Pick with idx >= len(suggestions) logs warning and returns."""
    suggestions = [
        Suggestion(code="a", label="A", reason_ru="a", reason_uz="a"),
    ]
    on_pick = AsyncMock()
    cancel_to = AsyncMock()
    dp = Dispatcher(fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    config = _build_config(suggestions, on_pick=on_pick, cancel_to=cancel_to)
    dp.include_router(create_preconfirm_router(config, llm=_make_llm_mock()))

    async with MockTelegramBot(dispatcher=dp) as bot:
        await _prime(dp, bot)
        await _seed_entry(bot)
        await bot.click_button(_ENTRY)
        # idx=5 is out-of-range.
        from libs.flows.preconfirm import SugCb, _SugAction

        await bot.click_button(
            SugCb(action=_SugAction.PICK, idx=5).pack(),
        )

    on_pick.assert_not_awaited()


def test_config_rejects_missing_step0_state() -> None:
    class Bad(StatesGroup):
        waiting_input = State()
        waiting_confirm = State()
        waiting_manual = State()
        waiting_manual_confirm = State()

    inner = TextInputLLMConfig(
        states=Bad,
        entry_filter=_InnerEntry(),
        prompt_text=AsyncMock(return_value="p"),
        confirm_text=AsyncMock(return_value="c"),
        manual_prompt_text=AsyncMock(return_value="m"),
        llm_failed_text=AsyncMock(return_value="f"),
        on_save=AsyncMock(),
        cancel_to=AsyncMock(),
        btn_save_label="s",
        btn_edit_label="e",
        btn_cancel_label="c",
    )
    with pytest.raises(ValueError, match="step0_suggestions"):
        PreconfirmConfig(
            states=Bad,
            entry_filter=_Entry(),
            prompt_text=AsyncMock(),
            suggestion_builder=AsyncMock(),
            manual_button_label="m",
            btn_cancel_label="c",
            on_suggestion_picked=AsyncMock(),
            text_input=inner,
            cancel_to=AsyncMock(),
        )
