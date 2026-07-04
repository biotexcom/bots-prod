# Producer dialog — the buttonless brain-conducted 🧪 surface (1c)

The manager sends a girl to a lab through a FREE-TEXT dialog with the
`manager-operator` brain (surface `MANAGER_ANALYSES`). The old program-choice
screen and analyses calendar are DELETED; the brain collects program +
passport + date in conversation and dispatches via MCP tools. CODE keeps the
deterministic frame described here.

## Files
- Engine: `libs/flows/brain_dialog.py` (six lab-ready seams; consumed in 1d by
  the lab too) + `libs/flows/dialog_collapse.py` (the standing dialog ending).
- Adapter: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py`.
- Dispatch: `.../track_b/submenu_handler.py::on_analyses_stage` — EMPTY/CLOSED
  → `enter_producer_dialog` (ACTIVE keeps the waiting sub-card; the manual
  🟢/📅/❌ flows stay until 1d).
- Tools: `apps/potential/mcp_producer_tools.py` (`search_identity`,
  `link_by_passport`, `send_to_lab`, `set_switch_program`) — registered by the
  `ProducerProvider` import; surface-gated to `MANAGER_ANALYSES`.
- Brain rules: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md`
  + the shared `ai/common/rules/conductor.md` / `dialog-output.md` (attached
  via `SurfaceConfig.common` on BOTH normalizer surfaces + the lab operator).

## Flow
1. **Entry** (`enter_producer_dialog`): `leave_claude_surface` catch-all →
   FSM `{contact_id, entry_msg_id, dialog_msg_ids=[entry], last_file_id=None,
   first_turn_done=False, flow_run_id}` → state `BrainDialogSG.in_dialog` →
   the card message is edited into `build_subcard_header` + bold
   «Напиши, что сделать, или задай мне вопрос» + single `[◀ Назад]`.
