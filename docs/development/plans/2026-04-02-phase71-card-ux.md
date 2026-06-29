# Phase 71: Card UX — Section Headers + Disposition Texts + Start Flow

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix UX issues found during manual testing: add section headers to card after disposition, rename disposition buttons to avoid duplication with call results, simplify /start to always show full onboarding, change notify to popup, reduce refresh cooldown.

**Architecture:** Pure presentation changes in templates + render_card. /start flow simplified by removing the returning-trainee shortcut. Notify changed from `bot.send_message` to `callback.answer` popup. Empty batch shows "Свободных контактов нет" + 🔄 Обновить button.

**Tech Stack:** aiogram, structlog, asyncio, frozen dataclasses

---

### Task 1: Commit already-applied fixes (share dedup + disposition optimization)

Two fixes are already in the working tree from this session. Commit them first.

**Files:**
- Modified: `call_bot/services/sheets_report_service.py` (share dedup)
- Modified: `call_bot/features/trainee/handlers/disposition.py` (removed second get_card_data)
- Modified: `.claude/rules/development-plan.md` (Phase 71 description)

- [ ] **Step 1: Run tests to verify working tree is clean**

Run: `pytest tests/call_bot/services/test_sheets_report_service.py tests/call_bot/features/trainee/ -x -v`
Expected: all PASS

- [ ] **Step 2: Commit**

```bash
git add call_bot/services/sheets_report_service.py call_bot/features/trainee/handlers/disposition.py .claude/rules/development-plan.md
git commit -m "fix: deduplicate share when same email + remove redundant get_card_data in disposition"
```

---

### Task 2: Add section headers to card after disposition is selected

When disposition is already selected, the card shows call result and disposition text without visual separation. Add headers: "📞 Результат звонка:" before result_text and "📋 Ваш выбор:" before selected_disposition.

**Files:**
- Modify: `call_bot/features/trainee/templates/contact_card.py`
- Modify: `call_bot/features/trainee/render_card.py:246-253`
- Test: `tests/call_bot/features/trainee/test_render.py`

- [ ] **Step 1: Add template methods for section headers**

In `call_bot/features/trainee/templates/contact_card.py`, add after the `btn_refresh` method:

```python
@staticmethod
def section_call_result() -> str:
    return _t(ru="📞 Результат звонка:", uz="📞 Qo'ng'iroq natijasi:")

@staticmethod
def section_your_choice() -> str:
    return _t(ru="📋 Ваш выбор:", uz="📋 Sizning tanlovingiz:")
```

- [ ] **Step 2: Write failing test — headers appear when disposition selected**

In `tests/call_bot/features/trainee/test_render.py`, add to `TestFormatCardText`:

```python
def test_disposition_selected_shows_section_headers(self) -> None:
    """When disposition is selected, result_text and selected_disposition get headers."""
    from call_bot.features.trainee.render_card import render_card
    from call_bot.features.trainee.templates import ContactCardTemplates

    contact = _make_contact()
    state = ContactState(result=CallResult.BUSY, cause=17)
    _, flags = format_card_text(contact, state, disposition="busy")

    assert flags.has_result is True
    assert flags.selected_disposition is not None
    assert flags.result_text is not None
    # Headers must be present in the text fields
    assert flags.result_text.startswith(ContactCardTemplates.section_call_result())
    assert flags.selected_disposition.startswith(ContactCardTemplates.section_your_choice())
```

- [ ] **Step 3: Run test to verify it fails**

Run: `pytest tests/call_bot/features/trainee/test_render.py::TestFormatCardText::test_disposition_selected_shows_section_headers -xvs`
Expected: FAIL — result_text doesn't start with header

- [ ] **Step 4: Implement — add headers in format_card_text**

In `call_bot/features/trainee/render_card.py`, modify the disposition-selected branch (line 67-74). Replace:

