"""The ONE ✅-press acknowledgment (fix-2 ledger 7, owner «правильно, тоастом!»).

Every confirm press answers with a toast, and a press is answered EXACTLY once.
Three surfaces need the identical four lines — the potential DM producer dialog,
the doctor group dialog and the lab group dialog — i.e. three PROJECTS, so the
reuse ladder puts the helper in `libs/` (dry §2 PLACE rule 2, no counter).
"""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING, Any

from aiogram.exceptions import TelegramBadRequest

from libs.templates.flows import FlowPrompts

if TYPE_CHECKING:
    from aiogram.types import CallbackQuery
    from aiogram.utils.callback_answer import CallbackAnswer


async def answer_once(
    cb: CallbackQuery, callback_answer: CallbackAnswer, text: str
) -> None:
    """Show `text` on the pressed button — exactly one `answerCallbackQuery`.

    The handler MUST carry `@flags.callback_answer(pre=False)`: under the
    global `CallbackAnswerMiddleware(pre=True)` the query is already answered
    (with no text) before the handler runs, so this call would be the second
    one and the text would never reach the screen. `callback_answer.disable()`
    then stops the middleware's deferred `finally` answer — without it the
    second `answerCallbackQuery` raises out of the middleware, unwrapped.

    A spent query (the presser waited too long) is routine and non-actionable,
    so only THAT call is suppressed — never the work that follows it.
    """
    with contextlib.suppress(TelegramBadRequest):
        await cb.answer(text=text)
    callback_answer.disable()


async def flash_press_toast(
    cb: CallbackQuery, callback_answer: CallbackAnswer, data: dict[str, Any]
) -> None:
    """Answer a ✅ press NOW with the brain's pre-composed `[[TOAST:]]` text.

    The outcome of the press lands a model-turn later, past Telegram's
    seconds-long answer window, so the toast — not the outcome — is what the
    presser sees. `FlowPrompts.brain_doing()` is the fallback when the brain
    composed no toast. A REFUSAL answers with its own words via `answer_once`.
    """
    toast = str(data.get("confirm_toast") or "") or FlowPrompts.brain_doing()
    await answer_once(cb, callback_answer, toast)
