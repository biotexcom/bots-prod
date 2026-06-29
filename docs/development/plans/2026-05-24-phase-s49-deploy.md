# S49-deploy Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deploy Q&A assistant to production — install Claude CLI in Docker image, wire auth volume, apply 5 UX fixes (§8–§12), fix structlog levels, update tests, sync business specs.

**Architecture:** Dockerfile adds Node.js + Claude CLI on top of existing python:3.13-slim. compose.yaml gets a named volume for Claude auth + memory bump. UX fixes are isolated handler/service/template changes with no schema migration.

**Tech Stack:** Docker, docker-compose, Node.js 22, Claude CLI, asyncio (fire-and-forget), aiogram (colored buttons, pin_chat_message), structlog, pytest

---

## Read before executing

### Skills READ:
- `docker-patterns` — phase modifies Dockerfile and compose.yaml
- `async-python-patterns` — §9 adds fire-and-forget tasks with strong-reference sets
- `telegram-features` — §10 changes button styles, §12 uses `pin_chat_message`
- `python-testing-strategies` — §13 fixes and adds tests
- `structured-logging` — §5-§6 change log levels
- `python-idioms` — all Python code must follow 3.13 patterns

### Skills SKIPPED:
- `postgres-patterns` — no migrations or DB queries in this phase
- `python-design-patterns` — no new abstractions; changes are to existing interfaces
- `python-layered-architecture` — all changes stay within existing layers
- `fastapi-patterns` — no API route changes
- `docker-networking-images` — no network topology changes
- `redis-patterns` — no Redis changes
- `error-handling-patterns` — fire-and-forget error handling is straightforward (log + discard)
- `python-performance` — no performance-sensitive paths added
- `test-quality` — covered by post-work audits

---

## File Map

| File | Change type | Task |
|---|---|---|
| `deployment/Dockerfile` | Modify | 1 |
| `deployment/compose.yaml` | Modify | 2 |
| `.github/workflows/deploy.yml` | Modify | 3 |
| `qa/features/qa_assistant/handlers/handler.py` | Modify | 4 |
| `qa/services/qa_process_manager.py` | Modify | 4, 5 |
| `qa/services/qa_tab_service.py` | Modify | 5 |
| `call_bot/features/trainee/handlers/tab_switch_callback.py` | Modify | 5 |
| `potential/features/potential_pipeline/handlers/track_b/program_choice.py` | Modify | 6 |
| `potential/features/potential_pipeline/handlers/track_b/dispatcher.py` | Modify | 6 |
| `potential/features/potential_pipeline/handlers/track_b/submenu_handler.py` | Modify | 6, 7 |
| `potential/features/potential_pipeline/templates/analysis_templates.py` | Modify | 6 |
| `potential/features/potential_pipeline/render/sub_track_b_menu.py` | Modify | 7 |
| `libs/templates/main_keyboard.py` | Modify | 8 |
| `call_bot/services/main_message_service.py` | Modify | 8, 9 |
| `tests/qa/features/qa_assistant/test_templates.py` | Modify | 10 |
| `tests/qa/features/qa_assistant/test_waiting_phrases.py` | Create | 10 |
| `tests/call_bot/features/trainee/handlers/test_tab_switch_callback.py` | Modify | 11 |
| `tests/qa/services/test_qa_process_manager.py` | Modify | 11 |
| `docs/potential/track-b.md` | Modify | 12 |
| `docs/potential/main-card.md` | Modify | 12 |

---

### Task 1: Dockerfile — install Node.js + Claude CLI + git

**Files:**
- Modify: `deployment/Dockerfile`

- [ ] **Step 1: Add `git` to existing apt-get line**

In `deployment/Dockerfile`, the runtime stage apt-get line (line 46–48):
```dockerfile
RUN <<EOF
apt-get update
apt-get install -y --no-install-recommends libjpeg62-turbo libwebp7 procps locales git
sed -i 's/^# *\(ru_RU.UTF-8 UTF-8\)/\1/' /etc/locale.gen
sed -i 's/^# *\(uz_UZ.UTF-8 UTF-8\)/\1/' /etc/locale.gen
locale-gen
rm -rf /var/lib/apt/lists/*
EOF
```

