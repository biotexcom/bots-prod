# conveyor-2-lab-parity (f8c) — implementation plan

**Goal:** LAB PARITY — silent lab intake (one outcome reply per file), one shared 3 s
quiet window, known-file reuse without paid vision, the non-analysis glance fork, the
material-quality-complaint + panel-gap brain rules, the lab-General observer with R4
origin-routing, operator files in General, and the ONE CARD CORE extraction.

**Executor:** the `dev-execute` session, main context, task-by-task TDD, one pathspec
commit per green task. Subagents are FORBIDDEN for the work. NO deploy, NEVER merge to
`main` (big-bang). Stage and commit in SEPARATE Bash calls; `git add` only explicit
pathspecs (parallel-session sweep gotcha).

**Normative spec:** `docs/development/plans/2026-07-17-conveyor-2-triage-buttons-design.md`
— §3 rows 24–31 + §3.1 R1–R4 + §4.11–§4.13 + §4.14–§4.16. Read it IN FULL before Task 1.
This plan is the concrete HOW; on any conflict the design wins.

**Architecture:** everything extends shipped f7/f8a/f8b substrate: the per-topic
conductor (`libs/flows/topic_turns.py`), the observer fate machinery
(`libs/flows/observer_proposals.py`), the deliveries map (`libs/flows/delivered_refs.py`),
the total-capture seam (`libs/files/capture.py`), the paced `GroupSender`, and the lab
intake journal/poller pair. New `libs/` homes only where a 2nd project consumes the code
(PLACE rule 2): `libs/files/bare_capture.py`, `libs/telegram/dm_files.py`,
`libs/telegram/board_card.py`.

**Tech stack:** Python 3.13, aiogram 3.x, asyncpg, pydantic v2, stamina, structlog,
Dishka, pytest-asyncio + mock_server. No new external dependency is introduced.

## Context briefing — read FIRST (in this order)

1. The design doc above (§4.11–§4.13 are the f8c content; §2 supersession record; §4.16
   brain-authoring rule).
2. `.claude/rules/`: `process.md` · `logging.md` · `error-handling.md` · `handlers.md`
   (+ auto-loaded `handlers-potential.md` for `libs/flows/**`) · `middleware.md` ·
   `templates.md` · `database.md` · `testing.md` · `dependency-injection.md` ·
   `timezone.md`.
3. Source you will change (read each in full before its task):
   `apps/lab/features/board/intake_batch.py` · `apps/lab/services/lab_intake_service.py`
   · `apps/lab/services/intake_queue_poller.py` · `apps/lab/features/board/templates.py`
   · `apps/lab/features/board/intake_render.py` · `apps/lab/features/board/handlers.py` ·
   `apps/lab/features/dialog/{runner,handlers}.py` · `apps/lab/services/board_service.py`
   · `apps/lab/adapters/lab_link.py` · `libs/lab_link/__init__.py` ·
   `libs/flows/{observer_proposals,delivered_refs,brain_dialog,topic_turns}.py` ·
   `libs/files/{capture,repo,markers}.py` · `libs/middleware/feature/topic_group_guard.py`
   · `apps/doctor/features/dialog/media.py` · `apps/doctor/services/relay_executor.py` ·
   `apps/doctor/adapters/doctor_link.py` · `libs/doctor_link/__init__.py` ·
   `apps/lab/features/board/render.py` · `apps/doctor/features/board/render.py` ·
   `libs/telegram/media_albums.py` · `libs/templates/observer.py`.
4. Brains (Task 14 only): `ai/surfaces/lab-operator/CLAUDE.md`,
   `ai/surfaces/doctor-operator/CLAUDE.md` + `.claude/rules/1-observer.md`.

### Global constraints (exact values)

- Plan cap ≤16 tasks — this plan has 16.
- Trainee/operator-facing strings: bilingual `_t(ru, uz)`; lab surface renders hard-UZ
  (`force_uz()` at every render entry). Cycle docs are English-only — display-string
  WORDING is never written in this plan; Execute mirrors the
  `ObserverTemplates.relay_no_manager()` precedent and records new pairs in the
  conveyor-2 verbatims memory (`project_conveyor2_f7_observer_verbatims.md`).
- Every group send/edit rides `GroupSender` (drift-locked
  `tests/apps/lab/test_no_direct_group_io.py`). DMs ride plain `bot.*` (not the group
  budget) — the `RelayExecutor` precedent.
- Debounce: `QUIET_WINDOW_S = 3.0` (`libs/flows/topic_turns.py:41`) becomes the ONE
  constant for messages AND files.
- Migrations: additive only; fresh-DB count pin `tests/libs/test_migrate_fresh_db.py:77`
  is `applied == 46` today → 47 after Task 1.
- `pytest tests/` is the one canonical suite command (`testing.md` §1). During a task a
  narrowed path is fine; every "done/green" claim runs the full suite.
- mypy: run the full changed-set together before claiming clean (f8b post-work trap),
  e.g. `uv run mypy apps/lab apps/doctor libs tests/apps/lab tests/libs` at Task 16.
- Brain files: English-only, zero Cyrillic (`test_operator_brains_are_pure_english`);
  Execute invokes `dev-ai-brain` BEFORE editing any brain file (§4.16).
- Big-bang: do NOT merge to `main`; no interim stubs.

### Skill audit trail (dev-plan §2)

- READ in full: `python-idioms` (line-level style for every task) ·
  `error-handling-patterns` (narrow catches, log-or-raise, fire-and-forget supervision —
  Tasks 3/5/7/12) · `structured-logging` (event naming, contextvars, capture_logs
  testing — all tasks) · `python-testing-strategies` (AAA, factory fixtures, AsyncMock
  at boundaries — all tasks) · `python-layered-architecture` (new `libs/` module
  placement, Protocol-with-consumer — Tasks 6/9/10/13) · `python-design-patterns`
  (parameterized helpers over class hierarchies; three-before-abstracting — Task 13
  tripwire) · `async-python-patterns` (strong-ref fire-and-forget sets, no bare
  create_task — Tasks 5/7) · `telegram-features` (delete/edit matrix, media-group
  limits, toasts, reply parameters — Tasks 2/3/7/12) · `postgres-patterns` (additive
  DDL, `= ANY` batches, jsonb additivity — Tasks 1/4/9) · `test-quality` (fork +
  reuse logic property/mutation candidates — Tasks 4/5) · `mock-telegram-server`
  (handler tests — Tasks 7/11/12) · `dry` SKILL + ALL card shards (`cards-lab.md`,
  `cards-libs.md`, `cards-libs-flows.md`, `cards-libs-llm.md`).
- SKIPPED with proof: `redis-patterns` — no new direct Redis usage (the FSM
  `pending_files` stash rides aiogram `FSMContext` over the existing `RedisStorage`;
  the only Redis key family touched, `brain_dialog:q:*`, is untouched code);
  `fastapi-patterns` — no `api/` route changes; `docker-patterns` /
  `docker-networking-images` — no deployment/compose changes; `python-performance` —
  no hot-path/data-structure work (row 26 saves vision COST, a business rule);
  `tighten-types` / `try-except` — Execute-time audit skills, run on the code written
  (per `dev-execute`).
- `context7`: not triggered — no task names a NEW library or an unexercised external
  API surface (ledger below).

### External-API verification ledger (dev-plan §3)

No new library/SDK/external API is introduced. Every third-party surface this plan
touches is already exercised in-repo at the cited site (the consumer-shaped probe is
the shipped production code + its green suite):

- [x] aiogram `send_media_group` / `InputMedia*` — `libs/telegram/media_albums.py:59-92`
  (shipped f8b; mock-server route exists, `tests/mock_server`).
- [x] aiogram `ReplyParameters(allow_sending_without_reply=True)` —
  `apps/lab/features/board/intake_batch.py:237-240` (shipped).
- [x] aiogram `delete_messages` chunking — `libs/telegram/delete_messages.py` via
  `_delete_dialog_screen` (shipped f8a).
- [x] aiogram callback toasts (`cb.answer(text=...)`) — `_confirm_gate`
  `apps/lab/features/dialog/handlers.py:427-446` (shipped).
- [x] pydantic v2 frozen models + `Literal` fields — `RelayOutPayload`
  `libs/flows/observer_proposals.py:126-143`; probe P3 below proves the current
  rejection of `recipient="doctor"`.
- [x] stamina `retry_context` — `lab_intake_service.py:512-516` (unchanged).
- [x] asyncpg jsonb codec (dict passthrough) — `libs/providers/infra.py::_init_connection`
  cited by `lab_repo.py` docstring (unchanged; Task 9 only adds a jsonb KEY —
  additive per `database.md` §20).
- [x] Gemini classifier — `libs/vision/classifier.py::classify` (shipped; Task 5 calls
  the existing `FileCaptureService.capture_and_classify`, already consumer-proven by
  the doctor bare-file path `apps/doctor/features/dialog/media.py:217`).
- Nothing is deferred as unverifiable-at-Plan.

### Catalog check (REUSE-CATALOG)

