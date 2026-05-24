# S49-deploy — Docker + Claude CLI for Q&A Assistant

## Problem
Phase S49 code ready on master but can't work in production — Claude CLI not installed in Docker image, no auth, no qa-assistant directory inside container.

## What needs to happen

### 1. Dockerfile — install Node.js + Claude CLI

In runtime stage, add `git` to existing apt-get (required by `setup_qa_assistant.sh` for `git init` — not present in `python:3.13-slim-bookworm`):
```dockerfile
apt-get install -y --no-install-recommends libjpeg62-turbo libwebp7 procps locales git
```

Then install Node.js + Claude CLI (still as root, before `USER app`):
```dockerfile
RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - && \
    apt-get install -y --no-install-recommends nodejs && \
    npm install -g @anthropic-ai/claude-code && \
    rm -rf /var/lib/apt/lists/*
```

After `COPY --link --from=build ...` and `USER app`, run setup script:
```dockerfile
RUN bash scripts/setup_qa_assistant.sh
```

Note: `read_only: true` in compose means runtime filesystem is read-only. But qa-assistant/ is baked into the image at build time — no problem. Claude CLI will need `/tmp` for runtime (already has `tmpfs: /tmp`).

### 2. compose.yaml — mount ~/.claude volume + env var

```yaml
services:
  api:
    volumes:
      - ./service_account.json:/app/service_account.json:ro
      - claude-auth:/app/.claude    # HOME=/app (not /home/app), Claude CLI writes auth to ~/.claude
    environment:
      CALL__QA_PROJECT_PATH: /app/qa-assistant  # через .env
```

Add named volume:
```yaml
volumes:
  claude-auth:    # <-- ADD THIS
  caddy_data:
  caddy_config:
  pgdata:
  redis-data:
```

Named volume persists across deploys (container recreations). Not bind-mount from host — cleaner.

Raise API memory limit (Claude CLI = Node.js, ~100-200 MB per process):
```yaml
services:
  api:
    deploy:
      resources:
        limits:
          memory: 768M    # was 512M — Claude CLI Node.js processes need headroom
```

### 3. deploy.yml — add env var to .env generation

In the `cat > .env` block, add:
```
QA_PROJECT_PATH=/app/qa-assistant
```

No new GitHub Secrets needed — auth is via volume, not env vars.

### 4. Server — one-time setup (manual, after first deploy)

```bash
ssh bots-prod
cd /opt/bots-prod

# Enter running container
docker exec -it bots-prod-api-1 claude login

# Claude opens a URL — copy it, open in browser, authorize
# Token saved in /app/.claude inside the named volume
# Persists across redeploys
```

If token expires (~30 days), repeat `docker exec ... claude login`.

### 5. Structlog — add Q&A question/answer logging

In `qa/features/qa_assistant/handlers/handler.py`, change the final log line:
```python
# Before:
logger.info("qa_answer_sent", tid=telegram_id, length=len(final_text))

# After:
logger.info("qa_answer_sent", tid=telegram_id, question=question, answer=final_text)
```

Logs go to stdout → journald (tag `bots-api`) → stored on server.
View: `journalctl -t bots-api | grep qa_answer_sent`

Full text — no truncation.

### 6. Structlog — demote qa_raw_line to debug

In `qa/services/qa_process_manager.py`, line with `qa_raw_line`:
```python
# Before:
logger.info("qa_raw_line", tid=telegram_id, line=line[:300])

# After:
logger.debug("qa_raw_line", tid=telegram_id, line=line[:300])
```

This logs every NDJSON line from Claude CLI stdout — hundreds per question. In production only `info`+ is visible, so these won't appear. When debugging: set log level to `debug` and all lines are visible.

### 7. `read_only: true` consideration

Container has `read_only: true`. Claude CLI needs to write:
- Session data → `/app/.claude` (named volume — OK)
- Temp files → `/tmp` (tmpfs — OK)
- Process stdout/stdin → pipes (no disk — OK)

No changes needed for read_only.

## Files affected

| File | Change |
|---|---|
| `deployment/Dockerfile` | Add nodejs + claude-code install + run setup script |
| `deployment/compose.yaml` | Add `claude-auth` volume, mount to `/app/.claude` + raise memory limit to 768M |
| `.github/workflows/deploy.yml` | Add `QA_PROJECT_PATH=/app/qa-assistant` to .env |
| `qa/features/qa_assistant/handlers/handler.py` | Add question/answer text to structlog event |
| `qa/services/qa_process_manager.py` | Demote `qa_raw_line` from `info` to `debug` |

