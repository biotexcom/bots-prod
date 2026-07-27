# Ledger — conveyor-2-fix-5 · Execute session (2026-07-27, Opus 5 1M)

Stage: Execute for fix-5 «manager card & four cases» (`dev-execute`). Ran in the MAIN checkout
on `master`. Plan: `docs/development/plans/2026-07-24-conveyor-2-fix-5-plan.md` (17 tasks, two
Execute tracks). All 17 shipped, one commit per task. (This file REPLACES the Plan session's
ledger — it is a per-session artefact, and the Plan's copy lives in `git log`.)

Task → commit: T1 `18ffc12a`+`02830bce` · T2 `62542f6b`+`6fd03e14` · T3 `616c57e5` ·
T4 `c3f2b268` · T5 `a185109d` · T6 `d46a8d06` · T6b `26893cf8` · T7 `ebade8a9` · T8 `5fdaf099` ·
T9 `85c58b00` · T10a `c74b5877` · T10b `c9dde0c5` · T11 `83b9452e`+`fbd7242a` · T12 `1ecc5238` ·
T13 `26befaa4` · T14 `0063cc2c` · T15 `bc8bae17` · T16 `d106b367` · T17 `f88e7408` ·
self-audit `34a98570`.

## Step ledger

- [x] Step 1: DONE — `superpowers:executing-plans` invoked; the plan read critically and turned
  into 18 todos (17 tasks + T6b, added mid-phase by owner ruling). `git log` re-read after the
  context compaction to establish the resume point (T10 onward) instead of redoing T1–T9/T15.
  look-back: re-checked that the todo list matched the plan's task graph and that no committed
  task was queued again — the compaction summary named T14 as in-flight and `git log` confirmed
  it was NOT committed, which is exactly the check that stopped a redo of T1–T9.

- [x] Step 2: DONE — TDD on every task. RED first, and the RED failure read for its REASON, not
  just its redness: T12's fold tests failed on a missing `performer` branch (not an import
  error) before the fold gained `QuestionPerformer.LAB`; T13's four adapter tests failed on
  `QuestionAsk` having no `send_id` while the no-analyses pin ALREADY passed, which is what
  proved the change was scoped. `context7` not needed — no unfamiliar library entered this
  phase (aiogram/dishka/asyncpg surfaces were all already in the touched files).
  look-back: one TDD ordering slip earlier in the phase (T3 wrote the module before its test)
  was repaired by two mutations, both red. I did NOT repeat it after T10 — every later task
  wrote the test file first. What I nearly missed: T13's producer-side wiring had no RED (the
  harness lacked the DI provider, so the first run errored rather than failed); I closed that
  with two mutations instead of claiming a RED I never saw.

- [x] Step 3: DONE — `pytest tests/` run FULL and UNPIPED at every completion gate (the
  `| tail` lesson: a pipe reports its own exit code). Final: `.venv/bin/pytest tests/` →
  `8082 passed, 4 skipped, 1 xfailed`. `bash tooling/dry/check.sh` → `== dry gate: GREEN ==`.
  `superpowers:systematic-debugging` used on every surprise — the DRY gate's 3 NEW clones were
  root-caused (my own T7/T12/T16 copies) rather than waived.
  look-back: what I did twice — rebuilding the symbols shard AFTER a suite run instead of
  before, so `test_committed_shards_match_code` red once per task. The fix is mechanical
  (`build_symbols` first, then pytest) and I applied it from T12 on.

- [x] Step 4: DONE — one small single-purpose commit per green task (list above). Two tasks
  needed a follow-up commit for formatting/wiring (T1b, T11), kept separate rather than
  amended so `git log` stays an honest ledger.
  look-back: T12's commit is the one place I did NOT split cleanly — the DRY extractions
  (`extend_action_payload`, `verdict_opener`, `_attached_files`, `_deliver_into_lab_topic`)
  landed WITH the feature because the gate regenerates its baselines over the whole tree, so a
  separate extraction commit would have carried baselines describing code that did not exist
  yet. Stated plainly in the commit body rather than hidden.

- [x] Step 5: DONE — no divergence from the plan required a Design return. Two AMENDMENTS were
  made and committed before the code: T1's Interfaces/TDD/DoD (`16daf81b`) and the plan's
  `## Self-verify` heading (hook matcher). ONE scope addition came from the owner mid-phase
  (T6b, «в чем проблема везде убрать и писать… везде одинаково?») and was implemented as ruled.
  look-back: I checked whether T6b needed a design amendment — it does not; it applies an
  EXISTING design decision (F2-37) to the second surface, which the design already covers.

