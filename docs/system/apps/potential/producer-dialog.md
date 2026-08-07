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
  surfaces + the lab operator; `MANAGER_ANALYSES` adds `refusal-tone.md` —
  `passport-authenticity.md` was DELETED with the anti-fraud contract at
  vision-speed, owner 2026-07-31). Conveyor-2 ф1 moved the shared rules to one home each:
  the insist clause lives in `conductor.md` step 5 (with its authority guard),
  the output-discipline principle + «never add, never lose» in `dialog-output.md`,
  the Latin-script rule in `uzbek-latin.md`; `8-producer.md` keeps only what is
  the producer's own (question order, the age/program-block section, the fixed
  tool sequences).

## Flow
1. **Entry** (`enter_producer_dialog`): `leave_claude_surface` catch-all →
   FSM `{contact_id, entry_msg_id, dialog_msg_ids=[entry], last_file_id=None,
   flow_run_id}` → state `BrainDialogSG.in_dialog` →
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
   joins `dialog_msg_ids` FIRST. Photo/document/**video** → C20 capture
   (download through `libs.telegram.download.download_file_to_path` →
   `FileCaptureService.capture(source=MANAGER)`), `last_file_id` updated,
   INPUT becomes `[файл получен: photo|document|video] <caption>`; capture
   failure → `producer_capture_failed` (ERROR → topic) + banner, the turn is NOT
   sent. Video joined the accepted set at vision-speed (Gemini reads a `gs://`
   clip natively, audio included) — the `ContentRule` widening is DM-only, since
   `ContentFilterMiddleware` returns early for every non-private chat.
   Immediately after a SUCCESSFUL capture and BEFORE `feed_input`, the handler
   fires `VisionPrefetchService.start(...)`: the eye reads in parallel with the
   brain's first thought, and `read_file` later claims that task instead of
   starting one. Capture + prefetch ride ONE injected key
   (`ProducerIntakeDeps`) — they always travel together, and the handler is at
   its argument budget.
   First turn prompt = `ROLE: producer` + `HISTORY:` (advisor context; DB blip
   degrades to empty) + `STATE:`/`LABS:` (active `lab_partners` rows) +
   `TODAY:` + `INPUT:`; later turns send `INPUT:` only (SDK session memory).
   **Which one is decided by the SESSION POINTER, not an FSM flag**
   (vision-speed §4.10): `process_manager.session_store.get_pointer(tid) is None`
   ⇒ full preamble. The pointer exists iff SOME turn of this dialog SUCCEEDED
   (`set_pointer` fires only on success; entry's `leave_claude_surface` clears
   it), so a first-turn error, a turn-limit banner and a lost session all
   converge on «no session ⇒ full preamble next message». The old write-ahead
   `first_turn_done` flag could not: it was set BEFORE the turn it described, so
   a failed first turn was followed by a bare `INPUT:` and the brain answered
   «списка не вижу» about labs it had never been shown.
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
4. **✅** (`on_confirm`, rewritten in fix-3 §4.6): the press is CODE — no model
   turn anywhere in it. Order: read FSM `staged_actions` → the weekday seatbelt
   against the STAGED date (the one remaining model path, unchanged) →
   `flash_press_toast` + keyboard strip → SYNC execution of the staged
   state-writing tools in the code-pinned `PRESS_PRECEDENCE` order
   (`link_by_passport` 0 · `set_switch_program` 1 · `send_to_lab` /
   `reschedule_send` / `close_send` 2) through `PRODUCER_TOOL_RUNNERS`, each with
   `confirmed=True` so its whole seatbelt ladder re-runs against CURRENT state →
   `_collapse_to_card` (one edit: text + accordions + keyboard) → `state.clear()`
   → the delivery-class tools (`DELIVERY_TOOLS`: `ask_lab`, `deliver_to_topic`,
   `ask_doctor`, `deliver_to_doctor`) in ONE supervised background task, drained
   in tests by `drain_pending_press_deliveries()`.
   Nothing is said to the manager on either failure arm (owner 2026-07-30):
   an empty `staged_actions` logs `producer_press_nothing_staged` (ERROR → error
   topic; it is a BRAIN defect — the confirm was shown without the tool call its
   own rules require), and a press-time refusal logs `producer_press_refused`
   with the tool and its verbatim answer. Her signal is the fresh card.
   The mirror skips its own push for the presser (`mirror_skip(tid)`), so the
   card is not repainted underneath her finger.
   RETIRED with this change: `ProducerOutcomeService` / `OutcomeSnapshot`,
   `_facts_match` + the FACTS cross-check, `_run_confirm_behind_the_card` /
   `fire_and_forget_confirm` / `drain_pending_confirms`, the
   `unfinished_confirms` table (`db/migrations/potential/005_drop_unfinished_
   confirms.sql`) and its boot sweep, and
   `ProducerDialogTemplates.outcome_mismatch_banner`. `ToolContext.signals.
   deliver_committed` survives as a code-set fact, but nothing reads it as an
   outcome arm any more.

screen the manager has left.

## Structural markers (1d Task 3)
Besides `[[CONFIRM]]`/`[[TOAST:]]` the engine parses two more whole-line
markers (constants `FACTS_PREFIX`/`PHOTO_PREFIX` in `brain_dialog.py`,
drift-pinned to `ai/common/rules/dialog-output.md`):
- `[[FACTS: {json}]]` — stashed as FSM `confirm_facts`. On THIS surface the
  cross-check is gone with the model turn (fix-3 §4.6): what the tool STAGED is
  what ✅ commits, so the marker carries only the keys the surface's own rules
  still name (the Reason Quality `important` flag). The group surfaces keep
  their own contract.
- `[[PHOTO: <id>[, <id>…]]]` — one or MANY ids, comma- or space-separated
  (vision-speed T10; a Telegram file_id contains neither, so the split is
  lossless). The send shape is chosen by COUNT in
  `libs/flows/brain_reply_send.py::send_reply`: 0 → text; 1 → a photo with an
  HTML caption (≤ 1024; overflow → bare photo + text follow-up); 2+ → albums of
  ≤ 10 with the body captioning the LAST item (F2-55) and the keyboard on its OWN
  trailing message, because an album accepts no `reply_markup`. WHITELISTED PER
  ID: only ids the turn's `search_identity` put into `ToolSignals.photo_file_ids`
  (persisted to FSM `identity_photo_ids` BEFORE the marker check — same-turn use
  works); a non-whitelisted id is dropped with `brain_dialog_photo_rejected` and
  the rest of the album still goes out.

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
  is contact-scoped by construction). **vision-speed:** a `link_by_passport`
  STAGED on the SAME compose turn counts as the passport — on a NEW girl the row
  does not exist yet at compose time, which made her un-sendable (live blocker
  2026-07-31); the press executes the link first at `PRESS_PRECEDENCE` 0, so the
  row exists by the time the send runs, and the donor/age gate reads the STAGED
  `dob` through the SAME `_parse_date` the link tool used. Neither a row nor a
  staged link → `no passport on file …`, naming the way out. A STALE read no
  longer refuses at all: the same date math appends
  `ProducerMsg.passport_stale_note(read_date)` to the STAGED reply only
  (post-press it would be noise), and the brain relays it as its one extra
  caveat sentence. Donor
  programs are blocked by a 🥼🥼 donor rejection (deterministic B10 gate,
  `is_donor_rejected`) and verify age via `compute_program_age_block` (passport
  DOB first, else anketa age; > 31 or unverifiable → refuse); ③ the lab must be an active `lab_partners`
  row; a lab added after boot raises the DISTINCT `LabNotLoadedError` from
  `SendService` BEFORE any insert → clean "restart required" refusal, while a
  deep `KeyError` from the post-commit snapshot/board path propagates to
  `mcp_tool_crashed` with its traceback (never misdiagnosed). Then
  `LabDispatcher.create_send` (the `libs/lab_link` port) + the `SENT_TO_LAB`
  event (payload: send_id, lab_id, program, appointment_date, is_retake,
  passport_id, full_ru, full_uz); an event-write failure AFTER the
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
  ≤ 10 rows, self excluded — the cap is Telegram's 10-photo album bound (queue §5, T11), so ONE confrontation message always fits every candidate that has a photo, and a cut result logs `truncated=True` rather than reading as «covered everything». **fix-3:** the model no longer passes a phone — the
  code threads the card's own numbers (`ANY($::text[])`); `matched_phone` is the
  actual stored number that hit. **The §D-4.12 LADDER is dead (queue §5, T11):** everyone the search found is returned, phone-only rows beside a passport-№ hit included. Dropping them in code called them «noise» and meant a manager never saw a girl the search had actually found. Pairs
  the manager refuted are suppressed via `identity_refuted` (both directions —
  the old `contact_link_suspected.confirmed=false` key is dead; `suppressed_refuted`
  logged); an unanswered pair returns with `pending: true` (the brain reminds,
  never re-confronts). The returned passport file ids are whitelisted into
  `ToolSignals.photo_file_ids`.
- `confront_identity` (queue §3, T12) — **the CODE builds the confrontation, not the brain.** One rich message: «Прочитал паспорт: **ИМЯ**» (the name is the only bold node), the count in WORDS on its own paragraph, then one collapsed `details` per candidate carrying her photo, then blue number buttons five per row and «✖️ Совпадений нет» always on its own last row. Nothing follows the last candidate — no how-to-answer line, no summary. `render/identity_confrontation.py` is pure; `templates/identity_confrontation.py` holds the wordings; `handlers/identity_answer.py` + `services/identity_answer_service.py` + `providers/identity_answer.py` take the press (`IdentityAnswerCb`, prefix `idans`).
  **The wording rule is mechanical, which is why it is code:** what the SHOWN photo proves is NAMED as a bare field («номер паспорта»); what no photo can show is PRINTED as its raw value with no label (a phone is digits, never «телефон:»); with no photo a date prints as a date. The passport NUMBER is never printed. Her own name never appears among the matches — she reads it in the summary.
  **The buttons ARE her answer.** A number writes the SAME `CONTACT_LINK_SUSPECTED` (partial, confirmed) the brain's `link_by_passport` writes, so nothing downstream can tell the channels apart; «✖️ Совпадений нет» refutes every OPEN pair in one transaction, read from the EVENTS rather than the pressed message, so a restarted bot answers the same set. The words channel is untouched.
  **The open question BLOCKS the next turn.** `confront_identity` marks every listed candidate PENDING at POST time and the producer's STATE grows one line while any is unanswered — the FACT only, no sentence and no emoji (queue §11 (4)). The STATE reads `open_identity_pairs` and the search reads its SQL `pending` column; both now drop a pair that was EVER refuted, because a pair with no message on her screen must not be reported as open.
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
  via `LabDispatcher.deliver` and writes `lab_message(direction="manager")`.
  fix-3 §4.19 (item t): there is ONE destination — the girl's own topic — and
  it exists only from her dispatch, so a girl with no live send is refused with
  `NOT_DISPATCHED_YET`; the `general` / `lab_id` arguments are gone from the
  schema.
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
  after a successful dispatch; its outcome-arm reader died with the model turn
  in fix-3 §4.6). A committed DB trace is the truth for commits — never the
  brain's reply text.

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
  needs an ANSWER, tracked on the card until the lab replies. It shares its
  delivery body with `deliver_to_topic` (`_deliver_into_lab_topic`), and since
  fix-3 §4.19 it has the same single destination: her own topic, or a refusal
  when she has no live send.

`deliver_to_doctor` and `deliver_to_topic` are UNCHANGED — they still serve
plain, untracked messages. Detail: `system/apps/doctor/questions.md` +
`system/apps/potential/track-b.md`.

## fix-2 — the instant ✅ (ledger 5, §4.11) — RETIRED by fix-3 §4.6

The instant press shipped in fix-2 as: seatbelt → toast + strip → a synchronous
`unfinished_confirms` INSERT (the crash net) → collapse → a supervised
background `confirm_turn`. fix-3 §4.6 removed the model turn from the press
entirely, so the net has nothing to protect: the tools now COMMIT synchronously
in the handler and the only crash window (post-commit, pre-redraw) self-heals on
the next card open. The table, the sweep and the background turn are deleted;
the instant-card behaviour the owner asked for («сейчас он отрабатывает, а потом
перерисовывает — а это неправильно») is unchanged and now unconditional.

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

## The passport's expiry (vision-speed §4.4)
`contact_passports.expiry_date` (migration `conduit/011_passport_expiry.sql`,
nullable — every pre-phase row means UNKNOWN, never "does not expire"). The eye
reads it under the FIXED key `expiry_date`; `link_by_passport` parses it with
`_parse_date` and `PassportApplyService.apply` persists it, backfilling a
previously-NULL value on the F-B7 reuse branch without ever overwriting one we
already hold. An unparseable expiry saves NULL and logs
`producer_link_expiry_unparsed` — it never refuses, because an expiry blocks
nothing and a refusal would burn a whole turn (contrast `dob`, which gates age
and DOES refuse). The advisor STATE line carries the fact —
`… — fresh, reusable, expires 2029-01-15` / `… — expired 2026-05-01` — and the
brain voices it once as a warning. **No tool anywhere blocks on an expiry**
(owner 2026-07-31: the manager decides).
