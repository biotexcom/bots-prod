# Phase 84 — Webhook render retry + refresh silent exit fix

## Context (production incident 2026-05-18)

**Who:** manager Zaynab (telegram_id=8777684640).
**When:** 2026-05-18 10:46 UTC.
**What happened:** Zaynab called contact 7212 (phone +998661234509, Гулмира, age 27). Unitalk returned `CALL_END` with `state=FAIL, cause=1` after 7 seconds. The webhook handler:
1. **Successfully** stored `result=FAIL` in Redis via `call_state.set_result()`.
2. **Failed** to render the updated card — `ConnectionResetError: [Errno 104] Connection reset by peer` while calling `bot.edit_message_text()` (Telegram API TCP connection was reset).

The card stayed in "Qo'ng'iroq davom etmoqda... Javobni kuting" (call in progress) state on screen, even though Redis already had the FAIL result. Zaynab pressed "Yangilash" (🔄 refresh) 90+ times over 6 minutes — **nothing happened**. Only `Answer to callback query` appeared in logs, zero handler business logic.

**Root cause:** two independent bugs that chain together.

## Bug 1 — Webhook render swallows transient TelegramNetworkError without retry

### Current code

File: `call_bot/services/webhook_card_renderer.py`, method `_render`, lines 111-123.

```python
try:
    await render_card(
        self._bot, telegram_id, data, webapp_url=self._settings.call.webapp_url,
    )
except (TelegramAPIError, httpx.HTTPError, RedisError):
    logger.exception("webhook_render_failed", telegram_id=telegram_id, contact_id=contact_id)
```

One `except` catches everything — both transient `TelegramNetworkError` (ConnectionReset, timeout — resolves in milliseconds) and permanent `TelegramBadRequest` (400, invalid HTML — will never succeed). Comment on line 109 says "we don't want a transient Telegram error to trigger a retry storm" — but **one** retry is not a storm.

### Why it's a bug

`TelegramNetworkError` is a TCP-level blip. The Telegram API is fine, the connection just got reset. One retry after 1 second fixes it in 99%+ cases. Without retry, the card stays stale — the trainee sees "call in progress" forever (until they press /start).

### Fix

Wrap the existing `render_card` call in `stamina.retry_context` scoped to `TelegramNetworkError` only — `attempts=2` (one original + one retry), ~1 s wait. This is the project's standard retry tool for external I/O (`error-handling.md` §4; `call_bot/services/unitalk_service.py` already uses `@stamina.retry`). No hand-rolled nested try/except, no duplicated `render_card` call.

```python
try:
    async for attempt in stamina.retry_context(
        on=TelegramNetworkError,
        attempts=2,            # 1 original + 1 retry
        wait_initial=1.0,
        wait_max=1.0,
        wait_jitter=0.0,
    ):
        with attempt:
            await render_card(
                self._bot,
                telegram_id,
                data,
                webapp_url=self._settings.call.webapp_url,
            )
except (TelegramAPIError, httpx.HTTPError, RedisError):
    logger.exception(
        "webhook_render_failed",
        telegram_id=telegram_id,
        contact_id=contact_id,
    )
```

**Behaviour matrix (unchanged from the manual version):**
- **`TelegramNetworkError`** — in `on`, so stamina retries once after ~1 s. If the second attempt also fails, stamina re-raises it. Since `TelegramNetworkError` IS a `TelegramAPIError`, it falls into the outer `except` → logged as `webhook_render_failed`. Total: 2 calls.
- **`TelegramBadRequest`** (and any other `TelegramAPIError` / `httpx.HTTPError` / `RedisError`) — NOT in `on`, so stamina re-raises immediately → outer `except` → logged. Total: 1 call, no retry.

**Why 1 retry, ~1 second:**
- `ConnectionResetError` is a TCP blip — resolves in milliseconds. 1 second is generous.
- This runs inside a Unitalk webhook handler. Must return HTTP response fast. 2+ seconds delay is too much.
- If Telegram API is truly down, even 10 retries won't help.
- Bug 2 fix (refresh) serves as the ultimate fallback anyway.
- Industry consensus (Microsoft Azure Architecture Center, grammY Telegram framework): transient network errors should be retried immediately with minimal delay.

