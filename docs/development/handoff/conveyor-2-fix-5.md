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
- [ ] Execute · **IN PROGRESS — 10 of 17 tasks done.** T1 `18ffc12a` + T1b `02830bce` ·
  T2 `62542f6b` + owner-ruling follow-up `6fd03e14` · T3 `616c57e5` · T4 `c3f2b268` ·
  T5 `a185109d` · T6 `d46a8d06` · T7 `ebade8a9` · T8 `5fdaf099` · T9 `85c58b00` ·
  T15 `bc8bae17`. **REMAINING: T10 · T11 · T12 · T13 · T14 · T16 · T17.**
  Every task's decisions live in its own commit message — read
  `git log --oneline 16daf81b~1..` and then the FULL message of any task you touch.
  The commit messages are the durable record; this file is the map.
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
- **T6b — OWNER RULING 2026-07-27, do it, do NOT re-ask.** The DM standard applies to BOTH
  writing surfaces, identically. I had flagged the older confirm card as an open question; the
  owner's answer: «в чем проблема везде убрать и писать… кнопки с предыдущего сообщения
  убираются — в чем проблема везде одинаково?» So `apps/potential/flows/text_input_cli.py`
  gets the same treatment as the brain dialog:
  1. the confirm-card state (`waiting_llm_review`) stops BLOCKING typed content — today its
     `ContentRule` answers «используйте кнопки меню»;
  2. text typed there is fed back through `start_cli_normalization` as the CORRECTION and the
     card re-renders (the mechanism `producer_dialog` already runs);
  3. the previous card's keyboard is stripped so two live button sets never coexist
     (`brain_dialog._feed_input_body`'s strip-then-think is the precedent);
  4. only then does ✏️ leave `_edit_btn` / its keyboards — and `FlowPrompts.edit_label()` plus
     the parent `on_edit` handler retire with their last caller.
  Watch out: `tests/libs/middleware/test_content_filter_drift.py` walks every `waiting_*` state
  and asserts a registered rule — changing this state's rule means updating that drift-lock in
  the SAME task, with the reason in its docstring. Size: comparable to one plan task; schedule
  it beside T10.

## SCOPE of next step (Execute, resuming)
**T10 → T11 → T12/T13/T16 (any order) → T14; then T17 knowledge sync LAST.** T15 is already
done (it needed nothing from T14 — see its commit). Each task: TDD, its own commit, full
`.venv/bin/pytest tests/` green before the commit.

Start with **T10** — it is the phase's largest remaining piece (the two-histories question
model: a per-PERFORMER anchor in `compute_question_state`, the История А/Б discriminator, the
host-line accordion injection, the growing day counter, removing the 💬 unread machinery, and
re-scoping the MCP one-open-question belt to per-performer). T11 and T12 both build on it.

### What the finished tasks changed that T10–T17 must build on
- `handlers/confirm_flow.py` — the three shared confirm-flow bodies (T1).
- `_build_stop_grid` + `STOP_BLOCKED_ACTIONS` + `_full_stop_popup` — the door machine (T2).
- `services/track_state/age_pin.py` + `compute_program_age_block(pin=…)` (T3).
- `analyses_owes_reason` read by both analysis-button sites (T4).
- `BrainDialogSG.normalizing` accepts CANCEL; `SessionRoute.placeholder_markup` keeps ◀ on the
  thinking placeholder (T5).
- `build_confirm_keyboard` / `build_question_keyboard`; no ✏️ anywhere in the brain dialog (T6).
- `reason_flags.reason_is_important` + `reason_important` on Analyses/Doctor1st states (T7).
- **`track_b_stage_view.py` has NO line builders left** — `build_b_winner_line` delegates to the
  CARD builders (T9). Any new list rendering MUST go through the card builders too; the parity
  drift-lock `test_accordion_parity_drift.py` reds otherwise.
- The queen sweep has no kind filter and the rare chain is gone (T15).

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
- **7 of 17 tasks are NOT done: T10 · T11 · T12 · T13 · T14 · T16 · T17.** None was started, so
  no half-finished edits exist — the tree is clean and every committed task is independently
  green. The session stopped on context budget, not on a blocker.
