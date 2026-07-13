# conveyor-2-capture (ф2) — implementation plan

**Goal:** every brain conversation of every surface lands in the append-only
`brain_dialogs` + `brain_dialog_turns` store, written by ONE component
(`DialogRecorder` in new `libs/llm/capture/`) whose callers are the three shared
seams (`ClaudeProcessManager.send`, MCP `server._handler`, the `brain_dialog`
frame) plus an automint floor, with the two-way `payload.dialog_id` link.

**Architecture:** new `libs/llm/capture/` package (model + repo + recorder,
mirroring `libs/files/`); APP-scope DI provider; the engine records turns and
automints one-shot dialogs; the MCP handler records tool turns via
`ToolSignals`; the dialog frame opens/closes framed dialogs; adapters supply a
`DialogMeta`. Capture NEVER blocks or breaks the answer path (enqueue-only
fire-and-forget writes, narrow-catch-and-drop failure policy).

**Tech stack:** Python 3.13, asyncpg (existing Pool + JSONB codec), Dishka,
asyncio.Queue (+ 3.13 `Queue.shutdown`), structlog. NO new dependencies.

**Spec of record:** `docs/development/plans/2026-07-13-conveyor-2-capture-design.md`
(the ф2 design — READ FIRST) implementing parent
`2026-07-09-conveyor-2-doctor-design.md` §4.20 (+ §4.23-A row ф2). LOCKED
decisions (hand-off): one writer seam · no FK on `contact_id` · no db enums ·
append-only · O1 raw+`shown` · O2 QA one dialog per question · O3
DialogHandle + automint + UNIQUE(`flow_run_id`).

## Global constraints

- D2: the trainee/manager reply path gains no measurable latency — the ONLY
  awaited DB work is `open()` (one INSERT + one SELECT, local PG ~1 ms, once
  per dialog / once per automint send). Every other write is enqueued.
- Capture failure NEVER raises into the answer path: repo calls are wrapped in
  `except (asyncpg.PostgresError, asyncpg.InterfaceError, OSError)` →
  `logger.exception("dialog_capture_write_failed")` → DROP (no retry) — the
  `LlmUsageRecorder` contract (`libs/llm/usage.py:52`).
- Turns are INSERT-only. `brain_dialogs.context` is merged at most twice
  (brain_version + close-time nothing — close touches only
  `ended_at`/`outcome`); `amend_turn_payload` (the O1 `shown` key) is the ONE
  write-once exception. Never add a per-turn context UPDATE (TOAST cliff —
  design §2 calibration, verified pganalyze 2026-07-13).
- `recorder=None` on any manager/service is a clean no-op (tests construct
  `ClaudeProcessManager(cwd="/x")` bare — they must stay green unchanged).
- All stored vocabulary values are plain text in the DB; in code they are
  `StrEnum`s (D4). NO db enums, NO FK on `contact_id`.
- Bilingual UI: N/A — capture has zero user-facing strings (assert while
  reviewing: no `_t(` needed anywhere in this phase).
- Ruff line length ≤ 88 applies to every snippet below.
- Test command for any green claim: `pytest tests/` (testing.md §1). Tight
  loops may narrow to a subdir.
- Commits: `git add <paths>` and `git commit -m ... -- <paths>` are SEPARATE
  Bash calls (require-selfverify.sh); always explicit pathspec (a parallel
  owner session may share the checkout).

## Context briefing — read before executing

1. The ф2 design (path above) — §3 change table, §4 details, §5 failure modes.
2. `libs/llm/engine/claude_process_manager.py` — `send()` (line 332) and its
   resume-retry loop; `_build_options` (261); `_read_brain` (117).
3. `libs/flows/brain_dialog.py` — `feed_input` (283), `_turn_task_body` (371),
   `_guard_uz_output` (347), `confirm_turn` (469).
4. `libs/llm/engine/claude_runner.py` — `run_once` (114),
   `leave_claude_surface` (217), `fire_and_forget_stream` (54).
5. `libs/llm/mcp/registry.py` (`ToolSignals` line 38, `ToolContext` 59) +
   `libs/llm/mcp/server.py` (`_handler` 43).
6. Precedents: `libs/llm/usage.py` (swallow-failure side writer),
   `libs/files/{model,repo}.py` (package layout),
   `db/migrations/conduit/002_llm_usage.sql` (migration conventions).
7. `.claude/rules/database.md` §15–20, `dependency-injection.md` §4/§6/§15,
   `logging.md`, `error-handling.md` §4/§7.

## Skill audit trail (dev-plan §2)

- READ `python-idioms` — line-level style for all new code (guard clauses,
  EAFP, comprehension limits, `contextlib.suppress`).
- READ `error-handling-patterns` — narrow catches, log-OR-raise, no
  fire-and-forget without supervision; the drop-not-retry policy follows its
  "you ARE the final handler" rule.
- READ `structured-logging` — event naming, contextvars attribution (existing
  `manager_id`/`contact_id` contextvars attribute capture events for free).
- READ `python-testing-strategies` — AAA, factory fixtures, AsyncMock at
  boundaries, `@pytest_asyncio.fixture`.
- READ `python-layered-architecture` — new libs package: model/repo/service
  split, Protocol placement (none needed — single concrete consumer set).
- READ `python-design-patterns` — DialogHandle is a stateful multi-method
  class (justified); recorder = APP singleton via Dishka (never `__new__`).
- READ `async-python-patterns` — per-handle queue + consumer task with strong
  ref + done-callback; `Queue.shutdown()` (3.13) for consumer termination;
  named tasks; CancelledError re-raised.