Cards read: `cards-lab.md`, `cards-libs.md`, `cards-libs-flows.md`, `cards-libs-llm.md`
(all shards beside `.claude/skills/dry/SKILL.md`). Nearest components and verdicts:
- REUSED: `libs.flows.topic_turns` (conductor + `QUIET_WINDOW_S`),
  `libs.flows.observer_proposals` (fate hook, `write_confirmed_fate`,
  `record_relay_answered`, typed payloads), `libs.flows.delivered_refs`
  (`recent_manager_senders`, degrading wrappers), `libs.files.capture`
  (`capture_and_classify`), `libs.files.markers` (`file_marker_line` — its card already
  names the f8c lab fork as a reuse site), `libs.telegram.media_albums`,
  `libs.telegram.group_sender`, `apps.lab.features.board.card_ops`,
  `apps.lab.services.board_service` (`deliver_message`).
- EXTRACTED (2nd project ⇒ PLACE rule 2 MUST): doctor `_capture_bare_file` seam →
  `libs/files/bare_capture.py` (Task 6); `RelayExecutor._compose_dm`/`_send_one` →
  `libs/telegram/dm_files.py` (Task 10); board-render geometry →
  `libs/telegram/board_card.py` (Task 13).
- NOT merged (recorded tripwires kept): `intake_batch` vs conductor (different
  durability substrate — design §2); `_compose_dm` vs `media_albums` (DM caption rules
  differ — the card's tripwire; the extraction MOVES `_compose_dm`, it does not merge
  the two).
- Reuse probe re-run this session (scoped `--area apps/lab --area apps/doctor
  --area libs`, query "lab relay commit recipient routing pending file stash board card
  core jump link"): no direct neighbour beyond the catalog components above (7 of 721
  raw symbol matches, all i18n/config noise; 0 duplicate families in area) — matches
  the design's probe report.

### RED probes run at Plan time (RED-FIXTURES evidence)

- P1 `uv run python -c "from apps.lab.features.board import intake_batch;
  print(intake_batch._QUIET_WINDOW_S)"` → `1.5` (the 3.0 expectation is RED).
- P2 fate-hook classification probe: `_classify_reply` on a confirm with
  `facts_raw='{"kind": "relay_out", ...}'` returns `(RELAY_OUT, CONFIDENT)` and the
  hook's payload branch builds `ClarifyPayload` (RELAY_OUT is not in
  `_DECISION_HOOK_KINDS`) — the Task 8 `RelayOutPayload` expectation is RED.
- P3 `RelayOutPayload(recipient="doctor", ...)` → `pydantic.ValidationError` — the
  Task 8 literal-extension expectation is RED.
- All other claimed-RED fixtures hinge on symbols that do not exist yet
  (`source_message_id` column, `telegram_ids_by_hash`, `board_files_pass`,
  `RelayOrigin`, `libs/telegram/board_card.py`, `libs/files/bare_capture.py`,
  `libs/telegram/dm_files.py`) — ImportError/AttributeError/TypeError class, exempt
  as trivially red.

## Norms & Safeguards

- Logging: every new/changed path emits `structlog` events (INFO on prod), `module=lab`
  keys, `flow_run_id`/`lab_send_id` bound where the surrounding code already binds them;
  new event names registered in `docs/system/apps/lab/logging-events.md` (Task 16).
  Prod-reachable failures page via `logger.error`/`logger.exception` (error topic) —
  never silent (`logging.md` §5).
- Errors: narrow catches only; Telegram degrade catches are transient-complete
  (`error-handling.md` §5); repos raise, call sites own degrade; fire-and-forget tasks
  ride strong-ref sets + done-callbacks that page.
- Types: closed string sets are `StrEnum`/`Literal`; new data shapes are frozen
  dataclasses (`slots=True`) in-process; absence is `| None`. No `Any` in new
  signatures; `mypy` clean per task on the touched files, full changed-set at Task 16.
- Invariants that must NOT break: journal-first durability (a file is journaled before
  any await that can fail); exactly one of {flush, poller} runs a file (CAS
  `claim_buffered`); peek-then-commit in the conductor; delete-at-press protocol
  (screens die AT the press, background failure pages, no retry UX);
  `write_confirmed_fate` is the ONE confirmed-fate writer; `dialog_msg_ids` tracks BOT
  messages only; General thread rows store `thread_id=NULL` (F-2A-1); the foreign-girl
  guard (`REJECTED_DUPLICATE_FOREIGN`) authority is untouched.
- Coverage-twin discipline (hand-off gotcha): when one twin of a sibling pair gets a
  test (confirm↔cancel, fresh↔resume, girl-topic↔General, doctor↔lab), write the twin's
  test in the SAME task.
- Suite pins are re-pointed deliberately in the same task as the behaviour change —
  never weakened piecemeal.

## Clarify log (every ambiguity → resolution; nothing open)

1. **Outcome reply is a POST, not an anchor edit** (design row 24: "posted onto the
   file"). The ⏳ anchor machinery dies; the single outcome reply is posted as a native
   reply to the FILE message (`ReplyParameters(message_id=source_message_id,
   allow_sending_without_reply=True)`) when processing completes.
2. **Poller needs the file's message id after a restart** → new additive column
   `lab_intake_queue.source_message_id bigint NULL` (migration `lab/009`). Legacy NULL
   rows post the outcome WITHOUT a reply anchor (plain post into the thread) — accepted
   degrade, logged.
3. **`reply_message_id` column semantics** shift to "the posted outcome/notice message
   id" — set once the outcome (or dead-letter) is posted; the poller treats a non-NULL
   value as "already answered, do not re-post" (idempotency across retries).
4. **`download_retrying` posts ONCE** (attempt 0, after the inline stamina retries
   exhaust); later poller attempts are silent until `dead_letter_line` posts at the
   attempt cap. Rationale: with edits gone, per-attempt posts would spam the topic;
   the design keeps both lines as human-action events, not as a progress ladder.
5. **QUEUED goes fully silent**: `_on_failure` and `_park_unexpected` stop touching the
   topic (no queued line); the error topic still pages via the throttled choke point.
   `FileVerdict.QUEUED` stays (legacy trail rows render), but no writer posts its line.
6. **Known-file reuse trigger** = same girl + byte-identical content (hash) matching a
   file already in HER trail (any prior `telegram_file_id` of the same bytes). Reply =
   the DUPLICATE status line when the found trail verdict was accepted (slot outcome
   unchanged), else the found rejection verdict's own line; `seen_description` copied.
   A trail row is appended for the NEW file_id (event `ANALYSIS_REJECTED` with
   `verdict=duplicate` or the copied rejection verdict — the existing rejected-branch
   event convention), so a re-send BY THE SAME id later hits `_last_trail` directly.
   The foreign-girl case cannot match her own trail → falls through to the operator
   path where `record()`'s foreign guard fires exactly as today.
7. **Glance fork default**: classifier result `UNCLASSIFIED` (dev without Vertex, API
   error, hash miss) routes to the ANALYSIS arm (today's paid pipeline) — fail-safe:
   the operator brain itself names non-forms (`NOT_A_FORM`), so a missing label can
   only cost one vision read, never a lost file. `ANALYSIS_FORM` and
   `ULTRASOUND_VIDEO` also take the analysis arm; every OTHER label takes the dialog
   arm.
8. **The dialog arm's pending file** is stashed on the topic FSM
   (`pending_files: list[{file_id, file_kind, category, marker}]`, appended by the
   fork, read by the fate hook via a runner-supplied seam, cleared by ✅/◀ commit) —
   Redis-backed FSM, restart-safe. The eval pair `lab_glance_evaluated` is emitted at
   press time (glance category + human outcome).
9. **Lab relay payloads**: a lab confirm whose `[[FACTS:]]` carries
   `{"kind": "relay_out", "recipient": "manager"|"doctor", "text_ru": "..."}` becomes a
   RELAY_OUT row with `RelayOutPayload(recipient=..., text=<uz body>,
   text_ru=<facts>, press_class=PressClass.QA, file_ids/file_kinds=<pending stash>)`.
   `press_class` is fixed `qa` on the lab surface (operator-only buttons — no
   designated-presser split exists there; f8a §4.1).
10. **"Raise-side check refuses with a directive"** (design §4.12) is realized at the
    ✅ PRESS GATE — the earliest code moment on a tool-less surface: recipient
    resolution runs BEFORE delete-at-press; unresolvable → toast
    `ObserverTemplates.relay_no_recipient()` + INFO log, screen and row survive (the
    operator names the addressee in words → the new confirm supersedes). Recorded as a
    deliberate interpretation: the design's G7 wording assumes a tool refusal, which
    this surface cannot express at raise time.
11. **Doctor-bound origin routing (R4)** rides a new additive `origin` object inside
    the delivered `manager_msg` ref, written when the RelayExecutor delivers a doctor
    question into the lab: `{"pid": <doctor proposal id>, "contact_id": ...,
    "case_id": ..., "duty": "surrogate_verdict"|"donor_verdict",
    "doctor_group_id": <tg group id>}`. Resolution order for `recipient="doctor"`:
    reply-target ref with `origin` → else the thread's newest `manager_msg` ref with
    `origin` → else refuse (clarify 10). `origin.contact_id` AND `origin.duty` both
    present → deliver via `DoctorDispatcher.deliver_manager_message` (girl-bound);
    otherwise `doctor_group_id` present → a named `GroupSender` message into that
    group's General thread (girl-less — the R4 legal target; dormant at f8 but coded
    + tested with a fabricated ref); neither resolvable → refuse (clarify 10). Delivered lab answers also call
    `proposals.record_relay_answered(origin.pid, <posted msg id>)` so the doctor
    topic's `open questions:` line closes (the shipped C12 machinery).
12. **`recipient="manager"` resolution**: reply-target `manager_msg` ref's
    `sender_id` first, else `recent_manager_senders(chat_id, None, limit=1)`; the
    delivery is a named DM (`bot.*` via the extracted `libs/telegram/dm_files.py`),
    name-prefixed with the lab's registry name + the RU text (`text_ru`).
13. **General relays write `lab_answer` delivered refs** — `DeliveredKind.LAB_ANSWER`,
    ref `{"event_id": None, "pid": <lab proposal row id>}` (jsonb-additive; the
    docstring contract line gains `pid`). No candidate event is written (design R3/f9:
    "General confirms commit the relay path, not the sink-event path").
14. **Guard change is lab-scoped**: `TopicGroupGuard` gains a constructor flag
    `board_files_pass: bool = False`; ONLY the lab features pass `True`. The doctor
    group's guard behaviour is byte-identical to today (no doctor General machinery —
    R4 accepted residual).
