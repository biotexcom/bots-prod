# Hand-off — tooling-dry-1 (the mechanism; part 5 = phase tooling-dry-2, same design)

**Backlog row:** `docs/development/backlog.md` → `### infra` → "tooling-dry-1" (+ "tooling-dry-2").
**Design:** `docs/development/plans/2026-07-08-tooling-dry-design.md` (READ FIRST — the full spec).
**Seed concept (owner-LOCKED decisions):** `docs/development/plans/2026-07-08-dry-tooling-design.md`.
**Plan:** — not written yet

## Checklist
- [x] Design · commit `2ddabc65`
- [ ] Plan · commit ``
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
**PHASE dry-1 of the two-phase design (§3 Phasing, owner 2026-07-08).** Build the daytime
code-reuse mechanism `tooling/dry/` — parts ① ③ ④ ⑥ + the skill: ast-grep blacklist of superseded
patterns (+canary, CWD-pinned wrapper) · `dry` catalog skill (3 pilot cards, born via skill-creator
+ immediate /harden-skill) · grimp-generated registry (`docs/system/dry-registry.md`, 4
drift-locks) · scaling ladder (SIZE axis = ruff C901/PLR + noqa ratchet + file-length lock; PLACE
axis = registry candidates) · jscpd clone radar with baseline+ratchet (`tooling/dry/baseline.json`).
Part ⑤ (reuse gates in dev-* skills + hook) is **PHASE dry-2** — its Execute applies the design's
§4.8 texts, owner-authorized 2026-07-08 (standing, no per-edit ask); dry-2 runs strictly AFTER
dry-1 (gates reference the `dry` skill, the registry and `check.sh`).

## LOCKED decisions
- Everything marked LOCKED in the seed concept (tooling/dry layout · skill named `dry` ·
  CLAUDE.md exception 3 · in-flow-first trigger model · baseline+ratchet · 1-month do-or-drop ·
  skill-creator→harden-skill order) — never re-litigate.
- Design decisions (this phase, evidence-backed — design §2 table): jscpd 5.0.12 via pinned npx,
  `mode: weak`, `--absolute` mandatory · canary = the ONE warning-severity rule with `files:` glob,
  checked by output-grep · union-find location grouping (NOT fragment-text) · max-args=8 (measured)
  · import-linter NOT adopted · no CI/pre-commit lane · cards module-keyed; registry rows =
  zone modules ∪ card-keyed modules.

## SCOPE of next step
Plan (for dry-1) turns design §3 changes 1–9 + 11–12 into a zero-context TDD plan (change 10 =
dry-2, NOT in this plan); adoption order is pre-sequenced in design §4.11. Verify tool APIs per dev-plan §3 ledger (ast-grep-cli pin,
jscpd 5.0.12 flags, grimp 3.15 API — all already live-probed this session, spike evidence in
`others/spike-dry/` + design EMPIRICAL tags).

## READ-FIRST
1. `docs/development/plans/2026-07-08-tooling-dry-design.md` — the full spec (§2 decision table,
   §4 details, §4.8 owner-diff texts, §5.12 refuter-audit record).
2. Seed concept §4 (rule anatomy/lifecycle/FN-insurance) + §6 (parts 2–6) — the LOCKED substrate.
3. `others/spike-dry/` on LAB (gitignored) — runnable spike artifacts; rerun cheaply if in doubt.

## GOTCHAS
- `/usr/bin/sg` is util-linux setgroups, NOT ast-grep — never call bare `sg`.
- ast-grep `files:` globs resolve against the SCAN CWD (silent 0 hits from wrong CWD) — every
  invocation goes through the CWD-pinned wrapper; warning-severity hits exit 0.
- ast-grep's walker respects `.gitignore` — canary fixture MUST be tracked (`tooling/` is).
- `ast-grep test` without `--skip-snapshot-tests` demands committed snapshots (`[Wrong] No
  baseline found`); the flag keeps `[Missing]` FN detection + nonzero exit.
- jscpd config `path` key resolves relative to the CONFIG FILE dir (silent 0 files) — paths are
  positional CLI args; report `fragment` is EMPTY; `startLoc.position` is a BYTE offset (Cyrillic
  files misalign char slicing); without `--absolute` report names are scan-root-relative and
  ambiguous across two roots.
- Working tree carried an untracked `2026-07-08-conveyor-1-fix-3-design.md` (another phase's
  file) — do not touch/commit it from this phase.
- `apps/lab/services/send_service.py:362` is the pilot rule's single live hit — Execute migrates
  it via `edit_card_caption_raw` (widen kb to `| None`), fallback = `ignores:` + `### dry` row.

## NOT DONE / residual
- Part-5 dev-skill edits + `require-selfverify.sh` REUSE-CATALOG keyword: NOT applied YET — they
  are PHASE dry-2's Execute (owner AUTHORIZED the §4.8 edits 2026-07-08, standing; dry-2 runs
  after dry-1's Post-work).
- Live owner review of the full design text did not happen in-session (owner's brief replaced it
  with the adversarial refuter — run, 6/6 findings fixed); owner set the phasing + part-5
  authorization in the follow-up exchange 2026-07-08.
- Tests' import mechanism for `tooling/` packages (rootdir-on-sys.path vs direct module load) —
  deliberately deferred to Plan (both options verified workable, design §4.1).
- Spike artifacts are LAB-local (`others/` gitignored) — evidence lives in the design's EMPIRICAL
  tags + ledger; a fresh machine must re-run probes to reproduce.

## ⚠️ Owner — proposals
- **Part-5 diffs: RESOLVED 2026-07-08** — owner authorized the §4.8 edits and moved them into
  phase dry-2 (design §3 Phasing); nothing pending on this item.
- **Process observation (1 this session):** dev-design §8 points at the code-scoped `pre-mortem`
  skill — doc-only phases can't run it verbatim (catalogue-as-checklist worked; see
  process-observations.md row 2026-07-08).

## NEXT
Plan (dry-1) — invoke `dev-plan` → `docs/development/plans/2026-07-08-tooling-dry.md`.

## OUT of scope
dev-* skill / hook edits (= phase dry-2, after dry-1); ANY CLAUDE.md edit (both phases); SELFOPT;
edit-rights-governance (own project); prod image; PMD-CPD deep lane; docstring wave.
