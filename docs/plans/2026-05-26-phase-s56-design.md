# Phase S56 — Other text flow + misc bugfixes

## Execution order
Apply bugfixes in order **1 → 2 → 3 → 4 → 5 → 6 → 7**. Bugfix 5 is the most complex (restructures `text_input_cli.py`); apply before 6-7 so earlier fixes land cleanly.
Bugfixes 2 and 5 both modify `text_input_cli.py` but **different functions** — no collision. Bugfix 2 = `handle_confirm_callback` (translation). Bugfix 5 = `start_cli_normalization` (normalization).

## STRICT: Do NOT modify business specs during implementation — NO EXCEPTIONS
`docs/potential/`, `docs/call/`, `docs/webapp/` — **ABSOLUTELY DO NOT TOUCH during plan/execute steps. NOT A SINGLE FILE. NOT A SINGLE LINE.** Spec sync already done in design phase below.

## Spec sync — DONE
`docs/potential/llm-normalization.md` updated: §2.7 (spam blocking text) + §2.8 (archive/return confirmation as new message). No other spec files affected — bugfixes 1/2/3 fix code to match existing specs.

## Bugfix 1: Other text flow stage 2 — "Сессия истекла" on calendar date pick

**Problem:** After CLI normalization → [✅ Подтверждаю] → calendar appears, clicking any date shows popup "⚠ Сессия истекла, начни заново" and resets the flow. The calendar stays on screen with no keyboard — trainee is stuck.

**Reproduction:** Open any candidate card → [💭 Другое] → type reason → Claude normalizes → [✅ Подтверждаю] → calendar shows "Выбери дату" → click a date → popup "Сессия истекла".

**Log evidence:**
```
18:20:34 normalizer_confirmed  final_ru='Через месяц едет на свадьбу.'
18:20:56 other_flow_stage2_fsm_expired  telegram_id=7172139170
```

**Root cause:** The Other text flow is split across two files with mismatched FSM data contract:
- `other_text_flow.py` (stage 1) writes `full_ru`, `full_uz` to FSM
- `other_end_date_picker.py` (stage 2) reads `description_lang`, `description_normalized` — keys that stage 1 **never writes**

Guard in `other_end_date_picker.py:82-95`:
```python
source_lang = data.get("description_lang")        # → None
if (... or source_lang is None):                   # → True
    callback_answer.text = popup_session_expired() # → "Сессия истекла"
    await state.set_state(None)
    return
```

**Why period flow works:** `period_reschedule_flow.py` has both stages in one file — stage 1 writes `reason_full_ru`/`reason_full_uz`, stage 2 reads the same keys. No mismatch possible.

### Fix: merge stage 2 into `other_text_flow.py`

Move calendar handler + cancel handler from `other_end_date_picker.py` into `create_other_text_flow_router()`, matching the pattern of `period_reschedule_flow.py`.

**FSM data contract (all in one file):**
- Stage 1 writes: `full_ru`, `full_uz`
- Stage 2 reads: `full_ru`, `full_uz`
- `original_lang` = `_lang_var.get()` at calendar click time
- `normalized_by_llm` = `True` (always — CLI normalization)

### Files changed

#### File 1: `potential/features/potential_pipeline/handlers/track_c/other_text_flow.py` — ADD

Add 3 imports:
```python
from libs.flows.date_picker import build_calendar
from libs.telegram.calendar import CalendarCallback
from potential.services.protocols import CardFetcher, OtherSaver  # add OtherSaver
```

Add 2 handlers inside `create_other_text_flow_router()` before `return parent`:

```python
    @parent.callback_query(
        StateFilter(OtherFlowSG.waiting_end_date),
        CalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        saver: FromDishka[OtherSaver],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        selected, chosen = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        assert chosen is not None
        assert cb.from_user is not None
        telegram_id = cb.from_user.id
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        calendar_msg_id = int(data.get("calendar_msg_id", 0))
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        full_ru = str(data.get("full_ru", ""))
        full_uz = str(data.get("full_uz", ""))
        await state.clear()
        await saver.save_waiting_other(
            contact_id=entity_id,
            telegram_id=telegram_id,
            original_lang="uz" if lang == "uz" else "ru",
            normalized_by_llm=True,
            end_date=chosen.date(),
            full_ru=full_ru,
            full_uz=full_uz,
        )
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        delete_ids = [i for i in [calendar_msg_id, *cli_msg_ids] if i]
        if delete_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(telegram_id, delete_ids)
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )

    @parent.callback_query(
        StateFilter(OtherFlowSG.waiting_end_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage2_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        calendar_msg_id = int(data.get("calendar_msg_id", 0))
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        await state.set_state(None)
        delete_ids = [i for i in [calendar_msg_id, *cli_msg_ids] if i]
        if delete_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(telegram_id, delete_ids)
        if entity_id == 0 or entry_msg_id == 0:
            return
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )
```

