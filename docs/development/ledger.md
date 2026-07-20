# f8c conveyor-2-lab-parity — Post-work step ledger (2026-07-20)

## Step ledger
- [x] Step 0: DONE — verify-gate: `uv run pytest tests/` → 7238 passed, 1 xfailed (23.67s);
  anti-reward-hack test-diff read over all 15 f8c commits — t2/t3 deletions map to the
  removed anchor-ladder behaviour (replacements assert the new contract, incl.
  `test_stage_machinery_is_gone`); no weakened assertions.
- [x] Step 1: DONE — /lint: PLR0913 `enqueue` 9>8 fixed by DROPPING the vestigial
  `reply_message_id` param (production always passed NULL post-f8c; tests reseed via
  `set_queue_reply`); 6 files ruff-formatted; 7 strict-mypy test errors fixed →
  `ruff check` All checks passed + `mypy` Success on the 62-file f8c scope; lab+libs
  1956 passed. Commit `0601aef2`.
- [x] Step 2: DONE — triggers stated: /db-audit TRIGGERED (mig lab/009 additive-safe;
  `latest_with_origin` covered by `delivered_refs_thread_idx`; `telegram_ids_by_hash`
  covered by `idx_files_hash`; no findings) · /mock-sync TRIGGERED (all touched `bot.*`
  methods routed in `tests/mock_server/server.py`; parity drift-lock green) · /e2e
  TRIGGERED (happy+failure paths covered; stale test name renamed; 67 passed) · /perf
  NOT triggered (I/O-bound intake, no perf-sensitive path) · doc re-verify TRIGGERED —
  caught+fixed 2 intake.md defects (enqueue shape; `set_queue_reply` wrongly listed
  retired); cited-symbol re-grep: intake.md 58/58, general-board 20/20, observer 25/25,
  topic-turns 25/25 (only deliberate DELETED marks); manager skill 500/500 lines, UZ
  drift-locked; brains zero-Cyrillic, token pins green.
- [x] Step 3: DONE — dry gate GREEN (jscpd 85 pairs, 0 new; ratchets OK, PLR0912 shrunk
  → 9; hatches 0 +0 → no owner line). Delta read: 1 new symbol (`enqueue` resign),
  6 card candidates → all 6 restamped after re-read (+ f8c raise-side sentence added to
  the observer_proposals card); probe cross-check recorded: `kpi record hit` (runs 32 ·
  hits 4 · misses 1); do-or-drop sweep: no `### dry` backlog rows exist.
- [x] Step 4: DONE — /test-quality: existing property suites adequate; manual mutation
  analysis on the 4 riskiest branches — all killed (reuse 1330/1389; fork 1435 +
  parametrized UNCLASSIFIED twin 1488; General-relay refusals; retry dedup); added
  `test_compose_topic_title_never_exceeds_the_forum_limit` (10 passed).
- [x] Step 5: DONE — /audit: intake_file D(29) recorded (ratchet-tracked, handed to
  step 6); vulture/bandit hits = established false positives (port fields; sanctioned
  two-variant WHERE); 2 new broad excepts = documented supervised degrades; pip-audit
  "No known vulnerabilities"; gitleaks 29 commits "no leaks found" (BLOCKING gate green).
- [x] Step 6: DONE — 6 reviewers dispatched (sonnet; mutators in worktrees with
  PG_TEST_NS), findings verified per receiving-code-review. Fixed: REAL BUG
  `_enter_dialog` pending_files stash-wipe (found via the analyzer's mutation probe;
  live-closure test pins it) · 4 silent-failure seals (on_captured guard; raised-poller
  bump/dead-letter; park-redue logging; orphan ERROR) · DI `container.get(BaseStorage)`
  → constructor injection + guard pin removed · `RelayOrigin.parse` + typed
  `_DoctorTarget` (gate refusal, not mid-delivery KeyError) · 5 comment-rot fixes ·
  6 mutation-probed coverage gaps closed (repaint dedup; General RELAY_OUT commit +
  refusal twins through the real handler; legacy NULL anchor; repaint dead-letter at
  cap; girl-less doctor file dispatch; parse round-trip) · simplifier refactor harvested
  (`f343931d`: intake_file D29→B7, _poll_due C13→B6, send_named_dm C13→B7; `git cherry`
  `-` = patch in master; branch deleted). Push-back: security.md #5 letter vs the
  EXPLAIN-proven two-variant literal — documented at the site, not rewritten. Deferred →
  the f9 seed's Owner-proposals block. Worktrees removed at harvest; commits `f343931d`
  + `904d8ab1`.
- [x] Step 7: DONE — final verify: `uv run pytest tests/` → 7247 passed, 1 xfailed
  (22.48s); `mypy` Success on all 28 changed files; ruff clean on the changed set (one
  PRE-EXISTING out-of-scope hit recorded: `tests/apps/lab/conftest.py` PLR0913, f8c-
  untouched → Owner-proposals).
- [x] Step 8: DONE — fixes committed: `0601aef2` (steps 1-5), `f343931d` (harvested
  simplifier refactor), `904d8ab1` (step-6 findings). Explicit pathspecs; the foreign
  dirty `2026-07-10-dry-4-research-brief.md` untouched; 4 formatter-swept out-of-scope
  files reverted.
- [x] Step 9: DONE — citation-sweep: `conveyor-2-lab-parity.md` +
  `2026-07-19-conveyor-2-lab-parity-plan.md` + `2026-07-17-conveyor-2-triage-buttons-design.md`
  → 4 hits repointed/absorbed (backlog f8c row deleted; f9 row rewritten; this ledger
  rewritten; parent design :2099 repointed to git log — design `575ddf4c`, Execute
  `f61a5dce..6e680e0e`). All three files DELETED (f8c was the f8 trio's LAST phase →
  the shared f8 design dies; the parent doctor design survives until f9 Post-work).
  Orphan sweep: every remaining plans/ + handoff/ file reachable from a backlog row.
  Worktree-branch sweep: `worktree-agent-a3b32d72e0167e5a1` deleted (`git cherry` `-` =
  patch in master as `f343931d`); zero `agent-*` copies on disk (`git worktree list` =
  main only). f9 seeded: `docs/development/handoff/conveyor-2-questions.md`
  (NEXT: Design; questions-protocol pointer + carried residuals + Owner-proposals).