15. **General files, captioned or bare, all ride the capture→glance path** (design row
    30 has no caption exception; total capture stays total). The submitted line text =
    the `file_marker_line(...)` marker, and a caption (when present) is appended after
    one space. The lab brain rule (Task 14) documents this shape.
16. **General files are NEVER journaled** in `lab_intake_queue` (no send row —
    `send_id` is NOT NULL there); durability point = the conductor's Redis queue, same
    exposure as the shipped doctor bare-file path (accepted at f8b).
17. **Card core extraction**: geometry only — `jump_link`, `short_name`, `TITLE_MAX`,
    `_SUPERGROUP_OFFSET`, title clamp/composition, the topic-jump 🔵-callback→🟢-URL
    button, the `[toggle, topic]` row assembly, and the two program maps (icons keyed
    by the shared program string literal — `LabProgram` is a `StrEnum`, so enum keys
    hash-match the shared `dict[str, str]`). Divergences STAY per surface: `force_uz`
    vs `force_ru`; lab arrival glyphs/`base_caption`/arrival `confirm_keyboard` and
    the collected→`success` toggle style; doctor `verdict_tail`/`verdict_glyphs`/
    HTML-escaped `board_caption` and the `program_emoji` unknown→fallback (lab stays
    total over its enum). Apps re-export nothing; they IMPORT the core and keep their
    public function names, so zero consumer repoints are needed.
18. **No file is moved or renamed** in this phase (extractions copy logic into new
    `libs/` modules and rewire the old bodies) → the relocation path-grep duty is
    vacuous; verified by inspection of the task list.
19. **`ToolContext.on_stage` seam and `ToolLadderStage` stay** (other consumers may
    arrive); the lab intake simply passes `on_stage=None`. `BoardTemplates.ladder_stage`
    + `_LADDER_POOLS` + `LadderStage` are deleted (their only consumers die with the
    ladder).
20. **Manager skill** (`potential-track-b`): asking-manager DM relays from lab General
    are NEW manager-visible behaviour → Task 16 syncs it via `dev-manager-skill`
    (design §4.15 said "verify at each phase" — verification outcome: touch needed).

## Task graph

Order: 1 → 2 → 3 → 4 → 5 · 6 → 7 · 8 → 9 → 10 → 11 → 12 · 13 [P] · 14 → 15 → 16.
`[P]`: Task 13 (card core) is independent of Tasks 2–12 and may run any time after
Task 1. Tasks 4 and 5 depend on 3; Task 7 depends on 6; Tasks 11–12 depend on 8–10;
Task 14 depends on 8 and 12 (vocabulary pins); Tasks 15–16 run last.

---

### Task 1: Migration `lab/009` — `source_message_id` on the intake queue

**Files:**
- Create: `db/migrations/lab/009_queue_source_message.sql`
- Modify: `apps/lab/services/lab_intake_service.py` (`journal_drop`),
  `apps/lab/repositories/lab_repo.py` (`enqueue`, `claim_due`, `QueueRow`),
  `apps/lab/features/board/intake_batch.py` (`submit_file` passes it)
- Test: `tests/libs/test_migrate_fresh_db.py:77` (count 46 → 47),
  `tests/apps/lab/repositories/` (existing enqueue/claim tests extended)

**Interfaces (produces):** `QueueRow.source_message_id: int | None`;
`LabRepository.enqueue(..., source_message_id: int | None = None)`;
`LabIntakeService.journal_drop(..., source_message_id: int | None = None)`.

- [ ] Step 1 — migration file:

```sql
-- f8c row 24: the outcome reply is POSTED as a reply to the FILE message;
-- the poller needs the file's message id after a restart. Additive; legacy
-- NULL rows post without a reply anchor.
ALTER TABLE call_bot.lab_intake_queue
    ADD COLUMN source_message_id bigint;
```

- [ ] Step 2 — RED evidence: run
  `pytest tests/libs/test_migrate_fresh_db.py -n 0` BEFORE touching the pin —
  it passes at 46 (proving the baseline); after Step 1 the same run FAILS at
  the `applied == 46` assert (47 applied). Then bump the pin to
  `assert applied == 47` and update its comment to `... + 9 lab ...`.
  Additionally extend one repo test asserting `QueueRow.source_message_id`
  round-trips through `enqueue`/`claim_due` (AttributeError-red before the
  code change).
- [ ] Step 3 — thread the column: `enqueue` inserts it; `claim_due` selects it;
  `QueueRow` gains the field (default `None` LAST in the dataclass);
  `journal_drop` forwards it; `submit_file` passes
  `source_message_id=source_message_id` into `journal_drop`.
- [ ] Step 4 — run `pytest tests/libs/test_migrate_fresh_db.py tests/apps/lab/repositories -n auto`
  → PASS.
- [ ] Step 5 — commit (pathspec: the 5 files above).

**DoD:** fresh DB applies 47 migrations; a journaled drop stores the file's message id;
mypy clean on the touched files. **Risk/rollback:** additive column — revert = drop the
commit (never edit an applied migration; on a broken dev DB ship `010_fix`).

---

### Task 2: Collector — anchors dead, ONE 3 s quiet window (rows 24+25)

**Files:**
- Modify: `apps/lab/features/board/intake_batch.py`
- Test: `tests/apps/lab/features/board/test_intake_batch.py` (deliberate RED wave)

**Interfaces (produces):** `submit_file(...)` unchanged signature; the collector no
longer posts anything and no longer passes `reply_message_id`/`seq` to
`intake_file`.

- [ ] Step 1 — failing tests, edited in the SAME task as the behaviour change:
  - replace `test_burst_anchors_every_file_then_processes_in_order` with
    `test_burst_posts_nothing_and_processes_in_order` — after a 3-file burst
    flush, the fake sender recorded ZERO `send_message` calls and
    `intake.intake_file` ran 3× in arrival order, its call kwargs carrying
    NO `reply_message_id` and NO `seq` (the params are removed in Task 3;
    until then the collector simply stops passing them);
  - delete `test_anchor_failure_degrades_to_none`,
    `test_anchor_network_error_never_kills_the_pack` (anchor machinery gone);
  - add `test_quiet_window_is_the_conductor_constant`:

```python
def test_quiet_window_is_the_conductor_constant() -> None:
    from apps.lab.features.board import intake_batch
    from libs.flows.topic_turns import QUIET_WINDOW_S

    assert intake_batch._QUIET_WINDOW_S == QUIET_WINDOW_S == 3.0
```

  Run: `pytest tests/apps/lab/features/board/test_intake_batch.py -n 0` →
  FAIL (P1 proved `1.5` live).
- [ ] Step 2 — implement: `_QUIET_WINDOW_S = QUIET_WINDOW_S` (imported from
  `libs.flows.topic_turns`; keep the module-level name — tests monkeypatch it);
  delete `_post_anchor`, `_SEND_SEQ`, `_next_seq`, the `staged` anchor loop
  (flush iterates `burst.files` directly, calling `intake_file(...)` without
  `reply_message_id`/`seq`); keep `_lock`/`_evict_oldest_idle`/journal-first/
  CAS-skip logic byte-identical; update the module docstring (no ladder, one
  shared window, one outcome reply posted by the service).
- [ ] Step 3 — run the file's tests → PASS; run
  `pytest tests/apps/lab/features/board -n auto` and fix collateral pins in
  `test_handlers.py` in the same commit.
- [ ] Step 4 — commit.

**DoD:** a burst produces zero collector posts; the window is 3.0 s; journal/CAS
invariants still pass. **Risk:** losing the eviction/lock bounds — the surviving tests
(`test_lock_dict_is_bounded`, `test_flush_skips_file_reclaimed_by_poller`) pin them.

---

### Task 3: Intake service + poller — the one posted outcome reply (row 24)

**Files:**
- Modify: `apps/lab/services/lab_intake_service.py`,
  `apps/lab/services/intake_queue_poller.py`,
  `apps/lab/features/board/templates.py` (delete `ladder_stage`, `_LADDER_POOLS`,
  `LadderStage`)
