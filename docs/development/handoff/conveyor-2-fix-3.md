# Hand-off — conveyor-2-fix-3

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-3".
**Design:** `docs/development/plans/2026-07-30-conveyor-2-fix-3-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-07-30-conveyor-2-fix-3-plan.md` (the 21-task execution route,
now carrying FIVE **Execute amendments** blocks — T1, T8, T11, T12, T13 — that correct the plan
against reality).

## Checklist
- [x] Design · commit `b9dfdcf0`
- [x] Plan · commit `b9adbad27`
- [ ] Execute · session A (T1–T9) DONE `c112da801`; session B (T10–T18) DONE `ec386dc7c`;
      session C (T19–T21) OPEN — **T19 is BLOCKED on the owner's go**
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Twenty live-acceptance fixes of 2026-07-30 (items a–t): deterministic MRZ validation at read
time, the staged-code confirm (no model in the ✅ press path), a two-way instant-mirror bus,
list↔card accordion parity + date parity, the type-aware file sender, the lab-board
progress-bar redesign, General-topic lockdown, and six brain-text amendments (C32–C35 family).

## LOCKED decisions
- Item (f) mechanism = STAGED TOOL CALLS (design §2 matrix, A=460). **SHIPPED in T2/T3.**
- Dates (owner in-session 2026-07-30): COLLECTED = collection-finished day · CANCELLED = cancel
  day · NO_SHOW = missed appointment date · ARRIVED = came day. **SHIPPED in T11.**
- No-send lab ask REFUSES until dispatched (owner in-session). **SHIPPED in T18.**
- The lab General-DIALOG arm is DELETED with item (t) — owner approved this scope extension.
  **SHIPPED in T18.**
