# Ledger — vision-speed · POST-WORK (2026-07-31)

Session model Fable + ultracode (matches `agent-models.md`: "Post-work (writer ≠ reviewer)").
This file REPLACES the vision-speed Execute ledger (that copy lives in `git log`, `147766ed2`).
Subagents were used ONLY at step 6 (the one step that allows them): six Sonnet reviewers over
`2ab0a97e7..ff92f4696`, mutators isolated in worktrees with per-run `PG_TEST_NS`.

## Step ledger
- [x] Step 0: DONE — entry `pytest tests/` → 8664 passed · 7 skipped · 1 xfailed (29.8s);
  test diff `2ab0a97e7..HEAD` = +1540/−70, every removed assertion re-verified as an API
  migration (photo_id→photo_ids tuple, content-filter +video, migration count 54→55, the
  stale-refusal assert repurposed with a new warns-not-refuses test beside it) — no weakened
  assertion stands. look-back: also checked the deleted xfail pin — removed BY its own
  docstring's instruction at deltas 7+8, not to force green.
- [x] Step 1: DONE — ruff check + `format --check` clean on all 64 phase .py files; mypy
  canonical `apps libs main.py` → Success (659 files); the wide run (db/tooling/tests) found
  10 phase-introduced errors in 5 test files → fixed (`ff92f4696`); 24 errors in 11 files
  OUTSIDE the phase diff recorded, untouched (unrelated-noise rule, same as the hand-off's
  ruff-format note). look-back: the first comm(1)-based intersect silently dropped a file on
  a locale sort — redone in python, which surfaced `test_brain_dialog.py:1320`; fixed too.
