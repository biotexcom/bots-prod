# System — terminal flows (archive, return-to-queue, flight finale)

Technical twin of the `potential-terminal` skill. Source of truth: `potential/`
+ `call_bot/` code. Cross-links: `system/events-catalog.md`, `system/db-schema.md`
(trash + `available_from`), `system/card-modes.md`, `system/track-d.md` (flight).

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| Archive preconfirm + confirm + custom | `handlers/archive/archive_flow.py` (`enter_archive_flow`, `create_archive_flow_router`) |
| Auto-criteria predicates | `handlers/archive/auto_criteria.py` |
| Archive write (txn) | `services/archive_service.py::ArchiveService.archive_contact` |
| Return preconfirm + confirm | `handlers/callback/return_flow.py` |
| Return write (txn) | `services/callback_service.py::ReturnToQueueService.return_to_queue` |
| Flight finale (🟢 Улетела / ❌ Не улетела) | `handlers/track_d/fly_ok_picker.py`, `not_flown_flow.py` (see `system/track-d.md`) |
| "Попала в программу" finale | `services/finale_service.py::FinaleService.mark_joined_program`, `services/track_state/finale_preconditions.py` |
| Finality fold | `services/track_state/finality.py::compute_finality` |
| Negative-event suggestion (📋 Готовая) | `services/history_suggestion.py` (`build_negative_event_suggestion`, `find_last_negative_event`) |
| Confirm cards | `render/archive_confirm.py`, `callback_confirm.py`, `render/neg_event_line.py` |
| Templates | `templates/archive_flow.py`, `callback_flow.py` |

## Archive flow

`enter_archive_flow` (from `card.py`) → `ArchiveFlowSG.step0_suggestions`. 6-button preconfirm; `build_preconfirm_keyboard` colours each button blue when its condition holds, else red (popup via `_red_button_popup`):
- `READY` → `has_negative_event` (`build_negative_event_suggestion is not None`)
- `AGE` → `is_age_out_of_range`: `age is not None and not (18 <= age <= 38)`
- `CESAREAN` → `is_cesarean_too_many`: `cesarean_count >= 2`
- `NO_CHILDREN` → `is_no_children`: `children_count == 0`
- `CUSTOM`, `BACK` always blue.

Reason path → `reason_code` written (`archive_flow.py::_reason_code`): `READY → "negative_event"`; AGE/CESAREAN/NO_CHILDREN → `"auto_criteria"` (with `criteria_matched=[the_code]`); `[✏️ Своя]` text → `"manager_custom"`. `READY` reuses the negative-event `full_ru/full_uz`; auto-criteria use fixed `ArchiveFlowTemplates` text; custom uses the CLI-normalized text. Confirmation card (`ArchiveFlowSG.confirming`): `[✅ Да]` → `ArchiveService.archive_contact` → repost list fresh + `popup_archived`; `[❌ Нет]` → re-render preconfirm.

`ArchiveService.archive_contact` (one transaction): INSERT `CONTACT_ARCHIVED` event (payload `reason_code`, `full_ru/uz`, `criteria_matched`, `original_lang`, `normalized_by_llm`) → `mark_archived_on_conn` (status='archived', `archived_at`) → `move_to_trash` RPC (copies to `contacts_trash` preserving id, then DELETE from `contacts`; `candidate_events` survive — no CASCADE). Double-tap dedup is the DOMAIN guard `ensure_no_terminal_since_last_entry` (the partial unique index `idx_unique_contact_archived` was dropped by `potential/006`) → `FinalizationRepeatError` → `ArchiveWriteError("already archived")` → toast.

