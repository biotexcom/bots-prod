# Ledger — dry-3-fix Post-work session (2026-07-12)

## Step ledger
- [x] Step 0 (verify-gate): DONE — full `pytest tests/` → 6247 passed, 1 xfailed, 23.26 s;
  test-diff audit over `2b8427c9..fdf5d388` (43 deleted lines) — every deleted assertion was a
  rename (`_Pair`→`Pair`, `scope_paths`/`verified_sha`→`CardScope`) or the owner-signed 7b gate-order
  change, each replaced by an equal-or-stronger assertion (spot-verified in
  test_cards_freshness/test_check_new_symbols/test_check_sh); no weakening.
- [x] Step 1 (/lint): DONE — ruff clean; `ruff format` applied to the phase's 13 offender files
  (repo norm: 1440 pass / 20 fail, 13 were ours; 7 pre-existing offenders left — other phases');
  2 mypy errors in tests fixed (test_feature_index None-narrow, test_probe_clusters string-form
  monkeypatch); mypy --strict tooling/dry 33 files clean + mypy tests/tooling 25 files clean.
- [x] Step 2 (conditional gates): DONE — none triggered, stated explicitly: no SQL/repo (no
  /db-audit), no bot.*/aiogram change (no /mock-sync), no feature flow (no /e2e), no prod hot
  path (no /perf), tooling is not a bot surface → dev-system-spec/manager-skill/ai-brain N/A
  (README + dry skill were synced at Execute and re-synced by this session's fixes).
- [x] Step 3 (dry gate): DONE — `tooling/dry/check.sh` GREEN (twice: pre-fixes and fresh after
  all fixes); delta read: 0 new symbols, 0 card candidates; hatches 0 (was 0, +0) → no proposal
  line; probe cross-check recorded `hit` (0 new jscpd radar pairs; note: the zero-pairs ambiguity
  vs the 2026-07-11 reading is filed as a process observation); backlog `### dry` sweep — no rows
  existed (section created this session for the deferred residue).
- [x] Step 4 (/test-quality): DONE — 5/5 manual mutants KILLED (engine excluded-bases,
  validator exclusion, volatile-line invert, ratchet schema-eq, reason-len→0 — each applied,
  focused tests run RED, reverted); 1 hypothesis property test added
  (test_check_generated_property_same_body_any_sha_matches), green.
- [x] Step 5 (/audit): DONE — radon avg A(3.56), six C-ranks (11–15) all inside the C901 52/52
  ratchet budget (recorded, no action); vulture 0; bandit -ll 0; zero broad excepts; 5 casts =
  the owner-pinned JSON-boundary set; pip-audit: no known CVEs; gitleaks over the phase range
  (24 commits): no leaks; pre-mortem: name-tail base matching + generated-marker collision noted
  as advisory (mitigated by the T15 band canary / owned artifacts only).
- [x] Step 6 (review-pr + receiving-code-review): DONE — 6 subagent reviewers dispatched on the
  phase diff (code-reviewer, code-simplifier, silent-failure-hunter, type-design-analyzer,
  comment-analyzer, pr-test-analyzer; Sonnet 5 per owner instruction). Triage: ~20 findings
  fixed (fixes commit `48ce8055`: SCAN_ROOTS dedupe, feature-index honest git degradation,
  short_sha/report_check hoists, CardScope empty-paths floor, single hatch scan, language gate
  extended to the dry skill + Cyrillic leftover, stale docstrings, durable citations, 9 new
  tests); push-back: sweeping `(№N)` tags rejected — they resolve via commit messages (the
  archive); deferred residue → backlog `### dry` row (health() dedupe rule-of-three,
  Pair/BaselineFile runtime floors, SourceStatus note shape, run_radar sub-branches,
  build_registry main --check delegation (branches unit-tested via report_check; grimp stub too
  heavy), NameResolutionError fallback, _header_spans SyntaxError note).
- [x] Step 7 (final verify): DONE — fresh after ALL fixes: dry gate GREEN; `pytest tests/` →
  6257 passed, 1 xfailed, 23.45 s; ruff clean on all changed files; mypy --strict tooling/dry +
  mypy tests/tooling clean.
- [x] Step 8 (/commit): DONE — post-work fixes committed `48ce8055` (38 files, +325/−124;
  gate artifacts kpi.json/FEATURES/shards ride along per lockfile behaviour).
- [x] Step 9 (close phase): DONE — citation-sweep: 2026-07-09-dry-3-design.md ·
  2026-07-10-dry-3-research-session1.md · 2026-07-11-dry-3-design.md ·
  2026-07-11-dry-3-adversarial-review.md · 2026-07-12-dry-3-fix-design.md ·
  2026-07-12-dry-3-fix-design-v2.md · 2026-07-12-dry-3-fix-plan.md · handoff/dry-3-fix.md →
  all cross-citations were among the doomed set + the backlog row (deleted together) except the
  SURVIVING dry-4 brief (6 sites repointed to a git-history recovery note in its header) and
  this ledger (rewritten). Deleted the 8 docs + the dry-3-fix backlog row; orphan sweep of
  plans/+handoff/ vs backlog → zero orphans; seeded NOTHING (№32: dry-4 is a separate backlog
  decision). Retro-report 2026-07-11 keeps the old test command deliberately (history).

## Phase-tail obligations (hand-off «SCOPE of next step»)
- №31 /harden-skill × 6: DONE — dry (reference skill: no choke-point → honestly no hook;
  reality audit 100% verified — ast-grep rule, 2 drift-lock tests, 4 card scopes, ruff
  thresholds vs size_ratchet.py/pyproject all real; static checks pass), dev-design /
  dev-execute / dev-post-work (ledger text present; dev-ledger-gate.sh proven on 8 deterministic
  branch tests: non-commit 0 · complete 0 · incomplete 2 · handoff-delete-without-citation-sweep
  2 · with-sweep 0 · no-NOT-DONE 2), dev-plan (require-selfverify.sh proven: missing-gates 2 ·
  combined add+commit bypass guard 2), dev-system-spec (Self-review gate present; rides the host
  stage's gated commit — a second hook would double-fire). Appendix skipped with reason:
  process-invoked gate skills are null for subagent baselines; dry shows no trigger-failure
  evidence. Zero skill edits needed beyond the Cyrillic fix already in `48ce8055`.
- №32 orphan sweep: DONE (see Step 9).
- kpi cross-check: DONE (see Step 3).

## Key evidence for review
- Fixes commit `48ce8055`; phase Execute range `57c09b82..fdf5d388` (21 commits) untouched.
- Mutation witnesses ran against the WORKING tree and were reverted (git checkout) — the 5
  mutants and their KILLED verdicts are in the session transcript, not committed.
- process-observations rows appended this session: 2 (kpi zero-pairs ambiguity resolved
  opposite ways by two sessions; /audit's literal `main..HEAD` wrong for this repo's branch
  model).