- Test: `tests/apps/lab/services/test_lab_intake_service.py`,
  `tests/apps/lab/services/test_intake_poller.py`,
  `tests/apps/lab/features/board/test_templates.py`,
  `tests/apps/lab/e2e/test_intake_flow.py` (repoints)

**Interfaces (produces):**
`LabIntakeService.intake_file(..., source_message_id: int | None = None, ...)` —
`reply_message_id`/`seq` params REMOVED; private
`async def _post_outcome_reply(self, group_id: int, thread_id: int, text: str,
*, source_message_id: int | None) -> int` (posts via `GroupSender.send_message`,
`parse_mode=None`, native reply with `allow_sending_without_reply=True` when the
source id is known, plain post otherwise; returns the message id);
`repaint_from_trail(...)` keeps its signature but POSTS when
`reply_id is None` and SKIPS when the row already has one (clarify 3).

- [ ] Step 1 — failing tests (RED wave, same-task repoints):
  - happy path: `intake_file` on a recorded file posts EXACTLY ONE message —
    `file_reply(verdict, seen_description)` — as a reply to `source_message_id`;
    no edit calls; `set_queue_reply` stores the posted id;
  - engine failure: NO topic post at all (queued line dead), row re-dued,
    error-topic choke point called (`capture_logs` sees `lab_intake_error`);
  - download failure: the `download_retrying` line POSTED once (reply to the
    file), row re-dued;
  - unexpected exception: NO topic post, row re-dued (park silent);
  - pool-contended branch: no ⏳ post;
  - stage hook: `_run_operator` called with `on_stage=None` (assert the
    kwarg), `_make_stage_hook`/`_stage_tasks` gone (AttributeError pins);
  - poller: trail-present retry POSTS the outcome once (second retry with
    `reply_message_id` set posts nothing); attempt-cap posts
    `dead_letter_line` as a fresh reply; templates: `ladder_stage` gone.
  Run: the three test files → FAIL.
- [ ] Step 2 — implement in `lab_intake_service.py`:
  - delete `_ensure_reply`, `_make_stage_hook`, `_on_stage_done`,
    `_stage_tasks` (slot too), the contended-⏳ block, `edit_reply`;
  - `intake_file`: no anchor step; on trail → `mid = await
    self._post_outcome_reply(group_id, thread_id, file_reply(...),
    source_message_id=source_message_id)` then `set_queue_reply(row, mid)`
    (row = `queue_id or queue_row_id`); `could_not_process()` fallback posts
    the same way; `_on_failure` drops its final `_edit` (keep re-due + error
    topic); `_on_download_failure` posts the retrying line via
    `_post_outcome_reply` (only on attempt 0 — it only ever runs there);
    `_park_unexpected` drops the reply edit;
  - `repaint_from_trail`: if `reply_id is not None` → `RepaintOutcome(True,
    ...)` without posting (already answered); else post the outcome +
    persist via a `set_reply: Callable` — simpler: return the posted id in
    `RepaintOutcome(posted_message_id: int | None = None)` and let the poller
    call `repo.set_queue_reply`;
  - `_edit` stays ONLY for `_sync_card` internals? — it does not: `_sync_card`
    rides `edit_card_caption`; delete `_edit` and `_EDIT_ERRORS` if the last
    caller is gone (grep first);
  - poller: dead-letter branch posts `dead_letter_line()` via a new
    `intake.post_notice(group_id, thread_id, source_message_id, text)` thin
    wrapper over `_post_outcome_reply` (poller has thread_id + the row's
    `source_message_id`); intermediate bumps stay silent;
  - templates: delete the ladder block; keep `download_retrying`,
    `dead_letter_line`, `queued_line` (legacy render only — add a comment),
    `could_not_process`.
  - logging: `lab_intake_outcome_posted` (INFO: send_id, file_id, verdict,
    message_id) on every outcome post; keep `lab_intake_completed` outcomes.
- [ ] Step 3 — run the three files + `pytest tests/apps/lab -n auto` → PASS
  (fix remaining pins: `test_intake_regressions.py`, `test_lab_intake_video.py`,
  e2e — all in this commit).
- [ ] Step 4 — commit.

**DoD:** one bot reply per file, posted on completion; failures silent in-topic but
paged; poller idempotent (no double outcome). **Risk:** silent-failure regressions —
the failing-path tests above are the guard; rollback = revert commit (no DDL).

---

### Task 4: Known-file reuse (row 26)

**Files:**
- Modify: `libs/files/repo.py` (new query), `apps/lab/services/lab_intake_service.py`
- Test: `tests/libs/files/` (repo), `tests/apps/lab/services/test_lab_intake_service.py`

**Interfaces (produces):**
`FilesRepository.telegram_ids_by_hash(content_hash: str, *, limit: int = 20) ->
list[str]` (newest first, `telegram_file_id IS NOT NULL`);
`LabIntakeService._find_reusable_trail(snapshot, content_hash) -> FileTrail | None`.

- [ ] Step 1 — failing tests:
  - repo: insert two rows sharing a hash → `telegram_ids_by_hash` returns both
    ids newest-first (AttributeError-red);
  - service: a file whose bytes hash-match a trail entry of the SAME girl
    (different telegram id) → NO `_run_operator` call; ONE outcome post with
    the `DUPLICATE` status line + the stored `seen_description`; a trail entry
    appended for the new file_id; queue row `mark_done`;
  - twin: stored trail verdict `REJECTED_OLD` → the posted line is the
    `REJECTED_OLD` line (copied verdict, not DUPLICATE);
  - guard: bytes slotted for ANOTHER girl only → the reuse probe misses (her
    trail has no match) and the operator path runs (foreign guard untouched).
- [ ] Step 2 — implement:

```python
async def telegram_ids_by_hash(
    self, content_hash: str, *, limit: int = 20
) -> list[str]:
    rows = await self._pool.fetch(
        """
        SELECT telegram_file_id FROM call_bot.files
        WHERE content_hash = $1 AND telegram_file_id IS NOT NULL
        ORDER BY id DESC
        LIMIT $2
        """,
        content_hash,
        limit,
    )
    return [r["telegram_file_id"] for r in rows]
```

  In `intake_file`, AFTER the capture probe (Execute amendment — the plan's
  original `_sha256_file(capture_path)` re-hash is wrong: under mocked download
  the scratch file does not exist, so every intake unit test would raise
  FileNotFoundError; the captured `files` row already stores the hash): source
  `content_hash` from the captured `FileRecord` — on the capture branch re-read
  `by_telegram_file_id(file_id)` after `capture()`, on the skip branch use the
  probed `existing`. No separate file read, no double-hash. Then look up prior ids
  (`telegram_ids_by_hash`), intersect with the snapshot trail (newest trail entry
  whose `file_id` is in the id set); on a hit: append the trail entry + event via
  `apply_to_snapshot` (rejected-branch convention, `verdict=DUPLICATE` when the
  found verdict is in `_ACCEPT_VERDICTS`, else the found verdict;
  payload `{"file_id": <new id>, "verdict": ..., "reused_from_file_id": <found id>}`),
  post the outcome reply, `mark_done`, log `lab_known_file_reused` (INFO:
  send_id, file_id, reused_from_file_id, verdict) and return True — no
  `_run_operator`, no completeness turn (slots unchanged). Total capture stays
  total (capture always runs before the reuse fork).
- [ ] Step 3 — run `pytest tests/apps/lab tests/libs/files -n auto` → PASS.
- [ ] Step 4 — commit.

**DoD:** a byte-identical re-send by the same girl costs zero vision and answers with
the stored outcome; the foreign-girl guard behaviour is bit-identical to today.
**Risk (grill 5):** resurrecting a wrong stored extraction — accepted by design (the
reply is as visible as the first time); the typed correction path is untouched.

---

### Task 5: Girl-topic non-analysis fork (row 27)

**Files:**
- Modify: `apps/lab/services/lab_intake_service.py`,
  `apps/lab/features/dialog/runner.py` (stash plumbing — see Task 8 seam)
- Test: `tests/apps/lab/services/test_lab_intake_service.py`,
  `tests/apps/lab/features/dialog/test_lab_dialog.py`

**Interfaces (produces):** inside `intake_file`, after capture: the classify label
decides the arm. Consumes `FileCaptureService.capture_and_classify` (exists —
`libs/files/capture.py:126`). Produces the FSM stash entry shape (list under key
`pending_files`): `{"file_id": str, "file_kind": str, "category": str,
"marker": str}` and the submitted marker `TopicLine` (text = marker, `file_id`,
`file_kind`, `surface=Surface.LAB_OPERATOR.value`).

- [ ] Step 1 — failing tests:
  - a `receipt`-classified file → NO `_run_operator`; queue row `mark_done`;
    `conductor.submit` called once with a `TopicLine` whose text is
    `file_marker_line(record_id, FileCategory.RECEIPT)` and whose
    `file_id`/`file_kind` match the drop; FSM data `pending_files` gained one
    entry; log `lab_glance_forked` seen;
  - `analysis_form` and `UNCLASSIFIED` labels → the operator path runs exactly
    as today (twin test, clarify 7);
  - the fork replaces the fire-and-forget classify: `capture_and_classify`
    awaited (assert the capture mock method called once, `capture()` not).
