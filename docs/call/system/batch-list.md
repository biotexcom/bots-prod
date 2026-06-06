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

## Render — done == disposition

`render_batch_list` → `build_batch_content` → `format_batch_text` + `build_batch_keyboard`:
- **Single "done" predicate.** `_is_processed(state)` returns **`state.disposition is not None`** — nothing else. A call result alone (ANSWER/NOANSWER/…), a system error, or a wrong-phone before-call error never marks done; only a chosen итог does. This is the one source of truth for: the header count, `contact_button_style`, the fresh-ad badge, and the «Новый список» server guard. A drift-lock (`tests/call_bot/features/trainee/test_done_definition_drift.py`) asserts it is defined exactly once and that `handlers/batch.py` has no inline duplicate.
- Header `batch_header(count=, processed=)`; `processed = sum(1 for cid in batch if _is_processed(states[cid]))`.
- `contact_button_style(state)` — explicit top-down precedence, first match wins: (1) `disposition is None` → `primary` (blue, covers not-called / calling / answered-without-итог / not-reached-without-итог / system error / SIP error); (2) `disposition in _TRASH_VALUES` → `danger` (red; `_TRASH_VALUES = frozenset(d.value for d in TRASH_DISPOSITIONS)`); (3) `result == ANSWER` → `success` (green, reached + kept); (4) else → `danger` (red, not reached + итог). Resolves reached-but-trashed deterministically → red (the trash arm wins over the ANSWER arm).
- `state.disposition` (`call_bot/models/call_state.py`) is a `str | None` mirror of the chosen итог, stored in the Redis call-state blob; render reads colour/done from Redis only, never the DB. Write path → `system/disposition.md`.

## Fresh-ad-lead badge + ordering

`build_batch_keyboard(..., fresh_ad_ids: frozenset[int])`: a contact with `cid in fresh_ad_ids and not _is_processed(state)` renders with `icon_custom_emoji_id=TELEGRAM_EMOJI_ID` (`libs/telegram/custom_emoji.py` = `"5195402379243071510"`) and **no sequence number**. Because `_is_processed` is now disposition-based, the badge persists until an итог is chosen (a called-without-итог fresh lead keeps the badge), then reverts to a number — intended. `fresh_ad_ids` = `BatchService.fresh_ad_ids(contacts)` — `is_ad_source(c.source) and c.ad_first_called_at is None`. Colour still comes from `contact_button_style`.

**Ordering — fresh ad leads first.** The batch build is two-step (`batch_service.py`): `assign_priority_batch(tg, BATCH_SIZE, AD_SOURCES)` (migration 010) grabs fresh ad leads first — `source = ANY(p_sources)`, `ad_first_called_at IS NULL`, `assigned_to IS NULL`, eligibility mirroring the recycle predicate, `ORDER BY id DESC` (newest interest first), `FOR UPDATE SKIP LOCKED` — then `assign_batch` fills the remaining slots with normal contacts. `resume_batch` floats already-assigned fresh ad leads to the front: `ordered = fresh_ad + rest`. So fresh ad leads sit at the top of the rendered list, newest first.

## New list

`on_new_batch` (`handlers/batch.py`): server guard — re-checks `all(_is_processed(...))` (i.e. an итог chosen for every contact) before releasing; if not, logs `new_batch_blocked` and ignores the callback (defends against double-clicks / Telegram retries). On pass → `release_and_get_batch` (releases assigned `status→new`, then hands out the next 10 from the cursor, wrapping at the end of the base). When the all-done gate passes there are no un-called `assigned` contacts left (a never-called contact has no итог → cannot be done), so the release step releases nothing — `on_new_batch` is effectively "fetch new + overwrite the Redis batch + reset call state". Exhausted base → `batch_empty()` toast.

## /start — re-render-or-build (no DB, no reconcile)

`cmd_start` (`handlers/start.py`, `@router.message(CommandStart())`): drain legacy anchor → batch-delete tracked message ids in chunks of 100 (suppress `TelegramBadRequest`/`TelegramNotFound`; `TelegramForbiddenError` propagates) → clear `current_contact_id` + `adding_contact` flags → then **re-render-or-build**:
- `get_batch(telegram_id)` returns `list[int] | None`. **Present** (the `batch` hash field exists, even an empty `[]` = "all closed" screen) → re-render only: read states via `get_batch_states`, read `batch_ad_fresh`, `build_batch_content`, `install_main`. Logs `trainee_started` with `rebuilt=False`. **No DB read, no mutation** — the batch is a stable id set; even a called-without-итог id stays.
- **Absent** (`None`; first `/start` ever, or after a hard reset) → build the first batch: `get_last_contact_id` → `load_batch` (`resume_batch` for returning, else `calc_start_position` + `get_batch`) → `persist_batch_result` → render. `BatchExhaustedError` → `empty_batch_content` (🔄 screen), logs `trainee_started_empty`. Success logs `trainee_started` with `rebuilt=True`.

`reconcile` is **removed** entirely (predicate, `BatchService.reconcile`, the `BatchFetcher` Protocol method, and the now-dead `call_marker` constructor dep on `BatchService`). Rationale: call results land via webhook and итог lands synchronously on click, so the list no longer derives from DB status; a missed result self-heals (the girl stays blue/без-итога until the trainee sets one). Detail engine → `system/batch-distribution.md`.

**Priority.** `start_router` is included FIRST in `register_all` (before tab-switch, add-contact, batch/card/disposition), and commands starting with `/` bypass `ContentFilterMiddleware` (see `system/access.md`). So `/start` is matched in any FSM state and is never blocked — the recovery path out of any stuck screen. `🔄 Обновить` is only a callback that re-renders the current message (batch reload / empty-screen retry); it deletes nothing and does not rebuild the anchor.

## Tapping a trashed contact

A batch button whose contact was trashed stays in the Redis batch list until the next batch. Tapping it → `ContactCardTemplates.contact_not_found()` popup (`Контакт удалён или не найден` / `Kontakt o'chirilgan yoki topilmadi`); the card fetch finds nothing in `contacts`. See `system/access.md`.

## Cross-links

- Colour/processed rules per result → `system/sip-cause-codes.md`.
- Distribution engine, lazy timers → `system/batch-distribution.md`.
- Disposition write path (sync DB + Redis mirror) → `system/disposition.md`.
- Redis fields and lifecycle → `system/redis-keys.md`.