```python
        if disposition is not None:
            return card_text, CardFlags(
                has_result=True,
                result_text=result_text,
                selected_disposition=DispositionTemplates.selected_text(disposition),
                show_back=True,
            )
```

With:

```python
        if disposition is not None:
            header_result = ContactCardTemplates.section_call_result()
            header_choice = ContactCardTemplates.section_your_choice()
            return card_text, CardFlags(
                has_result=True,
                result_text=f"{header_result}\n{result_text}",
                selected_disposition=f"{header_choice}\n{DispositionTemplates.selected_text(disposition)}",
                show_back=True,
            )
```

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/call_bot/features/trainee/test_render.py::TestFormatCardText::test_disposition_selected_shows_section_headers -xvs`
Expected: PASS

- [ ] **Step 6: Verify no headers when disposition NOT selected**

Add test:

```python
def test_no_headers_when_disposition_not_selected(self) -> None:
    """When disposition buttons shown (not yet selected), no section headers."""
    from call_bot.features.trainee.templates import ContactCardTemplates

    contact = _make_contact()
    state = ContactState(result=CallResult.BUSY, cause=17)
    _, flags = format_card_text(contact, state)

    assert flags.has_result is True
    assert flags.show_disposition is True
    assert flags.result_text is not None
    assert not flags.result_text.startswith(ContactCardTemplates.section_call_result())
```

Run: `pytest tests/call_bot/features/trainee/test_render.py -xvs -k "test_no_headers_when"` — expected PASS

- [ ] **Step 7: Commit**

```bash
git add call_bot/features/trainee/templates/contact_card.py call_bot/features/trainee/render_card.py tests/call_bot/features/trainee/test_render.py
git commit -m "feat: add section headers to card after disposition selected"
```

---

### Task 3: Rename disposition button texts to avoid duplication

NOT_REACHED disposition buttons use same text as call results (both "☎️ Занято"). Rename to describe what the trainee heard from the autoresponder.

**Files:**
- Modify: `call_bot/features/trainee/templates/disposition.py`
- Test: `tests/call_bot/features/trainee/test_render_disposition.py`

- [ ] **Step 1: Write failing test — new button texts**

In `tests/call_bot/features/trainee/test_render_disposition.py`, add:

```python
from call_bot.features.trainee.templates import DispositionTemplates


class TestDispositionTexts:
    def test_phone_off_says_abonent(self) -> None:
        text = DispositionTemplates.btn_phone_off()
        assert "Абонент" in text or "Abonent" in text

    def test_unavailable_says_abonent(self) -> None:
        text = DispositionTemplates.btn_unavailable()
        assert "Абонент" in text or "Abonent" in text

    def test_blocked_says_nomer(self) -> None:
        text = DispositionTemplates.btn_blocked()
        assert "Номер" in text or "Raqam" in text
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/features/trainee/test_render_disposition.py::TestDispositionTexts -xvs`
Expected: FAIL — current texts say "Выключен / вне зоны", not "Абонент выключен"

- [ ] **Step 3: Update disposition template texts**

In `call_bot/features/trainee/templates/disposition.py`, change 3 methods:

`btn_phone_off`:
```python
@staticmethod
def btn_phone_off() -> str:
    return _t(ru="📴 Абонент выключен", uz="📴 Abonent o'chirilgan")
```

`btn_unavailable`:
```python
@staticmethod
def btn_unavailable() -> str:
    return _t(ru="⏳ Абонент недоступен", uz="⏳ Abonent mavjud emas")
```

`btn_blocked`:
```python
@staticmethod
def btn_blocked() -> str:
    return _t(ru="🔒 Номер заблокирован", uz="🔒 Raqam bloklangan")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/features/trainee/test_render_disposition.py -xvs`
Expected: all PASS

- [ ] **Step 5: Update onboarding step 3 template to match new texts**

In `call_bot/features/trainee/templates/onboarding.py`, the `step_disposition()` method already uses the correct texts ("Абонент выключен", "Абонент недоступен", "Номер заблокирован") — verify this is the case. If any text doesn't match the new button text, update it.

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/trainee/templates/disposition.py tests/call_bot/features/trainee/test_render_disposition.py
git commit -m "fix: rename disposition buttons to avoid duplication with call results"
```