**Known-drift confirmations (design items):**
- **`doctor_reject_reused` is fictional as a written value.** The archive flow only ever writes `reason_code ∈ {negative_event, auto_criteria, manager_custom}` (`_reason_code`). `doctor_reject_reused` appears only in (a) the `ArchiveService.archive_contact` docstring's claimed set and (b) the `call_bot` label map `ArchiveHistoryTemplates._REASON_CODE_LABELS` — **no code path produces it**. Treat it as dead/legacy.
- **The `reason_code` label map is a near-dead fallback.** `call_bot/features/trainee/templates/archive.py::reason_code_label` is reached ONLY if an archive event carries no free text; every real pipeline archive writes `full_ru/uz`, so the обзвон card shows the text, not the label. Documented in its own docstring as rarely-fired.
- **Auto-criteria thresholds** match the manager spec exactly: age `<18 or >38`, caesareans `>=2`, children `==0` (`auto_criteria.py` constants `_AGE_MIN=18`, `_AGE_MAX=38`, `_CESAREAN_CAP=2`).
- **`📋 Готовая` reason** = `find_last_negative_event` (CONTACT_REJECTED wins, else latest of: `DIF_SKIPPED`, `NOT_FLOWN`, `ANALYSIS_RESULT`/`ANALYSIS_DONOR_RESULT` with `verdict=rejected`, `ACTION_CANCELLED` with reason in {not_treated, stopped_coke, period_cancelled, no_show, other_cancelled}, `CONTACT_REJECTED`).

## Return-to-queue flow

`ReturnToQueueService.return_to_queue` (one transaction): INSERT `CONTACT_RETURNED_TO_QUEUE` → `return_to_queue_fields_on_conn` sets status (HOT/WARM from the **last** `ADDED_TO_PIPELINE` disposition via `_resolve_status_from_last_added`: `wants_program`/`manually_added`→hot, `thinking`→warm, fallback hot+WARN), `assigned_to=NULL`, `assigned_at=NULL`, `available_from = business_today() + 30 days`. `available_from` lives ONLY on the `contacts` column (not the event payload). Partial unique index → `CallbackAlreadyReturned` (toast, no retry). Re-call + `🟢/💬` → new `ADDED_TO_PIPELINE` → 🆕 (cross-link `system/pipeline-overview.md` for re-entry / fresh cycle).

## Flight finale & "joined program"

Two events resolve to `FinalStatus.JOINED` in `finality.py::_FINALIZATION_MAP`: `FLOWN` (from `🟢 Улетела`, `fly_ok_picker.py`) and `CONTACT_JOINED_PROGRAM` (`FinaleService.mark_joined_program`). `❌ Не улетела` writes `NOT_FLOWN` (a negative event, NOT terminal — the card stays active for a new cycle). `compute_finality` returns the most recent finalization (reverse scan); `compute_card_mode` reads it for the in-program card (cross-link `system/card-modes.md`). `FinaleService` re-checks `compute_finale_preconditions` against fresh events before the txn (anti-staleness) + runs `ensure_no_terminal_since_last_entry` inside it (the old `idx_unique_contact_joined_program` was dropped by `potential/006`).

## Back navigation

Archive: preconfirm `[◀ Назад]` → main card; confirmation `[❌ Нет]` → preconfirm; text-input `[◀ Отмена]` → preconfirm. Return: symmetric. Every CANCEL handler carries the adjacent `StateFilter` (see `.claude/rules/handlers.md` §34) — `ArchiveFlowSG.waiting_input` + `waiting_llm_review` for the text cancel.

## Notes

- **Bug 7 — success popup fires before the repost.** `on_confirm_yes` keeps `@flags.callback_answer(pre=False)`; inside `_return_and_render` / `_archive_and_render` the write runs, then `await cb.answer(popup_returned_to_queue()/popup_archived(), show_alert=True)` + `callback_answer.disable()` fire **before** the source confirmation card is deleted and the list reposts. Why: `repost` deletes the message that owns the callback, so a *deferred* answer (the old `callback_answer.text = …` path) was silently dropped — the manager never saw the toast. Answering eagerly while the card still exists guarantees it shows. On write failure: `cb.answer(popup_save_failed_retry(), show_alert=True)` + `disable()` + return (no repost).
- `[✅ Да]` clears FSM, deletes the CLI/confirmation messages, then writes — idempotent retries. The list is reposted fresh at the chat bottom (`repost_list_fresh`) so it never sinks under a blanked CLI draft.
- A contact can be archived more than once across cycles — each archive is a separate `CONTACT_ARCHIVED` event; the обзвон card's «🗂 Ранее была в архиве (N раз)» counts them.
