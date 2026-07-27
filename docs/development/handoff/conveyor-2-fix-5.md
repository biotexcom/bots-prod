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
- [x] Execute · **ALL 17 tasks DONE.** T1 `18ffc12a`+`02830bce` · T2 `62542f6b`+`6fd03e14` ·
  T3 `616c57e5` · T4 `c3f2b268` · T5 `a185109d` · T6 `d46a8d06` · T6b `26893cf8` ·
  T7 `ebade8a9` · T8 `5fdaf099` · T9 `85c58b00` · T10a `c74b5877` · T10b `c9dde0c5` ·
  T11 `83b9452e`+`fbd7242a` · T12 `1ecc5238` · T13 `26befaa4` · T14 `0063cc2c` · T15 `bc8bae17` ·
  T16 `d106b367` · T17 `f88e7408` · self-audit `34a98570`.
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

## SCOPE of next step (Post-work)
Review, audit, close. The CODE is complete and green — Post-work does NOT write features.

1. **The audit chain** (`process.md` pre-deploy gate): `/lint` → `/test-quality` → `/audit`.
   Execute ran only per-file `ruff check` + `ruff format --check` + `mypy` on changed files, so
   these three are genuinely new information, not a repeat.
2. **Reviewer fan-out** (`/pr-review-toolkit:review-pr` — the ONE place subagents are allowed in
   this cycle) over `git diff 8c831d23..HEAD`. fix-4's fan-out found 3 live bugs + 5
   mutation-proven test holes on a smaller diff; expect real findings here.
3. **Fix every finding**, then re-run the full suite + `tooling/dry/check.sh`.
4. **Close the phase** per `dev-post-work`: delete this hand-off + the plan + the backlog row,
   seed fix-6. The DESIGN (`2026-07-24-conveyor-2-fix-design.md`) SURVIVES — it serves fix-6 too.

### 5. OWNER-DECIDED work Post-work must DO (ruling 2026-07-27, in chat: «на пост ворк»)
**Delete the dead `btn_edit()` templates.** They lost their last caller when ✏️ retired at
T6/T6b. This is a decided cleanup, not an open question — do it in its own commit.

The dead set is EXACTLY these 11, all in `apps/potential/features/potential_pipeline/templates/`
(verified by a class-qualified grep for `<Class>.btn_edit()` across `apps/` + `libs/`, then a
second pass ruling out aliased imports):

| File | Classes |
|---|---|
| `analysis_templates.py` | `AnalysesCancelTemplates` · `VerdictTreatmentTemplates` · `VerdictRejectedTemplates` · `TreatmentProlongTemplates` · `TreatmentCancelTemplates` |
| `period_templates.py` | `PeriodCancelTemplates` · `CokeStopTemplates` |
| `archive_flow.py` | `ArchiveFlowTemplates` |
| `track_c.py` | `OtherFlowTemplates` · `OtherCancelTemplates` |
| `callback_flow.py` | `CallbackFlowTemplates` |

**DO NOT touch these three — they are LIVE:**
- `MainCardTemplates.btn_edit` (`templates/main_card.py:71`) — the main card's ✏️ WebApp button,
  called from `render/main_card.py:144`. A different button entirely.
- `ContactCardTemplates.btn_edit` (`apps/call_bot/.../contact_card.py:199`) — обзвон's own card.
- `AdIntakeTemplates.btn_edit` (`apps/ad_telegram/.../templates.py`) — **looks dead to a
  class-qualified grep and is NOT**: `handlers.py:31` imports it as `T`, so the call site reads
  `T.btn_edit()`. This is the trap that would make a mechanical sweep delete a live button.

Their bilingual tests must go WITH them (a test asserting a deleted symbol is not a guard):
`tests/apps/potential/features/potential_pipeline/templates/test_callback_flow_templates_bilingual.py`,
`test_track_c_templates_bilingual.py`, `test_archive_flow_templates_bilingual.py`, and any
sibling module asserting one of the 11 — re-grep at the time, do not trust this list blindly.

### The two remaining residues (details in `docs/development/ledger.md`)
- `compute_analyses(events, *, now)` never reads `now` — journaled as selfheal repair **188**.
- `test_no_hardcoded_action_icons` greps PROSE (selfheal repair 179 owns the real fix).

## READ-FIRST
1. `docs/development/ledger.md` — the Execute step ledger, its look-back lines and the three
   findings owed forward. It is the shortest complete account of what this phase did.
2. Design §4.5 + §4.6 — §4.6 decides every conflict between ledger entries.
3. The plan's §3 RED evidence — the live proof of the phase's headline defect and the shape
   T9's first fixture must reproduce.
4. `.claude/rules/handlers-potential.md` §33/§34 (flow-cancel + `StateFilter`) — T5 rides it and
   it is source-grep drift-locked.
5. `git log --oneline 16daf81b~1..` then the FULL message of any commit you review — each
   carries its own evidence line (suite counts, mutation proofs, gate output).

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
- Suite at phase start: **7973 passed, 2 skipped, 1 xfailed**. At the LAST task: **8082 passed,
  4 skipped, 1 xfailed** (`.venv/bin/pytest tests/`, ~27s) — +109 tests, no regressions.
