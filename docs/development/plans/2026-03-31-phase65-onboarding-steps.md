# Phase 65: Onboarding — 3 Step-by-Step Messages

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the single onboarding message with 3 step-by-step messages (contacts → calling → disposition), each revealed by pressing "Далее →". Sообщения 1–2 stay in chat permanently; message 3 edits into batch list on "Понятно".

**Architecture:** New `handlers/onboarding.py` owns all onboarding logic: determines new/returning, sends messages, handles "Далее →" steps. `start.py` becomes thin — only reset + calls `send_onboarding()` from onboarding module. Templates get 3 new methods + `btn_next()`. Redis session tracks onboarding step (field `onboarding_step`). Returning trainees skip straight to "Понятно".

**Tech Stack:** Python 3.13, aiogram, Redis, structlog, Dishka DI

**Spec:** `docs/call/trainee/onboarding.md`

---

## File Map

### New files

| File | Responsibility |
|------|---------------|
| `call_bot/features/trainee/handlers/onboarding.py` | All onboarding logic: `send_onboarding()` (called from start) + `on_next_step()` callback |

### Modified files

| File | What changes |
|------|-------------|
| `call_bot/features/trainee/templates/onboarding.py` | `help_instruction()` → `step_contacts()` + `step_calling()` + `step_disposition()` + `btn_next()`. Remove `help_instruction()` and `ready_prompt()` |
| `call_bot/features/trainee/callbacks.py` | Add `action="next_step"` to docstring (no code change — TraineeAction already supports any `action: str`) |
| `call_bot/features/trainee/handlers/start.py` | Thin: reset only + call `send_onboarding()` from onboarding module. Remove all message sending |
| `call_bot/features/trainee/handlers/__init__.py` | Include onboarding_router before batch_router |
| `call_bot/repositories/redis_session.py` | Add `save_onboarding_step()` / `get_onboarding_step()` methods |
| `tests/call_bot/features/trainee/test_templates.py` | Update `TestOnboardingTemplates` for new methods |
| `tests/call_bot/features/trainee/test_start_handler.py` | Update for new onboarding flow |
| `tests/call_bot/scenarios/test_manager_flow.py` | Update "Понятно" → "Далее →" × 2 → "Понятно" |
| `tests/call_bot/repositories/test_redis_session.py` | Add tests for onboarding_step methods |

---

## Task 1: RedisTraineeSession — onboarding step tracking

**Files:**
- Modify: `call_bot/repositories/redis_session.py`
- Test: `tests/call_bot/repositories/test_redis_session.py`

- [ ] **Step 1: Write tests for onboarding step methods**

Add to `tests/call_bot/repositories/test_redis_session.py`:

```python
class TestOnboardingStep:
    async def test_save_and_get_step(self, session: RedisTraineeSession) -> None:
        await session.save_onboarding_step(123, 2)
        result = await session.get_onboarding_step(123)
        assert result == 2

    async def test_get_step_returns_none_when_not_set(
        self, session: RedisTraineeSession,
    ) -> None:
        result = await session.get_onboarding_step(999)
        assert result is None

    async def test_reset_keep_cursor_clears_step(
        self, session: RedisTraineeSession,
    ) -> None:
        await session.save_onboarding_step(123, 1)
        await session.reset_keep_cursor(123)
        result = await session.get_onboarding_step(123)
        assert result is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/repositories/test_redis_session.py::TestOnboardingStep -x -v`
Expected: FAIL — `save_onboarding_step` not defined

- [ ] **Step 3: Implement onboarding step methods**

In `call_bot/repositories/redis_session.py`, add two methods after `get_msg_id()`:

```python
@stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
async def save_onboarding_step(self, telegram_id: int, step: int) -> None:
    """Save current onboarding step (1, 2, or 3)."""
    key = self._key(telegram_id)
    async with self._redis.pipeline(transaction=False) as pipe:
        pipe.hset(key, "onboarding_step", str(step))
        pipe.expire(key, _TTL_SECONDS)
        await pipe.execute()

@stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
async def get_onboarding_step(self, telegram_id: int) -> int | None:
    """Get current onboarding step. None if not in onboarding."""
    raw: str | None = await self._redis.hget(self._key(telegram_id), "onboarding_step")  # type: ignore[misc]
    return int(raw) if raw is not None else None
```

Also update `reset_keep_cursor()` to clear `onboarding_step`:

