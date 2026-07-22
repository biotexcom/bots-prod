# Ledger — selfheal ф3 Plan session (2026-07-22)

Deliverable: `docs/development/plans/2026-07-22-selfheal-f3-plan.md`.

## Step ledger
- [x] Step 1: DONE — read IN FULL: the design (413 lines, both pages), hand-off, CLAUDE.md +
  process.md + every auto-loaded rule, selfheal-write-gate.sh, battery-c.sh (371 lines),
  store/model/seed_estate/pool/migrate/miner sources, retro script + systemd units,
  lib-checkout-claim.sh head + claim_state lines, tests/conftest.py PG_TEST_NS block,
  tests/tooling/selfheal/* inventory, live DB state (repairs 48–59, state.doors, artifact
  counts).
  look-back: re-checked the ф2 hand-off's FIRST FACT against the hook source line-by-line
  (status='open' lease condition confirmed at selfheal-write-gate.sh:29) — nothing else
  missed; the design's others/research citations turned out dead (recorded, Clarify 17).
- [x] Step 2: DONE — skills read IN FULL: python-idioms, error-handling-patterns,
  structured-logging, python-testing-strategies, async-python-patterns,
  python-design-patterns, postgres-patterns, python-layered-architecture, test-quality,
  claude-api (session-mandated; model ids + advisor pairing). Skipped WITH proof (no
  matching surface in the diff): telegram-*, webapp-*, ios-telegram-style, js-*,
  vanilla-js-modern, mobile-form-ux, fastapi-patterns, redis-patterns, docker-patterns,
  docker-networking-images, python-performance, mock-telegram-server. Audit trail in plan §2.
  look-back: initially undecided on python-layered-architecture (tooling ≠ bot layers) —
  read it anyway since ф3 creates a new package; nothing else skipped without a stated proof.
- [x] Step 3: DONE — External-API ledger verified live: CLI 2.1.217 `--help` full sweep +
  2 paid probes (advisor pairing rejection message; sonnet+opus-advisor success JSON with
  modelUsage map, $0.16); permissions doc fetched (Edit-rules-cover-all / Write-never-matched
  trap; deny-first; "*" glob; cwd anchoring); systemd-analyze calendar TZ probe; installed
  units + enabled state checked; reuse probe RE-RUN for ф3-only concepts (output saved to
  others/research/reuse-probe-2026-07-22-f3.txt); all four dry cards shards + registry read.
  Deps verified: Claude Code CLI (help+probes+docs) · permissions rules (official docs
  fetch) · systemd OnCalendar TZ (systemd-analyze) · git worktree/cherry-pick (T6 sandbox
  probes scheduled — exercised in-repo mechanism) · asyncpg/store (existing exercised code) ·
  lib-checkout-claim (source read, line-cited).
  look-back: the one cheaply-unverifiable fact (advisor consult JSONL shape) is explicitly
  flagged unverifiable-at-Plan → T12; no silent deferral remains.
- [x] Step 4: DONE — design re-reviewed for ф3 completeness; 17 ambiguities resolved in the
  Clarify log incl. two genuine reconciliations (deterministic conductor vs "Opus head";
  tool-less verifier vs "reruns the probe") — both resolved WITHIN the design's own
  sentences, no design change needed, owner asked NOTHING (plan-stage rule).
  look-back: probed the live queue and found all 25 open rows have probe IS NULL — turned
  that into the probe-format convention (Clarify 3) instead of leaving the executor to
  discover it; checked error branches list twice (timeout/garbage/no-commit/conflict/
  budget/doors/owner-live/unparseable-probe all have task steps).
- [x] Step 5: DONE — plan written to docs/development/plans/2026-07-22-selfheal-f3-plan.md
  per superpowers:writing-plans structure with dev-plan overrides (path, no executor
  header, no end question): 12 TDD tasks, exact files/argv/SQL/test code, spec-coverage
  map, no placeholders.
  look-back: rechecked every task carries failing-test → run cmd → impl → pass → commit
  and a DoD with concrete values; T10's system-state step lists exact reversible commands.
- [x] Step 6: DONE — self-verify gate run in main context; 16 items PASS recorded in the
  plan's `## Self-verify (gate — Plan)` block; fresh-eyes pass found and FIXED 3 defects
  before the gate: verifier branch missing from the claude shim spec, harden-marker gate
  would block T10's command-file repoint (marker steps added), GREEN-verdicted decoy
  would have been merged to master (never-merge branch + test assertion added).
  look-back: re-grepped internal refs after the fixes (Clarify/Task ids still resolve);
  the three fixes are exactly the class the gate exists for — none survived into the
  committed plan.
- [x] Step 7: DONE — test scope pinned to the canonical full `pytest tests/` (testing.md §1)
  in T9/T12; per-task narrow runs are the edit loop only.
  look-back: no enumerated dir subset anywhere in the plan; T12 also reruns battery-c.
- [x] Step 8: DONE — this ledger; hand-off updated (NEXT: Execute) + backlog row synced +
  one process-observations row appended (dead scratch citations in a long-lived design);
  commits: plan+ledger work commit first, hash into hand-off checklist, then docs commit.
  look-back: verified the hand-off hash rule (work commit committed before the checklist
  tick) and that the observations count is stated in the hand-off (1 row).
