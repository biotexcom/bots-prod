# Phase S53 — Normalizer UX: confirm/edit buttons

## Problem

1. Text confirmation ("да", "подтверждаю") fails — keyword list doesn't cover "правильно", "подтвердил", "теперь ок"
2. No error display when Claude fails — manager sees silence
3. During streaming, spam messages queue behind events_isolation — no feedback during streaming

## Solution

Replace text-based confirmation with inline buttons. Keep `await` streaming (no fire-and-forget — avoids race conditions with cancel). Spam during streaming queues via events_isolation and gets blocked by ContentFilter after streaming finishes.

## Decision: no fire-and-forget for streaming

Fire-and-forget has a race: manager presses Cancel while task streams -> cancel handler deletes cli_msg_ids and clears state -> task finishes and writes orphan message. Keeping `await` is simpler and correct.

---

## Flow

```
MANAGER                               BOT

Sees sub-card (e.g. doctor 1st)
Presses [treatment button]
                                       Shows:
                                       "Введите текст" / "Matn kiriting"
                                       [◀ Отмена] blue

Types: "доксициклин 14 дней"           Handler starts (events_isolation locks)
                                       Manager message STAYS visible
                                       Streams draft: "Собираю информацию..."
                                       (spam queued by isolation)

                                       Claude done:
                                       Deletes manager msg + draft
                                       State -> waiting_llm_review
                                       Shows:
                                       "Доксициклин, курс 14 дней."
                                       [✅ Подтверждаю] blue  [✏️ Исправить] blue
                                       [◀ Отмена] blue
                                       Handler returns (isolation unlocks)
                                       Queued spam -> ContentFilter ->
                                       "⏳ Подождите, идёт обработка" + delete 3s

--- Cancel ---
Presses [◀ Отмена]                     Deletes all cli_msg_ids
                                       State -> None
                                       Renders source sub-card

--- Confirm ---
Presses [✅ Подтверждаю]               State -> waiting_translation
                                       Translates (await, ~2-3s)
                                       Saves RU + UZ event
                                       Deletes all cli_msg_ids
                                       Renders result (sub-card or calendar)

--- Edit ---
Presses [✏️ Исправить]                 State -> waiting_input
                                       edit_message: removes buttons
                                       Shows:
                                       "Доксициклин, курс 14 дней."
                                       (no buttons, clean text)

Types: "убери дозировку"               Manager message STAYS
                                       Streams draft...

                                       Claude OK:
                                       Deletes correction msg + draft
                                       Shows:
                                       "Доксициклин."
                                       [✅ Подтверждаю] blue  [✏️ Исправить] blue
                                       [◀ Отмена] blue

                                       Claude ERROR:
                                       Deletes correction msg + draft
                                       Shows:
                                       "⚠️ Сервер временно недоступен."
                                       [◀ Отмена] blue
```

## What gets deleted when

| Event | Deleted |
|---|---|
| Spam after streaming finishes | Spam msg + "⏳ Подождите" reply -- both after 3s |
| Claude finishes OK | Manager input msg + draft msg |
| [✅ Подтверждаю] + translation done | Message with buttons |
| [◀ Отмена] | All cli_msg_ids |
| Claude error | Manager input msg + draft msg |

## Buttons

All blue (`style="primary"`). Layout:
```
[✅ Подтверждаю]  [✏️ Исправить]
[◀ Отмена]
```

Bilingual:
- `✅ Подтверждаю` / `✅ Tasdiqlayman`
- `✏️ Исправить` / `✏️ Tuzatish`
- `◀ Отмена` / `◀ Bekor qilish` (already exists in FlowPrompts)

## FSM States

| State | Text input behavior |
|---|---|
| `waiting_input` | Text -> Claude as input/correction (handler await blocks) |
| `waiting_llm_review` | ContentFilter blocks: "⏳ Подождите" + delete 3s |
| `waiting_translation` | ContentFilter blocks: "⏳ Подождите" + delete 3s |

---

## Code changes with full BEFORE / AFTER

### 1. `libs/flows/text_input_llm.py` — add enum values

