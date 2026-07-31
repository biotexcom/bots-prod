# System — Redis keys (call_bot)

Engine-only — no manager twin. Source of truth: `call_bot/repositories/redis_session.py` + `redis_call_state.py`.

## Session hash — `call:session:{telegram_id}`

| Field | Type | Meaning |
|---|---|---|
| `batch` | JSON int[] | the current up-to-10 contact ids |
| `batch_ad_fresh` | JSON int[] | which of the batch are fresh ad leads (badge) |
| `last_contact_id` | int | cursor for the next batch (keyset pagination) |
| `active_tab` | `"obzvon"` / `"potential"` / `"qa"` | single source of truth for what the trainee sees (S5b) |
| `main_msg_id` | int | THE working message the bot keeps editing |
| `anchor_msg_id` | int | the inline-tab anchor message above the main (S5c) |
| `current_contact_id` | int | the card currently open (used by the webhook to decide whether to render) |
| `adding_contact` | `"1"` while the add-contact flow is active | drives the 💎/❓ red tab block |
| `last_start_msg_id` | int | the trainee's most recent `/start` message, deleted by the NEXT `/start` |
| `lang` | `"ru"` / `"uz"` | the trainee's UI language, written on every `/start`. Read when a render is made FOR him from ANOTHER manager's request (the take-and-replace repaint) — `_lang_var` is a ContextVar and would carry the requesting manager's language. Missing or unrecognised → `"ru"` |

There is NO `onboarding_step` (onboarding was removed — S5b). The old `msg_id` / `msg_ids` fields are superseded by `main_msg_id` / `anchor_msg_id` + the separate cleanup list. TTL: none (persists across restart).

## Cleanup list — `call:session:{telegram_id}:cleanup`

Append-only list (`rpush`) of every bot-sent message id, drained and batch-deleted on `/start` (`track_cleanup_msg_id` / `get_cleanup_msg_ids` / `clear_cleanup_msg_ids`).

## Call-state hash — `call:state:{telegram_id}`

Field `{contact_id}` → JSON per contact: `started_at`, `phone`, `result`, `seconds_talk`, `before_call_error`, `lang`, `cause`, **`answered`** (set by the `CALL_ANSWER` webhook → enables ✏️), **`disposition`** (`str | None` — the chosen outcome mirror; **the single source of «готово»/colour for the batch list**: `disposition is not None` ⇒ processed), **`pending_disposition`** (`str | None`, obzvon-1 §G — the outcome awaiting confirm; render re-derives the confirm card from it so it survives a re-render AND a bot restart). TTL: none. Set/cleared by: `set_calling` (clears `disposition` + `pending_disposition`) / `set_result(cause=)` / `set_error` (both carry `disposition` forward, **clear `pending_disposition`**) / `set_disposition` (sets `disposition`, clears `pending_disposition`) / `set_pending_disposition` (sets/clears `pending_disposition` only). `set_answered`/`set_disposition`/`set_pending_disposition` share the `_mutate_fields` helper. Read by `get_state` / `get_batch_states`; `pending_disposition` parsed via `call_state_view.py::pending_confirm_disposition`.

## Calling flag — `call:calling:{telegram_id}`

String `"1"`, TTL 60s — safety net for a missed webhook. Cleared by `set_result` / `set_error` / `clear_calling` or auto-expire.

## Obzvon-lock flag — `call:obzvon_lock:{telegram_id}`

String `"1"` (locked) / `"0"` (unlocked), TTL 2 days. Cache-aside memo of the obzvon discipline gate, owned by the **potential** gate service (`potential/repositories/redis_obzvon_lock.py` `RedisObzvonLock.get`/`set`; written via the `ObzvonGateReader` Protocol). The obzvon render reads it O(1) (`is_obzvon_locked`; cold cache `None` ⇒ treated as unlocked); the heavy roster fold (`recompute`) runs only on obzvon-entry / pipeline-entry / nightly. The 2-day TTL is only a safety net — the nightly Tashkent-midnight sweep rebuilds every flag, so the TTL just garbage-collects inactive trainees. Full gate engine: `docs/system/apps/potential/obzvon-gate.md`.

## Menu message id — `menu:{prefix}`

String message_id, cleaned on bot shutdown (`delete_menu`).

## Lifecycle

- **`/start`**: drain legacy anchor → batch-delete tracked ids → `clear_cleanup_msg_ids` → clear `current_contact_id` + `adding_contact` → **re-render-or-build** (no `reconcile`, no `clear_batch`): a **present** `batch` field (incl. empty `[]`) is re-rendered from Redis only (no DB); an **absent** `batch` builds the first one via `load_batch` → `persist_batch_result` → install anchor + main. The stable `batch` is never cleared on `/start`, so a called-without-outcome contact stays. See `system/batch-list.md`.
- **Deactivation**: delete tracked messages → `session.reset()` (full `unlink`) + `call_state.reset()` (full delete).
- **Calling flag**: auto-expires after 60s.
