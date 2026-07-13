# Hand-off — conveyor-2-capture (ф2)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф2 conveyor-2-capture".
**Design:** `docs/development/plans/2026-07-13-conveyor-2-capture-design.md` (the ф2 spec).
Parent design `2026-07-09-conveyor-2-doctor-design.md` §4.20 is the schema of record; §4.23-A
row ф2 is the budget. (The parent design is MULTI-PHASE: it lives until ф9's Post-work. Do
not delete it.)
**Plan:** `docs/development/plans/2026-07-13-conveyor-2-capture-plan.md` (READ FIRST at
Execute — 12 TDD tasks, self-verify gate PASSED, all design ambiguities resolved in its
18-item clarify log).

## Checklist
- [x] Design · commit `49f5306a`
- [x] Plan · commit `4d0e4374`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Every brain conversation of every surface is recorded from day one — one append-only store
(`brain_dialogs` + `brain_dialog_turns`, §4.20), written by ONE component (`DialogRecorder` in
new `libs/llm/capture/`) whose callers are the three SHARED seams (`ClaudeProcessManager.send`,
MCP `server._handler`, the `brain_dialog` frame) plus an AUTOMINT floor in the engine, so a
future surface is captured automatically and per-flow work is zero. Two-way link: events written
by tools during a captured dialog carry `payload.dialog_id`.

## LOCKED decisions (never re-litigate)
- ф2/ф3 independent, order swappable on owner's word; both depend only on ф1 (DONE).
- ONE writer seam (the engine-side recorder) — not per-flow capture calls.
- No FK on `contact_id`; `call_bot` schema; NO db enums; append-only; retention forever (§4.20).
- **O1 (owner 2026-07-13):** turn payload stores the RAW model output always + a `shown` key
  ONLY when the human-visible version differs (Latin guard rewrite; marker stripping alone does
  NOT trigger `shown`).
- **O2 (owner 2026-07-13):** QA assistant — one dialog = one question→answer pair; conversation
  continuity via `context`. QA needs ZERO adapter code (automint floor covers it).
- **O3 (owner delegated 2026-07-13):** seam mechanics = `DialogRecorder`+`DialogHandle`+automint
  floor; UNIQUE index on `flow_run_id` (explicit deviation from §4.20's plain index — the
  restart find-or-create anchor). ContextVar propagation was REJECTED (nested `read_file` send
  would capture into the wrong dialog) — do not resurrect it.
- Migration namespace: `db/migrations/conduit/006_brain_dialogs.sql` (llm_usage precedent).
- Package layout owner-approved: `libs/llm/capture/{model,repo,recorder}.py` mirroring
  `libs/files/`; provider `libs/providers/dialog_capture.py` MANUALLY registered (DI rule 6).
- **Plan-locked mechanics (clarify log — follow, do not re-derive):** recorder rides on the
  MANAGER (`manager.recorder` property), `BrainTurnDeps` gains only `capture_meta` (a 6th
  `FromDishka` on the producer confirm handler would violate handlers.md §2) · handle registry
  keyed `(surface.value, dialog_key)` · `open()` returns the registered same-flow handle
  (per-turn re-open must NOT re-read max(seq) — enqueued-write race) ·
  `open(meta, register=False)` for engine automints AND the lab-intake per-file handle ·
  `leave_claude_surface` gains only `capture_outcome: str = "cancelled"` and auto-closes per
  manager (the ONLY call-site edit in the repo is lab confirm passing `"confirmed"`) ·
  tool_call actor=`brain`, tool_result actor=`code` · automint closed `cancelled` on early
  generator exit.

## SCOPE of next step
**Execute** (`dev-execute`) — implement the plan task-by-task (12 tasks, TDD, one commit per
green task, in graph order 1→2→3→{4,5}→6/7→8→9→10→11→12). The plan is zero-context: exact
files, signatures, full test code for the primary cases, run commands, expected FAIL/PASS.

## READ-FIRST
1. The PLAN (path above) — in full: Global constraints → Clarify log → your current task.
2. The ф2 design §4.1–§4.13 — the spec the plan implements (DDL is copied verbatim into Task 1).
3. `tests/libs/llm/engine/test_claude_process_manager.py:33–75` — the `_fake_query`/`_result`/
   `_collect` harness every engine capture test reuses.
4. `tests/libs/llm/mcp/test_server.py:68–90` — the monkeypatch-capture idiom for invoking the
   wrapped MCP handler (Task 6 test copies it).
5. `tests/libs/flows/test_brain_dialog.py` — the deps/FSM harness Tasks 7–8 extend.

## GOTCHAS (carried + new from Plan)
- **Worker-DB tests need the test PG container** (`docker compose -f
  deployment/dev/compose.test.yaml up -d`, usually already up — it was up 2026-07-13); the
  per-worker template auto-applies migration 006, so repo tests get the tables for free.
- **Dishka context idiom:** `make_async_container(P(), context={asyncpg.Pool: pool})` is the
  proven pattern (`test_conduit_providers.py:64`) — copy it, don't invent from_context wiring.
