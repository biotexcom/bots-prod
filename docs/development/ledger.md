# Ledger — tooling-dry-2 · Post-work session · 2026-07-09

Post-work ran in worktree `/root/clinic-bot-dry-2` (branch `dry-2`), base `648abe37`
(merge-base with master). The branch diff is 4 dev-* skill `.md` + 2 hook `.sh`
(message text + the owner-authorized reuse-verdict gate) + 1 drift-lock `.py` + docs.
Ran the phase's OWN renumbered 0→9 gate (loaded from the worktree by explicit path;
gates go live for interactive sessions only at merge — C7). One review fix committed.

## Step ledger
- [x] Step 0: DONE — full `uv run pytest tests/` → **6071 passed, 1 xfailed, 25.96s**
  (fresh). Anti-reward-hacking: `git diff 648abe37..HEAD -- tests/` is a single NEW
  drift-lock file (source-grep asserts) — no weakened or deleted assertion.
- [x] Step 1: DONE — `/lint` on the changed set: ruff check + `ruff format --check` +
  mypy on `tests/tooling/dry/test_gate_wiring_drift.py` → all clean; `bash -n` on both
  edited hooks (`require-selfverify.sh`, `dev-ledger-gate.sh`) → syntax OK.
- [x] Step 2: DONE — conditional gates, NONE triggered (stated explicitly): no
  migration/repo/SQL (`/db-audit` N/A) · no `bot.*`/aiogram update-type (`/mock-sync`
  N/A) · no feature flow (`/e2e` N/A) · no hot path (`/perf` N/A) · the edited skills
  are dev-*PROCESS* skills, not a feature spec/manager-skill/LLM-brain, and design
  §4.10 marks doc-finalize N/A (Execute already ran skill-creator→/harden-skill
  validity on all four). Diff touches only `.claude/` + `docs/` + `tests/tooling/`.
- [x] Step 3: DONE — dry gate `bash tooling/dry/check.sh` by explicit worktree path →
  **EXIT 0, "== dry gate: GREEN =="**, ast-grep canary hit, 3 rule-tests pass, jscpd
  86 pairs / **0 new** / 0 healed, registry 118 rows, all SIZE ratchets OK; `git status`
  clean after (idempotent). The rule-of-three candidates listed are pre-existing
  `potential_pipeline` state (this phase touched no `apps/`/`libs/` code — 0 new debt).
  Do-or-drop sweep: no `### dry` backlog section exists (mechanism is 1 day old) → N/A.
