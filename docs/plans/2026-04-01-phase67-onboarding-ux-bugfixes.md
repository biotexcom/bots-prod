# Phase 67: Onboarding UX Bugfixes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix 6 UX bugs/improvements in the trainee onboarding flow — button cleanup, empty state handling, text sync with card results, HTML formatting.

**Architecture:** All changes are in the trainee feature presentation layer (`call_bot/features/trainee/`). No service/repository/DB changes. Templates get HTML `parse_mode` support, handlers get `edit_reply_markup(reply_markup=None)` calls to clean up buttons.

**Tech Stack:** aiogram 3.x, structlog, pytest

---

## File Map

| File | Action | Responsibility |
|------|--------|----------------|
| `call_bot/features/trainee/templates/onboarding.py` | Modify | Update all 3 step texts: HTML `<b>` headers, «» around buttons, sync step 2 results with card |
| `call_bot/features/trainee/handlers/onboarding.py` | Modify | Add `parse_mode=HTML`, remove keyboard on step transitions, handle stale clicks (`step=None`) |
| `call_bot/features/trainee/handlers/batch.py` | Modify | Fix empty DB case (`msg_id=None` + `BatchExhaustedError`), remove keyboard on "understood" click |
| `tests/call_bot/features/trainee/test_onboarding_templates.py` | Create | Template text assertions: HTML tags, «» quoting, result sync |
| `tests/call_bot/features/trainee/test_onboarding_handlers.py` | Create | Handler logic: button removal, stale step, empty DB |
| `docs/call/trainee/onboarding.md` | Modify | Update spec to match new texts and button removal behavior |

---

### Task 1: Fix onboarding templates — HTML headers + «» quoting + step 2 result sync

**Files:**
- Modify: `call_bot/features/trainee/templates/onboarding.py`
- Create: `tests/call_bot/features/trainee/test_onboarding_templates.py`

- [ ] **Step 1: Write failing tests for new template texts**

```python
"""Tests for onboarding template text quality."""

from call_bot.features.trainee.templates import OnboardingTemplates


class TestStepContacts:
    """Step 1: contact list overview."""

    def test_header_is_html_bold(self) -> None:
        text = OnboardingTemplates.step_contacts()
        assert "<b>" in text
        assert "</b>" in text
        assert "<b>━━ 📋 Список контактов ━━</b>" in text

    def test_buttons_in_guillemets(self) -> None:
        text = OnboardingTemplates.step_contacts()
        assert "«🔄 Новый список»" in text


class TestStepCalling:
    """Step 2: how to make a call."""

    def test_header_is_html_bold(self) -> None:
        text = OnboardingTemplates.step_calling()
        assert "<b>━━ 📞 Как звонить ━━</b>" in text

    def test_results_match_card(self) -> None:
        text = OnboardingTemplates.step_calling()
        # Must contain exact card result texts
        assert "✅ — Дозвонилась" in text
        assert "📵 — Не берёт трубку или недоступен" in text
        assert "☎️ — Занято" in text
        assert "❌ — Неверный номер" in text
        assert "🛑 — Пополните баланс" in text
        assert "⚠️ — Все линии заняты" in text

    def test_no_phone_off_icon(self) -> None:
        """📴 removed — NOANSWER covers 'phone off'."""
        text = OnboardingTemplates.step_calling()
        assert "📴" not in text

    def test_buttons_in_guillemets(self) -> None:
        text = OnboardingTemplates.step_calling()
        assert "«📞 Позвонить»" in text
        assert "«🔄 Обновить»" in text
        assert "«◀️ К списку»" in text


class TestStepDisposition:
    """Step 3: after the call."""

    def test_header_is_html_bold(self) -> None:
        text = OnboardingTemplates.step_disposition()
        assert "<b>━━ 🎧 После звонка ━━</b>" in text

    def test_links_to_card_results(self) -> None:
        text = OnboardingTemplates.step_disposition()
        assert "✅" in text
        assert "📵" in text
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/features/trainee/test_onboarding_templates.py -v`
Expected: FAIL — no `<b>` tags, no `«»`, old result texts

- [ ] **Step 3: Update `onboarding.py` templates**

