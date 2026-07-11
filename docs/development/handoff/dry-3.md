# Hand-off — dry-3 (symbol-level catalog + register-on-write)

**Backlog row:** `docs/development/backlog.md` → infra → "dry-3".
**Design:** `docs/development/plans/2026-07-11-dry-3-design.md` (the buildable spec)
+ the BINDING decision record `docs/development/plans/2026-07-09-dry-3-design.md`
(seed §OWNER DECISIONS wins on any wording difference).
**Plan:** `docs/development/plans/2026-07-11-dry-3.md` (READ FIRST at Execute —
15 tasks, zero-context TDD; its Context briefing lists everything else to read).

## Checklist
- [x] Design · commit `c214befc`
- [x] Plan · commit `c76c02d7`
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
Add the symbol layer to the shipped dry-1/dry-2 mechanism: WRITE-side (name + one-line
EN docstring at every new in-scope public symbol, ratcheted) + READ-side (generated
per-package symbol index, a 4-source design-time reuse probe, jscpd family clusters at
Design, card freshness back wall, generated FEATURES.md, and a raised
`Reuse verdict:` hook floor).

## LOCKED decisions
- Everything in seed §OWNER DECISIONS (2026-07-11) — 8 elements + card freshness +
  LANGUAGE POLICY + feature index #10 + OWNER EDICT (skills ONLY via skill-creator,
  `/harden-skill` at phase end). Never re-litigate.
- Design-signed spike data (design §2): scope = MEDIUM minus noise; BUILD
  `check_new_symbols.py`; ADOPT griffe 2.1.0 behind `engine.py` (the ONLY griffe
  import). Probe symbols source = `engine.collect_symbols()` LIVE, never the
  markdown shards (grill #14). Baseline id `file.py::qualname`; moves red as new —
  intended (grill #15).
- Plan-pinned concretizations (plan §Clarify log C1–C16 — follow, do not re-open):
  hatch on the def/class line exactly (C1), ranking sort key
  `(-consumers, -recency, key)` (C2), volatile header = `<!-- generated:` lines only
  (C4), delta key `(signature, file)` (C5), the 4 legacy cards get stamped (C6),
  dynamic shard set (C9), CONST value truncated at 60 chars for display (C11).

## SCOPE of next step (Execute)
Implement plan Tasks 1–15 in order (deps in the plan's task graph): griffe dev dep +
`tooling/dry/symbols/{engine,build_symbols,check_new_symbols}.py` + baseline +
generated `docs/system/dry-symbols/`; `dry` SKILL.md edit (glossary + naming + card
scope, via skill-creator); RU→EN registry strings; `tooling/dry/probe/{glossary,kpi,
clusters,reuse_probe}.py` + `sources/`; `cards.py` extension + `cards_freshness.py`;
`features/build_feature_index.py` + `FEATURES.md`; the VERBATIM §4.6 hook diff +
behaviour tests; check.sh 7a–7e; five dev-* skill edits via skill-creator; 10-row
mutation-proof pass; README sync + full suite.

## READ-FIRST
1. `docs/development/plans/2026-07-11-dry-3.md` — the plan; per task it embeds the
   failing tests, interfaces, run commands and expected outputs.
2. Design §4.6 (the owner-SIGNED hook diff — copy character-for-character) and §4.8
   (the six skill-edit texts).
3. `others/dry3-spikes/scope_spike.py` (gitignored) — classifier prototype reusable
   as the Task 1 starting point.

## GOTCHAS
- **griffe alias trap (probe-proven at Plan):** `is_class` on an ALIAS member RAISES
  `AliasResolutionError` — the walk must `if m.is_alias: continue` BEFORE any other
  predicate. Full griffe surface probes are in the plan's External-API ledger.
- **Task 11 updates an EXISTING test fixture:** `_DESIGN_WITH_VERDICT` in
  `test_reuse_verdict_gate_behaviour.py` passes today's hook but MUST be blocked by
  the new floor (probe-proven exit 0 today) — update it to the hatch formula +
  non-empty section, or the suite reds after the hook edit.
- **Skill-edit guardrails:** drift-locked strings in `test_gate_wiring_drift.py` +
  `test_dry_skill.py` (≤500 lines) must survive every skill edit — the plan's Norms
  section lists each string; run that test file after EACH edit.
- **check.sh asserts:** keep exactly 2 × `jscpd@${JSCPD_VERSION}` (clusters.py runs
  its OWN npx) and the `git add docs/system/dry-registry.md` substring.
- The symbols ratchet baseline path is `tooling/dry/symbols/baseline.json` — the
  bare name collides with the jscpd `tooling/dry/baseline.json` (review m13).
- `check_new_symbols` locates hatches via tokenize COMMENT tokens, never raw grep —
  `# dry: skip` inside a string literal is the canary trap (§4.10).
- `--check` compares EXCLUDING the volatile `<!-- generated:` lines (§2.3.4);
  snapshot (`--snapshot`) only on a clean post-suite tree (grill #6).
- clusters.py reads `JSCPD_VERSION=` from check.sh at runtime (single-pin) — its
  drift-lock test pins the extraction (§4.4).
- No suite drift-lock on shard freshness (Post-work-only regen, closed fork 4) —
  the ONLY suite tooth is the docstring ratchet drift-lock.
- kpi.json is written by probe runs (rides the working commit — accepted grill #5).
- Verb grouping: verb = first token of the function/method NAME, not the
  class-qualified qualname (§4.1); singleton verbs pool under `## other verbs`.
- Stage and commit in SEPARATE Bash calls — the self-verify hook blocks combined
  `git add … && git commit` while plan/design docs are dirty.

## NOT DONE / residual (mandatory)
- No code written yet — Tasks 1–15 are Execute deliverables; live symbol count
  (~1250–1430) and baseline size (≈800) are regenerated truth at Execute.
- `/harden-skill` for the six touched skills — owner-authorized phase-END step
  (after the edits ship), noted for Post-work.
- process-observations: 0 rows appended this session (honest zero — nothing broken/
  stale/contradictory surfaced beyond what the design already records).

## NEXT
Execute — invoke `dev-execute` → implement `docs/development/plans/2026-07-11-dry-3.md`
task-by-task (TDD, checkpoint commit per green task).

## OUT of scope
Seed §6 / design §7: no cycle re-gating, no semantic search first step, no
auto-extraction, no CLAUDE.md/rules edits beyond the signed hook diff, no private
one-off registration, no mass renaming, no jscpd-server MCP.