---

### Task 4: Notify "Таблица создана" — popup instead of message

Change from `bot.send_message` + `schedule_delete` to `callback.answer(text, show_alert=False)` — a toast notification that disappears automatically.

**Problem:** `notify` runs in a background task (sheets service), but `callback.answer()` can only be called once per callback and must happen within ~30 seconds. The background task for first-time creation (create + share + header + append) may take 5-10 seconds — still within the limit, but `callback.answer()` is already called at the end of `on_disposition`. So `callback.answer` cannot be used from background.

**Solution:** Keep `bot.send_message` but remove `schedule_delete` — just send a silent message. Or simpler: remove notify entirely for first creation (the trainee sees the row in Google Sheets). The user asked for a popup — but popup from background is not possible since `callback.answer()` is already called synchronously.

**Alternative chosen:** Send `bot.send_message` with the text, then `schedule_delete` after 5 seconds (current behavior but with shorter delay). This already works. The popup approach is not feasible from background tasks.

**Decision: SKIP this task** — current behavior (message + auto-delete in 3 seconds) is the best we can do from a background task. `callback.answer` is already consumed by the handler. Document why in the plan.

---

### Task 5: Extract `load_batch` into BatchService + /start always full onboarding

Two changes: (a) extract batch loading logic from `on_understood` into `BatchService.load_batch()` so `on_understood`, `on_refresh_batch`, and `on_new_batch` all call one method — no duplication; (b) remove "returning trainee" shortcut, `/start` always shows 3 onboarding steps.

**Architecture decision (Variant E):** `load_batch(telegram_id, last_contact_id)` takes `last_contact_id` as parameter (handler reads it from RedisTraineeSession — presentation layer concern). `BatchService` gets `ManagerRoleReader` as new dep (6 total, needed for `calc_start_position` inside `load_batch` when `last_contact_id is None`). No `RedisTraineeSession` in service — stays in handler. No service-to-service calls.

**Files:**
- Modify: `call_bot/services/batch_service.py` (add `load_batch` method + `ManagerRoleReader` dep)
- Modify: `call_bot/services/protocols.py` (add `load_batch` to `BatchFetcher`)
- Modify: `call_bot/providers/batch.py` (add `ManagerRoleReader` to BatchService deps)
- Modify: `call_bot/features/trainee/handlers/batch.py` (simplify all 3 handlers, remove `ManagerRoleReader` dep)
- Modify: `call_bot/features/trainee/handlers/onboarding.py` (remove `last_id` check)
- Modify: `call_bot/features/trainee/templates/onboarding.py` (remove `ready_prompt_returning`)
- Modify: `call_bot/features/trainee/templates/batch_list.py` (add empty batch texts)
- Test: `tests/call_bot/features/test_start.py`
- Test: `tests/call_bot/services/test_batch_service.py`

- [ ] **Step 1: Add `load_batch` to BatchFetcher protocol**

In `call_bot/services/protocols.py`, add to `BatchFetcher`:

```python
    async def load_batch(
        self, telegram_id: int, last_contact_id: int | None,
    ) -> list[Contact]: ...
```

This method: resume_batch → if None, calc_start_position → get_batch. Raises `BatchExhaustedError` if no contacts.

- [ ] **Step 2: Write failing test for load_batch**

In `tests/call_bot/services/test_batch_service.py`, add test:

```python
async def test_load_batch_resumes_existing(self, service, mock_deps):
    """load_batch returns existing assigned contacts if available."""
    contacts = [_make_contact(1), _make_contact(2)]
    mock_deps.reader.resume_batch.return_value = contacts

    result = await service.load_batch(123, last_contact_id=50)

    assert result == contacts
    mock_deps.reader.resume_batch.assert_awaited_once()

async def test_load_batch_gets_new_when_no_assigned(self, service, mock_deps):
    """load_batch fetches new batch when no assigned contacts."""
    mock_deps.reader.resume_batch.return_value = None
    contacts = [_make_contact(51), _make_contact(52)]
    mock_deps.reader.get_batch.return_value = contacts

    result = await service.load_batch(123, last_contact_id=50)

    assert result == contacts
```

- [ ] **Step 3: Run test to verify it fails**

Run: `pytest tests/call_bot/services/test_batch_service.py -xvs -k "test_load_batch"`
Expected: FAIL — method doesn't exist

- [ ] **Step 4: Implement load_batch in BatchService**

In `call_bot/services/batch_service.py`, add `ManagerRoleReader` as new dep and the `load_batch` method:

Add to `__init__` params: `manager_reader: ManagerRoleReader`. Add to `__slots__`: `"_manager_reader"`. Add `self._manager_reader = manager_reader`.

Add imports: `from operator import attrgetter`, `from libs.models.enums import ManagerRole`, `from libs.repositories.protocols import ManagerRoleReader`.

```python
async def load_batch(
    self, telegram_id: int, last_contact_id: int | None,
) -> list[Contact]:
    """Load batch: resume existing or fetch new. Raises BatchExhaustedError."""
    contacts = await self.resume_batch(telegram_id)
    if contacts is not None:
        return contacts

    if last_contact_id is None:
        managers = await self._manager_reader.get_active_by_role(
            ManagerRole.TRAINEE,
        )
        managers_sorted = sorted(managers, key=attrgetter("id"))
        manager_index = next(
            i for i, m in enumerate(managers_sorted)
            if m.telegram_id == telegram_id
        )
        last_contact_id = await self.calc_start_position(
            manager_index=manager_index,
            manager_count=len(managers_sorted),
        )

    return await self.get_batch(
        telegram_id=telegram_id,
        last_contact_id=last_contact_id,
    )
```

Update `BatchProvider` in `call_bot/providers/batch.py`: add `ManagerRoleReader` to `BatchService` constructor call.

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/call_bot/services/test_batch_service.py -xvs -k "test_load_batch"`
Expected: PASS

- [ ] **Step 6: Simplify on_understood — use load_batch**

In `call_bot/features/trainee/handlers/batch.py`, replace the batch loading logic in `on_understood` (lines 48-81) with:

```python
        # Remove "Понятно" keyboard from current message
        await callback.message.edit_reply_markup(reply_markup=None)

        last_id = await trainee_session.get_last_contact_id(telegram_id)
        try:
            contacts = await batch_service.load_batch(telegram_id, last_id)
        except BatchExhaustedError:
            kb = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text=BatchListTemplates.btn_refresh_batch(),
                            callback_data=TraineeAction(
                                action="refresh_batch",
                            ).pack(),
                        )
                    ]
                ]
            )
            new_msg = await callback.bot.send_message(
                telegram_id,
                BatchListTemplates.batch_no_free_contacts(),
                reply_markup=kb,
            )
            await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
            await trainee_session.track_msg_id(telegram_id, new_msg.message_id)
            await callback.answer()
            return