## Manual steps (not automated)

1. After first deploy: `docker exec -it bots-prod-api-1 claude login`
2. Every ~30 days if token expires: repeat login

## 8. Fix — red donor button + popup for age > 31

Currently when contact age > 31, the program-choice screen is skipped entirely (auto-assigns "surrogate"). Change: ALWAYS show program-choice when age is known, but block the donor option visually + functionally for > 31.

### Behavior

| Age | `🥚 Сурмама + донор` button | On click |
|---|---|---|
| ≤ 31 | `style="primary"` (blue) | Proceeds to analyses picker |
| > 31 | `style="danger"` (red) | Popup: `⚠️ Девушка старше 31, не может быть донором` + return |
| None | Screen not shown | Auto-assign surrogate (unchanged) |

### Changes (before → after)

**`potential/.../handlers/track_b/dispatcher.py:124`** — remove age guard:
```python
# Before:
if contact.age is not None and contact.age <= _DONOR_AGE_MAX_INCLUSIVE:
    await enter_program_choice(cb, state, contact_id, card_fetcher=..., program_type=contact.program_type, settings=settings)
    return

# After:
if contact.age is not None:
    await enter_program_choice(cb, state, contact_id, card_fetcher=..., program_type=contact.program_type, contact_age=contact.age, settings=settings)
    return
```

**`potential/.../handlers/track_b/submenu_handler.py:152`** — same change:
```python
# Before:
if contact.age is not None and contact.age <= _DONOR_AGE_MAX_INCLUSIVE:
    await enter_program_choice(cb, state, contact_id, card_fetcher=..., program_type=contact.program_type, settings=settings)
    return

# After:
if contact.age is not None:
    await enter_program_choice(cb, state, contact_id, card_fetcher=..., program_type=contact.program_type, contact_age=contact.age, settings=settings)
    return
```

**`potential/.../handlers/track_b/program_choice.py`** — `_build_keyboard()`:
```python
# Before:
def _build_keyboard(program_type: str | None = None) -> InlineKeyboardMarkup:
    row1 = [
        styled_button(ProgramChoiceTemplates.btn_surrogate(), ..., style="primary"),
        styled_button(ProgramChoiceTemplates.btn_surrogate_donor(), ..., style="primary"),
    ]

# After:
def _build_keyboard(program_type: str | None = None, *, donor_blocked: bool = False) -> InlineKeyboardMarkup:
    donor_style: ButtonStyle = "danger" if donor_blocked else "primary"
    row1 = [
        styled_button(ProgramChoiceTemplates.btn_surrogate(), ..., style="primary"),
        styled_button(ProgramChoiceTemplates.btn_surrogate_donor(), ..., style=donor_style),
    ]
```

**`potential/.../handlers/track_b/program_choice.py`** — `enter_program_choice()`:
```python
# Before:
async def enter_program_choice(callback, state, contact_id, *, card_fetcher, program_type=None, ...):
    ...
    reply_markup=_build_keyboard(program_type),

# After:
async def enter_program_choice(callback, state, contact_id, *, card_fetcher, program_type=None, contact_age: int | None = None, ...):
    donor_blocked = contact_age is not None and contact_age > _DONOR_AGE_MAX_INCLUSIVE
    ...
    reply_markup=_build_keyboard(program_type, donor_blocked=donor_blocked),
```

**`potential/.../handlers/track_b/program_choice.py`** — `handle_program_choice_pick()`:
```python
# Before:
program_type = _ACTION_TO_PROGRAM[callback_data.action]
await state.update_data(pending_program_type=program_type)
...

# After (insert before program_type assignment):
if callback_data.action == ProgramChoiceAction.SURROGATE_DONOR:
    card = await card_fetcher.fetch_card(contact_id=int(contact_id), telegram_id=telegram_id)
    if card.contact.age is not None and card.contact.age > _DONOR_AGE_MAX_INCLUSIVE:
        callback_answer.text = ProgramChoiceTemplates.popup_donor_age_limit()
        return
program_type = _ACTION_TO_PROGRAM[callback_data.action]
...
```

**`potential/.../templates/analysis_templates.py`** — add to `ProgramChoiceTemplates`:
```python
@staticmethod
def popup_donor_age_limit() -> str:
    return _t(
        ru="⚠️ Девушка старше 31, не может быть донором",
        uz="⚠️ Qiz 31 yoshdan katta, donor bo'la olmaydi",
    )
```