- **T8's F2-41 parity half moved into T9** (stated in both commits): writing the drift-lock
  before the twins were deleted would have meant committing a red test. It landed WITH the
  deletion that makes it true — `test_accordion_parity_drift.py`.
- **T15 landed before T14** (the plan orders it after). They share a file but not a line; T15
  needed nothing from the retirement. T14 still owes the donor-try deletion.
- **T6 did NOT touch `apps/potential/flows/text_input_cli.py` — and the owner has since RULED
  that it must.** See LOCKED → «T6b» below: this is now scheduled work, not an open question.
  F2-37 §5 (the ❓ icon) separately has no code affordance in the brain dialog: the icon is
  brain-written, so it retires at fix-6. Stated in T6's commit.
- **The three guarded confirm flows keep their private copies** (T1b) — backlog `### dry` row.
- **`sub_track_b_menu.py` needed no T2 change**: it has no full-stop collapse arm, so "the
  medicine menu follows the same law" was already true. Verified by grep, not assumed.
- **Journaled to the selfheal DB this session: 1** — repair **183** (guard-gap: the Plan-stage
  Self-verify gate did not fire for `f38210cc`).
- `/lint`, `/audit`, `/test-quality` were NOT run — they belong to Post-work. Per-task lint was
  `.venv/bin/ruff check` + `ruff format --check` + `mypy` on the changed files only.
- **RESOLVED since the last hand-off** (do not re-raise): the two 🟡 questions T2 left open were
  decided by the owner in chat 2026-07-27 («делай это») and shipped in `6fd03e14` — the authored
  door texts are wired (`popup_age_stop` retired with its last caller) and the AGE_STOP
  Передать guard now answers with a toast instead of a modal alert.

## Self-review (mandatory)
- **What I missed at first:** two guards I wrote did not actually bite, and only a MUTATION
  found it. In T3 I wrote `age_pin.py` before its test (a TDD ordering slip); in T5 my first
  F2-44 test exercised `_open_placeholder` directly, so deleting the WIRING left it green. Both
  were repaired — mutations now on record in those commits, plus a second T5 test that pins the
  call site. The habit: after writing a guard for code that already exists, DELETE the fix and
  watch the test fail. It costs one minute and it caught a hole twice today.
- **What I did twice:** ran the full suite, found the symbols shard stale, ran it again — in
  T2, T3 and T4. `build_symbols` belongs BEFORE the suite in any task that adds a public
  symbol; from T7 on I did that and the loop disappeared.
- **What could be simpler:** the behaviour-inversion work. Twenty-odd tests across T2/T6/T7/T8/
  T9/T15 pinned superseded behaviour, and each needed the same three-part edit (rename, invert,
  cite the supersession). A tiny helper convention — e.g. a `# SUPERSEDED-BY: F2-xx` marker the
  reviewer can grep — would make the sweep mechanical instead of manual. Proposed nowhere yet.
- **Where time leaked:** T1's proof burden (the plan asked for `/prove-pure-move` on a
  de-duplication, which cannot work — a rule «de-dup proves purity by SET comparison, moves by
  MULTISET» would have made it mechanical), the plan-commit gate (repair 183), and the `| tail`
  pipe that made a broken baseline look green. All three are in GOTCHAS now, so the next
  session pays nothing for them.

## NEXT
Execute (resuming) — invoke `dev-execute` → continue
`docs/development/plans/2026-07-24-conveyor-2-fix-5-plan.md` at **T10**, then T11 → T12/T13/T16
→ T14 → **T17 last**. T1–T9 and T15 are DONE and committed; do not redo them
(`git log --oneline 16daf81b~1..`). Suite baseline to beat: **8039 passed, 4 skipped,
1 xfailed**.

## OUT of scope
Any `ai/**` brain edit (fix-6 + the Conveyor-5 polygon) · fix-6's case-bank application · the
«досдача»/re-take MECHANICS (Conveyors 3–4) · the Sonnet→Opus builder switch (F2-17,
Conveyor-5) · migrating potential-pipeline cards onto `libs.telegram.board_card` (recorded
non-reuse verdict) · the pre-existing repo-wide ruff/format debt · any deploy or merge to `main`.
