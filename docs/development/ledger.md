# Dev-cycle ledger — conveyor-2-brain-pack (ф1а) · Plan stage · 2026-07-13

## Step ledger
- [x] Step 1 (read everything): DONE — hand-off `conveyor-2-brain-pack.md` in full; design
  §4.22 + §4.23 (lines 1919–2273) incl. §4.23-H/-A/-B/-C/-E + the «New components» re-probe
  record; `others/acceptance/METHOD.md` + `README.md` + `sweep/runs/SUMMARY-compare.md` +
  `probes.py` docstring; ALL 12 target-corpus brain files (normalizer CLAUDE.md + its 8 rules,
  conductor, dialog-output, messaging, uzbek-latin) + qa-assistant CLAUDE.md; source:
  `apps/qa/providers/qa_provider.py`, `apps/potential/providers/normalizer.py`,
  `claude_process_manager.py` ctor + `_read_brain` (:117–201), `normalizer_surface.py`,
  `brain_dialog.py` seam (:303) + marker constants (:56–69), `config.py` `ai_root` (:130);
  tests: `test_brain_corpus_integrity.py`, `test_brain_dialog.py` (:703–740),
  `test_normalizer_brain.py`, `test_lab_providers.py` (:100–179),
  `test_qa_provider_{brain,model}.py`, `e2e_harness.py` (:64, :147).
- [x] Step 2 (skill audit): DONE — READ: `dev-ai-brain`, `python-idioms`,
  `error-handling-patterns`, `structured-logging`, `python-testing-strategies`, `dry`
  (probe + registry + qa shard), `superpowers:writing-plans`, `dev-hand-off`. SKIPPED with
  one-line proof each (recorded in the plan's §Skill audit trail): layered-architecture,
  design-patterns, async-python-patterns, telegram-features, mock-telegram-server,
  postgres-patterns, redis-patterns, fastapi-patterns, test-quality, python-performance,
  docker-patterns ×2, context7 (no external library surface newly exercised).
- [x] Step 3 (best solution + reuse + ledger): DONE — External-API ledger: ALL in-repo deps
  (`ClaudeProcessManager(common=)` `claude_process_manager.py:162-201` · `Settings.ai_root`
  `config.py:130` · MagicMock consumer-shape proven by a LIVE probe: constructed
  `QAProvider().process_manager(get_settings(), MagicMock())` → printed `common = ()`, Latin
  needle absent). Reuse probe RE-RUN 2026-07-13 (`tooling.dry.probe.reuse_probe`, query «qa
  provider common brain fragment include uzbek latin…») → no functional twin; mirror the 4
  existing `common=` provider sites + the `test_lab_providers.py:122` equality-pin pattern.
  Relocation path-grep: N/A — nothing moved/renamed.
- [x] Step 4 (design re-review): DONE — the hand-off's one ⚠️ fork (sender's-language vs
  `OUTPUT-LANGUAGE`) VERIFIED at the code seam before planning any edit
  (`brain_dialog.py:303-304` + `messaging.md`) → two TRUE rules about two objects → Task 3
  NAMES the objects, never unifies. The docstring-vs-builder fork closed docstring-only
  (§4.23-H item 6 parks the refactor). Clarify log = 6 items, none open. No design defect →
  no return to Design.
- [x] Step 5 (write the plan): DONE — `superpowers:writing-plans` invoked; plan saved to
  `docs/development/plans/2026-07-13-conveyor-2-brain-pack-plan.md` — 6 tasks (budget ~6–8,
  hatch 16), draft wording for every brain edit + binding interface tokens and verified
  «Title» citation targets, TDD RED→GREEN for the one code task, belt task with the LOCKED
  pass bar (probe 7 red · probe 3 local · baseline `runs/after/`).
- [x] Step 6 (self-verify gate): DONE — `## Self-verify (gate — Plan)` block complete, all 16
  items PASS/N/A with proof; the fresh-eyes pass found and FIXED two plan defects (T5 Step 10
  was a self-correcting step — rewritten declaratively; T4 Step 5 used ellipsis — made
  explicit). Cross-ref grep (`Task [0-9]`, `Clarify #`) and placeholder grep
  (`TBD|TODO|fill in|handle errors|appropriate`) → clean.
- [x] Step 7 (test scope): DONE — canonical `pytest tests/` pinned in Global constraints and
  in every task's full-suite step; subsets allowed only for the edit loop.
- [x] Step 8 (finish): DONE — this ledger written and staged into the finish commit; hand-off
  updated (Plan ticked with the work-commit hash, sections re-aimed at Execute,
  `NEXT: Execute`); backlog ф1а row synced; pathspec commits, stage and commit as separate
  calls. process-observations rows appended this session: 0 (stated in the hand-off).