- [x] Step 4: DONE — `/test-quality`: no production service changed (hypothesis
  property-tests N/A). Re-ran the hook behavioural matrix FRESH in an isolated scratch
  git repo (not trusting Execute's ledger): design gate **new-no-verdict=2 · with=0**,
  REUSE-CATALOG plan gate **missing=2 · present=0** → matrix **2/0/2/0**. No failing
  example to fix. (This gap-closing is followed through in Step 6.)
- [x] Step 5: DONE — `/audit`: `pip-audit` N/A (no `pyproject`/`uv.lock` change) ·
  `bandit` on the one Python file = 19× **B101 assert_used** only (test assertions;
  Low, benign — no Med/High) · secret-scan on the full diff → none · `tighten-types`
  → the file is fully annotated (`_read(rel:str)->str`, `_ROOT:Path`, tests `->None`) ·
  `try-except` → no blocks in the diff · complexity/dead-code → trivial · pre-mortem on
  the two hooks (`--diff-filter=A` exempts shared multi-phase designs; worktree-bypass
  is a pre-existing known limitation already filed for the owner) → no NEW high-
  confidence reachable issue. No blocker.
- [x] Step 6: DONE — `/pr-review-toolkit:review-pr`, 6 orthogonal subagents on
  `648abe37..HEAD` (subagents available; the only step that allows them). code-reviewer
  / silent-failure-hunter / code-simplifier / type-design-analyzer → **no defect** (the
  reuse-verdict gate fails SAFE, verified by execution; `exit 2` inside the here-doc
  `while` loop terminates correctly). Findings triaged via `receiving-code-review`:
  · comment-analyzer + code-reviewer flagged 2 now-stale *comments* in
    `require-selfverify.sh` (`:18-21` "plan doc" narrowness, `:81` "three always-required
    gates") — both on lines NOT in this phase's diff → editing an owner-governed hook
    beyond the §4.8 + reuse-verdict authorization → **owner-proposal, not applied**.
  · pr-test-analyzer (6/10): the drift-lock matched substrings that also live in
    comments, so the reuse-verdict gate + `DIRTY_DESIGNS` bypass could silently regress
    with the suite green (the silent-GREEN gate-hole class dry-1 fixed twice) → **FIXED**
    on this phase's own (non-owner-governed) test: added
    `tests/tooling/dry/test_reuse_verdict_gate_behaviour.py` (pipes fake PreToolUse JSON
    through the real hook; 7 exit-code assertions, **mutation-proven** — inverting the
    verdict grep flips the no-verdict case 2→0) + anchored
    `test_design_reuse_verdict_gate_in_hook` to the executable lines. Fix commit `f947a2b8`.
- [x] Step 7: DONE — final verify: full `uv run pytest tests/` → **6078 passed,
  1 xfailed, 22.57s** (+7 behavioural); ruff + mypy on the changed Python → clean.
- [x] Step 8: DONE — `/commit`: the Post-work fix committed as `f947a2b8`
  (`test_reuse_verdict_gate_behaviour.py` + `test_gate_wiring_drift.py`), stage + commit
  in separate Bash calls with explicit pathspec (worktree hook discipline).
- [x] Step 9: DONE — close. citation-sweep: doomed files `2026-07-08-tooling-dry-2.md`
  (plan) + `handoff/tooling-dry-2.md` → grep across `docs/ .claude/ ai/ apps/ libs/`;
  every hit is either being deleted with them (backlog row, hand-off, plan) or overwritten
  (this ledger), the only survivor being `process-observations.md` which uses the phase
  NAME as a retro-evidence label (not a file-path citation) → 0 hits to repoint, no
  owner-governed reference. Deleted: plan + hand-off + the dry-2 backlog row. KEPT both
  designs (design deleted only at its LAST phase — but both are live: shared
  `2026-07-08-tooling-dry-design.md` is a dependency of the pending edit-rights-governance
  ("Supersedes … §8 step 4"), seed `2026-07-08-dry-tooling-design.md` is cited by
  CLAUDE.md:19); made the edit-rights backlog row reference both full paths so they stay
  reachable (orphan-sweep-safe). This is the LAST phase of the dry design's slice →
  seed nothing. Not merged, not deployed (both owner-gated).

## ⚠️ Owner — proposals (review after the fact)
- **Post-work added committed behavioural coverage** (`f947a2b8`) — revisits the Plan
  decision (plan line 499: "string-grep ≠ behaviour; these probes ARE the behaviour",
  canaries not committed). The canaries proved the gates fire ONCE at phase time but gave
  no regression protection; pr-test-analyzer showed the gate could silently die with the
  drift-lock green. The new behavioural test is a permanent guard on THIS phase's own
  test surface (no owner-governed file touched). Flagged for awareness.
- **Two stale comments in `require-selfverify.sh`** (owner-governed hook, NOT edited):
  `:18-21` "Bypass guard" header still says "plan doc" though the block now guards plan
  AND design docs; `:81` "the three always-required gates" while `REQUIRED_GATES` now
  holds eight. Both pre-existing / on lines outside this phase's diff → propose a comment
  accuracy fix (owner decides).
- **Kept both dry design docs** — recommend the owner confirm the keep-until-edit-rights
  policy (delete both at edit-rights-governance's Post-work), or authorize deleting the
  shared design to git-log now.
- Pre-filed at Plan (for the retro, still ⏳ in `process-observations.md`): hooks derive
  repo root from session cwd → sibling-worktree commits bypass the plan/ledger gates;
  multi-phase design texts rot between phases.