```python
# --- BEFORE ---
class FlowStepAction(StrEnum):
    CANCEL = "cancel"

# --- AFTER ---
class FlowStepAction(StrEnum):
    CANCEL = "cancel"
    CONFIRM = "confirm"
    EDIT = "edit"
```

Why: new callback_data values for the two new buttons.

### 2. `libs/templates/flows.py` — button labels

Add two new static methods to `FlowPrompts` class:

```python
# --- ADD to FlowPrompts class ---
@staticmethod
def confirm_label() -> str:
    return _t(ru="✅ Подтверждаю", uz="✅ Tasdiqlayman")

@staticmethod
def edit_label() -> str:
    return _t(ru="✏️ Исправить", uz="✏️ Tuzatish")
```

Why: bilingual button labels, same pattern as existing `flow_cancel_label()`.

### 3. `libs/flows/text_input_cli.py` — main changes

#### 3a. DELETE these functions entirely

```python
# DELETE all of these:

_CONFIRM_WORDS: frozenset[str] = frozenset(
    {"да", "подтверждаю", "подходит", "ок", "ok", "ha", "yes"}
)

def is_confirmation(text: str) -> bool:
    words = set(text.strip().lower().split())
    return bool(words) and all(w in _CONFIRM_WORDS for w in words)

def _strip_confirmation_prompt(text: str) -> str:
    lines = text.strip().split("\n")
    while (
        lines
        and lines[-1].strip().startswith("<b>")
        and lines[-1].strip().endswith("</b>")
    ):
        lines.pop()
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines).strip()
```

Why: buttons replace text confirmation. Claude no longer adds "Подтверждаешь?" so strip is not needed.

#### 3b. DELETE `handle_llm_review` — replace with two parts

DELETE the entire `handle_llm_review` function (~120 lines). Its logic splits:
- Confirmation branch (lines 261-336) -> moves to `handle_confirm_callback` (new function, 3e)
- Correction branch (lines 338-400) -> moves into `start_cli_normalization` (3c below)

Why: confirmation is now a button callback, not text. Correction is handled by the same `start_cli_normalization` when state returns to `waiting_input` after pressing [Edit].

#### 3c. CHANGE `start_cli_normalization` — buttons + correction support

```python
# --- BEFORE (around line 214) ---
    final_msg = await bot.send_message(
        chat_id=tid,
        text=final_text,
        parse_mode="HTML",
    )
    cli_msg_ids.append(final_msg.message_id)

# --- AFTER ---
    is_clarification = final_text.lstrip().startswith("❓")
    cancel_btn = styled_button(
        FlowPrompts.flow_cancel_label(),
        FlowStepCb(step=FlowStepAction.CANCEL).pack(),
        style="primary",
    )

    if is_clarification:
        # Claude asked a question ("Уточните...") — no Confirm button.
        # State stays waiting_input so manager can answer with text.
        reply_markup = InlineKeyboardMarkup(
            inline_keyboard=[[cancel_btn]],
        )
    else:
        # Normalized text — all 3 buttons.
        # State will change to waiting_llm_review below.
        confirm_btn = styled_button(
            FlowPrompts.confirm_label(),
            FlowStepCb(step=FlowStepAction.CONFIRM).pack(),
            style="primary",
        )
        edit_btn = styled_button(
            FlowPrompts.edit_label(),
            FlowStepCb(step=FlowStepAction.EDIT).pack(),
            style="primary",
        )
        reply_markup = InlineKeyboardMarkup(
            inline_keyboard=[[confirm_btn, edit_btn], [cancel_btn]],
        )

    final_msg = await bot.send_message(
        chat_id=tid,
        text=final_text,
        parse_mode="HTML",
        reply_markup=reply_markup,
    )
    cli_msg_ids.append(final_msg.message_id)

    # Only switch to waiting_llm_review for normalized text.
    # Clarification keeps waiting_input — manager answers with text.
    if not is_clarification:
        current_state = await state.get_state()
        assert current_state is not None
        review_state = current_state.replace("waiting_input", "waiting_llm_review")
        await state.set_state(review_state)
```