### Constant `_DONOR_AGE_MAX_INCLUSIVE = 31`

Remove from `dispatcher.py` and `submenu_handler.py` (no longer used there). Keep ONE definition in `program_choice.py`.

### Files affected

| File | Change |
|---|---|
| `potential/.../handlers/track_b/dispatcher.py` | Remove age guard, pass `contact_age` |
| `potential/.../handlers/track_b/submenu_handler.py` | Remove age guard, pass `contact_age` |
| `potential/.../handlers/track_b/program_choice.py` | Red button + popup block + constant |
| `potential/.../templates/analysis_templates.py` | `popup_donor_age_limit()` template |

## 9. Fix — instant tab switch from Q&A (fire-and-forget process stop + message delete)

When switching FROM Q&A tab to Обзвон/Потенциальные, the user waits 1-5 seconds because the handler blocks on:
1. `process_manager.stop()` — awaits Claude CLI process death (up to 5s timeout)
2. `bot.delete_messages()` — sequential Telegram API calls to remove QA messages

Both happen BEFORE the callback answer — user sees "loading" button for the entire duration.

### Root cause

`tab_render_coordinator.py:126`:
```python
if leaving_qa and self._qa:
    cleanup_msg_ids = await self._qa.cleanup(telegram_id)  # blocks 1-5s
# only THEN renders new tab
await self._main_msg.render_main(...)
```

`qa_tab_service.py:24`:
```python
async def cleanup(self, telegram_id: int) -> list[int]:
    await self._process_manager.stop(telegram_id)  # ← THE BOTTLENECK
    ...
```

`qa_process_manager.py:107`:
```python
proc.terminate()
await asyncio.wait_for(proc.wait(), timeout=5)  # waits for process death
```

### Changes (before → after)

**`qa/services/qa_process_manager.py`** — add `stop_background()`:
```python
# Before: only `stop()` exists (blocking)

# After — add non-blocking variant:
_pending_stops: set[asyncio.Task[None]] = set()

def stop_background(self, telegram_id: int) -> None:
    task = asyncio.create_task(
        self.stop(telegram_id),
        name=f"qa-stop-{telegram_id}",
    )
    self._pending_stops.add(task)
    task.add_done_callback(self._pending_stops.discard)
```

**`qa/services/qa_tab_service.py`** — don't block on stop:
```python
# Before:
async def cleanup(self, telegram_id: int) -> list[int]:
    await self._process_manager.stop(telegram_id)
    msg_ids = await self._qa_session.get_msg_ids(telegram_id)
    await self._qa_session.clear(telegram_id)
    return msg_ids

# After:
async def cleanup(self, telegram_id: int) -> list[int]:
    self._process_manager.stop_background(telegram_id)
    msg_ids = await self._qa_session.get_msg_ids(telegram_id)
    await self._qa_session.clear(telegram_id)
    return msg_ids
```

**`call_bot/features/trainee/handlers/tab_switch_callback.py`** — fire-and-forget delete:
```python
# Before:
if result.leaving_qa:
    await state.clear()
    if result.cleanup_msg_ids:
        for i in range(0, len(result.cleanup_msg_ids), 100):
            batch = result.cleanup_msg_ids[i : i + 100]
            try:
                await bot.delete_messages(chat_id=telegram_id, message_ids=batch)
            except (TelegramBadRequest, TelegramNotFound):
                logger.debug(...)

# After:
if result.leaving_qa:
    await state.clear()
    if result.cleanup_msg_ids:
        _fire_and_forget_qa_delete(bot, telegram_id, result.cleanup_msg_ids)
```

Add helper + strong-reference set:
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

### Result

| Step | Before | After |
|---|---|---|
| Process stop | 1-5s blocking | 0s (background) |
| Render new tab | ~200ms | ~200ms |
| Delete messages | ~100ms × N batches blocking | 0s (background) |
| **Total user wait** | **1.3-5.3s** | **~200ms** |

### Files affected

| File | Change |
|---|---|
| `qa/services/qa_process_manager.py` | Add `stop_background()` + strong-ref set |
| `qa/services/qa_tab_service.py` | Replace `await stop()` with `stop_background()` |
| `call_bot/features/trainee/handlers/tab_switch_callback.py` | Fire-and-forget delete_messages |

## 10. Fix — icon-only tab buttons + tab legend in anchor body

