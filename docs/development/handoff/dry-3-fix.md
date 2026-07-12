# Hand-off — dry-3-fix (repair the dry-3 read-side + deferred review findings)

**Backlog row:** `docs/development/backlog.md` → infra → "dry-3-fix".
**Design:** `docs/development/plans/2026-07-12-dry-3-fix-design.md` (the SEED — READ
FIRST; the Design session turns it into the buildable spec) + the still-authoritative
dry-3 pair: `2026-07-11-dry-3-design.md` (mechanism spec) and `2026-07-09-dry-3-design.md`
(§OWNER DECISIONS, binding).
**Plan:** — not written yet

## Checklist
- [ ] Design · commit ``
- [ ] Plan · commit ``
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
dry-3's Post-work review (6 agents, every critical reproduced empirically) found the
read-side incomplete: the symbol catalog is blind to 541 of 874 public methods (every
`@dataclass` class's methods — and `templates.md` §2 mandates `@dataclass` on template
classes), plus ~25 verified non-critical findings across gate-blindness floors, probe
quality, type design, tooling-internal DRY, docs/language policy, and test gaps. Fire
patches already shipped inside dry-3 Post-work (`83ac52cf`); this phase fixes the rest —
headline: engine walks methods of ALL non-excluded classes + ONE owner-signed additive
W4-baseline merge (~+541 ids).

## LOCKED decisions
- Phase split itself — owner-approved 2026-07-12 (fire patches in dry-3; the rest here).
- dry-3 §OWNER DECISIONS (seed 2026-07-09) remain binding; nothing here re-litigates them.
- Fire patches (`83ac52cf`) are DONE — blind-scan floors, header-span hatches,
  check-before-shrink order, namespace-package crash, deterministic registry guard.
  Do not redo; do not regress (they carry tests).
- Engine option 1 + baseline option 1 are the owner-RECOMMENDED shape (chat 2026-07-12),
  not yet owner-SIGNED — Design confirms them (esp. the pydantic-validator noise check).

## SCOPE of next step
Design session: read the seed in full → produce the buildable design (fix-or-reject each
seed §2 finding with a reason; size the baseline merge by re-measuring — the exact
script is inline in seed §1; decide `functools.cache` safety, `tooling/dry/common/`
composition, ratchet suite-tooth placement; weigh the seed's §Prior-art two consensus
patterns — gate-has-no-write-path to the baseline + the dump/check verb split — against
the shipped floors) → hand-off update → commit.

## READ-FIRST
1. `docs/development/plans/2026-07-12-dry-3-fix-design.md` — the whole seed (findings
   are already code-verified; do NOT re-derive, but DO re-measure the 541 before the
   baseline merge).
2. `git show 83ac52cf` — what is already fixed + the new tests locking it.
3. `tooling/dry/symbols/engine.py::_class_kind` + `_collect_class` — the 6-line site of
   the core defect.
4. `tooling/dry/README.md` — mechanism state (parts 7–12); several listed doc-drift
   items live here.

## GOTCHAS
- griffe traps (all hit already): `try_relative_path=False` required; `relative_filepath`
  is CWD-relative — use `filepath` (see `_module_in_scope`, fixed in `83ac52cf`);
  decorated symbols record the FIRST DECORATOR line (header-span helper exists).
- `xdist_group` is BANNED (testing.md §1/§19) and inert under `--dist worksteal` — the
  registry-guard body-lock pattern (drive the generator directly) is the replacement.
- 4 dry cards ARE stamped (`be9f6869`) — the type-reviewer's "no stamped cards" was
  wrong; a `CardScope` restructure needs a migration for them.
- The blind-scan floors red on "0 undocumented vs non-empty baseline" — the baseline
  MERGE commit must go through the documented rebaseline flow (delete file + --snapshot,
  or a hand-authored union), not through --shrink.
- The prod suite command (`testing.md` §1) excludes `tests/tooling/` — tooling tests run
  via bare `pytest tests/` or the gate.
- A same-named `*-design.md` file in plans/ triggers the hook's reuse-verdict gate on
  ADD — the seed already carries the verdict + probe report; the Design session should
  EDIT the seed's successor into a NEW file (normal flow) which needs its own.

## NOT DONE / residual (mandatory)
- This is a SEED — no stage of dry-3-fix has run; nothing verified beyond the seed's own
  claims (each finding was code-verified at dry-3 Post-work, 2026-07-12).
- /harden-skill × 6 — deferred FROM dry-3 INTO this phase's end (owner note below).
- process-observations appended by the dry-3 Post-work session: 2 rows (probe-KPI
  no-data branch; single-green-run weakness vs order-dependent flakes).

## ⚠️ Owner — proposals
- **harden-skill deferral:** the six dry-3-touched skills (`dry`, `dev-design`,
  `dev-plan`, `dev-execute`, `dev-post-work`, `dev-system-spec`) were owner-authorized
  for `/harden-skill` at dry-3 Post-work; deferred to dry-3-fix's end because this phase
  re-edits several of them (hardening twice wastes the budget). Say the word to run them
  earlier.
- **dev-post-work §3 no-data branch** (observation row 2026-07-11): a phase with no new
  apps/libs code has zero radar pairs — «record hit|miss» would fabricate a KPI point;
  propose an explicit "nothing to record" branch.
- **§0 single-green-run weakness** (observation row 2026-07-11): dry-3's flake passed a
  single full run 87% of the time; Execute's green was honest yet blind. Propose a
  repeated-run or flake-detector step for the verify gates.

## NEXT
Design — invoke `dev-design` → `docs/development/plans/<date>-dry-3-fix-design.md`
(the buildable spec superseding the seed's §1–§2 options).

## OUT of scope
- No cycle re-gating / CLAUDE.md / rules edits (dry-3 OUT-of-scope list stands).
- No semantic-search probe source (dry-4 research owns it).
- No mass hand-written docstrings for the 541 (merge-then-creep is the recommended shape).
- The WA/obzvon/conveyor backlogs — untouched.
