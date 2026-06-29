# Hand-off — docs/ + process-rules restructure (repo phase 3)

**Backlog row:** `.claude/rules/development-plan.md` → §infra → "REPO-ARCH: docs/ + process-rules".
**Design:** `docs/plans/2026-06-29-docs-process-rules-design.md` (READ FIRST — complete spec, per-file content in §4).

## 4-stage checklist
- [x] **Design** — `docs/plans/2026-06-29-docs-process-rules-design.md` · commit `9cf98f19` (full per-file content in §4.1.1 CLAUDE.md · §4.2 process.md · §4.3 skills · §4.4.1 backlog · §4.5 /audit)
- [ ] **Plan** — `superpowers:writing-plans` → `docs/plans/2026-06-29-docs-process-rules.md`
- [ ] **Execute**
- [ ] **Post-work** — `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`

## WHAT this phase is
Pure docs/governance refactor — **zero code** (one exception: the §4.5 `/audit` tooling task). (1) Move PROCESS artifacts into `docs/development/` (`plans/` + `handoff/` + new `backlog.md`) + author the 5 stage SKILLS under `.claude/skills/dev-*`. (2) Decompose the duplicated `CLAUDE.md` + `development-plan.md` governance into a thin always-loaded route (`process.md`) + on-demand stage skills (tiered loading). (3) Backlog tables → a freely-editable data file, making `.claude/rules/*` fully read-only.

## LOCKED decisions
- **3 buckets:** EAGER RULES = thin `CLAUDE.md` + `.claude/rules/process.md` (route/dispatcher) + unchanged domain rules. SKILLS = `.claude/skills/dev-{design,plan,execute,post-work,hand-off}/SKILL.md` (progressive disclosure, body on invocation). DATA = `docs/development/{backlog.md,plans/,handoff/}`.
- **Stages = SKILLS** (not plain files) — Claude Code 2026 docs recommend skills for procedural, situationally-invoked workflows; explicit `/dev-<stage>` ≈ 95% adherence. `process.md` stays an eager RULE = the DISPATCHER (a skill can't auto-launch itself). `dev-hand-off` is a helper skill (not a 5th stage), referenced by the 4 stage skills (DRY).
- `backlog.md` = one FILE (not a folder); lives in `docs/development/`. → `.claude/rules/` becomes fully read-only (backlog exception removed).
- `development-plan.md` is DISSOLVED (split into route + stage files + backlog.md).
- `notes/` NOT created; the two `scripts/*.md` dev how-tos go to `deployment/dev/` in the apps phase.
- **DEFERRED (NOT this phase):** spec-sync / English-skills / RU/UZ / drift-lock rules → a FUTURE `.claude/rules/specs.md` design. They STAY verbatim in `CLAUDE.md` through this phase (do not orphan).

## SCOPE of next step (Plan)
Write TDD step-plan `docs/plans/2026-06-29-docs-process-rules.md`:
- A migration CHECKLIST: enumerate every MANDATORY clause in today's `CLAUDE.md` + `development-plan.md` → its single new home (proves no loss, no duplication). Use design §5.
- Batches: (a) `git mv docs/plans → docs/development/plans`, `docs/handoff → docs/development/handoff`; (b) author `.claude/rules/process.md` (§4.2) + the 5 `.claude/skills/dev-*/SKILL.md` (§4.3) verbatim; (c) author `backlog.md` from the verbatim snapshot §4.4.1 (re-point paths) — verify 23/23 rows vs `development-plan.md §Backlog`; (d) slim `CLAUDE.md` to the §4.1.1 text — paste today's spec-sync / assistant-delivery / English-skills blocks UNCHANGED into its `## Spec sync` placeholder (split-not-wholesale, design §5) — then DELETE `development-plan.md`; (d2) the §4.5 `/audit` tooling task (install `pip-audit` + `gitleaks`, edit `.claude/commands/audit.md`) — has its OWN acceptance; (e) re-point path citations + in-flight hand-off links; (f) verify the loading model (design §8).
- ATOMICITY: `process.md` + the skills + deleting `development-plan.md` land in ONE pass — never leave both the new route AND the old monolith loaded together (dual route = conflicting cycle instructions).
- This phase has NO pytest target (docs only) — acceptance is grep + a fresh-session read-through (design §10). Note that in the plan.
- Carry the skill audit trail (most skills SKIP — no code; prove each).

## READ-FIRST (Plan session)
1. `docs/plans/2026-06-29-docs-process-rules-design.md` — per-file content (§4), migration map (§5), moves (§6), acceptance (§10).
2. `.claude/rules/development-plan.md` — the CURRENT cycle + the exact backlog tables to extract (you are dissolving this file).
3. `CLAUDE.md` — the CURRENT governance prose to split/slim (and the spec rules to LEAVE).

## GOTCHAS
- **Rewriting the cycle while using it** — the new `process.md` + the `dev-*` skills must be self-consistent BEFORE deleting `development-plan.md`; a fresh session reading only `process.md` must be able to run any stage.
- **De-dup, don't double-move** — content is duplicated across the two files today; each fact lands in exactly ONE new home.
- **Split-not-wholesale (design §5)** — today's `## Phase rules` INTERLEAVES keep (spec-sync/assistant/English → STAY) with move-out (editing-forbidden → owner-governed+process.md, phase-completion → dev-post-work, read-before-step → process.md). Migrate bullet-by-bullet. The final CLAUDE.md text is §4.1.1; `## During development` STAYS as short pointers.
- **Rule edits pre-authorized for THIS phase only** (owner-authorized restructure); after it `.claude/rules/*` is read-only.
- **Spec rules stay in `CLAUDE.md`** — intentional deferral; do not half-move them.
- **This phase's OWN hand-off paths flip** — until the move lands, this file lives at `docs/handoff/docs-process-rules.md`; the Execute step moves it under `docs/development/handoff/` and updates the backlog link.

## NEXT
**Plan** — read the design + current `CLAUDE.md`/`development-plan.md` in main context (no subagents), then `superpowers:writing-plans` → `docs/plans/2026-06-29-docs-process-rules.md` with the migration checklist + batches + skill audit trail. Then tick Plan here (+ commit hash) and commit.

## OUT of scope
`.claude/rules/specs.md` (spec rules — future design) · brain specs → `ai/skills/` (ai phase) · product/system specs · `scripts/` (ai phase) · `apps/`+`deployment/` (phase 2) · any code/behaviour change.
