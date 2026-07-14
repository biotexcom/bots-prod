# Dev-cycle ledger — conveyor-2-core (ф4) · Post-work stage · 2026-07-14

Phase diff = the ф4 commit range (Execute `6074f781`..`62faec33`, hand-off `f5476325`),
NOT `main..HEAD`. Interleaved parallel-dry commits filtered out by ф4 sha / pathspec.

## Step ledger
- [x] Step 0 (verify-gate): DONE — full `pytest tests/` = 6506 passed / 1 xfailed (baseline,
  matches hand-off). Anti-reward-hacking: read every ф4 test-diff removal — all legitimate
  behaviour changes (👑 icon swap T6, migration count 37→39 T1, `_valid_blood_type` signature T4);
  the `_general_to_none` drift-lock was STRENGTHENED 4→5, not weakened. No weakened/deleted
  assertions.
- [x] Step 1 (/lint): DONE — ruff+mypy on all 126 changed files. Fixed 19 strict-mypy test-typing
  errors + 2 E501 + 1 RUF059; extracted the two doctor folds' verdict handlers to clear C901
  (compute_doctor_1st) / PLR0912 (compute_doctor_2nd) by REDUCING complexity, not noqa (which
  would grow the dry SIZE ratchet). `main.py::lifespan` C901/PLR left as pre-existing (15>10 at
  base `b3008db0`; ф3 Post-work precedent obs 9027 = record, not refactor). Final ruff+mypy CLEAN.
- [x] Step 2 (conditional gates): DONE — TRIGGERED + run: `/db-audit` (migrations FK-indexed,
  correct types, partial indexes correct; repos UPSERT/FOR-UPDATE CAS/`$1`; collected_set
  loop-queries index-backed, once-per-girl — no blocking finding), `/mock-sync` (only new surface
  `send_media_group` fully mock-covered: routing + <2-item 400 + 2 feature tests; doctor uses only
  callback_query; no direct bot.* — no fix), `/e2e` (new doctor-dispatch flow: happy + failure E2E
  scenes, both green), doc re-verify (dev-system-spec: doctor spec has description + floor-list +
  cited symbols exist; dev-manager-skill 51 lines; all doc drift-locks green in the Step-0 suite).
  NOT triggered: `/perf` (dispatch = one girl/background, sweep tiny set — plan §1 SKIP proof).
  `dev-ai-brain` N/A (no LLM surface in ф4).
- [x] Step 3 (dry gate): DONE — `tooling/dry/check.sh` EXIT=0. Healed 1 NEW jscpd clone (the two
  doctor blue-wait renderers → shared `build_doctor_wait_line`); SIZE ratchet restored to baseline
  (C901 52/52, PLR0912 10/10) via the fold extractions; registry+symbols `--check: OK`, hatches
  +0. Delta read: 1 new symbol (`build_doctor_wait_line`), 0 card candidates. Probe cross-check:
  1 radar pair (doctor wait-line) NOT predicted by the Plan probe (sibling files born in Execute)
  = a MISS, healed here; recorded as a process-observation, NOT written to dry-4's `kpi.json`.
- [x] Step 4 (/test-quality): DONE — 3 manual mutations on changed services, all KILLED: fold
  verdict-set (compute_doctor_1st, 3 tests), dispatch idempotency guard (8 tests incl. E2E),
  composer album-max (test_eleven_clean_analyses_split). Reverts via edit-back (never git checkout).
- [x] Step 5 (/audit): DONE — gitleaks (BLOCKING) no leaks (33 commits); bandit clean (no high/med).
  Advisory-recorded: radon `compose_delivery` D21 / `_main_uzi_message` C20 (project's ruff C901
  gate accepts them — intentional pure-composer branching T9); `setuptools` CVE PYSEC-2026-3447
  (pre-existing build dep, ф4 added no deps, not runtime-reachable — owner bump). vulture
  `method_name` = structlog processor-signature param (false positive). tighten-types: mypy strict
  clean.
- [x] Step 6 (review-pr + receiving-code-review): DONE — 6 reviewers on the phase range (sonnet;
  2 mutators in worktrees). Fixed the actionable set (video-catch broadened for GoogleAPI/Auth
  errors + test; 3 missing logs; docstring-honesty ×7; `_duty_for_program` match/assert_never;
  cfg-None seatbelt test) — commit `5bfc88d2`. Deferred with reason → owner-proposals in the ф5
  hand-off: the double-dispatch advisory-lock (collides with LOCKED at-least-once + needs
  migration), the 5 code-simplifier refactors, type-design hardening, 2 test-boundary gaps.
- [x] Step 7 (final verify): DONE — full `pytest tests/` = 6508 passed / 1 xfailed (+2 new tests);
  ruff+mypy CLEAN on all changed files. (The 4 transient reds were 3 reviewer-worktree drift-lock
  false-positives + a stale symbol shard — resolved by the worktree sweep + dry regen.)
- [x] Step 8 (/commit): DONE — Post-work fixes in `14f7809b` (steps 1-5) + `5bfc88d2` (step 6).
  Both pathspec-staged; dry-4's `kpi.json` + research brief kept out of every commit.
- [x] Step 9 (close phase): DONE (this commit) — citation-sweep: the sole external ref to the
  deleted ф4 docs (parent design status paragraph) repointed to the ф5 hand-off + ф4 marked
  CLOSED; deleted the ф4 plan + hand-off + single-phase design + backlog row; orphan sweep clean;
  worktree-branch sweep done (reviewer worktrees + branches removed; code-simplifier work was
  uncommitted, captured in owner-proposals); seeded ф5 `conveyor-2-verdict.md` (NEXT=Design) from
  parent §4.23-A ф5; 3 process-observations appended.