Tab buttons currently show full text (`📞 Обзвон`, `💎 Потенциальн...`) which gets truncated on narrow screens. Move tab names into the anchor message body, leave only icons in buttons.

### Result

```
☰
📞 Обзвон
💎 Потенциальные
❓ Помощник
┌────┬────┬────┐
│ 📞 │ 💎 │ ❓ │
└────┴────┴────┘
```

### Changes (before → after)

**`libs/templates/main_keyboard.py:27-33`** — buttons: icons only:
```python
# Before:
_OBZVON_RU: Final[str] = "📞 Обзвон"
_OBZVON_UZ: Final[str] = "📞 Qo'ng'iroqlar"
_POTENTIAL_RU: Final[str] = "💎 Потенциальные"
_POTENTIAL_UZ: Final[str] = "💎 Potensial"
_QA_RU: Final[str] = "❓"
_QA_UZ: Final[str] = "❓"

# After:
_OBZVON_RU: Final[str] = "📞"
_OBZVON_UZ: Final[str] = "📞"
_POTENTIAL_RU: Final[str] = "💎"
_POTENTIAL_UZ: Final[str] = "💎"
_QA_RU: Final[str] = "❓"
_QA_UZ: Final[str] = "❓"
```

**`call_bot/services/main_message_service.py:35`** — anchor text with bilingual legend:
```python
# Before:
_ANCHOR_TEXT: Final[str] = "☰"

# After — replace constant with function:
def _anchor_text() -> str:
    return _t(
        ru="☰\n📞 Обзвон\n💎 Потенциальные анкеты\n❓ Помощник",
        uz="☰\n📞 Qo'ng'iroqlar\n💎 Potensial anketalar\n❓ Yordamchi",
    )
```

Update `install_main` (line 71): `text=_anchor_text()` instead of `text=_ANCHOR_TEXT`.

Add `from libs.i18n import _t` import.

### Files affected

| File | Change |
|---|---|
| `libs/templates/main_keyboard.py` | Button labels → icons only |
| `call_bot/services/main_message_service.py` | `_ANCHOR_TEXT` constant → `_anchor_text()` bilingual function |

## 11. Fix — red Doctor 2nd button + popup for age > 31

Doctor 2nd only confirms donor eligibility. Girls older than 31 cannot be donors, so this button is meaningless for them. Currently the button is blue for everyone and clicking it opens the date picker with no age check.

### Changes (before → after)

**`potential/.../render/sub_track_b_menu.py:93`** — red button:
```python
# Before:
doctor_2nd_btn = styled_button(
    TrackBMenuTemplates.btn_doctor_2nd(),
    AnalysesMenuSub(action=AnalysesMenuAction.DOCTOR_2ND).pack(),
    style=_stage_btn_style(card.doctor_2nd.kind),
)

# After:
def _doctor_2nd_btn_style(kind: TrackBStageKind, age: int | None) -> ButtonStyle:
    if age is not None and age > 31:
        return "danger"
    return _stage_btn_style(kind)

doctor_2nd_btn = styled_button(
    TrackBMenuTemplates.btn_doctor_2nd(),
    AnalysesMenuSub(action=AnalysesMenuAction.DOCTOR_2ND).pack(),
    style=_doctor_2nd_btn_style(card.doctor_2nd.kind, card.contact.age),
)
```

**`potential/.../handlers/track_b/submenu_handler.py:364`** — popup block:
```python
# Before (on_doctor_2nd_stage):
card = await safe_fetch_card(...)
if card is None:
    return
track_b = card.track_b

# After — insert age check before track_b:
card = await safe_fetch_card(...)
if card is None:
    return
if card.contact.age is not None and card.contact.age > 31:
    callback_answer.text = ProgramChoiceTemplates.popup_donor_age_limit()
    return
track_b = card.track_b
```

Handler needs `callback_answer: CallbackAnswer` parameter + `@flags.callback_answer(pre=False)` decorator.

Reuses `ProgramChoiceTemplates.popup_donor_age_limit()` from §8: `⚠️ Девушка старше 31, не может быть донором`.

### Files affected

| File | Change |
|---|---|
| `potential/.../render/sub_track_b_menu.py` | Red button for age > 31 |
| `potential/.../handlers/track_b/submenu_handler.py` | Popup block + callback_answer param |

## 12. Fix — pin anchor message so tab buttons are always visible

Anchor message (☰ with tab buttons) scrolls away when the chat has many messages. Pinning keeps it always accessible at the top.