**Why `stamina.retry_context` (inline) and not the `@stamina.retry` decorator:** `render_card` is a shared module-level function with other callers that must NOT inherit forced retry. The inline context scopes the retry to this single call site only.

**Important:** `TelegramNetworkError` is a subclass of `TelegramAPIError`. Listing it in `stamina`'s `on=` makes stamina retry ONLY the network case; everything else (including the parent `TelegramAPIError`) is re-raised on the first attempt and handled by the outer `except`. The subclass ordering trap of the manual version (network must be caught before the parent) disappears — stamina handles it by exception-type matching.

### Imports needed

- `import stamina` (already a project dependency — used in `unitalk_service.py`).
- `from aiogram.exceptions import TelegramNetworkError` (currently only `TelegramAPIError` is imported).

### Logging note

The manual version emitted two custom events (`webhook_render_network_error` warning + `webhook_render_failed_after_retry` error). With stamina, retry attempts are logged by stamina's built-in instrumentation, and the final failure is the existing `webhook_render_failed`. This drops two custom event names — acceptable, since no dashboard depends on them yet (`logging.md` §8). If per-flow retry visibility is later required, attach a stamina retry hook rather than re-introducing manual try/except.

### Note on except vs except*

The `_render` method has TWO try/except blocks. The FIRST one (lines 87-102, card data fetch) uses `except*` because it runs inside a TaskGroup context with ExceptionGroups. The SECOND one (lines 111-123, Telegram render) uses plain `except` — this is the one we modify (wrapping the inner `render_card` call in `stamina.retry_context`, keeping the outer `except` plain). Do NOT change it to `except*`, and do NOT put the `render_card` call inside a TaskGroup — `stamina.retry_context` raises plain exceptions, not ExceptionGroups. The two blocks are independent.

## Bug 2 — Refresh handler silently exits when result already set

### Current code

File: `call_bot/services/call_service.py`, method `refresh`, line 136.

```python
async def refresh(self, telegram_id: int, contact_id: int) -> RefreshResult:
    state = await self._call_state.get_state(telegram_id, contact_id)

    if state.started_at is None or state.result is not None:
        return RefreshResult()  # ← ALL fields False
    ...
```

File: `call_bot/features/trainee/handlers/card.py`, method `on_refresh`, lines 127-148.

```python
result = await history_refresher.refresh(telegram_id, contact_id)

if result.too_early:
    callback_answer.text = ContactCardTemplates.refresh_too_early()
    return
if result.still_calling:
    callback_answer.text = ContactCardTemplates.refresh_still_calling()
    return
if result.api_error:
    callback_answer.text = ContactCardTemplates.refresh_api_error()
    return

if result.state_changed:
    data = await card_fetcher.get_card_data(telegram_id, contact_id)
    _lang_var.set(data.call_state.lang)
    fire_and_forget_render(callback.bot, telegram_id, data, webapp_url=settings.call.webapp_url)
```

### Chain of events that triggers the bug

