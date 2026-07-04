"""register_all's shared ✏️ (EDIT) dispatch + the brain-dialog ContentRules
(Post-work review: both were unasserted — a state-check drift would route the
brain dialog's Edit into the normalizer review flow, and a dropped ContentRule
registration would swallow typed input during `normalizing` in dead silence)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from apps.potential.features.potential_pipeline.handlers import _register_text_states
from libs.flows.brain_dialog import BrainDialogSG
from libs.middleware.dialog.content_filter import ContentFilterMiddleware


def _state() -> FSMContext:
    return FSMContext(
        storage=MemoryStorage(),
        key=StorageKey(bot_id=1, chat_id=77, user_id=77),
    )


def _cb() -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 77
    cb.message.message_id = 500
    cb.bot = AsyncMock()
    return cb


def _find_on_edit() -> object:
    from aiogram import Router

    from apps.potential.features.potential_pipeline.handlers import register_all

    parent = Router(name="test_parent")
    register_all(parent)
    for h in parent.callback_query.handlers:
        if h.callback.__name__ == "on_edit":
            return h.callback
    raise AssertionError("on_edit handler not found")


async def test_edit_in_brain_dialog_strips_buttons_only() -> None:
    handler = _find_on_edit()
    state = _state()
    await state.set_state(BrainDialogSG.in_dialog)
    cb = _cb()
    with patch(
        "apps.potential.features.potential_pipeline.handlers.handle_edit_callback",
        AsyncMock(),
    ) as review_flow:
        await handler(cb, state)  # type: ignore[operator]
    cb.bot.edit_message_reply_markup.assert_awaited_once()
    review_flow.assert_not_awaited()  # never enters the normalizer review flow
    assert await state.get_state() == BrainDialogSG.in_dialog.state


async def test_edit_outside_brain_dialog_falls_through_to_review_flow() -> None:
    handler = _find_on_edit()
    state = _state()  # state None — the legacy review-flow path
    cb = _cb()
    with patch(
        "apps.potential.features.potential_pipeline.handlers.handle_edit_callback",
        AsyncMock(),
    ) as review_flow:
        await handler(cb, state)  # type: ignore[operator]
    review_flow.assert_awaited_once()
    cb.bot.edit_message_reply_markup.assert_not_awaited()


def test_brain_dialog_states_have_content_rules() -> None:
    # The content-filter drift-lock enumerates only waiting_* states — the
    # brain states are invisible to it, so their registration is pinned HERE.
    mw = ContentFilterMiddleware(default_msg=lambda: "menu")
    _register_text_states(mw)
    rules = mw._rules
    in_dialog = rules[BrainDialogSG.in_dialog.state]
    assert in_dialog.allowed == frozenset({"text", "photo", "document"})
    assert BrainDialogSG.normalizing.state in rules
    assert BrainDialogSG.committing.state in rules
    # both busy windows block everything typed (content-blocked busy rule)
    assert "text" not in rules[BrainDialogSG.normalizing.state].allowed
    assert "text" not in rules[BrainDialogSG.committing.state].allowed