- **`registry.py` import contract** — `ToolSignals.capture` is TYPE_CHECKING-typed (string
  annotation; the module already has `from __future__ import annotations`); `dialog_id` is a
  plain int. The drift-lock only forbids `apps.*`, but the docstring contract ("aiogram, dishka,
  libs.models only") holds for runtime imports. `server.py` MAY import capture at runtime.
- **The handle registry keys on `(surface, dialog_key)`, NOT `initiator_id`** — the lab dialog
  is topic-keyed (send_id / -lab_id); keying on the operator tid makes lab dialogs unclosable.
- **TOAST rule:** turns are INSERT-only; `brain_dialogs.context` merged at most twice; the ONE
  amend is the `shown` key. Never add a per-turn context UPDATE.
- **Engine closes ONLY autominted dialogs; the frame/leave closes framed ones.** `close` is
  outcome-idempotent (first terminal verdict wins — probed live); `close_for` no-ops on absent
  keys.
- **Message turn is recorded ONCE, before the resume-retry loop** — a silent fresh retry must
  not duplicate it; resumed-attempt failures record NO error turn (they don't yield).
- **`recorder=None` managers are everywhere in tests** — every capture branch guards on it;
  `test_no_recorder_is_noop` pins the invariant. Mock managers with spec expose `.recorder` as
  a truthy AsyncMock — frame capture additionally gates on `capture_meta is not None`, which is
  None in all existing tests (that's why they stay green — don't "simplify" the double guard).
- **E2E harness mocks the managers** (`e2e_harness.py:133–153`) — engine turns CANNOT appear in
  mock_server E2E; Task 11 asserts only the frame-side row/outcome; the ≥4-turn S2 proof is
  Task 8's integration test (real engine + patched `query`). Don't chase missing E2E turns.
- **VisionProvider already has a param named `recorder`** (LlmUsageRecorder) — the new dep is
  `dialog_recorder: DialogRecorder` there; everywhere else `recorder` is fine.
- **QA provider tests call `QAProvider().process_manager(settings, redis)` DIRECTLY** (3 files)
  — they gain the recorder arg, not a container fix.
- **A finished reviewer WORKTREE reds the suite** (repo-wide `rglob` drift-locks walk the
  copies): `git worktree remove --force <path>` + `git worktree prune` BEFORE re-running.
- **`git add` + `git commit` must be SEPARATE Bash calls** (`require-selfverify.sh`); always
  explicit pathspec (a parallel owner session may share the checkout — an unrelated dirty pair
  `2026-07-10-dry-4-research-brief.md` + `tooling/dry/probe/kpi.json` sat in the tree this
  whole session, untouched: DO NOT sweep them into commits).
- Fixture traps (ф1): `period_started` is a ReasonCode, NOT an EventType ·
  `contact_passports.doc_type` is a closed Literal · HISTORY renders only the CURRENT cycle.

## NOT DONE / residual (mandatory)
- No code, no migration, no tests written — Plan produced the plan doc only (by process).
- Task 9's vision wiring assert names the private attr chain
  `DocumentReaderService._claude._manager` from `claude_reader.py:197` (`self._manager`) — the
  `DocumentReaderService` attribute name itself was NOT read this session; the plan flags
  "verify at Execute; adjust to the real names".
- Task 9 notes the lab scenarios/wiring-smoke containers are auto-covered via
  `get_libs_providers()` — their infra stubs were NOT opened to confirm a Pool stub exists; the
  plan instructs to check at Execute and add a MagicMock pool only if resolution errors demand.
- The Dishka `context={asyncpg.Pool: ...}` idiom is proven by an existing green test, not by
  reading dishka docs — if Task 4's minimal container errors on context resolution, mirror
  `test_conduit_providers.py` more closely (noted in the plan).
- Full suite NOT run this session (no code changed; HEAD was green at ф1а close, 6281 tests,
  observation 8539).
- process-observations: **0 rows appended this session** (honest zero — every gate/hook/skill
  behaved; the require-selfverify hook accepted the gate block on first commit).
- Still open from ф1а (owner's call, NOT ф2 work): QA Uzbek prose-only guard; 2 ⏳
  process-observation rows awaiting `/process-retro`.

## NEXT
Execute — invoke `dev-execute` → implement
`docs/development/plans/2026-07-13-conveyor-2-capture-plan.md` task-by-task; tick Execute here
with the final work-commit hash, then hand off to Post-work.

## OUT of scope
- ANY doctor-conduit behaviour (ф4–ф9); the lab-enrich slice (ф3 — independent).
- `context.expected` / ОЖИДАЕТСЯ cheat-sheet — ф6. `conversation_id` wiring — ф4+.
- Reserved turn kinds (`button_tap`/`confirm_screen`/`edit`/`silent_pass`) — additive later.
- Analytics/reading UI, SELFOPT integration, retention/partitioning tooling.
- QA Uzbek guard seam; send-path cost accounting (cost-tracking phase).