### Changes (before → after)

**`call_bot/services/main_message_service.py:69`** — `install_main()`:
```python
# Before:
anchor = await self._bot.send_message(
    chat_id=telegram_id,
    text=_ANCHOR_TEXT,
    reply_markup=_tab_markup(active_tab),
)
await self._session.save_anchor_msg_id(telegram_id, anchor.message_id)

# After — add pin after send:
anchor = await self._bot.send_message(
    chat_id=telegram_id,
    text=_ANCHOR_TEXT,
    reply_markup=_tab_markup(active_tab),
)
await self._bot.pin_chat_message(
    chat_id=telegram_id,
    message_id=anchor.message_id,
    disable_notification=True,
)
await self._session.save_anchor_msg_id(telegram_id, anchor.message_id)
```

`disable_notification=True` prevents "message pinned" notification on every /start. Telegram auto-unpins the previous pinned message.

### Files affected

| File | Change |
|---|---|
| `call_bot/services/main_message_service.py` | Add `pin_chat_message` after anchor send |

## Spec sync — MANDATORY final task

After implementation, update business specs in `docs/potential/` to reflect UI changes visible to managers. Write in the style of existing specs (track-a.md, track-b.md) — no code, describe how it looks in Telegram and why.

### `docs/potential/track-b.md` — add/update:

**§8 — Red donor button (program choice screen):**
- When manager taps [🧪 Анализы] for a girl older than 31, the program choice screen shows [🥚 Сурмама + донор] as a red button
- Tapping the red button shows popup: `⚠️ Девушка старше 31, не может быть донором`
- [👶 Сурмама] stays blue and works normally
- For girls 31 and younger — both buttons are blue, both work as before

**§11 — Red Doctor 2nd button (track B submenu):**
- In the 🧪🥼🤒 submenu, the [🥼🥼 2-й врач] button is red for girls older than 31
- Tapping the red button shows popup: `⚠️ Девушка старше 31, не может быть донором`
- 2nd doctor only confirms donor eligibility — meaningless for girls who cannot be donors
- For girls 31 and younger — button is blue/green as before, works normally

### `docs/potential/main-card.md` — add/update:

**§10 — Icon-only tab buttons:**
- Tab buttons now show only icons: 📞 💎 ❓
- Full names are shown in the anchor message body above the buttons:
  📞 Обзвон / 💎 Потенциальные анкеты / ❓ Помощник

## 13. Fix — update and add tests for S49 code

### Fix broken test

`tests/qa/features/qa_assistant/test_templates.py` — asserts old `enter_prompt()` text. Updated in this session (added "Потенциальные анкеты", "Если вы здесь впервые" block, "Когда отправлять в обзвон или архив"). Update assertions to match new text.

### Add missing test

`qa/features/qa_assistant/waiting_phrases.py` (43 lines) — no test file exists. Add `tests/qa/features/qa_assistant/test_waiting_phrases.py`:
- Verify `get_random_phrase()` returns a non-empty string
- Verify all phrases are non-empty
- Verify bilingual (ru/uz) via `_lang_var.set("uz")`

### Verify QA branch coverage

Check that existing tests cover these QA branches (add if missing):

**`test_tab_switch_callback.py`:**
- `entering_qa` → sets `QASg.waiting_question` state
- `leaving_qa` → clears state + deletes messages
- `leaving_qa` with empty `cleanup_msg_ids` → no delete call

**`test_tab_render_coordinator.py`:**
- `switch_tab` to QA → calls `_qa.enter()`
- `switch_tab` from QA → calls `_qa.cleanup()`
- `switch_tab` to QA when `_qa is None` → popup "⚠️ Q&A недоступен"

### Files affected

| File | Change |
|---|---|
| `tests/qa/features/qa_assistant/test_templates.py` | Fix assertions for new `enter_prompt()` text |
| `tests/qa/features/qa_assistant/test_waiting_phrases.py` | New test file |
| `tests/call_bot/features/trainee/handlers/test_tab_switch_callback.py` | Verify/add QA branch tests |
| `tests/call_bot/services/test_tab_render_coordinator.py` | Verify/add QA branch tests |

## Risks

- Claude CLI adds ~100MB to Docker image (Node.js runtime)
- If Claude auth expires and nobody re-logins → Q&A returns "⚠️ Q&A недоступен" error (graceful, not crash)
- Max subscription has concurrent session limits (3-5 parallel) — enough for prototype