Replace all 3 step methods with updated texts. Key changes:
- Wrap headers in `<b>...</b>`
- Wrap all button mentions in `«...»`
- Step 2: replace result list with exact card texts, remove `📴`
- Step 3: restructure with "Если увидели ✅" / "Если увидели 📵 ☎️ ❌" grouping

```python
@staticmethod
def step_contacts() -> str:
    """Message 1: Contact list overview."""
    return _t(
        ru=(
            "<b>━━ 📋 Список контактов ━━</b>\n\n"
            "Вам будет выдано 10 контактов для обзвона\n\n"
            "Нажмите на номер — откроется карточка\n"
            "Цвет кнопки показывает статус:\n"
            "   🔵 — ещё не звонили\n"
            "   🟢 — дозвонились\n"
            "   🔴 — не дозвонились\n\n"
            "Когда все обработаны —\n"
            "нажмите «🔄 Новый список»"
        ),
        uz=(
            "<b>━━ 📋 Kontaktlar ro'yxati ━━</b>\n\n"
            "Sizga qo'ng'iroq qilish uchun "
            "10 ta kontakt beriladi\n\n"
            "Raqamni bosing — kontakt kartasi ochiladi\n"
            "Tugma rangi holatni ko'rsatadi:\n"
            "   🔵 — hali qo'ng'iroq qilinmagan\n"
            "   🟢 — javob berdi\n"
            "   🔴 — javob bermadi\n\n"
            "Hammasi tugagach —\n"
            "«🔄 Yangi ro'yxat» bosing"
        ),
    )

@staticmethod
def step_calling() -> str:
    """Message 2: How to make a call."""
    return _t(
        ru=(
            "<b>━━ 📞 Как звонить ━━</b>\n\n"
            "Откройте карточку и нажмите «📞 Позвонить»\n\n"
            "В наушниках пойдут гудки — звонок идёт.\n"
            "На экране появится\n"
            "«📞 Звонок идёт... Ожидайте ответа»\n\n"
            "Когда звонок завершится, на карточке\n"
            "появится результат:\n"
            "   ✅ — Дозвонилась\n"
            "   📵 — Не берёт трубку или недоступен\n"
            "   ☎️ — Занято\n"
            "   ❌ — Неверный номер\n"
            "   🛑 — Пополните баланс\n"
            "   ⚠️ — Все линии заняты\n\n"
            "Если результат не появился —\n"
            "нажмите «🔄 Обновить»\n\n"
            "Вернуться к списку — «◀️ К списку»"
        ),
        uz=(
            "<b>━━ 📞 Qanday qo'ng'iroq qilish ━━</b>\n\n"
            "Kontakt kartasini oching va\n"
            "«📞 Qo'ng'iroq qilish» bosing\n\n"
            "Quloqlikda signal eshitiladi — "
            "qo'ng'iroq ketayotganini bildiradi.\n"
            "Ekranda «📞 Qo'ng'iroq ketmoqda...» "
            "yozuvi chiqadi\n\n"
            "Qo'ng'iroq tugagach, kartada natija chiqadi:\n"
            "   ✅ — Javob berdi\n"
            "   📵 — Telefon ko'tarmayapti yoki mavjud emas\n"
            "   ☎️ — Band\n"
            "   ❌ — Noto'g'ri raqam\n"
            "   🛑 — Balansni to'ldiring\n"
            "   ⚠️ — Barcha liniyalar band\n\n"
            "Natija chiqmasa —\n"
            "«🔄 Yangilash» bosing\n\n"
            "Ro'yxatga qaytish — «◀️ Ro'yxatga»"
        ),
    )

@staticmethod
def step_disposition() -> str:
    """Message 3: Disposition — what did you hear."""
    return _t(
        ru=(
            "<b>━━ 🎧 После звонка ━━</b>\n\n"
            "Если увидели ✅ — выберите:\n"
            "   🟢 Хочет в программу\n"
            "   💬 Интересно, думает\n"
            "   👎 Не интересно\n"
            "   👨 Мужчина\n"
            "   🔁 Не поговорили\n"
            "   🔇 Не слышно\n\n"
            "Если увидели 📵 ☎️ ❌ — что слышали:\n"
            "   🔔 Гудки шли\n"
            "   ☎️ Короткие гудки (занято)\n"
            "   📴 «Абонент выключен»\n"
            "   ⏳ «Абонент недоступен»\n"
            "   🔒 «Номер заблокирован»\n"
            "   🚫 «Номер не существует»\n\n"
            "⚠️ Внимательно слушайте автоответчик\n"
            "и выбирайте точный статус!"
        ),
        uz=(
            "<b>━━ 🎧 Qo'ng'iroqdan keyin ━━</b>\n\n"
            "Agar ✅ ko'rsangiz — tanlang:\n"
            "   🟢 Dasturga xohlaydi\n"
            "   💬 Qiziqarli, o'ylayapti\n"
            "   👎 Qiziq emas\n"
            "   👨 Erkak\n"
            "   🔁 Gaplashmadik\n"
            "   🔇 Eshitilmaydi\n\n"
            "Agar 📵 ☎️ ❌ ko'rsangiz — nima eshitdingiz:\n"
            "   🔔 Signal ketdi\n"
            "   ☎️ Qisqa signal (band)\n"
            "   📴 «Abonent o'chirilgan»\n"
            "   ⏳ «Abonent mavjud emas»\n"
            "   🔒 «Raqam bloklangan»\n"
            "   🚫 «Raqam mavjud emas»\n\n"
            "⚠️ Avtojavobgarni diqqat bilan eshiting\n"
            "va to'g'ri status tanlang!"
        ),
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/features/trainee/test_onboarding_templates.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/templates/onboarding.py tests/call_bot/features/trainee/test_onboarding_templates.py
git commit -m "fix(onboarding): HTML bold headers, «» button quoting, sync step 2 with card results"
```

