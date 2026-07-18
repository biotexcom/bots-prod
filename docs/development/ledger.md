# Ledger — conveyor-2-press-protocol (f8a) POST-WORK session, 2026-07-17/18

## Step ledger
- [x] Step 0: DONE — verify-gate: full `ENV=test uv run pytest tests/` →
  `7087 passed, 1 xfailed` (23.23s) BEFORE any fix; anti-reward-hacking test-diff
  read over `b7a320b4..80dbb4d6` — every deleted assertion was a retired
  behaviour (sent-stamps T7) and the T3 strict-xfails GRADUATED to live asserts
  in T15 (stronger, not weaker).
- [x] Step 1: DONE — /lint: ruff E501 fix (`test_commit_verdict_surface.py`) +
  mypy dict-invariance fix (`_send_relay_files` → `Mapping[str, str]`,
  `mcp_tools_observer.py`); ruff + mypy clean on all changed files.
- [x] Step 2: DONE — conditional gates, each with its verdict: /db-audit
  (mig conduit/009 additive/typed; `pending_by_msg_id` served by the existing
  partial index — no findings) · /mock-sync (all phase `bot.*` methods routed;
  parity drift-lock + 212 mock self-tests green; aiogram 3.29.1 unchanged) ·
  /e2e (45 affected E2E/scenario tests green; coverage present) · /perf
  (advisory — `working_hours_elapsed` bounded day-loop off the hot path; no
  findings) · doc-artifact re-verify (brain-contract 25 + operator-English/
  logging-events 14 drift-locks green; no spec cites a deleted symbol).
- [x] Step 3: DONE — dry gate GREEN ×2 (before fan-out + after the revision):
  jscpd 85 pairs 0 new; delta read: 0 new symbols, 0 card candidates; hatches
  0 (+0); 2 stale cards restamped with content corrections
  (`libs.flows.topic_turns` → `284724ad`, `libs.flows.observer_proposals` →
  `8576fadc` after the revision — set_press_error text replaced by
  `write_confirmed_fate` + delete-at-press note); no `### dry` backlog rows;
  no new jscpd pair → no probe KPI record.
- [x] Step 4: DONE — /test-quality manual mutation: press-gate chief-exclusion
  mutant KILLED (`test_press_chief_nurse_stranger_all_refused`); the
  `commits_batch` FAILED-membership survivor proven EQUIVALENT (FAILED
  short-circuits in `_worker` line 457 before the property is consulted;
  keep-queue independently enforced + tested at `test_topic_turns.py:519`).
- [x] Step 5: DONE — /audit: gitleaks phase range `b7a320b4^..HEAD` → no leaks
  (BLOCKING gate); bandit B608×7 = sanctioned constant `_TOPIC_WHERE` +
  `$N`-bound values (false positives); vulture clean; new degrade excepts all
  `logger.exception` at sanctioned boundaries; pip-audit: `mcp 1.27.2`
  CVE-2026-59950 (pre-existing, deps untouched — owner-proposal bump).
- [x] Step 6: DONE — reviewer fan-out: 6 orthogonal subagents (sonnet; 4
  read-only shared-tree, 2 worktree-isolated with PG_TEST_NS) over
  `b7a320b4^..80dbb4d6`. Yield: 1 BLOCKER (cancel/confirm race, confidence 92 —
  code-verified: ◀ unlocked vs background ✅ commit), 1 CRITICAL (decision
  press gate fail-OPEN on registry gap — `press_actor_for` was never wired),
  2 mutation-PROVEN test gaps (backoff escalation; lab outdated-press branch),
  type/comment findings (PressClass wiring, presser_criterion enum,
  `prev: Any`, DesignatedPresser.role 3→5 values, "same lock" docstring lie),
  silent-failure findings (stash suppress unlogged — MOOTED by the revision;
  on_failure unguarded — FIXED), simplifier: `write_confirmed_fate` 3× dedup
  APPLIED, cosmetic splits recorded NOT applied. Findings triaged one by one
  per `receiving-code-review`; the race went to the OWNER (chat), who resolved
  it by REVISING the protocol: **delete-at-press** (design §4.3 blockquote,
  2026-07-18) — implemented THIS session as commit `8576fadc` (screen deleted
  at press on both surfaces; stash/re-toast/retry retired; verdict record
  posted fresh + pinned; cancel fate-write under the topic lock; fail-closed
  gate; press/deletion suites re-pointed + 7 new tests; specs + registries +
  belt probes 6/8/13 re-pointed, probes 8/11/13/14 re-run PASS — probe 8 on
  live model turns; probe 6 re-pointed NOT re-run, executor leg pytest-proven).
- [x] Step 7: DONE — final verify AFTER all fixes: fresh full
  `ENV=test uv run pytest tests/` → `7092 passed, 1 xfailed` (25.12s); ruff
  clean on every modified file; mypy clean on all modified production files;
  dry gate GREEN.
- [x] Step 8: DONE — fixes committed: `22c67a34` (steps 1–5: lint + dry-card
  restamps + regen) and `8576fadc` (step 6: the owner revision + reviewer
  fixes + tests + spec sync). Stage and commit as separate Bash calls, explicit
  pathspecs; the parallel-session dirty files (`2026-07-10-dry-4-research-brief.md`,
  `process-observations.md`, `skill-scoreboard.md`, untracked `retro-reports/`)
  never staged; a stray reviewer probe file (`test_probe_backoff.py`, main-tree
  leak) inspected and removed.
- [x] Step 9: DONE — close: citation-sweep: conveyor-2-press-protocol.md +
  2026-07-17-conveyor-2-press-protocol-plan.md → hits repointed (design
  normativity header → the f8b hand-off + git log `8576fadc`; backlog f8b/ф9
  rows re-aimed; ledger.md rewritten by THIS file; the foreign untracked
  `retro-reports/2026-07-18.md` hit surfaced as an owner-proposal, not edited);
  plan + hand-off DELETED (git rm) + backlog f8a row DELETED; f8b hand-off
  SEEDED (`conveyor-2-file-triage`, NEXT: Plan, design rows 15–23, f9 QUESTIONS
  block carried VERBATIM); orphan sweep — 0 orphans (all 33 files reachable);
  worktree sweep — both reviewer worktrees removed + their fully-merged/empty
  branches deleted (the simplifier branch's accepted content re-implemented in
  `8576fadc`, remainder recorded as proposals); no feature retired → no spec
  deletion; NO deploy, NO merge to `main` (owner big-bang).
- process-observations appended this session: 0 rows by me (the reviewer-
  worktree rglob trap and the parallel-session sweep risk are already recorded
  in prior sessions' rows; no NEW rule/skill defect surfaced — the fan-out,
  gates and hooks behaved as documented).
