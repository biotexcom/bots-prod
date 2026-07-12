# Hand-off — dry-3-fix (repair the dry-3 read-side + deferred review findings)

**Backlog row:** `docs/development/backlog.md` → infra → "dry-3-fix".
**Design:** `docs/development/plans/2026-07-12-dry-3-fix-design-v2.md` (buildable spec,
32 rows) + `2026-07-12-dry-3-fix-design.md` (SEED — findings authority) + the dry-3
pair: `2026-07-11-dry-3-design.md` (mechanism spec) and `2026-07-09-dry-3-design.md`
(§OWNER DECISIONS, binding).
**Plan:** `docs/development/plans/2026-07-12-dry-3-fix-plan.md` (all 19 tasks executed;
ONE amendment at Execute: T9 SourceModule Protocol → METHOD members, commit `6fa7185f`)

## Checklist
- [x] Design · commit `fb669a15`
- [x] Plan · commit `5157b185`
- [x] Execute · commit `fdf5d388` (T1–T19, one commit per task: `57c09b82` → `fdf5d388`,
  21 commits incl. the plan amendment; full hash list in `docs/development/ledger.md`)
- [ ] Post-work · commit ``

## WHAT this phase is
Fix the dry-3 read-side: the symbol catalog now walks methods of ALL non-excluded
classes (+670, total 1908 symbols), the W4 baseline merged once (owner-signed, **1222
ids exact**), every gate lost its silent-success paths, the tooling deduplicated into
`tooling/dry/common/` (paths · generated · ratchet · git), and the docs / language
policy / test gaps closed. All 19 plan tasks shipped — the cut line was NOT used.

## LOCKED decisions
- dry-3 §OWNER DECISIONS (seed 2026-07-09) remain binding.
- 7b supersession SHIPPED (`ac0612f5`): gate = `--check → --shrink`; a dead hatch reds
  `--check`; `--prune` is an explicit LOCAL command — the gate never rewrites source.
- Owner forks Q1–Q4 all shipped as decided (engine walks all classes / prune out of
  gate / `tests/tooling/` in testing.md §1 / `common/` = 4 function-only modules).
- Skill edits №19/№20 + baseline merge №2 were owner-pre-authorized and are DONE —
  Post-work does not re-ask; `/harden-skill` × 6 is the remaining №31 obligation.
- Execute amendment (committed `6fa7185f`, live-mypy-proven): `SourceModule` Protocol
  uses METHOD members — plan clarify-#4's "callable attributes" pin was wrong
  (protocol attributes are invariant; mypy rejects named-param module functions).

## SCOPE of next step
Post-work session: the strict `dev-post-work` chain over the whole phase diff
(`2b8427c9..fdf5d388`), plus the plan's recorded Post-work obligations:
- №31: `/harden-skill` × 6 — `dry`, `dev-design`, `dev-plan`, `dev-execute`,
  `dev-post-work`, `dev-system-spec` (owner-authorized at dry-3; run ONCE, after all
  skill-touching work).
- №32: orphan sweep — delete `2026-07-09-dry-3-design.md`, `2026-07-11-dry-3-design.md`
  (+ `2026-07-10-dry-3-research-session1.md`, `2026-07-11-dry-3-adversarial-review.md`
  if no backlog row references them), this phase's seed + design-v2 + plan + this
  hand-off; then seed nothing (dry-4 is a separate backlog decision).
- kpi cross-check (`kpi record hit|miss`) per dev-post-work step 3.

## READ-FIRST
1. `docs/development/ledger.md` — the Execute step ledger: full commit list + key
   evidence (merge count, per-shard stats, mutation witness).
2. `docs/development/plans/2026-07-12-dry-3-fix-plan.md` §Post-work obligations — the
   №31/№32 list Post-work must consume.
3. `git log --oneline 2b8427c9..fdf5d388` — the 21-commit phase diff to review.

## GOTCHAS
- **W4 daily workflow changed:** ANY new public symbol (now incl. dataclass/Protocol/
  Error/BaseModel methods) reds the suite until shard regen rides the same commit —
  deliberate (W1-aligned); the red message carries the regen command. Post-work's own
  commits must regen shards when they add symbols.
- **Gate now REDS on dead hatches and hand-edited registry/FEATURES** (new teeth
  `--check`); prune is manual: `uv run python -m tooling.dry.symbols.check_new_symbols
  --prune` + commit.
- **kpi.json / shards / FEATURES.md ride gate runs** (volatile sha lines — lockfile
  behaviour); commit them with whatever commit runs the gate, never revert them.
- The `require-selfverify.sh` hook blocks combined stage+commit while plans/ docs are
  dirty — stage and commit in SEPARATE Bash calls (hit again at Plan; respected all
  session).
- `_SCAN_ROOTS` mutation for the band canary was scratch-only — if the band test ever
  fires for real, suspect PARTIAL engine blindness, not the test.
- Cyrillic gate (`test_language_policy.py`) has an EMPTY allowlist — any future legal
  Cyrillic inside `tooling/dry/**` must be added there diff-visibly.
- testing.md §1 canonical command now includes `tests/tooling/` — run that form.

## NOT DONE / residual (mandatory)
- Post-work not run — this session produced Execute only (all 19 tasks, evidence in
  the ledger: suite `5514 passed, 1 xfailed, 18.9 s`; `tooling/dry/check.sh` GREEN).
- `/harden-skill` × 6 deferred to Post-work by design (№31).
- The historical retro report `docs/development/retro-reports/2026-07-11.md` still
  carries the OLD canonical test command — deliberately not updated (history).
- `tests/tooling/` files were ruff-checked but are not in the mypy scope (mypy ran on
  `tooling/dry` only — same scope the plan's commands specify).
- process-observations rows appended this session: 0 (honest zero — the one defect
  found was the plan's own clarify-#4 pin, a PLAN artifact fixed via the amendment
  commit `6fa7185f`, not a rule/skill defect).

## ⚠️ Owner — proposals
- applied-sync: `testing.md` §1 canonical command += `tests/tooling/` (№29 — Q3 fork,
  owner-authorized at design approval, applied in `f55c7b53`) — for after-the-fact
  review.
- owner-authorized-at-design: `dev-plan` SKILL.md ledger-line template translated to
  EN (№20, one-line diff in `f55c7b53`, skill-creator-validated: frontmatter +
  description untouched); `/harden-skill dev-plan` rides №31 at Post-work.
- dry SKILL.md «НЕ для» → "NOT for" (5 sites, `9cde46fc`) — autonomous per the
  standing dry-skill exception; listed for visibility only.

## NEXT
Post-work — invoke `dev-post-work` → run the quality-gate chain over
`2b8427c9..fdf5d388`, execute №31 + №32, then DELETE this hand-off + plan + designs +
backlog row and commit.

## OUT of scope
- No deploy, no merge to main (deploy blocker: big-bang policy stands).
- No semantic-search probe source (dry-4 owns it); no `griffe dump` adoption (§7).
- No mass hand-written docstrings for the 1222 merged ids; no prod `libs/` edits.
- The WA/obzvon/conveyor backlogs — untouched.
