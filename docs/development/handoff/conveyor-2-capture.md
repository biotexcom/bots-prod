# Hand-off — conveyor-2-capture (ф2)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф2 conveyor-2-capture".
**Design:** `docs/development/plans/2026-07-13-conveyor-2-capture-design.md` (READ FIRST — the
full ф2 spec: seam, vocabularies, write path, deviations). Parent design
`2026-07-09-conveyor-2-doctor-design.md` §4.20 is the schema of record it implements; §4.23-A
row ф2 is the budget (~7–9 tasks). (The parent design is MULTI-PHASE: it lives until ф9's
Post-work. Do not delete it.)
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `49f5306a`
- [ ] Plan · commit `<hash>`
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

## SCOPE of next step
**Plan** (`dev-plan`) — read the ф2 design IN FULL + the §3 change table (11 numbered changes),
turn it into a zero-context TDD plan (~7–9 tasks; >16 → owner re-slices). Plan-owed items the
design explicitly defers to you:
1. Grep-enumerate the write-tool sites for `payload.dialog_id` (design 4.9): the
   `mcp_producer_tools.py` family + lab record tools — exact file:line list.
2. Verify `tests/libs/llm/mcp/test_no_project_import.py`'s exact whitelist → choose
   TYPE_CHECKING-typed `capture` field vs `Any` (design 4.5 import-lock note).
3. Enumerate the `leave_claude_surface` cancel/leave call sites that must pass
   `recorder`/`dialog_key` (design 4.7).
4. Confirm the flow-module `*_started/*_completed` drift-lock does NOT enumerate the capture
   package (design 4.11 assumption).
5. E2E S2 drive mechanics (confirm press) — remember the fabricated-callback gotcha below.

## READ-FIRST
1. `docs/development/plans/2026-07-13-conveyor-2-capture-design.md` — the whole doc; §3 is the
   task skeleton, §4.1 carries the ready DDL, §5 lists the failure modes the tests must pin.
2. `libs/llm/engine/claude_process_manager.py::send` + `_build_options` — where the capture
   param, automint, signals injection and `brain_version` merge land.
3. `libs/flows/brain_dialog.py` (`feed_input`, `_turn_task_body`, `confirm_turn`) +
   `libs/llm/engine/claude_runner.py` (`run_once`, `leave_claude_surface`) — frame touch points.
4. `libs/llm/mcp/{registry,server}.py` — `ToolSignals` extension + the `_handler` tool seam.
5. `libs/files/{model,repo,capture}.py` + `libs/llm/usage.py` — the two precedents the package
   mirrors (layout; never-break-the-hot-path failure policy).
6. `db/migrations/conduit/002_llm_usage.sql` + `.claude/rules/database.md` §15–20 — migration
   conventions (bigint, timestamptz, IF NOT EXISTS, no FK by design comments).

## GOTCHAS (carried + new from Design)
- **`registry.py` is import-drift-locked** (aiogram/dishka/libs.models only) — a runtime import
  of `libs.llm.capture` there is a trap; design 4.5 prescribes plain `dialog_id: int` +
  TYPE_CHECKING for the handle.
- **The handle registry keys on `dialog_key`, NOT `initiator_id`** — the lab dialog is
  topic-keyed; keying on the operator tid makes lab dialogs unclosable (design self-review
  defect 1 — do not regress it).
- **TOAST rule:** turns are INSERT-only; `brain_dialogs.context` is merged at most twice
  (brain_version + close). Never add a per-turn context UPDATE (verified: pganalyze — updating
  a TOASTed JSONB copies the whole value).
- **Engine closes ONLY autominted dialogs; the frame closes framed ones.** `close` is
  outcome-idempotent (first terminal verdict wins) — the confirm/cancel race depends on it.
- **A finished reviewer WORKTREE reds the suite** (repo-wide `rglob` drift-locks walk the
  copies): `git worktree remove --force <path>` + `git worktree prune` BEFORE re-running.
- **`git add` + `git commit` must be SEPARATE Bash calls** (`require-selfverify.sh`).
- **The dev bot must be RESTARTED to load a brain edit** — N/A to ф2 code, but capture tests
  against a running stand need a fresh process.
- **A fabricated callback cannot reach a handler** lacking `@flags.callback_answer(pre=False)`
  — drive ✍️/✅ flows by writing FSM state directly (E2E S2).
- **A parallel owner session commits to `master` in the same checkout** — every commit here
  used `git commit -- <paths>` (explicit pathspec). Keep doing that. (An unrelated dirty file
  `2026-07-10-dry-4-research-brief.md` sat in the tree this whole session — untouched.)
- Fixture traps (ф1): `period_started` is a ReasonCode, NOT an EventType ·
  `contact_passports.doc_type` is a closed Literal · HISTORY renders only the CURRENT cycle.
- `DEFAULT_POOL` managers exist in tests with `recorder=None` — capture must be a clean no-op
  there (constructor validation only fires when recorder is SET without surface).

## NOT DONE / residual (mandatory)
- No code, no migration, no tests written — Design produced the doc only (by process).
- The five Plan-owed enumerations above are OPEN (deferred by design, listed in SCOPE).
- Research-agent findings beyond the two author-verified citations (pganalyze TOAST, LangSmith
  run-data-format) are directional-only and marked so in design §2 — LangFuse observation-type
  enumeration was NOT verified by hand and nothing rests on it.
- The parent §4.20 text still shows a plain `(flow_run_id)` index; the ф2 design supersedes it
  with UNIQUE (O3) — parent design NOT edited (multi-phase doc; deviation recorded in ф2 §4.1).
- process-observations: **0 rows appended this session** (honest zero — no rule/skill
  breakage observed; the dev-design probe/hook gates all behaved).
- Still open from ф1а (owner's call, NOT ф2 work): QA Uzbek prose-only guard; 2 ⏳
  process-observation rows awaiting `/process-retro`.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-13-conveyor-2-capture-plan.md`.
Tick Plan here with its work-commit hash, then hand off to Execute.

## OUT of scope
- ANY doctor-conduit behaviour (ф4–ф9); the lab-enrich slice (ф3 — independent).
- `context.expected` / ОЖИДАЕТСЯ cheat-sheet — ф6. `conversation_id` wiring — ф4+.
- Reserved turn kinds (`button_tap`/`confirm_screen`/`edit`/`silent_pass`) — additive later.
- Analytics/reading UI, SELFOPT integration, retention/partitioning tooling.
- QA Uzbek guard seam; send-path cost accounting (cost-tracking phase).