#### File 2: `potential/features/potential_pipeline/handlers/__init__.py` — DELETE 3 lines

Delete import (lines 144-146):
```python
from potential.features.potential_pipeline.handlers.track_c.other_end_date_picker import (  # noqa: E501
    create_other_end_date_picker_router,
)
```

Delete registration (line 353):
```python
    parent.include_router(create_other_end_date_picker_router())
```

#### File 3: `potential/.../handlers/track_c/other_end_date_picker.py` — DELETE file

Entire file removed. Logic moved to `other_text_flow.py`.

#### File 4: `tests/.../track_c/test_other_end_date_picker.py` — DELETE file

Tests reference deleted file. Stage 2 tests must be rewritten in `test_other_text_flow.py` with correct FSM keys (`full_ru`/`full_uz`, no `description_lang`).

#### File 5: `tests/.../track_c/test_other_text_flow.py` — CHANGE

Update handler count assertion:
```python
# before:
assert len(own) == 2   # stage1_confirm + stage1_cancel

# after:
assert len(own) == 4   # + stage2_calendar_step + stage2_cancel
```

Add stage 2 tests (save path, cancel path, navigation click no-op).

#### File 6: `tests/potential/services/test_drift_locks_s13.py` — DELETE 1 line

Delete (line 57):
```python
    "potential/features/potential_pipeline/handlers/track_c/other_end_date_picker.py",
```

---

## Bugfix 2: Translation draft phrase lingers 15-20 sec after confirm

**Problem:** After [✅ Подтверждаю] in text-only flows (no calendar), the last waiting phrase ("🔍 Ищу в документации...", "🍳 Готовлю ответ..." etc.) stays visible at the bottom of the chat for ~15-20 seconds while the card has already re-rendered above.

**Affected flows:** `coke_extend_flow`, `treatment_cancel_flow`, `archive_flow` (✏️ Своя), `return_flow` — all text-only flows that go through `handle_confirm_callback` without a subsequent `send_message`.

**Not affected:** Compound flows (period_reschedule, analyses_reschedule, etc.) — they call `show_stage2_calendar(send_new=True)` which sends a NEW message, clearing the draft instantly.

**Root cause:** `handle_confirm_callback` in `libs/flows/text_input_cli.py` starts `_waiting_animation` (sends `send_message_draft` with fun phrases) during translation. After translation completes, `translate_wait.cancel()` stops the animation, but the **last draft text remains visible** in Telegram. Drafts are only cleared when the bot sends a new message (`send_message`). Text-only flows only use `edit_message` + `delete_messages` after confirm — neither clears drafts.

**Error path is fine:** translation error → `bot.send_message(err_msg)` → draft cleared.

**Success path is broken:** returns `CliSaveContext` → consumer does `edit_message` + `delete_messages` → draft lingers for Telegram's TTL (~15-20 sec).

### Fix: clear draft after translation

**File:** `libs/flows/text_input_cli.py`

**Line 358-359 — change:**

Delete:
```python
    finally:
        translate_wait.cancel()
```

Insert:
```python
    finally:
        translate_wait.cancel()
        with contextlib.suppress(TelegramBadRequest):
            await bot.send_message_draft(chat_id=tid, draft_id=draft_id, text="​")
```

One line added. `"​"` (zero-width space) overwrites the visible phrase with invisible text → draft disappears instantly. `contextlib.suppress` ensures no regression if API rejects the call — falls back to current behavior (15-20 sec TTL).

In the error path, `send_message(err_msg)` already clears the draft before this line runs — the extra `send_message_draft` is a harmless no-op.

---

## Bugfix 3: Treatment data erased by non-treatment events in fold