- [ ] Step 2 — implement: swap the capture step to
  `_ref, record_id, category = await self._capture.capture_and_classify(...)`
  (keep the existing existing-row probe: when `by_telegram_file_id` hits,
  reuse ITS `category` via `files.by_id`-free read — the record already
  carries it — and skip re-capture); fork:

```python
_ANALYSIS_ARM = frozenset(
    {FileCategory.ANALYSIS_FORM, FileCategory.ULTRASOUND_VIDEO,
     FileCategory.UNCLASSIFIED}
)
```

  non-analysis → `mark_done` the queue row, submit the marker line to
  `TopicTurnConductor` (inject the conductor into `LabIntakeService.__init__`
  — new keyword `conductor: TopicTurnConductor | None = None`, provider wiring
  in `apps/lab/providers/intake.py`; `None` keeps legacy tests valid and
  routes everything down the analysis arm with a WARNING), append the stash
  entry via the storage-backed FSM (build `FSMContext` exactly as the runner
  does — `StorageKey(bot_id=self._bot.id, chat_id=group_id, user_id=group_id,
  thread_id=thread_id)`), log `lab_glance_forked` (INFO: send_id, file_id,
  category, files_row_id), return True.
- [ ] Step 3 — BLAST-GREP the service constructor: update every construction
  site (`grep -rn "LabIntakeService(" apps tests | grep -v def`) with the new
  kwarg where the test needs the fork, leave others on the `None` default.
- [ ] Step 4 — run `pytest tests/apps/lab -n auto` → PASS; commit.

**DoD:** a selfie/receipt/passport drop in a girl topic yields no vision read and no
per-file reply; the observer receives the marker line; analysis files unchanged.
**Risk:** mis-fork of a real form — bounded by clarify 7 (UNCLASSIFIED → analysis arm).

---

### Task 6: Extract the bare-capture seam to `libs/files/bare_capture.py`

**Files:**
- Create: `libs/files/bare_capture.py`
- Modify: `apps/doctor/features/dialog/media.py` (delegate)
- Test: create `tests/libs/files/test_bare_capture.py`; existing doctor media tests
  stay green unchanged (behaviour identity pin)

**Interfaces (produces):**

```python
@dataclass(frozen=True, slots=True)
class BareFileJob:
    key: TopicKey
    message_id: int
    from_id: int
    file_id: str
    file_kind: str
    mime: str
    surface: str
    ts: str
    contact_id: int | None = None
    caption: str | None = None

async def capture_and_submit_bare_file(
    bot: Bot,
    capture: FileCaptureService,
    conductor: TopicTurnConductor,
    job: BareFileJob,
    *,
    source: FileSource,
    on_captured: Callable[[int | None, FileCategory], Awaitable[None]]
    | None = None,
) -> None: ...
```

Behaviour = the doctor `_capture_bare_file` body verbatim (mkstemp scratch,
download, `capture_and_classify`, degrade to `[file] unclassified` + error page,
submit the marker line; caption appended after one space when present;
`on_captured` fires before the submit — the lab General path uses it to stash
`pending_files`). PLACE rule 2 (2nd project = MUST move to libs).

- [ ] Step 1 — failing test: happy path (marker line submitted with
  `file_id`/`file_kind`, capture called once) + failure path (capture raises →
  `[file] unclassified` line still submitted, `logger.exception` seen) —
  ImportError-red.
- [ ] Step 2 — implement the module; rewrite doctor `_capture_bare_file` as a
  thin call (`source=FileSource.DOCTOR`, `surface=Surface.DOCTOR_OPERATOR.value`,
  `contact_id=topic.case.contact_id`, no caption, no `on_captured`); keep
  `_spawn_media_task` supervision doctor-side.
- [ ] Step 3 — run `pytest tests/libs/files tests/apps/doctor -n auto` → PASS
  (doctor media tests unchanged = identity proof).
- [ ] Step 4 — commit + dry card: add a `libs.files.bare_capture` card to
  `.claude/skills/dry/cards-libs.md` (same commit — standing exception 3).

**DoD:** one shared seam, doctor behaviour byte-identical (its tests untouched).

---

### Task 7: Files in the lab General thread (row 30)

**Files:**
- Modify: `libs/middleware/feature/topic_group_guard.py` (ctor flag),
  `apps/lab/features/board/__init__.py` + `apps/lab/features/dialog/__init__.py`
  (pass `board_files_pass=True`), `apps/lab/features/board/handlers.py`
  (General file branch)
- Test: `tests/libs/middleware/` guard tests,
  `tests/apps/lab/features/board/test_handlers.py`,
  doctor guard twin in `tests/apps/doctor/`

**Interfaces:** `TopicGroupGuard(is_allowed, *, group_id, board_topic_id,
board_files_pass: bool = False)`. Consumes Task 6's
`capture_and_submit_bare_file` with `source=FileSource.LAB`, `contact_id=None`,
`surface=Surface.LAB_OPERATOR.value`, `caption=msg.caption`, and an
`on_captured` that appends the `pending_files` stash entry on the General FSM.

- [ ] Step 1 — failing tests:
  - guard with `board_files_pass=True`: an ALLOWED user's photo on the board
    thread reaches the handler (today: deleted-with-hint) — TypeError-red on
    the ctor kwarg; non-operator photo still deleted; allowed TEXT unchanged;
  - guard default (`False`): behaviour byte-identical (doctor twin pin);
  - board handler: a General photo from an operator spawns the capture task
    (assert via the seam mock) and does NOT touch `LabIntakeService.intake_file`
    or reply `not_arrived_yet`; log `lab_general_file_received` seen.
- [ ] Step 2 — implement: guard `_on_message` board branch becomes
  `if allowed and (msg.text is not None or (self._board_files_pass and
  _has_media(msg))): return await handler(msg, data)` where `_has_media`
  checks photo/document/video; lab `setup()`s pass `True`; board handler's
  `on_premature_file`: when `thread_id is None or thread_id == GENERAL_THREAD_ID`
  and `cfg` is bound → run the General path (supervised fire-and-forget task,
  module-level strong-ref set + error-paging done-callback, the
  `intake_batch._spawn` pattern) instead of `return`; keep girl-topic logic
  untouched.
- [ ] Step 3 — run `pytest tests/libs/middleware tests/apps/lab tests/apps/doctor -n auto`
  → PASS.
- [ ] Step 4 — commit.

**DoD:** an operator's General file is captured + glanced + lands as a marker line in
the General dialog; the doctor group and non-operators see today's behaviour.

---

### Task 8: Typed relay payloads on the lab surface (rows 29/§4.7)