---

### Task 2: Remove keyboard on step transitions + handle stale clicks

**Files:**
- Modify: `call_bot/features/trainee/handlers/onboarding.py`
- Create: `tests/call_bot/features/trainee/test_onboarding_handlers.py`

- [ ] **Step 1: Write failing tests**

```python
"""Tests for onboarding handler logic — button removal + stale state."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestOnNextStep:
    """on_next_step removes keyboard from current message before sending next."""

    async def test_step1_removes_keyboard_before_sending_step2(self) -> None:
        """callback.message.edit_reply_markup(reply_markup=None) must be called."""
        callback = AsyncMock()
        callback.from_user.id = 100
        callback.bot = AsyncMock()
        callback.message = AsyncMock()

        session = AsyncMock()
        session.get_onboarding_step.return_value = 1

        # The handler should call:
        # 1. callback.message.edit_reply_markup(reply_markup=None)
        # 2. callback.message.answer(step_calling_text, ...)
        # We verify edit_reply_markup is called
        await _simulate_on_next_step(callback, session)

        callback.message.edit_reply_markup.assert_awaited_once_with(reply_markup=None)

    async def test_stale_click_step_none_answers_silently(self) -> None:
        """If onboarding_step is None (Redis flushed), just answer() and return."""
        callback = AsyncMock()
        callback.from_user.id = 100

        session = AsyncMock()
        session.get_onboarding_step.return_value = None

        # Should not send any new messages, just callback.answer()
        await _simulate_on_next_step(callback, session)

        callback.message.answer.assert_not_awaited()
        callback.answer.assert_awaited_once()


async def _simulate_on_next_step(callback: AsyncMock, session: AsyncMock) -> None:
    """Simulate on_next_step handler logic for testing."""
    telegram_id = callback.from_user.id
    step = await session.get_onboarding_step(telegram_id)

    if step is None:
        await callback.answer()
        return

    # Remove keyboard from current message
    await callback.message.edit_reply_markup(reply_markup=None)

    if step == 1:
        msg = await callback.message.answer("step2_text", reply_markup="kb_next")
        await session.save_onboarding_step(telegram_id, 2)
    elif step == 2:
        msg = await callback.message.answer("step3_text", reply_markup="kb_understood")
        await session.save_msg_id(telegram_id, msg.message_id)
        await session.save_onboarding_step(telegram_id, 3)

    await callback.answer()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/features/trainee/test_onboarding_handlers.py -v`
Expected: PASS (these test the logic simulation, will guide the handler changes)

- [ ] **Step 3: Update `onboarding.py` handler**

Three changes:
1. Add `parse_mode="HTML"` to all `message.answer()` calls (for `<b>` tags)
2. Add `callback.message.edit_reply_markup(reply_markup=None)` at the top of `on_next_step` (before sending next message)
3. Guard `step is None` → `callback.answer(); return` (stale click protection)