Only change: add `git` at the end of the `apt-get install` package list.

- [ ] **Step 2: Add Node.js + Claude CLI install block**

After the `locale-gen` EOF block and BEFORE `RUN groupadd`, add:
```dockerfile
# Node.js 22 + Claude CLI (required by qa-assistant)
RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - && \
    apt-get install -y --no-install-recommends nodejs && \
    npm install -g @anthropic-ai/claude-code && \
    rm -rf /var/lib/apt/lists/*
```

- [ ] **Step 3: Add setup script execution after USER app**

After the existing `RUN python -V && python -Ic "import call_bot"` line (line 66), add:
```dockerfile
RUN bash scripts/setup_qa_assistant.sh
```

- [ ] **Step 4: Build image locally to verify**

Run: `docker build -f deployment/Dockerfile -t call-bot-test .`
Expected: Builds successfully. Node.js and claude are available.

- [ ] **Step 5: Commit**

```bash
git add deployment/Dockerfile
git commit -m "feat(s49-deploy): add Node.js + Claude CLI + git to Docker image"
```

---

### Task 2: compose.yaml — claude-auth volume + memory bump

**Files:**
- Modify: `deployment/compose.yaml`

- [ ] **Step 1: Add volume mount to api service**

In the `api` service `volumes:` section (line 131), add the claude-auth mount:
```yaml
    volumes:
      - ./service_account.json:/app/service_account.json:ro
      - claude-auth:/app/.claude
```

- [ ] **Step 2: Raise memory limit**

Change the api `deploy.resources.limits.memory` from `512M` to `768M` (line 150):
```yaml
    deploy:
      resources:
        limits:
          memory: 768M
        reservations:
          memory: 128M
```

- [ ] **Step 3: Add named volume declaration**

In the top-level `volumes:` block (line 254), add `claude-auth:` as the first entry:
```yaml
volumes:
  claude-auth:
  caddy_data:
  caddy_config:
  pgdata:
  redis-data:
```

- [ ] **Step 4: Validate compose**

Run: `docker compose -f deployment/compose.yaml config --quiet`
Expected: No errors.

- [ ] **Step 5: Commit**

```bash
git add deployment/compose.yaml
git commit -m "feat(s49-deploy): add claude-auth volume + raise API memory to 768M"
```

---

### Task 3: deploy.yml — add QA_PROJECT_PATH env var

**Files:**
- Modify: `.github/workflows/deploy.yml`

- [ ] **Step 1: Add env var to .env generation**

In the `cat > .env << 'ENVEOF'` block (around line 114), add after `CALL__WEBAPP_URL`:
```
QA_PROJECT_PATH=/app/qa-assistant
```

- [ ] **Step 2: Commit**

```bash
git add .github/workflows/deploy.yml
git commit -m "feat(s49-deploy): add QA_PROJECT_PATH to deploy .env generation"
```

---

### Task 4: Structlog — full Q&A logging + demote raw lines

**Files:**
- Modify: `qa/features/qa_assistant/handlers/handler.py`
- Modify: `qa/services/qa_process_manager.py`

- [ ] **Step 1: Enhance `qa_answer_sent` log event in handler.py**

In `qa/features/qa_assistant/handlers/handler.py` line 159, change:
```python
logger.info("qa_answer_sent", tid=telegram_id, length=len(final_text))
```
To:
```python
logger.info("qa_answer_sent", tid=telegram_id, question=question, answer=final_text)
```

The `question` variable is already available via `on_question_logic()`'s `question` parameter.

- [ ] **Step 2: Demote `qa_raw_line` to debug in qa_process_manager.py**

In `qa/services/qa_process_manager.py` line 150, change:
```python
logger.info("qa_raw_line", tid=telegram_id, line=line[:300])
```
To:
```python
logger.debug("qa_raw_line", tid=telegram_id, line=line[:300])
```

- [ ] **Step 3: Run tests**

Run: `pytest tests/qa/ -v`
Expected: All pass (no tests assert on log level of `qa_raw_line`).

- [ ] **Step 4: Commit**

```bash
git add qa/features/qa_assistant/handlers/handler.py qa/services/qa_process_manager.py
git commit -m "feat(s49-deploy): log full Q&A question+answer, demote raw lines to debug"
```

