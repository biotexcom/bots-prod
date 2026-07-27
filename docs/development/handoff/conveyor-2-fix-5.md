# Hand-off — conveyor-2-fix-5 (manager card & four cases)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-5".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (§4.0 standards ·
§4.5 fix-5 detail — TWO Execute tracks · §4.6 reconciliation · §4.7 riders R1–R3 — ONE design
serves all phases; fix-6 §4.5b is NEXT-next).
**Plan:** `docs/development/plans/2026-07-24-conveyor-2-fix-5-plan.md` (17 tasks; T1 AMENDED at
Execute — commit `16daf81b`).

## Checklist
- [x] Design · commit `4890f272` — landed by the PARALLEL owner session (2026-07-26/27, range
  `9440015e..4890f272`), NOT by a cycle Design session.
- [x] Plan · commit `f38210cc`
- [ ] Execute · **IN PROGRESS — 7 of 17 tasks done.** T1 `18ffc12a` + T1b `02830bce` ·
  T2 `62542f6b` + owner-ruling follow-up `6fd03e14` · T3 `616c57e5` · T4 `c3f2b268` ·
  T5 `a185109d` · T6 `d46a8d06` · T7 `ebade8a9`. Resume at **T8**.
  Every task's decisions live in its own commit message — read
  `git log --oneline 16daf81b~1..` and then the full message of any task you touch.
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
fix-5 «manager card & four cases» — the manager-side card machine and DM surfaces, CODE ONLY
(brains untouched until fix-6): buttons never removed (red + toast, F2-65 door machine) · age
pinned at process entry · DM buttons ✅/◀ + always-writable (F2-37) · cancel while thinking ·
accordion parity + drift · bold verdict labels · blue-state list audit · F2-68 cases 1/3/4 +
the question accordion model (accordion-first, doctor AND lab) · the universal line law (a
row shows ONLY the current state) · role separation EXPLICIT: the ф6 donor-try node retires
(`record_donor_answer`/`EventDonorTrySink` — the brain-dialog half moves to fix-6), forwards
carry ALL cycle submissions (`donor_slice` retires), the queen sweep fires after ANY verdict
incl. `preliminary_approved`, scout asks carry her analyses when they exist.

## LOCKED decisions (inherited — never re-litigate)
- 5+1 phases · ONE design; brains change ONLY at fix-6 (§4.5b) and the Conveyor-5 polygon
  (case-bank carrier: `docs/development/conveyor-5-brain-case-bank.md`). Riders R1–R3.
- `_both_doctors_flight` retires HERE — **only the RARE CHAIN, not the both-approved gate**
  (clarify C2; F2-68 case-4 п.6 keeps the gate). T15.
- fix-4 shipped mechanisms fix-5 builds on: the shared `board_card` layout core, the F2-62
  twin-recreate, `preliminary_approved` (F2-67), the F2-68 case-2 nine-state glyph grammar
  (owner-pinned — do not add glyphs). The bare-🧪 topic-title collision is ACCEPTED (owner
  2026-07-27, «оставляем как есть») — never re-raise it.
- Stage-model policy (`agent-models.md`): Plan/Execute Opus 5 + xhigh · Post-work Fable. Fast
  mode is GONE from the policy (`0fb8ae06`) — do not re-introduce it.