```python
pipe.hdel(key, "batch", "msg_id", "onboarding_step")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/repositories/test_redis_session.py::TestOnboardingStep -x -v`
Expected: PASS

- [ ] **Step 5: Commit**

```
feat(phase65): RedisTraineeSession +onboarding_step methods
```

---

## Task 2: OnboardingTemplates — 3 step methods + btn_next

**Files:**
- Modify: `call_bot/features/trainee/templates/onboarding.py`
- Test: `tests/call_bot/features/trainee/test_templates.py`

- [ ] **Step 1: Write tests for new template methods**

Replace `TestOnboardingTemplates` in `test_templates.py`:

```python
class TestOnboardingTemplates:
    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_step_contacts(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = OnboardingTemplates.step_contacts()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert "🔵" in result
        assert "🟢" in result
        assert "🔴" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_step_calling(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = OnboardingTemplates.step_calling()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert "📞" in result
        assert "🔄" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_step_disposition(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = OnboardingTemplates.step_disposition()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert "🟢" in result
        assert "🔔" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_btn_next(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = OnboardingTemplates.btn_next()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert "→" in result

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_btn_understood(self, lang: str) -> None:
        token = _lang_var.set(lang)
        try:
            result = OnboardingTemplates.btn_understood()
        finally:
            _lang_var.reset(token)
        assert isinstance(result, str)
        assert len(result) > 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/features/trainee/test_templates.py::TestOnboardingTemplates -x -v`
Expected: FAIL — `step_contacts` not defined

- [ ] **Step 3: Rewrite onboarding.py**

Replace the entire `call_bot/features/trainee/templates/onboarding.py`:

```python
"""Onboarding templates — 3 step-by-step instruction messages."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class OnboardingTemplates:
    """Texts for onboarding step-by-step messages."""

    @staticmethod
    def step_contacts() -> str:
        """Message 1: Contact list overview."""
        return _t(
            ru=(
                "━━ 📋 Список контактов ━━\n\n"
                "Вам будет выдано 10 контактов для обзвона\n\n"
                "Нажмите на номер — откроется карточка\n"
                "Цвет кнопки показывает статус:\n"
                "   🔵 — ещё не звонили\n"
                "   🟢 — дозвонились\n"
                "   🔴 — не дозвонились\n\n"
                "Когда все обработаны — нажмите «🔄 Новый список»"
            ),
            uz=(
                "━━ 📋 Kontaktlar ro'yxati ━━\n\n"
                "Sizga qo'ng'iroq qilish uchun 10 ta kontakt beriladi\n\n"
                "Raqamni bosing — kontakt kartasi ochiladi\n"
                "Tugma rangi holatni ko'rsatadi:\n"
                "   🔵 — hali qo'ng'iroq qilinmagan\n"
                "   🟢 — javob berdi\n"
                "   🔴 — javob bermadi\n\n"
                "Hammasi tugagach — «🔄 Yangi ro'yxat» bosing"
            ),
        )

    @staticmethod
    def step_calling() -> str:
        """Message 2: How to make a call."""
        return _t(
            ru=(
                "━━ 📞 Как звонить ━━\n\n"
                "Откройте карточку контакта и нажмите "
                "«📞 Позвонить»\n\n"
                "У вас в наушниках пойдут гудки — это значит\n"
                "звонок идёт. На экране появится надпись\n"
                "«📞 Звонок идёт... Ожидайте ответа»\n\n"
                "Когда звонок завершится, на карточке появится\n"
                "результат:\n"
                "   ✅ — вы поговорили с человеком\n"
                "   📵 — трубку не взяли\n"
                "   ☎️ — линия была занята\n"
                "   📴 — телефон выключен\n\n"
                "Если прошло 30 секунд, а результат не появился —\n"
                "нажмите 🔄 Обновить\n\n"
                "Чтобы вернуться к списку контактов —\n"
                "нажмите «◀️ К списку»"
            ),
            uz=(
                "━━ 📞 Qanday qo'ng'iroq qilish ━━\n\n"
                "Kontakt kartasini oching va "
                "«📞 Qo'ng'iroq qilish» bosing\n\n"
                "Quloqlikda signal eshitiladi — bu\n"
                "qo'ng'iroq ketayotganini bildiradi.\n"
                "Ekranda «📞 Qo'ng'iroq ketmoqda...» yozuvi chiqadi\n\n"
                "Qo'ng'iroq tugagach, kartada natija chiqadi:\n"
                "   ✅ — suhbat bo'ldi\n"
                "   📵 — javob bermadi\n"
                "   ☎️ — band\n"
                "   📴 — telefon o'chirilgan\n\n"
                "30 soniya o'tsa-yu natija chiqmasa —\n"
                "🔄 Yangilash bosing\n\n"
                "Ro'yxatga qaytish uchun —\n"
                "«◀️ Ro'yxatga» bosing"
            ),
        )

    @staticmethod
    def step_disposition() -> str:
        """Message 3: Disposition — what did you hear."""
        return _t(
            ru=(
                "━━ 🎧 После звонка ━━\n\n"
                "Выберите что произошло:\n\n"
                "Если поговорили:\n"
                "🟢 Хочет в программу · 💬 Интересно, думает · "
                "👎 Не интересно\n"
                "👨 Мужчина · 🔁 Не поговорили · 🔇 Не слышно\n\n"
                "Если не дозвонились — что слышали в наушниках:\n"
                "🔔 Гудки · ☎️ Занято · 📴 Выключен\n"
                "⏳ Недоступен · 🔒 Заблокирован · "
                "🚫 Не существует\n\n"
                "⚠️ Мы тестируем систему! Внимательно слушайте\n"
                "что говорит автоответчик и выбирайте точный "
                "статус.\n\n"
                "Если подходящего статуса нет в списке —\n"
                "запишите себе что слышали, потом покажете\n"
                "разработчику."
            ),
            uz=(
                "━━ 🎧 Qo'ng'iroqdan keyin ━━\n\n"
                "Nima bo'lganini tanlang:\n\n"
                "Gaplashgan bo'lsangiz:\n"
                "🟢 Dasturga xohlaydi · 💬 Qiziqarli, "
                "o'ylayapti · 👎 Qiziq emas\n"
                "👨 Erkak · 🔁 Gaplashmadik · 🔇 Eshitilmaydi\n\n"
                "Javob bermagan bo'lsa — quloqlikda nima "
                "eshitdingiz:\n"
                "🔔 Signal · ☎️ Band · 📴 O'chirilgan\n"
                "⏳ Mavjud emas · 🔒 Bloklangan · "
                "🚫 Raqam mavjud emas\n\n"
                "⚠️ Biz tizimni sinab ko'rmoqdamiz! Avtojavobgar\n"
                "nima deyotganini diqqat bilan eshiting va to'g'ri\n"
                "status tanlang.\n\n"
                "Ro'yxatda mos status bo'lmasa —\n"
                "nima eshitganingizni yozib qo'ying, keyin\n"
                "dasturchiга ko'rsatasiz."
            ),
        )

    @staticmethod
    def ready_prompt_returning() -> str:
        """Short prompt for returning trainee (skip onboarding)."""
        return _t(
            ru="Готовы продолжить?",
            uz="Davom etishga tayyormisiz?",
        )

    @staticmethod
    def btn_next() -> str:
        return _t(ru="Далее →", uz="Keyingi →")

    @staticmethod
    def btn_understood() -> str:
        return _t(ru="\u2705 Понятно", uz="\u2705 Tushunarli")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/features/trainee/test_templates.py::TestOnboardingTemplates -x -v`
Expected: PASS

- [ ] **Step 5: Commit**

```
feat(phase65): OnboardingTemplates — 3 step messages + btn_next (RU/UZ)
```

---

## Task 3: Start handler — thin reset + call send_onboarding()

**Files:**
- Modify: `call_bot/features/trainee/handlers/start.py`

- [ ] **Step 1: Rewrite cmd_start**

Replace `call_bot/features/trainee/handlers/start.py`:

```python
"""Handler: /start — resets session and delegates to onboarding."""

import structlog
from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.features.trainee.handlers.onboarding import send_onboarding
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import BatchFetcher

logger = structlog.get_logger(__name__)


def create_start_router() -> Router:
    """Create /start handler router."""
    router = Router(name="trainee_start")

    @router.message(CommandStart())
    @inject
    async def cmd_start(
        message: Message,
        session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
    ) -> None:
        assert message.from_user is not None
        telegram_id = message.from_user.id

        # Reconcile: mark called contacts from Redis, release rest
        await batch_service.reconcile_and_release(telegram_id)

        # Partial reset — keep last_contact_id for batch resume
        await session.reset_keep_cursor(telegram_id)
        await call_state.reset(telegram_id)

        # Delegate to onboarding (determines new/returning)
        await send_onboarding(message, telegram_id, session)

    return router
```