---

### Task 5: Fire-and-forget tab switch from Q&A

**Files:**
- Modify: `qa/services/qa_process_manager.py`
- Modify: `qa/services/qa_tab_service.py`
- Modify: `call_bot/features/trainee/handlers/tab_switch_callback.py`

- [ ] **Step 1: Add `stop_background()` to `ClaudeProcessManager`**

In `qa/services/qa_process_manager.py`, add a class attribute and method to `ClaudeProcessManager`:

After line 78 (`def __init__`), add class-level set before `__init__`:
```python
class ClaudeProcessManager:
    __slots__ = ("_cwd", "_pending_stops", "_processes")

    def __init__(self, cwd: str) -> None:
        self._cwd = cwd
        self._processes: dict[int, asyncio.subprocess.Process] = {}
        self._pending_stops: set[asyncio.Task[None]] = set()
```

After `stop_all()` method, add:
```python
    def stop_background(self, telegram_id: int) -> None:
        task = asyncio.create_task(
            self.stop(telegram_id),
            name=f"qa-stop-{telegram_id}",
        )
        self._pending_stops.add(task)
        task.add_done_callback(self._pending_stops.discard)
```

- [ ] **Step 2: Change `qa_tab_service.py` to use `stop_background()`**

In `qa/services/qa_tab_service.py`, replace:
```python
    async def cleanup(self, telegram_id: int) -> list[int]:
        await self._process_manager.stop(telegram_id)
        msg_ids = await self._qa_session.get_msg_ids(telegram_id)
        await self._qa_session.clear(telegram_id)
        return msg_ids
```
With:
```python
    async def cleanup(self, telegram_id: int) -> list[int]:
        self._process_manager.stop_background(telegram_id)
        msg_ids = await self._qa_session.get_msg_ids(telegram_id)
        await self._qa_session.clear(telegram_id)
        return msg_ids
```

- [ ] **Step 3: Fire-and-forget delete in tab_switch_callback.py**

In `call_bot/features/trainee/handlers/tab_switch_callback.py`, add at module level after the `logger` line:
```python
_pending_qa_deletes: set[asyncio.Task[None]] = set()


async def _delete_qa_messages(bot: Bot, telegram_id: int, msg_ids: list[int]) -> None:
    for i in range(0, len(msg_ids), 100):
        batch = msg_ids[i : i + 100]
        try:
            await bot.delete_messages(chat_id=telegram_id, message_ids=batch)
        except (TelegramBadRequest, TelegramNotFound):
            logger.debug("qa_cleanup_delete_failed", tid=telegram_id, batch_size=len(batch))


def _fire_and_forget_qa_delete(bot: Bot, telegram_id: int, msg_ids: list[int]) -> None:
    task = asyncio.create_task(
        _delete_qa_messages(bot, telegram_id, msg_ids),
        name=f"qa-delete-{telegram_id}",
    )
    _pending_qa_deletes.add(task)
    task.add_done_callback(_pending_qa_deletes.discard)
```

Add `import asyncio` to the imports.

Then in `handle_tab_switch()`, replace:
```python
    if result.leaving_qa:
        await state.clear()
        if result.cleanup_msg_ids:
            for i in range(0, len(result.cleanup_msg_ids), 100):
                batch = result.cleanup_msg_ids[i : i + 100]
                try:
                    await bot.delete_messages(chat_id=telegram_id, message_ids=batch)
                except (TelegramBadRequest, TelegramNotFound):
                    logger.debug("qa_cleanup_delete_failed", tid=telegram_id, batch_size=len(batch))
```
With:
```python
    if result.leaving_qa:
        await state.clear()
        if result.cleanup_msg_ids:
            _fire_and_forget_qa_delete(bot, telegram_id, result.cleanup_msg_ids)
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/call_bot/features/trainee/handlers/test_tab_switch_callback.py tests/qa/services/ -v`
Expected: `test_leaving_qa_clears_fsm_and_deletes_msgs` will FAIL — it asserts `bot.delete_messages.assert_awaited_once_with(...)` but now delete is fire-and-forget.

- [ ] **Step 5: Fix the test to match fire-and-forget behavior**

