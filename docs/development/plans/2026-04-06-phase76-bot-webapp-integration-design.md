# Phase 76: Bot–Webapp Integration (Edit Button + Webhooks)

## Summary
Enable contact editing during and after calls via Telegram Mini App. When a person answers the phone (CALL_ANSWER webhook), an ✏️ Изменить button appears in the card. The button opens the existing webapp form. After save, the card re-renders with updated data.

## Architecture decisions
1. **No `web_app_data` handler** — `InlineKeyboardButton.web_app` doesn't send `web_app_data` to bot. Data saved via existing PUT `/api/webapp/form/{contact_id}`. PUT endpoint triggers card re-render.
2. **CALL_ANSWER as separate handler** — new `call_answer.py` by analogy with `call_end.py`. Sets `answered=True` flag in RedisCallState, re-renders card with ✏️ button.
3. **Two independent renders** — CALL_END webhook and PUT /form both render card independently. Last render wins. `_edit_or_send` handles "message is not modified" gracefully.
4. **Desktop safety** — PUT /form checks if current card contact matches saved contact_id. If manager moved to another contact, skip re-render (data still saved).

## Components

### 1. CALL_ANSWER webhook handler
**New file:** `call_bot/api/routes/call_answer.py`
- Reuses `_parse_meta()` from `call_end.py` (extract to shared util or import)
- Calls `call_state.set_answered(telegram_id, contact_id)`
- Re-renders card via `card_fetcher.get_card_data()` → `render_card()`
- Best-effort render: errors logged, HTTP 200 returned

**Changed:** `call_bot/api/routes/__init__.py`
- Add `if payload.event == "CALL_ANSWER"` branch before CALL_END

### 2. RedisCallState — `answered` flag
**Changed:** `call_bot/repositories/redis_call_state.py`
- New method `set_answered(telegram_id, contact_id)` — reads blob, sets `answered=True`, saves
- `set_calling()` — resets `answered=False` (new call = new cycle)
- `get_state()` / `get_batch_states()` — read `answered` from blob (default `False`)

**Changed:** `call_bot/models/call_state.py`
- Add `answered: bool = False` to `ContactState`

### 3. ✏️ button in card
**Changed:** `call_bot/features/trainee/render_card.py`
- `CardFlags` gets `show_edit: bool = False`
- `format_card_text()` sets `show_edit=True` when `call_state.answered` is True AND disposition buttons NOT shown
- `build_card_keyboard()` adds ✏️ button with `WebAppInfo(url=...)`:

| State | Buttons |
|---|---|
| CALLING + `answered=True` | \[🔄 Обновить\] \[✏️ Изменить\] — same row |
| DONE (ANSWER) + disposition buttons | disposition only (✏️ hidden) |
| DONE (ANSWER) + retryable disposition selected | \[📞 Позвонить\] \[✏️ Изменить\] / \[◀️ К списку\] |
| DONE (ANSWER) + non-retryable disposition selected | \[✏️ Изменить\] / \[◀️ К списку\] |
| Everything else | no ✏️ (unchanged) |

**Changed:** `call_bot/features/trainee/templates/contact_card.py`
- `btn_edit()` — `✏️ Изменить` / `✏️ O'zgartirish`

**Changed:** `call_bot/models/render_flags.py`
- Add `show_edit: bool = False` to `CardFlags`

### 4. Settings — webapp_url
**Changed:** `libs/config.py`
- `CallBotConfig.webapp_url: str = ""` — base URL for Mini App

URL built as: `f"{settings.call.webapp_url}/?contact_id={contact_id}"`

`render_card.py` needs `webapp_url` — passed through `CardData` or resolved from Settings via a helper.

### 5. PUT /form — card re-render after save
**Changed:** `call_bot/api/routes/webapp/form.py`
- After successful `form_writer.update_form()`:
  1. Get `CardDataFetcher`, `Bot`, `RedisTraineeSession` via Dishka
  2. `card_fetcher.get_card_data(telegram_id, contact_id)` → check if contact_id matches current card
  3. If match → `render_card(bot, telegram_id, data, session)`
  4. If no match (manager moved on) → skip re-render
  5. Best-effort: render errors logged, don't break API response

### 6. Shared `_parse_meta` utility
**Changed:** extract `_parse_meta()` from `call_end.py` into `call_bot/api/routes/webhook_utils.py` (or similar). Both `call_end.py` and `call_answer.py` import from there.

## Button layout rules
- ✏️ appears ONLY when `answered=True` (person picked up the phone)
- ✏️ hidden during disposition selection (6-7 buttons shown)
- ✏️ reappears after disposition is selected
- ✏️ in same row as 📞 or 🔄 when both present
- ✏️ alone on its own row when no 📞/🔄

## Concurrency scenarios
1. **CALL_END during editing (mobile)** — Mini App covers screen. Webhook re-renders card underneath. PUT re-renders again with fresh data. Manager sees final state after closing Mini App.
2. **CALL_END during editing (desktop)** — Manager sees card update in real-time. Can interact with disposition while Mini App is open. No data loss.
3. **Manager navigates away (desktop)** — PUT saves data but skips re-render (contact_id mismatch). Current card stays untouched.

## Files changed (summary)

| File | Change |
|---|---|
| `call_bot/api/routes/call_answer.py` | **NEW** — CALL_ANSWER handler |
| `call_bot/api/routes/webhook_utils.py` | **NEW** — shared `_parse_meta()` |
| `call_bot/api/routes/__init__.py` | Add CALL_ANSWER dispatch |
| `call_bot/api/routes/webapp/form.py` | Add card re-render after PUT |
| `call_bot/repositories/redis_call_state.py` | `set_answered()`, `answered` in get_state |
| `call_bot/models/call_state.py` | `answered: bool = False` |
| `call_bot/models/render_flags.py` | `show_edit: bool = False` |
| `call_bot/features/trainee/render_card.py` | ✏️ button logic |
| `call_bot/features/trainee/templates/contact_card.py` | `btn_edit()` text |
| `libs/config.py` | `webapp_url` in CallBotConfig |

## Tests
- `tests/call_bot/api/test_call_answer.py` — CALL_ANSWER webhook: parse meta, set_answered, render
- `tests/call_bot/repositories/test_redis_call_state.py` — set_answered, answered flag in get_state/get_batch_states
- `tests/call_bot/features/trainee/test_render_card.py` — ✏️ button visibility per state
- `tests/call_bot/api/webapp/test_form.py` — PUT re-renders card, skips on contact_id mismatch

## Specs to update
- `docs/call/trainee/call.md` — CALL_ANSWER state, ✏️ button, Mini App flow, concurrent scenarios
- `docs/call/trainee/contact-funnel.md` — ✏️ visibility during disposition flow

## Rules to update
- `.claude/rules/handlers.md` — Mini App button, CALL_ANSWER handler
- `.claude/rules/project-structure.md` — new files (call_answer.py, webhook_utils.py)