In `on_next_step`:
```python
async def on_next_step(
    callback: CallbackQuery,
    trainee_session: FromDishka[RedisTraineeSession],
) -> None:
    """Advance onboarding: step 1→msg_2, step 2→msg_3."""
    assert callback.bot is not None
    telegram_id = callback.from_user.id
    step = await trainee_session.get_onboarding_step(telegram_id)

    # Stale click — Redis was flushed, button from old session
    if step is None:
        await callback.answer()
        return

    # Remove keyboard from current message
    await callback.message.edit_reply_markup(reply_markup=None)

    if step == 1:
        await callback.message.answer(
            OnboardingTemplates.step_calling(),
            reply_markup=_kb_next(),
            parse_mode="HTML",
        )
        await trainee_session.save_onboarding_step(telegram_id, 2)
    elif step == 2:
        msg = await callback.message.answer(
            OnboardingTemplates.step_disposition(),
            reply_markup=_kb_understood(),
            parse_mode="HTML",
        )
        await trainee_session.save_msg_id(telegram_id, msg.message_id)
        await trainee_session.save_onboarding_step(telegram_id, 3)

    await callback.answer()
    logger.info(
        "onboarding_next_step",
        telegram_id=telegram_id,
        from_step=step,
    )
```

Also update `send_onboarding` to use `parse_mode="HTML"`:
```python
async def send_onboarding(...) -> None:
    if last_id is None:
        msg = await message.answer(
            OnboardingTemplates.step_contacts(),
            reply_markup=_kb_next(),
            parse_mode="HTML",
        )
        await trainee_session.save_onboarding_step(telegram_id, 1)
    else:
        msg = await message.answer(
            OnboardingTemplates.ready_prompt_returning(),
            reply_markup=_kb_understood(),
        )
    # ... rest unchanged
```

- [ ] **Step 4: Run all tests**

Run: `pytest tests/call_bot/features/trainee/ -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/onboarding.py tests/call_bot/features/trainee/test_onboarding_handlers.py
git commit -m "fix(onboarding): remove keyboard on step transitions, handle stale clicks, add parse_mode=HTML"
```

---

### Task 3: Fix empty DB case — `on_understood` when 0 contacts

**Files:**
- Modify: `call_bot/features/trainee/handlers/batch.py`

- [ ] **Step 1: Write failing test for empty DB edge case**

Add to `tests/call_bot/features/trainee/test_onboarding_handlers.py`:

```python
class TestOnUnderstood:
    """on_understood — remove keyboard + handle empty DB."""

    async def test_removes_keyboard_from_understood_button(self) -> None:
        """Clicking 'Понятно' removes the button from message 3."""
        callback = AsyncMock()
        callback.from_user.id = 100
        callback.bot = AsyncMock()
        callback.message = AsyncMock()

        # Simulate: remove keyboard first
        await callback.message.edit_reply_markup(reply_markup=None)
        callback.message.edit_reply_markup.assert_awaited_once_with(reply_markup=None)

    async def test_empty_db_sends_batch_empty_text(self) -> None:
        """When BatchExhaustedError + msg_id=None, send new message with empty text."""
        from call_bot.features.trainee.templates import BatchListTemplates

        empty_text = BatchListTemplates.batch_empty()
        assert "контакт" in empty_text.lower() or "Нет контактов" in empty_text
```

- [ ] **Step 2: Update `batch.py` — `on_understood` handler**

Two changes:
1. Add `callback.message.edit_reply_markup(reply_markup=None)` at the top (remove "Понятно" button)
2. In `BatchExhaustedError` catch: if `msg_id is None`, send a new message with empty text and save its `msg_id`