Why: clarification = question from Claude, no `<b>` tags. Manager should answer,
not confirm. Only normalized text (with `<b>`) gets [Confirm][Edit][Cancel].
Clarification gets only [Cancel] and stays in `waiting_input`.

#### 3d. CHANGE `start_cli_normalization` — add correction support

After [Edit] manager types correction text -> `start_cli_normalization` is called again (state = `waiting_input`). Currently corrections go through `handle_llm_review` (lines 338-400). After deleting `handle_llm_review`, `start_cli_normalization` must handle corrections too.

```python
# --- ADD to start_cli_normalization, BEFORE building the prompt ---
    last_normalized = str(data.get("last_normalized_text", ""))
    correction_count = int(data.get("correction_count", 0))

    if last_normalized:
        # This is a CORRECTION (after [Edit] button)
        correction_count += 1
        if not process_manager.is_alive(tid):
            prompt = (
                f"КОНТЕКСТ: {event_context}\n"
                f"Предыдущий текст: {last_normalized}.\n"
                f"Менеджер просит: {raw_text}"
            )
        else:
            prompt = raw_text
    elif existing_text:
        # Merge mode (treatment addition)
        prompt = (
            f"ДЕЙСТВИЕ: дополнение лечения\n"
            f"ТЕКУЩЕЕ ЛЕЧЕНИЕ: {existing_text}\n"
            f"НОВЫЙ ВВОД: {raw_text}"
        )
    else:
        # First input
        prompt = f"КОНТЕКСТ: {event_context}\nВВОД: {raw_text}"
```

And update `state.update_data` at the end to save `correction_count`.

Why: preserves correction context from deleted `handle_llm_review`. If Claude process is alive, it remembers context; if dead, sends full prompt with previous text.

#### 3e. ADD `handle_confirm_callback` — new function

```python
async def handle_confirm_callback(
    cb: CallbackQuery,
    state: FSMContext,
    bot: Bot,
    process_manager: ClaudeProcessManager,
) -> CliSaveContext | None:
    """[✅ Подтверждаю] button — translate and return save context."""
    assert cb.from_user is not None
    tid = cb.from_user.id
    data = await state.get_data()
    entity_id = int(data.get("contact_id", 0))
    cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
    last_text = str(data.get("last_normalized_text", ""))
    start_time = float(data.get("cli_start_time", time.time()))
    correction_count = int(data.get("correction_count", 0))

    final_ru = last_text
    await state.set_state(NormalizerLockSG.waiting_translation)

    draft_id = random.randint(1, 2**31 - 1)
    translate_wait = asyncio.create_task(
        _waiting_animation(bot, tid, draft_id),
    )
    translate_prompt = (
        "TRANSLATE TO UZBEK LATIN. Output ONLY the translation:\n"
        + final_ru
    )
    final_uz = ""
    translate_error = False
    try:
        async for event in process_manager.send(tid, translate_prompt):
            if event.kind == "text":
                final_uz = event.text
            elif event.kind == "end":
                final_uz = event.text or final_uz
                break
            elif event.kind == "error":
                logger.warning(
                    "normalizer_translation_error",
                    tid=tid,
                    contact_id=entity_id,
                    error=event.text,
                )
                translate_error = True
                break
    finally:
        translate_wait.cancel()

    if translate_error:
        with contextlib.suppress(TelegramBadRequest):
            if cli_msg_ids:
                await bot.delete_messages(tid, cli_msg_ids)
        cancel_btn = styled_button(
            FlowPrompts.flow_cancel_label(),
            FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            style="primary",
        )
        err_msg = await bot.send_message(
            chat_id=tid,
            text=ClaudeStreamingTemplates.classify_error(""),
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[cancel_btn]],
            ),
        )
        await state.update_data(cli_msg_ids=[err_msg.message_id])
        return None

    duration = time.time() - start_time
    logger.info(
        "normalizer_confirmed",
        tid=tid,
        contact_id=entity_id,
        final_ru=final_ru,
        final_uz=final_uz,
        correction_count=correction_count,
        duration_sec=round(duration, 1),
    )

    await state.update_data(cli_msg_ids=cli_msg_ids)

    entry_msg_id = int(data.get("entry_msg_id", 0))
    return CliSaveContext(
        telegram_id=tid,
        entity_id=entity_id,
        entry_msg_id=entry_msg_id,
        full_ru=final_ru,
        full_uz=final_uz,
        cli_msg_ids=cli_msg_ids,
        correction_count=correction_count,
        duration_sec=round(duration, 1),
    )
```