- DRY gate at phase start: **85 clone pairs / 2050 duplicated lines**. Now: **62 pairs**,
  `== dry gate: GREEN ==`, 0 new clones. The 3 new clones the gate caught mid-phase (all mine:
  T7's payload copies, T12's delivery body, T16's `_label_line` copies) were EXTRACTED, not
  waived.
- Size ratchet shrank on its own during T1b: **C901 50 → 38, PLR0915 36 → 24**; T12's extraction
  also freed `_run_deliver_to_topic`'s `# noqa: C901`.
- Spec citation re-grep across `docs/system/`: **8 stale → 0**.

## NOT DONE / residual (mandatory)
- **All 17 tasks are DONE.** Nothing from the plan is outstanding.
- **Dead `btn_edit()` templates — NOT deleted here; the owner ruled 2026-07-27 «на пост ворк».**
  Now scheduled work, not an open question: the exact 11-symbol dead set, the 3 live look-alikes
  (one of them aliased, which a mechanical sweep would delete) and the test files are enumerated
  in SCOPE §5 above.
- **`compute_analyses(events, *, now)` never reads `now`.** Found while wiring T12 (the fold had
  to be called with a date it ignores). A dead parameter promising a clock dependency that does
  not exist. NOT repaired — it touches every call site. Journaled as selfheal repair **188**.
- **T12's commit mixes the feature with its DRY extractions.** Deliberate and stated in the
  commit body: the gate regenerates its baselines over the whole tree, so a separate extraction
  commit would have carried baselines describing code that did not exist yet.
- **`ai/**` brains are UNTOUCHED** — design §4.5b scopes fix-5 to CODE ONLY. The doctor-1 brain
  therefore still names the deleted `record_donor_answer` tool; that is the design's accepted,
  dev-only window (the surface is not deployed). The five brain duties fix-6 owes are recorded
  as contract text in `docs/development/conveyor-5-brain-case-bank.md`.
- **Journaled to the selfheal DB this session: 2** — repair **183** (guard-gap: the Plan-stage
  Self-verify gate did not fire for `f38210cc`) and repair **188** (`compute_analyses`'s dead
  `now` parameter). The other two findings are recorded in the ledger + this hand-off only.
- `/lint`, `/audit`, `/test-quality` were NOT run — they belong to Post-work. Per-task lint was
  `.venv/bin/ruff check` + `ruff format --check` + `mypy` on the changed files only.
- **T8's F2-41 parity half moved into T9** (stated in both commits): writing the drift-lock
  before the twins were deleted would have meant committing a red test.
- **T15 landed before T14** (the plan orders it after). They share a file but not a line.
- **The three guarded confirm flows keep their private copies** (T1b) — backlog `### dry` row.
- **RESOLVED, do not re-raise:** the two 🟡 questions T2 left open were decided by the owner in
  chat 2026-07-27 («делай это») and shipped in `6fd03e14`; the F2-37 fork was ruled by the owner
  («везде одинаково») and shipped as T6b `26893cf8`.

## Self-review (mandatory)
- **What I missed:** the retired-behaviour sweep, run first over `docs/system/` only, came back
  clean — and that clean result was WRONG. Re-running it over `ai/surfaces/qa-assistant/` found
  the `potential-llm-normalization` manager skill still teaching «typing reaches the model ONLY
  after the bot asks for text» and «press ✏️ Edit to correct», the exact rule T6b inverted. That
  skill is the in-bot assistant's ONLY knowledge of the flow, so a docs-only sweep would have
  shipped a bot telling managers to press a button that no longer exists. The rule I now hold:
  the sweep's scope is every place a HUMAN or a BRAIN reads, not just `docs/`.
- **What I missed, second:** two guards I wrote earlier in the phase did not bite, and only a
  MUTATION found it (T3's TDD ordering slip, T5's test that exercised the helper instead of the
  wiring). I carried the habit forward — T12 and T13 each ended with a deliberate mutation, and
  T13's caught nothing only because the guards were already right.
- **What I did twice:** ran the full suite, found the symbols shard stale, ran it again. Three
  times before T12, zero after — `build_symbols` belongs BEFORE the suite in any task that adds
  a public symbol.
- **What could be simpler:** the DRY gate found 3 new clones I had created across three separate
  tasks (T7, T12, T16), each one a copy-paste I made deliberately and meant to clean later. If I
  had run `tooling/dry/check.sh` after each task instead of at the end, each would have been a
  30-second fix in its own commit instead of a 40-minute extraction sweep folded into T12.
- **Where time leaked:** the DRY sweep above, and the ast-grep rule for `extend_action_payload`
  — my first rule keyed on `previous_event_id` alone and matched 6 unrelated payloads. The
  RULE_TEMPLATE's item (e) ripgrep cross-audit is exactly the step that caught it; running it
  BEFORE writing the rule-test would have saved a round.

## NEXT
Post-work — invoke `dev-post-work`. Run `/lint` → `/test-quality` → `/audit`, then the reviewer
fan-out over `git diff 8c831d23..HEAD`, fix every finding, and close the phase (delete this
hand-off + the plan + the backlog row; SEED fix-6; the DESIGN survives).
Suite baseline to beat: **8082 passed, 4 skipped, 1 xfailed**. DRY gate: GREEN.

## OUT of scope
Any `ai/**` brain edit (fix-6 + the Conveyor-5 polygon) · fix-6's case-bank application · the
«досдача»/re-take MECHANICS (Conveyors 3–4) · the Sonnet→Opus builder switch (F2-17,
Conveyor-5) · migrating potential-pipeline cards onto `libs.telegram.board_card` (recorded
non-reuse verdict) · the pre-existing repo-wide ruff/format debt · any deploy or merge to `main`.