**Problem:** When treatment is active (`state.kind == TREATMENT_ACTIVE`) and any non-treatment event arrives (doctor approved, analyses submitted, no-show, etc.), the fold overwrites `state` with a new `AnalysisTrackState(...)` that has no treatment fields. `treatment_end_date` becomes `None`. The treatment button stays in the menu (because `_treatment_kind == ACTIVE`), but clicking it crashes: `assert state.treatment_end_date is not None`.

**Real crashes:**
- Contact 44: `analysis_result verdict=ok` after treatment → `state = CLOSED_SUCCESS` → `treatment_end_date = None` → crash
- Contact 49: `analysis_submitted` after treatment → `state = ANALYSIS_ACTIVE` → `treatment_end_date = None` → crash

**Business rule:** Track B entities (🧪 analyses, 🥼 doctor, 🤒 treatment, 🥼🥼 doctor 2nd) are **fully independent**. One closing does NOT affect others. Treatment lives independently after creation — closed only by manager's explicit "Завершить лечение". (Spec: `docs/potential/list.md` line 230.)

**Root cause:** `state.kind` is a single variable — it can hold only one value. When a new event sets `state = AnalysisTrackState(kind=CLOSED_SUCCESS)`, all treatment fields are lost. Per-stage variables (`_treatment_kind`) are NOT affected — they're independent. The mismatch between `_treatment_kind == ACTIVE` and `state.treatment_end_date == None` causes the crash.

**S54/S55 compatibility:** Verified — these phases reference `state.kind` in 16 places but none conflict. S54 Bugfix 4 (treatment demotion) **expects** the state `TREATMENT_ACTIVE + doctor_1st_kind=CLOSED_SUCCESS`, which this fix enables. See detailed analysis in conversation.

### Fix: guard `state = ...` in 9 points

**File:** `potential/services/track_state/analysis.py`

**One pattern, 9 points.** All metadata and per-stage `_kind` variables update as before. Only `state = AnalysisTrackState(...)` is wrapped:

```python
if state.kind != TrackStateKind.TREATMENT_ACTIVE:
    state = AnalysisTrackState(...)
```

**NOT affected** (treatment-specific events — they manage treatment themselves):
- Line 206: `action_scheduled treatment` — creates treatment ✓
- Line 272: `ACTION_EXTENDED treatment` — extends treatment ✓
- Line 406: `ACTION_CANCELLED not_treated` — closes treatment ✓
- Line 427: `ACTION_CANCELLED TREATMENT_COMPLETED` — completes treatment (S54 adds state) ✓
- Line 183: `action_scheduled doctor_1st` — already has guard ✓
- Line 377: `analysis_result treatment_needed` — `replace()` only, safe ✓

#### Point 1 — line 163 (`action_scheduled analysis`)

```python
# before:
                _doctor_1st_kind = TrackBStageKind.EMPTY
                state = AnalysisTrackState(

# after:
                _doctor_1st_kind = TrackBStageKind.EMPTY
                if state.kind != TrackStateKind.TREATMENT_ACTIVE:
                    state = AnalysisTrackState(
```

Indent the `state = AnalysisTrackState(...)` block (lines 163-171).

#### Point 2 — line 229 (`ACTION_EXTENDED` analysis chain)

```python
# before:
                appointment_date = parse_iso_date(str(p["new_appointment_date"]))
                state = AnalysisTrackState(

# after:
                appointment_date = parse_iso_date(str(p["new_appointment_date"]))
                if state.kind != TrackStateKind.TREATMENT_ACTIVE:
                    state = AnalysisTrackState(
```

Indent block (lines 229-245).

#### Point 3 — line 299 (`ANALYSIS_SUBMITTED`)

```python
# before:
                _analyses_kind = TrackBStageKind.CLOSED_SUCCESS
                _doctor_1st_kind = TrackBStageKind.ACTIVE
                state = AnalysisTrackState(

# after:
                _analyses_kind = TrackBStageKind.CLOSED_SUCCESS
                _doctor_1st_kind = TrackBStageKind.ACTIVE
                if state.kind != TrackStateKind.TREATMENT_ACTIVE:
                    state = AnalysisTrackState(
```

Indent block (lines 299-312). Metadata above (submitted_event_id, chain_ids, submitted_at, _analyses_kind, _doctor_1st_kind) updates as before.

#### Points 4+5 — lines 324-354 (`analysis_result verdict=ok`)