In `tests/call_bot/features/trainee/handlers/test_tab_switch_callback.py`, update `test_leaving_qa_clears_fsm_and_deletes_msgs`:
```python
async def test_leaving_qa_clears_fsm_and_deletes_msgs() -> None:
    coord = AsyncMock(spec=TabRenderCoordinator)
    coord.switch_tab.return_value = SwitchResult(
        already_active=False, popup_text=None,
        leaving_qa=True, cleanup_msg_ids=[10, 20, 30],
    )
    state = _make_state()
    await state.set_state(QASg.waiting_question)
    bot = AsyncMock()

    await handle_tab_switch(
        telegram_id=42,
        callback_data=TabSwitch(to="obzvon"),
        callback_answer=_make_callback_answer(),
        coordinator=coord,
        state=state,
        bot=bot,
    )

    current = await state.get_state()
    assert current is None
    # delete is now fire-and-forget — drain the task
    import asyncio
    await asyncio.sleep(0)
    bot.delete_messages.assert_awaited_once_with(chat_id=42, message_ids=[10, 20, 30])
```

- [ ] **Step 6: Run tests again**

Run: `pytest tests/call_bot/features/trainee/handlers/test_tab_switch_callback.py tests/qa/services/ -v`
Expected: All pass.

- [ ] **Step 7: Commit**

```bash
git add qa/services/qa_process_manager.py qa/services/qa_tab_service.py call_bot/features/trainee/handlers/tab_switch_callback.py tests/call_bot/features/trainee/handlers/test_tab_switch_callback.py
git commit -m "perf(s49-deploy): fire-and-forget QA process stop + message delete on tab switch"
```

---

### Task 6: Red donor button + popup for age > 31 (§8)

**Files:**
- Modify: `potential/features/potential_pipeline/templates/analysis_templates.py`
- Modify: `potential/features/potential_pipeline/handlers/track_b/program_choice.py`
- Modify: `potential/features/potential_pipeline/handlers/track_b/dispatcher.py`
- Modify: `potential/features/potential_pipeline/handlers/track_b/submenu_handler.py`

- [ ] **Step 1: Add `popup_donor_age_limit()` template**

In `potential/features/potential_pipeline/templates/analysis_templates.py`, add to `ProgramChoiceTemplates` class (after `btn_back` method, before the class ends at line 724):
```python
    @staticmethod
    def popup_donor_age_limit() -> str:
        return _t(
            ru="⚠️ Девушка старше 31, не может быть донором",
            uz="⚠️ Qiz 31 yoshdan katta, donor bo'la olmaydi",
        )
```

- [ ] **Step 2: Add `_DONOR_AGE_MAX_INCLUSIVE` constant + modify `_build_keyboard` in program_choice.py**

In `potential/features/potential_pipeline/handlers/track_b/program_choice.py`:

Add constant after imports (before `ProgramChoiceSG`):
```python
_DONOR_AGE_MAX_INCLUSIVE: int = 31
```

Modify `_build_keyboard` signature and body:
```python
def _build_keyboard(program_type: str | None = None, *, donor_blocked: bool = False) -> InlineKeyboardMarkup:
    donor_style: ButtonStyle = "danger" if donor_blocked else "primary"
    row1 = [
        styled_button(
            ProgramChoiceTemplates.btn_surrogate(),
            ProgramChoice(action=ProgramChoiceAction.SURROGATE).pack(),
            style="primary",
        ),
        styled_button(
            ProgramChoiceTemplates.btn_surrogate_donor(),
            ProgramChoice(action=ProgramChoiceAction.SURROGATE_DONOR).pack(),
            style=donor_style,
        ),
    ]
```

Add `ButtonStyle` to the import from `libs.telegram.colored_button`:
```python
from libs.telegram.colored_button import ButtonStyle, styled_button
```

- [ ] **Step 3: Add `contact_age` param to `enter_program_choice()`**

Modify signature:
```python
async def enter_program_choice(
    callback: CallbackQuery,
    state: FSMContext,
    contact_id: int,
    *,
    card_fetcher: CardFetcher,
    program_type: str | None = None,
    contact_age: int | None = None,
    edit_message: Callable[..., Awaitable[None]] = _edit_message_default,
    settings: FromDishka[Settings],
) -> None:
```