Why: this is the translation + save-context logic extracted from the old `handle_llm_review` confirmation branch. Called by each consumer's `stage1_confirm` callback handler.

#### 3f. ADD `handle_edit_callback` — new function

```python
async def handle_edit_callback(
    cb: CallbackQuery,
    state: FSMContext,
) -> None:
    """[✏️ Исправить] button — remove buttons, set state to waiting_input."""
    assert cb.message is not None
    await cb.message.edit_reply_markup(reply_markup=None)
    current = await state.get_state()
    assert current is not None
    input_state = current.replace("waiting_llm_review", "waiting_input")
    await state.set_state(input_state)
```

Why: removes buttons from the normalized text message and switches state to `waiting_input` so manager can type a correction. Manager's next text message will be handled by `start_cli_normalization` (same as initial input).

### 4. `potential/features/potential_pipeline/handlers/__init__.py` — ContentFilter + EDIT handler

#### 4a. Split ContentFilter registration

```python
# --- BEFORE ---
# In _register_text_states(), the loop registers BOTH states with text rule:
for sg in _TEXT_INPUT_GROUPS:
    content_mw.register(_state_key(sg.waiting_input), text_rule)
    if hasattr(sg, "waiting_llm_review"):
        content_mw.register(_state_key(sg.waiting_llm_review), text_rule)

# --- AFTER ---
# waiting_input: text allowed (manager types correction)
# waiting_llm_review: text BLOCKED (buttons only)
block_rule = ContentRule(
    allowed=frozenset(),
    error_msg=ContentFilterTemplates.translation_in_progress(),
)
for sg in _TEXT_INPUT_GROUPS:
    content_mw.register(_state_key(sg.waiting_input), text_rule)
    if hasattr(sg, "waiting_llm_review"):
        content_mw.register(_state_key(sg.waiting_llm_review), block_rule)
```

Why: in `waiting_llm_review`, manager should press buttons, not type text. Any text is spam -> ContentFilter blocks with "⏳ Подождите" and deletes after 3s.

#### 4b. Register generic EDIT handler on parent router

```python
# --- ADD in register_all() ---
from libs.flows.text_input_cli import handle_edit_callback
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb

@router.callback_query(FlowStepCb.filter(F.step == FlowStepAction.EDIT))
@inject
async def on_edit(cb: CallbackQuery, state: FSMContext) -> None:
    await handle_edit_callback(cb, state)
```

Why: EDIT is generic (same for all 21 flows — just remove buttons and set state). One handler on parent router. No StateFilter needed — EDIT only fires when buttons are visible.

### 5-25. Consumer flows — 21 files, mechanical change

Each file changes `stage1_confirm` from message handler to callback handler.

```python
# --- BEFORE (in each flow file) ---
from libs.flows.text_input_cli import handle_llm_review, start_cli_normalization

@parent.message(FlowSG.waiting_llm_review, F.text)
@inject
async def stage1_confirm(
    msg: Message,
    state: FSMContext,
    process_manager: FromDishka[NormalizerProcessManager],
    canceller: FromDishka[SomeService],
    card_fetcher: FromDishka[CardFetcher],
    bot: FromDishka[Bot],
    settings: FromDishka[Settings],
) -> None:
    ctx = await handle_llm_review(msg, state, bot, process_manager)
    if ctx is None:
        return
    # ... consumer-specific save logic (STAYS THE SAME) ...

# --- AFTER ---
from libs.flows.text_input_cli import handle_confirm_callback, start_cli_normalization
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb

@parent.callback_query(
    FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
    StateFilter(FlowSG.waiting_llm_review),
)
@inject
async def stage1_confirm(
    cb: CallbackQuery,
    state: FSMContext,
    process_manager: FromDishka[NormalizerProcessManager],
    canceller: FromDishka[SomeService],
    card_fetcher: FromDishka[CardFetcher],
    bot: FromDishka[Bot],
    settings: FromDishka[Settings],
) -> None:
    ctx = await handle_confirm_callback(cb, state, bot, process_manager)
    if ctx is None:
        return
    # ... consumer-specific save logic (STAYS THE SAME) ...
```

