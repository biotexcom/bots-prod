# Redis Keys — call_bot

## Session Hash

| Key | Format | Fields | TTL | Cleanup |
|-----|--------|--------|-----|---------|
| `call:session:{telegram_id}` | hash | `batch` (JSON int[]), `last_contact_id` (int), `msg_id` (int), `onboarding_step` (int), `msg_ids` (JSON int[]) | none | `/start` (partial), deactivation (full) |

## Call State Hash

| Key | Format | Fields | TTL | Cleanup |
|-----|--------|--------|-----|---------|
| `call:state:{telegram_id}` | hash | `{contact_id}` → JSON: result, seconds_talk, phone, started_at, before_call_error, lang, cause | none | deactivation (full) |

## Calling Flag

| Key | Format | Value | TTL | Cleanup |
|-----|--------|-------|-----|---------|
| `call:calling:{telegram_id}` | string | `"1"` | 60s | auto-expire, `set_result()`/`set_error()`/`clear_calling()` |

## Menu Message ID

| Key | Format | Value | TTL | Cleanup |
|-----|--------|-------|-----|---------|
| `menu:{prefix}` | string | message_id | none | bot shutdown (`delete_menu`) |

## Lifecycle
- **`/start`**: delete tracked messages → reconcile → `reset_keep_cursor` (clears batch, msg_id, onboarding_step; preserves last_contact_id, msg_ids)
- **Deactivation**: delete tracked messages → `session.reset()` (full delete) + `call_state.reset()` (full delete)
- **Calling flag**: auto-expires after 60s (safety net for missed webhooks)