```

Remove `manager_reader: FromDishka[ManagerRoleReader]` from `on_understood` deps — no longer needed (moved to BatchService).

Add imports: `from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup`

- [ ] **Step 7: Add on_refresh_batch handler — thin, uses load_batch**

In `call_bot/features/trainee/handlers/batch.py`, add:

```python
    @router.callback_query(TraineeAction.filter(F.action == "refresh_batch"))
    @inject
    async def on_refresh_batch(
        callback: CallbackQuery,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
    ) -> None:
        """Retry loading contacts when none were available."""
        assert callback.bot is not None
        telegram_id = callback.from_user.id

        last_id = await trainee_session.get_last_contact_id(telegram_id)
        try:
            contacts = await batch_service.load_batch(telegram_id, last_id)
        except BatchExhaustedError:
            await callback.answer(
                BatchListTemplates.batch_empty(),
                show_alert=False,
            )
            return

        batch = [c.id for c in contacts]
        last_contact_id = contacts[-1].id
        await trainee_session.save_batch(telegram_id, batch, last_contact_id)

        msg_id = await trainee_session.get_msg_id(telegram_id)
        if msg_id is not None:
            states = await call_state.get_batch_states(telegram_id, batch)
            await render_batch_list(
                callback.bot, telegram_id, batch, states, msg_id, trainee_session,
            )
        await callback.answer()
```

Only 3 DI deps — clean.

- [ ] **Step 8: Add templates for empty batch**

In `call_bot/features/trainee/templates/batch_list.py`, add:

```python
@staticmethod
def batch_no_free_contacts() -> str:
    return _t(
        ru="📋 Контакты для обзвона\n\nСвободных контактов нет",
        uz="📋 Qo'ng'iroq uchun kontaktlar\n\nBo'sh kontaktlar yo'q",
    )

@staticmethod
def btn_refresh_batch() -> str:
    return _t(ru="🔄 Обновить", uz="🔄 Yangilash")
```

- [ ] **Step 9: Simplify send_onboarding — always step 1**

In `call_bot/features/trainee/handlers/onboarding.py`, replace `send_onboarding`:

```python
async def send_onboarding(
    message: Message,
    telegram_id: int,
    trainee_session: RedisTraineeSession,
) -> None:
    """Send first onboarding step. Always shows full 3-step flow."""
    msg = await message.answer(
        OnboardingTemplates.step_contacts(),
        reply_markup=_kb_next(),
        parse_mode="HTML",
    )
    await trainee_session.save_onboarding_step(telegram_id, 1)
    await trainee_session.save_msg_id(telegram_id, msg.message_id)
    await trainee_session.track_msg_id(telegram_id, msg.message_id)
    logger.info("onboarding_sent", telegram_id=telegram_id)
```

- [ ] **Step 10: Remove ready_prompt_returning template**

In `call_bot/features/trainee/templates/onboarding.py`, delete `ready_prompt_returning()` method.

- [ ] **Step 11: Write failing test — /start always shows step 1**

In `tests/call_bot/features/test_start.py`, add to `TestStartHandler`:

```python
async def test_returning_trainee_sees_full_onboarding(
    self,
    dp: Dispatcher,
    holder: MockHolder,
) -> None:
    """Even with last_contact_id set, /start shows step 1 (not 'Готовы продолжить?')."""
    holder.session.get_last_contact_id.return_value = 999

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/start")

        last = bot.get_last_bot_message()
        assert last is not None
        assert last.text is not None
        assert "Готовы продолжить" not in last.text
        bot.assert_last_bot_message_has_button("Далее")
```

Update existing `test_start_shows_onboarding` to check for "Далее" instead of "Понятно":

```python
async def test_start_shows_onboarding(
    self,
    dp: Dispatcher,
    holder: MockHolder,
) -> None:
    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/start")

        last = bot.get_last_bot_message()
        assert last is not None
        assert last.text is not None
        bot.assert_last_bot_message_has_button("Далее")
