# Ledger — conveyor-2-fix-3 · Post-work session (2026-07-25)

Stage: Post-work for fix-3 «lab board» (`dev-post-work`, strict sequential gate).
Phase diff = `b853ba28..e50f4896` (15 task commits + docs `76ed537f`); Post-work added
`48ffda87` (audit fixes) + `2bedf626` (reviewer-fan-out fixes) + this docs commit.
Main checkout on `master`; the session-start checkout claim was released (no
`session-claim` file — only a stale empty `.lock`), so no worktree was needed.

## Step ledger

- [x] Step 0: DONE — verify-gate: full `uv run pytest tests/` → 7849 passed, 2 skipped,
  1 xfailed (32.87s), matching Execute's final counts. Anti-reward-hacking read of the
  phase's test diff (22 files, 713+/258-): every deleted assertion traced to a deliberate
  behaviour change (T1 degrade, T4/T5 eager retirement, T6 tombstone→hard-delete, T8/F2-50
  HTML escaping, T10 panel counts) — replacements equal or stronger; no weakened-to-pass
  edits. ONE real finding fixed: `drain_pending_surface_tasks` was never wired into
  `tests/mock_server/client.py::_drain_all_renders` (testing.md §21; the old anchor drain
  was removed without a successor) — wired, `pytest tests/mock_server/ tests/apps/lab/` →
  737 passed.
  look-back: re-checked the hand-off's GOTCHA claim "wired at T11" against the actual file
  before trusting it — the claim was wrong (lab test files drained manually; the central
  list did not), which is exactly why the gate re-verifies instead of inheriting.
- [x] Step 1: DONE — /lint on the 38 phase-changed .py files: `ruff check` clean;
  `ruff format` found 2 files drifted IN THIS PHASE'S OWN LINES (`libs/telegram/
  board_card.py`, `tests/apps/lab/repositories/test_lab_repo.py`) — formatted;
  `mypy --ignore-missing-imports` → 0 errors.
  look-back: verified via `ruff format --diff` + `git log` that both drifts were this
  phase's lines (T1/T11), not pre-existing debt swept in by accident.
- [x] Step 2: DONE — conditional gates. TRIGGERED: /db-audit (repo/SQL touched — new
  `pending_surface_sends` had NO covering index → migration
  `db/migrations/lab/010_pending_surface_partial_index.sql` (partial, the
  `idx_lab_sends_sweep` precedent); advisory no-actions recorded: per-row `get` in the
  sweep loop is dominated by external I/O over a ~empty set; `closed_at` rides
  `idx_lab_events_send`); /e2e (flow changed — 15 lab scenarios green, every changed flow
  mapped to existing coverage, no gaps); doc-template gate (specs touched — spec-template
  self-review re-run on 4 docs: fixed 4 stale Storage facts in `general-board.md`
  (migration count "20"→real layout, missing 4 columns / 3 indexes, 6-item event list vs
  the 12-member enum) + missing `lab_send_surface_task_failed` row in
  `logging-events.md`; `intake.md` + `lab-link.md` verified clean). NOT TRIGGERED:
  /mock-sync (no new Telegram API method — `deleteMessages` already routed in
  `tests/mock_server/methods/messages.py`; the phase added only a call site of the
  existing `delete_messages_chunked`); /perf (no hot path — lab board is a low-volume
  manager surface; the watchman is a */2-min job over a ~empty set).
  look-back: the Storage-section staleness predated fix-3 (LAB1-era text) but the spec was
  touched this phase, so the 100%-match gate applied to the WHOLE file — checked column/
  index/enum claims against migrations + `enums.py` line by line, not against the diff.
- [x] Step 3: DONE — dry gate `./tooling/dry/check.sh` → GREEN (jscpd 85 pairs, 0 new,
  0 healed; registry OK; size ratchets OK; symbols 7 shards OK; hatches 0 (+0); cards
  freshness 8 stale / 19 fresh). delta read: 0 new symbols, 0 card candidates. Probe
  cross-check recorded: `uv run python -m tooling.dry.probe.kpi record hit` (46 runs ·
  11 hits · 1 miss). Do-or-drop sweep: the single `### dry` row is dated 2026-07-24 —
  not sweep-eligible. The 3 phase-touched stale cards (board_card, card_ops,
  board_service) content-verified current and restamped `2bedf626` at Step 9 (a stamp
  cannot reference the commit that contains it); the other 5 stale cards are
  pre-fix-2 debt, report-only.
  look-back: confirmed the restamp deferral was recorded and then actually executed —
  `grep "verified \`2bedf626\`"` → 3 hits.