```python
# before:
            if verdict == "ok":
                _doctor_1st_kind = TrackBStageKind.CLOSED_SUCCESS
                if program_type == "surrogate_donor":
                    ...
                    state = AnalysisTrackState(...)
                else:
                    state = AnalysisTrackState(...)
                analysis_chain_ids = set()

# after:
            if verdict == "ok":
                _doctor_1st_kind = TrackBStageKind.CLOSED_SUCCESS
                if state.kind == TrackStateKind.TREATMENT_ACTIVE:
                    pass
                elif program_type == "surrogate_donor":
                    ...
                    state = AnalysisTrackState(...)
                else:
                    state = AnalysisTrackState(...)
                analysis_chain_ids = set()
```

`_doctor_1st_kind = CLOSED_SUCCESS` always set (line 325). `analysis_chain_ids = set()` and other resets (lines 350-354) always run. Only the state assignment is skipped.

#### Point 6 — line 357 (`analysis_result verdict=rejected`)

```python
# before:
            elif verdict == "rejected":
                _doctor_1st_kind = TrackBStageKind.CLOSED_NEGATIVE
                state = AnalysisTrackState(

# after:
            elif verdict == "rejected":
                _doctor_1st_kind = TrackBStageKind.CLOSED_NEGATIVE
                if state.kind != TrackStateKind.TREATMENT_ACTIVE:
                    state = AnalysisTrackState(
```

Indent block (lines 357-368). Resets (lines 369-373) always run.

#### Point 7 — line 387 (`ACTION_CANCELLED no_show`)

```python
# before:
            if rc == ReasonCode.NO_SHOW.value and appointment_event_id is not None:
                _analyses_kind = TrackBStageKind.CLOSED_NEGATIVE
                state = AnalysisTrackState(

# after:
            if rc == ReasonCode.NO_SHOW.value and appointment_event_id is not None:
                _analyses_kind = TrackBStageKind.CLOSED_NEGATIVE
                if state.kind != TrackStateKind.TREATMENT_ACTIVE:
                    state = AnalysisTrackState(
```

Indent block (lines 387-398). Resets (lines 399-402) always run.

#### Points 8+9 — lines 439 and 450 (`ANALYSIS_DONOR_RESULT`)

```python
# before:
            if donor_verdict == "ok":
                _doctor_2nd_kind = TrackBStageKind.CLOSED_SUCCESS
                state = AnalysisTrackState(

# after:
            if donor_verdict == "ok":
                _doctor_2nd_kind = TrackBStageKind.CLOSED_SUCCESS
                if state.kind != TrackStateKind.TREATMENT_ACTIVE:
                    state = AnalysisTrackState(
```

Same for `elif donor_verdict == "rejected":` (line 448-450). Resets (lines 468-469) always run.

### Summary

One file (`analysis.py`), 9 guard-ifs, one pattern. Per-stage variables and metadata always update. Only `state = AnalysisTrackState(...)` is conditionally skipped when treatment is active. Temporary fix — S57 removes `state.kind` entirely.

---

## Bugfix 4: Archive/Return LLM flow — cancel label + CLI messages deleted prematurely

**Problem:** The Archive "✏️ Своя" and Return "✏️ Своя" LLM flows behave differently from Period flow during text input, even though the LLM part is identical.

Three bugs:

**Bug A — Cancel button "Назад" instead of "Отмена" (Archive only):**
Archive `_handle_custom` shows `◀ Назад` on the text input screen. After Claude responds, `start_cli_normalization` shows `◀ Отмена`. Button text changes mid-flow. Should be `◀ Отмена` everywhere — like Period.

**Bug B — CLI messages deleted prematurely:**
After [✅ Подтверждаю], Archive/Return `_show_confirmation` immediately calls `delete_messages(cli_msg_ids)` — Claude's response and user's text disappear. Manager loses context before confirming Yes/No. In Period, CLI messages stay visible until the final action (date pick).

**Bug C — Confirmation as edit instead of new message:**
`_show_confirmation` uses `edit_message(entry_msg_id)` to overwrite the entry message with the confirmation card. In Period, `show_stage2_calendar(send_new=True)` sends a NEW message below. CLI messages stay above for context.

**Correct behavior (same pattern as Period):**
1. [✅ Подтверждаю] → Claude response + user text stay visible → NEW message "🗑 Архивировать? [Да/Нет]" below
2. [✅ Да] → delete all (CLI + confirmation) → list + popup
3. [❌ Нет] → delete all (CLI + confirmation) → preconfirm

