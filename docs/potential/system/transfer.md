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
1. Resolve the target via `ManagerAuthChecker.get_by_telegram_id`; missing → `ValueError` + `reassign_target_not_found` WARN (the screen also pre-filters to active managers, so this is the race guard).
2. One transaction: `UPDATE call_bot.contacts SET assigned_to = $to WHERE id = $contact` + INSERT `contact_reassigned` event, `payload = {"to_manager_id", "to_manager_name"}`, `created_by = from_manager_id`.
3. Invalidate the list cache for BOTH managers (`ListRowCache.invalidate(from)` + `invalidate(to)`) so each sees the move on next list read (see `system/list.md`).
4. Returns the target's pseudonym for the toast.

The manager list = all active trainee managers except the current one (resolved in `transfer_flow.py`); buttons are 2-per-row, the odd one shares the `[◀ Назад]` row. No confirmation step — one tap commits; `[◀ Назад]` edits back to the main card with no change. Visible in every card mode, including in-program.

## Notes

- The reassign is a plain column update + event; it does NOT touch `pipeline_added_at`, status, or any track state — the candidate simply changes owner. Her full event history stays intact, so the new owner's card folds identically.
- `contact_reassigned` is NOT in the finalization map (`system/terminal.md`) — a transfer is not a pipeline exit.
