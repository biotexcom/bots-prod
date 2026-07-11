# Ledger — dry-3 · Execute session · 2026-07-11

## Step ledger
- [x] Step 1: DONE — `superpowers:executing-plans` invoked; plan `2026-07-11-dry-3.md` read in full + design §4.6/§4.8 + every Context-briefing ref (size_ratchet.py, jscpd/gate.py, registry modules, hook, both harness test files, scope_spike.py); `git log` checked — no prior Execute commits, clean start; 15 task todos created.
- [x] Step 2: DONE — all 15 tasks TDD (RED → GREEN → refactor); every RED observed failing for the right reason (new-module ImportError; 4 hook block-tests failing on probe-proven exit 0; drift-lock FileNotFoundError; check.sh chain asserts absent) — evidence in commit messages `0b86e504..69226d08`. New public symbols: name checked against glossary (`collect_symbols` / `render_shard` / `check_shards` / `violations` / `find_hatches` / `parse_glossary` / `expand` / `families` / `render_report` / `check_freshness` / `render_index` — build_*/render_*/check_*/ensure shapes) — each with its one-line EN docstring in the SAME commit; W4 ratchet green throughout.
- [x] Step 3: DONE — every task's proving command run FRESH with output + exit code read (pytest counts cited in each commit); divergences root-caused, plan amended FIRST: griffe `try_relative_path` CWD trap + `relative_filepath` CWD-anchoring (Task 1), nondeterministic glob in the Task 2 hand-edit test (pinned `demo.md`).
- [x] Step 4: DONE — 15 checkpoint commits: `0b86e504` T1 · `3e104332` T2 · `be9f6869` T3 · `6edc950e` T4 · `0da36fb8` T5 · `de405e8c` T6 · `db26f5a7` T7 · `cae23783` T8 · `69685b10` T9 · `0ad46772` T10 · `83728061` T11 · `b4275973` T12 · `222bb14b` T13 · `68410b71` T15-README · `69226d08` §6 audit (T14 keeps no commit by design — mutations reverted).
- [x] Step 5: DONE — two plan amendments committed with their tasks (nothing drifted silently); zero files outside the plan's inventory touched; the hook edit = the owner-SIGNED §4.6 diff verbatim, the six skill edits = the AUTHORIZED §4.8 payloads via skill-creator.
- [x] Step 6: DONE — `tighten-types` (kpi.json → `_KpiData` TypedDict, house TypedDict pattern) + `try-except` (the diff's ONLY try block → `is_relative_to` conditional; all other external calls use returncode checks by design) applied in `69226d08`; suite re-green (`pytest tests/tooling/` → 100 passed); NOT a mechanical-move phase → `/prove-pure-move` N/A; knowledge-sync gate: no system spec / manager skill / brain exists for the dry mechanism — its docs ARE `tooling/dry/README.md` + the `dry` skill, both synced (`68410b71`, `6edc950e`).
- [x] Step 7: DONE — this ledger + hand-off `NEXT: Post-work` + backlog row synced and committed (pre-authorized).

## Mutation-proof ledger (Task 14 — each applied → REDDED → reverted; tree byte-identical after)
- mutation 1: engine.py — dropped `/providers/` filter — REDDED `test_live_repo_walk_scope` (2 failed, 2 passed)
- mutation 2: build_symbols.py — `comparable_lines` → `[]` — REDDED `test_check_green_after_regen_red_after_hand_edit` (2 failed, 3 passed)
- mutation 3: check_new_symbols.py — `violations` → `[]` — REDDED `test_new_undocumented_symbol_is_red` (3 failed, 5 passed)
- mutation 4: check_new_symbols.py — bare hatch accepted — REDDED `test_bare_hatch_and_stub_reason_are_red` (1 failed, 7 passed)
- mutation 5: clusters.py — one Family per PAIR — REDDED `test_three_copies_one_family` (1 failed, 2 passed)
- mutation 6: sources/symbols.py — `find` → `[]` — REDDED `test_symbols_source_finds_by_name` (1 failed, 6 passed)
- mutation 7: cards_freshness.py — stale check inverted — REDDED `test_changed_paths_flag_stale` (2 failed, 3 passed)
- mutation 8: hook — R4 floor grep deleted — REDDED `test_new_design_verdict_without_key_blocks` (1 failed, 11 passed; bash -n OK during mutation)
- mutation 9: build_feature_index.py — description → None always — REDDED `test_bare_h1_spec_counts_as_debt` (2 failed, 2 passed)
- mutation 10: glossary.py — `parse_glossary` → `()` — REDDED `test_real_skill_glossary_parses` (2 failed, 1 passed)
- final: `git status` clean, `git diff` empty, `pytest tests/tooling/` → 100 passed.

## Final verification (Task 15)
- FULL suite: `pytest tests/` → 6186 passed, 1 xfailed (~24 s).
- Gate: `tooling/dry/check.sh` → `== dry gate: GREEN ==` (7a–7e all printing their verdicts).
- Lint/types: `uv run ruff check tooling tests/tooling` + `uv run mypy tooling` → clean (29 files).