- READ `postgres-patterns` — `$1` params only; `ON CONFLICT ... DO UPDATE ...
  RETURNING` upsert (#11); partial index; JSONB codec via pool init (#8);
  narrow asyncpg exception types (#13).
- READ `python-performance` — D2 budget analysis; `dataclass(frozen=True,
  slots=True)` for DialogMeta; `__slots__` on recorder/handle/repo.
- READ `test-quality` — recorder seq/ordering/idempotence logic gets
  parametrized + property-style cases (interleaved enqueues); repo close
  idempotence pinned.
- READ `mock-telegram-server` — E2E S2 drive mechanics (Task 11).
- READ `dry` skill (cards + ladder + glossary) — naming: `party_for_surface`
  follows the `<x>_for_<y>` map shape; `record_turn`/`close_for` follow the
  design's glossary note; card `libs.llm.capture` ships with the package.
- SKIP `telegram-features` — no new Telegram API calls, keyboards, FSM states,
  or handlers; adapters only add dataclass fields/params to existing calls.
- SKIP `redis-patterns` — capture stores NOTHING in Redis by design (D7: the
  DB row keyed by FSM-persisted `flow_run_id` is the durable state).
- SKIP `fastapi-patterns` — no `api/` routes touched.
- SKIP `docker-patterns`/`docker-networking-images` — no deploy/compose change.
- `context7` — not triggered: no new library and no new surface of an existing
  SDK (the `claude_agent_sdk` interaction is untouched — we only add our own
  params around the existing `query()` call; asyncpg surface proven by live
  probe, see ledger).
- `tighten-types` / `try-except` — Execute-time audit skills, run there.

## External-API verification ledger (dev-plan §3)

| Dep | Surface used | Proof |
|---|---|---|
| asyncpg (installed 0.31.x) | `INSERT … ON CONFLICT (flow_run_id) DO UPDATE SET flow_run_id = EXCLUDED.flow_run_id RETURNING id` returns the SAME id on conflict; `SELECT max(seq)` → None on empty; `UNIQUE (dialog_id, seq)` dup → `asyncpg.UniqueViolationError` (subclass of `PostgresError`); `UPDATE … WHERE outcome IS NULL` first-wins (second returns `UPDATE 0`); `context \|\| $2::jsonb` and `payload \|\| $3::jsonb` merge with codec-encoded dicts | Live probe run 2026-07-13 against the test PG container (:5433, scratch DB `plan_probe_f2`, dropped after) — all six semantics printed expected values. JSONB codec registered per connection by `libs/providers/infra.py:20` `_init_connection`. |
| asyncio (stdlib 3.13) | `Queue.shutdown()` + `QueueShutDown` (3.13), `queue.join()`/`task_done`, strong-ref task set + `add_done_callback` | `async-python-patterns` skill (3.13 section) + stdlib; Python pinned 3.13+ in `pyproject.toml`. Not new to repo (claude_runner uses the task-set pattern). |
| hashlib / uuid (stdlib) | `sha256(...).hexdigest()[:12]`, `uuid4()` | stdlib, exercised repo-wide (`producer_dialog.py:153`). |
| Dishka | APP-scope `@provide` with `yield` teardown; manual libs registration | Existing repo patterns (`libs/providers/llm_usage.py`, `apps/potential/providers/normalizer.py:82` yield+teardown); DI rules 4/6. |
| claude_agent_sdk | NO new surface — `query()` call, options, message types unchanged | `send()` read in full; engine tests keep passing with the fake-query harness (`tests/libs/llm/engine/test_claude_process_manager.py:56`). |

No dep is new-to-repo → no additional runnable probe beyond the SQL probe
(which IS the consumer-shaped probe for the one unexercised SQL surface:
no-op-update upsert + jsonb `||` merge were not used in this repo before).

## Reuse / catalog ledger (dev-plan §3)

- Catalog checked (dry cards + `docs/system/dry-registry.md` +
  `docs/system/dry-symbols/libs.md`): nearest `libs.llm.usage` (swallow-failure
  side writer — PATTERN reused, not a home: usage rows are per-call accounting,
  not conversations), `libs.files.repo`/`libs.files.model` (package layout
  mirrored), `libs.llm.engine.normalizer_surface` (`SurfaceConfig` registry —
  different axis: config, not runtime dialogs). Why not reused: no existing
  component records conversations — build new, per the design's probe verdict.
- Design's reuse probe report (design §New components, run 2026-07-13) covers
  every concept this plan introduces; the ONE symbol added by Plan beyond that
  list is `party_for_surface` (a `<x>_for_<y>` glossary-shaped map — no probe
  re-run needed for a mapping helper named by the glossary; concept "map
  value→value" already in the glossary table).
- Relocations: NONE — no file moves/renames in this phase (relocation
  path-grep N/A).
- Cross-project DRY: capture lives in `libs/` from birth (all four consumer
  surfaces span apps.potential/apps.lab/apps.qa/libs — PLACE rule 2).

## Norms & safeguards

- Logging events (all carry `dialog_id`; existing contextvars add
  `manager_id`/`contact_id`/`flow_run_id` automatically):
  `dialog_capture_opened` (INFO: dialog_id, surface, flow_run_id, automint,
  registered), `dialog_capture_closed` (INFO: dialog_id, outcome, turns),
  `dialog_capture_write_failed` (ERROR — routes to the error topic;
  `TelegramErrorHandler` dedup absorbs a DB-down storm),
  `dialog_capture_handle_overwritten` (WARNING),
  `dialog_capture_amend_miss` (WARNING: amend_last found no turn of `kind`).
  The capture package emits NO `*_started/*_completed` pair — it is not a
  flow; verified: the started/completed drift-locks are per-feature file
  lists (`tests/apps/lab/test_logging_events.py`, obzvon/potential
  equivalents) and none enumerates `libs/llm/capture` (Plan-owed item 4 ✓).
- Typing: `TurnKind`/`DialogOutcome`/`TurnActor` are `StrEnum`s; `DialogMeta`
  frozen slots dataclass; `__slots__` on `BrainDialogsRepo`, `DialogRecorder`,
  `DialogHandle`; absence is `| None`, never sentinel strings. Registry key is
  `tuple[str, int]`. `mypy --strict`-clean signatures in every snippet.
- Error hierarchy: capture raises NOTHING new. The repo RAISES (narrow-catch-
  free); the recorder's consumer owns the swallow policy. A `ValueError` at
  manager construction (recorder without surface) is fail-loud wiring
  validation (like `claude_pools.py`).
- Ownership invariants (design §5.7): the engine closes ONLY autominted
  (register=False, engine-created) dialogs; the frame/adapters close framed
  ones; `close` is outcome-idempotent (first terminal verdict wins — probed);
  `close_for` is a no-op for an absent key (safe to over-call).
- Ordering invariant: `record_turn` assigns `seq` SYNCHRONOUSLY (in-memory
  counter) and enqueues; one FIFO queue per handle serializes insert → amend →
  close. A seq collision after a crash-race FAILS LOUD into
  `dialog_capture_write_failed` via `UniqueViolationError` (design §5.6).
- Security: `$1` params everywhere; no secrets; payloads carry business text
  (PII in log/DB fields is the deliberate logging.md §2 exception — capture IS
  the behavioural record).
- Performance: enqueue is a sync `Queue.put_nowait` (unbounded queue — never
  blocks); `open()` is the only awaited DB call on the reply path.

## Clarify log — every ambiguity resolved (nothing open)

1. **Plan-owed 1 — `payload.dialog_id` write sites (grep-enumerated):**
   producer tools `apps/potential/mcp_producer_tools.py` — 9 payload dicts:
   `_run_send_to_lab` SENT_TO_LAB (line 448) + PROGRAM_SWITCHED (489);
   `_run_link_by_passport` CONTACT_LINK_SUSPECTED (601);
   `_run_set_switch_program` PROGRAM_SWITCHED (686); `_run_reschedule_send`
   SENT_TO_LAB (804); `_run_close_send` ACTION_CANCELLED (891);
   `_run_deliver_to_topic` LAB_MESSAGE (999); `_run_mark_messages_seen`
   PARTNER_MESSAGES_SEEN (1050); `_run_record_identity_answer`
   IDENTITY_REFUTED/IDENTITY_CHECK_PENDING (1151). Lab record tools
   (`apps/lab/mcp_tools.py`) construct NO payloads — lab event payloads are
   built inside `LabIntakeService.record` (lines 205, 215) and
   `mark_collected` (267): the tools pass `dialog_id=ctx.signals.dialog_id`
   into the service, which stamps it into every event payload (Task 10).
   `apps/potential/mcp_tools.py` (report/counts) and
   `libs/llm/mcp/tools/read_file.py` are READ-ONLY tools — out of scope.
   `mcp_producer_messages.py` is a strings module, not a tool module.
2. **Plan-owed 2 — registry import lock:** `test_no_project_import.py` forbids
   ONLY `apps.*` imports (derived from disk via `tests/boundary_helpers.py`) —
   a `libs.llm.capture` import would PASS the test but violate registry.py's
   documented contract ("imports ONLY aiogram, dishka, libs.models"). Decision:
   `ToolSignals.capture` typed under `TYPE_CHECKING` (string annotation via the
   module's existing `from __future__ import annotations`), runtime default
   `None`; `dialog_id` is a plain `int | None`. No runtime capture import in
   the mcp registry module. (server.py MAY import capture at runtime — its
   contract has no such note and the drift-lock allows libs.)
3. **Plan-owed 3 — `leave_claude_surface` call sites (grep-enumerated):**
   `producer_dialog.py:156` (entry catch-all) + `:537` (cancel);
   `apps/lab/features/dialog/handlers.py:265` (confirm) + `:307` (cancel);
   `apps/qa/services/qa_tab_service.py:28,39` (QA leave — automints are
   engine-owned, close_for no-ops); `apps/potential/flows/text_input_cli.py:188`
   (normalizer flow — no framed dialog, no-op). RESOLUTION (refines design
   §4.7 — fewer edits, same behaviour): `leave_claude_surface` gains ONLY
   `capture_outcome: str = "cancelled"` and closes
   `(m.surface, tid)` for every passed manager that has a recorder — the lab
   sites already pass the dialog_key AS `tid`, so the ONLY call-site edit in
   the whole repo is lab confirm (`handlers.py:265`) passing
   `capture_outcome="confirmed"`. No `recorder`/`dialog_key` params needed:
   the recorder reaches every site through the manager (see 6).
4. **Plan-owed 4 — flow drift-lock:** verified, see Norms (no enumerator
   covers the capture package; no test edit needed for 4.11).
5. **Plan-owed 5 — E2E S2 drive:** the e2e harness mocks the manager
   (`AsyncMock(spec=NormalizerProcessManager)`, `e2e_harness.py:134`), so
   ENGINE-recorded turns cannot appear in mock_server E2E. S2 therefore splits:
   (a) full ≥4-turn proof = frame+engine integration test with a REAL
   `ClaudeProcessManager` + patched `claude_agent_sdk.query` + real recorder +
   real worker DB (Task 8, mirroring `tests/libs/flows/test_brain_dialog.py`
   which already drives `feed_input` with a real FSMContext); (b) the
   mock_server E2E (Task 11) asserts the frame-side truth: ONE `brain_dialogs`
   row, `outcome='confirmed'`, correct surface/flow_run_id — driven via
   `click_button_by_text` on the real ✅ (the producer confirm handler HAS
   `@flags.callback_answer(pre=False)`, `producer_dialog.py:342` — the
   fabricated-callback gotcha does not bite here); (c) QA automint S1 proof =
   engine test (Task 6), not E2E.
6. **Recorder transport (refines design §4.7's `BrainTurnDeps.recorder`
   field):** the recorder rides ON THE MANAGER (`manager.recorder` property) —
   `BrainTurnDeps` gains only `capture_meta: DialogMeta | None = None`. Why:
   the producer confirm handler already has 5 `FromDishka` params
   (`producer_dialog.py:344`) — a 6th violates handlers.md §2; the manager is
   already in every deps/leave site and is wired once in providers. Same
   recorder instance (APP scope) either way.
7. **`open()` reuse contract (closes a design gap):** `feed_input` runs per
   TURN, so `open(meta)` on a key already registered with the SAME
   `flow_run_id` returns the EXISTING handle (in-memory seq continues — a DB
   re-read of `max(seq)` mid-dialog would race the still-enqueued previous
   turn). A registered handle with a DIFFERENT flow_run_id is displaced:
   `dialog_capture_handle_overwritten` WARNING + the old handle is closed
   `cancelled` (mirrors `claude_stream_overwritten`).
8. **Registry key = `(surface.value, dialog_key)`** (hardens design §4.4's
   single-int key): lab dialog keys are `send_id`/`-lab_id` — a plain-int
   registry could in principle collide a small `send_id` with a manager
   telegram id across surfaces. Composite key removes the class. Seam
   mechanics were owner-delegated (O3) — this is an internal detail, recorded
   here, no design return needed.
9. **Unregistered opens:** `open(meta, *, register=False)` for self-owned
   handles — the engine automint AND the lab-intake per-file handle (which
   would otherwise collide with the topic-keyed composer dialog on
   `(lab_operator, send_id)`).
10. **Automint close on early generator exit:** run_once may `break` and
    `aclosing` throws `GeneratorExit` into `send()` — the engine's `finally`
    closes a still-open automint as `cancelled` (design 4.5 named only
    `answered`/`error`; the third path must not leak an open dialog).
11. **Tool-turn actors:** `tool_call` actor=`brain` (the model invoked it),
    `tool_result` actor=`code` (code produced it). §4.20 leaves this free.
12. **Lab dialog confirm close:** the lab composer's ✅ is PURE CODE (no
    `confirm_turn` — `handlers.py:219`), so its `confirmed` close rides the
    existing `leave_claude_surface` call (see 3), not the frame.
13. **Normalizer text flows (`text_input_cli`)** have no frame → every send
    automints its own one-shot dialog. Accepted by design (grill §5.3 makes
    fragmentation visible via `context.automint`); no adapter work.
14. **`brain_version`:** `sha256(self._system_prompt.encode())[:12]` — only
    when `_system_prompt` is not None (legacy `brain_dir=None` managers merge
    `{"model": ...}` alone). Merged once per handle (`merge_context_once`
    flag), enqueued (never awaited on the reply path).
15. **timezone.md sync:** NOT needed — `at`/`started_at`/`ended_at` are
    DB-side `now()` (UTC `timestamptz`, the existing "DB storage" row); no
    code clock is read anywhere in this phase, nothing is displayed.
16. **Migration count:** `tests/libs/test_migrate_fresh_db.py:77` asserts
    `applied == 36  # 21 call_bot + 3 potential + 7 lab + 5 conduit` → becomes
    37 / `6 conduit` (Task 1). Namespace order fine: both tables live in one
    conduit file, FK is internal (`db/migrate.py:21` order irrelevant here).
17. **`amend_last` with no matching turn** (e.g. the guard fired but the
    brain_reply turn belongs to a `recorder=None` manager): WARNING
    `dialog_capture_amend_miss`, no raise.
18. **Party v1:** `party_for_surface`: manager_analyses/treatment/qa →
    `"manager"`, lab_operator → `"lab"`, doctor_operator → `"doctor"`,
    document_reader → `"code"` (design 4.2; `lab_1`/`lab_2` split arrives when
    a frame passes an explicit party — `DialogMeta.party` already allows it).

## Task graph

| Task | What | Depends on | [P] |
|---|---|---|---|
| 1 | Migration 006 + fresh-DB count test | — | |
| 2 | `libs/llm/capture/model.py` + `repo.py` + unit tests | 1 | |
| 3 | `recorder.py` (DialogRecorder + DialogHandle) + unit tests | 2 | |
| 4 | DI provider + manual registration + resolution tests | 3 | [P with 5] |
| 5 | Engine seam + `ToolSignals` fields + engine tests (S1 automint) | 3 | [P with 4] |
| 6 | MCP `_handler` tool turns + tests | 5 | |
| 7 | Frame seam (`brain_dialog` + `claude_runner`) + frame tests | 5 | |
| 8 | S2 frame+engine integration test (real PG) | 7 | |
| 9 | Provider wiring (6 constructions) + blast fixes + wiring asserts | 4, 5 | |
| 10 | Adapters (producer, lab dialog, lab intake) + two-way link + drift-lock | 6, 7, 9 | |
| 11 | E2E: producer dialog capture row + QA zero-adapter pin | 10 | |
| 12 | Knowledge sync: system spec + dry card | 1–11 | |

12 tasks — within the ≤16 hatch (§4.23-A; the map estimated ~7–9, the split
above keeps each task independently testable/rejectable).

---

### Task 1: Migration `006_brain_dialogs.sql`

**Files:**
- Create: `db/migrations/conduit/006_brain_dialogs.sql`
- Modify: `tests/libs/test_migrate_fresh_db.py:77`

**Interfaces:** produces tables `call_bot.brain_dialogs`,
`call_bot.brain_dialog_turns` exactly per design §4.1 (Tasks 2+ SQL depends on
these column names).

- [ ] **Step 1: write the migration** — copy design §4.1 VERBATIM (it is the
  reviewed DDL, reproduced here in full):

```sql
-- §4.20: every brain conversation, append-only, retention forever.
-- No FK on contact_id BY DESIGN: the archive outlives the contact (trash must
-- not touch history). No db enums: new surface/party/outcome/kind = new text.
CREATE TABLE IF NOT EXISTS call_bot.brain_dialogs (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  surface          text NOT NULL,
  party            text NOT NULL,
  contact_id       bigint,
  initiator_id     bigint NOT NULL,          -- telegram id; 0 = code/conveyor
  flow_run_id      text NOT NULL,
  conversation_id  bigint,                   -- §4.17 registry thread; NULL until ф4+
  started_at       timestamptz NOT NULL DEFAULT now(),
  ended_at         timestamptz,
  outcome          text,
  context          jsonb NOT NULL DEFAULT '{}'
);
-- UNIQUE (deviation from §4.20's plain index, O3): find-or-create anchor — a
-- restarted bot re-attaches to the same dialog instead of duplicating it.
CREATE UNIQUE INDEX IF NOT EXISTS uq_brain_dialogs_flow_run
  ON call_bot.brain_dialogs (flow_run_id);
CREATE INDEX IF NOT EXISTS idx_brain_dialogs_contact
  ON call_bot.brain_dialogs (contact_id, started_at DESC)
  WHERE contact_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_brain_dialogs_surface
  ON call_bot.brain_dialogs (surface, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_brain_dialogs_outcome
  ON call_bot.brain_dialogs (outcome);

CREATE TABLE IF NOT EXISTS call_bot.brain_dialog_turns (
  id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  dialog_id  bigint NOT NULL
             REFERENCES call_bot.brain_dialogs(id) ON DELETE CASCADE,
  seq        int NOT NULL,
  at         timestamptz NOT NULL DEFAULT now(),
  actor      text NOT NULL,
  actor_id   bigint,
  kind       text NOT NULL,
  payload    jsonb NOT NULL DEFAULT '{}',
  UNIQUE (dialog_id, seq)
);
```

- [ ] **Step 2: bump the fresh-DB count** — edit line 77 to
  `assert applied == 37  # 21 call_bot + 3 potential + 7 lab + 6 conduit`.
- [ ] **Step 3: run** `pytest tests/libs/test_migrate_fresh_db.py -v` —
  expect PASS (37 applied). (This test IS the red/green cycle: it was pinned
  at 36 and the new file alone would red it.)
- [ ] **Step 4: commit** (`git add` then `git commit` — separate calls,
  pathspec both files):
  `feat(ф2 capture): migration 006 — brain_dialogs + brain_dialog_turns (§4.20, UNIQUE flow_run_id per O3)`

Risk/rollback: additive migration; never edit after apply (database.md §18) —
a wrong shape ships a NEW 007 fix migration.

### Task 2: capture model + repo

**Files:**
- Create: `libs/llm/capture/__init__.py`, `libs/llm/capture/model.py`,
  `libs/llm/capture/repo.py`
- Test: `tests/libs/llm/capture/__init__.py`,
  `tests/libs/llm/capture/test_model.py`,
  `tests/libs/llm/capture/test_repo.py`

**Interfaces (produced — later tasks import EXACTLY these):**
```python
from libs.llm.capture.model import (
    DialogMeta, DialogOutcome, TurnActor, TurnKind, party_for_surface,
)
from libs.llm.capture.repo import BrainDialogsRepo
# BrainDialogsRepo(pool: asyncpg.Pool)
#   async find_or_create(meta: DialogMeta) -> tuple[int, int]  # (id, max_seq)
#   async insert_turn(dialog_id: int, seq: int, *, actor: str,
#                     actor_id: int | None, kind: str,
#                     payload: dict[str, Any]) -> None
#   async merge_context(dialog_id: int, extra: dict[str, Any]) -> None
#   async close(dialog_id: int, outcome: str) -> None
#   async amend_turn_payload(dialog_id: int, seq: int,
#                            extra: dict[str, Any]) -> None
```

- [ ] **Step 1: failing test (import + vocab + party map)** —
  `test_model.py`:

```python
from libs.llm.capture.model import (
    DialogMeta,
    DialogOutcome,
    TurnActor,
    TurnKind,
    party_for_surface,
)
from libs.models.enums import Surface


def test_turn_kind_v1_values() -> None:
    assert {k.value for k in TurnKind} == {
        "message", "brain_reply", "tool_call", "tool_result", "error",
    }


def test_outcome_v1_values() -> None:
    assert {o.value for o in DialogOutcome} == {
        "confirmed", "cancelled", "error", "answered",
    }


def test_party_for_surface_covers_every_surface() -> None:
    expected = {
        Surface.MANAGER_ANALYSES: "manager",
        Surface.TREATMENT: "manager",
        Surface.QA: "manager",
        Surface.LAB_OPERATOR: "lab",
        Surface.DOCTOR_OPERATOR: "doctor",
        Surface.DOCUMENT_READER: "code",
    }
    for surface in Surface:  # a NEW enum member must fail loudly here
        assert party_for_surface(surface) == expected[surface]


def test_meta_defaults() -> None:
    meta = DialogMeta(
        surface=Surface.QA, party="manager",
        flow_run_id="f-1", initiator_id=7,
    )
    assert meta.dialog_key is None and meta.contact_id is None
    assert dict(meta.context) == {}
```

- [ ] **Step 2: run** `pytest tests/libs/llm/capture/ -v` — expect FAIL
  (`ModuleNotFoundError: libs.llm.capture` — proven red on HEAD 2026-07-13).
- [ ] **Step 3: implement `model.py`:**

```python
"""Vocabularies + per-dialog metadata for the brain-dialog capture store
(conveyor-2 ф2, parent §4.20). Stored values are plain text in the DB (D4);
in code they are StrEnums so a typo is a type error and extension = adding a
member. Reserved §4.20 kinds (button_tap / confirm_screen / edit /
silent_pass) are NOT emitted in v1 — additive text values later."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from libs.models.enums import Surface


class TurnKind(StrEnum):
    MESSAGE = "message"          # a prompt entering the model
    BRAIN_REPLY = "brain_reply"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    ERROR = "error"


class DialogOutcome(StrEnum):
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    ERROR = "error"
    ANSWERED = "answered"        # automint one-shots
    # 'abandoned' is DERIVED (outcome IS NULL AND ended_at IS NULL), never
    # written — no sweep job by design (4.2).


class TurnActor(StrEnum):
    MANAGER = "manager"
    LAB = "lab"
    DOCTOR = "doctor"
    BRAIN = "brain"
    CODE = "code"


_PARTY_FOR_SURFACE: dict[Surface, str] = {
    Surface.MANAGER_ANALYSES: "manager",
    Surface.TREATMENT: "manager",
    Surface.QA: "manager",
    Surface.LAB_OPERATOR: "lab",
    Surface.DOCTOR_OPERATOR: "doctor",
    Surface.DOCUMENT_READER: "code",
}


def party_for_surface(surface: Surface) -> str:
    """Default §4.20 party for an autominted dialog. A frame passes an
    explicit party instead (lab_1/lab_2 arrive that way later — additive)."""
    return _PARTY_FOR_SURFACE[surface]


@dataclass(frozen=True, slots=True)
class DialogMeta:
    """Everything the recorder needs to open (find-or-create) one dialog.

    `dialog_key` is the frame's per-dialog process key (None → initiator_id):
    the lab dialog is keyed by its topic (send_id / -lab_id), NOT the operator
    tid — the open-handle registry and close_for key on it (design defect 1)."""

    surface: Surface
    party: str
    flow_run_id: str
    initiator_id: int
    dialog_key: int | None = None
    contact_id: int | None = None
    context: Mapping[str, Any] = field(default_factory=dict)

    @property
    def registry_key(self) -> tuple[str, int]:
        key = self.dialog_key if self.dialog_key is not None else self.initiator_id
        return (self.surface.value, key)
```

- [ ] **Step 4: implement `repo.py`** (narrow-catch-FREE — the recorder owns
  failure policy; the JSONB codec is registered by the pool init):

```python
"""BrainDialogsRepo — asyncpg writes for call_bot.brain_dialogs (+turns).

Raises on failure (no catches here): the RECORDER wraps every call and owns
the drop-never-retry policy (LlmUsageRecorder contract). No @stamina.retry
(error-handling.md §4 — the Pool reconnects)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import structlog

if TYPE_CHECKING:
    import asyncpg

    from libs.llm.capture.model import DialogMeta

logger = structlog.get_logger(__name__)

_FIND_OR_CREATE = """
INSERT INTO call_bot.brain_dialogs
    (surface, party, contact_id, initiator_id, flow_run_id, context)
VALUES ($1, $2, $3, $4, $5, $6)
ON CONFLICT (flow_run_id) DO UPDATE SET flow_run_id = EXCLUDED.flow_run_id
RETURNING id
"""


class BrainDialogsRepo:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def find_or_create(self, meta: DialogMeta) -> tuple[int, int]:
        """(dialog_id, max_seq). The no-op DO UPDATE makes RETURNING yield the
        existing row's id on conflict (probed live 2026-07-13). max_seq is 0
        for a fresh dialog — a restarted bot continues from max(seq)."""
        dialog_id = await self._pool.fetchval(
            _FIND_OR_CREATE,
            meta.surface.value,
            meta.party,
            meta.contact_id,
            meta.initiator_id,
            meta.flow_run_id,
            dict(meta.context),
        )
        assert dialog_id is not None  # INSERT..RETURNING always yields
        max_seq = await self._pool.fetchval(
            "SELECT coalesce(max(seq), 0) FROM call_bot.brain_dialog_turns"
            " WHERE dialog_id = $1",
            dialog_id,
        )
        return int(dialog_id), int(max_seq)

    async def insert_turn(  # noqa: PLR0913
        self,
        dialog_id: int,
        seq: int,
        *,
        actor: str,
        actor_id: int | None,
        kind: str,
        payload: dict[str, Any],
    ) -> None:
        await self._pool.execute(
            "INSERT INTO call_bot.brain_dialog_turns"
            " (dialog_id, seq, actor, actor_id, kind, payload)"
            " VALUES ($1, $2, $3, $4, $5, $6)",
            dialog_id, seq, actor, actor_id, kind, payload,
        )

    async def merge_context(self, dialog_id: int, extra: dict[str, Any]) -> None:
        """At most twice per dialog (TOAST discipline — design §2)."""
        await self._pool.execute(
            "UPDATE call_bot.brain_dialogs SET context = context || $2::jsonb"
            " WHERE id = $1",
            dialog_id, extra,
        )

    async def close(self, dialog_id: int, outcome: str) -> None:
        """Idempotent: first terminal verdict wins (outcome IS NULL guard)."""
        await self._pool.execute(
            "UPDATE call_bot.brain_dialogs SET ended_at = now(), outcome = $2"
            " WHERE id = $1 AND outcome IS NULL",
            dialog_id, outcome,
        )

    async def amend_turn_payload(
        self, dialog_id: int, seq: int, extra: dict[str, Any]
    ) -> None:
        """The ONE write-once exception (O1 `shown`) — small human-text row."""
        await self._pool.execute(
            "UPDATE call_bot.brain_dialog_turns"
            " SET payload = payload || $3::jsonb"
            " WHERE dialog_id = $1 AND seq = $2",
            dialog_id, seq, extra,
        )
```

`__init__.py` re-exports: `DialogMeta, DialogOutcome, TurnActor, TurnKind,
party_for_surface, BrainDialogsRepo` (+ Task 3 adds `DialogRecorder,
DialogHandle`).

- [ ] **Step 5: repo tests** (`test_repo.py`, real worker DB — the per-worker
  template auto-applies migration 006; conftest pattern:
  `tests/conftest.py::worker_db_url`). Cases, each with exact asserts:
  - `test_find_or_create_idempotent`: two calls, same meta → same id; second
    returns max_seq 0.
  - `test_find_or_create_continues_seq`: insert turns seq 1..3, re-open →
    max_seq == 3.
  - `test_insert_turn_seq_unique`: duplicate (dialog_id, seq) →
    `pytest.raises(asyncpg.UniqueViolationError)`.
  - `test_close_first_outcome_wins`: close "confirmed" then "cancelled" →
    outcome stays "confirmed", ended_at not None.
  - `test_merge_context_and_amend`: merge {"brain_version": "abc"} then read
    context contains it AND the open-time keys; amend seq 1 with
    {"shown": "salom"} → payload has BOTH original and shown keys.
- [ ] **Step 6: run** `pytest tests/libs/llm/capture/ -v` — expect PASS.
- [ ] **Step 7: commit** `feat(ф2 capture): capture vocabularies + BrainDialogsRepo (§4.2/§4.3)`

### Task 3: DialogRecorder + DialogHandle

**Files:**
- Create: `libs/llm/capture/recorder.py`
- Modify: `libs/llm/capture/__init__.py`
- Test: `tests/libs/llm/capture/test_recorder.py`

**Interfaces (produced):**
```python
class DialogHandle:
    dialog_id: int  # property
    meta: DialogMeta  # property
    def record_turn(self, actor: TurnActor, kind: TurnKind,
                    payload: dict[str, Any], *,
                    actor_id: int | None = None) -> int  # the assigned seq
    def amend_last(self, kind: TurnKind, extra: dict[str, Any]) -> None
    def merge_context_once(self, extra: dict[str, Any]) -> None
    def close(self, outcome: DialogOutcome) -> None
    @property def is_closed(self) -> bool

class DialogRecorder:
    def __init__(self, repo: BrainDialogsRepo) -> None
    async def open(self, meta: DialogMeta, *,
                   register: bool = True) -> DialogHandle
    def close_for(self, surface: Surface, dialog_key: int,
                  outcome: DialogOutcome) -> None
    async def drain(self) -> None
```

- [ ] **Step 1: failing tests** (`test_recorder.py`) — real worker-DB pool
  fixture (same as test_repo). Key test in full:

```python
async def test_sync_seq_under_interleaved_enqueues(pool) -> None:
    recorder = DialogRecorder(BrainDialogsRepo(pool))
    meta = DialogMeta(
        surface=Surface.QA, party="manager",
        flow_run_id=f"f-{uuid4()}", initiator_id=1,
    )
    handle = await recorder.open(meta)
    seqs = [
        handle.record_turn(TurnActor.MANAGER, TurnKind.MESSAGE, {"prompt": "a"}),
        handle.record_turn(TurnActor.BRAIN, TurnKind.BRAIN_REPLY, {"text": "b"}),
        handle.record_turn(TurnActor.MANAGER, TurnKind.MESSAGE, {"prompt": "c"}),
    ]
    assert seqs == [1, 2, 3]  # assigned synchronously, no await between
    handle.close(DialogOutcome.CANCELLED)
    await recorder.drain()
    rows = await pool.fetch(
        "SELECT seq, kind FROM call_bot.brain_dialog_turns"
        " WHERE dialog_id = $1 ORDER BY seq",
        handle.dialog_id,
    )
    assert [(r["seq"], r["kind"]) for r in rows] == [
        (1, "message"), (2, "brain_reply"), (3, "message"),
    ]
```

  Additional cases (write in full at Execute, asserts specified):
  - `test_open_reuses_registered_handle_same_flow`: two `open()` with same
    meta → SAME object (`is`), no seq reset.
  - `test_open_displaces_stale_handle`: same key, different flow_run_id →
    new handle; old one closed `cancelled` in DB after drain;
    `dialog_capture_handle_overwritten` in `structlog.testing.capture_logs()`.
  - `test_close_for_absent_key_is_noop`: `close_for(Surface.QA, 999,
    DialogOutcome.CANCELLED)` — no raise, no log noise above INFO.
  - `test_write_failure_swallowed`: recorder over a repo whose pool is a
    `MagicMock` with `execute=AsyncMock(side_effect=
    asyncpg.PostgresError("boom"))` and `fetchval=AsyncMock(side_effect=[7, 0])`
    → record_turn + close + drain complete without raising;
    `dialog_capture_write_failed` captured at error level.
  - `test_handle_reattach_continues_seq_after_restart`: open → 2 turns →
    drain → NEW recorder instance (simulated restart) → open same
    flow_run_id → `record_turn` returns 3.
  - `test_amend_miss_warns`: `amend_last(TurnKind.BRAIN_REPLY, ...)` before
    any brain_reply → `dialog_capture_amend_miss` warning, nothing enqueued.
- [ ] **Step 2: run** — expect FAIL (`ImportError: DialogRecorder`).
- [ ] **Step 3: implement `recorder.py`:**

```python
"""DialogRecorder + DialogHandle — the ONE writer of brain_dialogs (ф2 §4.4).

Write path (D2): seq is assigned SYNCHRONOUSLY in memory; every DB write is
enqueued onto the handle's FIFO queue and performed by one consumer task per
handle (strong ref on the recorder, done-callback logs). Every repo call is
wrapped narrow and DROPPED on failure — capture never retries and never
touches the answer path. Restart (D7): the handle is memory-only; the next
open() re-attaches by flow_run_id (UNIQUE) and continues from max(seq)."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import asyncpg
import structlog

from libs.llm.capture.model import DialogMeta, DialogOutcome, TurnActor, TurnKind

if TYPE_CHECKING:
    from libs.llm.capture.repo import BrainDialogsRepo
    from libs.models.enums import Surface

logger = structlog.get_logger(__name__)

_SWALLOWED = (asyncpg.PostgresError, asyncpg.InterfaceError, OSError)

# Queue ops: ("turn", seq, actor, actor_id, kind, payload) |
# ("amend", seq, extra) | ("merge", extra) | ("close", outcome)
type _Op = tuple[Any, ...]


class DialogHandle:
    __slots__ = (
        "_closed",
        "_dialog_id",
        "_last_seq_by_kind",
        "_merged",
        "_meta",
        "_queue",
        "_seq",
    )

    def __init__(self, dialog_id: int, max_seq: int, meta: DialogMeta) -> None:
        self._dialog_id = dialog_id
        self._seq = max_seq
        self._meta = meta
        self._queue: asyncio.Queue[_Op] = asyncio.Queue()
        self._last_seq_by_kind: dict[TurnKind, int] = {}
        self._merged = False
        self._closed = False

    @property
    def dialog_id(self) -> int:
        return self._dialog_id

    @property
    def meta(self) -> DialogMeta:
        return self._meta

    @property
    def is_closed(self) -> bool:
        return self._closed

    def record_turn(
        self,
        actor: TurnActor,
        kind: TurnKind,
        payload: dict[str, Any],
        *,
        actor_id: int | None = None,
    ) -> int:
        self._seq += 1
        self._last_seq_by_kind[kind] = self._seq
        self._queue.put_nowait(
            ("turn", self._seq, actor.value, actor_id, kind.value, payload)
        )
        return self._seq

    def amend_last(self, kind: TurnKind, extra: dict[str, Any]) -> None:
        seq = self._last_seq_by_kind.get(kind)
        if seq is None:
            logger.warning(
                "dialog_capture_amend_miss",
                dialog_id=self._dialog_id,
                kind=kind.value,
            )
            return
        self._queue.put_nowait(("amend", seq, extra))

    def merge_context_once(self, extra: dict[str, Any]) -> None:
        if self._merged:
            return
        self._merged = True
        self._queue.put_nowait(("merge", extra))

    def close(self, outcome: DialogOutcome) -> None:
        if self._closed:
            return
        self._closed = True
        self._queue.put_nowait(("close", outcome.value))
        self._queue.shutdown()  # consumer drains the queue, then exits
        logger.info(
            "dialog_capture_closed",
            dialog_id=self._dialog_id,
            outcome=outcome.value,
            turns=self._seq,
        )


class DialogRecorder:
    __slots__ = ("_consumers", "_open_by_key", "_repo")

    def __init__(self, repo: BrainDialogsRepo) -> None:
        self._repo = repo
        self._open_by_key: dict[tuple[str, int], DialogHandle] = {}
        self._consumers: set[asyncio.Task[None]] = set()

    async def open(
        self, meta: DialogMeta, *, register: bool = True
    ) -> DialogHandle:
        if register:
            existing = self._open_by_key.get(meta.registry_key)
            if existing is not None:
                if existing.meta.flow_run_id == meta.flow_run_id:
                    return existing  # same dialog, next turn — reuse
                logger.warning(
                    "dialog_capture_handle_overwritten",
                    key=meta.registry_key,
                    old_flow_run_id=existing.meta.flow_run_id,
                )
                existing.close(DialogOutcome.CANCELLED)
        dialog_id, max_seq = await self._repo.find_or_create(meta)
        handle = DialogHandle(dialog_id, max_seq, meta)
        if register:
            self._open_by_key[meta.registry_key] = handle
        task = asyncio.create_task(
            self._consume(handle), name=f"dialog-capture-{dialog_id}"
        )
        self._consumers.add(task)
        task.add_done_callback(self._on_consumer_done)
        logger.info(
            "dialog_capture_opened",
            dialog_id=dialog_id,
            surface=meta.surface.value,
            flow_run_id=meta.flow_run_id,
            automint=bool(meta.context.get("automint")),
            registered=register,
        )
        return handle

    def close_for(
        self, surface: Surface, dialog_key: int, outcome: DialogOutcome
    ) -> None:
        """Pop + close a registered handle; no-op when absent (over-callable,
        mirrors leave_claude_surface semantics)."""
        handle = self._open_by_key.pop((surface.value, dialog_key), None)
        if handle is not None:
            handle.close(outcome)

    async def drain(self) -> None:
        """Await every pending write, then stop the consumers. Called by the
        provider teardown so in-flight turns land before the pool closes."""
        queues = [h._queue for h in self._open_by_key.values()]  # noqa: SLF001
        await asyncio.gather(*(q.join() for q in queues))
        for task in list(self._consumers):
            if not task.done():
                task.cancel()
        await asyncio.gather(*self._consumers, return_exceptions=True)

    async def _consume(self, handle: DialogHandle) -> None:
        while True:
            try:
                op = await handle._queue.get()  # noqa: SLF001
            except asyncio.QueueShutDown:
                return
            try:
                await self._apply(handle.dialog_id, op)
            except _SWALLOWED:
                logger.exception(
                    "dialog_capture_write_failed",
                    dialog_id=handle.dialog_id,
                    op=op[0],
                )
            finally:
                handle._queue.task_done()  # noqa: SLF001

    async def _apply(self, dialog_id: int, op: _Op) -> None:
        match op:
            case ("turn", seq, actor, actor_id, kind, payload):
                await self._repo.insert_turn(
                    dialog_id, seq,
                    actor=actor, actor_id=actor_id, kind=kind, payload=payload,
                )
            case ("amend", seq, extra):
                await self._repo.amend_turn_payload(dialog_id, seq, extra)
            case ("merge", extra):
                await self._repo.merge_context(dialog_id, extra)
            case ("close", outcome):
                await self._repo.close(dialog_id, outcome)

    def _on_consumer_done(self, task: asyncio.Task[None]) -> None:
        self._consumers.discard(task)
        if not task.cancelled() and task.exception() is not None:
            logger.error(
                "dialog_capture_consumer_crashed",
                task=task.get_name(),
                exc_info=task.exception(),
            )
```

  Note: drain() awaits `q.join()` — the consumer calls `task_done()` for every
  op INCLUDING those consumed after `shutdown()` (Queue.shutdown lets already-
  queued items drain; `get()` raises `QueueShutDown` only once empty — 3.13
  stdlib, see `async-python-patterns` §Queue.shutdown). A closed handle's
  consumer exits on its own; drain's cancel sweep only stops idle consumers of
  never-closed (abandoned) dialogs.
- [ ] **Step 4: run** `pytest tests/libs/llm/capture/ -v` — expect PASS.
- [ ] **Step 5: commit** `feat(ф2 capture): DialogRecorder + DialogHandle — sync seq, FIFO fire-and-forget writes, drop-on-failure (§4.4)`

### Task 4: DI provider

**Files:**
- Create: `libs/providers/dialog_capture.py`
- Modify: `libs/providers/__init__.py` (manual list — DI rule 6)
- Modify: `tests/libs/providers/test_conduit_providers.py` (`_container` gains
  `DialogCaptureProvider()` — VisionProvider grows a DialogRecorder dep in
  Task 9; adding it here keeps Task 9's diff green)
- Test: `tests/libs/providers/test_dialog_capture_provider.py`

**Interfaces:** `DialogCaptureProvider` provides APP-scope `DialogRecorder`
(via `yield`; teardown `await recorder.drain()`).

- [ ] **Step 1: failing test:**

```python
import asyncpg
import pytest
from dishka import make_async_container
from unittest.mock import MagicMock

from libs.llm.capture.recorder import DialogRecorder
from libs.providers import get_libs_providers
from libs.providers.dialog_capture import DialogCaptureProvider

pytestmark = pytest.mark.asyncio


async def test_recorder_resolves_at_app_scope() -> None:
    pool = MagicMock()  # never touched during resolution
    container = make_async_container(
        DialogCaptureProvider(), context={asyncpg.Pool: pool}
    )
    r1 = await container.get(DialogRecorder)
    r2 = await container.get(DialogRecorder)
    assert isinstance(r1, DialogRecorder) and r1 is r2
    await container.close()


def test_registered_in_libs_providers() -> None:
    names = {type(p).__name__ for p in get_libs_providers()}
    assert "DialogCaptureProvider" in names
```

- [ ] **Step 2: run** — expect FAIL (ModuleNotFoundError).
- [ ] **Step 3: implement:**

```python
"""DI for the brain-dialog capture recorder (conveyor-2 ф2 §4.10)."""

from __future__ import annotations

from collections.abc import AsyncIterator

import asyncpg
from dishka import Provider, Scope, provide

from libs.llm.capture.recorder import DialogRecorder
from libs.llm.capture.repo import BrainDialogsRepo


class DialogCaptureProvider(Provider):
    scope = Scope.APP

    @provide
    async def recorder(self, pool: asyncpg.Pool) -> AsyncIterator[DialogRecorder]:
        recorder = DialogRecorder(BrainDialogsRepo(pool))
        yield recorder
        # Land the last enqueued turns of in-flight dialogs before the pool
        # closes (Dishka tears down in reverse dependency order).
        await recorder.drain()
```

  In `libs/providers/__init__.py` add the import and append
  `DialogCaptureProvider(),` to the returned list (comment: manual per DI §6).
- [ ] **Step 4:** add `DialogCaptureProvider()` to
  `tests/libs/providers/test_conduit_providers.py::_container` (line 56 block).
- [ ] **Step 5: run** `pytest tests/libs/providers/ -v` — expect PASS.
- [ ] **Step 6: commit** `feat(ф2 capture): DialogCaptureProvider — APP-scope recorder, drain on teardown (DI §4/§6)`

### Task 5: engine seam — `ClaudeProcessManager` + `ToolSignals`

**Files:**
- Modify: `libs/llm/engine/claude_process_manager.py`
- Modify: `libs/llm/mcp/registry.py` (ToolSignals only)
- Test: `tests/libs/llm/engine/test_claude_process_manager.py` (extend, same
  fake-query harness)

**Interfaces (produced):**
- ctor kwargs `recorder: DialogRecorder | None = None`,
  `surface: Surface | None = None`; `recorder without surface → ValueError`.
- read-only properties `recorder` and `surface` (Tasks 7/9/10 read them).
- `send(..., capture: DialogHandle | None = None)`.
- `ToolSignals.dialog_id: int | None = None` and
  `ToolSignals.capture: DialogHandle | None = None` (TYPE_CHECKING-typed).

- [ ] **Step 1: failing tests** (extend the existing module; proven red on
  HEAD: `capture`/`recorder`/`surface`/`dialog_id` all absent, probe
  2026-07-13). Core tests in full:

```python
def _capture_recorder(pool) -> DialogRecorder:
    return DialogRecorder(BrainDialogsRepo(pool))


async def test_recorder_without_surface_raises() -> None:
    with pytest.raises(ValueError, match="surface"):
        ClaudeProcessManager(cwd="/x", recorder=object())  # type: ignore[arg-type]


async def test_framed_send_records_message_and_reply(pool) -> None:
    recorder = _capture_recorder(pool)
    meta = DialogMeta(
        surface=Surface.MANAGER_ANALYSES, party="manager",
        flow_run_id=f"f-{uuid4()}", initiator_id=5, dialog_key=5,
    )
    handle = await recorder.open(meta)
    fake, _cap = _fake_query([_result(result="ответ")])
    mgr = ClaudeProcessManager(
        cwd="/x", recorder=recorder, surface=Surface.MANAGER_ANALYSES
    )
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        events = await _collect(mgr, tid=5, q="вопрос", capture=handle)
    assert events[-1].kind == "end"
    assert not handle.is_closed  # framed: the engine NEVER closes it
    handle.close(DialogOutcome.CANCELLED)
    await recorder.drain()
    rows = await pool.fetch(
        "SELECT kind, actor, payload FROM call_bot.brain_dialog_turns"
        " WHERE dialog_id = $1 ORDER BY seq",
        handle.dialog_id,
    )
    assert [r["kind"] for r in rows] == ["message", "brain_reply"]
    assert rows[0]["payload"]["prompt"] == "вопрос"
    assert rows[0]["actor"] == "manager"
    assert rows[1]["payload"]["text"] == "ответ"


async def test_automint_one_shot_answered(pool) -> None:
    recorder = _capture_recorder(pool)
    fake, _cap = _fake_query([_result(result="ok")])
    mgr = ClaudeProcessManager(cwd="/x", recorder=recorder, surface=Surface.QA)
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr, tid=9, q="how many?")  # NO capture kwarg — S1/O2
    await recorder.drain()
    row = await pool.fetchrow(
        "SELECT * FROM call_bot.brain_dialogs WHERE surface = 'qa'"
        " AND initiator_id = 9 ORDER BY id DESC LIMIT 1"
    )
    assert row["outcome"] == "answered"
    assert row["party"] == "manager"
    assert row["context"]["automint"] is True
    assert row["context"]["model"] == "sonnet"
```

  Additional cases (asserts specified; write in full at Execute):
  - `test_automint_error_closes_error`: fake stream `[_result(is_error=True,
    result="boom")]` → outcome "error"; turns = ["message", "error"].
  - `test_automint_closed_cancelled_on_early_exit`: consumer breaks after the
    first `retry` event then closes the generator (aclosing) → outcome
    "cancelled".
  - `test_no_recorder_is_noop`: bare `ClaudeProcessManager(cwd="/x")` +
    send → zero brain_dialogs rows for that flow; no error.
  - `test_signals_injection`: send with `tool_context=ToolContext(...)` and a
    framed handle → after send, `tool_context.signals.dialog_id ==
    handle.dialog_id` and `tool_context.signals.capture is handle`.
  - `test_brain_version_merged_once`: manager built with a real brain dir
    (tmp_path CLAUDE.md, as `test_brain_assembly.py` does) → after drain,
    `context["brain_version"]` == first 12 hex of sha256(system prompt); a
    second send on the same framed handle does not change it.
  - `test_resumed_retry_records_one_message_turn`: store with a stale pointer
    → resumed attempt fails, fresh retry succeeds → exactly ONE message turn
    (payload `resumed=True`), one brain_reply; NO error turn (silent retry).
- [ ] **Step 2: run** — expect FAIL (TypeError: unexpected keyword `capture`
  / `recorder`).
- [ ] **Step 3: implement.** In `registry.py`, extend `ToolSignals` (keep the
  existing fields and comments):

```python
if TYPE_CHECKING:
    ...
    from libs.llm.capture.recorder import DialogHandle

@dataclass(slots=True)
class ToolSignals:
    ...existing fields...
    # ф2 capture: the id of the brain dialog this turn belongs to — event
    # writers embed it as an additive payload key (two-way link, D6). Plain
    # int so this module needs no runtime capture import (import contract).
    dialog_id: int | None = None
    # The live capture handle for the MCP _handler's tool_call/tool_result
    # turns. TYPE_CHECKING-typed: no runtime libs.llm.capture import here.
    capture: DialogHandle | None = None
```

  In `claude_process_manager.py`:
  - imports: `import hashlib` + `from uuid import uuid4` +
    `from libs.llm.capture.model import (DialogMeta, DialogOutcome, TurnActor,
    TurnKind, party_for_surface)` and under TYPE_CHECKING
    `from libs.llm.capture.recorder import DialogHandle, DialogRecorder` +
    `from libs.models.enums import Surface`. (`DialogRecorder` is only a type;
    `model` imports are runtime — libs→libs, no cycle: capture imports only
    libs.models/asyncpg/structlog.)
  - `__slots__` += `"_recorder", "_surface"`; ctor kwargs
    `recorder: DialogRecorder | None = None, surface: Surface | None = None`;
    validation right at the top of `__init__`:

```python
        if recorder is not None and surface is None:
            raise ValueError(
                "ClaudeProcessManager: recorder requires surface — capture"
                " cannot attribute dialogs without knowing which brain runs"
            )
```

    plus `logger.debug("claude_capture_off", cwd=cwd)` when recorder is None.
  - properties:

```python
    @property
    def recorder(self) -> DialogRecorder | None:
        return self._recorder

    @property
    def surface(self) -> Surface | None:
        return self._surface
```

  - `send(..., capture: DialogHandle | None = None)`. Inside, right after
    `self._active.add(telegram_id)` (BEFORE the pool slot — enqueue-only work
    except the automint open):

```python
        handle = capture
        automint = False
        if handle is None and self._recorder is not None:
            assert self._surface is not None  # ctor invariant
            handle = await self._recorder.open(
                DialogMeta(
                    surface=self._surface,
                    party=party_for_surface(self._surface),
                    flow_run_id=str(uuid4()),
                    initiator_id=telegram_id,
                    context={"automint": True},
                ),
                register=False,  # engine-owned one-shot (clarify 9)
            )
            automint = True
        if handle is not None:
            handle.merge_context_once(self._merged_context())
            actor = (
                TurnActor.CODE
                if telegram_id == 0
                else TurnActor(handle.meta.party)
            )
            if tool_context is not None:
                tool_context.signals.dialog_id = handle.dialog_id
                tool_context.signals.capture = handle
```

    with the message turn recorded once, just before the `while True` loop
    (so the silent fresh retry never duplicates it):

```python
                if handle is not None:
                    handle.record_turn(
                        actor,
                        TurnKind.MESSAGE,
                        {"prompt": question, "resumed": resume_sid is not None},
                        actor_id=telegram_id or None,
                    )
```

    and a small private helper:

```python
    def _merged_context(self) -> dict[str, str]:
        ctx = {"model": self._model}
        if self._system_prompt is not None:
            digest = hashlib.sha256(self._system_prompt.encode()).hexdigest()
            ctx["brain_version"] = digest[:12]
        return ctx
```

  - Terminal-event recording (enqueue-only, immediately BEFORE each yield):
    - timeout branch (`yield StreamEvent(kind="error", text="timeout")`):
      `error` turn payload `{"error": "timeout"}` actor CODE; if automint →
      `handle.close(DialogOutcome.ERROR)`.
    - fresh-attempt ResultMessage error and fresh `ClaudeSDKError` branches:
      `error` turn `{"error": err}` actor CODE; automint → close ERROR.
      (Resumed-attempt failures set `retry_fresh_error` and do NOT yield —
      record NOTHING there.)
    - success ResultMessage: `brain_reply` turn `{"text": final}` actor
      BRAIN; automint → close ANSWERED.
    - stdout-closed partial end: `brain_reply` `{"text": answer}` actor
      BRAIN; automint → close ANSWERED.
  - `finally` block (after `self._active.discard`): automint + not
    `handle.is_closed` → `handle.close(DialogOutcome.CANCELLED)` (clarify 10 —
    covers GeneratorExit/cancel). Framed handles are NEVER closed here.
- [ ] **Step 4: run**
  `pytest tests/libs/llm/engine/test_claude_process_manager.py -v` — PASS,
  then `pytest tests/libs/llm/ -v` — PASS (no regression in the other engine
  suites: bare managers are no-op).
- [ ] **Step 5: commit** `feat(ф2 capture): engine seam — send(capture=…), automint floor, signal injection, brain_version merge (§4.5)`

### Task 6: MCP tool seam

**Files:**
- Modify: `libs/llm/mcp/server.py`
- Test: `tests/libs/llm/mcp/test_server_capture.py` (new; the existing server
  tests stay untouched)

**Interfaces:** none new — behaviour: when `_ctx.signals.capture` is set, the
handler records `tool_call` before `run` and `tool_result` after.

- [ ] **Step 1: failing test** (pattern: register a fake tool via
  `register_tool` + `clear_registry` teardown, like existing mcp tests; a
  REAL recorder over the worker DB):

```python
async def test_handler_records_tool_call_and_result(pool) -> None:
    recorder = DialogRecorder(BrainDialogsRepo(pool))
    meta = DialogMeta(
        surface=Surface.LAB_OPERATOR, party="lab",
        flow_run_id=f"f-{uuid4()}", initiator_id=3, dialog_key=77,
    )
    handle = await recorder.open(meta)
    ctx = ToolContext(
        telegram_id=3, bot=MagicMock(), container=MagicMock(),
        surface=Surface.LAB_OPERATOR,
    )
    ctx.signals.capture = handle
    ctx.signals.dialog_id = handle.dialog_id
    register_tool(AssistantTool(
        name="echo_probe", description="x", input_schema={},
        roles=frozenset(),
        run=AsyncMock(return_value={"content": [{"type": "text", "text": "ok"}]}),
        surfaces=frozenset({Surface.LAB_OPERATOR}),
    ))
    # The handler-capture idiom of tests/libs/llm/mcp/test_server.py:68–90 —
    # monkeypatch create_sdk_mcp_server to grab the wrapped @tool handlers.
    from libs.llm.mcp import server as srv

    captured: dict[str, Any] = {}
    monkeypatch.setattr(
        srv,
        "create_sdk_mcp_server",
        lambda name, tools: captured.setdefault("tools", tools) or MagicMock(),
    )
    server, _names = build_assistant_server(ctx)
    assert server is not None
    handler = captured["tools"][0].handler
    await handler({"a": 1})
    handle.close(DialogOutcome.ANSWERED)
    await recorder.drain()
    rows = await pool.fetch(
        "SELECT kind, payload FROM call_bot.brain_dialog_turns"
        " WHERE dialog_id = $1 ORDER BY seq", handle.dialog_id,
    )
    assert [r["kind"] for r in rows] == ["tool_call", "tool_result"]
    assert rows[0]["payload"] == {"tool": "echo_probe", "args": {"a": 1}}
    assert rows[1]["payload"]["is_error"] is False
    assert rows[1]["payload"]["text"] == "ok"
```

  (Test signature takes `monkeypatch: pytest.MonkeyPatch` + the pool fixture.)
  Additional cases: `test_result_over_cap_stored_by_reference` (fake tool
  returns 9000 chars → payload has `text_head` (500 chars),
  `by_reference is True`, `size == 9000`, NO full `text`);
  `test_no_capture_records_nothing` (signals.capture None → zero turns);
  `test_tool_crash_still_records_result` (run raises → `tool_result` turn
  with `is_error True` — the crash text payload).
- [ ] **Step 2: run** — expect FAIL (no turns recorded).
- [ ] **Step 3: implement** — in `server.py::_handler`, wrap the existing
  double-lock + run body:

```python
from libs.llm.capture.model import TurnActor, TurnKind

_RESULT_INLINE_CAP = 8_000  # chars; bigger results go by reference (D5)


def _result_payload(name: str, result: dict[str, Any]) -> dict[str, Any]:
    text = "".join(
        b.get("text", "") for b in result.get("content", [])
        if isinstance(b, dict) and b.get("type") == "text"
    )
    payload: dict[str, Any] = {
        "tool": name,
        "is_error": bool(result.get("is_error")),
        "size": len(text),
    }
    if len(text) <= _RESULT_INLINE_CAP:
        payload["text"] = text
    else:
        payload["text_head"] = text[:500]
        payload["by_reference"] = True  # re-derivable by re-running the read
    return payload
```

  Inside `_handler`, after the visibility double-lock and before calling
  `_at.run`:

```python
            cap = _ctx.signals.capture
            if cap is not None:
                cap.record_turn(
                    TurnActor.BRAIN,
                    TurnKind.TOOL_CALL,
                    {"tool": _at.name, "args": args},
                )
```

  and both exits (the success return AND the crash-except return) record:

```python
                if cap is not None:
                    cap.record_turn(
                        TurnActor.CODE,
                        TurnKind.TOOL_RESULT,
                        _result_payload(_at.name, result_dict),
                    )
```

  (bind the success result to a local before returning; in the except branch
  the canned crash result dict is what gets recorded). Enqueue-only — a
  recording call can never raise into the tool path (record_turn is sync and
  exception-free by construction).
- [ ] **Step 4: run** `pytest tests/libs/llm/mcp/ -v` — PASS (incl. the
  import drift-lock: server.py's runtime capture import is libs, allowed).
- [ ] **Step 5: commit** `feat(ф2 capture): MCP seam — tool_call/tool_result turns, 8k inline cap + by-reference (§4.6)`

### Task 7: frame seam — `brain_dialog` + `claude_runner`

**Files:**
- Modify: `libs/flows/brain_dialog.py`, `libs/llm/engine/claude_runner.py`
- Test: `tests/libs/flows/test_brain_dialog.py` (extend — reuse its deps/FSM
  harness), `tests/libs/llm/engine/test_claude_runner.py` (extend)

**Interfaces (produced):**
- `BrainTurnDeps` gains `capture_meta: DialogMeta | None = None` (LAST field,
  default None — every existing constructor call stays valid).
- `feed_input`/`confirm_turn` open/reuse the handle via
  `deps.manager.recorder` and pass it down; `confirm_turn` closes `confirmed`
  on outcome_ok success.
- `run_once(..., capture: DialogHandle | None = None)` pass-through.
- `leave_claude_surface(..., capture_outcome: str = "cancelled")` closes
  `(m.surface, tid)` per manager with a recorder (clarify 3/6).

- [ ] **Step 1: failing tests.** In `test_brain_dialog.py` (its harness
  builds `BrainTurnDeps` around a mock manager — give the mock a real
  recorder: `manager.recorder = recorder`, `manager.surface =
  Surface.MANAGER_ANALYSES`, and a fake `send` async-generator yielding
  `StreamEvent(kind="end", text=...)`):
  - `test_feed_input_opens_dialog_row`: deps with `capture_meta` → after
    `feed_input` + `drain_pending_streams()` + `recorder.drain()`, ONE
    `brain_dialogs` row with the meta's flow_run_id, outcome NULL.
  - `test_uz_guard_amends_shown`: fake send returns a body with a Cyrillic
    char + `output_language="uz"` → the brain_reply turn payload carries
    `shown` (latinized) differing from raw `text`; a clean-Latin reply
    records NO `shown` key (marker stripping alone must not trigger it — the
    fake reply includes a `[[TOAST: …]]` line to pin that).
  - `test_confirm_turn_closes_confirmed`: `confirm_turn` with
    `outcome_ok=AsyncMock(return_value=True)` → row outcome `confirmed`;
    registry emptied (a second `close_for` no-ops).
  - `test_fatal_banner_closes_error`: fake send yields
    `StreamEvent(kind="error", text="credit limit reached …")` (classified
    `credit_limit` — see `libs/templates/claude_banners.py::classify_error`)
    → row outcome `error`; a TRANSIENT error (`text="timeout"`) leaves
    outcome NULL (dialog stays open).
  In `test_claude_runner.py`:
  - `test_leave_closes_capture_with_outcome`: manager mock with real
    recorder+surface and an open registered handle keyed `(surface, tid)` →
    `leave_claude_surface(tid, (manager,), capture_outcome="confirmed")` →
    outcome `confirmed`; default call → `cancelled`; a manager with
    `recorder=None` → untouched.
- [ ] **Step 2: run** — expect FAIL (`BrainTurnDeps` has no `capture_meta` —
  proven red on HEAD; `leave_claude_surface` has no `capture_outcome` —
  proven red).
- [ ] **Step 3: implement.** `brain_dialog.py`:
  - imports: `from libs.llm.capture.model import DialogMeta, DialogOutcome,
    TurnKind` (+ TYPE_CHECKING `DialogHandle`). NOTE the module docstring's
    "imports libs ONLY" contract — capture IS libs, allowed.
  - `BrainTurnDeps` += `capture_meta: DialogMeta | None = None`.
  - helper:

```python
async def _open_capture(deps: BrainTurnDeps) -> DialogHandle | None:
    recorder = deps.manager.recorder
    if recorder is None or deps.capture_meta is None:
        return None
    return await recorder.open(deps.capture_meta)


def _close_capture(deps: BrainTurnDeps, outcome: DialogOutcome) -> None:
    recorder = deps.manager.recorder
    if recorder is not None and deps.capture_meta is not None:
        recorder.close_for(
            deps.capture_meta.surface, deps.dialog_key, outcome
        )
```

  - `feed_input`: `handle = await _open_capture(deps)` right before
    `fire_and_forget_stream` (the only awaited capture work — find-or-create,
    ~1 ms; a registered same-flow re-open is pure memory); thread `capture=
    handle` through `_turn_task` → `_turn_task_body` → `run_once`.
  - `_turn_task_body`: keep `raw_body, raw_toast = body, toast` before
    `_guard_uz_output`; after it:

```python
    if capture is not None and (body, toast) != (raw_body, raw_toast):
        capture.amend_last(
            TurnKind.BRAIN_REPLY,
            {"shown": body, "shown_toast": toast},
        )
```

    and in the error branch, after `log_claude_error`:

```python
    if classified.category in _FATAL_CATEGORIES:
        _close_capture(deps, DialogOutcome.ERROR)
```

  - `confirm_turn`/`_confirm_turn_body`: `handle = await _open_capture(deps)`
    → `run_once(..., capture=handle)`; in the `outcome_ok()` true branch
    (before `on_success()`): `_close_capture(deps, DialogOutcome.CONFIRMED)`.
  `claude_runner.py`:
  - `run_once` gains `capture: DialogHandle | None = None` (TYPE_CHECKING
    import), passed into `process_manager.send(..., capture=capture)`.
  - `leave_claude_surface` gains `capture_outcome: str = "cancelled"`; after
    the `clear_memory` loop:

```python
    for manager in managers:
        recorder = manager.recorder
        if recorder is not None and manager.surface is not None:
            recorder.close_for(
                manager.surface, tid, DialogOutcome(capture_outcome)
            )
```

    (import `DialogOutcome` at module level — runtime, libs→libs.)
- [ ] **Step 4: run** `pytest tests/libs/flows/ tests/libs/llm/engine/ -v` —
  PASS.
- [ ] **Step 5: commit** `feat(ф2 capture): frame seam — capture_meta on deps, open at feed_input, shown amend, confirmed/cancelled/error closes (§4.7)`

### Task 8: S2 integration test — real engine + frame + PG

**Files:**
- Test: `tests/libs/flows/test_brain_dialog_capture_s2.py` (new)

**Interfaces:** consumes everything from Tasks 2–7; produces the S2 proof.

- [ ] **Step 1: write the test** — REAL `ClaudeProcessManager` (patched
  `claude_agent_sdk.query` via the `_fake_query` idiom from
  `test_claude_process_manager.py`), real recorder over the worker DB, the
  `test_brain_dialog.py` FSM/deps harness, MockBot for the Telegram side:
  1. `feed_input` with prompt "INPUT: анализы" — fake stream 1 returns a plain
     reply; 2. `feed_input` again (same flow_run_id) — fake stream 2 returns
     a reply ending with `[[CONFIRM]]`; 3. `confirm_turn` with
     `outcome_ok()` → True — fake stream 3 returns "готово". After
     `drain_pending_streams()` + `recorder.drain()`, assert:
     - ONE `brain_dialogs` row for the flow_run_id; `outcome = 'confirmed'`;
       `ended_at IS NOT NULL`; `context` has `model` + `brain_version` (build
       the manager with a tmp_path brain dir so `_system_prompt` exists).
     - turns in seq order — CORRECTED at Execute: the flow above is 2
       `feed_input`s + 1 `confirm_turn` = 3 sends = SIX turns (`message`,
       `brain_reply`) ×3, NOT four (the original 4-turn list under-counted the
       2nd input's pair). Assert `message` ("INPUT: анализы" in prompt payload),
       `brain_reply`, `message`, `brain_reply`, `message` (prompt ==
       "CONFIRMED"), `brain_reply` — the S2 "≥4 turns, CONFIRMED visible"
       criterion (6 ≥ 4).
- [ ] **Step 2: run**
  `pytest tests/libs/flows/test_brain_dialog_capture_s2.py -v` — expect PASS
  (this is an integration pin, red only if Tasks 5/7 are wrong — its earlier
  failure mode is covered by their own red steps).
- [ ] **Step 3: commit** `test(ф2 capture): S2 integration — one framed dialog, 4 turns, confirmed close (design S2)`

### Task 9: provider wiring — six manager constructions

**Files:**
- Modify: `apps/potential/providers/normalizer.py` (both providers),
  `apps/lab/providers/intake.py`, `apps/lab/providers/dialog.py`,
  `apps/qa/providers/qa_provider.py`, `libs/providers/vision.py`
- Modify (blast — containers/direct calls that now miss the dep):
  `tests/apps/potential/providers/test_providers.py:99`,
  `tests/apps/potential/providers/test_normalizer_brain.py` (containers at
  lines 53/79/133 — add `DialogCaptureProvider()`; verify a pool stub exists
  in each, add `context={asyncpg.Pool: MagicMock()}` if not),
  `tests/apps/lab/providers/test_lab_providers.py` (4 containers at 56/70/
  107/143),
  `tests/apps/qa/providers/test_qa_provider_brain.py:20`,
  `test_qa_provider_model.py:13`, `test_qa_provider_common.py:17` (direct
  `QAProvider().process_manager(...)` calls gain the recorder arg:
  `DialogRecorder(BrainDialogsRepo(MagicMock()))`)
- Test: extend each provider test module with a wiring assert.

**Interfaces:** each provider `@provide` gains `recorder: DialogRecorder`
(Dishka-resolved; in `vision.py` name it `dialog_recorder` — `recorder` is
taken by `LlmUsageRecorder`) and passes `recorder=` + `surface=` into the
manager constructor. Surfaces: NormalizerProvider →
`Surface.MANAGER_ANALYSES`; TreatmentNormalizerProvider → `Surface.TREATMENT`;
LabIntakeProvider operator + LabDialogProvider → `Surface.LAB_OPERATOR`;
QAProvider → `Surface.QA`; VisionProvider manager →
`Surface.DOCUMENT_READER`. `LabIntakeProvider` ALSO passes
`recorder=recorder` into `LabIntakeService` (consumed by Task 10).

- [ ] **Step 1: failing wiring asserts** — one per provider test module, the
  drift-lock against "provider forgot the kwarg" (design 4.10), e.g. in
  `test_providers.py`:

```python
async def test_normalizer_manager_has_recorder(container) -> None:
    mgr = await container.get(NormalizerProcessManager)
    assert mgr.recorder is not None
    assert mgr.surface is Surface.MANAGER_ANALYSES
```

  equivalents: treatment manager; `test_lab_providers.py` —
  `(await c.get(LabIntakeService))._operator.recorder is not None` and
  `(await c.get(LabDialogProcessManager)).recorder is not None`; QA —
  `QAProvider().process_manager(settings, redis, recorder).recorder is
  recorder` + `surface is Surface.QA`; vision (in
  `test_conduit_providers.py`) —
  `(await container.get(DocumentReaderService))._claude._manager.recorder is
  not None` (verify the private attr chain against
  `libs/vision/claude_reader.py` at Execute; adjust to the real names).
- [ ] **Step 2: run** — expect FAIL (managers built without recorder →
  `.recorder is None`; QA direct call → TypeError missing arg only AFTER the
  signature change, so run the asserts first: they fail on `is None`).
- [ ] **Step 3: wire.** Pattern (normalizer shown; repeat per provider):

```python
    @provide
    async def normalizer_process_manager(
        self,
        settings: Settings,
        r: redis.Redis,
        claude_pool: ClaudePool,
        recorder: DialogRecorder,
    ) -> AsyncIterator[NormalizerProcessManager]:
        ...
        mgr = NormalizerProcessManager(
            ...existing kwargs...,
            recorder=recorder,
            surface=Surface.MANAGER_ANALYSES,
        )
```

  `LabIntakeProvider` additionally: `LabIntakeService(..., recorder=recorder)`
  (service change lands in Task 10 — add the ctor param there first if
  executing out of order; the task order above avoids that).
- [ ] **Step 4: fix the blast list** (files above): containers gain
  `DialogCaptureProvider()`; QA direct calls gain the third arg. e2e_harness,
  `tests/apps/lab/scenarios/conftest.py` and `test_lab_wiring_smoke.py` build
  from `get_libs_providers()` → auto-covered (verify: their infra stubs
  provide `asyncpg.Pool`; the lab scenarios `_LabInfra` does — check at
  Execute and add a MagicMock pool stub ONLY if resolution errors say so).
  `tests/apps/lab/e2e/test_intake_flow.py` constructs `LabIntakeService`
  directly → `recorder` defaults to None → untouched.
- [ ] **Step 5: run** `pytest tests/apps/ tests/libs/providers/ -v` — PASS.
- [ ] **Step 6: commit** `feat(ф2 capture): wire recorder+surface into all six prod managers + provider drift asserts (§4.10)`

### Task 10: adapters + two-way link

**Files:**
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py`
  (on_dialog_input + on_confirm build `capture_meta`),
  `apps/lab/features/dialog/handlers.py` (text handler builds `capture_meta`;
  confirm's `leave_claude_surface` gains `capture_outcome="confirmed"`),
  `apps/lab/services/lab_intake_service.py` (ctor `recorder`; `_run_operator`
  opens an unregistered handle; `record`/`mark_collected` gain `dialog_id`
  param stamped into payloads),
  `apps/lab/mcp_tools.py` (pass `dialog_id=ctx.signals.dialog_id`),
  `apps/potential/mcp_producer_tools.py` (9 payload sites gain
  `"dialog_id": ctx.signals.dialog_id`)
- Test: `tests/apps/potential/test_mcp_producer_tools.py` (extend),
  `tests/apps/lab/services/` (extend intake tests),
  `tests/libs/llm/capture/test_dialog_id_drift.py` (new drift-lock)

**Interfaces:** `LabIntakeService.record(..., dialog_id: int | None = None)`
and `mark_collected(..., dialog_id: int | None = None)`.

- [ ] **Step 1: failing drift-lock** (testing.md §27 source-grep style):

```python
"""Drift-lock (ф2 §4.9): every module registering a WRITE tool references
signals.dialog_id — an event written during a captured dialog must carry the
two-way link. Read-only tool modules are exempt by the explicit list."""

from pathlib import Path

_WRITE_TOOL_MODULES = (
    Path("apps/potential/mcp_producer_tools.py"),
    Path("apps/lab/mcp_tools.py"),
)


def test_write_tool_modules_reference_dialog_id() -> None:
    for path in _WRITE_TOOL_MODULES:
        src = path.read_text(encoding="utf-8")
        assert "signals.dialog_id" in src, f"{path} misses the two-way link"
```

- [ ] **Step 2: run** — expect FAIL (neither module references it).
- [ ] **Step 3: implement.**
  - Producer tools: add `"dialog_id": ctx.signals.dialog_id,` to the 9
    payload dicts enumerated in clarify 1 (lines 448, 489, 601, 686, 804,
    891, 999, 1050, 1151 — line numbers drift after edits; locate by the
    `payload={` blocks inside the named `_run_*` functions).
  - Lab tools: `_run_record` passes
    `dialog_id=ctx.signals.dialog_id` into `service.record(...)`;
    `_run_collected` likewise into `mark_collected`.
  - `LabIntakeService.record(..., dialog_id: int | None = None)`: the
    `mutate` closure adds `"dialog_id": dialog_id` to BOTH the slotted-event
    payloads (line ~205) and the rejected payload (~215).
    `mark_collected(..., dialog_id: int | None = None)`: the COLLECTED event
    payload `{}` → `{"dialog_id": dialog_id}`. Additive JSONB keys —
    database.md §20, old readers ignore them.
  - `LabIntakeService.__init__` gains `recorder: DialogRecorder | None =
    None` (+ `_recorder` slot). `_run_operator` (keep the signature; it
    already knows send_id/file_kind/operator_id/file_id):

```python
        send = await self._send(send_id)
        handle = None
        if self._recorder is not None:
            handle = await self._recorder.open(
                DialogMeta(
                    surface=Surface.LAB_OPERATOR,
                    party="lab",
                    flow_run_id=str(uuid4()),
                    initiator_id=operator_id,
                    contact_id=send.contact_id,
                    context={
                        "send_id": send_id,
                        "file_kind": file_kind,
                        "file_id": file_id,
                    },
                ),
                register=False,  # never collide with the composer's topic key
            )
```

    pass `capture=handle` into `self._operator.send(...)`; after the stream
    loop: `handle.close(DialogOutcome.ERROR if error_text else
    DialogOutcome.ANSWERED)` (guarded `if handle is not None`). Reuse the
    fetched `send` in `_build_prompt(send, ...)` (drop the inner
    `await self._send(send_id)` duplicate).
  - Producer adapter (both handlers), after `log_extra` is built:

```python
        capture_meta = DialogMeta(
            surface=Surface.MANAGER_ANALYSES,
            party="manager",
            flow_run_id=flow_run_id,
            initiator_id=tid,
            dialog_key=tid,
            contact_id=contact_id or None,
        )
```

    and `BrainTurnDeps(..., capture_meta=capture_meta)` in BOTH deps builds
    (on_dialog_input line ~326, on_confirm ~494). Cancel/entry sites: NO edit
    (leave_claude_surface auto-closes `cancelled` — clarify 3).
  - Lab dialog adapter (`on_lab_dialog_text`): same pattern with
    `surface=Surface.LAB_OPERATOR, party="lab", flow_run_id=flow_run_id,
    initiator_id=msg.from_user.id, dialog_key=dialog_key,
    contact_id=(int(data["contact_id"]) if data.get("contact_id") else None),
    context={"send_id": data.get("send_id"), "lab_id": cfg.lab_id}`.
    `on_lab_confirm`'s leave call (line ~265) gains
    `capture_outcome="confirmed"`.
- [ ] **Step 4: targeted tests** — extend existing suites:
  - producer tools: in `tests/apps/potential/test_mcp_producer_tools.py`,
    set `ctx.signals.dialog_id = 123` in the send_to_lab happy-path test →
    assert the appended SENT_TO_LAB payload carries `dialog_id == 123` (the
    suite already asserts payload contents — extend those asserts; repeat
    for one more tool, e.g. close_send; the drift-lock covers the rest).
  - lab intake: existing `test_intake_flow.py` harness — construct the
    service with a real recorder over `db_pool`, run the accept path →
    assert ONE brain_dialogs row (`surface='lab_operator'`,
    `outcome='answered'`, `context->>'send_id'` matches) and the
    ANALYSIS_SLOTTED lab event payload carries the dialog_id (query
    lab_events). recorder=None path: existing tests untouched prove no-op.
- [ ] **Step 5: run** `pytest tests/apps/ -v` — PASS.
- [ ] **Step 6: commit** `feat(ф2 capture): adapters + two-way link — producer/lab meta, lab-intake handle, payload.dialog_id + drift-lock (§4.7–4.9)`

### Task 11: E2E pins

**Files:**
- Test: `tests/apps/potential/scenarios/test_producer_dialog_e2e.py` (extend
  the happy-path test), `tests/libs/llm/engine/test_claude_process_manager.py`
  (already carries the QA automint pin from Task 5 — no new file)

- [ ] **Step 1: extend the producer happy-path E2E** — after the existing ✅
  flow assertions (`test_producer_happy_path_sends_to_lab`, driven through
  the real dispatcher with `click_button_by_text` on the confirm keyboard),
  query the test pool:

```python
    row = await test_pool.fetchrow(
        "SELECT surface, outcome, flow_run_id, context"
        " FROM call_bot.brain_dialogs ORDER BY id DESC LIMIT 1"
    )
    assert row is not None
    assert row["surface"] == "manager_analyses"
    assert row["outcome"] == "confirmed"
    assert row["flow_run_id"]  # the FSM-persisted uuid, non-empty
```

  (Engine turns are absent here BY DESIGN of the harness — the manager is an
  AsyncMock; the ≥4-turn proof lives in Task 8. State that in a comment so a
  reviewer doesn't "fix" it.) Add the cancel-path assert to the existing
  cancel E2E: outcome `cancelled`.
- [ ] **Step 2: run**
  `pytest tests/apps/potential/scenarios/test_producer_dialog_e2e.py -v` —
  PASS.
- [ ] **Step 3: full suite** `pytest tests/` — expect ALL green
  (~6281+ tests). Fix regressions before committing.
- [ ] **Step 4: commit** `test(ф2 capture): E2E — producer dialog leaves a confirmed brain_dialogs row (S2 frame half)`

### Task 12: knowledge sync

**Files:**
- Create: `docs/system/libs/llm/capture.md` (technical system spec — invoke
  `dev-system-spec` and follow ITS structure)
- Create: dry card `libs.llm.capture` in `.claude/skills/dry/SKILL.md`
  (autonomous mandate — standing exception 3; follow the card format: Use
  when / Extension points / NOT for / Example, + Card scope stamp)

- [ ] **Step 1:** invoke `dev-system-spec`; the spec must cover: the two
  tables + vocabularies (incl. RESERVED kinds `button_tap`/`confirm_screen`/
  `edit`/`silent_pass` and derived `abandoned`), the three seams + automint
  floor, ownership rules (who closes what), the O1 `shown` rule, the
  `(surface, dialog_key)` registry, restart re-attach, the two-way
  `payload.dialog_id` link, the failure policy, and the five
  `dialog_capture_*` log events (this doc IS their registry — logging.md §8;
  capture is libs-level, no `docs/<project>/logging-events.md` row).
- [ ] **Step 2:** add the dry card (same commit as… the card documents the
  package, which is already committed — per the mandate the card ships in the
  same commit as the component change it documents; HERE the component change
  is the spec/knowledge task itself, so card + spec commit together and the
  hand-off notes the deviation if the owner prefers stricter reading).
  Manager skill: NONE (nothing manager-facing). AI brain: NONE (capture is
  invisible to the model — state both in the spec's header).
- [ ] **Step 3:** `/lint` (ruff + mypy) over the phase diff; fix everything.
- [ ] **Step 4: full suite** `pytest tests/` — green; capture output for the
  hand-off evidence.
- [ ] **Step 5: commit** `docs(ф2 capture): system spec + dry card — knowledge sync`

---

## Spec-coverage map

| Requirement (design/hand-off) | Task(s) |
|---|---|
| §4.1 migration, UNIQUE flow_run_id (O3), fresh-DB count | 1 |
| §4.2 vocabularies, party defaults, DialogMeta, reserved kinds | 2 |
| §4.3 repo: find-or-create, insert, merge, idempotent close, amend | 2 |
| §4.4 recorder/handle: sync seq, FIFO writes, drop-on-failure, drain, registry (+ clarify 7/8 reuse contract & composite key), restart re-attach (D7) | 3 |
| §4.10 DI provider, manual libs registration | 4 |
| §4.5 engine: ctor validation, capture param, message/brain_reply/error turns, automint open+close (S1/O2), signals injection, brain_version merge, framed-never-closed | 5 |
| §4.6 MCP seam: tool_call/tool_result, 8k cap, by-reference (D5) | 6 |
| §4.7 frame: deps meta, feed_input open, shown amend (O1/S4), confirmed close, leave cancelled/confirmed, fatal-error close | 7 |
| S2 ≥4 turns incl. CONFIRMED, outcome, one row per dialog | 8 (+11 frame half) |
| §4.10 four surface providers wired (6 constructions) + drift asserts | 9 |
| §4.8 lab intake handle · §4.9/S3/D6 two-way link + drift-lock · lab confirm close (clarify 12) | 10 |
| S5 suite green, no reply-path latency (enqueue-only; open ≈1 ms) | 5, 11 (full suite), Global constraints |
| §4.11 logging events; no flow-pair drift-lock impact | 2–7 (events emitted where defined), Norms |
| §4.13 knowledge sync (spec draft→final, dry card, no manager skill/brain) | 12 |
| Hand-off gotchas: recorder=None no-op · registry keyed by dialog_key · TOAST discipline · engine-closes-only-automints · import lock | Global constraints, 2–5, clarify 2/7/8 |

No orphan requirement; no orphan task (every task row maps back).

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every §3 design change row 1–11 maps to a task
  (coverage map); terminology (`DialogRecorder`/`DialogHandle`/`DialogMeta`/
  `record_turn`/`close_for`/`party_for_surface`) matches the design's
  new-concepts list + the dry glossary; the three refinements of §4.4/§4.7
  are recorded as clarify 3/6/7/8 with reasons, none contradicts a LOCKED item.
- [x] COMPLETENESS: PASS — clarify log resolves all 5 hand-off Plan-owed items
  (+13 further ambiguities) with NOTHING open; every outcome path (confirmed /
  cancelled / error / answered / abandoned-derived / restart / DB-down /
  early-generator-exit) has a task + named test.
- [x] GRANULARITY: PASS — 12 tasks (≤16 hatch), each independently
  testable/rejectable with its own red→green cycle and commit; no
  placeholders ("TBD"/"handle errors" grep of this doc: only quoted-negative
  mentions).
- [x] DEPENDENCY: PASS — task graph is topologically ordered (1→2→3→{4,5}→
  6/7→8→9→10→11→12); [P] marked only for 4∥5 (disjoint files); migration is
  additive (no two-deploy split needed — new tables only).
- [x] TESTABILITY: PASS — every task states exact test files, run command and
  expected FAIL/PASS; primary failing tests given in full code.
- [x] FRESH-EXECUTOR: PASS — exact paths/lines, complete signatures, verbatim
  DDL, access-idiom warnings where a harness detail must be copied from a
  named existing test rather than invented.
- [x] SAFETY: PASS — capture cannot break the answer path (drop-on-failure
  proven pattern from `llm_usage`); migration additive/never-edited; rollback
  = revert commits (no data migration); riskiest task (5, engine) keeps the
  bare-manager no-op invariant pinned by `test_no_recorder_is_noop`.
- [x] RELOCATIONS: N/A — no file is moved or renamed this phase.
- [x] OBSERVABILITY: PASS — five `dialog_capture_*` events (open/close/
  write-failed/overwritten/amend-miss) + existing engine/frame events give
  per-dialog reconstruction (dialog_id in every event; contextvars add
  manager_id/contact_id/flow_run_id); write-failed at ERROR, INFO on prod for
  the rest.
- [x] ERROR-SURFACING: PASS — `dialog_capture_write_failed` is
  `logger.exception` → ERROR → `TelegramErrorHandler` → error topic
  (dedup-absorbed); no user is ever waiting on capture (fire-and-forget), so
  no bilingual banner is owed (the answer path's existing banners are
  untouched).
- [x] GROUND-TRUTH: PASS — External-API ledger filled; the one new SQL
  surface (no-op-update upsert + `||` merge + first-wins close +
  UniqueViolation) proven by a LIVE probe on the test PG (2026-07-13, scratch
  DB, output recorded in the ledger row); internal facts pinned with
  file:line (ToolSignals registry.py:38; producer confirm has
  `@flags.callback_answer(pre=False)` producer_dialog.py:342; e2e harness
  mocks managers e2e_harness.py:133–153; boundary regex forbids only apps.*
  tests/boundary_helpers.py; migration count test
  tests/libs/test_migrate_fresh_db.py:77; leave sites + payload sites grep-
  enumerated in clarify 1/3).
- [x] CROSS-REFS: PASS — grepped this doc for `Task N` / `clarify N` after
  final numbering: Task references 1–12 all point at existing tasks (Task 4
  ref in Task 9 deps; Task 10 back-ref from Task 9 step 3; Task 8/11 S2
  split); clarify references 1–18 all exist.
- [x] RED-FIXTURES: PASS — non-ImportError fixtures proven red by live probe
  on HEAD (2026-07-13): `send()` has no `capture` param, ctor has no
  `recorder`/`surface`, `ToolSignals` lacks `dialog_id`/`capture`,
  `BrainTurnDeps` lacks `capture_meta`, `leave_claude_surface` lacks
  `capture_outcome`, `libs.llm.capture` ModuleNotFoundError; migration count
  currently 36 (test asserts it — file addition alone reds it). Wiring
  asserts (Task 9) red via `.recorder is None` on HEAD+Task5 managers.
  Drift-lock (Task 10) red: `grep -c "signals.dialog_id"` = 0 in both tool
  modules on HEAD.
- [x] PATH-PIN: PASS — every cited existing path verified this session (all
  read or ls'd: engine/frame/runner/mcp/tools/providers/tests/migrations/
  docs dirs incl. `docs/system/libs/llm/` and `tests/libs/flows/
  test_brain_dialog.py`, `tests/apps/potential/scenarios/
  test_producer_dialog_e2e.py`); created paths are marked «Create» in their
  task (`libs/llm/capture/*`, `libs/providers/dialog_capture.py`,
  `db/migrations/conduit/006_brain_dialogs.sql`, new test files,
  `docs/system/libs/llm/capture.md`).
- [x] BLAST-GREP: PASS — container construction sites grepped
  (`make_async_container` repo-wide): affected sites enumerated in Task 4
  (test_conduit_providers) + Task 9 (potential/lab/qa provider tests, QA
  direct calls ×3); auto-covered sites named with their reason (e2e_harness,
  lab scenarios conftest, wiring smoke — all via `get_libs_providers()`);
  unaffected-by-construction sites named (test_intake_flow direct service,
  test_producer_dialog/_lab_dialog_e2e mock managers — capture gated on
  `capture_meta`/spec'd mocks). Hardcoded count invalidated: migration count
  36→37 (Task 1). No cross-namespace FK (internal FK only); no ban-list
  addition.
- [x] REUSE-CATALOG: PASS — Reuse/catalog ledger section cites the design's
  probe report + registry/shard check; nearest components named
  (`libs.llm.usage`, `libs.files.repo`, `normalizer_surface`) with why-not-
  reused; the one Plan-added symbol follows the glossary shape.