**Files:**
- Modify: `libs/flows/observer_proposals.py` (`RelayOutPayload.recipient` literal,
  `FateHookSeams.pending_files`, the hook's RELAY_OUT branch),
  `apps/doctor/services/relay_executor.py` (explicit refusal of a non-doctor-side
  recipient), `apps/lab/features/dialog/runner.py` (seam wiring)
- Test: `tests/libs/flows/test_observer_proposals.py`,
  `tests/apps/doctor/services/` relay executor tests,
  `tests/apps/doctor/test_brain_contract.py` (vocabulary pin — verify no change
  needed for the doctor's `manager|lab` set; add the lab-side pin in
  `tests/apps/lab/test_lab_operator_brain_drift.py` at Task 14)

**Interfaces (produces):**
`RelayOutPayload.recipient: Literal["manager", "lab", "doctor"]`;
`FateHookSeams.pending_files: Callable[[], Awaitable[list[dict[str, str]]]] | None
= None` (async reader returning the FSM stash — the hook must read it at raise
time, after the turn's updates landed);
the hook: a CONFIDENT confirm classified `RELAY_OUT` builds

```python
RelayOutPayload(
    recipient=facts.get("recipient", ""),  # ValidationError when unknown — LOUD
    text=posted.body,
    text_ru=str(facts.get("text_ru", "") or ""),
    press_class=PressClass.QA,
    file_ids=[f["file_id"] for f in stash],
    file_kinds=[f["file_kind"] for f in stash],
)
```

with `stash = await seams.pending_files()` when the seam is set, else `[]`; a
`ValidationError` is caught by the hook's existing blanket
`observer_fate_write_failed` guard (the reply stays posted — G4; the press gate
then finds no row and refuses stale — acceptable, logged).

- [ ] Step 1 — failing tests (P2/P3 proved RED):
  - `parse_payload(RELAY_OUT, {..., "recipient": "doctor", ...})` returns a
    `RelayOutPayload` (P3 inverse);
  - the fate hook with `facts_raw='{"kind": "relay_out", "recipient":
    "manager", "text_ru": "x"}'` inserts a row whose payload parses as
    `RelayOutPayload` with the stash files (P2 inverse);
  - twin: a decision confirm still builds `DecisionPayload`; a plain reply
    still CLARIFY;
  - RelayExecutor: a row with `recipient="doctor"` raises `ValueError`
    ("not deliverable on the doctor surface") instead of silently routing to
    the lab arm.
- [ ] Step 2 — implement; in `RelayExecutor.execute` add the explicit branch
  before the manager/lab fork:

```python
if recipient == "doctor":
    raise ValueError(
        f"proposal {row.id} recipient=doctor is a lab-surface relay "
        "— not deliverable by the doctor executor"
    )
```

- [ ] Step 3 — wire the lab runner: `_lab_observer_seam` passes
  `FateHookSeams(strip_keyboard=strip_cb, pending_files=<reader>)` where the
  reader re-reads `state.get_data().get("pending_files", [])`.
- [ ] Step 4 — run `pytest tests/libs/flows tests/apps/doctor tests/apps/lab -n auto`
  → PASS; commit.

**DoD:** the lab fate hook persists real RELAY_OUT rows; unknown recipients fail loud;
doctor executor refuses foreign recipients.

---

### Task 9: Origin threading through the lab deliver seam (R4 plumbing)

**Files:**
- Modify: `libs/lab_link/__init__.py` (`RelayOrigin` + `deliver(origin=...)`),
  `apps/lab/adapters/lab_link.py`, `apps/lab/services/board_service.py`
  (`deliver_message(origin=...)` → merged into the `manager_msg` ref),
  `apps/doctor/services/relay_executor.py` (`_deliver_lab` passes origin),
  `libs/flows/delivered_refs.py` (docstring contract + `latest_with_origin`)
- Test: `tests/libs/flows/test_delivered_refs.py`,
  `tests/apps/lab/services/test_deliver.py`,
  `tests/apps/doctor/services/` relay executor tests,
  `tests/libs/` port drift-lock (`test_port_boundary` stays green — stdlib only)

**Interfaces (produces):**

```python
# libs/lab_link (stdlib-only — dataclass + typing)
@dataclass(frozen=True, slots=True)
class RelayOrigin:
    pid: int
    contact_id: int | None
    case_id: int | None
    duty: str | None            # "surrogate_verdict" | "donor_verdict"
    doctor_group_id: int | None  # tg group id

    def dump(self) -> dict[str, int | str | None]: ...
# LabDispatcher.deliver(..., origin: RelayOrigin | None = None)
```

`DeliveredRefsRepo.latest_with_origin(chat_id: int, thread_id: int | None) ->
DeliveredRef | None` — newest `manager_msg` ref whose jsonb has an `origin` key
(two WHERE variants for thread NULL vs value, the `recent_manager_senders`
precedent — do NOT "simplify" to `IS NOT DISTINCT FROM`).

- [ ] Step 1 — failing tests: port dataclass round-trip (ImportError-red);
  `deliver_message(origin=...)` writes
  `ref == {"sender_id": ..., "event_id": None, "origin": {...}}`;
  `latest_with_origin` picks the newest origin-carrying ref and ignores
  plain ones; RelayExecutor `_deliver_lab` passes
  `RelayOrigin(pid=row.id, contact_id=topic.case.contact_id,
  case_id=topic.case.id, duty=<registry.routing_duty_for_doctor(...) value or
  None>, doctor_group_id=<duty_row.tg_group_id or None>)` (assert via the
  dispatcher mock).
- [ ] Step 2 — implement (jsonb-additive; update the `DeliveredRef` ref-key
  contract comment: `manager_msg` gains optional `origin`).
- [ ] Step 3 — run `pytest tests/libs tests/apps/lab tests/apps/doctor -n auto`
  → PASS; commit + dry card touch (`cards-libs-flows.md` delivered_refs card:
  origin key + `latest_with_origin`).

**DoD:** every doctor question delivered into the lab carries a machine-resolvable
origin; legacy rows (no origin) are tolerated everywhere.

---

### Task 10: Extract the DM composer to `libs/telegram/dm_files.py`

**Files:**
- Create: `libs/telegram/dm_files.py`
- Modify: `apps/doctor/services/relay_executor.py` (delegate)
- Test: create `tests/libs/telegram/test_dm_files.py`; existing relay-executor DM
  tests stay green unchanged (identity pin)

**Interfaces (produces):**

```python
async def send_named_dm(
    bot: Bot, chat_id: int, text: str, files: Sequence[FilePair]
) -> list[int]: ...
```

Body = `RelayExecutor._compose_dm` + `_send_one` MOVED verbatim (caption-fits /
same-kind-album / text-first rules, `_CAPTION_MAX = 1024`); the executor keeps
thin wrappers calling it. PLACE rule 2 (the lab General manager relay is the 2nd
project). The `media_albums` wrong-abstraction tripwire stands — this is a MOVE,
not a merge.

- [ ] Step 1 — failing test: ImportError-red unit tests for the four caption
  branches (no files / one file captioned / same-kind album / mixed kinds).
- [ ] Step 2 — implement the move; run `/prove-pure-move` over the moved
  function bodies (executor → libs) — the composer logic is mechanical.
- [ ] Step 3 — `pytest tests/libs/telegram tests/apps/doctor -n auto` → PASS;
  commit + dry card (`cards-libs.md`: new `libs.telegram.dm_files` card, NOT-for
  line pointing at `media_albums`).

---

### Task 11: Lab General observer wiring (row 29 — raise side)

**Files:**
- Modify: `apps/lab/features/dialog/runner.py`
  (`_lab_observer_seam`, `_resolve_lab_replies`, `_with_observer_head` call site)
- Test: `tests/apps/lab/features/dialog/test_lab_dialog.py`,
  `tests/libs/flows/test_brain_dialog_observer.py` (keyboard drift twin)

**Interfaces:** General turns (`send is None`) now build the SAME observer seam as
girl topics with `contact_id=None`; `_with_observer_head` runs for General too;
`_resolve_lab_replies` drops its `send is None` early return (the map now has
General rows). Confidence: `ProposalStateReader`/`build_reply_fate_hook`/
`_TOPIC_WHERE` are NULL-topic-safe (code-verified:
`libs/flows/observer_proposals.py:304`).

- [ ] Step 1 — failing tests: a General batch turn passes an `ObserverSeam` into
  `run_topic_turn` (today: None — assert via a captured `BrainTurnDeps`);
  General first turn prepends the observer STATE head; a General reply onto a
  delivered file resolves to the file suffix. Twin: girl-topic behaviour
  unchanged.
- [ ] Step 2 — implement (delete the C26 guard comments; General keeps
  `dialog_key=-lab_id`, `place="general questions"`).
- [ ] Step 3 — `pytest tests/apps/lab tests/libs/flows -n auto` → PASS; commit.

**DoD:** the General thread is a full observer room minus girl-bound tools; questions
are buttonless (engine `_reply_keyboard` already returns None under the seam —
`libs/flows/brain_dialog.py:350-358`, no change needed).

---

### Task 12: General relay commit — resolution, refusal, delivery (row 29 — press side)

**Files:**
- Modify: `apps/lab/features/dialog/handlers.py` (gate + `_commit_general_relay`),
  `libs/templates/observer.py` (`relay_no_recipient()`)
- Test: `tests/apps/lab/features/dialog/test_lab_dialog.py` (+ a new
  `tests/apps/lab/features/dialog/test_general_relay.py`)

**Interfaces (consumes):** Tasks 8–10 (`RelayOutPayload.recipient`,
`RelayOrigin` refs, `send_named_dm`), `DoctorDispatcher.deliver_manager_message`
(extended below), `write_confirmed_fate`, `record_relay_answered`,
`record_delivered_ref` (kind `LAB_ANSWER`, ref `{"event_id": None, "pid": ...}`).

**Port extension:** `libs/doctor_link.DoctorDispatcher.deliver_manager_message`
gains `files: Sequence[tuple[str, str]] = ()` (additive, default keeps every
caller valid); the adapter (`apps/doctor/adapters/doctor_link.py`) posts each
`files` item exactly like the existing single `file` branch (per-kind send +
FILE ref) before the text message.

**Behaviour:**
1. `_confirm_gate`: General (`thread_id is None`) + a resolvable RELAY_OUT row →
   ALLOWED (replace today's `lab_confirm_general_ignored` drop). Girl topics
   unchanged.
2. Before delete-at-press, resolve the target:
   - parse `parse_payload(row.kind, row.payload)`; not a `RelayOutPayload` →
     today's silent no-commit path (log);
   - `recipient == "manager"`: reply-target `manager_msg` ref `sender_id` →
     else `recent_manager_senders(chat_id, None, limit=1)` → else REFUSE:
     `cb.answer(ObserverTemplates.relay_no_recipient())`, log
     `observer_relay_no_recipient` (INFO), return (screen + row survive);
   - `recipient == "doctor"`: reply-target ref `origin` → else
     `latest_with_origin(chat_id, None)` → else the same refusal;
   - `recipient == "lab"` on this surface → refusal (same toast; defensive).
3. On success: delete-at-press exactly as today, then `_general_relay_body`
   under the topic lock (`conductor.run_exclusive`): re-check
   `_pending_or_drop`-style row freshness (`proposals.get(row.id)` fate None),
   deliver:
   - manager → `send_named_dm(bot, manager_id, f"{cfg.name}:\n{text_ru}",
     files)` (RU text; the lab registry name is the sender name);
   - doctor girl-bound → `deliver_manager_message(contact_id=origin.contact_id,
     duty=origin.duty, text_ru=..., sender_name=cfg.name, files=files,
     sender_id=presser_id)`;
   - doctor girl-less → `GroupSender.send_message(origin.doctor_group_id,
     message_thread_id=GENERAL_THREAD_ID, text=f"{cfg.name}:\n{text_ru}",
     parse_mode=None)` + per-file posts via the sender;
   then `record_relay_sent(row.id, {"recipient": ..., "sent_msg_ids": [...],
   "sent_at": now_tashkent().isoformat()})`, one `LAB_ANSWER` delivered ref per
   posted message, `record_relay_answered(origin.pid, first_msg_id)` when an
   origin was resolved, `write_confirmed_fate(...)`,
   `lab_glance_evaluated` (INFO: category, outcome="confirmed") per stashed
   file, clear `pending_files` + the dialog close
   (`state.clear()` + `leave_claude_surface`, the `_commit_lab_verdict` tail).
   ANY delivery exception → `logger.exception("lab_general_relay_failed", ...)`
   (error topic; screen already gone — the delete-at-press manual-replay
   protocol).
4. ◀ on General: existing cancel path + `lab_glance_evaluated`
   (outcome="cancelled") + `pending_files` cleared (twin test).

- [ ] Step 1 — failing tests (new file, `MockHolder`-style AsyncMock deps —
  handler tests per `mock-telegram-server`): manager-resolved DM happy path ·
  refusal toast on an empty map (no delete, row still pending) · doctor
  girl-bound path calls `deliver_manager_message` with the origin fields ·
  girl-less fabricated-origin path posts into the doctor group General ·
  `record_relay_answered` called with `origin.pid` · cancel twin clears the
  stash. Run → FAIL (missing symbols).
- [ ] Step 2 — implement (`relay_no_recipient()` bilingual `_t` pair — wording
  mirrors the `relay_no_manager` precedent, recorded in the conveyor-2
  verbatims memory and flagged not-owner-fixed in the hand-off).
- [ ] Step 3 — `pytest tests/apps/lab tests/apps/doctor tests/libs -n auto` →
  PASS; commit.

**DoD:** a lab General ✅ delivers to the resolved target with files, closes the
doctor's open question, writes fate + refs; unresolvable targets refuse politely
with the screen intact.

---

### Task 13: ONE CARD CORE — `libs/telegram/board_card.py` (row 31) `[P]`

**Files:**
- Create: `libs/telegram/board_card.py`
- Modify: `apps/lab/features/board/render.py`, `apps/doctor/features/board/render.py`
  (import the core; public names unchanged)
- Test: create `tests/libs/telegram/test_board_card.py`; existing
  `tests/apps/{lab,doctor}/features/board/test_render*.py` stay green UNCHANGED
  (identity pin)

**Line-by-line identity verification (done at Plan; the §4.13 hard gate):**
byte-identical between the two renders → extract: `_SUPERGROUP_OFFSET = 10**12`,
`jump_link` (lab :46-49 ≡ doctor :57-60), `short_name` (lab :77-84 ≡ doctor
:63-69), `TITLE_MAX = 128`, the title compose+clamp shape
(`f"{glyph} {name}"` + optional `f" ({manager})"` + `[:TITLE_MAX]`), the topic
button flip (lab `_mavzu_btn` :181-190 ≡ doctor `_topic_btn` :113-122 modulo
label/callback), the `[toggle, topic]` / topic-place `[toggle]` row assembly, and
the two program maps (same 3 custom-emoji ids; same 3 emoji). Divergent → STAYS
per surface: `force_uz`/`force_ru`; lab `status_glyph`/`base_caption`/arrival
`confirm_keyboard`/`jump_url_for` and the collected→`success` toggle style +
place-dependent toggle actions; doctor `verdict_tail`/`verdict_glyphs`/
`ensure_verdict_keyboard`/`board_caption` (HTML-escape) and `program_emoji`'s
unknown→fallback (`.get(..., <fallback>)`) vs the lab's total enum lookup. Any
piece needing a per-surface branch INSIDE the core stays per-surface
(wrong-abstraction tripwire).

**Interfaces (produces):**

```python
SUPERGROUP_OFFSET = 10**12
TITLE_MAX = 128
PROGRAM_TOPIC_ICON: dict[str, str]   # surrogate / surrogate_donor / donor
PROGRAM_EMOJI: dict[str, str]

def jump_link(group_id: int, thread_id: int) -> str: ...
def short_name(full: str) -> str: ...
def compose_topic_title(glyph: str, name: str, manager: str | None) -> str: ...
def topic_jump_button(
    label: str, *, jump_url: str | None, callback_data: str
) -> InlineKeyboardButton: ...
def card_button_rows(
    toggle: InlineKeyboardButton,
    topic: InlineKeyboardButton | None,
    *,
    place: Literal["board", "topic"],
) -> list[list[InlineKeyboardButton]]: ...
```

- [ ] Step 1 — failing unit tests for the core (ImportError-red): jump-link
  math, short-name single-token, title clamp at 128, button flip
  (url→`success`, callback→`primary`), row assembly per place, both maps'
  exact ids/emoji.
- [ ] Step 2 — implement; rewire both renders (lab `PROGRAM_TOPIC_ICON[send.program]`
  keeps working — `LabProgram` is a `StrEnum`, its members hash-equal the str
  keys; keep a lab-side alias `PROGRAM_TOPIC_ICON = board_card.PROGRAM_TOPIC_ICON`
  so `board_service.py:221` needs no edit).
- [ ] Step 3 — `/prove-pure-move` over the mechanically-moved bodies
  (`jump_link`, `short_name`, constants, maps); the parameterized helpers are
  pinned by the UNCHANGED app render tests both sides.
- [ ] Step 4 — `pytest tests/libs/telegram tests/apps/lab tests/apps/doctor -n auto`
  → PASS; commit + dry cards: new `libs.telegram.board_card` card in
  `cards-libs.md` (NOT-for: per-surface glyph/caption flavor; note the
  potential-pipeline manager cards as the rule-of-three third, NOT migrated).

**DoD:** zero pixel change (app render tests untouched and green); one geometry home.

---

### Task 14: Brain rules (rows 27/28/29) — via `dev-ai-brain`

**Files:**
- Modify: `ai/surfaces/doctor-operator/.claude/rules/1-observer.md`,
  `ai/surfaces/lab-operator/CLAUDE.md`
- Test: `tests/apps/lab/test_lab_operator_brain_drift.py`,
  `tests/apps/doctor/test_brain_contract.py`,
  `tests/apps/doctor/test_operator_brains_are_pure_english.py` (or its actual
  module — grep `operator_brains_are_pure_english` first)

**DoD names the invocation:** the executor INVOKES the `dev-ai-brain` skill BEFORE
editing either brain file (§4.16), drafts stay English-only, and the probe belt
(Task 15) is the eval guard.

English rule content to land (draft — final wording follows `dev-ai-brain`):
- Doctor `1-observer.md`, new block after "The relay duty":
  "**Material-quality complaints are a signal to the lab.** When a rights-holder
  criticizes the QUALITY of delivered material — an unreadable form, a wrong or
  incomplete panel item, a video that shows the wrong region — raise a lab-bound
  complaint relay (what is wrong + what is needed) with its confirm, ALONGSIDE
  whatever else the message yields (typically the verdict; side-by-side kinds are
  supported). **A visible panel gap is never the manager's errand.** The girl
  reaches this room only fully collected — if a slot seems missing, that is OUR
  pipeline's defect: say exactly that in one line and propose nothing to fetch;
  never ask the manager to bring an analysis."
- Lab `CLAUDE.md` (the general-questions topic section + a new files block):
  the `[file f<id>] <category>` marker (same shape as the doctor rule — a code
  captured file; an appended caption after the marker is the operator's words);
  General files are never slotted; derive the outcome first (guess-first) — both
  halves known → a straight confirm with the file attached; one half → ask only
  it; neither → ONE combined question; the confirm for an outgoing General
  message carries `[[FACTS: {"kind": "relay_out", "recipient": "manager" |
  "doctor", "text_ru": "<the Russian mirror>"}]]` + `[[TOAST: ...]]` +
  `[[CONFIRM]]` — `recipient` is `manager` (an answer to the asking manager, or
  a message for a manager) or `doctor` (an answer to a doctor's question
  delivered here); the girl-topic non-analysis fork reuses the same marker +
  ask rules.

- [ ] Step 1 — failing drift tests: extend
  `test_lab_operator_brain_drift.py` to pin the NEW lab-brain interface tokens
  byte-identically (`[file`, `"kind": "relay_out"`, `"recipient"`, `manager`,
  `doctor`); run → FAIL (tokens absent).
- [ ] Step 2 — invoke `dev-ai-brain`, land the rules, keep zero Cyrillic.
- [ ] Step 3 — `pytest tests/apps/lab tests/apps/doctor -n auto` → PASS; commit.

---

### Task 15: Probe-belt extensions + re-run (row 32 — Execute-end)

**Files:** `others/acceptance/conveyor-2/observer/` (gitignored belt — read its
`PLAYBOOK.md` first; fresh epoch-tid per run; scratch DB `observer_probe_f7` on
:5433; the harness builds `TriggerSpan(...)` and passes `delivered=`).

- [ ] Step 1 — new probes, each anchored on a real `others/harvest` / live-group
  situation (owner's standing rule): silent-reading outcome reply · known-file
  reuse · lab guess-first / no-button question · the quality-complaint +
  verdict side-by-side pair (multi-kind, doctor brain) · the lab-General
  observer (ask → relay confirm with recipient FACTS) · **the Dusbaeva
  Dilshoda live anchor** (3 turns, 17 h state-carry, verdict+complaint
  side-by-side, silent known-file delivery, screenshot-of-known-file
  recognition, amend/supersede — LAB PARITY item 14).
- [ ] Step 2 — re-point existing probes the f8c changes touch (grep the belt
  for ladder/anchor expectations).
- [ ] Step 3 — run
  `cd others/acceptance/conveyor-2/observer/probes && ENV=test uv run python run_all.py`;
  expected: all green, every report carrying the `--- timing ... ---` block;
  quote per-turn wall seconds + name the conductor's 3 s debounce in the
  hand-off. The relay silent-drop family (probes 06/15/16a) is f10's — do NOT
  iterate wording on a failure there (anti-reward-hack discipline; record the
  result verbatim).
- [ ] Step 4 — no repo commit (belt is gitignored); record results in the
  hand-off.

---

### Task 16: Knowledge-sync + registries + full verification gate

**Files:**
- Modify: `docs/system/apps/lab/general-board.md` + `docs/system/apps/lab/intake.md`
  (silent intake, one 3 s window, known-file reuse, General observer + operator
  file pass, R4 delivery targets), `docs/system/apps/doctor/observer.md` (lab
  answers arriving; the doctor General thread as a legal delivery target;
  complaint-relay rule), `docs/system/libs/flows/topic-turns.md` (General-slot
  note), `docs/system/apps/lab/logging-events.md` +
  `docs/system/apps/doctor/logging-events.md` + libs registries (new events:
  `lab_intake_outcome_posted`, `lab_known_file_reused`, `lab_glance_forked`,
  `lab_glance_evaluated`, `lab_general_file_received`,
  `observer_relay_no_recipient`, `lab_general_relay_failed`,
  `lab_general_relay_delivered`), manager skill
  `ai/surfaces/qa-assistant/potential/skills/potential-track-b/SKILL.md`
  (clarify 20).
- **Doc-skill invocations enumerated (MANDATORY):** `dev-system-spec` for every
  `docs/system/**` file above; `dev-manager-skill` for `potential-track-b`;
  `dev-ai-brain` already ran at Task 14. No `timezone.md` row is needed — Task 7
  DID add one business-clock use (`ts=now_tashkent().isoformat()` on the General
  event, `apps/lab/features/board/handlers.py:234`), but it belongs to the
  EXISTING "Tashkent business logic" row (not a new layer/zone), so no registry
  row changes. Execute divergence (amended per dev-execute §5): the mirror test
  `tests/apps/lab/features/board/test_handlers.py` now freezes the clock
  (`monkeypatch` on `now_tashkent`) to satisfy the clock-freeze drift-lock.
- [ ] Step 1 — sync each doc via its skill; registries updated.
- [ ] Step 2 — dry hygiene: restamp every touched card scope
  (`cards-lab.md`, `cards-libs.md`, `cards-libs-flows.md`) at the phase's sha.
- [ ] Step 3 — full gate: `pytest tests/` (full suite green) ·
  `uv run mypy apps/lab apps/doctor libs` on the WHOLE changed set · `/lint`
  on changed files · `grep -rP '[\p{Cyrillic}]' docs/development/plans/2026-07-19-conveyor-2-lab-parity-plan.md ai/surfaces/doctor-operator ai/surfaces/lab-operator`
  → zero hits.
- [ ] Step 4 — commit; then the Post-work stage owns the review fan-out.

---

## Spec-coverage map

| Design item | Task(s) |
|---|---|
| Row 24 silent intake (ladder dead, one outcome reply, QUEUED silent, retry/dead-letter stay) | 1, 2, 3 |
| Row 25 one quiet window (1.5 s → conductor 3.0 s) | 2 |
| Row 26 known-file reuse (hash/file-id, recognize-vs-reject split) | 4 |
| Row 27 non-analysis fork + eval pair | 5, 8, 12 (eval log at press) |
| Row 28 material-quality complaint + panel-gap invariant (brain) + multi-kind probe | 14, 15 |
| Row 29 lab-General observer (fate hook, presses, recipient resolution, relay execution, deletion) | 8, 9, 10, 11, 12 |
| Row 30 files in General (guard pass + no-slot intake look) | 6, 7 |
| Row 31 ONE CARD CORE | 13 |
| Row 32 probes (incl. Dusbaeva anchor) | 15 |
| Row 33 knowledge-sync | 16 |
| §3.1 R4 origin-routing (incl. doctor-General target) | 9, 12 |
| §4.16 brain-authoring rule | 14 (+ this plan is English-only) |

No orphan requirement; no orphan task.

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every §3 f8c row maps to tasks (table above); terminology
  matches the design (recipient/origin/marker/fork) and the code
  (`RelayOutPayload`, `FateHookSeams`, `QueueRow`).
- [x] COMPLETENESS: PASS — coverage map has no orphans; failure paths carry their own
  tests (Task 3 engine/download/unexpected; Task 12 refusal + delivery-failure page);
  the Clarify log ends with nothing open.
- [x] GRANULARITY: PASS — 16 tasks, each independently testable and
  reviewer-rejectable; no placeholder phrases (scanned for TBD/TODO/"handle errors"/
  "similar to Task N" — zero).
- [x] DEPENDENCY: PASS — topological order stated in the task graph; the single `[P]`
  (Task 13) touches disjoint files; migration is one-deploy additive (no rename/drop —
  no two-deploy split needed).
- [x] TESTABILITY: PASS — every task names its test files, run command and expected
  FAIL/PASS; pins are re-pointed in the same task as the behaviour change.
- [x] FRESH-EXECUTOR: PASS — exact paths, signatures, SQL, event names, and the
  read-first list are inline; verbatim display strings are deliberately external
  (verbatims memory) per the English-only law, with the pointer given.
- [x] SAFETY: PASS — per-task risk/rollback (revert commits; additive-only DDL with
  the never-edit-applied rule); irreversible actions: none (no deploy, no main merge).
- [x] RELOCATIONS: PASS — clarify 18: no file is moved or renamed; extractions create
  new modules and keep old public names, verified against the task list (grep duty
  vacuous).
- [x] OBSERVABILITY: PASS — new events enumerated (Task 16 list), each new/changed
  path logs start/decision/complete/fail with send_id/file_id/pid correlation; INFO
  on prod per `logging.md`.
- [x] ERROR-SURFACING: PASS — silent-in-topic paths still page (Task 3 choke point,
  Task 12 `lab_general_relay_failed` exception log, Task 7 supervised-task
  done-callback); the refusal path is user-visible (toast) + logged.
- [x] GROUND-TRUTH: PASS — External-API ledger filled (no new dep; each surface cited
  at its in-repo consumer site file:line); internal facts carry file:line
  (`QUIET_WINDOW_S` topic_turns.py:41, `_TOPIC_WHERE` observer_proposals.py:304,
  `_reply_keyboard` brain_dialog.py:350-358, `capture_and_classify` capture.py:126,
  fresh-DB pin test_migrate_fresh_db.py:77 `applied == 46`, `LabProgram` StrEnum
  apps/lab/models/enums.py:7, `deliver_message` General branch
  board_service.py:99-131, guard board branch topic_group_guard.py:121-137).
- [x] CROSS-REFS: PASS — grepped the finished doc for `Task N` / clarify-number
  pointers after final numbering; all 16 task references and clarify 3/7/10/18/20
  pointers target the intended items.
- [x] RED-FIXTURES: PASS — P1/P2/P3 run live this session (outputs quoted); all other
  claimed-RED fixtures hinge on not-yet-existing symbols (ImportError/AttributeError/
  TypeError class — exempt as trivially red).
- [x] PATH-PIN: PASS — every cited source/test path verified to exist this session
  (reads/greps), or explicitly marked "Create:" (`db/migrations/lab/009_*.sql`,
  `libs/files/bare_capture.py`, `libs/telegram/dm_files.py`,
  `libs/telegram/board_card.py`, `tests/libs/files/test_bare_capture.py`,
  `tests/libs/telegram/test_dm_files.py`, `tests/libs/telegram/test_board_card.py`,
  `tests/apps/lab/features/dialog/test_general_relay.py`).
- [x] BLAST-GREP: PASS — (a) hardcoded counts: fresh-DB migration pin 46→47 named in
  Task 1; (b) no cross-namespace FK in the new migration (single ALTER, own
  namespace); (c) DI graph: no new provider keys — `LabIntakeService` gains an
  optional ctor kwarg with a `None` default (construction sites enumerated by the
  Task 5 grep step; provider file `apps/lab/providers/intake.py` named); container
  construction sites listed this session (`main.py`, `tests/mock_server/e2e_harness.py`,
  provider tests) are unaffected by defaulted kwargs; (d) no ban-/scope-list
  addition contradicts this plan's own spec (drift-lock `_SCOPE` tuples untouched
  except the cancel-handlers lock, not applicable — no new flow files).
- [x] REUSE-CATALOG: PASS — catalog section names the shards read
  (`cards-lab.md`, `cards-libs.md`, `cards-libs-flows.md`, `cards-libs-llm.md`),
  the nearest components, the reuse/extract/not-merge verdicts, and the re-run
  probe result.