- [x] Step 6: DONE — `tighten-types` + `try-except` run over the whole diff (`34a98570`).
  tighten-types found two weak signatures the phase itself introduced (`verdict_opener(state:
  object …)` → a `_HasVerdict` Protocol; `question_package`'s bare tuple → `QuestionPackage`
  NamedTuple); try-except found the phase added exactly one try block and it is clean
  (validation-as-parsing, single expression, precise exception pair, explicit error return).
  NOT a mechanical-move phase → `/prove-pure-move` N/A.
  **Doc skills invoked (T17, `f88e7408`):** `harden-skill/spec-template.md` — Read IN FULL, its
  self-review gate run, synced `docs/system/apps/potential/{list,main-card,track-b,card-modes,
  producer-dialog,events-catalog,logging-events,obzvon-gate}.md` +
  `docs/system/apps/doctor/{questions,verdict,core,logging-events,observer}.md`.
  `harden-skill/user-template.md` — Read IN FULL, gate run, synced
  `ai/surfaces/qa-assistant/potential/skills/{potential-llm-normalization,potential-doctor-questions,
  potential-track-a,potential-track-b,potential-track-c,potential-track-d,potential-terminal}/SKILL.md`;
  every RU/UZ string re-verified byte-for-byte against `_t(...)`. `brain-template.md` — N/A: the
  design (§4.5b) scopes fix-5 to CODE ONLY, brains at fix-6; the duties are recorded as contract
  text in `docs/development/conveyor-5-brain-case-bank.md`. `dry` skill — two cards rewritten +
  restamped `26befaa4`, one new card (`cards-potential.md`).
  **Retired-behaviour sweep:** phrase list = `_append_question_line` · `build_*_active_line` ·
  `record_donor_answer` · `donor_slice` · `EventDonorTrySink` · `popup_age_stop` · «EXACTLY three
  live buttons» · «✏️ Исправить» · «buttons-only screen blocks typed text» · `forward_donor_slice`.
  Grepped across the diff, `docs/system/`, `ai/surfaces/qa-assistant/`, `.claude/skills/dry/` and
  every touched file's comments: 24 hits, all rewritten to the new truth or marked RETIRED.
  A scripted citation re-grep over every spec (resolving the specs' shorthand paths by suffix)
  went from 8 stale to 0 — 4 caused by this phase, 4 pre-existing and cleared boy-scout.
  look-back: what I missed on the first pass — the sweep initially only covered `docs/system/`;
  re-running it over `ai/surfaces/qa-assistant/` found the `potential-llm-normalization` skill
  still teaching «typing reaches the model ONLY after the bot asks for text», the exact rule
  T6b inverted. That skill is the assistant's ONLY knowledge of the flow, so a docs-only sweep
  would have left the bot telling managers to press a button that no longer exists.

- [x] Step 7: DONE — this ledger, then the hand-off (`NEXT: Post-work`) + its backlog row,
  committed together (pre-authorized), then `/clear`. No merge, no PR — Post-work owns that.
  look-back: re-read `dev-hand-off`'s skip-ledger before writing the hand-off and confirmed
  each of its six items; the journaled-observation count is stated honestly in the hand-off's
  NOT DONE section.

## Findings this session owes forward

- **Dead templates — OWNER RULED «на пост ворк» (2026-07-27).** The per-flow `btn_edit()`
  methods lost their last caller when ✏️ retired at T6/T6b. Post-work deletes them in its own
  commit; the exact 11-symbol dead set + the 3 live look-alikes are enumerated in the hand-off's
  SCOPE §5. Worth carrying forward: `AdIntakeTemplates.btn_edit` READS dead to a class-qualified
  grep but is called as `T.btn_edit()` through an aliased import — a mechanical sweep would have
  deleted a live button.
- **`compute_analyses(events, *, now)` never reads `now`.** A dead parameter that promises a
  clock dependency the function does not have. T12 had to pass a value anyway (the anchor's own
  business date, which is at least semantically right if the param is ever used). Journaled as
  selfheal repair **188**; not repaired here (it touches every caller).
- **`test_no_hardcoded_action_icons` greps PROSE.** It cannot tell a comment from code, so a
  comment naming an icon by symbol reds the suite. It cost a red run this phase (T12) and is
  already owned by selfheal repair 179; the workaround (name icons as `ActionIcon.<MEMBER>` in
  prose) is now written into `docs/system/apps/potential/list.md` so the next session does not
  rediscover it.
