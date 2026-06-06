# System — batch-list (the call list + /start)

Technical twin of `docs/call/batch-list.md`. Source of truth: `call_bot/` code.

## Screens ↔ files

| Surface | File |
|---|---|
| List render (text + keyboard + colours + 📇/badge) | `features/trainee/render_batch.py` |
| Templates (header, empty, buttons, toasts) | `features/trainee/templates/batch_list.py` |
| List/card/next-batch handlers | `features/trainee/handlers/batch.py` |
| `/start` orchestration | `features/trainee/handlers/start.py` |
| Batch service | `services/batch_service.py` |
| Redis session | `repositories/redis_session.py` |
| Redis call-state | `repositories/redis_call_state.py` |

## Render — done == disposition

`render_batch_list` → `build_batch_content` → `format_batch_text` + `build_batch_keyboard`:
- **Single "done" predicate.** `_is_processed(state)` returns **`state.disposition is not None`** — nothing else. A call result alone (ANSWER/NOANSWER/…), a system error, or a wrong-phone before-call error never marks done; only a chosen итог does. This is the one source of truth for: the header count, `contact_button_style`, the fresh-ad badge, and the `next_batch` unprocessed guard. A drift-lock (`tests/call_bot/features/trainee/test_done_definition_drift.py`) asserts it is defined exactly once and that `handlers/batch.py` has no inline duplicate.
- Header `batch_header(count=, processed=)`; `processed = sum(1 for cid in batch if _is_processed(states[cid]))`.
- `contact_button_style(state)` — explicit top-down precedence, first match wins: (1) `disposition is None` → `primary` (blue, covers not-called / calling / answered-without-итог / not-reached-without-итог / system error / SIP error); (2) `disposition in _TRASH_VALUES` → `danger` (red; `_TRASH_VALUES = frozenset(d.value for d in TRASH_DISPOSITIONS)`); (3) `result == ANSWER` → `success` (green, reached + kept); (4) else → `danger` (red, not reached + итог). Resolves reached-but-trashed deterministically → red (the trash arm wins over the ANSWER arm).
- `state.disposition` (`call_bot/models/call_state.py`) is a `str | None` mirror of the chosen итог, stored in the Redis call-state blob; render reads colour/done from Redis only, never the DB. Write path → `system/disposition.md`.

## Contact icon (📇) + fresh-ad-lead badge + ordering

`build_batch_keyboard(..., fresh_ad_ids: frozenset[int])` emits one button per contact, 5 per row. Running sequence numbers are **gone** — there are exactly two icon cases:
- a contact with `cid in fresh_ad_ids and not _is_processed(state)` → `text=" "` + `icon_custom_emoji_id=TELEGRAM_EMOJI_ID` (`libs/telegram/custom_emoji.py` = `"5195402379243071510"`), the fresh-ad badge;
- every other contact → `text="\U0001f4c7"` (📇), no custom emoji.

Because `_is_processed` is disposition-based, the badge persists until an итог is chosen (a called-without-итог fresh lead keeps the badge), then reverts to the 📇 card icon — intended. A fresh ad lead that has been called at least once (`ad_first_called_at` set) is excluded from `fresh_ad_ids` → renders 📇. `fresh_ad_ids` = `BatchService.fresh_ad_ids(contacts)` — `is_ad_source(c.source) and c.ad_first_called_at is None`. Colour still comes from `contact_button_style`; the icon never changes with colour. Tests: `test_render_batch_icon_and_button.py`, `test_badge_keyboard.py`.

**Ordering — fresh ad leads first.** The batch build is two-step (`batch_service.py`): `assign_priority_batch(tg, BATCH_SIZE, AD_SOURCES)` (migration 010) grabs fresh ad leads first — `source = ANY(p_sources)`, `ad_first_called_at IS NULL`, `assigned_to IS NULL`, eligibility mirroring the recycle predicate, `ORDER BY id DESC` (newest interest first), `FOR UPDATE SKIP LOCKED` — then `assign_batch` fills the remaining slots with normal contacts. `resume_batch` floats already-assigned fresh ad leads to the front: `ordered = fresh_ad + rest`. So fresh ad leads sit at the top of the rendered list, newest first.

## Single next_batch button — one handler, three branches

The two former buttons (`new_batch` shown only when all-done, `refresh_batch` shown only on the empty screen) are merged into **one** `next_batch` action, rendered **always** at the bottom of the list (populated path in `build_batch_keyboard`, empty path in `empty_batch_content`), label `btn_new_batch()` (`🔄 Новый список`), `style="primary"`.

