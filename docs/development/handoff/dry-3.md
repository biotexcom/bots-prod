# Hand-off — dry-3 (symbol-level catalog + register-on-write)

**Backlog row:** `docs/development/backlog.md` → infra → "dry-3".
**Design:** `docs/development/plans/2026-07-11-dry-3-design.md` (the buildable spec)
+ the BINDING decision record `docs/development/plans/2026-07-09-dry-3-design.md`
(seed §OWNER DECISIONS wins on any wording difference).
**Plan:** `docs/development/plans/2026-07-11-dry-3.md` (DONE — carries two Execute
amendments: griffe `try_relative_path=False`, demo.md glob pin).

## Checklist
- [x] Design · commit `c214befc`
- [x] Plan · commit `c76c02d7`
- [x] Execute · commit `69226d08` (15 checkpoint commits `0b86e504..69226d08`)
- [ ] Post-work · commit ``

## WHAT this phase is
The symbol layer on the shipped dry-1/dry-2 mechanism: WRITE-side (name + one-line
EN docstring at every new in-scope public symbol, ratcheted) + READ-side (generated
per-package symbol index, 4-source design-time reuse probe, jscpd family clusters,
card freshness back wall, generated FEATURES.md, raised `Reuse verdict:` hook floor).

## LOCKED decisions
- Everything in seed §OWNER DECISIONS (2026-07-11) + design-signed spike data +
  plan Clarify log C1–C16 — all SHIPPED as specified; never re-litigate.
- Hook diff §4.6 applied VERBATIM (owner-SIGNED); six skill edits §4.8 shipped via
  skill-creator (AUTHORIZED 2026-07-11).
- Two plan amendments (recorded in the plan, evidence in `0b86e504`/`3e104332`):
  `griffe.load(..., try_relative_path=False)` is REQUIRED (default resolves the
  objspec against CWD before `search_paths`); engine derives repo-relative paths
  from `mod.filepath` (griffe's `relative_filepath` is CWD-relative).

## SCOPE of next step (Post-work)
The dev-post-work sequential gate over the Execute diff (`0b86e504..69226d08`,
15 commits): /lint → tests → dry gate (`tooling/dry/check.sh` — now runs 7a–7e) →
/test-quality → /audit → reviewer fan-out (`/pr-review-toolkit:review-pr`) →
final verify → /commit → close phase. PLUS the phase-END owner-authorized step:
`/harden-skill <name>` for each of the six touched skills (`dry`, `dev-design`,
`dev-plan`, `dev-execute`, `dev-post-work`, `dev-system-spec`).

## READ-FIRST
1. `docs/development/ledger.md` — the Execute step ledger + the 10-row
   mutation-proof evidence + final-verification numbers.
2. `git log --oneline c76c02d7..69226d08` — the 15 checkpoint commits, each with
   its own evidence block.
3. `tooling/dry/README.md` — the synced mechanism state (parts 7–12 are new).

## GOTCHAS
- **Shipped-state numbers (2026-07-11):** 1238 symbols / 6 shards; W4 baseline 582
  undocumented legacy ids (`tooling/dry/symbols/baseline.json` — DISTINCT from the
  jscpd `tooling/dry/baseline.json`); hatches 0; FEATURES.md 78 rows / 15 without a
  description (expected debt, grill #10); 4 cards stamped fresh at `be9f6869`;
  kpi.json runs=1 (the Task 8 live smoke — accepted C8).
- The new dev-post-work step-3 text (shipped this phase) now asks Post-work itself
  to: read the symbol-index DELTA (ledger evidence `delta read: N new symbols, M
  card candidates`), record the probe cross-check via
  `uv run python -m tooling.dry.probe.kpi record hit|miss`, and escalate hatch
  growth to «⚠️ Owner — proposals». This phase's own delta will show the dry-3
  tooling symbols are NOT in the index (tooling/ is out of scope by design —
  the ratchet never gates the mechanism's own code).
- check.sh runs the probe's KPI print but NOT the probe itself; the probe is a
  Design/Plan-time tool. `clusters.run_radar` needs npx (network on first run).
- The suite has NO shard-freshness drift-lock (closed fork 4 — Post-work-only
  regen via check.sh 7a); the only suite tooth is `test_symbol_docstrings.py`.
- `git status` at Execute end: clean except possibly parallel-session files
  (a conveyor-2 doc was dirty mid-session, later resolved — not this phase's).

## NOT DONE / residual (mandatory)
- `/harden-skill` for the six touched skills — owner-authorized phase-END step,
  runs at Post-work (listed in SCOPE).
- The plan's Task 8 smoke expectation "engine symbols themselves in the output"
  was unfulfillable as written (tooling/ is outside index scope by design) — the
  smoke instead proved 52 real candidates from apps/libs + kpi bump; recorded as a
  process observation.
- FEATURES.md's 15 description-less specs stay as visible debt (grill #10 —
  convention fixes forward; NOT an Execute defect).
- process-observations: 1 row appended this session (plan-gap: External-API probes
  should also run in the consumer's fixture shape — the griffe CWD traps).

## ⚠️ Owner — proposals
- **plan-gap (process-observations row, 2026-07-11):** dev-plan's External-API
  ledger verified griffe on the LIVE repo only — two fixture-shape traps
  (`try_relative_path` CWD resolution, CWD-relative `relative_filepath`) surfaced
  only at Execute's first fixture-tree test run. What: add "probe once in the
  consumer's shape (tmp_path fixture), not only live" to the dev-plan ledger ·
  re-run: next Plan with a new external dep · harden: `/harden-skill dev-plan`
  (already scheduled for the six touched skills at Post-work; this would ride it).

## NEXT
Post-work — invoke `dev-post-work` → run the full gate chain over
`0b86e504..69226d08`, then close the phase (delete plan/hand-off/backlog row,
delete BOTH dry-3 designs ONLY if no dry-4 phase row references them — the seed
carries dry-4 research pointers, check the backlog before deleting).

## OUT of scope
Seed §6 / design §7: no cycle re-gating, no semantic search source, no
auto-extraction, no CLAUDE.md/rules edits beyond the shipped signed hook diff, no
private one-off registration, no mass renaming, no jscpd-server MCP.
