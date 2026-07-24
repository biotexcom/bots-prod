# Hand-off — conveyor-2-fix (fix-1 rails & belts)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-1".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (the full spec:
5-phase map, standards layer §4.0, fix-1 detail §4.1, riders §4.7).
**Plan:** `docs/development/plans/2026-07-24-conveyor-2-fix-1-plan.md` (21 tasks; carries
FOUR Execute amendments — read them, they explain three repo gates the next phase will
also hit).

## Checklist
- [x] Design · commit `668a45bc`
- [x] Plan · commit `101dd0ed`
- [x] Execute · commit `fd64a39e` (19 commits, `fbb4d0f2`..`fd64a39e`)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
fix-1 «rails & belts» — the first of FIVE phases turning the conveyor-2 acceptance fix
ledger into code: transient Telegram retry, idempotent multi-step posting, file_id-type
discipline, the single formatting boundary, marker hygiene, group-send routing, ClaimGuard
trigger extensions, the composed-text belt, 0→1 stuck paging, group log attribution, the
belt-coverage map. Design §4.1 items 1–12. **20 of 21 tasks shipped; T13 owner-deferred.**

## LOCKED decisions
- 5 phases, order rails → group dialog → lab board → doctor delivery → manager+four-cases
  (owner «5 давай», 2026-07-24) — never re-litigate the slicing.
- ONE design serves all phases; later phases go straight to Plan referencing design +
  ledger; a new Design session only on a genuine decision hole.
- Belt escalation contract: silent in-turn retry → still unbacked → exactly ONE
  error-topic page. Never page-first, never a stream.