### File 1: `archive_flow.py`

**Bug A — `_handle_custom` line 798:**

Delete:
```python
                    ArchiveFlowTemplates.btn_cancel(),
```

Insert:
```python
                    FlowPrompts.flow_cancel_label(),
```

**Bug B+C — `_show_confirmation` lines 413-424:**

Delete:
```python
    if cli_msg_ids:
        with contextlib.suppress(*_TG_ERRORS):
            await bot.delete_messages(telegram_id, cli_msg_ids)
        await state.update_data(cli_msg_ids=[])
    await edit_message(
        bot,
        chat_id=telegram_id,
        message_id=entry_msg_id,
        text=text,
        reply_markup=_build_confirmation_keyboard(),
        parse_mode="HTML",
    )
```

Insert:
```python
    if cli_msg_ids:
        confirm_msg = await bot.send_message(
            chat_id=telegram_id,
            text=text,
            reply_markup=_build_confirmation_keyboard(),
            parse_mode="HTML",
        )
        await state.update_data(confirmation_msg_id=confirm_msg.message_id)
    else:
        await edit_message(
            bot,
            chat_id=telegram_id,
            message_id=entry_msg_id,
            text=text,
            reply_markup=_build_confirmation_keyboard(),
            parse_mode="HTML",
        )
```

LLM path (`cli_msg_ids` present) → `send_message` (new message, CLI stays).
Button path (`cli_msg_ids=None`) → `edit_message` (replace preconfirm, no CLI to preserve).

**`on_confirm_yes` lines 621-626:**

Delete:
```python
        data = await state.get_data()
        await state.clear()
        cli_msg_ids = list(data.get("cli_msg_ids", []))
        if cli_msg_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(cb.from_user.id, cli_msg_ids)
```

Insert:
```python
        data = await state.get_data()
        await state.clear()
        cli_msg_ids = list(data.get("cli_msg_ids", []))
        confirmation_msg_id = int(data.get("confirmation_msg_id", 0))
        delete_ids = [i for i in [confirmation_msg_id, *cli_msg_ids] if i]
        if delete_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(cb.from_user.id, delete_ids)
```

**`on_confirm_no` lines 660-664:**

Delete:
```python
        cli_msg_ids = list(data.get("cli_msg_ids", []))
        if cli_msg_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(cb.from_user.id, cli_msg_ids)
```

Insert:
```python
        cli_msg_ids = list(data.get("cli_msg_ids", []))
        confirmation_msg_id = int(data.get("confirmation_msg_id", 0))
        delete_ids = [i for i in [confirmation_msg_id, *cli_msg_ids] if i]
        if delete_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(cb.from_user.id, delete_ids)
```

### File 2: `return_flow.py`

Same 3 changes in `_show_confirmation`, `on_confirm_yes`, `on_confirm_no`. Cancel button already uses `FlowPrompts.flow_cancel_label()` — Bug A is Archive-only.

### Pattern match with Period

Identical to `period_reschedule_flow.py`:
- `calendar_msg_id` → `confirmation_msg_id`
- `show_stage2_calendar(send_new=True)` → `bot.send_message(...)`
- Bulk delete `[confirmation_msg_id, *cli_msg_ids]` at [Да]/[Нет]

---

## Bugfix 5: Fire-and-forget normalization + shared streaming library

**Problem:** `start_cli_normalization` blocks the handler for 5-15 seconds while Claude streams. `events_isolation` holds the lock for this FSM key. If the manager sends spam messages during streaming, they queue behind the lock. Content filter can't respond "Дождитесь ответа" because the lock won't let the spam through until streaming finishes.

**Solution:** Copy the fire-and-forget pattern from QA (`qa/features/qa_assistant/handlers/handler.py` lines 180-207) into normalization. Additionally, extract the duplicated streaming code (identical in QA and normalization) into a shared library.

**How it works:**
1. Handler calls `start_cli_normalization` → setup (remove keyboards) → set state to `waiting_llm_review` IMMEDIATELY → fire background task → return in ~50ms → isolation releases
2. Manager spam → content filter sees `waiting_llm_review` → "Дождитесь ответа" instantly
3. Background task finishes streaming → state guard: if state still `waiting_llm_review` → send result with [✅/✏️/◀]
4. If manager clicked [◀ Отмена] during streaming → state=None → task checks → skips sending (no orphan)
5. Clarification (❓) → task sets state back to `waiting_input` → manager can type answer