- [x] Step 4: DONE — /test-quality. REAL BUG found via property thinking and fixed TDD:
  F2-30 shipped as bare `str.title()`, which treats the apostrophe as a word boundary and
  mangles Uzbek oʻ/gʻ names (`"G'ANIYEVA".title()` → `G'Aniyeva` — reproduced); shipped
  tests covered only plain+hyphen names. Fix: `_title_case_name` (space/hyphen-only
  splitting) in `apps/potential/services/passport_service.py`; RED
  (`test_apply_title_case_keeps_uzbek_apostrophe_letters_lower` failed showing
  `G'Aniyeva O'G'Iloy`) → GREEN; +2 hypothesis properties (idempotence,
  never-uppercase-after-apostrophe) — 16 passport tests green. Manual mutation walk:
  page-once/re-arm, F2-35 both branches, layout joins, escaping — each has a killing
  test; 3 justified equivalent-mutant survivors (stale `>` boundary ~1-tick, `_pages`
  prune line — ids never re-enter pending, in-flight window boundary).
  look-back: checked whether an Uzbek-aware title-case already existed
  (`libs/core/uzbek_latin.py` — latinization only, no title-case) before authoring; kept
  the helper private per rule-of-three.
- [x] Step 5: DONE — /audit. radon: 3 methods at C(12-13), all inside the park C901
  ratchet (green) — recorded, no action; vulture/bandit clean; `uv run pip-audit` → no
  known CVEs; `gitleaks git --log-opts="b853ba28..HEAD"` → 16 commits, no leaks.
  Fresh-eyes try-except + pre-mortem found 2 real defects, both fixed TDD: (a) F2-35's
  post-commit `delete_messages_chunked` was unguarded — a transient would fail the whole
  reschedule tool AFTER `mark_cancelled` committed (the replacement send would never be
  created); degrade catch + `lab_board_card_delete_failed` ERROR + registry row; (b) the
  naive `.date()` fallback pattern at SIX phase sites (send_service tombstone, render
  topic_title, intake_render header ×3, dead `_date_str`) shows the UTC day for
  early-morning Tashkent sends (timezone.md #1) — all fixed with the established
  `astimezone(TASHKENT).date()` idiom + boundary test; dead `_date_str` (zero callers,
  self-confessed docstring) DELETED. 522 lab tests green after fixes. Committed with
  Steps 0-4 fixes as `48ffda87` (23 files) BEFORE reviewer dispatch (retro-P13).
  look-back: sized the six-site fix against extracting a `business_date_of()` helper —
  the astimezone idiom is the repo-wide established pattern (timezone.md table), a new
  helper would be speculative abstraction; declined.
- [x] Step 6: DONE — reviewer fan-out on `b853ba28..48ffda87` (explicit 17-sha list), all
  6 reviewers `model: sonnet`, mutators in worktrees: code-reviewer ·
  silent-failure-hunter · type-design-analyzer · comment-analyzer (shared tree,
  read-only) + code-simplifier · pr-test-analyzer (isolation: worktree, PG_TEST_NS).
  Yield: 2 CRITICAL confirmed + fixed TDD — (1) `LabSendWatchmanService` provided at
  REQUEST scope while `scheduled_jobs` opens a fresh container per */2-min tick → the
  page-once `_pages` dict died every sweep (a stuck row would page ERROR every 2 min
  forever); fixed to APP scope with inline APP-graph construction (the
  DoctorDispatchProvider precedent) + container lifecycle test
  (`test_lab_send_watchman_page_state_survives_across_sweeps`, RED→GREEN); (2)
  `mark_came`'s lazy `open_topic` was unguarded between the committed ARRIVED write and
  the repaint+sink milestone — the retired eager path's transient catch was not carried
  forward; fixed with `_TOPIC_OPEN_ERRORS` degrade + `lab_topic_open_on_came_failed`
  (registry row) + tests. Also fixed from findings: `_page_row` exc contract (doctor
  template: first page `logger.exception`, repeats INFO with exc_info, `error=str(exc)`)
  + test; F2-54 completed at the two missed repaint sites (`_edit_board_card`,
  `refresh_board_keyboard` — hardcoded `expanded=False`) + `toggle_list(show=None)`
  restore-without-write for the confirm-row back-out (which had silently force-collapsed
  and falsified a handler-test docstring) + 3 tests; best-effort tombstone strip when the
  reschedule delete degrades (stale card must not keep a live keyboard) + assertion;
  `LabCancelReason` Literal across `libs/lab_link` port/adapter/service (H4 — the file's
  own `LabLinkProgram` precedent); `board_service._closed_date` threads the close date
  into both toggles; 5 stale docstrings fixed (create_send "posts its card",
  `_sync_card` "(collapsed)", `bold_card_header` short_name/dispatch claims, cancel_send
  "history lives in the topic" contradiction, checklist_blocks F2-51 tag); simplifier
  harvest applied (compose_card_body single join; `_block` kind → Literal); test-analyzer
  gaps closed (+re-fetch→rename pin, MISSING_FOLLICLE_COUNT partial-bold pin, transient
  test parametrized over all 4 types, 2 more tz-boundary tests, closed-no-close-date
  fallback test, HTML-safety drift-lock for the 4 fixed outcome templates,
  `board_expanded` JSONB backcompat pop-key test). Deferred with reason: SafeHtml
  NewType (reviewer's own YAGNI call — first wrapper in codebase, single call site);
  `EnsureSurfaceFn` alias (cosmetic); F2-56 «собрано»-gate e2e assertion (structurally
  guaranteed by generic `all()` + panel drift-locks). Refuted with evidence: silent-hunter
  F4's `_post_outcome_reply` HTML risk — fixed strings now drift-locked, the queue
  re-arms failed runs (not silent). ALSO: my own migration-010 regression caught —
  `test_migrate_fresh_db` pins the fresh-DB count (`47`→`48`); the simplifier had
  labelled it "pre-existing" from its worktree, re-run in the MAIN checkout per the
  worktree-verdict rule proved it mine. Worktrees + `worktree-agent-*` branch removed
  after harvest (branch diff vs master was empty — edits harvested by hand);
  `git worktree list` → main only.
  look-back: the fan-out found 2 critical bugs five sequential gates had missed — the
  step's cost is justified; recorded in the fix-4 seed so the next Post-work doesn't
  skip it.
- [x] Step 7: DONE — final verify AFTER all fixes: full `uv run pytest tests/` → 7870
  passed, 2 skipped, 1 xfailed (26.84s; +21 net new tests); `ruff check` clean,
  `ruff format --check` 44 files clean; `mypy` on the full changed set → 0 errors
  (2 findings fixed on the way: an old test's illustrative `reason="reasoned_close"`
  correctly rejected by the new Literal → real member; a None-narrowing assert in the
  new keyboard tests); dry-symbols shards regenerated and in sync.
  look-back: the Literal immediately catching a fake reason in an EXISTING test is the
  H4 pattern proving itself on day one — kept the test's intent (else-branch coverage)
  by switching to the real member, not by widening the type.
- [x] Step 8: DONE — reviewer-fix commit `2bedf626` (31 files, 550+/109-); the earlier
  steps-0-5 fix commit `48ffda87` (23 files) was committed before dispatch per the
  fan-out rule. Untouched: `scripts/claude-account/README.md` (pre-existing uncommitted
  edit, not this session's).
  look-back: verified `git status` shows only the claude-account file + docs work
  remaining before Step 9's docs commit.
- [x] Step 9: DONE — phase closed.
  citation-sweep: docs/development/plans/2026-07-24-conveyor-2-fix-3-plan.md + docs/development/handoff/conveyor-2-fix-3.md → 0 hits repointed
  (grep across docs/ .claude/ ai/ apps/ libs/ — only the backlog row being
  deleted, this ledger, and a gitignored compact-snapshot referenced them). Deleted the
  plan + hand-off + the fix-3 backlog row; the DESIGN survives (fix-4/fix-5 pending).
  Orphan sweep: 2 candidates (`2026-06-18-lab-system-unified-design.md`,
  `2026-07-07-obzvon-disposition-redesign-archive.md`) checked — both reachable from
  backlog rows (medtrack ARCHIVE note; обзвон seed §D/§Z references) → NOT orphans, kept.
  Worktree-branch sweep: zero `worktree-agent-*` branches remain (harvested + deleted at
  Step 6). Seeded `docs/development/handoff/conveyor-2-fix-4.md` from design §4.4 +
  backlog row (NEXT: Plan; no stage ticked; inherited residuals + fix-3 lessons carried).
  Backlog fix-4 row → **NEXT: Plan**. The 3 phase-touched dry cards restamped
  `2bedf626`. selfheal observations journaled this session: 0 — every estate defect
  found (stale specs, stale cards, missing registry rows, the drain gap) was fixed
  in-stage per Post-work's own mandate; no broken rule/skill/hook was tripped over.
  No deploy — deployment stays an owner-authorised step.
  look-back: re-ran the orphan grep WITHOUT the `plans/` prefix before deleting anything
  — that second pass is what surfaced the обзвон seed references and saved two wrongly
  classified "orphans" from silent deletion.
