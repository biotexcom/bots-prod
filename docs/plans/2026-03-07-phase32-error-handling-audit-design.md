# Phase 32 Design: Error Handling Audit + Shared Notify + Logging

## Problem
1. `_notify_error_topic()` duplicated in `error_handler.py` and `get_passport.py` — different signatures, different formatting
2. Exception hierarchy flat — no way to distinguish user errors from infra errors in `except` blocks
3. `except Exception` on `consume_results()` in two places — catches bugs (`TypeError`, `KeyError`) alongside real Redis errors
4. Dialog `on_click` handlers don't notify owner about infra errors (SIP down, API down)
5. Webhook handler doesn't notify owner when Redis `store_result()` fails (result lost, trainee stuck)
6. OCR errors inherit from intermediate `OcrError` instead of `UserError`/`InfraError`
7. Repositories and several handlers have zero structlog logging

## Design

### A. Shared `notify_error_topic()` — `call_bot/common/notify_error.py`

```python
async def notify_error_topic(bot: Bot, settings: Settings, error_text: str) -> None:
```

- Takes already-resolved `bot` and `settings` — no Dishka container resolution
- Checks `owner_group_id` and `error_topic_id` are set, returns early if not
- Truncates `error_text` to 4000 chars
- `suppress(Exception)` — never raises, never breaks caller
- Used by: middleware (formats traceback via `format_error_message()`), handlers (pass plain text), webhook

```python
def format_error_message(exc: Exception, user_id: int | None) -> str:
```

- Moved from `error_handler.py` to `common/notify_error.py`
- Used only by `TelegramErrorMiddleware` to format traceback

### B. `TelegramErrorMiddleware` — use shared function

- Remove local `_notify_error_topic()` and `_format_error_message()`
- Import both from `common/notify_error.py`
- Middleware resolves `bot` and `settings` from `data` dict, calls `format_error_message()` then `notify_error_topic()`

### C. `get_passport.py` — reply then raise for `OcrApiError`

- Remove local `_notify_error_topic()`, `traceback`, `contextlib`, `Settings` imports
- `OcrApiError`: reply to user, then `raise` — middleware catches, formats traceback, notifies error topic
- `OcrExtractionError`: reply, return (user error, no notification needed)
- Remove `settings: FromDishka[Settings]` from handler signatures

### D. `contact_card.py` — notify directly for infra call errors

In `on_call()`, after receiving `CallError` from `on_call_impl()`:
- `SIP_NOT_FOUND` (config error) — `notify_error_topic(bot, settings, "...")`
- `API_DOWN` (Unitalk unreachable) — `notify_error_topic(bot, settings, "...")`
- `SIP_BUSY` (transient) — no notification
- `WRONG_PHONE` (bad data) — no notification

No raise — raise after `switch_to()` breaks aiogram-dialog redraw.

### E. `webhook/unitalk.py` — notify on `store_result()` failure

In `except Exception` (line 73): resolve `bot` and settings from `request.app`, call `notify_error_topic()`.
Low probability (hosted Redis + stamina 3x retry), but result loss = trainee stuck on "calling" forever.

### F. Narrow `except Exception` on `consume_results()`

Two locations:
- `batch_list.py:94`
- `contact_card.py:77`

Change `except Exception` to `except (ConnectionError, TimeoutError, RedisError)`.
Import `redis.exceptions.RedisError`.
Bugs (`TypeError`, `KeyError`) propagate to middleware — we learn about them via error topic.

### G. Exception hierarchy — `UserError` / `InfraError`

```
CallBotError
  UserError (user mistake — reply, return)
    OcrExtractionError (libs/ocr/errors.py)
    WrongPhoneError
    BatchExhaustedError
    ImportValidationError
  InfraError (external service down — reply, raise or notify)
    OcrApiError (libs/ocr/errors.py)
    UnitalkError
      SipNotFoundError
      SipNotReadyError
  ContactNotFoundError
```

### H. `libs/ocr/errors.py` — reparent OCR errors

- `OcrExtractionError(UserError)` — bad photo quality, user can retry with better photo
- `OcrApiError(InfraError)` — Textract/Gemini API failure, infra problem
- Remove `OcrError` intermediate class

### I. Logging audit — add structlog where missing

| File | Events |
|------|--------|
| `repositories/contact_repo.py` | `logger.debug` per method: params + result count |
| `repositories/manager_repo.py` | `logger.debug` per method: params + result count |
| `libs/middleware/content_filter.py` | `logger.debug("content_blocked", ...)` |
| `features/topic/handlers/trainee_list.py` | `logger.info` on activate/deactivate |
| `features/topic/handlers/clear.py` | `logger.info("messages_cleared")` |
| `features/trainee/dialog/windows/onboarding.py` | `logger.info` on show/complete |

Rules: no PII, snake_case events, structured kwargs, log at boundaries only.

## Non-goals
- FSM retry (Phase 33)
- Email validation (done in Phase 30 via `email-validator`)
- New features or UI changes