- `outcome_mismatch_banner` deleted with NOTHING user-facing in its place. **SHIPPED in T4.**
- The press says NOTHING to the manager and pages the error topic (owner 2026-07-30, superseding
  design §4.6's two toasts). **SHIPPED in `f1c69d112`.**
- Doctor surfaces are OUT of the mirror scope (owner: «врачей не трогай вообще»). Held through
  session B: the only `apps/doctor` edits are the T18 relay-executor kept-pending arm (the port
  narrowing forced it) and the T17 instruction-post deletion (item s names the doctor board
  explicitly).
- One phase, no sub-phase split; Execute runs in as many sessions as it needs, with the plan's
  task commits as the resume point.
- Brain deltas are written VERBATIM in design §4.1/4.2/4.6/4.7/4.11/4.14/4.15/4.19 — re-show them
  to the owner in chat and get his go BEFORE Task 19 applies them (fix-6 precedent), do not
  re-draft. **STILL OWED — this is the first thing session C does.**
- Plan-stage additions (never re-litigate): `confirm_turn` STAYS in `libs/flows/brain_dialog.py` ·
  the mirror hooks ALL THREE candidate_events write paths · skip_push = ContextVar · sync/background
  press split and the precedence map are CODE-pinned.
- **Execute-stage additions (sessions A+B) — all recorded in the plan's amendment blocks:**
  A1–A6 (T1) · A1–A5 (T8) · B1–B2 (T11: `CardDates`, collected day from the snapshot) ·
  C1–C4 (T12: bar floor, retired layout deleted, tombstone unified, `_has_checklist`) ·
  D1–D3 (T13: the channel switch was a no-op, `retake_labels` cannot be derived).

## SCOPE of next step
Execute session C — three tasks, in order:
1. **T19 brain batch — OWNER GATE FIRST.** The verbatim deltas were shown to the owner in the
   session-B closing message; session C re-checks his answer, then applies design
   §4.1/4.2/4.6/4.7/4.11/4.14/4.15/4.19 VERBATIM to `ai/common/rules/passport-authenticity.md` ·
   `ai/common/rules/dialog-output.md` · `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` ·
   `.../5-reason-quality.md` · `ai/surfaces/potential-normalizer/CLAUDE.md`, plus the §4.7
   sweep duty (grep every ask-site rationale for quotable WHY-clauses) and the drift-lock re-pins
   (`tests/test_brain_rules_drift.py:33`, `tests/apps/lab/test_lab_operator_brain_drift.py`,
   `tests/apps/potential/providers/test_normalizer_brain.py`).
2. **T20 knowledge sync** — the harden-skill templates READ IN FULL first (`spec-template.md` ·
   `user-template.md` · `brain-template.md`), then the docs listed in the plan's T20.
3. **T21 final gate** — full `pytest tests/`, `/lint`, mock-parity check, grep gates, the
   §6 self-audit (`tighten-types` + `try-except`), the retired-behaviour sweep, the ledger,
   and the hand-off flip to `NEXT: Post-work`.

## READ-FIRST
1. The plan — in FULL, including ALL FIVE `**Execute amendments**` blocks (T1, T8, T11, T12,
   T13). They are the corrected truth where the plan and the code disagreed.
2. `git log --oneline 8567e8d42..HEAD` — session B's nine commits, one per finished task, each
   carrying its own evidence line. NEVER redo T10–T18.
3. The design's §4.1/4.2/4.6/4.7/4.11/4.14/4.15/4.19 — T19's verbatim texts live there and are
   copied, never re-drafted.
4. Plan §Clarify log — 16 closed decisions; if reality contradicts one, STOP and re-check the
   cited line before improvising (that is how all five amendment blocks were born).

## GOTCHAS
- **`_page_row` in `lab_send_watchman.py` now takes its re-arm dict as the FIRST argument**
  (T16): the board-card half and the anchor half keep separate page state, so a send pending in
  both cannot mute the other's page. A new sweep half passes its own dict.
- **`open_topic` returns BEFORE the anchor card exists** (T16). Any test that asserts the anchor
  post must `await drain_pending_anchor_tasks()`, and the mocked `repo.get` must return the BOUND
  row on the second read (the background anchor re-reads what the press bound).
- **`card_caption` no longer takes `closed_at`** — it takes `dates: CardDates` (T11). Services
  resolve it once via `card_dates_for(repo, send)`; a render site that forgets it silently falls
  back to the appointment date.
- **The ⬜ glyph is shared** by the progress bar and the checklist (T12) — assert «is the panel
  expanded?» via a line STARTING with «⬜ » / «✅ » (`_has_checklist`), never the bare glyph.
- **`LabDispatcher.deliver` type-requires `send_id: int`** (T18). A new caller with an optional
  send must refuse BEFORE the port, like `_deliver_into_lab_topic` and the doctor relay executor.
- **`AsyncMock(spec=LabRepository)` needs its read methods stubbed** — `came_at`, `closed_at`,
  `read_snapshot`, `manager_pseudonym`. A bare mock returns a MagicMock that only explodes deep
  inside a renderer. This cost time three times in session B (see Self-review).
- `tests/test_brain_rules_drift.py:33` still pins the 3-key `[[FACTS:]]` line — it goes RED the
  moment T19 applies the 8-producer delta; re-pin in the SAME task, never before.
- Migration counts are `applied == 51` (`tests/libs/test_migrate_fresh_db.py:77`) — session B
  added NO migration (T10's program switch and T11's dates both derive from existing rows).
- `apps/potential/services/mirror.py` imports the card renderer INSIDE `_push` — a module-level
  import closes a cycle through `producer_dialog`. Keep it local.
- The dry gates run on EVERY commit: a new public symbol needs a first-line docstring, and
  `uv run python -m tooling.dry.symbols.build_symbols` must be re-run + committed. Budget ~1 min
  per task; run it as the LAST step before `git add`.
- `others/` is GITIGNORED — the T17 sweep script is not in the repo. The prod recipe is in the
  deploy notes below; re-create the script from it (or unpin+delete by hand).

## DEPLOY NOTES (carry to the merge)
- **Instruction-post sweep, prod half (T17).** The code no longer posts them, but the pinned
  instruction message already sits in every prod lab + doctor group. After the merge, run the
  one-time sweep with the PROD env over each group id
  (`SELECT group_id FROM call_bot.lab_partners` + `SELECT tg_group_id FROM call_bot.doctor_groups`):
  unpin + delete the bot's own pinned message in each. Dev was swept 2026-07-30 (lab
  -1004370414350 msg 568, doctors -1004395148425 msg 2326 / -1004349282840 msg 604).
