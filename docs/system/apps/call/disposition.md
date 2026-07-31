# System — disposition (post-call buttons + contact fate)

Technical twin of `ai/surfaces/qa-assistant/call/skills/call-disposition/SKILL.md`. Source of truth: `call_bot/` code.

## Disposition enum (`libs/models/enums.py::Disposition`)

`wants_program`, `thinking`, `rejected`, `wrong_gender`, `not_talked`, `no_audio`, `no_answer`, `busy`, `phone_off`, `unavailable`, `blocked`, `not_exists`, `wrong_number`, `manually_added`.

**LEGACY (obzvon-1, 2026-07):** `busy` / `phone_off` / `unavailable` are no longer written from the UI after the not-reached 7→4 merge (the merged button reuses `no_answer`). They **stay in the enum** — old DB rows/analytics carry them, and `NOT_REACHED_DISPOSITIONS` / `STREAK_DISPOSITIONS` still classify them (backward-read). A stale cached keyboard emitting one still applies correctly. Comment in `libs/models/enums.py::Disposition`.

`TRASH_DISPOSITIONS = {rejected, wrong_gender, not_exists, wrong_number}`. The wrong-phone before-call path also trashes with the real `wrong_number` outcome (no separate `dead_number` reason any more — see `system/calling.md`), so every "done" contact has a value from this enum and the batch-list colour/«готово» rules need no special case.

## Button sets

- **ANSWER (6):** `wants_program`, `thinking`, `rejected`, `wrong_gender`, `not_talked`, `no_audio`.
- **not-reached (4):** `no_answer`, `blocked`, `not_exists`, `wrong_number` (obzvon-1 7→4 merge; order pinned in `render_card.py::_NOT_REACHED_BUTTONS`). The merged `no_answer` button is relabelled RU «📵 Не дозвонилась» / UZ «📵 Bog'lana olmadi» — that label is also the «Выбранный статус:» text via the shared `_SELECTED_TEXT` map.
- A bold **state header** sits above the buttons (obzvon-1 §F): not-reached → RU «📞 Не дозвонилась — выберите причину» / UZ «📞 Bog'lana olmadi — sababni tanlang»; answered → RU «✅ Дозвонилась (N сек)» / UZ «✅ Javob berdi (N sek)» (`contact_card.py::header_not_reached`/`header_answered`, HTML `<b>`). It **replaces** the plain result line in the buttons state; State-2 (outcome chosen) keeps the «Результат звонка:» section.
- `◀️ К списку` is hidden until a disposition is chosen (enforced at card level; `render_card.py`).
- Every disposition button is `style="primary"` (blue), like all card buttons — cosmetic only (`build_disposition_keyboard`, see `system/calling.md`).

## Confirm step (obzvon-1 §G) — outcome applied only on ✅

Since obzvon-1 an outcome is **not** applied on the first tap. The itog buttons emit `action="disp_ask"` (was `disposition`); the ✅ button re-uses the existing `action="disposition"` apply path unchanged (sole remaining production emitter of `action="disposition"` = `render_card.py::_build_confirm_keyboard`).

Flow (`handlers/disposition.py`):
1. **`_on_disp_ask`** (`F.action == "disp_ask"`) — fetch card data (`except* ContactNotFoundError` → early return), `call_state.set_pending_disposition(tid, cid, value)`, `logger.info("disposition_confirm_shown")`, fire-and-forget render of the patched blob. **Zero DB writes** (partial-flow safety).
2. **Confirm card** — derived from the blob so any re-render (duplicate webhook, `/start`, restart) redraws it: bold `«label»?` (`DispositionTemplates.confirm_question`, reuses the button label) over `[✅ Да | 🗑 Да, в корзину]` (🗑 iff `confirm_disposition in TRASH_DISPOSITIONS`) and `[◀ Нет]` — all `style="primary"` (`_build_confirm_keyboard`). Render branch: `format_card_text` reads `pending_confirm_disposition(call_state)` at the top of the non-system-error block and returns `CardFlags(confirm_disposition=…, show_disposition=False, show_back=False)`.
3. **✅ / 🗑** → existing `on_disposition` → `apply_disposition` (+ `set_disposition`, which clears pending). **◀ Нет** → `_on_disp_back` (`F.action == "disp_back"`) → `set_pending_disposition(tid, cid, None)` + `logger.info("disposition_confirm_cancelled")` + re-render buttons.

Accepted edges (design §5): a duplicate/late `CALL_END` during confirm calls `set_result`, which clears pending → the confirm drops back to the buttons card (safe, re-tappable). A stale pre-deploy keyboard emitting `action="disposition"` directly applies once without confirm (self-heals on next render) — this is why the LEGACY trio stays in the enum. A corrupt `pending_disposition` self-heals to the buttons card via the same defensive `Disposition(raw)`/`ValueError→None` parse as `selected_disposition` (`_parse_disposition`). Callback budget: `trainee:disp_ask:{id}:{value}` ≈ 38 bytes ≤ 64.

## Apply path

`on_disposition` (now the confirm-✅ handler) → `disposition_service.apply_disposition(...)` → RPC `SELECT call_bot.apply_disposition($1..$6)` (`contact_repo.py`). Logs `disposition_selected` with `contact_id, telegram_id, disposition, unitalk_state, unitalk_cause, seconds_talk` (`disposition_service.py:66`).

