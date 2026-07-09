# Hand-off — tooling-dry-1 (the mechanism; part 5 = phase tooling-dry-2, same design)

**Backlog row:** `docs/development/backlog.md` → `### infra` → "tooling-dry-1" (+ "tooling-dry-2").
**Design:** `docs/development/plans/2026-07-08-tooling-dry-design.md` (the full spec).
**Seed concept (owner-LOCKED decisions):** `docs/development/plans/2026-07-08-dry-tooling-design.md`.
**Plan:** `docs/development/plans/2026-07-08-tooling-dry.md` (amended at Execute: C13 + C14).

## Checklist
- [x] Design · commit `2ddabc65`
- [x] Plan · commit `5f635bbf`
- [x] Execute · commits `baf7e1ae`(T1) → `e2c4a848`(T11) — full per-task SHA list in
  `docs/development/ledger.md` Step 2; plan amendments `86205863`(C13) + `297faab4`(C14)
- [ ] Post-work · commit ``

## WHAT this phase is
**PHASE dry-1 of the two-phase design (§3 Phasing, owner 2026-07-08).** The daytime
code-reuse mechanism `tooling/dry/` — parts ① ③ ④ ⑥ + the skill — is now BUILT and GREEN:
ast-grep blacklist (canary + 2 pilot rules + send_service migration) · jscpd radar
(byte-slice fingerprints, union-find, 86-entry baseline, ratchet) · grimp registry
(`docs/system/dry-registry.md`, 118 rows, 4 drift-locks) · SIZE ratchets (C901/PLR091x
wave absorbed 98 noqa, max-args=8, 1000-line cap, shrink-locks) · mypy `deprecated` layer ·
`check.sh` single gate entry point · `dry` catalog skill (3 pilot cards, born via
skill-creator, trigger-eval run, hardened). Part ⑤ (dev-* skill gates + hook word) is
**PHASE dry-2**, strictly AFTER dry-1.

## LOCKED decisions
- Everything marked LOCKED in the seed concept (tooling/dry layout · skill named `dry` ·
  CLAUDE.md exception 3 · in-flow-first trigger model · baseline+ratchet · 1-month
  do-or-drop · skill-creator→harden-skill order) — never re-litigate.
- Design §2 decisions (evidence-backed): jscpd 5.0.12 pinned npx · `mode: weak` ·
  `--absolute` mandatory · canary = the ONE warning-severity rule with `files:` glob,
  checked by output-grep · union-find location grouping · max-args=8 · import-linter NOT
  adopted · no CI/pre-commit lane · cards module-keyed; rows = zones ∪ card-keyed modules.
- Plan clarifications C1–C12 (Plan) + **C13/C14 (Execute, probe-proven):** C13 — ast-grep
  `files:` globs are PROJECTDIR-relative for files inside the sgconfig's dir (canary glob
  = `canary/**`), CWD-relative outside it (T6 globs work as written); C14 — check.sh CWD
  pin anchors on the SCRIPT (`git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse …`), not
  the caller's CWD.
- Owner veto stands: NO group_sender demote, NO `### dry` backlog row for it (recorded in
  the card's «НЕ для» field; registry ⬇️ line stays report-only).

## SCOPE of next step (Post-work)
**OWNER DECISION 2026-07-09: Post-work runs on BRANCH `dry-postwork` in worktree
`/root/clinic-bot-dry-postwork` (created at Execute close, off `8aeb739c`) — the fix-3
worktree-exception pattern — so `master` in `/root/clinic-bot` stays untouched for the
owner's live fix-2a/fix-3 acceptance testing.** Work there; merge `dry-postwork → master`
only on the owner's go (expect a trivial docs conflict if master moves — fix-3 precedent:
`ledger.md`). Known frictions from fix-3: the ledger-gate hook reads the MAIN worktree —
a dirty plan in `/root/clinic-bot` can block worktree commits (workaround: separate
`git add` / `git commit` calls, pathspec commits); do NOT run the full pytest suite in
both worktrees simultaneously (shared test-PG).
Execute is COMPLETE — all 12 tasks, one commit each (ledger Step 2). Post-work runs the
strict sequential quality gate (`dev-post-work`) over the phase diff
(`git diff 68e93fd2..HEAD` minus the foreign fix-4-seed docs commit `a7b300b7`):
`/lint` → `/test-quality` → `/audit` (+ conditional gates), then
`/pr-review-toolkit:review-pr`, fix findings, orphan sweep, then close the phase: delete
plan + this hand-off + backlog row, seed **tooling-dry-2** (hand-off from design §3
Phasing + §4.8 — owner ALREADY authorized the dev-skill edits 2026-07-08, standing).
The Execute shift-left pass (tighten-types + try-except, both 0-change) means the gate
should CONFIRM, not repair.

## READ-FIRST (Post-work session)
1. `docs/development/ledger.md` — the Execute step ledger (per-task SHAs + evidence).
2. This hand-off's GOTCHAS + «NOT DONE» — trigger-eval recall nuance, parallel-session
   incident, drifted numbers.