Key changes: removed all message sending, keyboard building, template imports. Only reset + `send_onboarding()`.

- [ ] **Step 2: Commit**

```
feat(phase65): start handler — thin reset + delegate to send_onboarding()
```

---

## Task 4: Onboarding handler — on_next_step callback (new file)

**Files:**
- Create: `call_bot/features/trainee/handlers/onboarding.py`
- Modify: `call_bot/features/trainee/handlers/__init__.py`
- Modify: `call_bot/features/trainee/callbacks.py`

- [ ] **Step 1: Create onboarding.py handler**

Create `call_bot/features/trainee/handlers/onboarding.py`:

```python
"""Onboarding handlers — step-by-step instruction messages."""

import structlog
from aiogram import F, Router
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.templates import OnboardingTemplates
from call_bot.repositories.redis_session import RedisTraineeSession

logger = structlog.get_logger(__name__)


def _kb_next() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text=OnboardingTemplates.btn_next(),
            callback_data=TraineeAction(action="next_step").pack(),
        ),
    ]])


def _kb_understood() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text=OnboardingTemplates.btn_understood(),
            callback_data=TraineeAction(action="understood").pack(),
        ),
    ]])


async def send_onboarding(
    message: Message,
    telegram_id: int,
    session: RedisTraineeSession,
) -> None:
    """Determine new/returning trainee and send first onboarding message.

    Called from start.py after reset.
    """
    last_id = await session.get_last_contact_id(telegram_id)

    if last_id is None:
        # New trainee — step 1 with "Далее →"
        msg = await message.answer(
            OnboardingTemplates.step_contacts(),
            reply_markup=_kb_next(),
        )
        await session.save_onboarding_step(telegram_id, 1)
    else:
        # Returning trainee — skip to "Понятно"
        msg = await message.answer(
            OnboardingTemplates.ready_prompt_returning(),
            reply_markup=_kb_understood(),
        )

    await session.save_msg_id(telegram_id, msg.message_id)
    logger.info("onboarding_sent", telegram_id=telegram_id, new=last_id is None)


def create_onboarding_router() -> Router:
    """Create onboarding step handler router."""
    router = Router(name="trainee_onboarding")

    @router.callback_query(TraineeAction.filter(F.action == "next_step"))
    @inject
    async def on_next_step(
        callback: CallbackQuery,
        session: FromDishka[RedisTraineeSession],
    ) -> None:
        """Advance onboarding: step 1 → msg_2, step 2 → msg_3."""
        assert callback.bot is not None
        telegram_id = callback.from_user.id
        step = await session.get_onboarding_step(telegram_id)

        if step == 1:
            # Send message 2 (stays in chat permanently)
            await callback.message.answer(
                OnboardingTemplates.step_calling(),
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[
                        InlineKeyboardButton(
                            text=OnboardingTemplates.btn_next(),
                            callback_data=TraineeAction(
                                action="next_step",
                            ).pack(),
                        ),
                    ]],
                ),
            )
            await session.save_onboarding_step(telegram_id, 2)
        elif step == 2:
            # Send message 3 (will be edited into batch list)
            msg = await callback.message.answer(
                OnboardingTemplates.step_disposition(),
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[
                        InlineKeyboardButton(
                            text=OnboardingTemplates.btn_understood(),
                            callback_data=TraineeAction(
                                action="understood",
                            ).pack(),
                        ),
                    ]],
                ),
            )
            await session.save_msg_id(telegram_id, msg.message_id)
            await session.save_onboarding_step(telegram_id, 3)

        await callback.answer()
        logger.info(
            "onboarding_next_step",
            telegram_id=telegram_id,
            from_step=step,
        )

    return router
```

- [ ] **Step 2: Register in handlers/__init__.py**

In `call_bot/features/trainee/handlers/__init__.py`, add import and include **after** start_router, **before** batch_router:

```python
from call_bot.features.trainee.handlers.onboarding import create_onboarding_router

# In register_all():
router.include_router(create_start_router())

onboarding_router = create_onboarding_router()
router.include_router(onboarding_router)

# ... then batch_router, card_router, disposition_router
```

- [ ] **Step 3: Update callbacks.py docstring**

In `call_bot/features/trainee/callbacks.py`, update docstring:

```python
"""All trainee card/batch inline button actions.

Actions: understood, next_step, contact, call, refresh, back, new_batch, disposition
"""
```

- [ ] **Step 4: Commit**

```
feat(phase65): onboarding handler — on_next_step sends msg_2/msg_3 on "Далее →"
```

---

## Task 5: Fix tests — scenario + template + start handler

**Files:**
- Modify: `tests/call_bot/features/trainee/test_start_handler.py`
- Modify: `tests/call_bot/scenarios/test_manager_flow.py`

- [ ] **Step 1: Update scenario tests**

In `test_manager_flow.py`, every test that clicks "Понятно" needs to first click "Далее →" twice (for new trainees). Find all `await bot.click_button_by_text("Понятно")` and replace with the 3-step flow:

```python
# Old: await bot.click_button_by_text("Понятно")
# New (for new trainee):
await bot.click_button_by_text("Далее")
await bot.click_button_by_text("Далее")
await bot.click_button_by_text("Понятно")
```

Also update `test_start_shows_onboarding`:

```python
async def test_start_shows_onboarding(self, dp, holder) -> None:
    """/start -> step 1 with 'Далее →' button."""
    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/start")
        last = bot.get_last_bot_message()
        assert last is not None
        assert last.text is not None
        assert "🔵" in last.text  # contacts step
        bot.assert_last_bot_message_has_button("Далее")
```

- [ ] **Step 2: Run all tests**

Run: `pytest tests/ -x -q`
Expected: PASS

- [ ] **Step 3: Commit**

```
test(phase65): update scenario tests for 3-step onboarding flow
```

---

## Task 6: Fix hardcoded Russian popup in disposition handler

**Files:**
- Modify: `call_bot/features/trainee/handlers/disposition.py`
- Modify: `call_bot/features/trainee/templates/disposition.py`

The popup "Нет email, обратитесь к менеджеру" is hardcoded in Russian. Trainee with Uzbek language sees Russian. Must use `_t()`.

- [ ] **Step 1: Add template method**

In `call_bot/features/trainee/templates/disposition.py`, add to `DispositionTemplates`:

```python
@staticmethod
def no_email_alert() -> str:
    return _t(
        ru="Нет email, обратитесь к менеджеру",
        uz="Email yo'q, menejerga murojaat qiling",
    )
```

- [ ] **Step 2: Update handler**

In `call_bot/features/trainee/handlers/disposition.py`, replace hardcoded string:

```python
# Old:
await callback.answer(
    "Нет email, обратитесь к менеджеру",
    show_alert=True,
)

# New:
await callback.answer(
    DispositionTemplates.no_email_alert(),
    show_alert=True,
)
```

- [ ] **Step 3: Commit**

```
fix(phase65): disposition no_email popup — hardcoded RU → _t(ru, uz)
```

---

## Task 7: Post-implementation — /lint /test /commit /progress

- [ ] **Step 1: Ruff lint**

Run: `ruff check call_bot/features/trainee/ call_bot/repositories/redis_session.py tests/call_bot/features/trainee/ tests/call_bot/scenarios/test_manager_flow.py --fix`

- [ ] **Step 2: Full test suite**

Run: `pytest tests/ -x -q`
Expected: 1392+ passed

- [ ] **Step 3: Final commit if needed**

- [ ] **Step 4: Update PROGRESS.md**

- [ ] **Step 5: Update rules** — `handlers.md` rule #16 (two messages → three messages on /start)

---

## Design Decisions

### 1. send_message, not edit
Each step sends a new `send_message`. Messages 1–2 stay permanently. Message 3 gets edited into batch list. The girl can scroll up and re-read any rule.

### 2. No FSM states
Onboarding step tracked via Redis field `onboarding_step` (int: 1, 2, 3), not aiogram FSM. Simpler, no StatesGroup overhead, cleared on `reset_keep_cursor`.

### 3. Returning trainee skips onboarding
`last_contact_id` in Redis means she already worked. One message "Готовы продолжить?" + [✅ Понятно] → batch list. No re-reading rules every time.

### 4. msg_id update on step 2→3
On step 2 (pressing second "Далее →"), `save_msg_id` updates to message 3 — this is the message that edits into batch list. Messages 1–2 msg_ids are not tracked (not needed).

### 5. btn_next text is "Далее →"
`click_button_by_text("Далее")` in tests — MockTelegramBot matches by substring, so "Далее" matches "Далее →".
