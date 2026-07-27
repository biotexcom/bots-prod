# Ledger — conveyor-2-fix-4 · Post-work session (2026-07-27, Fable)

Stage: Post-work for fix-4 «doctor delivery & cards» (`dev-post-work`), phase range
`3c5c3007..690ac7b1` (19 commits) + follow-ups `ab0e06d6` `ca9d84aa`. Ran in worktree
`postwork-fix4` (checkout-claim: the fix-5 Design session holds the main checkout —
`dev-setup.md` parallel-sessions rule); merged to `master` at close. Post-work commits:
`980b38c3` (steps 1–5) · `5bbf179b` (simplifier cherry-pick) · `c143ee7e` (step 6) + this
docs commit.

## Step ledger

- [x] Step 0: DONE — full `PG_TEST_NS=fix4pw uv run pytest tests/` → 7942 passed, 2 skipped,
  1 xfailed in 35.85s (matches the hand-off's baseline). Anti-reward-hacking: 36 removed
  assert lines in the phase's test diff, every one a documented behaviour inversion with an
  inverted replacement guard verified present (never-pin: `assert "pin" not in calls`,
  `pin_chat_message.assert_not_awaited`; caption-on-last; video-last; download-not-skipped).
  look-back: I checked removed asserts had REPLACEMENTS, not just reasons — the two spot-reads
  (commit_verdict_surface pins, delivery captions) held; what I did not do is diff-read all 21
  test files line-by-line, and step 6's analyzer later proved two assertions were silently
  WEAKENED (heal-pin, rebuild-pin `>=2`) — the lesson: a green replacement can still be a
  weaker one; only mutation probing showed it.
- [x] Step 1: DONE — ruff `All checks passed!` + format no-op on the 48 phase files; mypy: 11
  errors in 2 phase test files fixed (`ToolResult` annotation, `Mapping[MessageId,
  TelegramUserId]` cast, `cast(int, fetchval)`) → `MYPY CLEAN`; affected 18 tests green.
  look-back: the errors were batch-run-only (single-file mypy at Execute missed the module
  graph) — I checked whether they were phase-introduced (formatting-only diff, so inherited)
  but fixed them anyway since /lint's contract is clean-on-scope.
- [x] Step 2: DONE — triggers stated: /db-audit RAN (clean on delta: no migrations; §20-compliant
  additive JSONB keys with glyph fallback; IN-list widening changes no index story; inherited
  service-layer SQL noted) · /mock-sync RAN (aiogram pin unchanged; FSInputFile multipart parity
  proven at `server.py:125-135` + `test_send_document_feature.py`) · /e2e RAN (11 scenarios
  green; fixed the silently-weakened verdict-pin assertion + stale docstring in
  `test_verdict_flow_e2e.py`) · /perf RAN (no phase findings; 1 inherited PERF401 advisory,
  fix-1 code, cold path — recorded not fixed) · spec-template gate RAN (133 citations
  re-grepped → 1 stale fixed in `verdict.md`; retired-behaviour marker sweep clean; RU/UZ
  pairs on UI strings verified). NOT triggered: user-template (no manager skills touched),
  brain-template (no `ai/**` — polygon-only rule).
  look-back: my first citation-verifier had a digit-less regex and wrong-file disambiguation —
  15 false positives; I re-ran with a fixed matcher before believing any of them. The habit:
  never act on a sweep whose false-positive rate you haven't sampled.
- [x] Step 3: DONE — `tooling/dry/check.sh` GREEN ×3 runs (canary hit, rule-tests 3/3, jscpd
  85 pairs 0 new 0 healed, size+symbols ratchets OK, registry/feature index staged). delta
  read: 0 new symbols, 0 card candidates. Probe cross-check: 0 new radar pairs → recorded
  `kpi record hit` (runs 48 · hits 12 · misses 1). hatches: 0 (+0) → no owner-proposal line.
  Do-or-drop: `### dry` table EMPTY. Cards: restamped 2 phase-caused stale (delivery →
  `5bbf179b` after the cherry-pick moved it again; group_sender → `80f77686` + the fix-4
  InputFile upload line); 5 stale remain, all inherited (report-only).
  look-back: the delivery card went stale TWICE in one session (ab0e06d6, then my own
  cherry-pick) — restamp LAST, after the final code commit, or you restamp into staleness.
- [x] Step 4: DONE — 2 new test modules: `test_delivery_naming_properties.py` (4 hypothesis
  properties over `panel_filename`) + `test_committed_payload_decode.py` (8 glyph-recovery
  cases — the §20 fallback ran in tests with its OUTPUT never asserted). Both mutants proven
  killed LIVE: glyph-probe swap → 2 red; `index > 1`→`>= 1` → 4 red; reverted, 12 green.
  look-back: I proved kills by mutating production code and watching red — but the revert via
  `git checkout` later cost me (step 6): it wipes UNCOMMITTED fixes sharing the file. Mutate
  only on a clean file, or revert with a surgical sed.
- [x] Step 5: DONE — bandit -ll: 0 · vulture: only Protocol-param false positives · radon/lizard:
  8 CCN>15 blocks, all inside the green C901 50/50 ratchet baseline (the governing judge) ·
  tighten-types/try-except passes over the diff: 2 new excepts both narrow+logged (WARNING
  severity plan-ruled at line 117 — recorded as accepted) · pre-mortem: temp lifecycle verified
  context-managed; hand-off gotchas re-checked · pip-audit: no known vulnerabilities ·
  gitleaks `287fb7db^..HEAD`: 34 commits, no leaks.
  look-back: I nearly flagged the WARNING-severity download fallback as a finding before
  checking the plan — it was ruled there verbatim. Check the plan's rulings BEFORE drafting a
  finding against the code.
- [x] Step 6: DONE — 6 reviewers dispatched on Sonnet (read-only in shared tree; simplifier +
  test-analyzer in isolated worktrees, `PG_TEST_NS` per agent), pre-dispatch commit `980b38c3`.
  Yield: 3 correctness fixes (not-modified≠lost-twin — idempotency violation, confirmed
  reachable via the heal path's restart window; per-copy recreate isolation doctor+lab — an
  asyncpg error inside `_recreate_copy` escaped the Telegram-only `_DEGRADE_ERRORS` and took
  the VERDICT_COMMITTED write down; lab bind-before-pin) · 4 type fixes (checklist derived;
  preliminary composed backstop; verdict_glyphs assert_never; PostedFile.kind=FileKind) · 14
  new/strengthened tests incl. 5 mutation-proven gaps (heal/rebuild never-pin — mutant killed
  2 tests live; pre-fix-4 flat-checklist fallback — branch was deletable with 491 green;
  expects_pelvic false clinical warning; 974-boundary; document download-fallback) · 7 doc/
  comment fixes (commit_verdict_surface pin docstring, «re-pinned», 30→«every» ×3, ATTRIBUTED
  comment, count drop, dead `blood_header` deleted — its one caller died at T13) · simplifier
  cherry-pick `5bbf179b`. Push-backs with reasons: CommittedVerdict-kind enum refactor
  (fix-5 territory, shipped design documented) · ⚠️-render for corrupt kind (page+waiting is
  the docstring's ruled contract, now test-pinned) · a distinct preliminary glyph (nine-state
  grammar owner-pinned → owner table). All findings processed via
  `superpowers:receiving-code-review`; commit `c143ee7e`. Reviewer worktrees removed +
  pruned before this commit (`git worktree list` = main + postwork-fix4 only).
  look-back: the force-removed test-analyzer worktree resurrected when I messaged its agent
  for its held findings — its harness re-registered the path; I re-checked `git worktree
  list` before the close instead of trusting the earlier removal. Also: one reviewer's
  scope claim («blood_header died out-of-phase») was factually wrong — `git log -S` settled
  it in 10 seconds; verify reviewers' history claims, not just their code claims.
- [x] Step 7: DONE — after ALL fixes: full `pytest tests/` → **7973 passed, 2 skipped,
  1 xfailed in 28.08s** (+31 tests vs step 0); ruff `All checks passed!` + mypy clean over
  the 22 step-6 files; dry gate GREEN re-run.
  look-back: re-ran the FULL suite, not the touched subset — the step-6 production changes
  (card_ops semantics) could regress far consumers; 7973 green is the only claim-grade
  evidence.
- [x] Step 8: DONE — post-work fixes committed: `980b38c3` (steps 1–5) · `5bbf179b`
  (simplifier) · `c143ee7e` (step 6) — English conventional messages, files named, no
  secrets.
  look-back: three commits instead of one because step 6's dispatch rule requires committing
  BEFORE reviewers branch — the granularity is the rule's, not an accident.
- [x] Step 9: DONE — citation-sweep: `2026-07-24-conveyor-2-fix-4-plan.md` +
  `handoff/conveyor-2-fix-4.md` → grep across docs/ .claude/ ai/ apps/ libs/ found citations
  only in each other + backlog row 62 + this ledger — all deleted/rewritten together, 0
  external repoints needed. Deleted: plan + hand-off + backlog row (design SURVIVES — fix-5/
  fix-6 pending). No feature retired → no spec deletion. Orphan sweep: 7 hand-offs + 28
  plans all referenced by backlog rows, 0 orphans. Worktree-branch sweep: both reviewer
  branches deleted at step 6; only `worktree-postwork-fix4` remains (merges into master at
  close — the accepted-work merge, `dev-setup.md`). Seeded
  `docs/development/handoff/conveyor-2-fix-5.md` (NEXT: Design — IN PROGRESS in the parallel
  owner session; seed says so twice to prevent a double Design) + backlog row 62 status
  synced. Journaled to selfheal DB: 0 (stated — findings went to in-session repairs + the
  owner chat table).
  look-back: the fix-5 hand-off seed risked colliding with the LIVE fix-5 Design session's
  own completion write — I grounded the seed on its already-landed master commits and made
  «do not start a second Design» the seed's loudest line; the alternative (no seed) would
  break `dev-post-work`'s seed rule and leave a fresh session with no pointer at all.
