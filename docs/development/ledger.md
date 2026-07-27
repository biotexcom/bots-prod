# Ledger — conveyor-2-fix-5 · Post-work session (2026-07-27, Fable 5)

Stage: Post-work for fix-5 «manager card & four cases» (`dev-post-work`). Ran in the MAIN
checkout on `master`. Phase range reviewed: `8c831d23..HEAD` (Execute's 36 commits + this
session's own). This file REPLACES the Execute session's ledger (per-session artefact; the
Execute copy lives in `git log` at `ac22966d`~).

Post-work commits: btn_edit cleanup `3230fa2b` · gate fixes `4b4c074f` · reviewer fan-out
fixes `2cd88ff4` · close-out = this commit.

## Step ledger

- [x] Step 0: DONE — `superpowers:verification-before-completion` invoked; full
  `.venv/bin/pytest tests/` → `8082 passed, 4 skipped, 1 xfailed` (exit 0, baseline match).
  Anti-reward-hacking read over the range's test diffs: the two DELETED test modules died
  with their production code (T14; replaced by the `test_role_separation.py` drift-lock);
  every inversion (T6b writable card, T11 one-action ladder, T15 ANY-verdict sweep)
  carries its owner ruling in the docstring with assertions strengthened in the new
  direction. Also executed the owner-ruled dead-`btn_edit` cleanup before the gates
  (`3230fa2b`: exactly the 11 enumerated symbols; the 3 live look-alikes re-verified by
  fresh grep; suite 8081 = −1 deleted test).
  look-back: re-checked the one aliased look-alike (`AdIntakeTemplates.btn_edit` called as
  `T.btn_edit()`) before deleting anything — the trap the hand-off named; nothing missed.
- [x] Step 1: DONE — `/lint` over ALL 124 changed files at once (not per-file): mypy caught
  the `_HasVerdict` Protocol declaring a settable member frozen dataclasses cannot satisfy
  (4 call-site errors) → read-only `@property`; 3 E501 + 4 reformat + 1 unused type:ignore,
  all phase-authored. Final: ruff 0 · format 0 · mypy 0 on 124 files.
  look-back: per-file Execute lint could never see the Protocol/call-site interaction —
  whole-set mypy is the step's real value; nothing else surfaced on re-run.
- [x] Step 2: DONE — all five triggers evaluated, none skipped silently. `/db-audit`
  (SQL strings in `doctor_dispatch.py`): no issues — T15's filter removal keeps the
  `event_type` anchor; T13's `payload ? 'send_id'` rides `idx_events_contact_created_desc`
  (verified `001_init.sql:27`), GIN explicitly NOT warranted (C6). `/mock-sync`: the diff's
  only API surface is `deleteMessages` — 2 call sites are T1's consolidation of 13; routed
  in the mock since its founding (`9094a472`); no new update types; missing DEDICATED mock
  test journaled (repair 190). `/e2e`: changed flows all sit inside live e2e_bot journeys
  (13 potential scenario files + lab board), phase added dense per-hop tests; the cross-app
  lab-question seam routed to pr-test-analyzer. `/perf`: phase hot paths clean; 2
  pre-existing PERF401 (filter_view.py:109, main_card.py:183 — s22b/s26-era) recorded, not
  fixed. Doc-template gates (spec+user; brain N/A per §4.5b): REAL findings — the
  normalizer lifecycle spec still taught retired `[✏️][◀]` keyboards (T17's enumerated
  sweep missed the `normalizer/` subdir; repair 189), dead `FlowPrompts.edit_label()`
  (zero callers) + its 2 tests deleted, 3 T6b guards converted to literal probes, an
  assert-outside-loop test bug fixed, 4 stale prod comments rewritten.
  look-back: the doc gate's yield came from grepping ✏️ REPO-WIDE instead of trusting the
  synced-file list — the exact scope lesson journaled as repair 189.
- [x] Step 3: DONE — `bash tooling/dry/check.sh` → `== dry gate: GREEN ==`, 61 pairs
  (healed 1 vs the hand-off's 62), 0 new, hatches 0 (+0), size ratchet OK. delta read:
  0 new symbols, 0 card candidates. Probe cross-check: 0 new radar pairs vs the phase's
  probe report → `kpi record hit` (now 52 runs · 13 hits · 1 miss, last miss 2026-07-15).
  Do-or-drop sweep: both `### dry` rows are 0-3 days old — nothing due.
  look-back: checked `git status` after the gate (the staging trap from the hand-off) —
  only expected artifacts staged.
- [x] Step 4: DONE — `/test-quality`: 4 targeted manual mutations on the two cores Execute
  had NOT mutation-checked (T10b fold, T11 ladder). 3 SURVIVED the full potential+doctor
  tree and were killed with red-green-proven tests (queen-question routing → D1; top-level
  view max→min; the D2-seniority rung «если второй врач по иерархии старше»); 1 already
  covered (`_closure_flags` supersede). +1 hypothesis property (by_performer map
  well-formedness) beside the existing order-independence property. Production code was
  CORRECT in all three — only guards were missing.
  look-back: the 3 survivors all sat in code paths whose example tests used single-actor
  fixtures — the same blind spot each time; the property + the two-actor fixtures are the
  structural answer, not just the three pins.
- [x] Step 5: DONE — `/audit`: radon avg A(2.82) over 748 blocks (all C+ under the green,
  shrinking size ratchet); vulture hits all false positives (side-effect registration
  imports; Protocol signature params); bandit -ll clean; `uv run pip-audit` — no known
  vulnerabilities; gitleaks over `8c831d23^..HEAD` (36 commits) — no leaks. tighten-types +
  try-except already run by Execute's self-audit (`34a98570`); post-work added no try
  blocks. Pre-mortem notes recorded (lab-question close seam counts on `reply_to_event_id`
  stamping — visible day-counter + watchman as belts; `_open_actions_at` must learn any
  future verdict-lifecycle event type).
  look-back: verified the vulture hits by reading the sites, not by class — the
  `operator.py` "unused imports" are the tool-registration side-effect pattern T14
  shortened by one line.
- [x] Step 6: DONE — 6 orthogonal reviewers dispatched concurrently on the sha range, all
  `model: sonnet`; simplifier + pr-test-analyzer in isolated worktrees with PG_TEST_NS;
  4 read-only in the shared tree; NO tree mutation until the last reader finished.
  Findings processed via `superpowers:receiving-code-review` — each verified against the
  code before acting. Yield: 4 LIVE bugs fixed RED-first (TRANSFER full-stop door,
  triple-confirmed + one live repro; cancel_question wrong-performer targeting, executed
  proof; LAB hole in `build_b_winner_line`'s owns/stage maps; closed-lab-question idle
  icon) · 2 convergence fixes (`verdict_label_for` treatment_needed → APPROVED_TREATMENT —
  reasoned DIVERGENCE from the reviewer's CURE_FIRST, the flow writes approval+treatment
  in one batch; doctor_sink reject-exclusion dropped — its justification died with T14,
  T15 had already widened the sweep; sink test INVERTED with citation) · 1 guard
  (`extend_action_payload` reserved-key ValueError) · 5 new tests the analyzers proved
  missing (sweep in-flight-window boundary; age-pin PRODUCTION wiring w/ negative control;
  cross-app lab-question chain on real DB shapes; cancel-then-reask pin; + the literal-probe
  conversions) · the simplifier's `_open_actions_at` CSE harvested from its worktree ·
  11-item comment-rot sweep (incl. the LLM-facing ask_doctor tool description contradicting
  T13) · the per-performer question RENDER scope cut given a tracked home (backlog row +
  call-site marker; the plan's norm-7 cut was untracked). Deferred with reasons:
  QuestionState `__post_init__` + CalendarHandoff assert (reviewer-acknowledged optional
  polish; property test covers the real producer), TA-9/10/12/13 (low; recorded),
  `_banner_keyboard` if-collapse (cross-file canonical split — simplifier's own judgment).
  Worktrees removed the moment findings were harvested; a stray pytest-cache husk
  (`agent-a777382…`) inspected file-by-file before deletion; 0 agent copies at step 7.
  Journaled: repairs 189 (sweep scope), 190 (deleteMessages mock test), 191 (door
  drift-lock idea). Commits: `4b4c074f` (steps 1-5) + `2cd88ff4` (step 6).
  look-back: the fan-out repeated fix-4's lesson at larger scale — reviewer yield
  concentrated in gating/rendering completeness, not exception handling; the two files
  that must mirror each other (priority.py ↔ track_b_stage_view.py) diverged over ONE enum
  member exactly as the maps predict, which is what repair 191 proposes to drift-lock.
- [x] Step 7: DONE — final verify on FRESH evidence: `build_symbols` (signature change),
  full `.venv/bin/pytest tests/` → `8094 passed, 4 skipped, 1 xfailed` (exit 0; +12 vs
  baseline); clock-freeze ratchet SHRUNK by one (test_card_service.py now frozen — the
  ratchet demanded its own allowlist cleanup); ruff + format + mypy clean on all 26
  step-6/7 files; dry gate re-run GREEN (61 pairs, 0 new, hatches 0).
  look-back: the one full-suite red between runs was the ratchet doing its job on MY
  addition, not a regression — fixed by shrinking the allowlist, never by unfreezing.
- [x] Step 8: DONE — `/commit` invoked; fixes committed as `4b4c074f` + `2cd88ff4`
  (Execute's code was already committed task-by-task; only post-work repairs here). The
  owner's uncommitted `scripts/claude-account/README.md` left strictly untouched in the
  tree.
  look-back: staging by explicit exclusion of the owner's file checked before both
  commits; nothing swept.
- [x] Step 9: DONE — citation-sweep: 2 files → 2 hits, both inside artifacts this step
  rewrites/deletes (ledger.md:4, backlog.md fix-5 row); zero external repoints needed.
  Deleted the plan (`2026-07-24-conveyor-2-fix-5-plan.md`) + hand-off
  (`conveyor-2-fix-5.md`) + the fix-5 backlog row; the DESIGN survives (fix-6 uses §4.5b).
  No feature retired → no spec deletion. Orphan sweep over plans/ + handoff/: 0 orphans.
  Worktree-branch sweep: `worktree-agent-ad67c5e8…` (fully merged, no commits) deleted;
  no others. Seeded `docs/development/handoff/conveyor-2-fix-6.md` (NEXT: Plan; Design
  ticked with the shared `4890f272`; R1 owner-approval gate + proof duties + fix-5 code
  truths carried). Backlog fix-6 row → NEXT: Plan. This ledger written + staged.
  Journaled this session: 3 observations (repairs 189, 190, 191) — stated per
  `dev-hand-off`.
  look-back: verified the seed ticks NOTHING beyond the grounded Design commit and that
  the deleted row's decision text contains no reversed decisions that would survive
  elsewhere; the memory file update accompanies this commit.