Add inside the function, before the `await edit_message(...)` call:
```python
    donor_blocked = contact_age is not None and contact_age > _DONOR_AGE_MAX_INCLUSIVE
```

Change `_build_keyboard` call:
```python
    await edit_message(
        callback.bot,
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        text=text,
        reply_markup=_build_keyboard(program_type, donor_blocked=donor_blocked),
    )
```

- [ ] **Step 4: Add age popup block in `handle_program_choice_pick()`**

In `handle_program_choice_pick()`, add `callback_answer: CallbackAnswer` parameter and age check BEFORE `program_type = _ACTION_TO_PROGRAM[...]`:
```python
async def handle_program_choice_pick(
    callback: CallbackQuery,
    callback_data: ProgramChoice,
    state: FSMContext,
    *,
    card_fetcher: CardFetcher,
    callback_answer: CallbackAnswer,
    enter_analyses_picker: Callable[..., Awaitable[None]] = _default_enter_picker,
) -> None:
    assert callback.from_user is not None
    telegram_id = callback.from_user.id
    data = await state.get_data()
    contact_id = data.get("contact_id")
    if contact_id is None:
        logger.warning(
            "program_choice_pick_no_contact_id",
            telegram_id=telegram_id,
        )
        return
    if callback_data.action == ProgramChoiceAction.SURROGATE_DONOR:
        card = await card_fetcher.fetch_card(
            contact_id=int(contact_id),
            telegram_id=telegram_id,
        )
        if card.contact.age is not None and card.contact.age > _DONOR_AGE_MAX_INCLUSIVE:
            callback_answer.text = ProgramChoiceTemplates.popup_donor_age_limit()
            return
    program_type = _ACTION_TO_PROGRAM[callback_data.action]
```

Add imports:
```python
from aiogram.utils.callback_answer import CallbackAnswer
```

Update the router handler `on_pick` to pass `callback_answer`:
```python
    @parent.callback_query(
        ProgramChoice.filter(
            F.action.in_(
                {ProgramChoiceAction.SURROGATE, ProgramChoiceAction.SURROGATE_DONOR}
            ),
        ),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_pick(
        callback: CallbackQuery,
        callback_data: ProgramChoice,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        await handle_program_choice_pick(
            callback,
            callback_data,
            state,
            card_fetcher=card_fetcher,
            callback_answer=callback_answer,
        )
```

Add `from aiogram import Bot, F, Router, flags` (add `flags` to existing import).

- [ ] **Step 5: Modify dispatcher.py — remove age guard, pass `contact_age`**

In `potential/features/potential_pipeline/handlers/track_b/dispatcher.py`:

Remove the `_DONOR_AGE_MAX_INCLUSIVE` constant (line 54).

Change the condition (line 124):
```python
        # Before:
        if contact.age is not None and contact.age <= _DONOR_AGE_MAX_INCLUSIVE:

        # After:
        if contact.age is not None:
```

Add `contact_age=contact.age` to the `enter_program_choice()` call:
```python
            await enter_program_choice(
                callback,
                state,
                contact_id,
                card_fetcher=card_fetcher,
                program_type=contact.program_type,
                contact_age=contact.age,
                settings=settings,
            )
```

- [ ] **Step 6: Modify submenu_handler.py — remove age guard, pass `contact_age`**

In `potential/features/potential_pipeline/handlers/track_b/submenu_handler.py`:

Remove `_DONOR_AGE_MAX_INCLUSIVE` constant (line 47).

Change the condition (line 152):
```python
        # Before:
        if contact.age is not None and contact.age <= _DONOR_AGE_MAX_INCLUSIVE:

        # After:
        if contact.age is not None:
```

Add `contact_age=contact.age` to the `enter_program_choice()` call:
```python
                await enter_program_choice(
                    cb,
                    state,
                    contact_id,
                    card_fetcher=card_fetcher,
                    program_type=contact.program_type,
                    contact_age=contact.age,
                    settings=settings,
                )
```

- [ ] **Step 7: Run tests**

