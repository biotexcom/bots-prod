# System — disposition (post-call buttons + contact fate)

Technical twin of `ai/surfaces/qa-assistant/call/skills/call-disposition/SKILL.md`. Source of truth: `call_bot/` code.

## Disposition enum (`libs/models/enums.py::Disposition`)

`wants_program`, `thinking`, `rejected`, `wrong_gender`, `not_talked`, `no_audio`, `no_answer`, `busy`, `phone_off`, `unavailable`, `blocked`, `not_exists`, `wrong_number`, `manually_added`.

`TRASH_DISPOSITIONS = {rejected, wrong_gender, not_exists, wrong_number}`. The wrong-phone before-call path also trashes with the real `wrong_number` итог (no separate `dead_number` reason any more — see `system/calling.md`), so every "done" contact has a value from this enum and the batch-list colour/«готово» rules need no special case.

## Button sets

- **ANSWER (6):** `wants_program`, `thinking`, `rejected`, `wrong_gender`, `not_talked`, `no_audio`.
- **not-reached (7):** `no_answer`, `busy`, `phone_off`, `unavailable`, `blocked`, `not_exists`, `wrong_number`.
- `◀️ К списку` is hidden until a disposition is chosen (enforced at card level; `render_card.py`).
- Every disposition button is `style="primary"` (blue), like all card buttons — cosmetic only (`build_disposition_keyboard`, see `system/calling.md`).

## Apply path

`on_disposition` → `disposition_service.apply_disposition(...)` → RPC `SELECT call_bot.apply_disposition($1..$6)` (`contact_repo.py`). Logs `disposition_selected` with `contact_id, telegram_id, disposition, unitalk_state, unitalk_cause, seconds_talk` (`disposition_service.py:66`).

NOTE: the `disposition_mismatch` ERROR log described in the deleted `trainee/contact-funnel.md` **does not exist in code** (grep empty) — it was only ever planned. Do not document it as live.

## Redis mirror — «готово = выбран итог»

The chosen итог is the **single** definition of "done" for the batch list AND the card (`is_processed(state) = state.disposition is not None`, in `features/trainee/call_state_view.py`; see `system/batch-list.md` and "Render source of truth" below). On a successful `apply_disposition`, `_on_disposition` mirrors it into the Redis call-state blob **synchronously, before** the fire-and-forget render: `call_state.set_disposition(telegram_id, contact_id, disposition)` (`repositories/redis_call_state.py`). So both the list AND the card render «готово» + colour + итог from Redis only — no DB read in render, no race.

- On `PipelineEntryWriteError` (the `wants_program`/`thinking` transaction rolled back) the mirror is **skipped** — popup + `logger.exception`, итог not counted as done, trainee retries. No silent loss.
- Blob field discipline: `set_disposition` mutates only the `disposition` field; `set_result`/`set_error` **carry forward** the existing `disposition`; `set_calling` **clears** it (`disposition=None`) so a re-call (`show_call_after_disposition` whitelist) puts her back "in work" → blue until a new итог. The immediate post-итог render patches `call_state` (not `contact`) so the card matches what it reads.
- Wrong phone is a bot-set итог: `call_service.call` trashes with `wrong_number` and mirrors `set_disposition(..., "wrong_number")` synchronously (`system/calling.md`).

## Render source of truth (итог)

готово/итог for the обзвон card AND list come from the Redis `ContactState` ONLY, via `features/trainee/call_state_view.py` — `selected_disposition` (the card's итог accessor), `is_processed`/`button_style` (list), `show_call_after_result`/`show_call_after_disposition` (📞). The DB `contact.disposition` is the durable business record (status, pipeline, streak, analytics), never a render input. A re-call clears the Redis итог → the card reopens the disposition buttons while the DB keeps the prior итог; they re-converge when the trainee re-picks. Drift-lock: `tests/.../test_done_definition_drift.py::test_render_files_do_not_read_contact_disposition`. This closed a prod deadlock (DB итог set + Redis итог cleared on re-call → frozen list). See `system/calling.md`.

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
