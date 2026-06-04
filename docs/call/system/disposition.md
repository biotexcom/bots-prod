# System — disposition (post-call buttons + contact fate)

Technical twin of `docs/call/disposition.md`. Source of truth: `call_bot/` code.

## Disposition enum (`libs/models/enums.py::Disposition`)

`wants_program`, `thinking`, `rejected`, `wrong_gender`, `not_talked`, `no_audio`, `no_answer`, `busy`, `phone_off`, `unavailable`, `blocked`, `not_exists`, `wrong_number`, `manually_added`.

`TRASH_DISPOSITIONS = {rejected, wrong_gender, not_exists, wrong_number}` (plus the before-call `dead_number`).

## Button sets

- **ANSWER (6):** `wants_program`, `thinking`, `rejected`, `wrong_gender`, `not_talked`, `no_audio`.
- **not-reached (7):** `no_answer`, `busy`, `phone_off`, `unavailable`, `blocked`, `not_exists`, `wrong_number`.
- `◀️ К списку` is hidden until a disposition is chosen (enforced at card level; `render_card.py`).

## Apply path

`on_disposition` → `disposition_service.apply_disposition(...)` → RPC `SELECT call_bot.apply_disposition($1..$6)` (`contact_repo.py`). Logs `disposition_selected` with `contact_id, telegram_id, disposition, unitalk_state, unitalk_cause, seconds_talk` (`disposition_service.py:66`).

NOTE: the `disposition_mismatch` ERROR log described in the deleted `trainee/contact-funnel.md` **does not exist in code** (grep empty) — it was only ever planned. Do not document it as live.

## Fate rules

| Disposition | Status / target | Timer return | streak |
|---|---|---|---|
| `wants_program` | `hot`, pinned (`assigned_to` kept) | never | reset to 0 |
| `thinking` | `warm`, pinned | never | reset to 0 |
| `rejected` / `wrong_gender` / `not_exists` / `wrong_number` | `move_to_trash` (`call_bot.move_to_trash($1,$2,$3)`) | never | — |
| `not_talked` / `no_audio` | `called` | 1 day | — |
| `no_answer` / `busy` / `phone_off` / `unavailable` | `called` | 3 days | +1 |
| `blocked` | `blocked` | 30 days | no |
| `manually_added` | `assigned`/`hot`, pinned, never queued | — | — |

`noanswer_streak`: +1 on `no_answer`/`busy`/`phone_off`/`unavailable`; reset to 0 on any ANSWER disposition and on every `assign_batch` recycle. It is **dead metadata** — it never triggers anything. Migration 015 removed the old `>= 5 → status='archived'` auto-archive arm from `apply_disposition` (the status is now always `p_status`), so a woman who keeps missing simply stays in the обзвон rotation and recycles by her missed-call `disposition`. No new `status='archived'` rows are produced by the calling flow. (The потенциальные manual "вне программы" archive is a separate path: `move_to_trash` + a `contact_archived` event → `contacts_trash`; unaffected.) Dropping the column / the `p_increment_streak` param is deliberately deferred. See `system/batch-distribution.md`.

## Atomic failure

`wants_program` / `thinking` write the pipeline-entry event + status in one transaction. On failure → popup (`show_alert=True`) `pipeline_error()` (`Что-то пошло не так, попробуйте позже. Менеджер уведомлён.`); nothing is half-committed.

## Dead code (audit §2.3)

`DispositionTemplates.sheets_created()`, `no_email_alert()`, `sheets_potential_icon()`, `_SHEETS_POTENTIAL_ICON` — Google Sheets removed (S1a); methods remain with no live callers.

## Files

`features/trainee/handlers/disposition.py`, `services/disposition_service.py`, `features/trainee/templates/disposition.py`, `features/trainee/templates/archive.py`, `repositories/contact_repo.py` (`apply_disposition`, `move_to_trash`), `libs/models/enums.py`. Cross-link `system/batch-distribution.md`, `system/calling.md`.