- F2-29 watchman window = 10 minutes. F2-59 belt enforces at the MCP-tool boundary.
- Groups get NO thinking placeholder at all (F2-47 supersedes F2-21's placeholder half).
- Riders R1–R3: the Plan carries all tests + texts verbatim; contradiction-first editing;
  the belt-coverage map is a LIVING table — now REAL at `tests/test_belt_coverage.py`
  (12 rows: 9 enforceable + 3 polygon-only). A later phase that adds or changes a
  mandatory brain duty edits `BELT_ROWS` in the SAME commit.
- Standing rule: brains change ONLY at the Conveyor-5 polygon; fix phases write contract
  texts into `docs/development/conveyor-5-brain-case-bank.md`, never into `ai/**`.
- **NEW (Execute):** a new public `libs/` module owes a dry card + `uv run python -m
  tooling.dry.symbols.build_symbols` in its own commit — two gates enforce it.
- **NEW (Execute, owner 2026-07-24):** `.claude/rules/*` stays UNTOUCHED by the cycle
  while the selfheal circuit breaker reads `doors=closed`. T13 was deferred on this basis.

## SCOPE of next step (Post-work)
Run the strict sequential quality gate over the 19-commit Execute diff
(`git diff 7f37d45b..fd64a39e`). Nothing to implement — every plan task is either shipped
or explicitly listed under NOT DONE below.

## READ-FIRST
1. `docs/development/ledger.md` — this session's step ledger: what was verified, the four
   plan amendments, and the honest NOT-DONE list. It is the shortest complete briefing.
2. The plan's four **AMENDED at Execute** blocks (Norms line, T3 DoD, T5 DoD, T8 Step 3) —
   they record repo gates and a false prediction the next phase will meet again.
3. `tests/test_belt_coverage.py` + `tests/test_brain_text_boundary.py` — the two LIVING
   registries fix-1 created. fix-2..5 must add their rows in the same commit as the
   behaviour.
4. `.claude/rules/testing.md` §1 — `pytest tests/` is the one canonical command for any
   green claim.

## GOTCHAS
- **Three repo gates fire on ordinary work; budget for them.** (a) a new public `libs/`
  module → dry card + symbol-shard regen; (b) the 250-line skill/command house cap and the
  1000-line file cap, whose allowlists are SHRINK-ONLY (adding a row is forbidden — split
  instead); (c) `container.get` per-file pins and the handlers.md §2 five-`FromDishka` cap.
  Run them BEFORE designing a change into a capped file.
- `noqa` counts for C901/PLR0912/PLR0913/PLR0915 are a shrink-only ratchet — a new
  suppression is red. Extract instead (T4 and T16 both had to).
- `libs/flows/brain_dialog.py` no longer owns the marker grammar: it lives in
  `libs/flows/brain_markers.py`. Import marker symbols from THERE.
- `DoctorBoardService` and `DoctorDispatchService` carry `__slots__` — patch methods on
  the CLASS in tests, never the instance.
- The lab test factory `make_lab_send` defaults `board_message_id=100`, which does NOT
  model a just-inserted row; pass `board_message_id=None` when testing create-time paths.
- `ToolContext` is a FROZEN dataclass — build a new one with `file_kind=…`, never assign.
- The producer handler reads `data = await state.get_data()` BEFORE the file branch, so a
  value stashed inside that branch must be carried in a LOCAL, not re-read from `data`.
- Adding a property to `_RESPONSE_SCHEMA` reddens
  `tests/apps/doctor/test_brain_contract.py` (every schema arg must be named in the brain
  text). Brains are polygon-only, so the two composed-* args sit in a documented
  SHRINK-ONLY `_BRAIN_PENDING_ARGS` set — each name leaves it when the polygon teaches it.
- `TelegramRetryAfter` stays GroupSender's alone; `TelegramEntityTooLarge` subclasses
  `TelegramNetworkError` and must NOT retry (the predicate handles both).
- Root conftest runs `stamina.set_testing(active=True)` → retry tests wrap themselves in
  `with stamina.set_testing(True, attempts=3):`.

## NOT DONE / residual (mandatory)
- **T13 — the `.claude/rules/architecture.md` invariant line. DEFERRED by the owner this
  session** (🔴 owner-click). Governance conflict: `selfheal.md`'s doors table calls rules
  OPEN (rules-gate live), but the circuit breaker reads `doors=closed` («as if every door
  were shut») and `process.md` calls `.claude/rules/*` READ-ONLY for the cycle without
  explicit sign-off. Its three guard tests are GREEN (8 tests:
  `tests/apps/doctor/services/test_board_service_idempotent.py`,
  `tests/apps/doctor/services/test_board_service_rebuild_resume.py`,
  `tests/apps/lab/services/test_send_service_resume.py`). Ready-to-apply diff — append to
  `.claude/rules/architecture.md`:
  ```markdown
  - **Idempotent multi-step posting** — every multi-step Telegram posting flow persists each surface step's message ids AS IT POSTS and, on retry, re-sends ONLY the not-yet-posted part; created topics are bound to their entity BEFORE heavy posting. A retry must never duplicate an already-posted surface (guards: `tests/apps/doctor/services/test_board_service_idempotent.py`, `tests/apps/doctor/services/test_board_service_rebuild_resume.py`, `tests/apps/lab/services/test_send_service_resume.py`).
  ```
  The rules-gate hook would ACCEPT it (the promise line cites existing guard files), so the
  only blocker is the doors state — the owner's call, not the machine's.
- **F2-21 residual:** `apps/doctor/features/dialog/handlers.py:789` builds `BrainTurnDeps`
  for the ✅ CONFIRM path WITHOUT `group_sender` — the handler is at the handlers.md §2
  five-dep cap AND at its `container.get` shrink-only pin, so neither wiring route is open
  there. That path runs `silent_failure=True`, so its only group send is the rare «saved
  but the screen is stale» fallback, still raw. NOT a regression (it is today's
  behaviour), but F2-21 is not 100% closed until it is wired. Natural slot: fix-4.
- **Doctor fallback string RENDER** — fix-4 by design (plan clarify 5); no interim stub
  exists and none should be added.
- **T8's predicted red state never occurred** — the new mock validator reddened ZERO
  existing tests, because no test ever drove a photo id into a document album through the
  mock. The bug was reachable only in production. The proving RED is the new unit set.
- **Pre-existing ruff debt (not mine, not fixed):** 17 findings across 14 test files
  (`tests/apps/potential/**`, `tests/apps/call_bot/**`, `tests/test_hook_wiring_drift.py`)
  — untouched by this phase; visible to `/lint` at Post-work.
- selfheal observations journaled this session: **0**. The doors are closed, so nothing
  was queued; the one estate defect found (dry SKILL §4 promised «≤300 lines» while the
  binding house cap is 250) was repaired in-line through the OPEN skills door and recorded
  in `fbb4d0f2`.

## Self-review (mandatory)
- **MISSED:** I discovered the three repo gates one red at a time (dry card → house cap →
  size ratchet → container.get pin), each costing a stop-and-repair mid-task. A single
  `pytest tests/tooling/ tests/test_skill_size_drift.py tests/test_rule_guards_drift.py`
  dry-run after the FIRST new file would have surfaced all of them at once. Concrete
  habit for fix-2: run that trio immediately after creating any new module.
- **DID TWICE:** regenerated the dry symbol shards after nearly every task instead of once
  per commit batch — ~10 redundant runs. The shards only matter at commit time.
- **SIMPLER:** T16's belt logic ended up in two places conceptually (the doctor's
  `_composed_summary` and the lab's inline mutate check). They are genuinely different
  (one refuses a tool call, one refuses inside a snapshot transaction), so I did not
  merge them — but if fix-3 adds a THIRD composed-text belt, the rule of three applies and
  it should become one shared helper.
- **TIME LEAK:** the T5 confirm-path dead end cost the most — I wired `container.get`,
  hit the ratchet, then had to unwind. Checking the two caps BEFORE writing the wiring
  would have gone straight to the honest answer.

## NEXT
Post-work — invoke `dev-post-work` → run the sequential quality gate over
`git diff 7f37d45b..fd64a39e`, then delete plan + hand-off + backlog row and seed fix-2.

## OUT of scope
- Phases fix-2..fix-5 (their rows sit in the backlog; each starts at its own Plan).
- Any `ai/**` brain edit (polygon-only; the case bank is the carrier — T21 wrote THERE).
- `.claude/rules/*` while `doors=closed` (T13 above).
- The Sonnet→Opus builder switch (F2-17 — Conveyor-5 bake-off validates it).
- F2-69's six deferred topics; Conveyor-3/4 mechanics.
