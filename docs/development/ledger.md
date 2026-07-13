# Dev-cycle ledger — conveyor-2-brain-pack (ф1а) · Post-work stage · 2026-07-13

Phase range: `4d8cc59a..HEAD` — Execute `7ccca6e0` `c3dd49d1` `c6cc835d` `002304bd` `c81f5cf7`
`b298a9b5` `047611c2` `77e7a6e6` → Post-work `08adecdf` `f3524c54` `fcbcde3b` (+ this docs commit).

## Step ledger
- [x] Step 0: DONE — full suite `pytest tests/` → **6272 passed, 1 xfailed** (24s). Anti-reward-hacking
      read of `git diff 4d8cc59a..HEAD -- tests/`: purely ADDITIVE (2 new test files + 1 service pin);
      no assertion weakened or deleted.
- [x] Step 1: DONE — ruff check + mypy clean. `ruff format` REPAIRED 2 files Execute had left
      unformatted (the `uzbek_latin.py` char map, a missing blank line in the lab test) — verified the
      formatter IS the house standard (the repo is 1459/1468 format-clean), so this is repair, not churn.
- [x] Step 2: DONE — triggers evaluated, none skipped silently. `/db-audit` NOT triggered (no
      migration/repo/SQL in range) · `/mock-sync` NOT triggered (no `bot.*` call, no update type) ·
      `/e2e` NOT triggered (no handler/feature/flow file — the change is inside a service method) ·
      `/perf` NOT triggered (`record()` runs once per intake). DOC-ARTIFACT gate TRIGGERED:
      `dev-ai-brain` self-review on the 4 brain files (all 6 code-parsed interface tokens —
      `[[CONFIRM]]`, `[[TOAST:`, `[[FACTS:`, `[[PHOTO`, `OUTPUT-LANGUAGE:`, `ROLE: producer` —
      re-grepped byte-identical); `dev-system-spec` self-review on `intake.md` / `logging-events.md` /
      `surfaces.md` (every cited `file·symbol` re-grepped live; event name + fields match the code).
      `dev-manager-skill` N/A — the lab manager skill says nothing about the description's script (grep empty).