`handle_next_batch` (`handlers/batch.py`, extracted module-level for direct test; the registered `on_next_batch` is a thin `@inject` wrapper) dispatches on the Redis batch state and emits `next_batch_started` then exactly one `next_batch_completed` with a `branch`:
- **unprocessed** — `batch` non-empty and `not all(_is_processed(...))` → `callback_answer.text = must_process_all_first()` (`⚠️ Сначала обработай все контакты`), no mutation, `branch="blocked_unprocessed"`. (This is the old `new_batch` server guard, now surfaced as a toast instead of a silent return.)
- **all processed** (`is_release = bool(batch)`) → `release_and_get_batch` (releases assigned `status→new`, hands out the next 10 from the cursor), `call_state.reset`, persist + render, `branch="released_new"`. When the all-done gate passes there are no un-called `assigned` contacts left, so the release step releases nothing — effectively "fetch new + overwrite the Redis batch + reset call state".
- **empty** (`batch` empty) → `load_batch`; on `BatchExhaustedError` → `batch_empty()` toast + `branch="still_empty"`; else persist + render (no `call_state.reset`), `branch="loaded"`.

Both branches re-render via `render_batch_list` only when `main_msg_id is not None`. Drift-lock for both flow events + branch labels: `tests/call_bot/services/test_next_batch_logging.py`. The removed `new_batch`/`refresh_batch` callback data on a stale (pre-deploy) keyboard simply matches no handler → harmless no-op (`CallbackAnswerMiddleware(pre=True)` still answers); `/start` re-renders with the single button.

## /start — re-render-or-build (no DB, no reconcile)

`cmd_start` (`handlers/start.py`, `@router.message(CommandStart())`): drain legacy anchor → batch-delete tracked message ids in chunks of 100 (suppress `TelegramBadRequest`/`TelegramNotFound`; `TelegramForbiddenError` propagates) → clear `current_contact_id` + `adding_contact` flags → then **re-render-or-build**:
- `get_batch(telegram_id)` returns `list[int] | None`. **Present** (the `batch` hash field exists, even an empty `[]` = "all closed" screen) → re-render only: read states via `get_batch_states`, read `batch_ad_fresh`, `build_batch_content`, `install_main`. Logs `trainee_started` with `rebuilt=False`. **No DB read, no mutation** — the batch is a stable id set; even a called-without-итог id stays.
- **Absent** (`None`; first `/start` ever, or after a hard reset) → build the first batch: `get_last_contact_id` → `load_batch` (`resume_batch` for returning, else `calc_start_position` + `get_batch`) → `persist_batch_result` → render. `BatchExhaustedError` → `empty_batch_content` (🔄 screen), logs `trainee_started_empty`. Success logs `trainee_started` with `rebuilt=True`.

`reconcile` is **removed** entirely (predicate, `BatchService.reconcile`, the `BatchFetcher` Protocol method, and the now-dead `call_marker` constructor dep on `BatchService`). Rationale: call results land via webhook and итог lands synchronously on click, so the list no longer derives from DB status; a missed result self-heals (the girl stays blue/без-итога until the trainee sets one). Detail engine → `system/batch-distribution.md`.

**Priority.** `start_router` is included FIRST in `register_all` (before tab-switch, add-contact, batch/card/disposition), and commands starting with `/` bypass `ContentFilterMiddleware` (see `system/access.md`). So `/start` is matched in any FSM state and is never blocked — the recovery path out of any stuck screen. The empty-screen retry is now the same single `next_batch` callback (no separate batch-level refresh button); it re-renders the current message and does not rebuild the anchor. (The in-call card `🔄 Обновить` refresh button is a different surface — see `system/refresh.md`.)

## Tapping a trashed contact

A batch button whose contact was trashed stays in the Redis batch list until the next batch. Tapping it → `ContactCardTemplates.contact_not_found()` popup (`Контакт удалён или не найден` / `Kontakt o'chirilgan yoki topilmadi`); the card fetch finds nothing in `contacts`. See `system/access.md`.

## Cross-links

- Colour/processed rules per result → `system/sip-cause-codes.md`.
- Distribution engine, lazy timers → `system/batch-distribution.md`.
- Disposition write path (sync DB + Redis mirror) → `system/disposition.md`.
- Redis fields and lifecycle → `system/redis-keys.md`.