Changes per file:
1. Import: `handle_llm_review` -> `handle_confirm_callback`, add `FlowStepAction, FlowStepCb`
2. Decorator: `@parent.message(SG.waiting_llm_review, F.text)` -> `@parent.callback_query(FlowStepCb.filter(F.step == FlowStepAction.CONFIRM), StateFilter(SG.waiting_llm_review))`
3. First param: `msg: Message` -> `cb: CallbackQuery`
4. Call: `handle_llm_review(msg, ...)` -> `handle_confirm_callback(cb, ...)`
5. Save logic after `if ctx is None: return` — UNCHANGED

Files (21):
| # | File |
|---|---|
| 5 | `potential/features/potential_pipeline/handlers/track_a/period_cancel_flow.py` |
| 6 | `potential/features/potential_pipeline/handlers/track_a/period_reschedule_flow.py` |
| 7 | `potential/features/potential_pipeline/handlers/track_a/coke_stop_flow.py` |
| 8 | `potential/features/potential_pipeline/handlers/track_a/coke_extend_flow.py` |
| 9 | `potential/features/potential_pipeline/handlers/track_b/analyses_cancel_flow.py` |
| 10 | `potential/features/potential_pipeline/handlers/track_b/analyses_reschedule_flow.py` |
| 11 | `potential/features/potential_pipeline/handlers/track_b/analyses_result_reschedule_flow.py` |
| 12 | `potential/features/potential_pipeline/handlers/track_b/treatment_cancel_flow.py` |
| 13 | `potential/features/potential_pipeline/handlers/track_b/treatment_prolong_flow.py` |
| 14 | `potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py` |
| 15 | `potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py` |
| 16 | `potential/features/potential_pipeline/handlers/track_b/donor_verdict_rejected_flow.py` |
| 17 | `potential/features/potential_pipeline/handlers/track_c/other_text_flow.py` |
| 18 | `potential/features/potential_pipeline/handlers/track_c/other_cancel_flow.py` |
| 19 | `potential/features/potential_pipeline/handlers/track_c/other_reschedule_picker.py` |
| 20 | `potential/features/potential_pipeline/handlers/track_d/dif_reschedule_flow.py` |
| 21 | `potential/features/potential_pipeline/handlers/track_d/dif_skip_flow.py` |
| 22 | `potential/features/potential_pipeline/handlers/track_d/flight_reschedule_flow.py` |
| 23 | `potential/features/potential_pipeline/handlers/track_d/not_flown_flow.py` |
| 24 | `potential/features/potential_pipeline/handlers/archive/archive_flow.py` |
| 25 | `potential/features/potential_pipeline/handlers/callback/return_flow.py` |

### 26-33. Claude rules — remove confirmation prompt + add clarification marker

#### 26. `potential-normalizer/CLAUDE.md`

Line 8 (clarification rule):
```
BEFORE: - If the input is ambiguous — ASK for clarification. Do NOT guess. When asking, do NOT add a confirmation line.
AFTER:  - If the input is ambiguous — ASK for clarification. Do NOT guess. Start clarification with ❓ on the first character.
```

Lines 11-13 (output discipline):
```
BEFORE:
  1. Normalized text + <b>Подтверждаешь?</b> (or <b>Tasdiqlaysizmi?</b>)
  2. A clarification question (no confirmation line)
  3. A pure translation

AFTER:
  1. Normalized text (no confirmation line, no extra text after it)
  2. A clarification question (MUST start with ❓ as first character)
  3. A pure translation
```

