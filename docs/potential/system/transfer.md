# Transfer contact — system spec

Technical reference for the manager spec `docs/potential/transfer.md`.

## Event

On a transfer, exactly one event is written:
- `candidate_events`: `event_type = "contact_reassigned"`, `payload = {"to_manager_id": N, "to_manager_name": "..."}`, `created_by = current manager telegram_id`.
