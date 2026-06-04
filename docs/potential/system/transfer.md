# System — transfer (Передать)

Technical twin of `potential-transfer`. Source of truth: `potential/` code.
Cross-links: `system/list.md` (cache invalidation), `system/events-catalog.md`.

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| `[🔄 Передать]` manager-list screen + tap | `handlers/transfer_flow.py` |
| Reassign write | `services/reassign_service.py::ReassignService.reassign` |
| Templates | `templates/transfer.py` |

## Behaviour

`reassign(contact_id, from_manager_id, to_manager_id)`:
1. Resolve the target via `ManagerAuthChecker.get_by_telegram_id`; missing → `ReassignTargetMissingError` (UserError) + `reassign_target_not_found` WARN (the screen pre-filters to active managers, so this is the deactivated-mid-flight race guard).
2. One transaction: `UPDATE call_bot.contacts SET assigned_to = $to WHERE id = $contact` + INSERT `contact_reassigned` event, `payload = {"to_manager_id", "to_manager_name"}`, `created_by = from_manager_id`. Any `asyncpg.PostgresError` / `InterfaceError` is caught at the outer boundary and re-raised as `ReassignWriteError` (InfraError) — same pattern as `ArchiveWriteError`.
3. Invalidate the list cache for BOTH managers (`ListRowCache.invalidate(from)` + `invalidate(to)`) so each sees the move on next list read (see `system/list.md`).
4. Returns the target's pseudonym for the toast.

The manager list = all active trainee managers except the current one (resolved in `transfer_flow.py`); buttons are 2-per-row, the odd one shares the `[◀ Назад]` row. No confirmation step — one tap commits; `[◀ Назад]` edits back to the main card with no change. Visible in every card mode, including in-program.

## Error sites (`handlers/transfer_flow.py::handle_transfer_cb`)

Module-level `handle_transfer_cb` (delegated to from the `@inject` `on_transfer_cb` wrapper) has three failure popups + a re-render helper `_rerender_main_card` (also used by the `[◀ Назад]` branch):

| Site | Condition | Popup | Re-render | Log |
|---|---|---|---|---|
| no-others | `show_transfer_screen` finds no OTHER active manager | `no_managers()` | no | — |
| stale session | `opened_contact_id is None` | `transfer_failed()` | no (no contact_id) | `pot_transfer_no_opened_contact` WARN |
| target missing | `reassign` → `ReassignTargetMissingError` | `transfer_failed()` | yes (contact still owned) | `transfer_target_missing` WARN |
| write failed | `reassign` → `ReassignWriteError` | `transfer_failed()` | yes | `transfer_failed` EXCEPTION → error topic |
| unexpected bug | any other exception | (middleware generic) | — | propagates → `TelegramErrorMiddleware` → error topic |

The `except` catches ONLY the two domain types; genuine bugs are never masked as "transfer failed".

## Notes

- The reassign is a plain column update + event; it does NOT touch `pipeline_added_at`, status, or any track state — the candidate simply changes owner. Her full event history stays intact, so the new owner's card folds identically.
- `contact_reassigned` is NOT in the finalization map (`system/terminal.md`) — a transfer is not a pipeline exit.