- Plan decisions the executor inherits (full reasoning in the plan's clarify log §2): the
  blue-state audit covers doctor-1 / doctor-2 / analyses — treatment does NOT diverge · the
  one-open-question belt becomes per-PERFORMER · F2-37 is DM-only, groups keep fix-2 · the
  full-stop keyboard converges onto the SHIPPED `AGE_STOP` layout.

### DECIDED THIS SESSION (T1–T4) — inherit, do not silently revert
- **T1 shape (plan amended, `16daf81b`).** The sketched `ConfirmFlowSpec` +
  `create_confirm_flow_router(spec)` is IMPOSSIBLE: each flow's stage-2 save injects a different
  Dishka service and handler annotations are static, so one registrar could only reach them via
  `container.get()` in business code (DI §5 forbids). Shipped instead:
  `handlers/confirm_flow.py` holding the three measured duplicate BODIES —
  `cancel_stage1_to_subcard`, `cancel_stage2_to_subcard`, `confirm_stage1_to_calendar`
  (+ `CalendarHandoff`, `SubCardRender`, and three `render_sub_*` adapters). Every flow keeps
  its own decorators, `@inject` signature and registration order.
- **T1 purity instrument.** `/prove-pure-move` CANNOT prove a de-duplication (it compares a line
  MULTISET; 7 copies legitimately vanish). Replaced by: suite green with zero test edits + a
  SET-level `LC_ALL=C sort -u` comparison + a per-flow difference table in the commit message.
- **T1b scope (owner call in chat).** The family was ~17 files wide, not 8. Five siblings
  migrated fully, `other_text_flow` partially (confirm only), and **three deliberately NOT
  migrated** — `donor_verdict_rejected_flow`, `treatment_cancel_flow`, `verdict_rejected_flow`
  carry real extra guards (stage-1 CONFIRM re-reads the card and refuses on `prev is None`
  stashing `previous_event_id`; both CANCELs warn + `state.clear()` on missing FSM). Converting
  them would silently DROP those guards. Recorded as a `### dry` backlog row.
- **T2 vs C10.** C10 ordered "restore the red arms" in `_action_btn_style`,
  `_compute_other_style`, `compute_track_b_btn_style`. Under the plan's own "converge onto the
  AGE_STOP layout" a stopped card never reaches those helpers (`_build_stop_grid` returns
  first), so red arms there would be DEAD code. Their false f9 comments were rewritten instead.
- **T2 toast texts.** Only `popup_door_doctor_refused` is wired. `popup_door_age_surrogate` and
  `popup_door_full_stop` were NOT added — the surrogate-age door IS AGE_STOP (whose shipped
  toast names the ACTUAL age) and the no-words full stop keeps «Врач отказал — девушку можно
  только в архив». Both shipped lines say MORE. **Open owner question** (🟡 in the session
  report): wire the authored wording, or keep the shipped one?
- **T3.** `card_data.py` gained NO `age_pin` field (the single `card_service` call already gives
  "computed once"; nothing reads `pinned_on`/`anchor_event_id`). `donor_try_sink.py`'s
  age-block call site is deliberately unwired — **T14 deletes that module**.
- **T4.** The plan's placeholder reason code `MANAGER_CANCELLED` does not exist — the real
  member is `ReasonCode.NO_SHOW` (`models/enums.py:174`).

## SCOPE of next step (Execute, resuming)
**T5 → T17**, in the plan's §4 graph order: Track A T5/T6/T7 (any order) → T8 parity → T9 the
line law; then Track B T10 → T11 → T12/T13/T16 (any order) → T14 → T15; **T17 knowledge sync
LAST**. Each task: TDD, its own commit, full `pytest tests/` green before the commit.

## READ-FIRST
1. `docs/development/plans/2026-07-24-conveyor-2-fix-5-plan.md` §0 (context briefing, the
   two-render-worlds map, the exact limits) and §1 (norms) — BEFORE any task. T1's section
   carries the Execute amendment note.
2. Design §4.5 + §4.6 — §4.6 decides every conflict between ledger entries.
3. The plan's §3 RED evidence — the live proof of the phase's headline defect and the shape
   T9's first fixture must reproduce.
4. `.claude/rules/handlers-potential.md` §33/§34 (flow-cancel + `StateFilter`) — T5 rides it and
   it is source-grep drift-locked.
5. `apps/potential/features/potential_pipeline/handlers/confirm_flow.py` — T1's product; T7's
   write path runs through it.

## GOTCHAS
### Session mechanics (cost time this session — do not rediscover)
- **`pytest` is NOT on PATH.** Run `.venv/bin/pytest tests/` (or `uv run pytest`). A plain
  `pytest` fails with `timeout: failed to execute process`.