Run: `pytest tests/potential/ -v -k "program_choice or dispatcher or submenu"` 
Expected: Pass (or fix any tests that pass `enter_program_choice` without `contact_age` — it's keyword-only with default `None` so existing calls still work).

- [ ] **Step 8: Commit**

```bash
git add potential/features/potential_pipeline/templates/analysis_templates.py potential/features/potential_pipeline/handlers/track_b/program_choice.py potential/features/potential_pipeline/handlers/track_b/dispatcher.py potential/features/potential_pipeline/handlers/track_b/submenu_handler.py
git commit -m "feat(s49-deploy): red donor button + popup block for age > 31"
```

---

### Task 7: Red Doctor 2nd button + popup for age > 31 (§11)

**Files:**
- Modify: `potential/features/potential_pipeline/render/sub_track_b_menu.py`
- Modify: `potential/features/potential_pipeline/handlers/track_b/submenu_handler.py`

- [ ] **Step 1: Add `_doctor_2nd_btn_style()` in sub_track_b_menu.py**

In `potential/features/potential_pipeline/render/sub_track_b_menu.py`, add after the existing `_stage_btn_style` function:
```python
def _doctor_2nd_btn_style(kind: TrackBStageKind, contact_age: int | None) -> ButtonStyle:
    if contact_age is not None and contact_age > 31:
        return "danger"
    return _stage_btn_style(kind)
```

Change the `doctor_2nd_btn` construction (line 93-96):
```python
    doctor_2nd_btn = styled_button(
        TrackBMenuTemplates.btn_doctor_2nd(),
        AnalysesMenuSub(action=AnalysesMenuAction.DOCTOR_2ND).pack(),
        style=_doctor_2nd_btn_style(card.doctor_2nd.kind, card.contact.age),
    )
```

- [ ] **Step 2: Add age popup in `on_doctor_2nd_stage` handler**

In `potential/features/potential_pipeline/handlers/track_b/submenu_handler.py`, modify `on_doctor_2nd_stage` (line 364):

Add `callback_answer: CallbackAnswer` parameter and `@flags.callback_answer(pre=False)` decorator:
```python
    @router.callback_query(
        AnalysesMenuSub.filter(F.action == AnalysesMenuAction.DOCTOR_2ND),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_doctor_2nd_stage(
        cb: CallbackQuery,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        session: FromDishka[RedisPotentialSession],
    ) -> None:
```

After `if card is None: return` (line 387-388), insert:
```python
        if card.contact.age is not None and card.contact.age > 31:
            callback_answer.text = ProgramChoiceTemplates.popup_donor_age_limit()
            return
```

Add import at the top of the handler dispatch section (it's a local import pattern — add where `ProgramChoiceTemplates` is accessible):
```python
        from potential.features.potential_pipeline.templates.analysis_templates import (
            ProgramChoiceTemplates,
        )
```

Ensure `CallbackAnswer` is imported:
```python
from aiogram.utils.callback_answer import CallbackAnswer
```

And `flags` is imported:
```python
from aiogram import F, Router, flags
```

- [ ] **Step 3: Run tests**

Run: `pytest tests/potential/ -v -k "doctor_2nd or sub_track_b"` 
Expected: Pass.

- [ ] **Step 4: Commit**

```bash
git add potential/features/potential_pipeline/render/sub_track_b_menu.py potential/features/potential_pipeline/handlers/track_b/submenu_handler.py
git commit -m "feat(s49-deploy): red Doctor 2nd button + popup block for age > 31"
```

---

### Task 8: Icon-only tab buttons + legend in anchor (§10)

**Files:**
- Modify: `libs/templates/main_keyboard.py`
- Modify: `call_bot/services/main_message_service.py`

- [ ] **Step 1: Change button labels to icons only**

In `libs/templates/main_keyboard.py`, replace lines 27-33:
```python
_OBZVON_RU: Final[str] = "📞"
_OBZVON_UZ: Final[str] = "📞"
_POTENTIAL_RU: Final[str] = "💎"
_POTENTIAL_UZ: Final[str] = "💎"

_QA_RU: Final[str] = "❓"
_QA_UZ: Final[str] = "❓"
```

- [ ] **Step 2: Replace `_ANCHOR_TEXT` constant with `_anchor_text()` function**

In `call_bot/services/main_message_service.py`:

Replace:
```python
# Hamburger marker — Telegram requires non-empty text on sendMessage.
_ANCHOR_TEXT: Final[str] = "☰"
```
With:
```python
from libs.i18n import _t
```
(add to imports section)

And replace the constant with a function (after the imports, before `_NOT_MODIFIED`):
```python
def _anchor_text() -> str:
    return _t(
        ru="☰\n📞 Обзвон\n💎 Потенциальные анкеты\n❓ Помощник",
        uz="☰\n📞 Qo'ng'iroqlar\n💎 Potensial anketalar\n❓ Yordamchi",
    )
```

- [ ] **Step 3: Update `install_main` to use the function**

In `install_main()` (line 69), change:
```python
        anchor = await self._bot.send_message(
            chat_id=telegram_id,
            text=_anchor_text(),
            reply_markup=_tab_markup(active_tab),
        )
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/call_bot/services/test_tab_render_coordinator.py tests/libs/ -v -k "tab or main_keyboard or main_message"`
Expected: Pass.

- [ ] **Step 5: Commit**

```bash
git add libs/templates/main_keyboard.py call_bot/services/main_message_service.py
git commit -m "feat(s49-deploy): icon-only tab buttons + bilingual legend in anchor body"
```

---

### Task 9: Pin anchor message (§12)

**Files:**
- Modify: `call_bot/services/main_message_service.py`

- [ ] **Step 1: Add pin_chat_message after anchor send**

In `call_bot/services/main_message_service.py`, inside `install_main()`, after the `anchor = await self._bot.send_message(...)` call and BEFORE `await self._session.save_anchor_msg_id(...)`:
```python
        try:
            await self._bot.pin_chat_message(
                chat_id=telegram_id,
                message_id=anchor.message_id,
                disable_notification=True,
            )
        except (TelegramBadRequest, TelegramNotFound):
            logger.debug("anchor_pin_failed", telegram_id=telegram_id)
```

The try/except is defensive: if the bot doesn't have pin permissions in a specific chat, it shouldn't crash the flow.

- [ ] **Step 2: Run tests**

Run: `pytest tests/call_bot/services/ -v -k "main_message or tab_render"`
Expected: Pass (mock bot doesn't enforce pin calls).

- [ ] **Step 3: Commit**

```bash
git add call_bot/services/main_message_service.py
git commit -m "feat(s49-deploy): pin anchor message for permanent tab button visibility"
```

---

### Task 10: Fix broken test + add missing test (§13 part 1)

**Files:**
- Modify: `tests/qa/features/qa_assistant/test_templates.py`
- Create: `tests/qa/features/qa_assistant/test_waiting_phrases.py`

- [ ] **Step 1: Fix `test_enter_prompt_ru` assertions**

In `tests/qa/features/qa_assistant/test_templates.py`, update:
```python
def test_enter_prompt_ru() -> None:
    text = QATemplates.enter_prompt()
    assert "Помощник" in text
    assert "Потенциальные анкеты" in text
    assert "Напишите вопрос" in text
```

- [ ] **Step 2: Fix `test_enter_prompt_uz` assertions**

```python
def test_enter_prompt_uz() -> None:
    token = _lang_var.set("uz")
    try:
        text = QATemplates.enter_prompt()
        assert "Yordamchi" in text
        assert "Potensial anketalar" in text
        assert "Savolingizni yozing" in text
    finally:
        _lang_var.reset(token)
```

- [ ] **Step 3: Create `test_waiting_phrases.py`**

Create `tests/qa/features/qa_assistant/test_waiting_phrases.py`:
```python
from __future__ import annotations

from libs.i18n import _lang_var
from qa.features.qa_assistant.waiting_phrases import _PHRASES, get_random_phrase


def test_get_random_phrase_returns_nonempty_string() -> None:
    phrase = get_random_phrase()
    assert isinstance(phrase, str)
    assert len(phrase) > 0


def test_all_phrases_are_nonempty() -> None:
    for ru, uz in _PHRASES:
        assert ru.strip(), f"Empty RU phrase: {ru!r}"
        assert uz.strip(), f"Empty UZ phrase: {uz!r}"


def test_bilingual_uz_phrase() -> None:
    token = _lang_var.set("uz")
    try:
        phrase = get_random_phrase()
        assert isinstance(phrase, str)
        assert len(phrase) > 0
        ru_phrases = {ru for ru, _ in _PHRASES}
        uz_phrases = {uz for _, uz in _PHRASES}
        assert phrase in uz_phrases or phrase in ru_phrases
    finally:
        _lang_var.reset(token)
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/qa/features/qa_assistant/ -v`
Expected: All pass.

- [ ] **Step 5: Commit**

```bash
git add tests/qa/features/qa_assistant/test_templates.py tests/qa/features/qa_assistant/test_waiting_phrases.py
git commit -m "test(s49-deploy): fix enter_prompt assertions + add waiting_phrases tests"
```

---

### Task 11: Verify QA branch coverage in existing tests (§13 part 2)

**Files:**
- Modify: `tests/call_bot/features/trainee/handlers/test_tab_switch_callback.py` (if needed)
- Modify: `tests/qa/services/test_qa_process_manager.py` (if needed)

- [ ] **Step 1: Verify tab_switch_callback.py covers all QA branches**

Check existing tests (already read above). The file already has:
- `test_entering_qa_sets_fsm_state` — covers `entering_qa` branch ✓
- `test_leaving_qa_clears_fsm_and_deletes_msgs` — covers `leaving_qa` with messages ✓
- `test_leaving_qa_no_msgs_skips_delete` — covers empty `cleanup_msg_ids` ✓

All three branches are covered. No additions needed.

- [ ] **Step 2: Verify tab_render_coordinator.py covers QA branches**

Check existing tests (already read above). The file already has:
- `test_switch_to_qa_enters_and_renders` — `_qa.enter()` called ✓
- `test_switch_from_qa_cleans_up` — `_qa.cleanup()` called ✓
- `test_switch_to_qa_file_not_found` — `_qa is None` equivalent (FileNotFoundError) ✓

All three branches are covered. No additions needed.

- [ ] **Step 3: Add `stop_background` test to process manager**

In `tests/qa/services/test_qa_process_manager.py`, add a test for the new method:
```python
async def test_stop_background_creates_task(process_manager: ClaudeProcessManager) -> None:
    import asyncio

    process_manager._processes[42] = AsyncMock(
        terminate=MagicMock(),
        wait=AsyncMock(),
        returncode=None,
    )
    process_manager.stop_background(42)
    assert len(process_manager._pending_stops) == 1
    await asyncio.sleep(0)
    assert len(process_manager._pending_stops) == 0
```

Check the test file's fixture structure first and adapt accordingly.

- [ ] **Step 4: Run all tests**

Run: `pytest tests/call_bot/ tests/qa/ tests/libs/ -v`
Expected: All pass.

- [ ] **Step 5: Commit (only if new tests were added)**

```bash
git add tests/qa/services/test_qa_process_manager.py
git commit -m "test(s49-deploy): add stop_background coverage for QA process manager"
```

---

### Task 12: Spec sync — update business documentation

**Files:**
- Modify: `docs/potential/track-b.md`
- Modify: `docs/potential/main-card.md`

- [ ] **Step 1: Read current `docs/potential/track-b.md`**

Read the file to understand existing structure and where to add new sections.

- [ ] **Step 2: Add §8 and §11 documentation to track-b.md**

Add sections describing:
- Red donor button behavior (program choice screen) — when age > 31, donor button is red, popup blocks selection
- Red Doctor 2nd button — same principle, meaningless for non-donors

Write in the style of existing spec sections: describe what the manager sees in Telegram, bilingual popup text, no code.

- [ ] **Step 3: Read current `docs/potential/main-card.md`**

Read the file to understand existing structure.

- [ ] **Step 4: Add §10 documentation to main-card.md**

Add section describing:
- Tab buttons now show only icons: 📞 💎 ❓
- Full names in the anchor message body above buttons
- Pin: anchor message is pinned for permanent visibility

Write in existing spec style.

- [ ] **Step 5: Commit**

```bash
git add docs/potential/track-b.md docs/potential/main-card.md
git commit -m "docs(s49-deploy): update business specs — red buttons, icon tabs, pinned anchor"
```

---

## Execution checklist

After all 12 tasks:
1. Full test suite: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/`
2. All should pass green.
3. Handoff to post-work session.