**Button safety during streaming:** No buttons visible on screen while Claude thinks — entry keyboard removed in setup, result message not yet sent. Manager can only type (blocked by content filter). After streaming: [✅ Подтверждаю] / [✏️ Исправить] / [◀ Отмена] work exactly as before — same states, same handlers.

**Pattern proven in production:** QA handler (`qa/.../handler.py`) uses identical fire-and-forget + state guard since S49.

### File 1 (NEW): `libs/services/claude_streaming.py`

Extract shared code from both QA and normalization:

```python
"""Shared Claude streaming — animation, draft, fire-and-forget."""

import asyncio
import contextlib
import random

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter

from libs.services.claude_process_manager import ClaudeProcessManager
from libs.templates.claude_streaming import ClaudeStreamingTemplates
from libs.templates.waiting_phrases import get_random_phrase

logger = structlog.get_logger(__name__)

_DRAFT_INTERVAL: float = 0.25
_DRAFT_MIN_CHARS: int = 10
_pending: set[asyncio.Task[None]] = set()


def _on_done(task: asyncio.Task[None]) -> None:
    _pending.discard(task)
    if not task.cancelled() and task.exception():
        logger.exception("claude_stream_error", task_name=task.get_name())


async def _waiting_animation(bot: Bot, chat_id: int, draft_id: int) -> None:
    """Animated waiting phrases via send_message_draft."""
    dots = [".", "..", "..."]
    while True:
        phrase = get_random_phrase()
        for dot in dots:
            with contextlib.suppress(TelegramBadRequest, TelegramRetryAfter):
                await bot.send_message_draft(
                    chat_id=chat_id, draft_id=draft_id, text=f"{phrase}{dot}",
                )
            await asyncio.sleep(0.5)


async def stream_to_draft(
    bot: Bot,
    chat_id: int,
    process_manager: ClaudeProcessManager,
    prompt: str,
) -> tuple[str, str | None]:
    """Stream Claude response with waiting animation. Returns (final_text, error).

    Handles: waiting animation → streaming with draft throttling → draft cleanup.
    Used by both QA and normalization flows.
    """
    draft_id = random.randint(1, 2**31 - 1)
    waiting_task = asyncio.create_task(_waiting_animation(bot, chat_id, draft_id))
    accumulated = ""
    last_draft_len = 0
    last_draft_time = 0.0
    animation_stopped = False
    loop = asyncio.get_event_loop()
    error_text: str | None = None

    try:
        async for event in process_manager.send(chat_id, prompt):
            if event.kind == "end":
                accumulated = event.text or accumulated
                break
            if event.kind == "error":
                error_text = event.text
                break
            if not animation_stopped and event.kind in ("text", "thinking"):
                waiting_task.cancel()
                animation_stopped = True
            if event.kind == "thinking":
                draft_text = f"{ClaudeStreamingTemplates.thinking_prefix()}{event.text}"
            elif event.kind == "text":
                draft_text = event.text
                accumulated = event.text
            elif event.kind == "retry":
                draft_text = ClaudeStreamingTemplates.retry_message(event.text)
            elif event.kind == "compacting":
                draft_text = ClaudeStreamingTemplates.compacting_message()
            else:
                continue
            if not draft_text.strip():
                continue
            now = loop.time()
            since_last = now - last_draft_time
            chars_since = len(draft_text) - last_draft_len
            if since_last < _DRAFT_INTERVAL and chars_since < _DRAFT_MIN_CHARS:
                continue
            try:
                await bot.send_message_draft(chat_id=chat_id, draft_id=draft_id, text=draft_text)
            except TelegramBadRequest:
                pass
            except TelegramRetryAfter as e:
                await asyncio.sleep(e.retry_after)
            last_draft_time = now
            last_draft_len = len(draft_text)
    finally:
        if not animation_stopped:
            waiting_task.cancel()
        with contextlib.suppress(TelegramBadRequest):
            await bot.send_message_draft(chat_id=chat_id, draft_id=draft_id, text="​")

    return accumulated, error_text


def fire_and_forget_stream(coro: Any, *, name: str) -> None:
    """Launch streaming coroutine as fire-and-forget with strong ref + error logging."""
    task = asyncio.create_task(coro, name=name)
    _pending.add(task)
    task.add_done_callback(_on_done)


async def drain_pending_streams() -> None:
    """Await all pending stream tasks. Used by test drain."""
    if _pending:
        await asyncio.gather(*_pending, return_exceptions=True)
```

