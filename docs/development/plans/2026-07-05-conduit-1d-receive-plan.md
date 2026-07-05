# Конвейер-1г · Receive + Q&A + analysis data — implementation plan

> **For agentic workers:** execute task-by-task IN MAIN CONTEXT (subagents forbidden for
> Execute work — `process.md`). Steps use checkbox (`- [ ]`) syntax for tracking.
> Date: 2026-07-05 · Design: `docs/development/plans/2026-07-05-conduit-1d-receive-design.md`
> (owner-approved; the 19 numbered changes below cite it as §D-4.x). Engine seams:
> `2026-07-04-conduit-1c-producer-design.md` §4.1. Hand-off: `docs/development/handoff/conduit.md`.

**Goal:** close the manager↔lab loop — lab milestones flow back into `candidate_events`,
the 🧪 card recomputes (🔵/🟢+deviations/🔴), Q&A rides topics with a 💬 badge, the lab's
text dialogs move onto the `brain_dialog` engine, and the four pre-deploy infra MUSTs ship
(vision escalation, GCS reconciliation, `confirmed` flag, `[[FACTS:]]` cross-check).

**Architecture:** event-sourced fold extensions over `candidate_events` (append-only,
additive JSONB); a REVERSE port `CandidateLabSink` in `libs/lab_link` (the only seam —
no cross-project imports); the shipped `brain_dialog` engine consumed by a new lab
adapter through its six seams; deterministic CODE seatbelts inside every MCP write tool.

**Tech stack:** Python 3.13 · aiogram 3.29.1 (Bot API 10.1) · asyncpg · Dishka ·
structlog · google-cloud-storage 3.12.0 · google-genai 2.10.0 · APScheduler 3.11.2 ·
Claude Code CLI subprocess (`ClaudeProcessManager`).

## Global constraints

- Big-bang §17: build on `master`, NO deploy, NO push. Commit per green task (pre-authorized).
- DB additive-only; migrations per namespace (`call_bot` → `potential` → `lab` → `conduit`).
- Bilingual UI: every trainee-facing string via `_t(ru, uz)` + a UZ-branch test. Lab-group
  strings force-UZ (`render.force_uz()` pattern).
- Payload keys `full_ru`/`full_uz` ONLY (handlers.md §40).
- Business time = `business_today()`/`now_tashkent()`; never a naive clock (timezone.md).
- Trainee UI response ≤ 500 ms — heavy work via fire-and-forget with strong-ref set.
- Every new/changed path emits structlog events (`*_started`/`*_completed`, `flow_run_id`,
  `manager_id`/`contact_id`); prod-reachable errors → `logger.error`/`.exception` (topic).
- mypy --strict-clean typing: closed string sets = StrEnum/Literal; new data shapes =
  frozen dataclass (slots) in-process / Pydantic at I/O; absence = `| None`.
- Test command (testing.md §1): `pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/`
  + `pytest tests/apps/lab/` for lab tasks; full `pytest tests/` before the final task.
- ruff line length ≤ 88 incl. every snippet below.
- Plan asks the owner NOTHING (rule 2026-07-03) — every fork closed in the Clarify log.

## Skill audit trail (dev-plan §2)

READ in full this session: `python-idioms` (line-level style for every task) ·
`error-handling-patterns` (sink isolation, tool refusals, taxonomy routing) ·
`structured-logging` (event naming, contextvars, 100 % capture) ·
`python-testing-strategies` (TDD layering, AsyncMock at boundaries, factory fixtures) ·
`postgres-patterns` (partial index, `= ANY`, additive DDL, FK indexing) ·
`redis-patterns` (`SET nx ex` throttle key, fakeredis testing, TimeoutError≠ConnectionError) ·
`telegram-features` (message_thread_id, caption 1024, deleteMessages 100, THREAD_NOT_FOUND
handling, colored buttons) · `async-python-patterns` (strong-ref fire-and-forget,
to_thread, aclosing) · `python-layered-architecture` (port with the consumer, adapter
placement) · `python-design-patterns` (Protocol ports/adapters, no speculative abstraction) ·
`mock-telegram-server` (supergroup+thread fixtures; supported methods) · `test-quality`
(property tests for the fold).
SKIPPED with proof: `python-performance` — the only new query is one partial-indexed
aggregate (§D-4.8), no hot loop; `fastapi-patterns` — no `api/` route touched (grep
`apps/*/api` in scope = 0 hits); `docker-patterns`/`docker-networking-images` — no compose
change; webapp/js/ios skills — no `webapp/` file in scope; `dev-ai-brain` /
`dev-system-spec` / `dev-manager-skill` — invoked BY Tasks 23/25 at Execute (authoring
skills, not plan-reading skills); `tighten-types`/`try-except` — Execute-time audit skills.

## External-API verification ledger (dev-plan §3; sources cited)

- **google-cloud-storage 3.12.0** (installed; verified via `inspect.signature` this
  session + context7 sweep 2026-07-04):
  - [x] `Client.list_blobs(bucket_or_name, prefix=, fields=, page_size=, page_token=)` —
    signature printed from the installed package; `fields="items(name,generation),nextPageToken"`
    projection supported; listing is strongly consistent.
  - [x] `Blob.delete(if_generation_match=)` — printed; a mismatched generation raises
    412 `PreconditionFailed` (google.api_core.exceptions) — caught per-object.
  - [x] Errors: `google.api_core.exceptions.GoogleAPIError` + `google.auth.exceptions.
    GoogleAuthError` (DISJOINT families — both caught, shipped 1a pattern).
  - [x] Native retry: `google.cloud.storage.retry.DEFAULT_RETRY` (already used by
    `GcsStore`); NO stamina double-retry (error-handling §4 note in vision-capture.md).
  - [x] Limits/cost: `objects.delete` free; list = Class A per page of ≤1000 (design
    research row, context7 2026-07-04). Client is sync → every call in `asyncio.to_thread`.
- **aiogram 3.29.1 / Bot API 10.1** (installed; `inspect.signature` this session):
  - [x] `Bot.send_photo(chat_id, photo, message_thread_id=…, caption=…, reply_markup=…)`,
    `Bot.send_message(…, message_thread_id=…)` — both carry `message_thread_id`.
  - [x] caption ≤ 1024 / text ≤ 4096 / deleteMessages ≤ 100 (telegram-features rate table;
    enforced by `tests/mock_server/validators.py`, testing.md §26).
  - [x] Errors: `TelegramBadRequest`/`TelegramNotFound`/`TelegramForbiddenError` split per
    handlers.md §18; `MESSAGE_THREAD_INVALID`/`THREAD_NOT_FOUND` → warning + topic-dead
    handling (telegram-features error matrix).
- **APScheduler 3.11.2** (installed; `CronTrigger(minute=17)` constructed OK this
  session): `CronTrigger(hour=4, minute=17, timezone=TASHKENT)` for the daily sweep —
  same constructor family as the five shipped jobs in `scheduled_jobs.py`.
- **google-genai 2.10.0** (installed): `client.aio.models.generate_content(model=,
  contents=, config=)` + `errors.APIError` + native `HttpRetryOptions` retry — the exact
  call shape shipped in `libs/vision/gemini_reader.py` (1a); the classifier reuses it
  with `response_mime_type="application/json"`. No new surface.
- **fhir.resources** — NOT added as a dependency (design §D-4.10 decision: field NAMES
  follow FHIR; the package's whole-catalog Pydantic graph + Reference objects mismatch
  our int FKs). Nothing to verify — no import will exist (drift: grep in Task 17 DoD).
- **redis-py** (installed, shipped): `SET(key, "1", nx=True, ex=3600)` — the exact
  throttle call already live in `lab_intake_service._throttled_error_topic`.

## Norms & safeguards

- Event names snake_case, registered in `docs/system/apps/{potential,lab}/logging-events.md`
  (Task 25). One concept = one key: `contact_id`, `send_id`, `lab_id`, `flow_run_id`.
- The fold NEVER deletes branches — `ANALYSIS_SUBMITTED` / `ACTION_*` stay read-compat
  (§D-4.2/§D-5.12); only writers die (Task 21).
- Sink failures NEVER break lab UI: catch → `logger.exception("lab_sink_write_failed")`
  (ERROR → topic) — milestone replayable from `lab_events` (accepted residual §D-5.1).
- MCP `input_schema` enums are ADVISORY — every closed set re-validated in code
  (producer-dialog.md «Tool seatbelts»); refusals are normal `_text("refused: …")`
  results, never crashes.
- `ToolContext.file_id` / `file_kind` / `lab_source` are CODE-supplied — never model args.
- Invariant (engine): typed input reopens ONLY after reply ids are recorded; the
  last-resort guard reopens input on any raise (never-stranded, shipped 1c).
- Invariant (collapse): `last_bot_msg_id` has exactly ONE writer — `append_dialog_msgs`.

## Clarify log (every fork closed — do NOT re-open at Execute)

- **C1 (design staleness).** `FileCategory` ALREADY has `PASSPORT`/`ANALYSIS_FORM`/
  `CONCLUSION`/`ULTRASOUND_VIDEO`/`RECEIPT`/`OTHER` (`libs/models/enums.py:52` — verified).
  §D-4.11's list names `MEDICAL_CONCLUSION`+`SCREENSHOT`: the plan ADDS only `SCREENSHOT`
  and KEEPS the existing `CONCLUSION` member (renaming a shipped enum member violates
  add-member-first; zero rows carry it yet but code references do).
- **C2 (design staleness).** `lab_sends.status` is plain `text` with NO CHECK constraint
  (`db/migrations/lab/001_init.sql:10` — verified) → the design's «mig lab/005» reduces
  to the `LabSendStatus.CANCELLED` enum member + renders; NO DDL file is shipped (empty
  migrations are noise). The design's migration list is corrected here.
- **C3.** The general-questions topic home: NEW nullable column
  `call_bot.lab_partners.general_topic_id` (mig `call_bot/020`) — persisted in DB (not
  Redis-only) because the lab dialog must REVERSE-resolve «message in thread X = general
  topic» after a Redis flush; created on demand via `TopicService.ensure_personal_topic
  (key=f"lab_general:{lab_id}")`, then persisted.
