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
- Dispatch: `.../track_b/submenu_handler.py::on_analyses_stage` — EVERY 🧪
  kind (EMPTY / CLOSED_* / ACTIVE) → `enter_producer_dialog` (1d D5b: the
  transitional waiting sub-card and its manual 🟢/📅/❌ flows are DELETED;
  reschedule/close/question run through the tools below).
- Tools: `apps/potential/mcp_producer_tools.py` (`search_identity`,
  `link_by_passport`, `send_to_lab`, `set_switch_program`, since 1d
  `reschedule_send`, `close_send`, `deliver_to_topic`,
  `record_identity_answer`, and since f7 `deliver_to_doctor`; **fix-2 retired
  `mark_messages_seen` — reading belongs to the manager's [Прочитано] on the
  thread, never to the brain, grill §5.6**) — registered by
  the `ProducerProvider` import; surface-gated to `MANAGER_ANALYSES`. **fix-3:** `search_identity` no longer
  takes a `phone` arg (the code threads the card's numbers); `send_to_lab` no
  longer takes `passport_id` (it resolves the latest passport itself + a 60-day
  staleness belt); `record_identity_answer` (which supersedes the earlier
  pending-only identity tool) is NOT confirm-gated and takes `answer`
  (`refuted`\|`pending`); `set_switch_program`
  gains `decided_by` + requires a reason on an actual change and writes
  `program_switched`.
- Brain rules: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md`
  + the shared `ai/common/rules/conductor.md` / `dialog-output.md` /
  `uzbek-latin.md` (attached via `SurfaceConfig.common` on BOTH normalizer
  surfaces + the lab operator; `MANAGER_ANALYSES` adds `passport-authenticity.md`
  + `refusal-tone.md`). Conveyor-2 ф1 moved the shared rules to one home each:
  the insist clause lives in `conductor.md` step 5 (with its authority guard),
  the output-discipline principle + «never add, never lose» in `dialog-output.md`,
  the Latin-script rule in `uzbek-latin.md`; `8-producer.md` keeps only what is
  the producer's own (question order, the age/program-block section, the fixed
  tool sequences).

## Flow
1. **Entry** (`enter_producer_dialog`): `leave_claude_surface` catch-all →
   FSM `{contact_id, entry_msg_id, dialog_msg_ids=[entry], last_file_id=None,
   first_turn_done=False, flow_run_id}` → state `BrainDialogSG.in_dialog` →
   the card message is edited into `build_subcard_header` + bold
   `FlowPrompts.brain_entry_prompt()` — the ONE idle «what now» line,
   RU «Что делаем дальше?» / UZ «Endi nima qilamiz?», bold, no quotes
   around it (fix-2 ledger 4) — + single `[◀ Назад]`. Mid-flow per-action
   prompts (`ActionPrompts`) are untouched — `handlers-potential.md` §39.
   The thread's `[Ответить]` (`handlers/track_b/thread.py::on_thread_reply`,
   fix-2 — the inbox reply seed and its `answering_group_key`/`seed_question`
   params died with T18) passes the optional `reply_to_message_id` — the newest
   incoming message's `topic_message_id`, the native-quote anchor
   (`thread.py::_reply_anchor`); it lands in the FSM and both `ToolContext`
   build sites thread it so `deliver_to_doctor` can quote the question.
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
   check, never regex) → body + `[✅ Подтверждаю] / [◀ Отмена]` (fix-5 F2-37 T6
   REMOVED ✏️ — see the write standard below);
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
   re-reads the arms. **The arms** (`ProducerOutcomeService.outcome`): a new
   `sent_to_lab` / link / reasoned-close event, a delivered girl-bound lab
   question — `lab_message` with `direction=="manager"`, written ONLY by
   `_run_deliver_to_topic` (fix-4 §4.1 DB arm; a `direction=="lab"` receive-loop
   row is deliberately NOT an arm) — a changed program, a new passport row.
   For the EVENT-LESS general deliver (C26 — a girl-less message has no DB home)
   `outcome_ok` also honours `ToolContext.signals.deliver_committed`, a code-set
   flag the deliver tool sets strictly AFTER `LabDispatcher.deliver` returns and
   BEFORE the event append (so an append crash never turns a real delivery into a
   failure banner); the rescue logs `brain_dialog_outcome_from_deliver_signal`.
   Outcome present → `on_success`: fresh card +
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
5. **◀** deletes `dialog_msg_ids` EXCLUDING the entry anchor, re-renders the
   track-B submenu onto it, `state.set_state(None)`, `leave_claude_surface`.

**The DM write standard (fix-5 F2-37, T6 + T6b).** ✏️ is DELETED from every
brain-dialog surface — it did nothing a manager could not already do. The rule
the owner fixed, identically on BOTH text-input surfaces («в чем проблема везде
одинаково?»): the previous message's buttons are removed, and the manager may
simply WRITE at any moment. Typing is never blocked by a live confirm; a typed
correction retires the previous confirm's buttons and starts the next turn.

**Cancel while the brain thinks (fix-5 F2-39, T5; F2-44 RETIRED by fix-2).**
The ◀ that F2-44 put ON the thinking bubble is GONE (ledger 2, owner «на
бегающем тексте с тремя точками кнопка отмены не нужна там») — the progress
bubble carries no keyboard at all, so during the busy window the manager has no
way out until the turn ends. The window is bounded by `run_once` and every exit
path in `_turn_task` / `_turn_task_body` restores `in_dialog`, so it is not a
lock-in. The F2-39 half SURVIVES: a ◀ pressed on a screen that still HAS one
(the confirm / question keyboards) ends the dialog rather than queuing behind
the turn, and the in-flight turn's result is discarded instead of landing on a
screen the manager has left.

## Structural markers (1d Task 3)
Besides `[[CONFIRM]]`/`[[TOAST:]]` the engine parses two more whole-line
markers (constants `FACTS_PREFIX`/`PHOTO_PREFIX` in `brain_dialog.py`,
drift-pinned to `ai/common/rules/dialog-output.md`):
- `[[FACTS: {json}]]` — stashed as FSM `confirm_facts`; after a ✅ dispatch/
  reschedule the adapter cross-checks `appointment_date`/`lab_id`/`program`
  against the committed `SENT_TO_LAB` payload (`_facts_match`) — a mismatch
  logs `brain_dialog_outcome_mismatch` (ERROR), banners
  (`ProducerDialogTemplates.outcome_mismatch_banner`) and skips the collapse.
- `[[PHOTO: <file_id>]]` — the reply rides as a photo with an HTML caption
  (≤ 1024; overflow → bare photo + text follow-up). WHITELISTED: only ids the
  turn's `search_identity` put into `ToolSignals.photo_file_ids` (persisted to
  FSM `identity_photo_ids` BEFORE the marker check — same-turn use works); a
  non-whitelisted id renders as text.

## Tool seatbelts (CODE, deterministic — the brain only judges)
The MCP `input_schema` enums are ADVISORY (the SDK never enforces them) —
every closed set / date arg is re-validated in code and refuses with an
`error:` result instead of crashing: `program` against `_PROGRAMS` (derived
from the `LabLinkProgram` Literal — drift-locked to both app enums),
`doc_type` against `passport_repo.DOC_TYPES`, `appointment_date`/`dob` must be
ISO (a PRESENT-but-garbage `dob` refuses — silently saving `dob=NULL` would
weaken the donor gate and the identity DOB arm). An ABSENT `dob` is refused too
(fix-4 §4.9): `PassportApplyService.apply` fail-fasts with `PassportDobMissingError`
BEFORE any DB write — the single choke point that covers every caller incl. the
same-№ reuse/re-read path (an unreadable read must not refresh freshness either);
`link_by_passport` catches it and relays `ProducerMsg.PASSPORT_DOB_UNREADABLE`
(a NORMAL refusal — re-shoot the photo, `is_error` unset). Invariant: every saved
passport row carries a DOB, so `contact_passports.dob` (the age gate) and
`contacts.date_of_birth` (the card) can never diverge.
- The girl's id is CODE-supplied — `ToolContext.contact_id`, set by the dialog
  from its FSM scratch (0 → `None`); it is NOT in any producer `input_schema`
  and a stray `args["contact_id"]` is ignored (live-acceptance finding #1:
  a brain-guessed id FK-crashed on 0 and could write to ANOTHER girl).
  `contact_id=None` → `_no_contact` refuses loudly
  (`producer_tool_*_no_contact_in_context`, ERROR). Drift-locked by
  `test_no_producer_schema_carries_contact_id`. `linked_contact_id` /
  `other_contact_id` (WHICH other card matched — a real brain decision)
  stay model args.
- `send_to_lab`: ① fold `analyses.kind is ACTIVE` → `refused:` (idempotency;
  `is_retake` = fold was CLOSED_*); ② the tool resolves the girl's LATEST
  passport itself (fix-3 — no model-supplied `passport_id`; `latest_for_contact`
  is contact-scoped by construction); missing → `no passport on file`, read
  > 60 days ago → `older than 2 months` (the CODE does the date math); donor
  programs are blocked by a 🥼🥼 donor rejection (deterministic B10 gate,
  `is_donor_rejected`) and verify age via `compute_program_age_block` (passport
  DOB first, else anketa age; > 31 or unverifiable → refuse); ③ the lab must be an active `lab_partners`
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
- `search_identity` (v2, 1d Task 13): read-only, enriched — per candidate ALL
  phones (`array_agg`) with the matched one, the latest passport
  `telegram_file_id` (incl. a trashed girl's via `passports.original_contact_id`,
  mig `conduit/005`), the owning manager's pseudonym + owned-since month;
  ≤ 20 rows, self excluded. **fix-3:** the model no longer passes a phone — the
  code threads the card's own numbers (`ANY($::text[])`); `matched_phone` is the
  actual stored number that hit. A passport-№ hit drops phone-only rows; pairs
  the manager refuted are suppressed via `identity_refuted` (both directions —
  the old `contact_link_suspected.confirmed=false` key is dead; `suppressed_refuted`
  logged); an unanswered pair returns with `pending: true` (the brain reminds,
  never re-confronts). The returned passport file ids are whitelisted into
  `ToolSignals.photo_file_ids` for `[[PHOTO:]]`.
- `reschedule_send` / `close_send` / `deliver_to_topic`: every writer refuses
  pre-✅ via `ToolContext.confirmed` (`_not_confirmed`, 1d Task 2 — the harness
  passes `confirmed=True` only on the CONFIRMED turn). **fix-3:**
  `record_identity_answer` is the ONLY non-confirm-gated producer writer (the
  manager's answer IS the fact; the confirm gate is what lost it live, Z1.4).
  **fix-2:** the read-acknowledgement exception died with `mark_messages_seen`. `reschedule_send` re-runs the
  age gate, cancels the old send (`LabDispatcher.cancel_send(reason=
  "rescheduled")`) and writes a `SENT_TO_LAB` with `supersedes_send_id`.
  **fix-6 T5:** it also takes an optional `important` (the brain's materiality
  judgment — written into the payload only when passed, so older events keep
  `reason_is_important`'s legacy fallback), and refuses a reasonless call
  before ANY side effect (`_reschedule_preflight` → `reason_required`, the
  F2-36 belt; the age block shares that pre-flight).
  **fix-6 T5c:** the first-turn STATE may carry a `doctors:` line — the
  clinic's doctors per program by name, read through the `libs/doctor_link`
  port and composed by `apps/potential/services/producer_state.py::
  ProducerStateSource` (empty registry → no line at all).
  **fix-6 T5 (❓):** on the ACTION (CLI) flows the leading `❓` is a MACHINE
  signal — `text_input_cli._parse_normalizer_reply` detects the clarification on
  the RAW reply FIRST and strips the icon at DISPLAY only, so the manager never
  sees it; the 🧪 producer dialog has no icon at all.
  `close_send` cancels with `reason="closed_by_manager"` and writes the
  after-red `ACTION_CANCELLED(no_show, supersedes_send_id)`;
  `deliver_to_topic` translates nothing itself — it posts the brain's UZ text
  via `LabDispatcher.deliver` and writes `lab_message(direction="manager")`
  (general-topic form = `general: true` + `lab_id`: deliver-only, NO event —
  see `lab-receive.md`).
- The age wall (1d Task 16 / fix-3 §4.5): `send_to_lab`/`reschedule_send`/
  `set_switch_program` refuse ANY program when she is over
  `SURROGATE_AGE_MAX_INCLUSIVE = 40` (passport DOB first, anketa age
  fallback) — the tool gates keep this CURRENT severity (D2). All age/donor/DIF
  gates now derive from the ONE pure rule `compute_program_age_block`
  (`apps/potential/services/program_age_block.py`); the card render softens an
  ANKETA-only >40 to NORMAL + a ⚠️ warning line while a PASSPORT >40 is
  `CardMode.AGE_STOP` (two-tier, card-only — see `card-modes.md`).
- `ToolSignals` carries ONLY code-set facts: the `photo_file_ids` whitelist
  (design F7) and `deliver_committed` (fix-4 §4.1 — set by `deliver_to_topic`
  after a successful dispatch, read by `outcome_ok` for the event-less general
  deliver). A committed DB trace OR this code-set signal is the truth for
  commits — never the brain's reply text.

## `deliver_to_doctor` (f7 §4.11)

Confirm-gated. The manager's confirmed message to the girl's doctor rides
`libs/doctor_link/__init__.py::DoctorDispatcher.deliver_manager_message`
(implemented by `apps/doctor/adapters/doctor_link.py` — case resolve via
`by_contact_and_doctor`, topic heal via `ensure_topic`, a NAMED message
through the `GroupSender` with `ReplyParameters` when answering). Args:
`text_ru` (required — `ProducerMsg.TEXT_RU_REQUIRED` refusal otherwise),
`doctor` (`1`/`2` → the case duty; bad value → `ProducerMsg.DOCTOR_BAD_ARG`).
No reachable case → `ProducerMsg.DOCTOR_NOT_REACHED` as a TEXT directive
(NOT `is_error` — the brain relays it). Success writes the `doctor_message`
event (`direction='manager'`) — it folds into the doctor STATE
`open questions:` line as an `[m<event_id>]` token; when the dialog was
seeded from an inbox item, `_close_answered_inbox_item` writes the per-item
seen event and `record_relay_answered` on the p-anchor. Routing rule:
`ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` (pin test
extended with `deliver_to_doctor` + `text_ru` + `doctor`).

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


## The question tools — `ask_doctor` · `ask_lab`

All confirm-gated and girl-from-context:

- `ask_doctor` (`mcp_producer_tools.py::_run_ask_doctor`) — the doctor-bound
  question BEFORE any lab workup. Its only belt is the shipped `_program_gate`
  (age gates + the pre-entry closures): change 16 item 8 removed the
  one-open-question belt for the DOCTORS, so a follow-up asked while he is
  silent rides through and appends into the open question's accordion
  (`question_state.py::QuestionState.pending_ru`). Since fix-5 T13 the ask also
  carries her collected analyses + the prior conclusion when she has them
  (`system/apps/doctor/questions.md`). A `kind="repeat_entry"` ask must carry
  `repeat_source`, `repeat_birth` (YYYY-MM) and `repeat_cesarean`. The captured
  file rides along CODE-supplied.
- **Withdrawal RETIRED (change 16 item 5, owner 2026-07-29).**
  `cancel_doctor_question`, its schema, its result messages and the
  `CandidateDoctorSink`-side `cancel_question` port + adapter are all deleted:
  a question, once asked, is waited for. `DOCTOR_QUESTION_CANCELLED` stays in
  the enum and in `question_state.py`'s READ branch so pre-change rows keep
  folding (`database.md` §19); nothing writes it.
- `ask_lab` (`::_run_ask_lab`, fix-5 T12) — the LAB's mirror: a question that
  needs an ANSWER, tracked on the card until the lab replies. `general=true` +
  a `lab_id` sends it to the lab's General topic, where it writes no event and
  touches no card. It shares its delivery body with `deliver_to_topic`
  (`_deliver_into_lab_topic`).

`deliver_to_doctor` and `deliver_to_topic` are UNCHANGED — they still serve
plain, untracked messages. Detail: `system/apps/doctor/questions.md` +
`system/apps/potential/track-b.md`.

## fix-2 — the instant ✅ (ledger 5, §4.11)

`on_confirm` order: weekday seatbelt → toast + keyboard strip → SYNCHRONOUS
`unfinished_confirms` INSERT → collapse into the fresh card + `save_main_msg_id`
→ supervised background `confirm_turn`. The card is alive under her finger
before the model turn even starts (owner: «сейчас он отрабатывает, а потом
перерисовывает — а это неправильно»).

- The INSERT failing aborts the instant path back to the old awaited flow — the
  net may never make ✅ less safe than it was.
- The background turn runs with `BrainTurnDeps.silent=True` →
  `SessionRoute.silent` → `run_once` posts no «⏳ Запускаюсь…»: that bubble under
  an already-finished card would read as if the bot were still deciding.
- The redraw runs TWICE by design: once instantly (buttons alive), once in
  `_on_success` (the real post-commit state). The dialog's `state.clear()` happens
  at the END — the background turn still needs the stashed `confirm_facts` for
  its cross-check.
- A FAILING redraw pages `confirm_instant_redraw_failed` and the work proceeds:
  the redraw is her «done» signal, not the commit.
- On a facts MISMATCH the card is refreshed too, then the honest banner — telling
  her «проверьте» over a pre-commit card would be the false screen.
- `services/stale_confirms.py::page_stale_confirms` runs at boot beside the
  migrations and pages every row a dead process left behind.

The handler's six services ride ONE Dishka key
(`providers/confirm_deps.py::ProducerConfirmDeps`) — it was at the handlers.md §2
five-`FromDishka` cap and `container.get` in business code is forbidden (DI §5).

## fix-2 — the conversation thread replaces the inbox (§4.5, ledger 8/9)

One living message per (manager, girl, performer) under her card:
`render/thread_message.py::build_thread_view` (header · chronological lines ·
file WORD-LINKS · `[Ответить] [Прочитано]`), driven by
`handlers/track_b/thread.py`. Opening her card draws it FRESH — delete the old
copy, send anew, persist the anchor, push the id to the /start cleanup list —
which is ledger 9's cure for the four accumulated copies. A burst of replies is
debounced 3 s into ONE repost; a timer past its sleep is uncancellable (a late
burst arms a NEW timer — a re-arm never tears a repost mid-send). [Прочитано]
watermarks the BUTTON's own `up_to` — what that render showed — never a live
DB read, so a stale-screen press cannot swallow a reply that landed
mid-debounce (both post-work reviewer findings, reproduction-proven).

The old inbox-item flow (`render/inbox_items.py`, `handlers/track_b/inbox.py`,
`templates/inbox.py`) is DELETED, and the dialog-entry «💬 есть ответ — спроси
меня» hint with it: unread correspondence is the thread's job, and the brain
never reads anything on her behalf.