- [x] Step 2: DONE — TRIGGERED /db-audit (mig 011): clean schema (additive nullable date,
  no index owed), 1 finding — service-layer SQL — fixed as
  `PassportRepository.backfill_expiry` (conn-param pattern), 1140 tests green. TRIGGERED
  /mock-sync: parity proven mechanically by `test_api_parity_drift.py` (sendMediaGroup
  routed; video UpdateBuilder pre-existing; aiogram 3.29.1 current) — no mock work owed
  (Clarify C11 held). TRIGGERED /e2e: 2 new scenarios in `test_producer_dialog_e2e.py`
  (video through the real middleware stack · two-face album via the mock's validators);
  first run exposed the mock client's media senders never drained fire-and-forget queues
  (testing.md §21 class) → 4 drain calls added in `tests/mock_server/client.py`;
  `VisionPrefetchService` overridden in `e2e_harness.py` (the real provider builds a live
  Gemini client). T11/T12 not E2E-reachable (send() is the mocked boundary) — unit-covered.
  TRIGGERED /perf (advisory): ruff PERF clean on 28 prod files, prompts are module
  constants, no findings. TRIGGERED doc-template gates (specs + brains): all extracted
  `file·symbol` citations verified live, retired behaviour framed historically only,
  deleted brain file unreferenced, the 8-producer stale-note claim matches
  `ProducerMsg.passport_stale_note`, the multi-id photo contract matches
  `split_photo_line`. NOT triggered: user-template gate (no user-behavior skill in the
  diff). look-back: the failing video E2E was chased to root cause (FSM stuck
  `normalizing` → the drain gap) instead of loosening the assert.
- [x] Step 3: DONE — `tooling/dry/check.sh` GREEN: jscpd 40 pairs · 0 new · 0 healed; all
  ratchets OK; symbols --check OK (7 shards); delta read: 1 new symbol (backfill_expiry),
  0 card candidates; probe cross-check recorded HIT (`kpi record hit`, runs 63 → hits 18);
  hatches 0 (+0) → no owner line owed; do-or-drop: both `### dry` rows are 3 days old
  (< 1 month) → kept. look-back: the gate stages its regen files — verified potential.md
  keeps the real delta while 6 stamp-only shards were restored.
- [x] Step 4: DONE — 3 hypothesis property tests added
  (`test_passport_dates_properties.py`: never-crash on arbitrary perception output, MRZ
  candidate verbatim-from-input, expired-iff-calendar); manual mutation probes: turn-limit
  subtype set emptied → killed (1 failed) · passport route flipped to Claude → killed
  (3 failed) · TTL eviction dropping RUNNING tasks → SURVIVED → killed by new
  `test_a_running_read_older_than_the_ttl_survives_eviction` (green → red-on-mutant →
  green). look-back: the surviving mutant was exactly a docstring promise with no test
  behind it.
- [x] Step 5: DONE — radon avg A(3.45) (the E-rank `send` is pre-existing,
  ordering-pinned, ratchet-governed); vulture 1 hit = false positive (SessionStore used in
  a string cast, line 397); bandit 2×B608 = the known static `_COLUMNS` false positives;
  `pip-audit`: no known vulnerabilities; gitleaks over `cee65104a^..HEAD` (16 commits): no
  leaks. No high-confidence reachable issue. look-back: checked B608 against the
  2026-07-05 diagnosis instead of re-litigating blind.
- [x] Step 6: DONE — six Sonnet reviewers on `2ab0a97e7..ff92f4696`; fixes committed
  `f9adfb2d8`. code-reviewer: 1 CONFIRMED HIGH — 11/21 faces crash the turn (1-item
  remainder chunk vs sendMediaGroup's 2-10 rule) → single-photo guard in `_send_albums` +
  boundary test. silent-failure-hunter: no findings (fail_and_clear verified LIVE).
  type-design: photo-id dedup shipped (TDD) · prefetch ceiling comment reworded · the
  SurfaceConfig max_turns untruthfulness DEFERRED to the new `engine-turn-policy` backlog
  row (verified deeper: one lab config feeds TWO managers with different budgets — a config
  redesign, not a patch). comment-analyzer: 6 comment-vs-code contradictions fixed (worst:
  the §4.10 comment described the amnesia bug T11 fixed as still-current behaviour);
  push-back on 1 (re-adding MRZ wording to a brain-read description would violate the
  owner's ban; the mrz argument can no longer arrive). code-simplifier: 1 adopted
  (split_photo_line dead filter), 1 self-reverted by drift-lock. pr-test-analyzer: both
  gaps (DONE-overflow trim · album caption overflow) closed with kill-verified tests + the
  advisor no-read-date example. All three previously-surviving mutations re-probed → all
  killed. Worktrees: agent copies removed at harvest; `git worktree list` = main checkout
  only; agent branches deleted (no unique commits). look-back: a kill-check `git checkout`
  swept my own album fix — caught immediately, re-applied, suites re-run green.
- [x] Step 7: DONE — final `pytest tests/` → 8676 passed · 7 skipped · 1 xfailed (30.3s);
  ruff check + format clean on all 11 changed .py files; mypy canonical scope → Success
  (659 files); mypy on the 3 changed test files → Success. look-back: the first final run
  red-flagged the dry shards (my own step-6 edits) — regenerated + stamp-churn restored
  before claiming green, not after.
- [x] Step 8: DONE — two fix commits, both pre-authorized: `ff92f4696` (gates 1–5, before
  reviewer dispatch per retro-P13) and `f9adfb2d8` (step-6 findings). look-back: the
  first commit's suite count was written before measuring — caught by the evidence rule,
  verified 8670 immediately after; the number held.
- [x] Step 9: DONE — citation-sweep: 3 files (design · plan · hand-off) → 0 hits
  repointed (zero external references; only self/backlog/ledger, all dying in this same
  commit); deletions: both plan docs + the hand-off + the vision-speed backlog row (design
  deleted — vision-speed is its LAST phase); no retired feature spec owed (the retired
  anti-fraud contract's brain file was deleted in-phase with its own sweep); orphan sweep:
  ZERO orphans (every plans/ + handoff/ file has a backlog row); worktree-branch sweep:
  `git branch` = main + master only — no worktree-* branches; NO next phase seeded
  (identity-merge stays owner-word-gated per the backlog row's own text). look-back:
  re-grepped the citations AFTER the step-6/9 edits too — the engine-turn-policy backlog
  row deliberately does NOT cite the deleted design.