Line 28 (style - end every text):
```
DELETE: - End every normalized text with <b>Подтверждаешь?</b> (or <b>Tasdiqlaysizmi?</b> for Uzbek). For merge mode: <b>Добавил к лечению. Подтверждаешь?</b>
ADD:    - Do NOT add any confirmation line at the end. Output ONLY the normalized text, nothing after it.
```

#### 27. `potential-normalizer/.claude/rules/potential-normalizer-formatting.md`

```
# --- DELETE ---
The confirmation line at the end is always <b>bold</b>.

# --- REPLACE with ---
Do NOT add any confirmation line ("Подтверждаешь?", "Tasdiqlaysizmi?") at the end.
Output ONLY the normalized text.
```

#### 28. `potential-normalizer/.claude/rules/potential-normalizer-examples.md`

Delete the `<b>Подтверждаешь?</b>` and `<b>Tasdiqlaysizmi?</b>` line from the END of every example output. Keep all normalized text above it. Example:

```
# --- BEFORE ---
Output:
1. Эутирокс 60 дней, контроль ТТГ через 2 месяца
2. Консультация терапевта

<b>Подтверждаешь?</b>

# --- AFTER ---
Output:
1. Эутирокс 60 дней, контроль ТТГ через 2 месяца
2. Консультация терапевта
```

Apply to ALL examples in the file (~20 examples).

#### 29. `qa-assistant/.claude/rules/potential-normalizer-claude.md`

Same changes as #26.

#### 30. `qa-assistant/.claude/rules/potential-normalizer-formatting.md`

Same changes as #27.

#### 31. `qa-assistant/.claude/rules/potential-normalizer-examples.md`

Same changes as #28.

#### 32. `qa-assistant/.claude/rules/llm-normalization.md`

Update sections 2.3 and 2.4:

```
# --- BEFORE section 2.3 ---
The bot sends a clean version with "**Подтверждаешь?**" at the end.

# --- AFTER section 2.3 ---
The bot sends a clean version with two buttons below:
[✅ Подтверждаю] [✏️ Исправить]
[◀ Отмена]

# --- BEFORE section 2.4 ---
To confirm — type: "да", "подтверждаю", "подходит", "ок", "ok", "ha", "yes"
To correct — type what to change

# --- AFTER section 2.4 ---
To confirm — press [✅ Подтверждаю]
To correct — press [✏️ Исправить], then type the correction
To cancel — press [◀ Отмена]
```

#### 33. `docs/potential/llm-normalization.md`

Same changes as #32.

### 34-35. Tests

#### 34. `tests/libs/flows/test_text_input_cli.py`

```python
# DELETE these test classes entirely:
class TestIsConfirmation: ...
class TestIsConfirmationProperty: ...
class TestStripConfirmationPrompt: ...
class TestStripConfirmationPromptProperty: ...

# ADD new tests:
class TestHandleConfirmCallback:
    async def test_translates_and_returns_context(self): ...
    async def test_translation_error_shows_error_message(self): ...

class TestHandleEditCallback:
    async def test_removes_buttons_and_sets_waiting_input(self): ...
```

#### 35. `tests/libs/middleware/test_content_filter_drift.py`

```python
# --- BEFORE ---
# Drift-lock expects waiting_llm_review registered with allowed={"text"}

# --- AFTER ---
# Drift-lock expects waiting_llm_review registered with allowed=frozenset()
```

---

---

## QA assistant — spam blocking during streaming

### Problem

Manager writes a question to QA assistant. While Claude streams response (~5-30s), manager spams messages. Currently events_isolation blocks them — no feedback. After streaming, spam goes through as new questions.

### Solution

Fire-and-forget streaming + `waiting_response` state. Safe because QA has no cancel button — no race condition.

### Flow

```
Manager writes question              Handler sets state = waiting_response
                                     Fire-and-forget: stream Claude response
                                     Handler returns (isolation unlocks)

Spams: "алло"                        ContentFilter: "⏳ Подождите" + delete 3s
Spams: "ты тут?"                     ContentFilter: "⏳ Подождите" + delete 3s

                                     Claude done:
                                     Check state == waiting_response (still valid)
                                     Send response message
                                     State -> waiting_question
                                     Manager can write again

Tab switch during streaming:
                                     cleanup() kills Claude process
                                     Fire-and-forget gets error
                                     Checks state != waiting_response -> skip response
```