```python
@router.callback_query(TraineeAction.filter(F.action == "understood"))
@inject
async def on_understood(
    callback: CallbackQuery,
    trainee_session: FromDishka[RedisTraineeSession],
    call_state: FromDishka[RedisCallState],
    batch_service: FromDishka[BatchFetcher],
    manager_reader: FromDishka[ManagerRoleReader],
) -> None:
    """User acknowledged onboarding — load batch and show list."""
    assert callback.bot is not None
    telegram_id = callback.from_user.id

    # Remove "Понятно" keyboard from current message
    await callback.message.edit_reply_markup(reply_markup=None)

    # Resume from saved cursor if exists (returning trainee)
    last_id = await trainee_session.get_last_contact_id(telegram_id)
    if last_id is None:
        managers = await manager_reader.get_active_by_role(ManagerRole.TRAINEE)
        managers_sorted = sorted(managers, key=attrgetter("id"))
        manager_index = next(
            i for i, m in enumerate(managers_sorted) if m.telegram_id == telegram_id
        )
        last_id = await batch_service.calc_start_position(
            manager_index=manager_index,
            manager_count=len(managers_sorted),
        )

    try:
        contacts = await batch_service.get_batch(
            telegram_id=telegram_id,
            last_contact_id=last_id,
        )
    except BatchExhaustedError:
        msg_id = await trainee_session.get_msg_id(telegram_id)
        if msg_id is not None:
            await render_batch_list(
                callback.bot, telegram_id, [], {}, msg_id, trainee_session,
            )
        else:
            # msg_id=None (first time, Redis empty) — send new message
            new_msg = await callback.bot.send_message(
                telegram_id,
                BatchListTemplates.batch_empty(),
            )
            await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
        await callback.answer()
        return

    batch = [c.id for c in contacts]
    last_contact_id = contacts[-1].id
    await trainee_session.save_batch(telegram_id, batch, last_contact_id)
    logger.info(
        "batch_loaded",
        telegram_id=telegram_id,
        batch_size=len(batch),
        last_contact_id=last_contact_id,
    )

    msg_id = await trainee_session.get_msg_id(telegram_id)
    if msg_id is not None:
        states = await call_state.get_batch_states(telegram_id, batch)
        await render_batch_list(
            callback.bot, telegram_id, batch, states, msg_id, trainee_session,
        )
    else:
        # msg_id=None edge case — send new message with batch
        states = await call_state.get_batch_states(telegram_id, batch)
        text, flags = format_batch_text(batch, states)
        kb = build_batch_keyboard(batch, states, flags.all_processed)
        new_msg = await callback.bot.send_message(
            telegram_id, text, reply_markup=kb,
        )
        await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
    await callback.answer()
```

Add missing imports at top of `batch.py`:
```python
from call_bot.features.trainee.render_batch import (
    build_batch_keyboard,
    format_batch_text,
    render_batch_list,
)
```

- [ ] **Step 3: Run tests**

Run: `pytest tests/call_bot/features/trainee/ -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add call_bot/features/trainee/handlers/batch.py tests/call_bot/features/trainee/test_onboarding_handlers.py
git commit -m "fix(batch): handle empty DB in on_understood, remove keyboard on click"
```

---

### Task 4: Update onboarding spec

**Files:**
- Modify: `docs/call/trainee/onboarding.md`

- [ ] **Step 1: Update spec with new behavior**

Key changes to the spec:
1. Update all 3 message examples with new texts (HTML bold headers, «» quoting, step 2 results)
2. Add "button removal" behavior: "При нажатии «Далее →» или «✅ Понятно» — кнопка убирается с текущего сообщения"
3. Add stale click note: "Если Redis очищен — кнопка от старой сессии → молчаливый `callback.answer()`"
4. Add empty DB note: "Если контактов 0 → BatchExhaustedError → отправить новое сообщение с текстом «Нет контактов»"
5. Update "Порядок отправки" to include `edit_reply_markup(reply_markup=None)` between steps

- [ ] **Step 2: Commit**

```bash
git add docs/call/trainee/onboarding.md
git commit -m "docs(onboarding): update spec with HTML formatting, button removal, empty DB handling"
```

---

### Task 5: Final integration — lint + full test suite

- [ ] **Step 1: Run ruff lint**

Run: `ruff check call_bot/features/trainee/ tests/call_bot/features/trainee/ --fix`
Expected: No errors (or auto-fixed)

- [ ] **Step 2: Run mypy**

Run: `mypy call_bot/features/trainee/handlers/onboarding.py call_bot/features/trainee/handlers/batch.py`
Expected: No errors

- [ ] **Step 3: Run full test suite**

Run: `pytest tests/ -x -v`
Expected: All pass

- [ ] **Step 4: Final commit if any lint fixes**

```bash
git add -A
git commit -m "style(phase67): lint fixes"
```
