# Hand-off — dry-3 (symbol-level catalog + register-on-write)

**Backlog row:** `docs/development/backlog.md` → infra → "dry-3".
**Design:** `docs/development/plans/2026-07-11-dry-3-design.md` (READ FIRST — the buildable spec)
+ the BINDING decision record `docs/development/plans/2026-07-09-dry-3-design.md` (seed §OWNER
DECISIONS wins on any wording difference).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `c214befc`
- [ ] Plan · commit ``
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
Add the symbol layer to the shipped dry-1/dry-2 mechanism: WRITE-side (name + one-line EN
docstring at every new in-scope public symbol, ratcheted) + READ-side (generated per-package
symbol index, a 4-source design-time reuse probe, jscpd family clusters at Design, card
freshness back wall, generated FEATURES.md, and a raised `Reuse verdict:` hook floor).

## LOCKED decisions
- Everything in seed §OWNER DECISIONS (2026-07-11) — 8 elements + card freshness + LANGUAGE
  POLICY (English-only artifacts; RU only as glossary query aliases) + feature index #10 +
  OWNER EDICT (skills ONLY via skill-creator, `/harden-skill` at phase end). Never re-litigate.
- Design-signed under spike data (design §2): index/ratchet scope = MEDIUM minus noise
  (no providers/, no handlers/ module-funcs, no StatesGroup/CallbackData, no value-type
  methods; CONST indexed but docstring-EXEMPT); BUILD `check_new_symbols.py` (ruff D1xx
  refuted live: no baseline #1149, bare noqa suppresses reason-free, no kind scope);
  ADOPT griffe 2.1.0 as extraction engine behind `engine.py` (the ONLY griffe import).
- Probe symbols source = `engine.collect_symbols()` LIVE, never parses the markdown shards
  (grill #14). `--check` = post-regen mismatch/determinism tooth; hand-edit defence =
  self-heal by overwrite (grill #13). Baseline id `file.py::qualname`; moves red as new —
  intended (grill #15).

## SCOPE of next step (Plan)
Turn design §3 (11 rows) + §4 into a zero-context TDD plan: `tooling/dry/symbols/`
(engine.py, build_symbols.py, check_new_symbols.py, baseline.json), `tooling/dry/probe/`
(reuse_probe.py, clusters.py, glossary.py, kpi.py/kpi.json, sources/{symbols,registry,
live_code,features}.py), `tooling/dry/cards_freshness.py`, `tooling/dry/features/
build_feature_index.py`, generated `docs/system/dry-symbols/<package>.md` + `FEATURES.md`,
`check.sh` steps 7a–7e + staging, hook diff per §4.6 verbatim, six skill edits per §4.8
via skill-creator, canaries + one-time mutation-proofs per §4.10, `build_registry.py`
3 RU strings → EN, griffe into the dev dependency group.

## READ-FIRST
1. `docs/development/plans/2026-07-11-dry-3-design.md` — the full spec (esp. §2 signed
   decisions, §4.6 hook diff, §4.8 skill texts, §4.10 canary table).
2. Seed `2026-07-09-dry-3-design.md` §OWNER DECISIONS — the authority for every closed fork.
3. `tooling/dry/size_ratchet.py` + `tooling/dry/jscpd/gate.py` — the baseline/ratchet and
   union-find patterns rows 3/5 reuse; `tooling/dry/registry/build_registry.py` + `cards.py`
   — the generator/parser shapes rows 1/6 extend.
4. `.claude/hooks/require-selfverify.sh` lines 39–58 — the loop §4.6 replaces.

## GOTCHAS
- **Plan MUST NOT start before the owner's Design approval + the TWO sign-offs** (hook diff
  §4.6 · six skill edits §4.8) — delivered for decision at Design close, PENDING.
- Spike scripts live in `others/dry3-spikes/` (gitignored) — reusable as the Execute
  starting point for engine.py/build_symbols.py; spike numbers in design §2.1 are from repo
  state `c5797156`.
- `--check` compares EXCLUDING the volatile header (sha/stats) lines — comparing them
  false-reds every regen at a new commit (§2.3.4).
- The symbols ratchet baseline path is `tooling/dry/symbols/baseline.json` — the bare name
  collides with the jscpd `tooling/dry/baseline.json` (review m13).
- `check_new_symbols` locates hatches via token/comment positions, never raw line grep —
  `# dry: skip` inside a string literal is the canary trap (§4.10).
- clusters.py reads `JSCPD_VERSION=` from check.sh at runtime (single-pin rule) — needs its
  drift-lock (§4.4).
- kpi.json is written by probe runs at Design time — the change rides the design commit
  (accepted, grill #5).
- Uncommitted FOREIGN state in the tree: `docs/development/process-observations.md`
  (retro run #2 bookkeeping + this session's 1 appended row) and untracked
  `docs/development/retro-reports/2026-07-11.md` — left uncommitted deliberately (not this
  cycle's work; retro proposals PENDING owner). Do not sweep into phase commits.
- verb grouping in shards: verb = first token of the function/method NAME, not the
  class-qualified qualname (§4.1).

## NOT DONE / residual (mandatory)
- Owner approval of the design + sign-off on the hook diff (§4.6) + "yes" on the six skill
  edits (§4.8) — PENDING; requested at Design close. Plan is BLOCKED on it.
- No code written, no canaries exist yet — Execute deliverables by design.
- The exact final symbol count under the signed scope (~1250–1430) is regenerated at
  Execute (the spike classifier approximates the engine's griffe-based one).
- process-observations: 1 row appended this session (pre-mortem genre mismatch at Design)
  — in the working tree, uncommitted (rides with the retro-state resolution, see GOTCHAS).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/<date>-dry-3.md`. ONLY after the owner
approves the Design (incl. the two sign-offs).

## OUT of scope
Seed §6 / design §7: no cycle re-gating, no semantic search first step, no auto-extraction,
no CLAUDE.md/rules edits beyond the signed hook diff, no private one-off registration, no
mass renaming, no jscpd-server MCP. Do not touch the retro's uncommitted files.