NOTE: the `disposition_mismatch` ERROR log described in the deleted `trainee/contact-funnel.md` **does not exist in code** (grep empty) — it was only ever planned. Do not document it as live.

## Redis mirror — «готово = выбран итог»

The chosen outcome is the **single** definition of "done" for the batch list AND the card (`is_processed(state) = state.disposition is not None`, in `features/trainee/call_state_view.py`; see `system/batch-list.md` and "Render source of truth" below). On a successful `apply_disposition`, `_on_disposition` mirrors it into the Redis call-state blob **synchronously, before** the fire-and-forget render: `call_state.set_disposition(telegram_id, contact_id, disposition)` (`repositories/redis_call_state.py`). So both the list AND the card render «готово» + colour + outcome from Redis only — no DB read in render, no race.

- On `PipelineEntryWriteError` (the `wants_program`/`thinking` transaction rolled back) the mirror is **skipped** — popup + `logger.exception`, outcome not counted as done, trainee retries. No silent loss.
- Blob field discipline: `set_disposition` mutates `disposition` **and clears `pending_disposition`** (confirm consumed); `set_result`/`set_error` **carry forward** the existing `disposition` but **clear `pending_disposition`** (a fresh result drops a stale confirm); `set_calling` **clears** both `disposition` and `pending_disposition` so a re-call (`show_call_after_disposition` whitelist) puts her back "in work" → blue until a new outcome. `set_answered` / `set_disposition` / `set_pending_disposition` share the extracted `_mutate_fields` helper (read blob → update fields → save). The immediate post-outcome render patches `call_state` (not `contact`) so the card matches what it reads.
- `pending_disposition` (`str | None`) is the outcome awaiting confirm (obzvon-1 §G) — see `system/redis-keys.md`. Read by `get_state`/`get_batch_states`; parsed via `pending_confirm_disposition` (`call_state_view.py`). Restart-safe: the blob lives in Redis, so the next render re-reads it.
- Wrong phone is a bot-set outcome: `call_service.call` trashes with `wrong_number` and mirrors `set_disposition(..., "wrong_number")` synchronously (`system/calling.md`).

## Render source of truth (outcome)

done/outcome for the call-list card AND list come from the Redis `ContactState` ONLY, via `features/trainee/call_state_view.py` — `selected_disposition` (the card's outcome accessor), `is_processed`/`button_style` (list), `show_call_after_result`/`show_call_after_disposition` (📞). The DB `contact.disposition` is the durable business record (status, pipeline, streak, analytics), never a render input. A re-call clears the Redis outcome → the card reopens the disposition buttons while the DB keeps the prior outcome; they re-converge when the trainee re-picks. Drift-lock: `tests/.../test_done_definition_drift.py::test_render_files_do_not_read_contact_disposition`. This closed a prod deadlock (DB outcome set + Redis outcome cleared on re-call → frozen list). See `system/calling.md`.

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

`noanswer_streak`: +1 on `no_answer`/`busy`/`phone_off`/`unavailable`; reset to 0 on any ANSWER disposition and on every `assign_batch` recycle. It is **dead metadata** — it never triggers anything. Migration 015 removed the old `>= 5 → status='archived'` auto-archive arm from `apply_disposition` (the status is now always `p_status`), so a woman who keeps missing simply stays in the call-list rotation and recycles by her missed-call `disposition`. No new `status='archived'` rows are produced by the calling flow. (The the potential pipeline manual "вне программы" archive is a separate path: `move_to_trash` + a `contact_archived` event → `contacts_trash`; unaffected.) Dropping the column / the `p_increment_streak` param is deliberately deferred. See `system/batch-distribution.md`.

## Atomic failure

`wants_program` / `thinking` write the pipeline-entry event + status in one transaction. On failure → popup (`show_alert=True`) `pipeline_error()` (`Что-то пошло не так, попробуйте позже. Менеджер уведомлён.`); nothing is half-committed.

## Dead code (audit §2.3)

`DispositionTemplates.sheets_created()`, `no_email_alert()`, `sheets_potential_icon()`, `_SHEETS_POTENTIAL_ICON` — Google Sheets removed (S1a); methods remain with no live callers.

## Files

`features/trainee/handlers/disposition.py` (`_on_disposition`/`_on_disp_ask`/`_on_disp_back`), `features/trainee/render_card.py` (`format_card_text`, `build_card_keyboard`, `build_disposition_keyboard`, `_build_confirm_keyboard`, `_NOT_REACHED_BUTTONS`), `features/trainee/call_state_view.py` (`selected_disposition`, `pending_confirm_disposition`, `_parse_disposition`), `features/trainee/templates/disposition.py` (buttons + `confirm_question`/`btn_confirm_*`), `features/trainee/templates/contact_card.py` (`header_*`), `models/call_state.py` (`pending_disposition`), `models/render_flags.py` (`confirm_disposition`), `repositories/redis_call_state.py` (`set_pending_disposition`, `_mutate_fields`), `services/disposition_service.py`, `features/trainee/templates/archive.py`, `repositories/contact_repo.py` (`apply_disposition`, `move_to_trash`), `libs/models/enums.py`. Cross-link `system/batch-distribution.md`, `system/calling.md`, `system/redis-keys.md`, `system/sip-cause-codes.md`.