### File 2: `libs/flows/text_input_cli.py` — refactor to fire-and-forget

**DELETE:** `_waiting_animation`, `_stream_to_draft` (moved to `claude_streaming.py`)

**IMPORTANT:** `handle_confirm_callback` (translation phase) also uses `_waiting_animation`. After this refactoring, update its import:
```python
from libs.services.claude_streaming import _waiting_animation
```
Translation streaming in `handle_confirm_callback` does NOT use `stream_to_draft` — it only uses `_waiting_animation` for the waiting phrase animation. The translation loop stays as-is (simple event collection without draft throttling). Bugfix 2's draft clearing in `handle_confirm_callback`'s `finally` block is NOT affected by this refactoring — it's a different code path (translation, not normalization).

**CHANGE `start_cli_normalization`:**

Before — blocks 5-15 sec:
```python
async def start_cli_normalization(msg, state, bot, process_manager, *, event_context, ...):
    # setup
    final_text, error_text = await _stream_to_draft(...)  # BLOCKS
    # handle result, set state
```

After — returns in ~50ms:
```python
async def start_cli_normalization(msg, state, bot, process_manager, *, event_context, ...):
    # setup: metadata, remove keyboards, build prompt (same as before)

    # set state IMMEDIATELY
    current_state = await state.get_state()
    assert current_state is not None
    review_state = current_state.replace("waiting_input", "waiting_llm_review")
    await state.set_state(review_state)
    await state.update_data(
        cli_msg_ids=cli_msg_ids, original_text=raw_text,
        event_context=event_context, correction_count=correction_count,
        cli_start_time=data.get("cli_start_time") or time.time(),
    )

    # fire-and-forget
    fire_and_forget_stream(
        _normalization_task(
            tid, bot, process_manager, state,
            prompt=prompt, entity_id=entity_id,
            event_context=event_context, raw_text=raw_text,
            correction_count=correction_count, cli_msg_ids=cli_msg_ids,
        ),
        name=f"normalizer-{tid}",
    )
```

**ADD `_normalization_task`:**
```python
async def _normalization_task(tid, bot, process_manager, state, *, prompt, ...):
    final_text, error_text = await stream_to_draft(bot, tid, process_manager, prompt)

    # state guard
    current = await state.get_state()
    if current is None or "waiting_llm_review" not in current:
        return

    # handle error → send error msg with [◀ Отмена] (same as before)
    # handle clarification (❓) → set state BACK to waiting_input
    #   input_state = current.replace("waiting_llm_review", "waiting_input")
    #   await state.set_state(input_state)
    # handle success → send result with [✅/✏️/◀] (same as before)
    # update FSM data (same as before)
```

**Consumers (21 flow) — ZERO changes.** Same function, same interface, same `None` return.

### File 3: `qa/features/qa_assistant/handlers/handler.py` — use shared library

**DELETE:** `_waiting_animation`, inline streaming loop (70 lines), `_pending_qa`, `_on_qa_done`

Before:
```python
async def on_question_logic(...):
    # 70 lines of duplicated streaming code
    ...

_pending_qa: set[asyncio.Task[None]] = set()
def _on_qa_done(task): ...

@router.message(...)
async def on_question(message, state, ...):
    await state.set_state(QASg.waiting_response)
    task = asyncio.create_task(on_question_logic(...))
    _pending_qa.add(task)
    task.add_done_callback(_on_qa_done)
```

After:
```python
from libs.services.claude_streaming import stream_to_draft, fire_and_forget_stream

async def on_question_logic(...):
    final_text, error_text = await stream_to_draft(bot, tid, process_manager, question)
    # state guard + send result (20 lines, same as before)
    ...

@router.message(...)
async def on_question(message, state, ...):
    await state.set_state(QASg.waiting_response)
    fire_and_forget_stream(on_question_logic(...), name=f"qa-stream-{tid}")
```

### File 4: `tests/mock_server/client.py` — add drain

```python
from libs.services.claude_streaming import drain_pending_streams

async def _drain_all_renders():
    ...
    await drain_pending_streams()
```

### Summary

