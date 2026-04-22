"""PreconfirmTextInputFlow — step-0 + manual-fallthrough only (S4b contract).

PICK, CANCEL, and inner SAVE/CANCEL moved to consumer @inject handlers.
Full flow cycle is covered via archive-flow / callback-flow consumer
tests (S6 scope). For S4b we verify:
- Config validation.
- Regression guard: constructor registers entry + manual_fallthrough only.
- build_suggestion_context: valid idx returns ctx+suggestion; stale idx
  returns None with WARNING log.
"""

from __future__ import annotations

import pytest
from aiogram import Dispatcher
from aiogram.filters import Filter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.base import StorageKey
from aiogram.types import CallbackQuery, User
from structlog.testing import capture_logs

from libs.flows import (
    PreconfirmConfig,
    SugCb,
    Suggestion,
    TextInputLLMConfig,
    build_suggestion_context,
    create_preconfirm_router,
)
from libs.flows.preconfirm import _SugAction


class _PreconfirmStates(StatesGroup):
    step0_suggestions = State()
    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()


class _EntryFilter(Filter):
    async def __call__(self, cb: CallbackQuery) -> bool:
        return (cb.data or "").startswith("preconfirm_entry:")


async def _prompt(tid: int, cid: int, lang: str) -> str:
    _ = tid, cid
    return f"prompt {lang}"


async def _confirm(
    tid: int,
    cid: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = tid, cid, lang, original, normalized
    return "confirm"


async def _manual(tid: int, cid: int, lang: str) -> str:
    _ = tid, cid, lang
    return "manual"


async def _failed(
    tid: int,
    cid: int,
    lang: str,
    *,
    original: str,
    normalized: str,
) -> str:
    _ = tid, cid, lang, original, normalized
    return "failed"


async def _suggestions(tid: int, cid: int, lang: str) -> list[Suggestion]:
    _ = tid, cid, lang
    return [
        Suggestion(code="a", label="A", reason_ru="ru a", reason_uz="uz a"),
        Suggestion(code="b", label="B", reason_ru="ru b", reason_uz="uz b"),
    ]


def _build_inner() -> TextInputLLMConfig:
    return TextInputLLMConfig(
        states=_PreconfirmStates,
        entry_filter=_EntryFilter(),
        prompt_text=_prompt,
        confirm_text=_confirm,
        manual_prompt_text=_manual,
        llm_failed_text=_failed,
        btn_save_label="",
        btn_edit_label="",
        btn_cancel_label="",
    )


def _build_config() -> PreconfirmConfig:
    return PreconfirmConfig(
        states=_PreconfirmStates,
        entry_filter=_EntryFilter(),
        prompt_text=_prompt,
        suggestion_builder=_suggestions,
        manual_button_label="✏️ Своя",
        btn_cancel_label="◀ Отмена",
        text_input=_build_inner(),
    )


# --- Config validation ----------------------------------------------------


class _MissingStates(StatesGroup):
    other = State()


def test_config_rejects_states_without_step0_suggestions() -> None:
    with pytest.raises(ValueError, match="step0_suggestions"):
        PreconfirmConfig(
            states=_MissingStates,
            entry_filter=_EntryFilter(),
            prompt_text=_prompt,
            suggestion_builder=_suggestions,
            manual_button_label="",
            btn_cancel_label="",
            text_input=_build_inner(),
        )


# --- Regression guard ----------------------------------------------------


def test_router_registers_entry_and_manual_fallthrough_only() -> None:
    """S4b contract: preconfirm constructor registers entry + manual-fallthrough
    FSM transitions only. PICK and CANCEL are consumer-registered.
    """
    router = create_preconfirm_router(_build_config())
    # 2 direct handlers on preconfirm router (entry + manual_fallthrough).
    # The inner TextInputLLM child router has its own separate observer.
    assert len(router.callback_query.handlers) == 2


# --- build_suggestion_context -------------------------------------------


def test_build_suggestion_context_is_public() -> None:
    assert callable(build_suggestion_context)


async def test_build_suggestion_context_returns_ctx_and_suggestion(
    dp: Dispatcher,
) -> None:
    key = StorageKey(bot_id=1, chat_id=42, user_id=42)
    state = FSMContext(storage=dp.storage, key=key)
    await state.update_data(
        contact_id=7,
        entry_thread_id=3,
        entry_msg_id=100,
        source_lang="ru",
        suggestions=[
            {"code": "c", "label": "C", "reason_ru": "ru c", "reason_uz": "uz c"},
        ],
    )
    cb = CallbackQuery.model_construct(
        id="x",
        from_user=User(id=42, is_bot=False, first_name="T"),
        chat_instance="ci",
        data="trigger",
    )
    result = await build_suggestion_context(
        cb,
        state,
        SugCb(action=_SugAction.PICK, idx=0),
    )
    assert result is not None
    ctx, suggestion = result
    assert ctx.entity_id == 7
    assert ctx.reason_ru == "ru c"
    assert ctx.reason_uz == "uz c"
    assert suggestion.code == "c"


async def test_build_suggestion_context_stale_idx_returns_none(
    dp: Dispatcher,
) -> None:
    """PM-S3 / S4b: stale idx (user kept keyboard across restart) returns None
    + logs a warning — consumer short-circuits silently.
    """
    key = StorageKey(bot_id=1, chat_id=42, user_id=42)
    state = FSMContext(storage=dp.storage, key=key)
    await state.update_data(
        contact_id=7,
        entry_thread_id=3,
        entry_msg_id=100,
        source_lang="ru",
        suggestions=[
            {"code": "a", "label": "A", "reason_ru": "x", "reason_uz": "x"},
        ],
    )
    cb = CallbackQuery.model_construct(
        id="x",
        from_user=User(id=42, is_bot=False, first_name="T"),
        chat_instance="ci",
        data="trigger",
    )
    with capture_logs() as captured:
        result = await build_suggestion_context(
            cb,
            state,
            SugCb(action=_SugAction.PICK, idx=99),
        )
    assert result is None
    events = [e.get("event") for e in captured]
    assert "preconfirm_stale_pick" in events


async def test_build_suggestion_context_empty_fsm_returns_none(
    dp: Dispatcher,
) -> None:
    """FSM without suggestions list → treated as stale (returns None)."""
    key = StorageKey(bot_id=1, chat_id=42, user_id=42)
    state = FSMContext(storage=dp.storage, key=key)
    cb = CallbackQuery.model_construct(
        id="x",
        from_user=User(id=42, is_bot=False, first_name="T"),
        chat_instance="ci",
        data="trigger",
    )
    result = await build_suggestion_context(
        cb,
        state,
        SugCb(action=_SugAction.PICK, idx=0),
    )
    assert result is None
