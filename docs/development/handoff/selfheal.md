# Hand-off — selfheal (ф2 Harden reform)

**Backlog row:** `docs/development/backlog.md` → «### selfheal» (bottom section) → "selfheal-ф2 — Harden reform".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (READ FIRST — the ONE design for all nine phases; ф2 material: §3-F, §3-E second click, §3-J ф2 guards, D8, D12, D20+D29-C3, D30 row ф2).
**Plan:** — not written yet

## Checklist
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
selfheal-ф2 "Harden reform" — rebuild the `harden-skill` into the machine's repair engine
per D8: SKILL.md spine (world×kind routing + the D20 11-step repair cycle amended by
D29-C3 — probe registered at trip time, verifier dispatched by conductor/DB never by the
fixer, two-tier GREEN fact|model-opinion, delta-only edits, inoculation line), the seven
inserts (`skills.md` with the D12 gradations table, `rules.md`, `brains.md`, `commands.md`,
`hooks.md`, `gates.md`, `claude-md.md`), the three templates (`spec-template.md`,
`user-template.md`, `brain-template.md` — absorbing dev-system-spec / dev-manager-skill /
dev-ai-brain), `self-check.md`, DELETE `skills-global.md`. Plus the **rules-gate** (opens
the rules door: a promise-carrying rule edit must carry/keep a green guard test), the
**per-repair "own declared file only" write gate** (the ф2 second owner click), and the
**ledger per-step self-check**.

## LOCKED decisions
- ONE design serves all nine phases; no further designs (D30). ф1–ф5 by hand; ф6–ф9 autonomous.
- Doors map D18 + circuit breaker D27.1 + frozen limits D22. Verifier independence D29-C3.
  Advisor policy D26 (`agent-models.md` carries the ladder). Naming `selfheal` everywhere.
- Out of scope forever: night CODE runs, live-run auto-acceptance, prod-brain repairs,
  Telegram (D30).
- ф1 is CLOSED (this session): DB live (137→139+ repair rows incl. Post-work journals),
  hooks installed (`672250ba`), batteries at `tooling/selfheal/batteries/` (both green),
  rule texts live. Do not re-litigate ф1 shapes.
- Skill edits follow `writing-skills` + `skill-creator` discipline (owner memory: test
  wording first, probe mandatory) — the harden reform IS a skill-family edit and needs the
  owner's explicit go for each governed file it rewrites (the machine's own doors: skills
  door OPEN, hooks/settings doors CLOSED — the write gate click is the owner's).

## SCOPE of next step (Plan)
Zero-context TDD plan for ф2 from the design sections above: file map for
`.claude/skills/harden-skill/` (spine + inserts + templates + self-check), the rules-gate
guard test mechanics, the per-repair write-gate hook (staged diff + battery, owner click),
ledger per-step self-check wiring, deletions (`skills-global.md`) with citation sweeps.
Consult `dry` cards + reuse probe for any new tooling symbol. NOTE: the FIRST action of the
next main-checkout session (before or at Plan start) is the deferred master merge — see
GOTCHAS «merge pending».

## READ-FIRST
1. Design §3-F + D8 + D12 + D20 + D29-C3 (the exact content list the reform must ship) and
   §3-E «Second, smaller click at ф2» + §3-J ф2 rows (rules-gate, per-repair write gate).
2. `.claude/skills/harden-skill/SKILL.md` as it exists today (the base being reformed) +
   `.claude/skills/dev-system-spec|dev-manager-skill|dev-ai-brain` (absorbed into templates).
3. `docs/development/ledger.md` — this Post-work's step ledger (evidence + what was journaled).
4. selfheal DB repair queue: `psql -d selfheal -c "select id, repair_class, status from
   repairs where status in ('open','proposal') order by id"` — repairs 30–32 are ф2-harden
   seeds (install double-apply cleanup; fail-open gates; session-start parse).

## GOTCHAS
- **MERGE PENDING (do FIRST in the main checkout):** the whole ф1 ran on branch
  `worktree-selfopt-bootstrap-design`; this Post-work merged master INTO it (`ddf0e97f`,
  conflicts resolved: ledger branch-side per owner lock, kpi.json counters summed 38/5,
  process-observations unioned) so the branch is a strict superset of master `84f922ce`.
  The final fast-forward was BLOCKED at close time — the main checkout was claimed by a
  live session (checkout-claim, PID alive at 12:47 UTC). Next session in the main checkout:
  `git merge --ff-only worktree-selfopt-bootstrap-design` → then
  `git worktree remove .claude/worktrees/selfopt-bootstrap-design` + delete the branch.
  Until then master does NOT have ф1 — the MAIN-checkout `dev-hand-off` skill is unpatched
  and the selfheal rules/hooks exist only on the branch.
- **Owner click pending (repair 30):** `install.sh` double-applied its diffs at T14 — the
  installed `dev-ledger-gate.sh` carries the Self-review block twice (inert),
  `settings.json` has duplicate `PreCompact`/`ConfigChange` keys (inert, identical) AND a
  duplicated SessionStart `compact` matcher entry (compact-restore hook fires twice per
  compaction), and `approved-config.sha256` was stamped over the corrupted files. Ready
  one-click fix: `bash others/selfheal-f1-postwork/fix-double-apply.sh` (worktree copy;
  gitignored — re-stage it if the worktree is removed first: content also described in the
  process-observations row). Doors hooks+settings = owner button.
