# Hand-off — docs/ + process-rules restructure (repo phase 3)

**Backlog row:** `docs/development/backlog.md` → §infra → "REPO-ARCH: docs/ + process-rules".
**Design:** `docs/development/plans/2026-06-29-docs-process-rules-design.md` (READ FIRST — complete spec, per-file content in §4).

## 4-stage checklist
- [x] **Design** — `docs/development/plans/2026-06-29-docs-process-rules-design.md` · commit `9cf98f19` (full per-file content in §4.1.1 CLAUDE.md · §4.2 process.md · §4.3 skills · §4.4.1 backlog · §4.5 /audit)
- [x] **Plan** — `docs/development/plans/2026-06-29-docs-process-rules.md` · commit `744af974` (8-task TDD step-plan + migration checklist + live-backlog/atomicity safeguards)
- [ ] **Execute** — `superpowers:executing-plans`, tasks T1–T8 in main context on `master`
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

## SCOPE of next step (Execute)
`superpowers:executing-plans` → run the 8 tasks in `docs/development/plans/2026-06-29-docs-process-rules.md` (main context, `master`, no subagents):
- **T1** `git mv docs/plans → docs/development/plans` + `docs/handoff → docs/development/handoff` (this hand-off file moves with it). **T2** author the 5 `.claude/skills/dev-*/SKILL.md` verbatim (§4.3.1–§4.3.5). **T3** `backlog.md` from the **LIVE** `development-plan.md §Backlog` (NOT snapshot §4.4.1). **T4** ATOMIC swap: `process.md` (§4.2) + slim `CLAUDE.md` (§4.1.1 + paste 3 spec blocks verbatim) + `git rm development-plan.md` — ONE commit. **T5** re-point active citations (5 hand-offs + `ad_telegram/system/ad-intake.md` + 2 test comments). **T6** `/audit` tooling (pip-audit + gitleaks + `audit.md`). **T7** acceptance greps + suite-green. **T8** close Execute on post-move paths.
- The plan carries the full migration checklist (every MANDATORY clause → its one new home) + the skill audit trail (all code skills SKIP, proven).
- NO pytest target (docs only) — acceptance = grep + fresh-session read-through (design §10); T4/T7 still run `pytest tests/libs/docs` + the main suite to PROVE nothing broke.

## READ-FIRST (Plan session)
1. `docs/development/plans/2026-06-29-docs-process-rules-design.md` — per-file content (§4), migration map (§5), moves (§6), acceptance (§10).
2. `.claude/rules/development-plan.md` — the CURRENT cycle + the exact backlog tables to extract (you are dissolving this file).
3. `CLAUDE.md` — the CURRENT governance prose to split/slim (and the spec rules to LEAVE).

## GOTCHAS (Plan session VERIFIED — read before Execute)
- **GOTCHA-1 — design §4.4.1 backlog snapshot is STALE; use the LIVE file.** Live `development-plan.md §Backlog` has a 5th infra row `ai-brain-bundles` the snapshot DROPS, and shows `apps-move` as `NEXT: Plan` (snapshot wrongly says `scoped`). Copying §4.4.1 = lost planned work. T3 sources EVERY row from the live file + verifies row-count equality. §4.4.1 is only the header/path-rewrite model.
- **GOTCHA-2 — in-flight hand-offs = 5, not 2.** `ai-brain-bundles.md`, `apps-move.md`, `docs-process-rules.md`, `lab3-manager-wiring.md`, `libs-reorg.md` — all move (T1) + all internal links re-point (T5). Design §7 named only 2.
- **GOTCHA-3 — citation footprint is bigger than design §7's "2 files", but no CODE reads these paths (grep-verified across .py/.sh/.json/.yaml/.toml).** ACTIVE refs outside `docs/development/` to fix in T5: the 5 hand-offs, `docs/ad_telegram/system/ad-intake.md`, 2 test COMMENTS (`tests/potential/scenarios/test_card_actions_after_save.py`, `tests/libs/docs/test_docs_system_structure.py`). The ~120 historical plan files' cross-refs are frozen archives INSIDE `docs/development/` → out of scope (acceptance only flags refs OUTSIDE). **`webapp/` is OUT OF SCOPE — separate domain, NOT part of this design; do NOT touch, do NOT ask; the acceptance grep excludes it.**
- **`tests/libs/docs/` is SAFE** — it asserts only on `docs/<project>/system/` (don't move) + parametrizes `docs/potential`+`docs/call` (don't move); it only MENTIONS `development-plan.md` in a comment. Moving plans/handoff + deleting development-plan.md breaks NO test (proven by reading the file). T4/T7 re-run it to confirm.
- **ATOMICITY (T4)** — `process.md` create + `CLAUDE.md` slim + `development-plan.md` delete = ONE commit. Never a committed state with both routes (dual route) or a CLAUDE.md pointing at a not-yet-existing process.md (dangling route).
- **Clarify #7 — state-persistence + behavioural-log** persistent rules STAY via domain rules (`middleware.md §16`+`handlers.md §7`; `logging.md §4/§10`). T4 Step 4 verifies coverage; flag owner if a gap — don't silently drop.
- **Rule edits pre-authorized for THIS phase ONLY** (owner-authorized restructure); `.claude/rules/*` read-only after.
- **Spec rules stay verbatim in `CLAUDE.md`** — intentional deferral; paste, don't half-move.
- **This phase's OWN hand-off path flips** — moves to `docs/development/handoff/docs-process-rules.md` in T1; the T8 end-of-Execute update edits it THERE + the row in the new `backlog.md` (NOT `development-plan.md`, which is gone).

## NEXT
**Execute** — `superpowers:executing-plans` → run T1–T8 of `docs/development/plans/2026-06-29-docs-process-rules.md` (main context, `master`, no subagents). Honor ATOMICITY (T4 = one commit) + GOTCHA-1 (live backlog, not snapshot). Commit each task; re-run `pytest tests/libs/docs` + the main suite at T4/T7 to prove no breakage. At T8 update THIS file (moved to `docs/development/handoff/`) + the new `backlog.md` row → `NEXT: Post-work`, then `/clear`.

## OUT of scope
`.claude/rules/specs.md` (spec rules — future design) · brain specs → `ai/skills/` (ai phase) · product/system specs · `scripts/` (ai phase) · `apps/`+`deployment/` (phase 2) · any code/behaviour change.
