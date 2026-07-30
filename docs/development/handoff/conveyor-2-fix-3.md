# Hand-off — conveyor-2-fix-3

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-3".
**Design:** `docs/development/plans/2026-07-30-conveyor-2-fix-3-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-07-30-conveyor-2-fix-3-plan.md` (the 21-task execution route,
now carrying two **Execute amendments** blocks — T1 and T8 — that correct the plan against reality).

## Checklist
- [x] Design · commit `b9fdd3cf0`
- [x] Plan · commit `b9adbad27`
- [ ] Execute · session A (T1–T9) DONE, checkpoint `c112da801`; session B (T10–T21) OPEN
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Twenty live-acceptance fixes of 2026-07-30 (items a–t): deterministic MRZ validation at read
time, the staged-code confirm (no model in the ✅ press path), a two-way instant-mirror bus,
list↔card accordion parity + date parity, the type-aware file sender, the lab-board
progress-bar redesign, General-topic lockdown, and six brain-text amendments (C32–C35 family).

## LOCKED decisions
- Item (f) mechanism = STAGED TOOL CALLS (design §2 matrix, A=460): tools validate + stage on
  the compose turn; ✅ executes staged payloads in a CODE-pinned precedence order; staging is
  OPT-IN per tool (`_stage_or_refuse` — an undeclared tool still hard-refuses); the weekday
  seatbelt reads the STAGED date, not `[[FACTS:]]` — never re-litigate toward payload-in-marker.
  **SHIPPED in T2/T3.**
- Dates (owner in-session 2026-07-30): COLLECTED = collection-finished day · CANCELLED = cancel
  day · NO_SHOW = missed appointment date · ARRIVED = came day (derived from `lab_events`, no
  migration). **Still owed — T11.**
- No-send lab ask REFUSES until dispatched (owner in-session) — the General escape is dead (T18).
- The lab General-DIALOG arm (general observer, `_run_general_relay`, general confirm) is
  DELETED with item (t) — owner approved this scope extension explicitly.