### Files (4)

#### 36. `qa/features/qa_assistant/states.py`

```python
# --- BEFORE ---
class QASg(StatesGroup):
    waiting_question = State()

# --- AFTER ---
class QASg(StatesGroup):
    waiting_question = State()
    waiting_response = State()
```

#### 37. `qa/features/qa_assistant/handlers/__init__.py`

```python
# --- ADD after existing content_mw.register ---
response_state = QASg.waiting_response.state
assert response_state is not None
content_mw.register(
    response_state,
    ContentRule(
        allowed=frozenset(),
        error_msg=ContentFilterTemplates.translation_in_progress(),
    ),
)
```

ContentFilter text: "⏳ Подождите, идёт обработка" — same as normalizer.

#### 38. `qa/features/qa_assistant/handlers/handler.py`

```python
# --- BEFORE on_question ---
@router.message(StateFilter(QASg.waiting_question), F.text)
@inject
async def on_question(
    message: Message,
    qa_process_manager: FromDishka[ClaudeProcessManager],
    qa_session: FromDishka[RedisQASession],
) -> None:
    assert message.text is not None
    assert message.bot is not None
    tid = message.from_user.id
    await qa_session.add_msg_id(tid, message.message_id)
    await on_question_logic(
        telegram_id=tid,
        question=message.text,
        bot=message.bot,
        process_manager=qa_process_manager,
        qa_session=qa_session,
    )

# --- AFTER on_question ---
_pending_qa: set[asyncio.Task[None]] = set()

def _on_qa_done(task: asyncio.Task[None]) -> None:
    _pending_qa.discard(task)
    if not task.cancelled() and task.exception():
        logger.exception("qa_stream_error", task_name=task.get_name())

@router.message(StateFilter(QASg.waiting_question), F.text)
@inject
async def on_question(
    message: Message,
    state: FSMContext,
    qa_process_manager: FromDishka[ClaudeProcessManager],
    qa_session: FromDishka[RedisQASession],
) -> None:
    assert message.text is not None
    assert message.bot is not None
    tid = message.from_user.id
    await qa_session.add_msg_id(tid, message.message_id)
    await state.set_state(QASg.waiting_response)
    task = asyncio.create_task(
        on_question_logic(
            telegram_id=tid,
            question=message.text,
            bot=message.bot,
            process_manager=qa_process_manager,
            qa_session=qa_session,
            state=state,
        ),
        name=f"qa-stream-{tid}",
    )
    _pending_qa.add(task)
    task.add_done_callback(_on_qa_done)
```

```python
# --- BEFORE on_question_logic signature ---
async def on_question_logic(
    *,
    telegram_id: int,
    question: str,
    bot: Bot,
    process_manager: ClaudeProcessManager,
    qa_session: RedisQASession,
) -> None:

# --- AFTER on_question_logic signature ---
async def on_question_logic(
    *,
    telegram_id: int,
    question: str,
    bot: Bot,
    process_manager: ClaudeProcessManager,
    qa_session: RedisQASession,
    state: FSMContext,
) -> None:
```

```python
# --- ADD at the end of on_question_logic, BEFORE sending final_msg ---
    # Tab switch guard: if state changed, don't send response
    current = await state.get_state()
    if current != QASg.waiting_response.state:
        return

# --- ADD at the very end, AFTER sending final_msg + add_msg_id ---
    await state.set_state(QASg.waiting_question)
```

#### 39. `tests/qa/`

Update tests that check QA state transitions.

---

**Total: 39 files.**

Summary by category:
- 3 libs files (enum, templates, cli flow)
- 1 handler __init__.py (ContentFilter + EDIT handler)
- 21 consumer flows (mechanical: message -> callback)
- 8 Claude rules / docs (remove confirmation prompt)
- 2 test files (delete old, add new)
- 4 QA files (spam blocking)