```

- [ ] **Step 12: Run full test suite**

Run: `pytest tests/call_bot/ -x -v`
Expected: all PASS

- [ ] **Step 13: Commit**

```bash
git add call_bot/services/batch_service.py call_bot/services/protocols.py call_bot/features/trainee/handlers/batch.py call_bot/features/trainee/handlers/onboarding.py call_bot/features/trainee/templates/onboarding.py call_bot/features/trainee/templates/batch_list.py call_bot/providers/batch.py tests/call_bot/features/test_start.py tests/call_bot/services/test_batch_service.py
git commit -m "feat: extract load_batch to BatchService, /start always full onboarding, empty batch refresh"
```

---

### Task 6: Reduce refresh cooldown from 15 to 5 seconds

**Files:**
- Modify: `call_bot/services/call_service.py:145`
- Test: `tests/call_bot/services/test_call_service.py`

- [ ] **Step 1: Write failing test**

In the existing `tests/call_bot/services/test_call_service.py`, find the test for `too_early` and add:

```python
async def test_refresh_allows_after_5_seconds(self, service, mock_deps):
    """Refresh should work after 5 seconds, not 15."""
    mock_deps.call_state.get_state.return_value = ContactState(
        started_at=time.time() - 6,  # 6 seconds ago
        phone="+79001234567",
    )
    mock_deps.call_history.get_call_history.return_value = []

    result = await service.refresh(123, 1)

    assert result.too_early is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/call_bot/services/test_call_service.py -xvs -k "test_refresh_allows_after_5"`
Expected: FAIL — current cooldown is 15 seconds, 6 seconds returns `too_early=True`

- [ ] **Step 3: Change cooldown from 15 to 5**

In `call_bot/services/call_service.py`, line 145, change:

```python
        if now - state.started_at < 15:
```

To:

```python
        if now - state.started_at < 5:
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/call_bot/services/test_call_service.py -xvs`
Expected: all PASS

- [ ] **Step 5: Commit**

```bash
git add call_bot/services/call_service.py tests/call_bot/services/test_call_service.py
git commit -m "fix: reduce refresh cooldown from 15 to 5 seconds"
```

---

### Task 7: Update spec docs and rules

**Files:**
- Modify: `docs/call/trainee/onboarding.md`
- Modify: `docs/call/trainee/batch-list.md`
- Modify: `docs/call/trainee/call.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/development-plan.md`

- [ ] **Step 1: Update onboarding.md**

Remove the "Returning trainee" section. `/start` always shows full 3-step onboarding. Remove `ready_prompt_returning` references.

- [ ] **Step 2: Update batch-list.md**

Add "No free contacts" state: shows "Свободных контактов нет" + 🔄 Обновить button.

- [ ] **Step 3: Update call.md**

Add section headers in the DONE+disposition state example. Update refresh cooldown: 5 seconds instead of 15.

- [ ] **Step 4: Update handlers.md**

Rule #17: remove "returning trainee" shortcut, /start always 3 steps.

- [ ] **Step 5: Update development-plan.md**

Mark Phase 71 as complete.

- [ ] **Step 6: Commit**

```bash
git add docs/call/trainee/onboarding.md docs/call/trainee/batch-list.md docs/call/trainee/call.md .claude/rules/handlers.md .claude/rules/development-plan.md
git commit -m "docs: update specs and rules for Phase 71"
```

---

## Self-Review Checklist

**Spec coverage:**
- [x] Section headers in card after disposition (Task 2)
- [x] Disposition text renaming (Task 3)
- [x] Share dedup (Task 1 — already done)
- [x] Remove second get_card_data (Task 1 — already done)
- [x] Notify popup → SKIPPED with rationale (Task 4)
- [x] /start always full onboarding (Task 5)
- [x] Empty batch + refresh button (Task 5, steps 7-9)
- [x] Refresh cooldown 15→5 (Task 6)
- [x] Update docs (Task 7)

**Placeholder scan:** No TBD, TODO, or vague instructions. All code shown in full.

**Type consistency:** `ContactCardTemplates.section_call_result()` and `section_your_choice()` used consistently. `BatchListTemplates.batch_no_free_contacts()` and `btn_refresh_batch()` match between template and handler.

**Task 4 (notify popup) rationale:** `callback.answer()` can only be called once per callback query. The disposition handler already calls `callback.answer()` at the end (line 106). The sheets background task runs after this. Using `callback.answer` from the background task would fail with "query is too old". Current approach (send_message + schedule_delete in 3s) is the best feasible option.