- **Never pipe a proving command.** `… | tail` reports the PIPE's exit code — a failed baseline
  run looked green for exactly that reason. Redirect to a file, echo `$?`, then read the file.
- **Plan-file commits are gated on a heading.** `.claude/hooks/require-selfverify.sh` greps
  `^## Self-verify`; the plan carried `## 11. Self-verify (…)`, which the matcher cannot see, so
  the gate never fired at Plan and first fired at Execute. Fixed to
  `## Self-verify (gate — Plan) — §11`; journaled as selfheal repair **183** (the deeper hole —
  a Plan gate bypassable from a worktree — is a CLOSED door, owner's button).
- **`git add` and `git commit` must be SEPARATE Bash calls** — a combined `add && commit` is
  blocked by the same hook.
- **After adding any public symbol** run `.venv/bin/python -m tooling.dry.symbols.build_symbols`
  or `tests/tooling/dry/test_build_symbols.py` goes red.
- **`tooling/dry/check.sh` STAGES generated artifacts** (its step 8 `git add`s the registry,
  baselines, symbol shards, FEATURES.md and `probe/kpi.json`). Anything already dirty is then
  swept into your NEXT commit — that is how a pre-existing `probe/kpi.json` drift landed in
  `16daf81b` this session (harmless: the probe counters it carries are ones this session really
  moved). Check `git status` after running the gate, before committing.

### Code traps
- `card_ops.edit_card_caption` returns True on a benign «message is not modified» — callers must
  NOT re-add a lost-twin recreate on that path (fix-4 post-work; tests pin it).
- Each `_recreate_copy`/`_recreate_card` degrades on its OWN (Telegram + asyncpg); the lab binds
  the fresh id BEFORE pinning. Do not "simplify" the guards away.
- **`test_no_hardcoded_action_icons` greps PROSE, not just code** — hit live in T4. Naming a
  button icon inside a docstring reds it. Workaround: spell the icon in words and say why
  inline. Same class as `test_clock_freeze_drift`. Selfheal repair 179 owns the real fix.
- Rule-guard tests that read git state false-fire in WORKTREES — only a main-checkout run is a
  verdict (`dev-post-work` step-6 rule).
- `ruff format` on whole directories reformats inherited debt — format only files you changed.
  `ruff check` over `apps/potential tests/apps/potential` also surfaces PRE-EXISTING E501/PLR0913
  debt in files you never touched; lint the changed files only.
- `PotentialCardData` is NOT pydantic — it has no `model_copy`. Build a fresh fixture instead.
- **NEW (Plan, still open):** `tests/.../render/test_list_line_matches_priority_group.py` is a
  FALSE GREEN — its fixtures carry `scheduled_date` (pre-conveyor shape) while the F2-24 defect
  is live. T9 step 2 must turn it red BEFORE the fix.
- **NEW (Plan, still open):** `render/formatting.py:170` uses `build_treatment_active_line` in
  the treatment-DEMOTION arm, not the winner path. T9 step 4 enumerates it.
- **NEW (Plan, still open):** `libs/llm/mcp/registry.py:192` owns `all_tools`, not
  `apps/doctor/mcp_tools.py` (the T14 retirement test imports from there).
- **NEW (Plan, still open):** the dev window between fix-5 and fix-6 runs NEW code with OLD
  brain texts — the doctor-1 brain will still name the deleted `record_donor_answer`. Design
  §4.5b declares this acceptable and dev-only. Do NOT patch the brain here.
- **The DRY ratchet carries 9 waived fingerprints from T1b** (`tooling/dry/baseline.json`, each
  with a `waived:` reason): 8 are IMPORT-BLOCK clones the de-duplication itself created, 1 is the
  helper matching `other_text_flow`'s deliberately unmigrated stage-2 CANCEL. A later task that
  reshapes those imports will diverge them again — rewrite via ratchet hatch (a), never
  `--snapshot`.

## Numbers to compare against (measured this session)
- Suite at session start: **7973 passed, 2 skipped, 1 xfailed** (`.venv/bin/pytest tests/`, 26.8s).
- Suite after T4: **7999 passed, 2 skipped, 1 xfailed**, exit 0.
- DRY gate at session start: **85 clone pairs / 2050 duplicated lines**, 12 rule-of-three
  candidates. After T1b: **61 pairs / 1310 lines**, gate GREEN.
- Size ratchet shrank on its own during T1b: **C901 50 → 38, PLR0915 36 → 24**.

## NOT DONE / residual (mandatory)
- **13 of 17 tasks are NOT done: T5–T17.** The session ran out of context budget after T4, not
  out of work. Nothing about T5–T17 was started, so no half-finished edits exist — the tree is
  clean and every committed task is independently green.
- **T2 left an open owner question** (see LOCKED → T2 toast texts). Until answered, two
  owner-authored strings from design §4.5 are unused. This is a deliberate, stated gap.
- **The three guarded confirm flows keep their private copies** (T1b) — backlog `### dry` row.
- **`sub_track_b_menu.py` needed no T2 change**: it has no full-stop collapse arm, so "the
  medicine menu follows the same law" was already true. Verified by grep, not assumed.
- **An adjacent rule violation was found and NOT fixed** (out of T2's scope): the AGE_STOP
  TRANSFER path answers with `show_alert=True`
  (`tests/…/test_age_stop_guard_behaviour.py::test_age_stop_transfer_pops_and_shows_no_screen`),
  which contradicts norm 4 / `middleware.md` §5 («toasts, never alerts»). Left for a task that
  owns that surface — flagged to the owner.
- **Journaled to the selfheal DB this session: 1** — repair **183** (guard-gap: the Plan-stage
  Self-verify gate did not fire for `f38210cc`).
- `/lint`, `/audit`, `/test-quality` were NOT run — they belong to Post-work. Per-task lint was
  `.venv/bin/ruff check` + `ruff format --check` + `mypy` on the changed files only.

## Self-review (mandatory)
- **What I missed at first:** I wrote `age_pin.py` BEFORE its test (T3) — a TDD ordering slip.
  Repaired honestly rather than hidden: two mutations (drop the cycle reset; swap the business
  date for the UTC date) were run and each turned the suite red, so the green was earned. The
  habit to fix: for a NEW module, write the failing import test first — it costs one minute.
- **What I did twice:** I ran the full suite, then discovered the symbols shard was stale, then
  ran it again — three times across T2/T3/T4. `build_symbols` should run BEFORE the suite in any
  task that adds a public symbol, not after the red.
- **What could be simpler:** T1's proof burden. The plan asked for `/prove-pure-move` on a
  de-duplication, which cannot work; establishing the replacement proof cost the session's first
  hour. A one-line rule — «de-dup proves purity by SET comparison, moves by MULTISET» — would
  have made it mechanical. Proposed nowhere yet; noted here.
- **Where time leaked:** the plan-commit gate (repair 183) blocked a legitimate amendment two
  stages after the defect was introduced, and the `| tail` pipe made a broken baseline look
  green. Both are now written into GOTCHAS so the next session pays nothing.

## NEXT
Execute (resuming) — invoke `dev-execute` → continue
`docs/development/plans/2026-07-24-conveyor-2-fix-5-plan.md` at **T5**, then T6…T17 in the §4
graph order. T1–T4 are DONE and committed; do not redo them (`git log --oneline 16daf81b~1..`).

## OUT of scope
Any `ai/**` brain edit (fix-6 + the Conveyor-5 polygon) · fix-6's case-bank application · the
«досдача»/re-take MECHANICS (Conveyors 3–4) · the Sonnet→Opus builder switch (F2-17,
Conveyor-5) · migrating potential-pipeline cards onto `libs.telegram.board_card` (recorded
non-reuse verdict) · the pre-existing repo-wide ruff/format debt · any deploy or merge to `main`.