- **C4.** Engine `dialog_key` stays `int` (`ClaudeProcessManager` sessions are keyed by
  int — verified `claude_process_manager.py::send(telegram_id: int…)`; the design's
  `dialog_key = f"lab:{thread_id}"` STRING wording in §D-4.9 is design staleness — it
  predates the engine's shipped int key, and thread ids are not unique ACROSS labs
  anyway). Lab dialog keys: girl topic → `send_id`; general topic → `-lab_id` (unique
  per manager instance; two labs' thread ids could collide, send ids cannot).
- **C5.** Lab dialog memory: `RedisSessionStore` `Surface` Literal gains `"lab"`
  (`libs/llm/engine/redis_session_store.py:32`); a NEW `LabDialogProcessManager`
  (distinct Dishka key, subclass — the 1b `SurfaceConfig` pattern) with
  `session_store=RedisSessionStore(surface="lab")`, `pool=LabOperatorPool` (the dialog
  never calls `read_file` → no nested-acquire deadlock; DI §15), same lab-operator brain
  dir + common paths. The intake operator manager stays memory-less and untouched.
- **C6.** Flash classifier model: NEW `Settings.gemini_flash_model: str =
  "gemini-3.5-flash"` in `libs/core/config.py` beside `gemini_model` (foundation §7
  names the model; document reads stay on `gemini_model`).
- **C7.** Tab badge reader: `MainMessageService` (call_bot) may not import potential →
  thin shared reader `libs/repositories/unseen_lab_messages.py` (same shared-schema
  precedent as `apps/potential/repositories/lab_partners_reader.py`, and `libs/
  repositories/` already hosts cross-project readers). Provider `libs/providers/unseen.py`
  added MANUALLY to `get_libs_providers()` (DI §6 — libs providers are NOT auto-discovered).
  `MainMessageService.__init__(session, bot, unseen_reader=None)` — optional kwarg so the
  ~10 existing test constructions (grepped) stay valid; the provider injects it.
- **C8.** ACTIVE-line accordion: `track_b_analyses_line.py:33` gates `full_*` on
  `extension_count > 0` — PROVEN by probe (full_ru set, extension 0 → `''`). §D-4.3
  «Always present on a dispatch» → the gate is REMOVED (show whenever non-empty).
- **C9.** Idle 🔴: PROVEN by probe — today `closed_reason_code="lab_no_show"` renders
  `💤 ❌ 🧪` → Task 8 turns exactly that case 🔴 (doctor-style exception extension).
- **C10 (revised at the owner re-check 2026-07-05).** `compute_card_mode` gains an
  OPTIONAL `age: int | None = None` kwarg, NOT a required `contact` — the shared
  `fold_card_states` is also fed by `build_candidate_row(ContactRow)` which carries no
  age/DOB (verified `list_page.py:28`); the card service supplies
  `age=display_age(contact)`, the list path leaves None (AGE_STOP is a CARD mode,
  §D-4.13). One forward site (`fold.py:90`) + one supply site (`card_service.py`);
  existing 3-arg calls stay valid. Details in Task 16.
- **C11.** AGE_STOP blocks Передать too (owner: only Архив): `handle_pot_card_action`
  gains an AGE_STOP arm covering `_TRACK_ACTIONS` ∪ {`TRANSFER`}; archive/return buttons
  stay live. Врач-2 red + the `on_doctor_2nd_stage` popup arm BOTH switch from
  `card.contact.age` to `display_age(card.contact)` (submenu_handler.py:363 verified).
- **C12.** Q&A pairing: `deliver_to_topic` stores the posted topic `message_id` as
  payload key `topic_message_id` on `LAB_MESSAGE(direction="manager")`; the lab adapter
  passes `reply_to_message_id` into `CandidateLabSink.lab_message`, and the SINK adapter
  resolves it to `reply_to_event_id` with one SQL over
  `payload->>'topic_message_id'` (per-contact slice — cheap).
- **C13.** `[[PHOTO:]]` whitelist channel: `ToolSignals` gains
  `photo_file_ids: list[str]` (mutable side-channel, same mechanism as
  `delivered_message_id`); `search_identity` appends the returned passport
  `telegram_file_id`s; the adapter persists them to FSM `identity_photo_ids` after the
  turn; the engine drops a non-whitelisted marker (`brain_dialog_photo_rejected` warning)
  and falls back to text.
- **C14.** `[[FACTS:]]` shape: one line `[[FACTS: {json}]]` with EXACTLY the keys
  `appointment_date` (ISO str) · `lab_id` (int) · `program` (str). Stashed to FSM
  `confirm_facts` (stale-overwrite like the toast). Cross-check runs in the producer
  adapter AFTER `outcome.sent` is True: compare against the newest `SENT_TO_LAB` payload;
  mismatch OR missing-line-on-dispatch → `brain_dialog_outcome_mismatch` `logger.error`
  + honest banner instead of collapse (§D-4.16).
- **C15.** `ProducerOutcomeService.outcome` gains two arms so close/pending confirms
  verify: new `ACTION_CANCELLED` or `IDENTITY_CHECK_PENDING` event with
  `id > snap.max_event_id`. `PARTNER_MESSAGES_SEEN` deliberately NOT an arm (not
  confirm-gated, would fake an outcome). `ConfirmOutcome.sent` semantics unchanged.
- **C16.** `reschedule_send` resolves the ACTIVE send's `lab_id`/`program`/`passport_id`
  from the newest `SENT_TO_LAB` event whose `payload.send_id == state.send_id` (events
  already on the fetched card; no new query). A pre-1c ACTIVE stage (started by
  `ACTION_SCHEDULED`, no send) → `refused: активная стадия без лабораторной отправки`
  relayed by the brain (manual-flow era; close it with `close_send` instead).
- **C17.** Sink idempotency: `EventCandidateLabSink` SELECTs
  `candidate_events WHERE contact_id=$1 AND event_type=$2 AND payload->>'send_id'=$3`
  before INSERT (skip when found). No unique index — the poller replay window is
  seconds-rare and single-process (design «checks-and-skips»).
- **C18.** `LabConfig` gains `language: str` + `general_topic_id: int | None` (from
  `lab_partners`); `LabRow` (potential reader) gains `language` so the LABS block can
  tell the brain the translation target (§D-4.17). `registry_from_partners` forwards both.
- **C19.** Media in the lab dialog: `ContentRule(allowed={text, photo, document})` for
  `in_dialog` in the LAB group feed; photo/document turns are captured
  (`FileCaptureService`, `source=LAB`, contact_id from the send) and their file_ids ride
  `lab_message(file_ids=…)`/`deliver` (§D-2 №7 «media by file_id»). Files dropped in a
  girl topic OUTSIDE a dialog turn keep the intake path (§D-2.8 — pipeline not migrated).
- **C20.** Vision kill-switch: Redis key `vision:kill` (`SET vision:kill 1` = ops lever);
  checked at `DocumentReaderService.read` entry → returns
  `DocumentFacts.unreadable()` + one throttled notice `vision_killed`. Per-surface
  granularity is the DIALOG kill (`NormalizerKillMiddleware`, exists); the vision path
  gets the single global lever (§D-4.14 «cheap per-surface lever» — one flag, surfaces
  named in the log line).
- **C21.** `VisionProvider` gains a `Redis` dependency (throttle + kill-switch) —
  BLAST: `tests/libs/providers/test_conduit_providers.py::_container` builds WITHOUT
  InfraProvider (verified) → its fixture gains a stub `Redis` provider; the e2e harness
  already provides Redis (fakeredis). No other full-graph fixture builds VisionProvider
  (grep `make_async_container` — 34 files audited; only these two include libs providers).
- **C22.** `AnalysesState.deviations` typed `tuple[Deviation, ...]` (frozen dataclass
  `Deviation`, slots) — parsed from the `ANALYSES_COLLECTED` payload list; a malformed
  payload entry is SKIPPED with `logger.warning("deviation_payload_malformed")` (render
  must never crash the card — graceful degradation, narrow to KeyError/TypeError).
- **C23.** New feature package `apps/lab/features/dialog/` follows the handlers.md
  checklist EXCEPT `ManagerAccessMiddleware`/`PrivateChatFilter` (group surface — access
  = the existing `TopicGroupGuard` on the lab router, same as board) — recorded here as
  the sanctioned deviation, mirrored in the lab router `setup()`.
- **C24.** `wait_days` = `(business_today() - came_on).days`, computed at render
  (`AnalysesState` stores only `came_on`); timezone.md row applied at Execute
  (applied-sync, Task 25).
- **C25.** No new mock-server methods: `sendPhoto`/`sendMessage`(thread)/`sendDocument`/
  `deleteMessages`/forum methods are already served (mock-telegram-server api coverage;
  `/mock-sync` gate re-checks at Post-work).
- **C26 (Gemini F2 — confirmed design/schema tension, resolved + owner-surfaced).**
  §D-4.6/§D-4.7 imply a `LAB_MESSAGE` event for GENERAL-topic messages, but
  `candidate_events.contact_id` is `NOT NULL` (database.md §18) — a girl-less message
  has no event home. 1г resolution: general-topic Q&A is DELIVER-ONLY (Task 15
  boundary); the girl-topic loop is untouched and §D-1's success criteria hold. The
  divergence is listed in the hand-off's «⚠️ Owner — proposals» block.
  **OWNER DECIDED 2026-07-05: boundary ACCEPTED** — the full general-Q&A route
  (partner messages without a girl: storage + manager routing + read-markers) is a
  REQUIRED design input of Conveyor-2 (built once for doctor AND lab; recorded in the
  backlog's Конвейер-2 row). Escape hatch: if LAB acceptance shows general questions
  are frequent, pull it forward as a small standalone phase before the doctor.

- **C-Exec-3 (Execute 2026-07-05, Task 7).** The came/no-show sink tests live
  INSIDE `tests/apps/lab/services/test_send_service.py` (extending the mirror),
  NOT the planned sibling `test_send_service_sink.py`: Task 7 adds the first
  `business_today()` call to `send_service.py`, and the clock drift-lock
  (`tests/libs/core/test_clock_freeze_drift.py`) requires the freeze marker in
  the exact MIRROR file `test_<name>.py` — a sibling file would leave the
  mirror unfrozen and go red. `test_intake_collected_sink.py` stays a new file
  as planned (`lab_intake_service.py` already calls the clock; its mirror is
  already compliant).

- **C-Exec-4 (Execute 2026-07-05, Task 7).** BLAST wider than planned: the lab
  test containers build from `apps.lab.providers.get_all_providers()` (PER-
  PACKAGE discovery), so `LabSinkProvider` (an apps/potential provider) is NOT
  in their graph and Dishka's build-time validation fails the moment
  `LabIntakeService`/`SendService` gain the `CandidateLabSink` dep. Fixed by
  adding `LabSinkProvider()` to the 5 lab container fixtures
  (scenarios/conftest `lab_e2e_bot`, board/test_setup, providers/
  test_lab_providers ×2, scenarios/test_lab_sweep_job,
  scenarios/test_lab_wiring_smoke ×2) — the same standalone-provider pattern
  as 1b C3/C3b. Prod graph unaffected (main.py assembles all packages).

- **C-Exec-5 (Execute 2026-07-05, Task 8).** The design's came-today line
  wording «сегодня сдаёт анализы» violates the standing DL-S14-9 drift-lock
  (`test_no_relative_date_phrasing.py`: «сегодня»/«bugun» forbidden in
  `analysis_templates.py` — main-card surfaces use bare DD-месяц dates).
  Shipped wording: `🔵 🧪 {DD месяц} сдаёт анализы» (`ReceiveTemplates.
  taking_analyses()`, absolute date prefix in the render) — same meaning,
  lock-compliant. The waiting branch (`{date} ждём результат N дн.`) was
  already absolute.

- **C-Exec-6 (Execute 2026-07-05, Task 15).** The lab ✅ commit runs WITHOUT a
  CONFIRMED model turn / `confirm_turn`: the brain has NO tools on this
  surface (the plan's own «the brain calls NO tools»), so the commit is pure
  code — post the confirm_body, await the sink write directly. A direct
  in-process `await sink.lab_message(...)` succeeding IS the outcome; the C7
  snapshot-probe exists to see through MODEL-mediated tool calls and has
  nothing to verify here. Failure → `logger.exception` + banner + the dialog
  stays open (no false success).
- **C-Exec-7 (Execute 2026-07-05, Task 15).** The lab dialog handles TEXT
  turns only: the board router is included FIRST (the plan's own ordering
  «board callbacks/files win first-match»), so a photo/document in a girl
  topic always reaches the intake pipeline — C19's «media ride the dialog»
  reduces to the ContentRule allowing them through the global filter. The
  sink `file_ids` list is empty in 1г; media-in-dialog is a lab-acceptance
  follow-up if operators actually send files mid-composer.

## Task graph

Order = dependency. `[P]` = independent of its neighbours (may be reordered).

| # | Task | Depends on |
|---|---|---|
| 1 | Engine thread plumb (`message_thread_id`) | — |
| 2 | `ToolContext.confirmed` seatbelt | — |
| 3 | Engine markers `[[FACTS:]]`/`[[PHOTO:]]` + cross-check | 1 |
| 4 | Events + `compute_analyses` fold | — |
| 5 | 💬 unseen + pending-identity read-models + mig potential/003 | 4 |
| 6 | `CandidateLabSink` port + potential adapter | 4 |
| 7 | Lab-side sink wiring (came / no-show / collected) | 6 |
| 8 | Receive renders (card/idle/accordion/pending) | 4, 5 |
| 9 | advisor_context + report funnel | 4 |
| 10 | `LabDispatcher.cancel_send`+`deliver` + lab adapter + mig call_bot/020 | — |
| 11 | Tools `reschedule_send` + `close_send` + outcome arms | 2, 4, 10 |
| 12 | Tools `deliver_to_topic` + `mark_messages_seen` | 2, 10 |
| 13 | Identity upgrade + `record_identity_pending` | 2, 3, 5 |
| 14 | Mig conduit/005 passports-trash + `language` threading | 13 |
| 15 | Lab dialog on `brain_dialog` (Q&A composer) | 1, 6, 10 |
| 16 | Age gates (AGE_STOP + tools + Врач-2) | 2 |
| 17 | `[P]` §9А(в) snapshot fields + `record_analysis` | — |
| 18 | `[P]` Auto-classification at capture | — |
| 19 | `[P]` Vision infra-error escalation + factory + kill | — |
| 20 | `[P]` GCS reconciliation + `FileRef.size` drop | — |
| 21 | D5b: ACTIVE→dialog; DELETE manual flows (full blast) | 8, 11 |
| 22 | 💬 badges (tab/list/buttons/hint) + libs reader | 5 |
| 23 | Brains (8-producer / lab-operator / dialog-output) | 3, 11–15 |
| 24 | E2E scenarios (receive loop + lab dialog) | 21, 15 |
| 25 | Knowledge-sync (specs/skill/registries/timezone) | all |

---

### Task 1: Engine thread plumb — `message_thread_id` through every send path

**Files:**
- Modify: `libs/llm/engine/claude_runner.py` (`run_once`)
- Modify: `libs/telegram/llm_message.py` (`send_llm_text`, `_send_one`)
- Modify: `libs/flows/brain_dialog.py` (`_send_banner`, `_turn_task_body` send,
  `confirm_turn` saved-screen message; `DialogTarget` docstring)
- Test: `tests/libs/llm/engine/test_claude_runner.py` (extend),
  `tests/libs/telegram/test_llm_message.py` (extend),
  `tests/libs/flows/test_brain_dialog.py` (extend)

**Interfaces:**
- Produces: `run_once(bot, chat_id, process_manager, prompt, *, remember=True,
  tool_context=None, message_thread_id: int | None = None)`; `send_llm_text(bot,
  chat_id, text, *, reply_markup=None, message_thread_id: int | None = None)`.
  Every internal `send_message` (placeholder + reply + banner + saved-screen note)
  forwards it; edits/deletes are by `message_id` (no thread arg — Bot API).
- Manager adapter passes nothing (default None) — behaviour-neutral (regression suite
  is the proof).

- [ ] **Step 1: failing tests** — in `test_brain_dialog.py` add:

```python
async def test_send_banner_forwards_thread_id(deps_factory) -> None:
    deps = deps_factory(thread_id=777)  # DialogTarget(chat_id=..., thread_id=777)
    await _send_banner(deps, "boom", None)
    kwargs = deps.bot.send_message.await_args.kwargs
    assert kwargs["message_thread_id"] == 777
```

  and mirrors: `test_run_once_placeholder_in_thread` (placeholder `send_message` gets
  `message_thread_id=777`), `test_send_llm_text_thread_id` (each chunk send carries it),
  `test_turn_reply_sent_into_thread` (the engine reply send). Existing manager-path tests
  (no thread) assert `message_thread_id is None` is passed/omitted → regression pins.
- [ ] **Step 2: run** `pytest tests/libs/flows/test_brain_dialog.py tests/libs/telegram/test_llm_message.py tests/libs/llm/engine/test_claude_runner.py -q` — expect the new tests FAIL
  (`TypeError: unexpected keyword argument`).
- [ ] **Step 3: implement** — add the keyword to the three functions; `brain_dialog`
  reads `deps.target.thread_id` (seam 1 finally honored); update the `DialogTarget`
  comment (no longer "NOT yet honored").
- [ ] **Step 4: run** the same command — PASS; then the potential subset
  (`pytest tests/apps/potential/ -q`) — PASS (manager neutral).
- [ ] **Step 5: commit** `git add libs/llm/engine/claude_runner.py libs/telegram/llm_message.py libs/flows/brain_dialog.py tests/libs/ && git commit -m "feat(engine): plumb message_thread_id through run_once/send_llm_text/brain_dialog"`

**DoD:** all three senders accept+forward the kwarg; manager suite byte-neutral.
**Logging:** none new (transport-level). **Risk:** low; rollback = revert commit.

### Task 2: `ToolContext.confirmed` — write tools refuse pre-✅ (№16a)

**Files:**
- Modify: `libs/llm/mcp/registry.py` (`ToolContext` gains field)
- Modify: `apps/potential/mcp_producer_tools.py` (guard in the 3 writers)
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py`
  (`on_confirm` builds its ToolContext with `confirmed=True`)
- Test: `tests/apps/potential/test_mcp_producer_tools.py` (extend),
  `tests/apps/potential/features/potential_pipeline/handlers/track_b/test_producer_dialog.py`

**Interfaces:**
- Produces: `ToolContext.confirmed: bool = False` (additive, frozen dataclass field —
  probe proved absent). Guard helper in `mcp_producer_tools.py`:

```python
def _not_confirmed(ctx: ToolContext) -> ToolResult | None:
    if not ctx.confirmed:
        return _error(
            "error: not confirmed — present a confirm screen and wait for ✅"
        )
    return None
```

  Applied FIRST in `_run_send_to_lab`, `_run_link_by_passport`,
  `_run_set_switch_program` (and by Tasks 11/13 writers). Read-only tools +
  `mark_messages_seen` (Task 12) exempt. Lab intake tools untouched (auto-commit
  surface — LOCKED «analyses auto-commit»).

- [ ] **Step 1: failing tests**

```python
async def test_send_to_lab_refuses_unconfirmed(ctx_factory) -> None:
    ctx = ctx_factory(confirmed=False)
    out = await _run_send_to_lab({"contact_id": 1, "lab_id": 1,
        "program": "surrogate", "appointment_date": "2026-07-06",
        "passport_id": 1}, ctx)
    assert out.get("is_error") is True
    assert "not confirmed" in out["content"][0]["text"]
```

  + parametrized over the three writers; + `test_on_confirm_toolcontext_confirmed`
  (adapter: the ✅-turn ToolContext has `confirmed=True`; the `feed_input` turn's has
  `False`).
- [ ] **Step 2:** `pytest tests/apps/potential/test_mcp_producer_tools.py -q` — FAIL
  (`TypeError: unexpected keyword 'confirmed'` from the factory → red).
- [ ] **Step 3: implement** field + guards + `on_confirm` passes `confirmed=True`.
- [ ] **Step 4:** same command + `test_producer_dialog.py` — PASS; existing confirmed-path
  tool tests updated to build `confirmed=True` contexts (enumerate: every `_run_*` call
  in `test_mcp_producer_tools.py` — one fixture change).
- [ ] **Step 5: commit** `git commit -m "feat(mcp): ToolContext.confirmed — write tools refuse before the ✅ turn"`

**DoD:** an unconfirmed write returns `error:` (logged
`producer_tool_*_refused reason="not confirmed"` at INFO); ✅ path unchanged.
**Risk:** a missed guard is caught by the parametrized test; rollback = revert.

### Task 3: Engine markers `[[FACTS:]]` + `[[PHOTO:]]` + outcome cross-check (№16b, №12-engine)

**Files:**
- Modify: `libs/flows/brain_dialog.py` (marker split fns; photo send; FACTS stash)
- Modify: `libs/llm/mcp/registry.py` (`ToolSignals.photo_file_ids`)
- Modify: `apps/potential/services/producer_outcome.py` (`ConfirmOutcome.sent_payload:
  dict[str, Any] | None = None` — `outcome()` returns the newest `SENT_TO_LAB` event's
  payload when `sent` is True; THIS task owns the field, Task 11 only adds arms)
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py`
  (persist whitelist; FACTS cross-check in `_on_success` path)
- Test: `tests/libs/flows/test_brain_dialog.py`,
  `tests/apps/potential/services/test_producer_outcome.py` (sent_payload),
  `tests/apps/potential/features/potential_pipeline/handlers/track_b/test_producer_dialog.py`

**Interfaces (produces):**

```python
FACTS_PREFIX = "[[FACTS:"; PHOTO_PREFIX = "[[PHOTO:"  # suffix "]]" shared
def split_facts_line(text: str) -> tuple[str, str | None]: ...   # raw JSON str
def split_photo_line(text: str) -> tuple[str, str | None]: ...   # file_id
```

- Engine `_turn_task_body`: after `split_toast_line` — `body, facts = split_facts_line
  (body)`; on a confirm `update_data(confirm_facts=facts)` (None overwrites stale).
  Then `body, photo_id = split_photo_line(body)`; if `photo_id`:
  whitelist = FSM `identity_photo_ids` (list[str]); not whitelisted →
  `logger.warning("brain_dialog_photo_rejected", file_id=photo_id)` + plain text send;
  whitelisted → `bot.send_photo(chat_id, photo=photo_id,
  message_thread_id=…, caption=md_to_telegram_html(body)[:handled], reply_markup=kb,
  parse_mode="HTML")`; if the HTML caption exceeds 1024 → send photo (no caption) +
  `send_llm_text` follow-up carrying the keyboard (C25: sendPhoto mocked).
- `ToolSignals.photo_file_ids: list[str] = field(default_factory=list)` (probe: absent).
  `search_identity` (Task 13) appends; the adapter's `on_dialog_input` AFTER `feed_input`
  cannot see the turn end — instead the ENGINE persists: at the end of a successful turn,
  `if tool_context.signals.photo_file_ids: update_data(identity_photo_ids=[…existing,
  …new])` (engine-side — it already owns the FSM ledger).
- Producer adapter `on_confirm._on_success`: when `outcome.sent` — take the newest
  `SENT_TO_LAB` payload from `ConfirmOutcome.sent_payload` (added by THIS task — the
  events are already re-read inside `ProducerOutcomeService.outcome`), parse FSM
  `confirm_facts` JSON and compare keys `appointment_date`/`lab_id`/`program`; mismatch
  OR `confirm_facts is None` → `logger.error("brain_dialog_outcome_mismatch",
  facts=…, payload_slice=…)` + send bilingual banner
  `ProducerDialogTemplates.outcome_mismatch_banner()` («⚠️ Отправка прошла, но карточка
  могла сохраниться не так, как в подтверждении — откройте карточку и проверьте» / UZ) +
  `state.clear()` and SKIP the collapse (the send happened — no false failure, no
  duplicating re-✅; §D-4.16). JSON parse failure of the facts line → same path
  (contract violation).

- [ ] **Step 1: failing tests** — engine: `test_split_facts_line_strips_and_returns`,
  `test_split_photo_line`, `test_photo_marker_rejected_when_not_whitelisted`,
  `test_photo_marker_sends_photo_with_keyboard` (whitelisted → `bot.send_photo`
  awaited with `reply_markup`), `test_confirm_stashes_facts` (FSM `confirm_facts`),
  `test_photo_caption_overflow_falls_back` (>1024 → photo + follow-up text). Adapter:
  `test_confirm_facts_mismatch_shows_honest_banner` (outcome ok + facts date differs →
  no collapse, banner text, `state` cleared), `test_missing_facts_on_dispatch_errors`.
- [ ] **Step 2:** `pytest tests/libs/flows/test_brain_dialog.py -q` — FAIL (ImportError:
  `split_facts_line`).
- [ ] **Step 3: implement** (split fns mirror `split_toast_line` — structural whole-line
  only). Keep functions ≤ 40 lines; photo branch extracted `_send_reply(deps, body,
  keyboard, photo_id)`.
- [ ] **Step 4:** engine + adapter test files PASS; potential subset green.
- [ ] **Step 5: commit** `git commit -m "feat(engine): [[FACTS:]] cross-check + [[PHOTO:]] whitelisted photo confirms"`

**DoD:** marker lines never reach the manager; non-whitelisted photo id can never be
posted; a wrong-date dispatch surfaces `brain_dialog_outcome_mismatch` in the error topic.
**Logging:** `brain_dialog_photo_rejected` (warning), `brain_dialog_outcome_mismatch`
(error). **Risk:** caption-overflow edge — covered by explicit test.

### Task 4: Events + fold — receive state machine (№2)

**Files:**
- Modify: `apps/potential/models/enums.py` (6 `EventType` members +
  `ReasonCode.LAB_NO_SHOW = "lab_no_show"`)
- Modify: `apps/potential/models/analyses_state.py` (`Deviation` + 3 fields)
- Modify: `apps/potential/services/track_state/compute_analyses.py`
- Test: `tests/apps/potential/services/track_state/test_compute_analyses_receive.py` (NEW),
  extend `tests/apps/potential/services/track_state/test_compute_mutations_s36.py` only if
  its enumerations break (it greps SGs — verify in Step 4).

**Interfaces (produces):**

```python
class EventType(StrEnum):  # additions (foundation §9 names)
    LAB_CAME = "lab_came"
    LAB_NO_SHOW = "lab_no_show"
    ANALYSES_COLLECTED = "analyses_collected"
    LAB_MESSAGE = "lab_message"
    PARTNER_MESSAGES_SEEN = "partner_messages_seen"
    IDENTITY_CHECK_PENDING = "identity_check_pending"

@dataclass(frozen=True, slots=True)
class Deviation:
    panel_item: str
    name: str
    value: str
    unit: str
    reference: str
    flag: Literal["above", "below"]

@dataclass(frozen=True, slots=True)
class AnalysesState:  # NEW fields (probe: absent)
    send_id: int | None = None
    came_on: date | None = None
    deviations: tuple[Deviation, ...] = ()
```

Fold branches (`compute_analyses`), all `send_id`-anchored (§D-4.2, archive D8#4):
- `SENT_TO_LAB`: additionally stash `send_id=int(p["send_id"])` into the ACTIVE state.
- `LAB_CAME`: accepted iff `state.kind is ACTIVE and p.get("send_id") == state.send_id`
  → `replace(state, came_on=parse_iso_date(str(p["came_on"])))`; else `continue` +
  `logger.debug("lab_event_stale_send")`.
- `ANALYSES_COLLECTED`: ACTIVE + match → CLOSED_SUCCESS, `closed_at=collected_on`,
  `submitted_at=collected_on`, `deviations=_parse_deviations(p.get("deviations"))`
  (malformed entry skipped with `deviation_payload_malformed` warning — C22),
  `closed_event_id=ev.id`, chain reset, `appointment_event_id=None`; `full_*` carried;
  **`send_id` KEPT on the closed state** (Task 8's clean-panel render arm keys on
  `send_id is not None` to tell a lab-collected close from a legacy manual one; a fresh
  `AnalysesState(...)` construction that drops it silently kills the
  «✅ Отклонений не обнаружено…» line — test-pinned).
- `LAB_NO_SHOW`: ACTIVE + match → CLOSED_NEGATIVE,
  `closed_reason_code=ReasonCode.LAB_NO_SHOW.value`, `closed_at=on_date`,
  `full_ru`/`full_uz` = `""` (the render supplies the bare-fact line — Task 8; the lab
  knows no reason), keep `send_id` on the closed state (the resolve path needs it).
- `ACTION_CANCELLED` branch extended: accept ALSO when
  `p.get("supersedes_send_id") == state.send_id and
  state.closed_reason_code == ReasonCode.LAB_NO_SHOW.value` (the after-red reasoned
  close; chain is already reset) → overwrite `closed_reason_code=NO_SHOW.value`,
  `full_*` from payload, `closed_event_id=ev.id` (last-event-wins).
- `LAB_MESSAGE`/`PARTNER_MESSAGES_SEEN`/`IDENTITY_CHECK_PENDING`: ignored by THIS fold
  (read-models in Task 5).

- [ ] **Step 1: failing tests** (probe-proven red: fields absent, `EventType.LAB_CAME`
  absent):

```python
def test_lab_came_sets_came_on(make_event) -> None:
    evs = [make_event(EventType.SENT_TO_LAB, {"send_id": 5,
               "appointment_date": "2026-07-06"}),
           make_event(EventType.LAB_CAME, {"send_id": 5,
               "came_on": "2026-07-06"})]
    st = compute_analyses(evs, now=date(2026, 7, 6))
    assert st.kind is TrackBStageKind.ACTIVE
    assert st.came_on == date(2026, 7, 6) and st.send_id == 5
```

  + `test_stale_send_id_ignored` (LAB_CAME with send_id=4 → came_on None),
  `test_collected_closes_success_with_deviations`,
  `test_lab_no_show_autocloses_negative`,
  `test_reasoned_close_after_lab_no_show_supersedes` (ACTION_CANCELLED with
  `supersedes_send_id=5` after LAB_NO_SHOW → reason becomes `no_show`, full_ru kept),
  `test_reasoned_close_without_supersede_still_ignored_when_no_chain`,
  `test_malformed_deviation_entry_skipped`, plus a hypothesis property:
  fold never raises over shuffled/duplicated receive events (order-robust, foundation §9).
- [ ] **Step 2:** `pytest tests/apps/potential/services/track_state/test_compute_analyses_receive.py -q` — FAIL (AttributeError `LAB_CAME`).
- [ ] **Step 3: implement** enums + dataclass + branches (+`_parse_deviations` helper,
  narrow `except (KeyError, TypeError, ValueError)` per entry).
- [ ] **Step 4:** file PASS + `pytest tests/apps/potential/services/track_state/ -q` PASS
  (legacy branches untouched — read-compat pins stay green).
- [ ] **Step 5: commit** `git commit -m "feat(fold): lab receive events — came/collected/no-show with send_id anchoring"`

**DoD:** the four scenarios of §D-2.1 fold exactly as specified; legacy history folds
byte-identical (existing s36 suite green). **Risk:** payload drift — deviations parser
tolerant; rollback = revert (no migration in this task).

### Task 5: 💬 unseen + pending-identity read-models + mig `potential/003`

**Files:**
- Create: `db/migrations/potential/003_unseen_partial_index.sql`
- Modify: `apps/potential/models/list_page.py` (`CandidateRow.unseen_lab_msgs: int = 0`)
- Modify: `apps/potential/models/card_data.py` (`PotentialCardData.unseen_lab_msgs: int
  = 0`, `pending_identity: PendingIdentity | None = None`)
- Create: `apps/potential/models/pending_identity.py`
- Modify: `apps/potential/services/track_state/fold.py` (compute both in the shared fold)
- Test: `tests/apps/potential/services/track_state/test_unseen_and_pending.py` (NEW)

**Interfaces (produces):**

```python
@dataclass(frozen=True, slots=True)
class PendingIdentity:
    other_contact_id: int
    matched_on: tuple[str, ...]

def compute_unseen_lab_msgs(events: list[CandidateEvent]) -> int: ...
def compute_pending_identity(
    events: list[CandidateEvent],
) -> PendingIdentity | None: ...
```

- `compute_unseen_lab_msgs`: count of `LAB_MESSAGE` with `payload.direction == "lab"`
  and `id >` the max `PARTNER_MESSAGES_SEEN.payload.up_to_event_id` (0 when none).
  Section fixed `"analyses"` in 1г (payload carries `section`; the counter filters on it
  so Conveyor-2 reuses the model).
- `compute_pending_identity`: last `IDENTITY_CHECK_PENDING` NOT followed by a
  `CONTACT_LINK_SUSPECTED` whose `payload.other_contact_id` matches (confirmed True or
  False both clear — §D-4.3 «cleared by the next CONTACT_LINK_SUSPECTED for the same
  pair»).
- Wired in `fold.py` into BOTH `build_candidate_row` and the card fold (single source).
- Migration (potential owns `candidate_events` — hand-off GOTCHA):

```sql
-- 1г §D-4.8 (Gemini F5): the unseen counter reads only the two message event
-- types — a thin partial slice, so list/tab aggregates never scan full histories.
CREATE INDEX IF NOT EXISTS idx_candidate_events_partner_msgs
    ON call_bot.candidate_events (contact_id, id DESC)
    WHERE event_type IN ('lab_message', 'partner_messages_seen');
```

- [ ] **Step 1: failing tests** — `test_unseen_counts_only_lab_direction`,
  `test_seen_marker_clears_up_to_id`, `test_unseen_zero_when_no_messages`,
  `test_pending_identity_set_and_cleared_by_refuted_pair`,
  `test_pending_identity_cleared_by_confirmed_pair`,
  `test_candidate_row_carries_unseen` (probe-proven: field absent).
- [ ] **Step 2:** run new file — FAIL (ImportError `compute_unseen_lab_msgs`).
- [ ] **Step 3: implement** + wire fold + models.
- [ ] **Step 4:** new file + `pytest tests/apps/potential/ -q` PASS; fresh-DB migration
  count check: `tests/` migration-count pin if present — grep `28` in tests, bump to the
  new count in the SAME step (Step 4 records the exact file:line found).
- [ ] **Step 5: commit** `git commit -m "feat(potential): 💬 unseen + pending-identity read-models + partial index"`

**DoD:** counters pure-fold (restart-proof by construction, no Redis state — §D-4.8);
index present on a fresh test DB. **Risk:** migration count pin — handled in Step 4.

### Task 6: `CandidateLabSink` port + potential adapter + provider (№1)

**Files:**
- Modify: `libs/lab_link/__init__.py` (port; stdlib/typing only)
- Create: `apps/potential/adapters/__init__.py`, `apps/potential/adapters/lab_sink.py`
- Create: `apps/potential/providers/lab_sink.py` (auto-discovered — zero edits elsewhere)
- Modify: `tests/libs/lab_link/test_port_boundary.py` (extend: lab never imports
  `apps.potential`)
- Test: `tests/apps/potential/adapters/test_lab_sink.py` (NEW)

**Interfaces (produces; §D-4.1 verbatim):**

```python
class CandidateLabSink(Protocol):
    async def lab_came(
        self, *, contact_id: int, send_id: int, came_on: date
    ) -> None: ...
    async def lab_no_show(
        self, *, contact_id: int, send_id: int, on_date: date
    ) -> None: ...
    async def analyses_collected(
        self, *, contact_id: int, send_id: int,
        collected_on: date, deviations: list[dict[str, str]],
    ) -> None: ...
    async def lab_message(
        self, *, contact_id: int, send_id: int | None,
        text_uz: str, text_ru: str, file_ids: list[str],
        reply_to_message_id: int | None = None,
        created_by: int = 0,
    ) -> None: ...
```

- `EventCandidateLabSink(pool: asyncpg.Pool)` — writes `candidate_events` rows directly
  (`$1` params); idempotency per C17 (SELECT-then-skip on
  `(contact_id, event_type, payload->>'send_id')`); `lab_message` resolves
  `reply_to_event_id` per C12 (one SELECT over the contact's
  `LAB_MESSAGE(direction='manager')` rows matching `payload->>'topic_message_id'`);
  payloads: `lab_came{send_id, came_on}`, `lab_no_show{send_id, on_date}`,
  `analyses_collected{send_id, collected_on, deviations}`,
  `lab_message{send_id?, direction:"lab", section:"analyses", text_uz, text_ru,
  file_ids, reply_to_event_id?}`. `created_by` = operator telegram id.
- Provider `LabSinkProvider` — **APP scope** `@provide → CandidateLabSink` from the
  Pool (Gemini F1 reconciliation: the APP-scoped `LabIntakeService` consumes it, and an
  APP dep cannot resolve REQUEST providers; a pool-only stateless writer at APP scope is
  the established `LabIntakeService`/DI-§15 precedent, not a DI-rule-2 violation —
  recorded deliberately here so Execute doesn't "fix" it to REQUEST).
- Boundary: `apps/lab` will consume ONLY the `libs.lab_link` name; extend the AST
  drift-lock: no file under `apps/lab` contains `apps.potential` import path.

- [ ] **Step 1: failing tests** — `test_lab_came_writes_event`,
  `test_double_write_skipped_idempotent` (call twice → one row),
  `test_lab_message_resolves_reply_event`, `test_lab_message_no_reply_is_free_note`,
  boundary-lock extension. Repo tests use the real test DB (`cleanup_pg` conftest
  pattern, testing.md §11).
- [ ] **Step 2:** run — FAIL (ImportError `CandidateLabSink`).
- [ ] **Step 3: implement** port + adapter + provider.
- [ ] **Step 4:** new tests + `pytest tests/libs/lab_link/ tests/apps/potential/adapters/ -q` PASS; BLAST check: `tests/apps/potential/providers/test_providers.py` builds
  `make_async_container(_StubInfra(), *get_all_providers())` — the new provider needs
  only `asyncpg.Pool` (already stubbed) → build stays green (run it).
- [ ] **Step 5: commit** `git commit -m "feat(lab-link): CandidateLabSink reverse port + potential event adapter"`

**DoD:** port import-clean (AST lock), adapter idempotent, reply pairing resolved.
**Logging:** `lab_sink_event_written` INFO (contact_id, send_id, event_type),
`lab_sink_skipped_duplicate` INFO. **Risk:** none user-facing until Task 7 wires it.

### Task 7: Lab-side sink wiring — came / no-show / collected (№1 wiring)

**Files:**
- Modify: `apps/lab/services/send_service.py` (`__init__` gains
  `sink: CandidateLabSink | None = None`; calls in `mark_came`/`mark_no_show`)
- Modify: `apps/lab/services/lab_intake_service.py` (`mark_collected` post-commit sink
  call with the deviations payload)
- Modify: `apps/lab/providers/lab.py` + `apps/lab/providers/intake.py` (inject the sink)
- Test: `tests/apps/lab/services/test_send_service_sink.py` (NEW),
  `tests/apps/lab/services/test_intake_collected_sink.py` (NEW)

**Interfaces:**
- Consumes: `CandidateLabSink` (Task 6), `deviations(snap)` from
  `apps/lab/models/snapshot.py` (verified shape: `list[tuple[str, Parameter]]`).
- Sink call AFTER the service's own transaction commits (§D-4.1); rows with
  `send.contact_id is None` (pre-1c) skip; ANY sink exception →
  `logger.exception("lab_sink_write_failed", send_id=…)` and the lab flow continues.
- Deviations serialize: `[{"panel_item": pi, "name": p.name, "value": p.value,
  "unit": p.unit, "reference": p.reference, "flag": p.flag} for pi, p in
  deviations(snapshot)]` — `came_on`/`collected_on`/`on_date` = `business_today()`.

- [ ] **Step 1: failing tests** — `test_mark_came_calls_sink` (AsyncMock sink awaited
  with contact_id/send_id/came_on), `test_mark_no_show_calls_sink`,
  `test_null_contact_skips_sink`, `test_sink_failure_never_breaks_lab_ui`
  (sink raises → `mark_came` completes, error logged via `capture_logs`),
  `test_mark_collected_passes_deviations` (snapshot with one `above` param → payload
  list serialized).
- [ ] **Step 2:** run — FAIL (`TypeError: unexpected keyword 'sink'`).
- [ ] **Step 3: implement**; BOTH lab providers inject the port TYPE
  (`CandidateLabSink` from `libs.lab_link`) — resolvable everywhere because
  `LabSinkProvider` registers it at APP scope (Task 6, Gemini F1 note); `SendService`
  (REQUEST) and `LabIntakeService` (APP) each gain the ctor kwarg.
- [ ] **Step 4:** `pytest tests/apps/lab/ -q` PASS (board/intake suites untouched).
- [ ] **Step 5: commit** `git commit -m "feat(lab): sink wiring — came/no-show/collected flow into candidate_events"`

**DoD:** an operator ✅-arrival on a 1c-dispatched girl produces a `lab_came` row; sink
outage leaves the board fully functional + pages the topic. **Risk:** double-write on
poller replay — idempotency (Task 6) covers.

### Task 8: Receive renders — card 🔵/🟢+deviations/🔴, idle 🔴, accordion, pending line (№3)

**Files:**
- Modify: `apps/potential/features/potential_pipeline/render/track_b_analyses_line.py`
- Modify: `apps/potential/features/potential_pipeline/render/idle_line.py`
- Modify: `apps/potential/features/potential_pipeline/render/main_card.py`
  (`_build_card_body` pending-identity line) +
  `render/sub_track_b_menu.py` (same line above the buttons)
- Modify: `apps/potential/features/potential_pipeline/templates/analysis_templates.py`
  (new bilingual strings)
- Test: `tests/apps/potential/features/potential_pipeline/render/test_receive_lines.py`
  (NEW) + extend `render/test_no_hint_lines.py` neighbours only if broken.

**Interfaces (template methods — all `_t(ru, uz)`, `@staticmethod`):**

```python
class ReceiveTemplates:  # in analysis_templates.py
    @staticmethod
    def came_today() -> str: ...      # «сегодня сдаёт анализы»
    @staticmethod
    def waiting_results(days: int) -> str: ...  # «ждём результат N дн.»
    @staticmethod
    def lab_no_show_fact() -> str: ...  # «Лаборатория: девушка не пришла»
    @staticmethod
    def no_deviations() -> str: ...
    # «✅ Отклонений не обнаружено — все показатели в норме»
    @staticmethod
    def deviation_line(d: Deviation) -> str: ...
    # «• {name}: {value} {unit} (норма {reference}) ↑/↓»
    @staticmethod
    def pending_identity_line() -> str: ...  # «⚠️ жду ответа: та же ли девушка»
    @staticmethod
    def pending_identity_full(other_contact_id: int) -> str: ...
```

Render rules (§D-4.3, exhaustively):
- ACTIVE, `came_on is None` → today's 🟡/🟠 branch UNCHANGED, but accordion gate
  REMOVED (C8): `full_ru=state.full_ru` always (probe-proven red).
- ACTIVE, `came_on == today` → `🔵 🧪 {ReceiveTemplates.came_today()}`;
  `came_on < today` → `🔵 🧪 {format_day_month_short(came_on)} {waiting_results(N)}`,
  `N=(today - came_on).days` (C24). Never 🟠/⚠️ after came.
- CLOSED_SUCCESS: line unchanged (`🟢 🧪 {date}`); accordion = deviations block when
  `state.deviations` non-empty (one `deviation_line` per item, ↑ for `above`, ↓ for
  `below` — colour-free words, owner colour-blind), else when `closed_event_id` came
  from `ANALYSES_COLLECTED`… — simpler and honest: `state.deviations` empty AND
  `state.send_id is not None` (a lab-collected close) → `no_deviations()`; a legacy
  `ANALYSIS_SUBMITTED` close (send_id None) keeps `full_*` (read-compat).
- CLOSED_NEGATIVE: `closed_reason_code == "lab_no_show"` → `🔴 🧪 {date}` and the
  accordion body = `lab_no_show_fact()` (code-set bilingual — fold left full_* empty);
  any other reason → today's `❌ 🧪 {date}` + `full_*`.
- Idle line (C9, probe-proven): analyses candidate carries its reason; winner status
  icon: analyses + `lab_no_show` → 🔴 (extend `_IdleCandidate` with
  `reason_code: str | None = None`, filled only by the analyses arm).
- Pending identity: card body (after track lines) + track-B submenu body get
  `pending_identity_line()` + `format_full_text_block` accordion with
  `pending_identity_full(...)` when `card.pending_identity` is not None. NOT the list.

- [ ] **Step 1: failing tests** — `test_active_came_today_blue`,
  `test_active_waiting_days_line` (came 3 days ago → «3»),
  `test_active_accordion_no_longer_gated` (red probe evidence),
  `test_closed_success_deviation_block`, `test_closed_success_clean_panel_line`,
  `test_closed_lab_no_show_red_line_and_fact_accordion`,
  `test_idle_lab_no_show_red` (expected `💤 🔴 🧪` — probe shows ❌ today),
  `test_pending_identity_line_on_card_and_submenu`, `test_uz_branch`
  (`_lang_var.set("uz")` over every new template — templates.md §11).
- [ ] **Step 2:** run new file — FAIL.
- [ ] **Step 3: implement** (templates first, then renders).
- [ ] **Step 4:** new + `pytest tests/apps/potential/features/potential_pipeline/render/ -q`
  PASS (existing circle/blockquote pins updated ONLY where the accordion ungate shifts
  expected text — enumerate hits in the step output).
- [ ] **Step 5: commit** `git commit -m "feat(render): receive states — blue wait, deviations accordion, red lab no-show, pending identity"`

**DoD:** all §D-2.1/§D-2.2/§D-2.3 shapes render; UZ test per template.
**Risk:** existing render pins — Step 4 enumerates; rollback revert.

### Task 9: advisor_context + report funnel learn the receive events (№4)

**Files:**
- Modify: `apps/potential/services/advisor_context.py`
- Modify: `apps/potential/services/report/summary_tables.py` (FunnelColumn.ANALYSES),
  `apps/potential/services/report/event_query.py` (no-show predicate),
  `apps/potential/services/report/detailed_rows.py` (`_ChainBuilder` registry rows)
- Test: `tests/apps/potential/services/test_advisor_context_receive.py` (NEW),
  `tests/apps/potential/services/report/test_report_receive_events.py` (NEW)

**Interfaces:**
- `_EVENT_RENDERERS` additions: `LAB_CAME` → `"came to the lab on {came_on}"`,
  `LAB_NO_SHOW` → `"lab reported a no-show"`, `ANALYSES_COLLECTED` →
  `"analyses collected ({n} deviations)"`, `LAB_MESSAGE` →
  `"lab message: «{text_ru}»"` / manager direction → `"question to the lab: «…»"`,
  `PARTNER_MESSAGES_SEEN` → skipped (register a renderer returning
  `"lab messages read"` — the brain needs the read-marker for its unread duty? NO:
  §D-4.4 says «messages-seen skipped» — EXCLUDE it via the existing generic-fallback
  suppression: add it to a new `_HIDDEN_EVENTS` frozenset checked in `_render_event`
  callers… simplest: renderer returns `""` and `build_advisor_context` filters empty
  lines), `IDENTITY_CHECK_PENDING` → `"identity confirmation pending (contact {id})"`.
- `_LAB_EVENTS` (HistoryScope.LAB allow-list) += `LAB_MESSAGE`, `ANALYSES_COLLECTED`
  (§D-4.4 — its own uploads + Q&A, never routing).
- `_analyses_part`: ACTIVE + `an.came_on` → detail `" (came {came_on}, waiting)"`.
- Report: `summary_tables.py:83` → `eq.has(win, ANALYSIS_SUBMITTED) or eq.has(win,
  ANALYSES_COLLECTED)`; `event_query`: extend `cancelled(events, "no_show")` truth to
  ALSO count `LAB_NO_SHOW` events (add explicit branch — the funnel's no-show); NOTE the
  reasoned close after red writes ACTION_CANCELLED(no_show) → dedupe: a girl counts
  once per `has()` semantics (boolean — no double count).
- `_ChainBuilder`: `_on_lab_came` (sub-row on ANALYSES block, label «пришла»),
  `_on_lab_no_show` (close FAIL), `_on_analyses_collected` (close OK), `_on_lab_message`
  (sub-row with `_full`-style text from `text_ru`) + `_HANDLERS` registry lines
  (one method + one line each — the shipped registry pattern).

- [ ] **Step 1: failing tests** — advisor: each new renderer line appears in
  `build_advisor_context` output; `PARTNER_MESSAGES_SEEN` absent; LAB scope includes a
  lab message but excludes `SENT_TO_LAB`. Report: collected counts the funnel ANALYSES
  column; `LAB_NO_SHOW` marks the no-show; ChainBuilder rows land on the ANALYSES block.
- [ ] **Step 2:** run — FAIL (KeyError/absent lines).
- [ ] **Step 3–4: implement → green** (`pytest tests/apps/potential/services/ -q`).
- [ ] **Step 5: commit** `git commit -m "feat(report+advisor): receive events visible to the brain and the funnel"`

**DoD:** the brain sees came/collected/messages in HISTORY (its own state truth);
funnel counts brain-era girls. **Risk:** dashboard key stability — event names are NEW
(no rename).

### Task 10: `LabDispatcher.cancel_send` + `deliver` + lab adapter + mig call_bot/020 (№6 infra)

**Files:**
- Modify: `libs/lab_link/__init__.py` (port methods), `apps/lab/adapters/lab_link.py`
- Modify: `apps/lab/services/send_service.py` (`cancel_send`),
  `apps/lab/services/board_service.py` (`deliver_message`),
  `apps/lab/models/enums.py` (`LabSendStatus.CANCELLED = "cancelled"`),
  `apps/lab/features/board/render.py` (cancelled caption branch «Перенесено»),
  `apps/lab/repositories/lab_repo.py` (`mark_cancelled`),
  `apps/lab/config.py` (`LabConfig.language`, `.general_topic_id` + forwarding),
  `apps/lab/repositories/lab_partners_repo.py` (row fields + `set_general_topic_id`)
- Create: `db/migrations/call_bot/020_lab_general_topic.sql`
- Test: `tests/apps/lab/services/test_cancel_send.py`,
  `tests/apps/lab/services/test_deliver.py`, `tests/apps/lab/adapters/`
  (extend `test_lab_link_adapter.py`)

**Interfaces (produces):**

```python
class LabDispatcher(Protocol):
    async def create_send(...) -> int: ...          # unchanged
    async def cancel_send(self, send_id: int, *, reason: str) -> None: ...
    async def deliver(
        self, *, lab_id: int, send_id: int | None, text_uz: str,
        files: list[tuple[str, str]],   # (file_id, "photo" | "document")
    ) -> int: ...   # returns the posted topic message_id (the Q anchor, C12)
```

```sql
-- 1г C3: the lab's «❓ Общие вопросы» topic — persisted so a message in
-- thread X reverse-resolves as "general" after any Redis flush. Additive.
ALTER TABLE call_bot.lab_partners
    ADD COLUMN IF NOT EXISTS general_topic_id bigint;
```

- `SendService.cancel_send(send_id, *, reason)`: idempotent (already-cancelled → no-op
  + `lab_send_cancel_noop` info); `repo.mark_cancelled(send_id, reason, created_by=0)`
  (status→`cancelled` + `lab_events` row `{"event_type": "cancelled", payload
  {"reason"}}` in ONE txn — the shipped `_transition` pattern); board card caption BY
  REASON (owner re-check fix): `reason="rescheduled"` → «Перенесено»,
  `reason="closed_by_manager"` → «Отменено» (UZ strings via the board templates +
  `force_uz`, one `_t` pair each) + empty keyboard; live topic → `topics.delete_topic`
  + `forget_thread` + `mark_topic_swept` (the mark_no_show pattern verbatim).
- `BoardService.deliver_message(*, lab_id, send_id, text_uz, files) -> int`:
  `send_id` set → `open_topic(send_id, operator_id=0)` (create/rebuild machinery
  reused) then `bot.send_message(chat_id=cfg.group_id, message_thread_id=thread,
  text=text_uz, parse_mode=None)`. Media: a Telegram photo file_id cannot ride
  `sendDocument`, so the caller supplies the KIND it captured —
  `files: list[tuple[str, str]]` of `(file_id, "photo" | "document")`, each sent via
  `send_photo`/`send_document` accordingly (the port `deliver` carries the same shape).
  `send_id is None` → general topic:
  `general_topic_id` or `TopicService.ensure_personal_topic(group_id,
  key=f"lab_general:{lab_id}", name="❓ Общие вопросы")` + persist via
  `set_general_topic_id`. Returns the TEXT message's id (the Q anchor for C12).
  Prefix: the port CALLER passes the already-prefixed text (manager name — Task 12).
- `LabEventType.CANCELLED = "cancelled"` member.
- `registry_from_partners` forwards `language` + `general_topic_id` (C18); reader row
  gains both.

- [ ] **Step 1: failing tests** — `test_cancel_send_marks_and_repaints`,
  `test_cancel_send_idempotent`, `test_cancel_deletes_live_topic`,
  `test_deliver_to_girl_topic_returns_message_id`,
  `test_deliver_general_creates_and_persists_topic` (first call creates + column set;
  second call reuses), `test_deliver_sends_media_by_kind`, adapter conformance pin.
- [ ] **Step 2:** run — FAIL (port method absent).
- [ ] **Step 3–4: implement → green** (`pytest tests/apps/lab/ tests/libs/lab_link/ -q`).
  BLAST: `LabConfig` ctor gains fields with defaults (`language="uz"`,
  `general_topic_id=None`) so the 17-file 1c test fixture population stays green — run
  `pytest tests/apps/lab/ -q` to prove.
- [ ] **Step 5: commit** `git commit -m "feat(lab-link): cancel_send + deliver — reschedule/Q&A infrastructure"`

**DoD:** cancel is idempotent + loud; deliver reaches girl/general topics with media;
migration additive. **Logging:** `lab_send_cancelled_started/_completed`,
`lab_deliver_started/_completed` (lab_id, send_id, message_id). **Risk:** topic churn —
reuses shipped SET-NX machinery.

### Task 11: Tools `reschedule_send` + `close_send` + outcome arms (№6a)

**Files:**
- Modify: `apps/potential/mcp_producer_tools.py` (2 new tools + registration)
- Modify: `apps/potential/services/producer_outcome.py` (C15 arms +
  `ConfirmOutcome.sent_payload: dict[str, Any] | None = None` for the Task 3 cross-check)
- Test: `tests/apps/potential/test_mcp_producer_tools.py` (extend),
  `tests/apps/potential/services/test_producer_outcome.py` (extend)

**Interfaces (produces; both confirm-gated via `_not_confirmed`, surface
`{MANAGER_ANALYSES}`, roles=∅):**
- `reschedule_send(contact_id, new_date, full_ru?, full_uz?)` — CODE: fold must be
  ACTIVE with a `send_id` (else `refused:`; C16 covers the pre-1c ACTIVE case);
  resolve the ACTIVE send's `lab_id`/`program`/`passport_id` from the newest
  `SENT_TO_LAB` event with `payload.send_id == state.send_id`; `new_date` ISO-validated
  (`_parse_date` — garbage refuses); `dispatcher.cancel_send(old, reason="rescheduled")`
  → `dispatcher.create_send(…, appointment_date=new_date, note_uz="")` (same passport
  file id + name — from the passports repo row of `passport_id`; ownership re-checked
  like `send_to_lab`) → `SENT_TO_LAB` event payload gains `supersedes_send_id=old`,
  `is_retake` = the fold's flag (a reschedule keeps the CURRENT round — is_retake
  carried from state, not recomputed); event-write-failure branch mirrors
  `send_to_lab` review [5] (success + `producer_tool_send_event_write_failed`).
- `close_send(contact_id, close_date?, full_ru, full_uz)` — `full_*` REQUIRED (refusals
  always written §D-4.6); CODE: fold ACTIVE **or** (CLOSED_NEGATIVE with
  `closed_reason_code == "lab_no_show"`); when ACTIVE with a live send →
  `cancel_send(reason="closed_by_manager")`; write `ACTION_CANCELLED` payload
  `{"kind": "analysis", "reason_code": "no_show", "cancel_date": close_date or
  business_today().isoformat(), "supersedes_send_id": state.send_id, "full_ru", 
  "full_uz"}` — the Task 4 fold accepts both the live-chain and the after-red path.
- `ProducerOutcomeService.outcome`: arms += new `ACTION_CANCELLED` /
  `IDENTITY_CHECK_PENDING` (C15). (`sent_payload` already exists — Task 3 added it.)
- Age gate: BOTH tools call the Task 16 `_age_blocked` program gate (reschedule
  re-dispatches — surrogate>40 must refuse here too; §D-4.13 names the three dispatch
  writers incl. `reschedule_send`).

- [ ] **Step 1: failing tests** — `test_reschedule_cancels_and_recreates`
  (dispatcher mock: cancel then create awaited; event has `supersedes_send_id`),
  `test_reschedule_refuses_when_not_active`, `test_reschedule_refuses_pre1c_active`
  (ACTIVE with send_id=None), `test_reschedule_bad_date_refuses`,
  `test_close_active_cancels_send_and_writes_reasoned_close`,
  `test_close_after_lab_no_show_needs_no_live_send`,
  `test_close_requires_full_texts`, `test_outcome_close_arm`,
  `test_outcome_sent_payload_exposed`, all with `confirmed=True` fixtures.
- [ ] **Step 2:** run — FAIL (tool not registered).
- [ ] **Step 3–4: implement → green** (`pytest tests/apps/potential/ -q`).
- [ ] **Step 5: commit** `git commit -m "feat(producer): reschedule_send + close_send tools with code seatbelts"`

**DoD:** both flows work end-to-end against mocked dispatcher; fold accepts their
events (Task 4 tests already pin). **Logging:**
`producer_tool_reschedule_send_started/_completed/_refused`,
`producer_tool_close_send_started/_completed/_refused` (manager_id, contact_id,
send_id). **Risk:** double-✅ replays — `cancel_send` idempotent + seatbelt ① refuses
the second reschedule (old send already cancelled → fold shows the NEW ACTIVE send).

### Task 12: Tools `deliver_to_topic` + `mark_messages_seen` (№6b, №7 manager→lab)

**Files:**
- Modify: `apps/potential/mcp_producer_tools.py`
- Test: `tests/apps/potential/test_mcp_producer_tools.py` (extend)

**Interfaces (produces):**
- `deliver_to_topic(contact_id?, lab_id?, text_uz, text_ru?)` — surface-gated AND
  confirm-gated: it posts OUTSIDE the bot into a partner group (conductor step 5 —
  «anything that leaves your surface» confirms first). CODE seatbelts: `text_uz`
  required non-empty; `contact_id` set → resolve her latest send (ACTIVE first, else
  newest `SENT_TO_LAB` payload) for the topic; no send AND no `lab_id` →
  `refused: девушка ещё не отправлялась — укажи лабораторию`. Message text =
  `f"{manager_name}:\n{text_uz}"` — the manager's display name comes from the managers
  row the potential surface already resolves (VERIFY-HOOK, flagged: the exact reader
  symbol is resolved at Execute by grepping how the transfer feature renders manager
  names — `to_manager_name` in its payloads; unverifiable cheaply at Plan, one spot).
  Media: the brain never passes file ids (code-supplied rule) — the dialog's LAST
  captured file (`ctx.file_id` + its FSM-known kind) is attached when the triggering
  turn carried one. Writes `LAB_MESSAGE{direction:"manager", section:"analyses",
  send_id?, lab_id, text_uz, text_ru?, file_ids, topic_message_id}` via EventWriter.
- `mark_messages_seen(contact_id, section="analyses")` — NOT confirm-gated (C: read
  acknowledgement, §D-4.6); CODE: compute `up_to_event_id` = max id of
  `LAB_MESSAGE(direction="lab")` for the contact (EventReader); none unseen → `_text
  ("no unread messages")` без записи; else write
  `PARTNER_MESSAGES_SEEN{section, up_to_event_id}`.
- Registration block extends `register()` with both tools (+ descriptions teaching the
  brain when: deliver = «post a message/question to the lab topic in Uzbek; use after
  ✅ confirm», seen = «call after you surfaced unread lab messages»).

- [ ] **Step 1: failing tests** — `test_deliver_resolves_active_send_topic`
  (dispatcher.deliver awaited with lab_id+send_id; event carries topic_message_id),
  `test_deliver_general_needs_lab_id`, `test_deliver_prefixes_manager_name`,
  `test_deliver_requires_confirmed`, `test_mark_seen_writes_max_unseen`,
  `test_mark_seen_noop_when_clean`, `test_mark_seen_not_confirm_gated`.
- [ ] **Step 2:** run — FAIL. **Step 3–4:** implement → green.
- [ ] **Step 5: commit** `git commit -m "feat(producer): deliver_to_topic + mark_messages_seen — manager Q&A half"`

**DoD:** a manager question lands in the girl's topic UZ-prefixed and is recorded with
its topic message id; the badge clears through the tool. **Logging:**
`producer_tool_deliver_started/_completed/_refused`, `producer_tool_mark_seen_completed`
(count). **Risk:** name-reader indirection — VERIFY-HOOK above (flagged, single spot).

### Task 13: Identity upgrade — enriched `search_identity`, refuted-pair suppression, `record_identity_pending` (№12)

**Files:**
- Modify: `apps/potential/services/identity_search.py` (SQL + result shape)
- Modify: `apps/potential/mcp_producer_tools.py` (search result serialization; new tool)
- Test: `tests/apps/potential/services/test_identity_search.py` (extend — real-DB),
  `tests/apps/potential/test_mcp_producer_tools.py` (extend)

**Interfaces (produces):**

```python
@dataclass(frozen=True, slots=True)
class IdentityCandidate:  # EXTENDED
    contact_id: int
    name: str | None
    dob: date | None
    in_trash: bool
    matched_on: tuple[MatchKey, ...]
    phones: tuple[str, ...] = ()          # ALL her numbers
    matched_phone: str | None = None      # the one that hit (brain bolds it)
    passport_file_id: str | None = None   # latest passport photo (whitelist)
    manager_name: str | None = None       # owning manager pseudonym
    owned_since: str | None = None        # pipeline month, "2026-05"
```

- SQL: the existing UNION CTE gains per-contact aggregation joins: `contact_phones`
  array_agg; latest `contact_passports.telegram_file_id`; `managers.name` via
  `contacts.assigned_to`; refuted-pair EXCLUSION arm (§D-4.12): drop candidates where
  a `candidate_events` row exists with `event_type='contact_link_suspected'`,
  `contact_id=$4` (the current girl), `payload->>'other_contact_id' = match id and
  `payload->>'confirmed' = 'false'` (both directions: also rows ON the match pointing
  at $4). Ladder ordering: passport/dob-key matches first, phone-only rows LAST and
  ONLY when no passport-key match exists (SQL keeps all; CODE filters:
  `if any("passport_no" in c.matched_on for c in rows): drop phone-only rows`).
- Tool serialization passes the new fields; `passport_file_id` of every returned match
  joins `ctx.signals.photo_file_ids` (C13 — Task 3 persists to the FSM whitelist).
- NEW tool `record_identity_pending(contact_id, other_contact_id, matched_on[])` —
  confirm-gated writer → `IDENTITY_CHECK_PENDING{other_contact_id, matched_on}`;
  refuses a non-int `other_contact_id`.

- [ ] **Step 1: failing tests** — real-DB: `test_search_returns_all_phones_and_match`,
  `test_refuted_pair_excluded_both_directions`, `test_phone_only_hidden_when_passport_hit`,
  `test_latest_passport_file_id_returned`, `test_manager_name_and_month`; tool:
  `test_search_whitelists_photo_ids` (signals populated),
  `test_record_identity_pending_writes_event` (+confirm gate).
- [ ] **Step 2:** run — FAIL (fields absent). **Step 3–4:** implement → green
  (`pytest tests/apps/potential/ -q`).
- [ ] **Step 5: commit** `git commit -m "feat(identity): enriched confrontation data + refuted-pair suppression + pending event"`

**DoD:** one search returns everything screen-B needs (photo id, phones with the match,
card №, DOB, manager+month); a refuted pair never re-surfaces. **Logging:**
`identity_search_completed` extended (`suppressed_refuted` count),
`producer_tool_record_identity_pending_completed`. **Risk:** SQL complexity — real-DB
tests + `ORDER BY` pinned.

### Task 14: Mig `conduit/005` — passports survive trash + `original_contact_id` (№17)

**Files:**
- Create: `db/migrations/conduit/005_passports_trash.sql`
- Modify: `apps/potential/services/identity_search.py` (NULL-contact rows = trash hits
  resolved via `contacts_trash` by `original_contact_id`)
- Modify: `apps/potential/repositories/passport_repo.py` (`insert` fills
  `original_contact_id`)
- Test: `tests/apps/potential/services/test_identity_search.py` (extend),
  `tests/apps/potential/repositories/test_passport_repo.py` (extend)

**Interfaces:**

```sql
-- 1г §D-4.17: a trashed girl's passports stay searchable — the
-- return-from-trash duplicate is the identity layer's main catch.
ALTER TABLE call_bot.contact_passports
    ALTER COLUMN contact_id DROP NOT NULL;
ALTER TABLE call_bot.contact_passports
    DROP CONSTRAINT IF EXISTS contact_passports_contact_id_fkey;
ALTER TABLE call_bot.contact_passports
    ADD CONSTRAINT contact_passports_contact_id_fkey
        FOREIGN KEY (contact_id) REFERENCES call_bot.contacts(id)
        ON DELETE SET NULL;
ALTER TABLE call_bot.contact_passports
    ADD COLUMN IF NOT EXISTS original_contact_id bigint;
UPDATE call_bot.contact_passports
    SET original_contact_id = contact_id
    WHERE original_contact_id IS NULL;
CREATE INDEX IF NOT EXISTS idx_contact_passports_original
    ON call_bot.contact_passports (original_contact_id);
```

- `identity_search` passport arm: `JOIN contacts` becomes LEFT-style union — a row with
  `contact_id IS NULL` resolves via
  `contacts_trash t ON t.id = p.original_contact_id` (mig 012: `contacts_trash.id` =
  ORIGINAL contact number, non-unique — take the newest `trash_id`), flagged
  `in_trash=true`.
- `PassportRepository.insert` sets `original_contact_id = contact_id` on every insert.

- [ ] **Step 1: failing tests** — `test_trashed_contact_passport_still_found`
  (insert passport → move contact to trash (delete row w/ FK SET NULL simulation) →
  search by passport_no returns `in_trash=True` with the ORIGINAL id),
  `test_insert_fills_original_contact_id`.
- [ ] **Step 2:** run — FAIL (NOT NULL violation / column absent on fresh template —
  migration not yet applied → red by definition).
- [ ] **Step 3–4:** ship migration + code → green; bump the fresh-DB migration-count pin
  found in Task 5 Step 4 (+1 for call_bot/020 from Task 10, +1 here — reconcile once).
- [ ] **Step 5: commit** `git commit -m "feat(identity): passports survive trash — FK SET NULL + original_contact_id"`

**DoD:** trash hit carries original id + passport match; DDL additive + two-deploy safe
(reads tolerate NULL contact_id from day 1 — same deploy). **Risk:** existing CASCADE
data — none (table shipped 1c, undeployed).

### Task 15: Lab dialog on the `brain_dialog` engine — Q&A composer (№7 lab side, №9)

**Files:**
- Modify: `libs/llm/engine/redis_session_store.py` (`Surface` Literal += `"lab"`)
- Modify: `libs/flows/brain_dialog.py` (`register_content_rules` helper — F4;
  `confirm_body` stash), `apps/potential/features/potential_pipeline/handlers/
  __init__.py` (inline BrainDialogSG rule block → the helper call)
- Create: `apps/lab/providers/dialog.py` (`LabDialogProcessManager` + provider)
- Create: `apps/lab/features/dialog/__init__.py` (`setup() -> Router` + ContentRules),
  `apps/lab/features/dialog/handlers.py`, `apps/lab/features/dialog/templates.py`
- Modify: `apps/lab/features/board/__init__.py::setup` ONLY if the dialog router must
  nest under the guarded lab parent (it must — same `TopicGroupGuard`; the dialog router
  is included AFTER the board router so board callbacks/files win first-match).
- Test: `tests/apps/lab/features/dialog/test_lab_dialog.py` (NEW; supergroup+thread
  MockTelegramBot), `tests/apps/lab/providers/test_lab_providers.py` (extend)

**Interfaces:**
- `class LabDialogProcessManager(ClaudeProcessManager): pass` — distinct Dishka key;
  built from the lab-operator brain (`settings.lab_operator_project_path`), common
  paths incl. `dialog-output.md` + `conductor.md` + `messaging.md`,
  `session_store=RedisSessionStore(redis, surface="lab")`, `pool=LabOperatorPool`,
  `disallowed_tools=DENY_ALL_FS`, `model` per lab-operator config (opus). (C5)
- Handler (message router, states-free entry): a TEXT/photo/document message from a
  whitelisted operator in (a) a girl-topic with a send, or (b) the general topic
  (`cfg.general_topic_id == thread_id`) enters the dialog:
  `dialog_key = send.id` or `-lab_id` (C4); `DialogTarget(chat_id=group,
  thread_id=thread)`; `output_language="uz"`; FSM: aiogram `USER_IN_TOPIC` strategy
  keys state per (chat, user, thread) — the composer flow reuses `BrainDialogSG`
  (in_dialog/normalizing/committing) — entry sets `in_dialog` implicitly on first
  message (no entry screen in a topic; the message IS the entry).
  Prompt blocks (first turn): `ROLE: lab-dialog` + `PLACE:` (girl `passport_name` +
  program, or «general questions») + `INPUT:` = the operator's text, plus
  `REPLY-TO: <quoted text>` when `message.reply_to_message` is present. NO history
  block: the LAB-scope advisor context lives potential-side (not importable across the
  boundary) and §D-4.7 needs only the raw text + the reply target — the brain cleans,
  translates and asks per the lab-operator rules; the SDK session memory (namespace
  `"lab"`, per-topic key) carries the dialog's own continuity.
- Confirm + commit (deterministic; the brain calls NO tools — the lab dialog has no
  MCP surface): the brain's confirm BODY is the cleaned UZ text (sender's language —
  §D-4.7) and the confirm carries one `[[FACTS: {"text_ru": "…"}]]` line with the RU
  translation (structural, parsed by the Task 3 splitter; contract documented in
  `dialog-output.md`'s lab section, Task 23). The ENGINE additionally stashes
  `confirm_body=body` alongside `confirm_toast` (one additive `update_data` in
  `_turn_task_body`). On ✅ the ADAPTER commits: reads FSM `confirm_facts` (`text_ru`)
  + `confirm_body`; posts the final UZ text into the topic (`send_message`); calls
  `CandidateLabSink.lab_message(contact_id=send.contact_id, send_id=send.id,
  text_uz=body, text_ru=facts["text_ru"], file_ids=captured,
  reply_to_message_id=reply_target, created_by=operator_id)`; `outcome_ok` = a pool
  probe that the contact's max `LAB_MESSAGE(direction="lab")` event id advanced past
  the pre-✅ snapshot; the ending deletes the operator's raw drafts + confirm/UI
  messages via `delete_messages_chunked` and keeps the final posted message (the
  card-shaped shared `collapse_dialog` is NOT forced onto a topic without an anchor).
- **General-topic 1г boundary (closed here; surfaced in the Task 25 spec):**
  `candidate_events.contact_id` is NOT NULL — a girl-less general message has no event
  home, so general-topic Q&A is DELIVER-ONLY in 1г: the manager's question reaches the
  general topic (Task 12 with `lab_id`); the lab's composed reply is posted INTO the
  topic (the composer still runs — clean UZ text) but writes NO sink event and lights
  NO badge; lab-initiated routing («send to all managers or one») is Conveyor-2 scope
  per the lab-operator brain. Girl-topic replies get the full sink + badge loop.
- ContentRules (Gemini F4 fix — each feature registers its own, idempotently):
  EXTRACT the three `BrainDialogSG` registrations into
  `libs/flows/brain_dialog.py::register_content_rules(content_mw)` building the exact
  rules potential inlines today (`allowed={text, photo, document}` +
  `FlowPrompts.brain_send_file_or_text`; busy = `frozenset()` +
  `ContentFilterTemplates.translation_in_progress` — all LIBS templates, so the rule
  objects compare EQUAL and `ContentFilterMiddleware.register` is a verified idempotent
  no-op on the second caller (`content_filter.py:57-71`)). Potential's
  `handlers/__init__.py` 1c inline block is REPLACED by the helper call; the lab dialog
  feature calls the same helper in its `setup()`.

- [ ] **Step 1: failing tests** — `test_operator_text_enters_dialog_and_streams`
  (mock manager yields a confirm w/ `[[CONFIRM]]`+FACTS → confirm keyboard in the
  topic), `test_confirm_commits_sink_and_posts_final` (sink awaited with both texts +
  reply id; final UZ message posted; drafts deleted), `test_non_whitelisted_user_ignored`,
  `test_general_topic_composer_posts_without_sink`,
  `test_dialog_key_is_send_id`, provider resolution test (distinct key, `"lab"`
  namespace, LabOperatorPool).
- [ ] **Step 2:** run — FAIL (module absent).
- [ ] **Step 3–4:** implement → green (`pytest tests/apps/lab/ -q`; verify BrainDialogSG
  rules present ONCE via `tests/libs/middleware/test_content_filter_drift.py` still
  green).
- [ ] **Step 5: commit** `git commit -m "feat(lab): Q&A composer — lab dialogs on the brain_dialog engine"`

**DoD:** lab reply → confirm-in-UZ → ✅ → `LAB_MESSAGE` event + badge lights (Task 5)
+ topic left clean. Intake pipeline untouched (its suite green). **Logging:**
`lab_dialog_started/turn/confirmed/completed` with `lab_id`/`send_id`/`flow_run_id`.
**Risk:** engine-in-group edge — thread plumb (Task 1) + `dialog_key` isolation (C4);
rollback = drop the feature package (router auto-discovery).

### Task 16: Age gates — `SURROGATE_AGE_MAX_INCLUSIVE`, `CardMode.AGE_STOP`, Врач-2 via `display_age` (№13)

**Files:**
- Modify: `apps/potential/common/constants.py`
  (`SURROGATE_AGE_MAX_INCLUSIVE: Final[int] = 40`)
- Modify: `apps/potential/models/enums.py` (`CardMode.AGE_STOP = "age_stop"`)
- Modify: `apps/potential/services/track_state/card_mode.py` (signature + arm),
  `apps/potential/services/track_state/fold.py` (`fold_card_states` gains the optional
  `age` kwarg, forwarded at line 90), `apps/potential/services/card_service.py`
  (passes `age=display_age(contact)` — the card service holds the full `Contact`)
- Modify: `apps/potential/mcp_producer_tools.py` (`_age_blocked(program, dob, anketa_age)`
  used by `send_to_lab`/`set_switch_program`/`reschedule_send`)
- Modify: `apps/potential/features/potential_pipeline/handlers/card.py`
  (`_blocking_popup` AGE_STOP arm incl. TRANSFER — C11),
  `render/main_card.py` (AGE_STOP keyboard: track/DIF/flight/transfer red +
  archive row alive), `render/sub_track_b_menu.py::_doctor_2nd_btn_style` caller +
  `handlers/track_b/submenu_handler.py:363` (both → `display_age(card.contact)`),
  `templates/main_card.py` (`popup_age_stop(age)`)
- Test: `tests/apps/potential/services/track_state/test_card_mode.py` (extend),
  `tests/apps/potential/test_mcp_producer_tools.py`,
  `tests/apps/potential/features/potential_pipeline/render/test_age_stop.py` (NEW)

**Interfaces:**

```python
def compute_card_mode(
    events: list[CandidateEvent],
    tracks: _Tracks,
    final: FinalState | None,
    *,
    age: int | None = None,   # display-age; None = age arm off
) -> CardMode:
    # order: IN_PROGRAM → REJECTED → AGE_STOP → OTHER_ACTIVE → NORMAL
```

- **Owner re-check fix (this session): the shared fold has NO contact.**
  `fold_card_states(events, *, now)` is called by BOTH the card service (full
  `Contact` available) and `build_candidate_row` (only `ContactRow` —
  id/name/pipeline_added_at/program_type, verified `list_page.py:28` +
  `contact_potential_repo.py:52`). Therefore the age arm rides an OPTIONAL kwarg:
  `fold_card_states(events, *, now, age: int | None = None)` forwards it;
  `TraineeCardService.fetch_card` passes `age=display_age(contact)`;
  `build_candidate_row` leaves the default → LIST rows keep today's modes (AGE_STOP is
  a CARD mode per §D-4.13 — popups/keyboard live on the card; the list needs nothing).
  Bonus: the existing 3-arg test calls stay valid (kwarg default), only NEW cases added.
- AGE_STOP arm: `age is not None and age > SURROGATE_AGE_MAX_INCLUSIVE`
  (REJECTED precedence prevents flapping — §D-5.11).
- Tool gate: ANY program refused when `display_age`-equivalent (passport DOB via
  `age_from_dob`, else anketa) `> 40` → `refused: программы недоступны — ей {age}`;
  donor programs keep the existing `> 31` gate (unchanged).
- `_blocking_popup`: `card.mode is CardMode.AGE_STOP and action in (_TRACK_ACTIONS |
  {CardAction.TRANSFER})` → `popup_age_stop(display_age(card.contact))`
  («Ей {age} — программы недоступны» / UZ). Keyboard: in AGE_STOP render track/DIF/
  flight/transfer buttons `style="danger"`; archive + return + back + edit stay normal.
- Call-site updates (C10, revised by the owner re-check): production =
  `fold.py:90` (forward) + `card_service.py` (supply); the 2 test files + scenario test
  need NO edits (kwarg default keeps 3-arg calls valid); no other production caller
  (grep-proven).

- [ ] **Step 1: failing tests** — `test_age_stop_mode_over_40`
  (`compute_card_mode([], EMPTY_TRACKS, None, age=42)` → AGE_STOP; red today —
  unexpected keyword), `test_age_none_keeps_normal`, `test_rejected_precedence_over_age`,
  `test_age_40_inclusive_allowed`, `test_send_to_lab_refuses_over_40_any_program`,
  `test_reschedule_refuses_over_40`, `test_popup_and_red_keyboard_age_stop`,
  `test_doctor2_style_uses_dob` (anketa 30 + dob→42 → danger; probe basis: today reads
  `contact.age` only), UZ popup branch.
- [ ] **Step 2:** run — FAIL. **Step 3–4:** implement → green
  (`pytest tests/apps/potential/ -q`; frozen clock via `frozen_now` — the age tests MUST
  patch `libs.models.age.business_today`; drift-lock
  `tests/libs/core/test_clock_freeze_drift.py` enforces).
- [ ] **Step 5: commit** `git commit -m "feat(age): surrogate-40 code gate — AGE_STOP card mode + tool refusals + DOB-fed Врач-2"`

**DoD:** >40 girl: every action pops the explanation, only Архив works, no data written
(mode is render/derive-level — fixing DOB lifts it instantly). **Risk:** unfrozen-clock
rot — drift-lock covers.

### Task 17 `[P]`: §9А(в) analysis-data provenance fields (№10)

**Files:**
- Modify: `apps/lab/models/snapshot.py` (`Parameter` + `Slot` fields)
- Modify: `apps/lab/mcp_tools.py` (`_RECORD_SCHEMA` + `_parameter`)
- Modify: `apps/lab/services/slotting.py` (thread fields; `needs_review` derivation),
  `apps/lab/services/lab_intake_service.py::record` (fill `lab_source` from the
  registry lab name — CODE-supplied)
- Test: `tests/apps/lab/services/test_slotting_provenance.py` (NEW)

**Interfaces:**

```python
class Parameter(BaseModel):  # additive — old snapshots parse via defaults
    ref_version: str | None = None
    extraction_confidence: Literal["high", "medium", "low"] | None = None
    needs_review: bool = False   # CODE-derived: confidence == "low"

class Slot(BaseModel):
    lab_source: str | None = None  # CODE fills from lab_partners.name
```

- `_RECORD_SCHEMA` parameter items gain `ref_version` + `extraction_confidence`
  (model-supplied, enum advisory → `_parameter` re-validates: unknown confidence →
  None); `needs_review` NEVER a model arg (derived); `lab_source` NEVER a model arg
  (record() passes `lab_name` from `self._registry[send.lab_id].name`).
- FHIR mapping = DOC ONLY (Task 25; no `fhir.resources` import — ledger).

- [ ] **Step 1: failing tests** — `test_confidence_low_sets_needs_review`,
  `test_unknown_confidence_dropped_to_none`, `test_lab_source_code_filled`,
  `test_old_snapshot_parses_with_defaults` (raw 1c-shape jsonb → model_validate ok),
  `test_ref_version_threaded`.
- [ ] **Step 2:** run — FAIL. **Step 3–4:** implement → green
  (`pytest tests/apps/lab/ -q`).
- [ ] **Step 5: commit** `git commit -m "feat(lab): §9А(в) provenance — ref_version/confidence/needs_review/lab_source"`

**DoD:** new fills carry provenance; deviations payload (Task 7) untouched (fields ride
`Parameter` automatically via serialization? — deviations serializer in Task 7 lists
explicit keys → EXTEND it here with the three new keys, test pinned). **Risk:** JSONB
evolution — additive (database.md §20).

### Task 18 `[P]`: Auto-classification at capture (№11)

**Files:**
- Create: `libs/vision/classifier.py` (`FileClassifier`)
- Modify: `libs/models/enums.py` (`FileCategory.SCREENSHOT = "screenshot"`;
  `LlmPurpose.CLASSIFY = "classify"`)
- Modify: `libs/core/config.py` (`gemini_flash_model: str = "gemini-3.5-flash"`)
- Modify: `libs/files/repo.py` (`set_category`, `category_by_hash`)
- Modify: `libs/files/capture.py` (step 5 fire-and-forget) +
  `libs/providers/files.py` (inject classifier), `libs/providers/vision.py` or NEW
  `libs/providers/classifier.py` — NEW file `libs/providers/classifier.py`, added to
  `get_libs_providers()` (manual list — DI §6)
- Test: `tests/libs/vision/test_classifier.py`, `tests/libs/files/test_capture_classify.py`

**Interfaces:**

```python
class FileClassifier:
    def __init__(self, *, client: Client, model: str,
                 recorder: LlmUsageRecorder) -> None: ...
    async def classify(self, *, gs_uri: str, mime: str,
                       contact_id: int | None) -> FileCategory: ...
    # usage row fixed: surface=Surface.DOCUMENT_READER, purpose=CLASSIFY
```

- `classify` records usage with `surface=Surface.DOCUMENT_READER` (owner re-check fix:
  capture carries no brain surface — classification is a vision-eye call; the
  `purpose="classify"` column is the analytics discriminator, never the surface).
- Neutral prompt → JSON `{"category": "<passport|analysis_form|conclusion|
  ultrasound_video|receipt|screenshot|other>"}`; out-of-enum / parse-fail / blocked →
  `FileCategory.UNCLASSIFIED` + `logger.warning("file_classify_failed")` (F4 precedent
  — never the topic); `errors.APIError` → same warning (infra-level pages ride Task 19's
  gemini escalation at ITS layer — the classifier itself never pages);
  `GEMINI_VISION_SEMAPHORE` bounds it; `llm_usage` row `purpose=LlmPurpose.CLASSIFY`.
- `FileCaptureService.capture` step 5 (AFTER `set_gs_uri`, only when `gs_uri` set):
  hash-dedup first — `category_by_hash(content_hash)` returns the newest NON-unclassified
  category of the same hash → `set_category` copy, no model call; else fire-and-forget
  classify task (module strong-ref set + done-callback logging — §D-4.11/F2, the
  `sub_track_b_menu` render pattern verbatim); NEVER blocks/parks capture (task body
  wraps everything, `except Exception → file_classify_failed` warning).
- `FileCaptureService.__init__` gains `classifier: FileClassifier | None = None`
  (None = off — tests/dev without creds unaffected; provider injects).

- [ ] **Step 1: failing tests** — `test_classify_happy_sets_category`,
  `test_dedup_copies_category_without_model_call`,
  `test_garbage_reply_falls_to_unclassified_warning`,
  `test_capture_never_blocks_on_classifier_crash` (classifier raises → capture returns
  FileRef fine), `test_no_classifier_noop`, `test_usage_recorded_purpose_classify`.
- [ ] **Step 2:** run — FAIL (module absent). **Step 3–4:** implement → green
  (`pytest tests/libs/ -q`); BLAST: `test_conduit_providers.py` gains the classifier
  provider resolution (client patched — same fixture pattern).
- [ ] **Step 5: commit** `git commit -m "feat(capture): Gemini-Flash auto-classification with hash-dedup"`

**DoD:** every captured file with a blob gets a category or an honest warning; labels
best-effort, capture untouched on failure. **Risk:** cost runaway — dedup + semaphore +
`llm_usage(purpose="classify")` slice visible (§D-5.10).

### Task 19 `[P]`: Vision infra-error escalation + `unreadable()` factory + kill-switch (№14)

**Files:**
- Modify: `libs/llm/engine/document_reader.py` (`InfraErrorCause` StrEnum;
  `DocumentFacts.infra_error`; `DocumentFacts.unreadable()` classmethod; taxonomy in
  `DocumentReaderService.read`; Redis kill + escalator deps)
- Create: `libs/vision/escalation.py` (`VisionEscalator` — throttled topic lines)
- Modify: `libs/vision/gemini_reader.py` + `libs/vision/claude_reader.py` (set causes;
  ALL `DocumentFacts(doc_type="unreadable", …)` sites → the factory — 10 sites grepped:
  3 gemini, 4 claude, 2 service, 1 parser)
- Modify: `libs/providers/vision.py` (Redis dep → escalator + kill)
- Test: `tests/libs/vision/test_escalation.py` (NEW), extend
  `tests/libs/vision/test_gemini_reader.py` / `test_claude_reader.py` /
  `tests/libs/llm/engine/test_document_reader.py`,
  `tests/libs/providers/test_conduit_providers.py` (C21 Redis stub)

**Interfaces:**

```python
class InfraErrorCause(StrEnum):
    GEMINI_API = "gemini_api"
    GEMINI_BLOCKED = "gemini_blocked"
    CLAUDE_STREAM = "claude_stream"
    CREDIT = "credit"
    AUTH = "auth"

@dataclass(frozen=True, slots=True)
class DocumentFacts:
    infra_error: InfraErrorCause | None = None
    @classmethod
    def unreadable(cls, *, cause: InfraErrorCause | None = None,
                   raw: str = "") -> DocumentFacts: ...

class VisionEscalator:  # libs/vision/escalation.py
    def __init__(self, redis: Redis) -> None: ...
    async def escalate(self, *, source: str, cause: str, line: str) -> None:
        # SET vision:err:{source}:{cause} nx ex=3600 → first hit logs
        # logger.error(line) instantly; repeats inside the hour suppressed
        # (logger.warning("vision_error_throttled")).
```

- Adapters: gemini APIError → `unreadable(cause=GEMINI_API)`; blocked →
  `GEMINI_BLOCKED`; claude stream error → `CLAUDE_STREAM`, with
  `ClaudeBannerTemplates.classify_error` mapping `credit_limit`→`CREDIT`,
  `auth`→`AUTH` (the classifier's category names verified in
  `libs/templates/claude_banners.py`); business-unreadable stays `cause=None`.
- `DocumentReaderService.read` taxonomy (§D-4.14; every line names surface +
  contact/file + source+cause):
  1. primary infra-failed AND fallback READ it → `escalate(source="gemini",
     cause=…, line="vision degraded: Gemini …, running on the Claude fallback …")`
     (routes `logger.error` via escalator — throttled).
  2. fallback broke with CREDIT/AUTH/CLAUDE_STREAM → route through
     `log_claude_error` (templates.md §14 — credit/auth serious→instant) AND escalate
     key `claude:{cause}`.
  3. both down with a cause → `escalate` line
     `"document not read: Gemini=<cause>, Claude=<cause> …"`.
  4. both `infra_error is None` → dead-letter WARNING unchanged (F4 — no topic).
- Kill-switch (C20): `read` entry — `await redis.get("vision:kill")` truthy →
  `unreadable()` + one throttled `vision_killed` notice.

- [ ] **Step 1: failing tests** — factory identity (`unreadable().doc_type ==
  "unreadable"`); per-adapter cause tests (APIError→GEMINI_API etc.); taxonomy: 4
  scenario tests over a fake escalator/fakeredis asserting error-vs-warning level via
  `capture_logs`; throttle: first hit fires, second within TTL suppressed (fakeredis);
  kill-switch short-circuit; conduit provider resolution with Redis stub.
- [ ] **Step 2:** run — FAIL (ImportError InfraErrorCause).
- [ ] **Step 3–4:** implement → green (`pytest tests/libs/ -q`).
- [ ] **Step 5: commit** `git commit -m "feat(vision): infra-error escalation to the topic + unreadable() factory + kill-switch"`

**DoD:** a total vision outage pages within one file; blurry photos stay silent; ops can
kill vision with one Redis key. **Risk:** double-page via log_claude_error AND escalator
— test pins exactly one ERROR per window.

### Task 20 `[P]`: GCS reconciliation jobs + `FileRef.size` drop (№15)

**Files:**
- Modify: `libs/storage/blob.py` (port: `list_keys`, `delete_key`),
  `libs/storage/gcs.py` (impls over `list_blobs(fields=…)` / `blob.delete
  (if_generation_match=…)`)
- Modify: `libs/files/repo.py` (`unuploaded(older_than, limit)`,
  `gs_uris_chunk(after_id, limit)`)
- Create: `libs/files/reconcile.py` (`GcsReconciler` — re-upload + orphan sweep, pure
  service, injected Bot/BlobStore/FilesRepository/Settings)
- Modify: `scheduled_jobs.py` (2 jobs: `gcs-reupload` CronTrigger(minute=17);
  `gcs-orphan-sweep` CronTrigger(hour=4, minute=17, timezone=TASHKENT) — §D-4.15/F7)
- Modify: `libs/vision/reader.py` (`FileRef.size` REMOVED) + ALL constructors (grep:
  `libs/files/capture.py:113`, `libs/llm/engine/document_reader.py:149`, tests)
- Test: `tests/libs/files/test_reconcile.py` (NEW), `tests/libs/storage/test_gcs_list.py`

**Interfaces:**

```python
class BlobStore(Protocol):
    async def list_keys(self, *, prefix: str) -> list[tuple[str, int]]: ...
        # (key, generation) — one Class A page per 1000 (fields projection)
    async def delete_key(self, key: str, *, generation: int) -> bool: ...
        # False when PreconditionFailed (412 — concurrently re-written)

class GcsReconciler:
    async def reupload_once(self, *, limit: int = 20) -> int: ...
    async def sweep_orphans_once(self, *, env: str) -> int: ...
```

- Re-upload: rows `gs_uri IS NULL AND created_at < now()-interval '15 minutes'` →
  `bot.get_file(telegram_file_id)` → download to scratch (`others/`-free tempdir) →
  `BlobStore.put_file` (key rebuilt with the capture formula) → `set_gs_uri`; per-row
  isolation (`except Exception → logger.exception("gcs_reupload_row_failed")`,
  continue); an expired/unknown file id (`TelegramBadRequest`) →
  `logger.warning("gcs_reupload_file_gone")` + skip (row stays the honest record).
- Orphan sweep: `list_keys(prefix=f"{env}/")` diffed against DB `gs_uri` set (paged
  `gs_uris_chunk` into a set — bucket is young/small; scale note recorded §D-4.15);
  object absent from DB AND older than 24 h (age from the key's epoch segment —
  `{env}/…/{tashkent_epoch}_{file_id}.{ext}`, parse int prefix; unparseable → skip
  conservative) → `delete_key(key, generation=g)`; 412 → skipped (survives).
- `FileRef.size` drop: field of the in-memory vision handle ONLY (`files.size_bytes`
  column untouched — §D-4.15/F1); the true no-GCS read gap closes via re-upload (poller
  retry follows).

- [ ] **Step 1: failing tests** — `test_reupload_patches_row`,
  `test_reupload_expired_file_skips_warn`, `test_reupload_row_isolation`,
  `test_orphan_older_24h_deleted_with_generation`,
  `test_orphan_in_db_kept` / `test_orphan_young_kept` / `test_412_survives`,
  `test_fileref_has_no_size` (`"size" not in {f.name for f in fields(FileRef)}`).
- [ ] **Step 2:** run — FAIL. **Step 3–4:** implement → green
  (`pytest tests/libs/ -q`; the FileRef blast: run the FULL libs+lab suite — capture +
  document_reader constructors updated in the same step).
- [ ] **Step 5: commit** `git commit -m "feat(storage): GCS re-upload + daily orphan sweep; FileRef.size dropped"`

**DoD:** a GCS-outage file self-heals within the hour; orphans reaped nightly at
fractions of a cent; deletes precondition-guarded. **Logging:**
`gcs_reupload_started/_completed(count)`, `gcs_orphan_sweep_started/_completed
(listed, deleted)`. **Risk:** deleting a just-written blob — 24 h age + generation
guard + free deletes.

### Task 21: D5b — ACTIVE stage через диалог; DELETE the manual flows (№5, full blast)

**Files (delete):**
- `apps/potential/features/potential_pipeline/handlers/track_b/analyses_submit.py`
- `apps/potential/features/potential_pipeline/handlers/track_b/analyses_reschedule_flow.py`
- `apps/potential/features/potential_pipeline/handlers/track_b/analyses_cancel_flow.py`
- `apps/potential/features/potential_pipeline/render/sub_analyses_waiting.py`
- Tests: `tests/…/track_b/test_analyses_submit.py`, `test_analyses_submit_event_id.py`,
  `test_analyses_reschedule_flow.py`, `test_analyses_cancel_flow.py`,
  `tests/apps/potential/features/potential_pipeline/test_sub_analyses_waiting_render.py`

**Files (modify — the FULL grep-enumerated blast, §D-4.5):**
- `handlers/__init__.py` — drop 3 imports + 3 `include_router` lines (352/354/359/361
  region) + the SG entries in the ContentRule registration list.
- `handlers/track_b/submenu_handler.py` — ACTIVE branch → `enter_producer_dialog`
  (same call as the entry branch; drop the `sub_analyses_waiting` import).
- `handlers/track_b/sub_card_buttons.py` — `waiting_back` handler + import survive?
  The waiting sub-card DIES → DELETE the `WAITING_BACK` handler; `TrackBSubAction`
  members `WAITING_ARRIVED`/`WAITING_RESCHEDULE`/`WAITING_NO_SHOW`/`WAITING_BACK`
  removed (grep-proven: no other consumer after the deletions; `PeriodSubAction`'s
  same-named members are a DIFFERENT enum — untouched).
- `services/analysis_service.py` — DELETE `save_analyses_appointment` (already
  caller-less since 1c — grep-proven), `reschedule_analyses`, `mark_analysis_submitted`,
  `cancel_analyses_no_show`, `reschedule_result_date` (caller-less) + their protocol
  classes in `services/protocols.py` (`AnalysesAppointmentSaver`, `AnalysesRescheduler`,
  `AnalysesResultRescheduler`, `AnalysisSubmissionMarker`, `AnalysesNoShowCanceller`)
  + the 5 `AnyOf` slices in `providers/analysis_service.py`.
- `templates/action_prompts.py` — drop `analyses_submit_date`, `analyses_cancel_text`,
  `analyses_cancel_date`, `analyses_reschedule_text`, `analyses_reschedule_date`.
- `templates/analysis_templates.py` — drop the waiting-sub-card strings (grep
  `SubAnalysesWaitingTemplates` — class deleted).
- `tests/mock_server/client.py` — remove `drain_pending_sub_analyses_waiting_renders`
  import + call (66/67/108).
- `tests/…/test_register_all_track_b.py` — drop the 3 router names from the expected
  set.
- `tests/…/test_clutter_flows_repost.py`, `test_flow_screen_builder_track_context.py`,
  `tests/apps/potential/flows/test_text_input_cli.py`,
  `tests/apps/potential/scenarios/test_cancel_paths_match_handlers.py`,
  `tests/apps/potential/scenarios/test_track_b_full_cycle.py`,
  `tests/apps/potential/services/test_drift_locks_s13.py`,
  `tests/…/templates/test_per_action_prompts.py`, `test_s40_label_fixes.py`,
  `test_no_relative_date_phrasing.py`, `render/test_sub_card_*.py` (5 files),
  `render/test_no_hint_lines.py`, `test_subcards_no_track_b_drift.py`,
  `test_subcards_read_own_fold.py`, `test_sub_cards_use_universal_header.py`,
  `test_drift_locks_s12.py` (feature root), `services/test_analysis_service*.py` (per-method
  deletions), `services/track_state/test_compute_mutations_s36.py` — EACH: remove only
  the deleted-flow cases/rows (hand-off GOTCHA: counts are BIGGER than the design said
  — this enumeration comes from THIS session's `grep -rln` (38 files) and is
  authoritative; follow it, don't re-grep from scratch).
- Doc-comment repoints: `doctor_reschedule_flow.py:3` + `treatment_cancel_flow.py:6`
  «mirror of analyses_*» docstrings → reword to name the PATTERN (handlers.md §37), not
  the deleted file.

- [ ] **Step 1: failing test first** — extend `test_producer_dialog.py`:
  `test_active_stage_enters_dialog` (fold ACTIVE → `on_analyses_stage` calls
  `enter_producer_dialog`, no waiting render) — red against current code (renders the
  waiting card today).
- [ ] **Step 2:** run it — FAIL.
- [ ] **Step 3: implement** submenu switch; then the deletions + the enumerated blast,
  in ONE sweep.
- [ ] **Step 4:** `pytest tests/apps/potential/ tests/libs/ -q` — PASS; grep gates:
  `grep -rn "analyses_submit\|analyses_reschedule_flow\|analyses_cancel_flow\|sub_analyses_waiting" --include="*.py" apps tests | grep -v Binary` → 0 hits;
  `grep -rn "ANALYSIS_SUBMITTED" apps/potential --include="*.py"` → fold + report
  read-branches ONLY (no writer).
- [ ] **Step 5: commit** `git commit -m "feat(d5b): ACTIVE 🧪 through the brain dialog — manual flows deleted"`

**DoD:** ACTIVE tap opens the dialog (reschedule/close/question conducted by the brain
via Task 11/12 tools); zero dangling references; suite green.
**Risk:** the widest task — the grep gates in Step 4 are the safety net; rollback =
revert (single commit).

### Task 22: 💬 badges — tab / list / buttons / entry hint + libs reader (№8 render half)

**Files:**
- Create: `libs/repositories/unseen_lab_messages.py`
  (`UnseenLabCounts` Protocol + `PgUnseenLabCounts`), `libs/providers/unseen.py`
- Modify: `libs/providers/__init__.py` (manual list — DI §6)
- Modify: `libs/templates/main_keyboard.py` (`build_tab_row(…,
  potential_badge: int = 0)` → label `f"💎 💬{n}"` when n > 0)
- Modify: `apps/call_bot/services/main_message_service.py` (optional
  `unseen_reader=None` C7; `_tab_markup` passes the count) +
  `apps/call_bot/providers/main_message.py`
- Modify: `apps/potential/features/potential_pipeline/render/list_view.py` (row name
  suffix ` 💬{n}` / ` 💬`), `templates/list.py` if the row template holds the format,
  `render/main_card.py` (`_track_b_label()` → `🧪🥼🤒 💬{n}`),
  `render/sub_track_b_menu.py` (`btn_analyses` label suffix `🧪 💬`),
  `handlers/track_b/producer_dialog.py::enter_producer_dialog` (hint line under the
  header when `card.unseen_lab_msgs > 0`:
  `ProducerDialogTemplates.unread_hint()` «💬 есть ответ лаборатории — спроси меня»)
- Test: `tests/libs/repositories/test_unseen_reader.py` (real-DB),
  `tests/libs/templates/test_main_keyboard.py` (extend),
  `tests/apps/potential/features/potential_pipeline/render/test_badges.py` (NEW)

**Interfaces:**

```python
class UnseenLabCounts(Protocol):
    async def girls_with_unseen(self, manager_id: int) -> int: ...

_SQL = """
SELECT count(*) FROM (
  SELECT e.contact_id
  FROM call_bot.candidate_events e
  JOIN call_bot.contacts c ON c.id = e.contact_id
  WHERE c.assigned_to = $1
    AND e.event_type IN ('lab_message', 'partner_messages_seen')
  GROUP BY e.contact_id
  HAVING count(*) FILTER (
      WHERE e.event_type = 'lab_message'
        AND e.payload->>'direction' = 'lab'
        AND e.id > coalesce(max(e.id) FILTER (
            WHERE e.event_type = 'partner_messages_seen'), 0)
  ) > 0
) t
"""
```

  NOTE the window subtlety: `HAVING` cannot compare a row to an aggregate of the same
  grouping — implement as the two-step form (max seen id per contact in a CTE, then
  count lab msgs above it); the CODE in the repo file is the CTE form; the test proves
  it against seeded rows (this snippet is the SPEC of the semantics, not the final SQL).
  Rides the Task 5 partial index.

- [ ] **Step 1: failing tests** — reader: seeded events → counts (unseen 2 girls; after
  a seen-marker → 1); tab: `build_tab_row(potential_badge=3)` → label `"💎 💬3"`; zero →
  `"💎"`; list row suffix `💬2` / bare `💬` when 1; track-B button + submenu labels; entry
  hint appears only when unseen > 0; UZ branches.
- [ ] **Step 2:** run — FAIL. **Step 3–4:** implement → green
  (`pytest tests/libs/ tests/apps/potential/ tests/apps/call_bot/ -q`); BLAST: the new
  libs provider needs only Pool → e2e harness/full-graph fixtures stay green (run the
  harness smoke: `pytest tests/apps/potential/scenarios/ -q`).
- [ ] **Step 5: commit** `git commit -m "feat(badges): 💬 unseen across tab/list/card/submenu + dialog hint"`

**DoD:** badge chain lights end-to-end from one seeded `lab_message` row and clears via
the Task 12 tool (fold-derived, restart-proof). **Risk:** SQL window subtlety — spec'd
above + real-DB test.

### Task 23: Brains — `8-producer.md`, lab-operator dialog rules, `dialog-output.md` (№18)

**Files:**
- Modify: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md`
- Modify: `ai/surfaces/lab-operator/CLAUDE.md` (composer confirm contract: the RU
  translation rides `[[FACTS: {"text_ru": …}]]` on the confirm; per-file intake
  protocol UNTOUCHED)
- Modify: `ai/common/rules/dialog-output.md` (`[[FACTS:]]` + `[[PHOTO:]]` contracts +
  the fact-sheet accordion rule)
- Test: `tests/apps/potential/providers/test_normalizer_brain.py` (extend the resolved-
  prompt pin — the 1b lesson: pin RESOLVED text, greps miss a dropped ctor forward),
  `tests/apps/lab/providers/test_lab_providers.py` (dialog manager prompt pin)

Content (per `dev-ai-brain` — invoke the skill at Execute; boundaries not examples):
- `8-producer.md` adds: D5b ACTIVE conduct (reschedule → `reschedule_send`; close →
  `close_send` with the reason both languages; question → `deliver_to_topic` translated
  UZ; «что там у неё?» → answer from HISTORY/STATE); the fact-sheet accordion rule
  (first line = program short-form, then lab, one line per MATERIAL fact; re-compose
  WHOLE; no-show/refusal ALWAYS kept; trivia dropped); `[[FACTS:]]` REQUIRED on every
  dispatch/reschedule confirm (keys exactly `appointment_date`/`lab_id`/`program`);
  identity confrontation content (ONE message: `[[PHOTO: <file_id>]]` of the matched
  card's passport when available, ALL phones with the matching one **bold**, card №,
  DOB match, manager + month; ✏️+«подожди» → wrap up via `record_identity_pending`);
  unread-first duty (open with unread lab messages when present, then
  `mark_messages_seen`); surrogate-40 wording (the tool enforces; explain the refusal).
- `dialog-output.md` adds the two structural-marker contracts (whole line, exact
  shapes, never mid-text) + «the accordion fact-sheet is re-composed whole on every
  confirm that changes the card».
- DRIFT: the marker constants in `libs/flows/brain_dialog.py` MUST equal the documented
  strings — extend the existing engine-contract pin test (grep `CONFIRM_SENTINEL`
  consumers in `tests/libs/flows/test_brain_dialog.py` — add `FACTS_PREFIX`/
  `PHOTO_PREFIX` equality asserts against the doc file text).

- [ ] **Step 1:** extend the pin tests (doc-string ↔ constant equality) — red (doc
  lacks the strings).
- [ ] **Step 2–4:** author texts → green (`pytest tests/apps/potential/providers/
  tests/apps/lab/providers/ tests/libs/flows/ -q`).
- [ ] **Step 5: commit** `git commit -m "docs(brains): D5b + fact-sheet + FACTS/PHOTO contracts + lab composer"`

**DoD:** contracts drift-locked doc↔engine; no worked examples (LOCKED «no worked
examples in brain rules»). **Risk:** none (text + pins).

### Task 24: E2E scenarios — the closed loop (№ success criteria)

**Files:**
- Create: `tests/apps/potential/scenarios/test_receive_loop_e2e.py`
- Create: `tests/apps/lab/e2e/test_lab_dialog_e2e.py`
- Modify: `tests/mock_server/e2e_harness.py` ONLY if a new external boundary appears
  (none expected — sink is DB; check in Step 4)

Scenarios (module `pytestmark = [pytest.mark.asyncio(loop_scope="session"),
pytest.mark.timeout(30)]`, testing.md §19):
- **Receive happy path:** seed a dispatched girl (SENT_TO_LAB event + lab_sends row via
  the repo) → sink `lab_came` → card shows 🔵 → sink `analyses_collected` with one
  deviation → card 🟢 + deviations accordion + idle drops to `💤 ✅ 🧪`.
- **No-show + resolve:** sink `lab_no_show` → card 🔴 + idle `💤 🔴 🧪` → manager
  dialog ✅ (mock brain calls `close_send` via a canned CONFIRMED-turn stub tool
  invocation — the harness's normalizer mock yields `[[CONFIRM]]`; the tool is invoked
  DIRECTLY in the test (unit-style bridge) since the mocked manager never spawns tools
  — assert the fold flips to standard ❌ with the reason).
- **Q&A badge:** sink `lab_message(direction="lab")` → list row shows 💬 → invoke
  `mark_messages_seen` tool → badge gone.
- **Lab dialog failure path:** operator text → engine turn errors (mock manager yields
  `error`) → banner in the topic, input reopens, nothing written.

- [ ] **Step 1:** write all four — red where behaviour is missing, green-proving
  otherwise (these are the integration pins, not TDD drivers).
- [ ] **Step 2–4:** run `pytest tests/apps/potential/scenarios/test_receive_loop_e2e.py
  tests/apps/lab/e2e/test_lab_dialog_e2e.py -q` → PASS; then FULL `pytest tests/ -q`
  (cross-cutting phase — testing.md §1) → PASS; save output to a file
  (`pytest tests/ -q 2>&1 | tee others/pytest-1d-full.txt` — the hand-off's flake
  directive).
- [ ] **Step 5: commit** `git commit -m "test(e2e): receive loop + lab dialog scenarios"`

**DoD:** dev loop of §D-1 «Success criteria» demonstrably closes with no doctor и no
«Другое». **Risk:** flake residual — full-run output persisted.

### Task 25: Knowledge-sync — specs, manager skill, registries, timezone row (№19)

**Files:**
- Create: `docs/system/apps/potential/lab-receive.md` (events, states, colours, badges,
  Q&A pairing, the general-topic 1г boundary from Task 15)
- Modify: `docs/system/apps/potential/producer-dialog.md` (D5b, 5 new tools,
  FACTS/PHOTO, confirmed flag, identity ladder v2),
  `docs/system/libs/lab-link.md` (both ports + cancel/deliver),
  `docs/system/apps/lab/intake.md` (§9А fields, sink, classifier note),
  `docs/system/apps/lab/general-board.md` (sink calls, cancelled status, dialog feature,
  general topic; ALSO fix the stale «Config + registry (.env)» section — 1c moved it to
  `lab_partners`, spotted this session),
  `docs/system/libs/vision/vision-capture.md` (classification, escalation, reconcile,
  FileRef change, kill-switch),
  `docs/system/apps/potential/logging-events.md` + `docs/system/apps/lab/
  logging-events.md` (every event named in Tasks 1–22),
  `ai/surfaces/qa-assistant/potential/skills/…` manager skill (colours/deviations/💬/
  dialog actions — per `dev-manager-skill`, UZ verbatim from templates),
  `docs/system/apps/potential/events-catalog.md` (6 event types + payloads),
  `.claude/rules/timezone.md` — ONE registry row (applied-sync, rule-mandated —
  CLAUDE.md standing exception; list in the hand-off «⚠️ Owner — proposals» as
  «applied-sync: …»): `| Receive renders (wait-days, idle dates) | Asia/Tashkent |
  business_today() in track_b_analyses_line/idle_line | manager-facing day arithmetic |`
- Budget note: producer/classifier volumes → the hand-off (CLAUDE.md is owner-governed
  — proposal line only, plan C12 precedent).

- [ ] **Step 1–4:** author; verify every code citation in the touched specs EXISTS
  (`ls`/grep each path — the doc-recheck gate); `pytest tests/ -q` still green.
- [ ] **Step 5: commit** `git commit -m "docs(sync): lab-receive spec + producer/lab spec updates + registries + timezone row"`

**DoD:** dev-system-spec/manager-skill/brain triple in sync with shipped behaviour;
no stale citation. **Risk:** none.

---

## Spec-coverage map (design § → task)

| Design item | Task(s) |
|---|---|
| №1 sink port+adapter+wiring (§D-4.1) | 6, 7 |
| №2 events+fold (§D-4.2) | 4 |
| №3 renders (§D-4.3) | 8 |
| №4 advisor+report (§D-4.4) | 9 |
| №5 D5b deletion (§D-4.5) | 21 |
| №6 manager tools (§D-4.6) | 10, 11, 12 |
| №7 Q&A both directions (§D-4.7) | 12, 15 |
| №8 💬 read-model+badges (§D-4.8) | 5, 22 |
| №9 lab on engine + thread plumb (§D-4.9) | 1, 15 |
| №10 §9А(в) fields (§D-4.10) | 17 |
| №11 auto-classification (§D-4.11) | 18 |
| №12 identity upgrade (§D-4.12) | 3 (PHOTO), 13 |
| №13 age gates (§D-4.13) | 16 |
| №14 vision escalation (§D-4.14) | 19 |
| №15 GCS reconcile + FileRef.size (§D-4.15) | 20 |
| №16 seatbelts confirmed+FACTS (§D-4.16) | 2, 3 |
| №17 small debts (§D-4.17) | 10 (language), 14 |
| №18 brains (§D-4.18) | 23 |
| №19 knowledge-sync (§D-4.19) | 25 |
| Success criteria loop (§D-1) | 24 |

No orphan requirement; no orphan task (each row cites its design section).

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every §D-4.x row maps to a task (coverage map); terminology
  (send_id anchoring, fact-sheet, confirm frame) matches the design + shipped code names
  (`AnalysesState`, `LabDispatcher`, `BrainDialogSG`).
- [x] COMPLETENESS: PASS — coverage map closed both ways; every error path named per
  task (sink isolation, tool refusals, taxonomy, reupload row isolation, photo
  rejection); Clarify log C1–C25 ends with nothing open.
- [x] GRANULARITY: PASS — 25 tasks, each independently testable + rejectable; the one
  wide task (21) is a single-concern deletion with grep gates.
- [x] DEPENDENCY: PASS — graph table is topologically valid (checked pairwise: 3←1,
  5←4, 7←6, 11←{2,4,10}, 13←{2,3,5}, 15←{1,6,10}, 21←{8,11}, 23←{3,11–15}, 24←{15,21});
  `[P]` 17/18/19/20 touch disjoint files from 1–16 (verified by file lists); no
  two-deploy migration needed (all DDL additive, undeployed tables).
- [x] TESTABILITY: PASS — every task carries exact test paths, run commands, expected
  fail/pass.
- [x] FRESH-EXECUTOR: PASS — exact file:line anchors for every modify; interfaces give
  full signatures; deletions enumerated file-by-file.
- [x] SAFETY: PASS — per-task rollback = revert (one commit per task); irreversible
  actions none (no deploy, no push, additive DDL).
- [x] RELOCATIONS: PASS — no file is moved/renamed this phase; DELETIONS grepped
  repo-wide this session (38-file list embedded in Task 21; grep gates re-run in its
  Step 4).
- [x] OBSERVABILITY: PASS — every task lists its structlog events; receive chain
  reconstructable from `lab_sink_event_written` → fold debug lines →
  `brain_dialog_*`/`producer_tool_*`/`lab_dialog_*`; full payloads at DEBUG via
  existing `brain_dialog_turn` prompt/reply capture.
- [x] ERROR-SURFACING: PASS — sink failure, outcome mismatch, vision causes, reupload
  failures, classify infra all route `logger.error/exception` → TelegramErrorHandler;
  user-waiting paths keep bilingual banners (Task 3 mismatch banner; engine banners
  shipped).
- [x] GROUND-TRUTH: PASS — External-API ledger filled for gcs/aiogram/apscheduler/genai
  with installed-package `inspect.signature` evidence this session (+ context7 sweep
  2026-07-04 for GCS semantics: consistency, Class A pricing, free deletes);
  fhir.resources deliberately not a dep. ONE flagged verify-hook: the manager-name
  reader for `deliver_to_topic` (Task 12) — exact symbol resolved at Execute by grep
  (unverifiable cheaply at Plan; flagged, not silent).
- [x] CROSS-REFS: PASS — after final numbering, grepped the doc for `Task N`/`C\d`/`§D`
  pointers; all targets exist (Tasks 1–25, C1–C25, §D-1/2/4.x/5.x present in the
  design).
- [x] RED-FIXTURES: PASS — probes run this session against live code: AnalysesState
  lacks send_id/came_on/deviations; ACTIVE accordion gated (got `''`);
  `EventType.LAB_CAME` absent; `ToolContext.confirmed`/`ToolSignals.photo_file_ids`
  absent; `CandidateRow.unseen_lab_msgs` absent; idle lab_no_show renders `💤 ❌ 🧪`
  (expected 🔴). New-module tests exempt (ImportError).
- [x] PATH-PIN: PASS — every cited existing path verified by ls/grep this session
  (submenu_handler.py:363, fold.py:90, track_b_analyses_line.py:33,
  summary_tables.py:83, lab/001_init.sql:10, main_keyboard callers, 38-file deletion
  list, mock client lines 66/108, register_all lines 352–361); NEW files marked
  «Create». Design-named paths corrected where stale (C1, C2).
- [x] BLAST-GREP: PASS — container graph: new providers need only Pool (LabSink,
  Unseen) or patched client (Classifier); VisionProvider's NEW Redis dep enumerated to
  `tests/libs/providers/test_conduit_providers.py` (C21); `make_async_container` sites
  audited (34 files); `LabConfig` field defaults keep the 17 lab fixture files green
  (Task 10); `MainMessageService` optional kwarg avoids the 10-site ctor blast (C7).
- [x] GEMINI-REVIEW: ran on the full verbatim plan + design + 9 rules files + honest
  self-review (doc 107k + rules 98k chars, gemini-3.1-pro, $0.25, cost row appended to
  docs/development/gemini-costs.csv). 4 findings, each verified against source:
  F1 CONFIRMED-as-inconsistency → fixed (sink provider scope stated APP in both Tasks
  6/7 with the LabIntakeService/DI-§15 precedent); F2 CONFIRMED design/schema tension →
  C26 (deliver-only boundary + owner-proposals line in the hand-off); F3 REFUTED
  (dialog_key int — design staleness, code-cited in C4); F4 CONFIRMED → fixed
  (shared idempotent `register_content_rules` helper, `content_filter.py:57-71`
  idempotency verified).
- [x] OWNER-RECHECK (2026-07-05, owner-requested full re-verify pass): 5 defects found
  and fixed against re-read code — ① `compute_card_mode(contact)` impossible on the
  list path (`ContactRow` has no age/DOB; `fold_card_states` is shared — re-read
  `fold.py:76-142` + `contact_potential_repo.py:52`) → optional `age` kwarg, the card
  service supplies it (C10 revised, Task 16 rewritten); ② the `ANALYSES_COLLECTED`
  fold branch now explicitly KEEPS `send_id` (Task 8's clean-panel arm keys on it);
  ③ `sent_payload` ownership moved into Task 3 (was consumed in Task 3 but defined in
  the later Task 11 — dependency violation); ④ the cancelled board caption is
  per-reason (Перенесено / Отменено); ⑤ the classifier usage row pinned to
  `surface=DOCUMENT_READER` (capture carries no brain surface). C26 marked
  owner-ACCEPTED; the general-Q&A full route recorded as a REQUIRED Conveyor-2 design
  input (backlog Конвейер-2 row + hand-off proposals block).