- `outcome_mismatch_banner` is deleted with NOTHING user-facing in its place (owner: error topic
  only; the card line is the manager's signal). **SHIPPED in T4.**
- Doctor surfaces are OUT of the mirror scope (owner: «врачей не трогай вообще»). Held: `git
  diff apps/doctor` is EMPTY across T8+T9. The doctor SINK (`apps/potential/adapters/
  doctor_sink.py`) does fire the manager-screen push — that is the potential side of the fold,
  which the design's §4.8 lists, not a doctor surface.
- One phase, no sub-phase split (fix-1..6 precedent); Execute runs in TWO sessions with the
  plan's CHECKPOINT after Task 9 (session A = T1–T9, session B = T10–T21).
- Brain deltas are written VERBATIM in design §4.1/4.6/4.7/4.11/4.14/4.15/4.19 — re-show them to
  the owner in chat and get his go BEFORE Task 19 applies them (fix-6 precedent), do not
  re-draft.
- Plan-stage additions (never re-litigate): `confirm_turn` STAYS in `libs/flows/brain_dialog.py`
  (doctor press consumer) · the mirror hooks ALL THREE candidate_events write paths ·
  skip_push = ContextVar · sync/background press split and the precedence map are CODE-pinned ·
  `LabDispatcher.deliver` narrows to a required `send_id` (T18, still owed).
- **Execute-stage additions (session A, all recorded in the plan's amendment blocks):**
  `ProducerConfirmDeps` keeps `process_manager` — plan Clarify 9 was wrong, the weekday seatbelt
  is a real model turn on the press · the file sender types its transport as its OWN
  `FileSendApi` port (a video may carry a keyboard; `GroupApi` cannot express the degrade) ·
  the mirror repaints the MAIN CARD only (the live screen values are `{main, card, submenu}` and
  `submenu` is shared by both tracks) · `MirrorProvider` depends on the CONTAINER alone.

## SCOPE of next step
Execute session B: plan Tasks 10–21 in order (T13/T14/T15/T17 are [P]) —
program-switch gate + announced rebuild → date parity (+ `timezone.md` rows in the SAME commit
+ the zero-context wording reader) → lab-board 3-zone progress bar → list↔card accordion
parity → program_switched visible reason → single-edit drift-lock → instant topic creation →
instruction-message deletion → General is board-only → **the brain batch (T19: owner re-show
FIRST)** → knowledge sync (T20) → the final gate (T21, which also writes `NEXT: Post-work`).
Every task: failing test first, full `pytest tests/` green before its commit.

## READ-FIRST
1. The plan — in FULL, including BOTH `**Execute amendments**` blocks (Task 1 and Task 8). They
   are the corrected truth where the plan and the code disagreed.
2. `docs/development/plans/…-design.md` §4.9–§4.20 — session B's items; the plan cites, the
   design explains WHY.
3. `git log --oneline 0f1305d80..HEAD` — nine commits, one per finished task, each carrying its
   own evidence line. That log is the resume point: NEVER redo T1–T9.
4. Plan §Clarify log — 16 closed decisions; if reality contradicts one, STOP and re-check the
   cited line before improvising (that is exactly how the two amendment blocks were born).

## GOTCHAS
- **The staged-press world is live.** `on_confirm` no longer runs a model turn: it reads
  `staged_actions` from FSM, executes `PRODUCER_TOOL_RUNNERS[tool]` in `PRESS_PRECEDENCE` order,
  and closes the dialog with `leave_claude_surface(..., capture_outcome=CONFIRMED)`. Any session-B
  test that wants a press must SEED `staged_actions` — an empty list takes the «session stale»
  arm by design.
- `tests/mock_server/client.py::_drain_potential_renders` now drains `drain_pending_press_
  deliveries` + `drain_pending_mirror_pushes`. A background press delivery only runs INSIDE a
  `patch.dict(PRODUCER_TOOL_RUNNERS, …)` block — drain before the patch exits or the real tool
  runs (cost me one confusing RED in T3).
- `tests/test_brain_rules_drift.py:33` still pins the 3-key `[[FACTS:]]` line — it goes RED the
  moment T19 applies the 8-producer delta; re-pin in the SAME task, never before.
- Migration counts are now `applied == 51` (`tests/libs/test_migrate_fresh_db.py:77`) —
  potential/005 and lab/011 both landed in session A.
- **dishka binds ONE factory per type.** A protocol already bound at REQUEST through a repo's
  `AnyOf` CANNOT also be bound at APP — the REQUEST binding wins and the APP lookup fails at
  GRAPH BUILD (proven by a run probe, T8). That is why `contact.py` splits `ContactByIdReader` /
  `ContactByIdAnyReader`. If session B needs an APP-scope slice of a REQUEST-bound protocol, it
  needs a NEW key, not a second `@provide`.
- Ten partial test containers now list `MirrorProvider()`. A NEW container that assembles
  `LabSinkProvider` / `DoctorSinkProvider` / `CandidateEventsProvider` needs it too — it depends
  on the container alone, so it can never break a graph.
- `apps/potential/services/mirror.py` imports the card renderer INSIDE `_push` — a module-level
  import closes a cycle through `producer_dialog`. Keep it local.
- `apps/doctor/services/relay_executor.py:293` passes `send_id=None` for a round-less case —
  T18's `deliver` narrowing must land WITH the kept-pending refusal there or doctor→lab relays
  crash.
- `LabSend.appointment_date` is NULLABLE — the (j) NO_SHOW arm needs the `closed_at` fallback.
- `SendService._rename_topic` was extracted in T9 (out of `mark_came`) and is now shared with
  `repaint_identity`; T12's board-layout work must keep both callers in mind.
- The instruction-message sweep has a PROD half at deploy — T17 adds it to the deploy notes
  here; do not forget it at merge time.
- `deliver`'s native reply-to-anchor quote degrades when the background anchor has not landed
  yet (T16) — the rebuilt-topic branch (`board_service.py:136`) is the precedent.
- `timezone.md` gains its came/collected rows IN THE SAME T11 commit (keep-in-sync mandate) +
  the zero-context wording-reader dispatch (rules door contract).
- No new `waiting_*` state anywhere — the staged confirm reuses BrainDialogSG (held in T3).
- `post_card_photo` (lab) now takes a REQUIRED `photo_source` keyword — a new call site must
  pass one (`None` is legal and simply skips the re-upload).
- The dry gates run on EVERY commit: a new public symbol needs a first-line docstring, a new
  `libs/` module needs a card, and `uv run python -m tooling.dry.symbols.build_symbols` must be
  re-run + committed. Budget ~1 min per task for it.

## NOT DONE / residual (mandatory)
- **Session B's twelve tasks (T10–T21) are untouched** — including the brain batch, the docs
  knowledge-sync and the final gate. `docs/system/apps/potential/*` still describes the RETIRED
  confirm machinery (producer-dialog.md, logging-events.md, db-schema.md's
  `unfinished_confirms` section): that is T20's job, sequenced there by the plan, not an
  oversight.
- The mirror repaints the MAIN CARD only. A manager sitting on a sub-card (`current_screen ==
  "submenu"`) gets no push, because both tracks write that one value and a repaint could show
  her the other track's screen. Extending it needs a per-track screen value first — carried as
  an owner-report 🔵 row.
- Two residual crash sites of the T1 class stay allowlisted, both needing a byte source their
  layer does not hold: `apps/doctor/features/board/card_ops.py` degrades a document-typed
  passport to a document post (no crash, no photo look) and `libs/flows/brain_dialog.py::
  _send_photo` still sends a `[[PHOTO:]]` id as a photo (its DM branch has no thread id, so the
  group-shaped `send_file` does not fit).
- `MirrorEventWriter.append_on_conn` fires the push INSIDE the caller's transaction — the
  repaint may read pre-commit state and be corrected by the next event. Documented at the call
  site; a transactional hook would need a `commit` callback the repo does not expose.
- No E2E test proves the lab→manager repaint through the real mock server; the mirror is
  covered by 15 unit tests (service arms, writer hook, sink hook, lab arm) plus the graph tests.
  A scenario-level proof belongs with T21 or Post-work.
- selfheal journal: 0 observations this session (honest zero — no estate defect tripped; the
  four plan corrections went into the PLAN, which is the cycle's own artifact, not the estate's).

## Self-review (mandatory)
- **What I did twice:** the mirror's DI shape was built twice — the first version injected an
  APP-scope card fetcher and broke ten partial test graphs before I discovered the one-factory-
  per-type rule. Cheap lesson, expensive minutes: for ANY new APP-scope service, probe the key
  resolution with a 20-line dishka script BEFORE wiring providers. Repair candidate: that rule
  belongs in `.claude/rules/dependency-injection.md` §11, whose current wording («Same Protocol
  at two scopes is allowed») is true only for DIFFERENT keys and reads as a blanket permission.
- **What I missed first time:** T1's guard test found 11 hardcoded send sites where the plan
  predicted one. Enumerating them BEFORE writing the module would have shaped `send_file`'s
  signature in one pass instead of two (the `reply_parameters` thread-through was retrofitted
  after the doctor card site turned up).
- **Where time leaked:** the shard regeneration + docstring gates fired on five of nine commits.
  Running `uv run python -m tooling.dry.symbols.build_symbols` as the LAST step before every
  commit (instead of after the suite goes red) would have saved ~6 test cycles.
- **What could be simpler:** `_press_mirror_guard` existed for one task as a `nullcontext`
  placeholder purely because the plan split T3 and T8. Shipping T8's ContextVar first would have
  removed a temporary abstraction — a plan-ordering note, not a code defect.

## NEXT
Execute (session B) — invoke `dev-execute` → plan Tasks 10–21, then the T21 gate writes
`NEXT: Post-work`.

## OUT of scope
Doctor-surface mirroring; archive/trash/обзвон gating; conveyor-5 polygon items (bake-off,
relay-drop, latency); the per-performer question render row (own backlog row); the WAITING_*
stranded-button catch-all (pre-deploy list); the group (doctor/lab) confirm press mechanics —
already code-executed, untouched; `confirm_turn`/`_confirm_turn_body` in `libs/flows/
brain_dialog.py` (doctor's engine — only the producer callers died, in T4).