- [x] Step 3: DONE — `tooling/dry/check.sh` GREEN (jscpd 0 new pairs · ratchets OK · registry OK ·
      cards fresh). delta read: 0 new symbols since last commit → 1 card candidate
      (`apps.lab.services.uzbek_latin`) → the card SHIPPED as `libs.core.uzbek_latin` after the move
      (the catalog's own `test_lock2_every_public_libs_module_has_card_or_allowlisted` demanded it).
      Probe cross-check recorded: `kpi record hit` (the radar found 0 new pairs, corroborating the
      phase's reuse probe «no existing transliterator, build new»). hatches +0 → no owner proposal.
      The `### dry` backlog row is 1 day old (do-or-drop 2026-08-12) → nothing to sweep.
- [x] Step 4: DONE — 3 hypothesis property tests whose oracle is INDEPENDENT of the implementation
      (`unicodedata`, generating from every codepoint Unicode calls Cyrillic). RED immediately on «Ԁ»
      (U+0500): the guard scanned U+0400–04FF only — **256 of 507 Cyrillic codepoints caught, 251
      LEAKED** — while its docstring, `intake.md` and the brain rule all stated the contract as
      ABSOLUTE. Fixed in PRODUCTION (never the test): `_CYRILLIC_RANGES` now covers 507/507 (verified).
      Manual mutation analysis: 7 mutants → 7 killed, after deleting `_is_cyr_upper`, which the analysis
      exposed as an EQUIVALENT mutant (dead logic — `str.isupper()` is already script-agnostic).
- [x] Step 5: DONE — radon A(3.5) (worst B(8), under the C threshold) · vulture: no dead code ·
      bandit: clean · `tighten-types`: nothing to tighten · `try-except`: the diff introduces ZERO
      try/except · pre-mortem: `_MAP` proven complete for Uzbek-Cyrillic (35) and Russian (33) — no
      letter of either is ever dropped; and the guard's narrow scope is CORRECT, because the sibling
      model fields (`analysis_name`, medical `parameters`) are legitimately Russian, read verbatim off
      a Russian form. `pip-audit`: 1 advisory (`click` CVE — reachability VERIFIED unreachable:
      `click.edit()` is never called, our tree never imports click) → recorded with reason + owner
      proposal. `gitleaks git --log-opts=4d8cc59a^..HEAD` → **no leaks found** (BLOCKING gate passed).
- [x] Step 6: DONE — 6 orthogonal reviewers on the PHASE's commit range (never `main..HEAD`), all
      `model: sonnet`; the 2 mutating ones (code-simplifier, pr-test-analyzer) in `isolation: worktree`
      with `PG_TEST_NS`, the 4 read-only ones in the shared tree. Findings triaged per
      `superpowers:receiving-code-review` — 6 ACCEPTED, 2 REJECTED with reasoning (a `LatinText`
      NewType — identity at runtime, enforces nothing, YAGNI for one write path; persisting the
      pre-guard original in the event JSONB — `seen_description` is prose, not the medical values, so
      the new WARNING carries the right weight). Accepted: the lossy-drop path is now LOUD
      (`uzbek_latin_guard_dropped_char` WARNING) · `_MAP: Mapping` (mypy refuses a write to the table
      the guarantee rests on) · `lab_source` overwritten unconditionally like `duplicate_of` (fix-2a's
      proven forge-vector discipline) · the slice-idiom lookahead · 3 tests for mutants the 50-test
      suite let through SILENTLY (the guard skipped on REJECTED files — which DO render a trail row;
      the log event deleted — it IS the leak-rate metric; the guard firing unconditionally) · and the
      comment-analyzer's catch on my OWN commit: I wrote «161 of 507 leaked»; the truth is 251.
      4 mutants applied after the fixes → 4 killed.
- [x] Step 7: DONE — `pytest tests/` **6281 passed, 1 xfailed**; ruff + ruff-format + mypy clean on
      every changed file; dry gate GREEN. NOTE: the first final-verify run showed «3 failed» — a
      PHANTOM red caused by the step-6 reviewer worktrees still being on disk (repo-wide `rglob`
      drift-locks walk the worktree COPIES of the repo). Worktrees removed + the merged
      `worktree-agent-*` branches deleted; the re-run is the green above. Recorded as a
      `dev-post-work` rule-gap row in process-observations.
- [x] Step 8: DONE — Post-work fixes committed: `08adecdf` (the guard keeps its own absolute promise:
      507/507) · `f3524c54` (the six-reviewer findings) · `fcbcde3b` (OWNER GO in chat: the guard moves
      to `libs/core/uzbek_latin.py` and closes the SECOND seam — `brain_dialog`'s body + `[[TOAST:]]`
      when the turn's OUTPUT-LANGUAGE is `uz`; `[[FACTS:]]` deliberately NOT guarded, a `ru` turn never
      touched, both pinned by tests). A parallel session's dirty `dry-4` brief was kept OUT of every
      commit (explicit pathspec). INTEGRITY NOTE: the move commit first landed as `a7f07068` with the
      RENAMED file carrying its PRE-edit blob (the `git mv` staged old content; my edits were not
      re-staged before commit) — so HEAD imported `guard_uzbek_latin` from a module that did not define
      it. Caught at Step 9 by re-reading the committed blob (not trusting the working-tree «6281
      passed»). AMENDED `a7f07068`→`fcbcde3b` with the tested content; suite re-run green on the
      amended tree; all doc hash citations repointed. Never pushed, so amend was safe.
- [x] Step 9: DONE — citation-sweep: `2026-07-13-conveyor-2-brain-pack-plan.md` +
      `handoff/conveyor-2-brain-pack.md` → 4 hits repointed (the design's closing note + its §4.23-H
      disposition now cite `git log` + the ф1а sha range; this ledger rewritten; the backlog row
      deleted). Plan + hand-off + backlog row DELETED (`git log` is the archive); the MULTI-PHASE design
      SURVIVES (it lives until ф9's Post-work) and now carries the ф1а closure. Orphan sweep: every file
      left in `plans/` + `handoff/` is reachable from a backlog row. Worktree-branch sweep: both
      `worktree-agent-*` branches were fully merged into master (0 commits ahead) → deleted. ф2
      `conveyor-2-capture` hand-off RE-POINTED (not duplicated): §4.23-H marked CLOSED, the stop-condition
      on ф1а cleared, the stale ф1 proposals block replaced with what is genuinely open, and the ф1а
      gotchas added (the worktree phantom-red · separate stage+commit · a brain edit is not a guarantee ·
      a guard's oracle must be independent). 2 process-observation rows appended.