| File | Change |
|---|---|
| `libs/services/claude_streaming.py` | NEW — shared streaming (from QA + normalization) |
| `libs/flows/text_input_cli.py` | DELETE duplicated streaming, ADD fire-and-forget |
| `qa/.../handler.py` | DELETE duplicated streaming, USE shared library |
| `tests/mock_server/client.py` | ADD drain |
| 21 consumer flows | ZERO changes |

---

## Bugfix 6: Content filter "Дождитесь ответа" — text fix

**Problem:** `ContentFilterTemplates.translation_in_progress()` shows `❗Дождитесь ответа!` — double exclamation (❗ icon + `!` at end), and text says "ответа" (answer) when it should say "ответа модели" (model's answer).

**File:** `libs/templates/content_filter.py`

Delete:
```python
    @staticmethod
    def translation_in_progress() -> str:
        return _t(
            ru="❗Дождитесь ответа!",
            uz="❗Javobni kuting!",
        )
```

Insert:
```python
    @staticmethod
    def translation_in_progress() -> str:
        return _t(
            ru="❗Дождитесь ответа модели",
            uz="❗Model javobini kuting",
        )
```

---

## Bugfix 7: "Закреплён за собой" → "Она уже в твоём списке"

**Problem:** When a trainee enters a phone number in the add-contact flow and that number belongs to a contact already in **this same trainee's** pipeline list, the bot shows `⚠️ Закреплён за Марина` — as if another person owns it. Should show `✅ Она уже в твоём списке` / `✅ U allaqachon sizning ro'yxatingizda` — because the contact is already hers.

**Current code:** `find_owner_by_phone` returns only `manager.pseudonym` (string). The handler can't tell if the owner is the current trainee or someone else — it always shows "Закреплён за {name}".

### File 1: `call_bot/repositories/contact_phone_repo.py` — return telegram_id too

**`find_owner_by_phone` line 46-57:**

Delete:
```python
    async def find_owner_by_phone(self, phone: str) -> str | None:
        row = await self._pool.fetchrow(
            "SELECT m.pseudonym"
            " FROM call_bot.contact_phones cp"
            " JOIN call_bot.contacts c ON c.id = cp.contact_id"
            " JOIN call_bot.managers m"
            "   ON m.telegram_id = c.assigned_to"
            " WHERE REPLACE(cp.phone, '+', '') = $1"
            " LIMIT 1",
            phone,
        )
        return row["pseudonym"] if row else None
```

Insert:
```python
    async def find_owner_by_phone(
        self, phone: str,
    ) -> tuple[int, str] | None:
        row = await self._pool.fetchrow(
            "SELECT c.assigned_to, m.pseudonym"
            " FROM call_bot.contact_phones cp"
            " JOIN call_bot.contacts c ON c.id = cp.contact_id"
            " JOIN call_bot.managers m"
            "   ON m.telegram_id = c.assigned_to"
            " WHERE REPLACE(cp.phone, '+', '') = $1"
            " LIMIT 1",
            phone,
        )
        if row is None:
            return None
        return int(row["assigned_to"]), row["pseudonym"]
```

Returns `(telegram_id, pseudonym)` or `None`.

### File 2: `call_bot/features/trainee/handlers/add_contact.py` — compare owner

**Lines 102-115:**

Delete:
```python
        owner = await phone_repo.find_owner_by_phone(phone)
        await state.clear()

        if owner is not None:
            await edit_message(
                bot,
                chat_id=tid,
                message_id=main_msg_id,
                text=BatchListTemplates.phone_taken(owner),
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[_cancel_btn()]],
                ),
            )
            return
```

Insert:
```python
        owner = await phone_repo.find_owner_by_phone(phone)
        await state.clear()

        if owner is not None:
            owner_tid, owner_name = owner
            if owner_tid == tid:
                text = BatchListTemplates.phone_own()
            else:
                text = BatchListTemplates.phone_taken(owner_name)
            await edit_message(
                bot,
                chat_id=tid,
                message_id=main_msg_id,
                text=text,
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[_cancel_btn()]],
                ),
            )
            return
```

### File 3: `call_bot/features/trainee/templates/batch_list.py` — add template

After `phone_taken` (line 80), add:

```python
    @staticmethod
    def phone_own() -> str:
        return _t(
            ru="✅ Она уже в твоём списке",
            uz="✅ U allaqachon sizning ro'yxatingizda",
        )
```