- **ф2-harden seeds from this Post-work (repairs 31+32):** three f1 gates FAIL OPEN on
  their own tool failure (watchman empty-lib-output → exit 0; harden-marker `|| exit 0` on
  jq/git failure; ledger-gate silently skips its checks); `session-start.sh` numbers line
  misparses when `state.doors` is NULL (unquoted `set --` drops the empty field). Fold the
  fixes into the ф2 hook click.
- **The self-review gate is LIVE** — every hand-off commit needs a non-empty
  `## Self-review` section (this file carries one; the WORKTREE `dev-hand-off` skill
  documents it; the main-checkout copy gains it at merge).
- **ConfigChange watchman is armed:** any settings/hooks edit not matching
  `.claude/approved-config.sha256` exits 2. After an OWNER-approved change regenerate:
  `bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256`.
- **Enum↔CHECK drift-lock now exists** (`tests/tooling/selfheal/test_model_sql_sync.py`) —
  a new enum member or CHECK widening must update BOTH files or the suite goes red.
  `GreenTier` was DELETED as dead (nothing consumed it) — ф2/ф3 re-adds it when the
  verifier pipeline actually writes `green_tier` (the DB column + CHECK are already there).
- **Circuit breaker: doors=closed** (`psql -d selfheal` → `state.doors`) — repairs journal
  as proposals only; reopening is the owner's alone.
- Live selfheal DB is real: rollback = `dropdb selfheal` (derived, reseedable). Repo tests
  never touch it (throwaway `selfheal_test_*` on :5433 only).

## NOT DONE / residual (mandatory)
- **Master fast-forward not executed** — main checkout claimed by a live session at close
  time (evidence: `.git/session-claim` PID 122289 alive 12:11→12:47 UTC). Branch is
  merge-ready; see GOTCHAS «MERGE PENDING».
- **Repair 30 not fixed** (install double-apply: dev-ledger-gate dup block, settings.json
  dup keys + dup compact matcher, sha stamped over both) — hooks+settings doors are
  owner-buttons; ready script staged (gitignored), journaled in DB + process-observations.
- **Repairs 31+32 not fixed** (fail-open gates; session-start NULL-doors parse) — same
  closed doors; ф2 material.
- **Migrate runner rollback + advisory-lock concurrency tests** deferred — generic pattern
  mirrored from the proven `db/migrate.py`; flagged by pr-test-analyzer as low priority.
- **Memory index refresh** for ф1-shipped state — done at the very end of this session
  (after the close commit); if the session died before it, the memory files still describe
  Execute-time state.
- **Deferred by design:** package/CLI/`kind=memory` registry rows → ф4; `docs/system`
  specs rows → ф8; machine's own system spec → ф4 (D27.5); named-PII redaction limit
  (phones+secrets only, stated in `sanitize.py`); watchman scope = project+local settings.
- process-observations this session: 2 rows appended (install double-apply · fail-open
  gates + session-start parse) + 1 row extended (the double-apply row grew the settings.json
  blast radius) — plus the Execute session's gate-friction row rode in via the merge.

## ⚠️ Owner — proposals
- **Click 1 (ready):** run `others/selfheal-f1-postwork/fix-double-apply.sh` — dedupe the
  double-applied install (dev-ledger-gate second block · settings.json duplicate
  `PreCompact`/`ConfigChange` keys + duplicate `compact` matcher entry) and restamp
  `approved-config.sha256`. Re-run: `bash tooling/selfheal/batteries/battery-b.sh` → ALL
  PASS. Harden: future installs get an idempotency guard (post-apply marker count == 1).
- **ф2 hook click will also carry:** fail-closed rewrites of the three f1 gates (repairs
  31) + the `session-start.sh` `read -r` parse fix (repair 32) — batteries first, as always.
- No hatch growth, no unmerged worktree branches, no other rule/skill observations beyond
  the process-observations rows named above.

## Self-review
- **What I missed at first:** the double-apply — I diffed staged-vs-installed for the
  batteries move and caught `dev-ledger-gate.sh`, but only the step-6 code-reviewer caught
  that `settings.json` took the SAME hit; I extended repair 30 after verifying. Lesson: when
  an installer bug corrupts one target, audit EVERY file the installer touched, not the one
  you tripped over.
- **What I did twice:** committed the batteries move before staging the battery EDITS
  (git mv staged the rename, the Edit-tool changes stayed unstaged) — caught by the
  `rename 100%` line in the commit output, fixed by amend. Habit: after `git mv` + edit,
  `git add` the moved paths explicitly before committing.
- **What could be simpler:** the kpi.json merge resolution needed mental counter-arithmetic
  (base + both deltas); a merge driver or a "counters are per-checkout, merge = sum deltas"
  note in the dry skill would remove the thought entirely — left as an observation only.
- **Where time leaked:** the ledger-gate hook pre-blocks the whole Bash call that contains
  a `git commit` token, so my append+commit compound calls were rejected twice before I
  split them — the same substring-matching over-breadth already journaled by the
  claim-guard session (process-observations 2026-07-21 hook-gap row).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/<date>-selfheal-f2-plan.md`.
(First: the deferred master merge — GOTCHAS «MERGE PENDING».)

## OUT of scope
ф3+ material: `tooling/selfheal/` conductor/limits/leases/decoys, Saturday works, rot
checker, package mechanism, file-accumulator deaths, CLAUDE.md full rewrite, anything
autonomous. Prod brains, night code runs, Telegram — out of the whole design (D30). The
pre-existing `apps/` ruff/jscpd debt is not this phase's.