3. Plan §Clarify C13/C14 — the two Execute-time empirical corrections (glob anchor, CWD
   pin) — the audits must not "fix" them back.
4. `tooling/dry/README.md` — the mechanism's own doc (baseline/ratchet/escape hatches).

## GOTCHAS
- `/usr/bin/sg` is util-linux setgroups, NOT ast-grep — always `uv run ast-grep`.
- **C13 glob anchor:** a rule scoping files INSIDE `tooling/dry/ast-grep/` writes its glob
  relative to that dir (`canary/**`); `apps/**`/`libs/**` globs are CWD-relative — repo
  root, pinned by check.sh (which now self-anchors, C14 — green even from `/root`).
- Canary is checked by OUTPUT-GREP, never exit code (warning severity → exit 0); fixture
  MUST stay git-tracked (walker respects .gitignore); rule-tests need
  `--skip-snapshot-tests`. C10 fallback NOT needed — the canary rule-test passes.
- jscpd scan roots are positional CLI args (config `path` key resolves vs the config dir —
  trap); `--absolute` mandatory; `startLoc.position` is a BYTE offset (Cyrillic-safe
  slicing — unit-tested); `--snapshot` refuses overwrite (rebaseline = delete first,
  owner-reviewed).
- Ratchets only shrink automatically; new `tooling/**` code is never noqa'd for ratchet
  codes; regen + shrink + staging of generated artifacts happens INSIDE check.sh (lockfile
  behaviour) — do not hand-edit `dry-registry.md`/baselines.
- **Numbers drifted from Plan (expected, recorded):** ruff wave 144 (was 143; PLR0912
  10 vs 9) · noqa directives added 98 (multi-code lines share one directive) · public
  libs modules 113 (= 114 − libs.dev.redis_hooks, matches the interface block; C5's "114"
  prose was the pre-exclusion count) · registry 116 rows pre-skill → 118 with the 2
  feature cards · 9 demote + 6 promote candidates · jscpd baseline exactly 86.
- **Parallel-session index race is REAL:** a concurrent fix-4-seed session's commit
  briefly swept this session's 6 staged T7 files (`427a78d8`, self-rewritten to
  `a7b300b7` docs-only by that session). Both histories verified clean. Root rule
  re-proven: stage ONLY own files + commit with explicit pathspec when another session
  is alive; `require-selfverify.sh` also blocks ANY commit while a foreign incomplete
  plan sits in the tree (observation logged).
- The 12 rule-of-three candidate classes the gate prints are OLD baselined debt
  (report-only) — they are NOT new findings and file no `### dry` rows automatically.
- T6 tombstone edit now goes through `card_ops.edit_card_caption_raw` → gains
  `parse_mode="HTML"` (C7-analyzed safe: texts have no `<>&`; cancel tests green
  UNEDITED) and the `lab_board_edit_failed` warn now carries `message_id`.

## NOT DONE / residual (mandatory)
- **Trigger-eval recall is LOW and known:** skill-creator's optimization loop ran
  (2 iterations, 20 queries × 3 runs, model claude-fable-5; report
  `/tmp/skill_description_report_dry_20260709_100939.html`, workspace
  `others/dry-skill-workspace/`): precision 100% both iterations, but test recall 8%
  (train 11% → 17% for the rewrite; test tied → loop kept the ORIGINAL description,
  anti-overfit). Catalog-type skills undertrigger on one-shot prompts — the REAL
  enforcement is phase dry-2's dev-skill gates, which invoke `dry` explicitly. Accepted
  for dry-1; do not chase recall by rewriting the description blind (it would invalidate
  the measurement).
- **max-iterations was 2, not 5** (cost/time call at Execute; the LOCKED mandate — "born
  via skill-creator + trigger eval" — is satisfied; a longer loop is available any time
  via the saved eval set `others/dry-skill-workspace/trigger-eval.json`).
- harden-skill took its §4 STOP branch by the book: `dry` is a catalog/judgment skill
  (no steps/artifact/commit) → reality-audit + static checks only, NO hook, best-effort.
  Not a defect — the honest branch.
- Plan C5 wording said "seeds ALL 114" — actual generated seed = 113 (the same section's
  interface block predicted 113); allowlist shrunk to 112 at T11. Numbers recorded, no
  code impact.
- process-observations appended this session: 1 — the parallel-session staged-file sweep
  (see `docs/development/process-observations.md`).

## NEXT
Post-work — invoke `dev-post-work` → run the quality-gate chain over the phase diff, fix
findings, then delete plan/design(+seed)/this hand-off/backlog row and SEED phase
tooling-dry-2 (design §3 Phasing + §4.8; owner pre-authorized the dev-skill edits
2026-07-08 — standing, no re-ask).

## OUT of scope
dev-* skill / hook edits (= phase dry-2); ANY CLAUDE.md edit (both phases); SELFOPT;
edit-rights-governance (own project); prod image; PMD-CPD deep lane; docstring wave;
renamed/semantic clone detection; chasing trigger-eval recall.
