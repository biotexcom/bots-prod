# System — Redis keys (Потенциальные)

Technical reference for the Redis state the Потенциальные tab uses. Source of
truth: `potential/repositories/redis_potential_session.py` +
`potential/providers/potential_session.py`. Cross-links: `system/list.md`
(return-to-list state), `docs/system/apps/call/redis-keys.md` (the shared trainee key).

## `pot:session:{tid}` — per-trainee UI state (Hash)

`RedisPotentialSession`. One hash per trainee telegram id. **TTL 30 days,
refreshed on every `save_ui_state` write** (`expire` in the same pipeline).

| Field | Meaning |
|---|---|
| `page` | current list page (int as string; `0`/absent → treated as 1) |
| `filter` | active filter category value, or `""` (none) |
| `opened_contact_id` | the card currently open, or `""` (on the list) |
| `search_query` | active search text, or `""` |
| `sub_filter` | active sub-filter value, or `""` |
| `current_screen` | `"card"` / `""` — coarse screen marker |

`PotentialUIState` is the parsed `TypedDict`; empty strings parse back to
`None`/`0`. Written via `save_ui_state` (HSET mapping + EXPIRE, non-transactional
pipeline). `set_current_screen` writes just the one field.

**Two-store split (do NOT collapse — `.claude/rules/handlers.md` §35):**
`opened_contact_id` here is the per-card-view scratch (written on `PotListOpen`,
cleared on `BACK_TO_LIST` / deactivation); the FSM `state.data["contact_id"]` is
the per-flow scratch wiped by every `state.clear()`. Card action handlers MUST
read `opened_contact_id` from this hash, never from FSM.

## `call:session:{tid}` — shared trainee key (read-through)

The single main message id lives on the **обзвон** trainee key, not here.
`get_handler_state` reads `main_msg_id` from `call:session:{tid}` AND the
`pot:session:{tid}` hash in one pipeline (one round-trip). `save_main_msg_id`
writes that shared field (written, not imported, to keep the potential→call_bot
boundary intact — it is the very key обзвон already owns).

## `call:session:{tid}:cleanup` — /start delete list (List)

`track_cleanup_msg_id` RPUSHes bot-sent message ids onto the shared cleanup LIST
that `/start` drains (batch-delete). Same list обзвон uses.

## Lifecycle

- Written on every list navigation / card open (`save_ui_state`), refreshing the 30-day TTL.
- `unlink(tid)` fully removes `pot:session:{tid}` on the deactivation procedure.
- No `@stamina.retry` — local Docker Redis relies on redis-py's built-in reconnection (`.claude/rules/error-handling.md` §4).

## Note

The folded-list **cache** (`ListRowCache`) is in-process memory (15s TTL), NOT
Redis — see `system/list.md`. Only the UI-state hash above is persisted in Redis.
