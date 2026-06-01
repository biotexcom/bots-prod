# System — batch-list (the call list + /start)

Technical twin of `docs/call/batch-list.md`. Source of truth: `call_bot/` code.

## Screens ↔ files

| Surface | File |
|---|---|
| List render (text + keyboard + colours + badge) | `features/trainee/render_batch.py` |
| Templates (header, empty, no-free, buttons) | `features/trainee/templates/batch_list.py` |
| List/card/new-batch handlers | `features/trainee/handlers/batch.py` |
| `/start` orchestration | `features/trainee/handlers/start.py` |
| Batch service | `services/batch_service.py` |
| Redis session | `repositories/redis_session.py` |
| Redis call-state | `repositories/redis_call_state.py` |

## Render

`render_batch_list` → `build_batch_content` → `format_batch_text` + `build_batch_keyboard`:
- Header `batch_header(count=, processed=)`; `processed = sum(1 for cid in batch if _is_processed(states[cid]))`.
- `_is_processed(state)`: `True` if `before_call_error == CallError.WRONG_PHONE`; `False` if `result is None`; else `result not in SYSTEM_ERRORS` (so `NOMONEY`/`BUSYOUT` stay un-processed → blue).
- `contact_button_style(state)`: `result in SYSTEM_ERRORS` → `primary`; `result == ANSWER` → `success`; other result → `danger`; `before_call_error == WRONG_PHONE` → `danger`; else `primary`.

## Fresh-ad-lead badge + ordering

`build_batch_keyboard(..., fresh_ad_ids: frozenset[int])`: a contact with `cid in fresh_ad_ids and not _is_processed(state)` renders with `icon_custom_emoji_id=TELEGRAM_EMOJI_ID` (`libs/telegram/custom_emoji.py` = `"5195402379243071510"`) and **no sequence number**. `fresh_ad_ids` = `BatchService.fresh_ad_ids(contacts)` — `is_ad_source(c.source) and c.ad_first_called_at is None`. Colour still comes from `contact_button_style`.

**Ordering — fresh ad leads first.** The batch build is two-step (`batch_service.py`): `assign_priority_batch(tg, BATCH_SIZE, AD_SOURCES)` (migration 010) grabs fresh ad leads first — `source = ANY(p_sources)`, `ad_first_called_at IS NULL`, `assigned_to IS NULL`, eligibility mirroring the recycle predicate, `ORDER BY id DESC` (newest interest first), `FOR UPDATE SKIP LOCKED` — then `assign_batch` fills the remaining slots with normal contacts. `resume_batch` floats already-assigned fresh ad leads to the front: `ordered = fresh_ad + rest`. So fresh ad leads sit at the top of the rendered list, newest first.

## New list

`on_new_batch` (`handlers/batch.py`): server guard — re-checks every contact is processed before releasing; if not, logs `new_batch_blocked` and ignores the callback (defends against double-clicks / Telegram retries). On pass → `release_and_get_batch` (releases assigned `status→new`, then hands out the next 10 from the cursor, wrapping at the end of the base). Exhausted base → `batch_empty()` toast.

## /start

`cmd_start` (`handlers/start.py`, `@router.message(CommandStart())`): drain legacy anchor → batch-delete tracked message ids in chunks of 100 (suppress `TelegramBadRequest`/`TelegramNotFound`; `TelegramForbiddenError` propagates) → `reconcile` (called contacts marked, the rest stay assigned) → `clear_batch` (preserves the `last_contact_id` cursor; the start.py docstring still calls this `reset_keep_cursor`) → load batch (`resume_batch` for returning, `calc_start_position` + `get_batch` for new) → install fresh anchor + main, save both ids in Redis and track for the next `/start`. Detail engine → `system/batch-distribution.md`.

**Priority.** `start_router` is included FIRST in `register_all` (before tab-switch, add-contact, batch/card/disposition), and commands starting with `/` bypass `ContentFilterMiddleware` (see `system/access.md`). So `/start` is matched in any FSM state and is never blocked — the recovery path out of any stuck screen. `🔄 Обновить` is only a callback that re-renders the current message (batch reload / empty-screen retry); it deletes nothing and does not rebuild the anchor.

## Tapping a trashed contact

A batch button whose contact was trashed stays in the Redis batch list until the next batch. Tapping it → `ContactCardTemplates.contact_not_found()` popup (`Контакт удалён или не найден` / `Kontakt o'chirilgan yoki topilmadi`); the card fetch finds nothing in `contacts`. See `system/access.md`.

## Cross-links

- Colour/processed rules per result → `system/sip-cause-codes.md`.
- Distribution engine, lazy timers, reconcile → `system/batch-distribution.md`.
- Redis fields and lifecycle → `system/redis-keys.md`.