2. **Turn** (`on_dialog_input`, states `in_dialog`): the manager's message id
   joins `dialog_msg_ids` FIRST. Photo/document → C20 capture (download →
   `FileCaptureService.capture(source=MANAGER)`), `last_file_id` updated,
   INPUT becomes `[файл получен: photo|document] <caption>`; capture failure →
   `producer_capture_failed` (ERROR → topic) + banner, the turn is NOT sent.
   First turn prompt = `ROLE: producer` + `HISTORY:` (advisor context; DB blip
   degrades to empty) + `STATE:`/`LABS:` (active `lab_partners` rows) +
   `TODAY:` + `INPUT:`; later turns send `INPUT:` only (SDK session memory).
   `feed_input` first strips every EARLIER keyboard in the ledger (the
   normalizer's strip-then-think pattern — a typed correction retires the
   previous confirm's live [✅]), moves `in_dialog → normalizing`
   (content-blocked busy window) and streams via `run_once`.
3. **Reply** (engine): `[[CONFIRM]]` as the LAST non-empty line (structural
   check, never regex) → body + `[✅ Подтверждаю][✏️ Исправить] / [◀ Отмена]`;
   a marker-only reply falls back to the bare confirm question (never an
   empty message). Otherwise single `[◀ Отмена]`. Errors classify →
   `log_claude_error` → banner (fatal categories get Cancel only). The reply/
   banner is sent and its ids recorded WHILE still content-blocked, THEN input
   reopens (no id-append race); a send failure is caught by the last-resort
   guard which reopens input — the manager is never stranded busy.
4. **✅** (`on_confirm`): C7 snapshot via
   `services/producer_outcome.py::ProducerOutcomeService.take_snapshot` (max
   `candidate_events` id · `program_type` · max passport id — one service so
   the handler stays ≤ 5 DI deps, handlers.md §2) → `confirm_turn` sets
   `committing`, sends one `CONFIRMED` turn, then `outcome(contact_id, snap)`
   re-reads the arms. Outcome present → `on_success`: fresh card +
   `collapse_dialog` (edit last bot msg into the main card; dead edit → repost
   via `repost_main_card_fresh`; delete the rest; `session.save_main_msg_id`)
   + `state.clear()` (no post-outcome toast — see the ✅-toast rule below).
   Outcome absent →
   `brain_dialog_outcome_missing` (ERROR → topic) + banner + back to
   `in_dialog`. On a transport error the snapshot is STILL checked first — a
   tool may have committed before the stream died (no false banner). A broken
   `on_success` AFTER a verified outcome (fetch/collapse/Redis failure) does
   NOT show the failure banner (it would invite a duplicating re-✅): the
   engine logs `brain_dialog_success_render_failed` (ERROR), sends
   «✅ Сохранено, но экран не обновился — откройте карточку заново» and ends
   the dialog (`state.clear()`).
5. **✏️** strips buttons only (typed input is already open — the parent
   `on_edit` short-circuits for `in_dialog`). **◀** deletes `dialog_msg_ids`
   EXCLUDING the entry anchor, re-renders the track-B submenu onto it,
   `state.set_state(None)`, `leave_claude_surface`.

## Tool seatbelts (CODE, deterministic — the brain only judges)
The MCP `input_schema` enums are ADVISORY (the SDK never enforces them) —
every closed set / date arg is re-validated in code and refuses with an
`error:` result instead of crashing: `program` against `_PROGRAMS` (derived
from the `LabLinkProgram` Literal — drift-locked to both app enums),
`doc_type` against `passport_repo.DOC_TYPES`, `appointment_date`/`dob` must be
ISO (a PRESENT-but-garbage `dob` refuses — silently saving `dob=NULL` would
weaken the donor gate and the identity DOB arm).
- `send_to_lab`: ① fold `analyses.kind is ACTIVE` → `refused:` (idempotency;
  `is_retake` = fold was CLOSED_*); ② the passport row must exist AND belong
  to this contact (ownership — a stale passport_id never dispatches another
  girl's passport); donor programs are blocked by a 🥼🥼 donor rejection
  (deterministic B10 gate, `is_donor_rejected`) and verify age (passport DOB
  via `libs.models.age.age_from_dob` at `business_today()`, else anketa age;
  > 31 or unverifiable → refuse); ③ the lab must be an active `lab_partners`
  row; a lab added after boot raises the DISTINCT `LabNotLoadedError` from
  `SendService` BEFORE any insert → clean "restart required" refusal, while a
  deep `KeyError` from the post-commit snapshot/board path propagates to
  `mcp_tool_crashed` with its traceback (never misdiagnosed). Then
  `LabDispatcher.create_send` (the `libs/lab_link` port) + the `SENT_TO_LAB`
  event (payload: send_id, lab_id, program, appointment_date, is_retake,
  passport_id, full_ru, full_uz, note_uz); an event-write failure AFTER the
  committed send returns success + pages the topic
  (`producer_tool_send_event_write_failed`) — never a retry duplicate; finally
  the dispatched program is persisted via `ProgramTypeSetter` when it differs
  from the stored one.
- `link_by_passport`: `ctx.file_id` is CODE-supplied (FSM `last_file_id`) —
  absent → «resend the photo» result; ALL args incl. `linked_contact_id` +
  `dob` are validated BEFORE the transaction; a missing `files` row for
  `ctx.file_id` logs `producer_link_passport_file_row_missing` (WARNING) and
  proceeds. `PassportApplyService.apply` (passport row + contact name/DOB in
  ONE transaction; a dob-less re-read NEVER wipes an existing DOB —
  `COALESCE`; `verify_mrz` non-blocking) + `CONTACT_LINK_SUSPECTED` when
  `linked_contact_id` is passed. `PassportRepository.insert` re-validates
  `doc_type` fail-loud (one bad row would brick every future read of that
  contact's passports).
- `set_switch_program`: program whitelist, then donor-rejected gate (B10) +
  donor age gate (latest passport DOB, else anketa age) →
  `ProgramTypeSetter.set_program_type`.
- `search_identity`: read-only, one UNION query (passport №/DOB/phone —
  the phone is normalized via `normalize_phone`; live + trash), ≤ 20 rows,
  self excluded.
- `ToolSignals` is never touched (design F7 — the DB outcome is the truth).

## The ✅ toast (owner 2026-07-04)
The brain pre-composes the toast ON the confirm turn: one `[[TOAST: <text>]]`
line (contract in `ai/common/rules/dialog-output.md`; present-tense action,
sender's language, ≤ 60 chars — e.g. «Отправляю в лабораторию…»). The engine
(`split_toast_line`) strips the line — it never reaches the message text —
and stashes it in FSM `confirm_toast` (a toast-less confirm OVERWRITES a
stale stash with None). `on_confirm` answers the callback with it the INSTANT
✅ is pressed (`cb.answer`; deferred middleware answer disabled) — Telegram's
answer window is only seconds long, while the outcome arrives a model-turn
later, so a post-outcome toast physically cannot display. In the same breath
the pressed confirm's keyboard is stripped (`edit_message_reply_markup=None`)
— a dead [✅] hanging through the model turn invites a second press. Fallback when the
brain skipped the line: `FlowPrompts.brain_doing()` («⏳ Выполняю…»). The
redrawn fresh card is the "all done" signal.

## Restart safety
All dialog scratch lives in the aiogram Redis FSM (state + data survive a
restart); the SDK session memory is Redis-backed (`norm` namespace). A stale
✅/✏️/◀ click after `state.clear()`/TTL falls to the stale-flow catch-all.
`in_dialog` accepts text+photo+document; `normalizing`/`committing` are
content-blocked (`busy_rule`).

## Events (registry: `docs/system/apps/potential/logging-events.md`)
`brain_dialog_started/turn/confirmed/completed/cancelled/outcome_missing/
success_render_failed/answer_discarded_stale_state`,
`producer_tool_*_started/_completed/_refused`,
`dialog_collapse_started/_completed`, `producer_capture_failed`,
`producer_link_passport_file_row_missing`, `identity_search_completed`,
`passport_applied`; the domain events `sent_to_lab` + `contact_link_suspected`
(events-catalog). `brain_dialog_cancelled` carries `card_gone` (True = the
submenu re-render was skipped, the entry message left stale).

## Tests
`tests/libs/flows/test_brain_dialog.py` (engine) ·
`tests/libs/flows/test_dialog_collapse.py` ·
`tests/apps/potential/features/potential_pipeline/handlers/track_b/test_producer_dialog.py`
(adapter) · `tests/apps/potential/test_mcp_producer_tools.py` (seatbelts) ·
`tests/apps/potential/scenarios/test_producer_dialog_e2e.py` (happy +
outcome-missing paths).