1. Webhook writes `result=FAIL` to Redis via `call_state.set_result()` — **succeeds**.
2. Webhook tries to render the updated card — **fails** (network error).
3. Card on screen still shows "call in progress" + "🔄 Yangilash" button.
4. Trainee presses "Yangilash" → `on_refresh` handler → `refresh()` method.
5. `refresh()` reads Redis state: `state.result is not None` (it's FAIL).
6. Guard `state.result is not None` → returns `RefreshResult()` — **all fields False**.
7. Handler `on_refresh`: `too_early`? No. `still_calling`? No. `api_error`? No. `state_changed`? No.
8. **Falls through silently** — no popup, no re-render, nothing. Handler exits.
9. Trainee sees no change. Presses again. Same result. Infinite loop.

### Why it's a bug

The guard `state.result is not None` was designed to skip the Unitalk History API call when the result is already known. Correct optimization. But it returns `RefreshResult()` (all False), which the handler interprets as "nothing to do". The handler doesn't know that the card is stale — it just sees "no change".

### Fix

Split the guard in `call_service.py:136` into two conditions:

```python
if state.started_at is None:
    return RefreshResult()                    # not in a call — nothing to do
if state.result is not None:
    return RefreshResult(state_changed=True)  # result exists, re-render card
```

When `result` is already set, `state_changed=True` makes the handler (card.py:139-147) fetch fresh card data and re-render. The History API is NOT called (early return before that code). Cheap operation — just a Redis read + Postgres card fetch + Telegram edit_message.

### No changes to `RefreshResult` model

`RefreshResult` dataclass (`call_bot/models/refresh_result.py`) stays unchanged. The `state_changed=True` field already exists and has the correct semantic — "state is different from what the card shows, re-render".

## Files affected

| File | Change |
|---|---|
| `call_bot/services/webhook_card_renderer.py` | `_render`: wrap `render_card` in `stamina.retry_context(on=TelegramNetworkError, attempts=2, wait_initial=1.0, wait_max=1.0, wait_jitter=0.0)`; add `import stamina` + `from aiogram.exceptions import TelegramNetworkError` |
| `call_bot/services/call_service.py` | `refresh`: split guard on line 136 into two conditions |

## Tests

### Bug 1 tests (webhook_card_renderer)

File: `tests/call_bot/services/test_webhook_card_renderer.py` (new or existing).

Mock `render_card` at the `webhook_card_renderer` module boundary (it is imported there). `stamina.set_testing(active=True)` is already an autouse fixture (root conftest, `testing.md` §3) — it collapses stamina waits to zero, so these tests do NOT sleep 1 s. The tests assert the retry COUNT (`render_card` call count), not wall-clock timing.

1. **test_render_retries_on_network_error** — mock `render_card` to raise `TelegramNetworkError` on first call, succeed on second. Assert `render_card` called exactly 2 times. Assert NO `webhook_render_failed` logged (final attempt succeeded).
2. **test_render_logs_failed_after_retry_exhausted** — mock `render_card` to raise `TelegramNetworkError` on both calls. Assert `render_card` called exactly 2 times. Assert `webhook_render_failed` logged (error) — stamina re-raises the network error after `attempts=2`, and it falls into the outer `except` because `TelegramNetworkError` is a `TelegramAPIError`.
3. **test_render_no_retry_on_bad_request** — mock `render_card` to raise `TelegramBadRequest`. Assert `render_card` called exactly 1 time (not in stamina's `on=`, so no retry). Assert `webhook_render_failed` logged.

### Bug 2 tests (call_service refresh)

File: `tests/call_bot/services/test_call_service.py` (existing).

4. **test_refresh_rerenders_when_result_already_set** — set up call state with `started_at` set AND `result` set (simulating webhook stored result but render failed). Call `refresh()`. Assert returns `RefreshResult(state_changed=True)`. Assert History API NOT called.
5. **test_refresh_noop_when_not_calling** — set up call state with `started_at=None`. Call `refresh()`. Assert returns `RefreshResult()` (all False).

### Existing tests — check for regressions

6. Run full `pytest tests/call_bot/` — verify no existing refresh/render tests break from the guard split.

## Spec sync

File: `docs/call/trainee/call.md` — add to error handling section:
- "If card render after CALL_END fails due to a transient network error (ConnectionResetError, timeout), the bot retries once after 1 second. If the retry also fails, the 🔄 Обновить/Yangilash button will re-render the card when pressed."

## Relationship between the two bugs

Bug 1 is the **trigger** — without it, the card would render correctly and bug 2 would never surface. Bug 2 is the **trap** — once bug 1 fires, bug 2 prevents recovery via the refresh button. Both must be fixed:
- Bug 1 fix prevents the card from getting stuck in 99%+ of transient error cases.
- Bug 2 fix ensures recovery when bug 1 fix isn't enough (Telegram API truly down, multiple network errors in a row, etc.).
