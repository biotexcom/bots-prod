# Dev-cycle ledger — conveyor-2-capture (ф2) · Post-work stage · 2026-07-13

Phase code range: `6309a323..24f44590` (13 commits). Post-work commits: `9870cd66` (pre-dispatch
fixes) · `9dbe87f7` (reviewer fixes) · this docs commit (close). NOT deployed.

## Step ledger
- [x] Step 0 (verify-gate): DONE — full `pytest tests/` = 6321 passed, 1 xfailed, exit 0. Test-diff
      anti-hack: read the deletions in the phase's test diff — all are signature/count updates
      (provider count 9→10, migrations 36→37) or `payload ==` assertions STRENGTHENED with the new
      `dialog_id` key (still exact-dict equality, no subset weakening). No reward-hacking.
- [x] Step 1 (/lint): DONE — ruff check clean; ruff format collapsed one wrapped `logger.exception`
      in `recorder.py` (the `24f44590` self-audit fix was unformatted); mypy clean on all 21
      changed source files.
- [x] Step 2 (conditional gates): DONE — `/db-audit` TRIGGERED (migration 006 + repo.py) → PASS,
      2 advisory notes (speculative `idx_brain_dialogs_outcome`; non-txn 2-stmt `find_or_create`
      safe under single-writer registry). `/mock-sync` NOT triggered (no new `bot.*`/update-type).
      `/e2e` TRIGGERED (flows changed) → 15 capture-touched E2E green; producer E2E drains the DI
      recorder and asserts `outcome=confirmed`. `/perf` advisory → capture write path is
      put_nowait fire-and-forget, only `open()` awaited (D2) — no findings. Doc self-review
      (`dev-system-spec`) → `capture.md` verified 100% match (7 log events, `_RESULT_INLINE_CAP=8000`,
      party map, all symbols re-grepped); no manager-skill/brain (capture invisible).
- [x] Step 3 (dry gate): DONE — `tooling/dry/check.sh` = GREEN (86 jscpd pairs, 0 new;
      registry/size/symbols `--check` OK). delta read: 0 new symbols, 0 card candidates (index
      regenerated at Execute knowledge-sync). Probe cross-check: 0 new jscpd pairs → nothing to
      record; `kpi.json` is owner-dirty (do-not-touch) → no `kpi record`, left untouched. Hatches
      0 (+0). Cards freshness report-only. Do-or-drop: no `### dry` row older than 1 month.
- [x] Step 4 (/test-quality): DONE — manual mutation on `recorder.py`: 5 mutations, 3 killed, 2
      SURVIVED (close-idempotence guard + `merge_context_once` once-guard) → added
      `test_close_is_idempotent_per_handle` + `test_merge_context_once_enqueues_at_most_one`
      (commit `9870cd66`); both mutants now killed (verified: 1 failed each). Property-based:
      marginal here (monotonic seq counter + total `party_for_surface` map, both pinned).
- [x] Step 5 (/audit): DONE — bandit clean; pip-audit no vulnerabilities; gitleaks (range
      `6309a323^..HEAD`, 15 commits) no leaks (BLOCKING gate passed). Complexity: `send()`
      F(51) → recorded with reason, referred to code-simplifier (now E(32)). Dead code: 1 vulture
      hit (`SessionStore`) = false positive (string-cast, pre-existing). try/except: all broad
      catches in capture code are sanctioned logged patterns. 3 items handed to Step 6 reviewers.
- [x] Step 6 (reviewer fan-out): DONE — 6 reviewers on `sonnet` over `6309a323..HEAD` (2 mutators
      in worktrees, 4 read-only). Findings processed via `receiving-code-review`: 8 APPLIED
      (QueueShutDown write-after-close guard; open() TOCTOU re-check closing the loser;
      consumer-crash handle eviction; `_apply` unknown-op log; `capture_outcome` str→DialogOutcome;
      lab `_run_operator` try/finally leak fix; adopt send() 51→32 extraction; 8 new tests) — all
      mutation-verified — and 5 DEFERRED with reasons (owner-proposals in this close commit body).
      Yield ~20+ fixes (no collapse → sonnet justified). Worktrees + branches removed.
- [x] Step 7 (final verify): DONE — full `pytest tests/` = 6331 passed, 1 xfailed, exit 0; ruff +
      mypy clean on all 21 source + 5 test files. Fresh evidence after every fix.
- [x] Step 8 (/commit): DONE — post-work fixes committed `9870cd66` (pre-dispatch: format +
      mutation tests + dry regen) and `9dbe87f7` (reviewer fixes). Explicit pathspec every time;
      `kpi.json` + `dry-4-research-brief.md` (owner-dirty) never staged. `git add`/`git commit`
      separate calls.
- [x] Step 9 (close phase): DONE — citation-sweep: `2026-07-13-conveyor-2-capture-{design,plan}.md`
      + `handoff/conveyor-2-capture.md` → the only KEPT-file hits were in the parent design
      `2026-07-09-conveyor-2-doctor-design.md` (CURRENT-phase + fresh-session pointers), repointed
      to `handoff/conveyor-2-lab-enrich.md` + a ф2-closed note; all other hits were inside the
      to-be-deleted files themselves. Deleted the ф2 design + plan + hand-off + backlog row (KEPT
      the multi-phase parent design). Orphan sweep: no conveyor-2 orphans. Worktree-branch sweep:
      `worktree-agent-a586a4cbe8da4b0bc` deleted (content adopted into `9dbe87f7`; tip `9870cd66`,
      no unique commits); the other reviewer worktree auto-cleaned. Seeded ф3 hand-off
      `conveyor-2-lab-enrich.md` (NEXT: Design). This ledger + close committed separately.