- Nothing else in this phase needs a deploy-time action; the two drop migrations from session A
  apply automatically at startup.

## NOT DONE / residual (mandatory)
- **T19, T20, T21 are untouched.** T19 is blocked on the owner's approval of the verbatim brain
  deltas (LOCKED decision above) — it was shown to him in this session's closing message and his
  answer is what session C acts on.
- `docs/system/apps/potential/*` and `docs/system/apps/lab/*` still describe the RETIRED world in
  places (the confirm machinery, the General Q&A path, the old board caption, the girl-less
  delivery). That is T20's job, sequenced there by the plan, not an oversight. The
  `events-catalog.md` `program_switched` row is the ONE doc already synced (T14).
- **«Сдаёт: …» is deleted, not re-sourced (T13/D3).** Nothing in the data records WHICH analyses
  a re-take covers — the lab send always carries the whole program panel. Naming them again needs
  a record written at compose time; that is an OWNER decision, carried as a 🟡 in the report.
- The mirror still repaints only screens it can name; `SCREEN_DIALOG` is deliberately never
  painted over (shipped `46906b0d6`).
- No E2E proves the lab→manager repaint through the real mock server (unchanged from session A);
  a scenario-level proof belongs with T21 or Post-work.
- `format_candidate_state_lines` (`render/formatting.py`) has NO production caller — tests only
  (T13/D2). Deleting it is a Post-work question, not a render change.
- selfheal journal: 0 observations this session (honest zero — no estate defect tripped; the five
  plan corrections went into the PLAN, which is the cycle's own artifact, not the estate's).

## Self-review (mandatory)
- **What I did twice:** mock-shape friction cost three separate RED-chases —
  `repo.came_at` (T11), `repo.read_snapshot` + `manager_pseudonym` (T12), `repo.get` returning an
  unbound row twice (T16). Each time the production code was right and the bare
  `AsyncMock(spec=LabRepository)` was the liar. Repair candidate: a `make_lab_repo()` factory in
  `tests/apps/lab/conftest.py` whose read methods already answer with real values — the existing
  files hand-stub `closed_at.return_value = None` seven times over, which is the same smell.
- **What I missed first time:** T13's plan step («switch the idle branch to the ListExpandable
  channel») described a fix that was already in place — the real defect was one layer down, in
  what `build_idle_line` READ. Reading the rendered output before the plan's file list would have
  found it in one pass instead of two.
- **Where time leaked:** the symbol-shard regeneration reds the suite AFTER a full run, so five
  of nine commits paid a second 30-second cycle. Running `build_symbols` as a reflex before
  `git add` (it is already in the gotchas) is the cheap fix.
- **What could be simpler:** T18 deleted three separate «General» code paths that all existed
  because ONE input existed. Retiring an input and its consumers in the same task is right; the
  simplification is to grep for the input's SHAPE (thread_id is None) rather than its NAME —
  `runner.py`'s arm carried no «general» in its identifier and would have been missed by a
  name-only sweep.

## NEXT
Execute (session C) — invoke `dev-execute` → T19 (owner gate first) → T20 → T21, then the T21
gate writes `NEXT: Post-work`.

## OUT of scope
Doctor-surface mirroring; archive/trash/обзвон gating; conveyor-5 polygon items; the
per-performer question render row; the WAITING_* stranded-button catch-all; the group
(doctor/lab) confirm press mechanics; `confirm_turn`/`_confirm_turn_body` in
`libs/flows/brain_dialog.py` (doctor's engine).
