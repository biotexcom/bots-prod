# Hand-off — tooling-dry-2 (the GATES; concept part ⑤)

**Backlog row:** `docs/development/backlog.md` → `### infra` → "tooling-dry-2".
**Design:** `docs/development/plans/2026-07-08-tooling-dry-design.md` (READ FIRST — §3 Phasing
+ **§4.8** carries the exact diff texts). Shared multi-phase design (dry-1 + dry-2), commit `2ddabc65`.
**Seed concept (owner-LOCKED):** `docs/development/plans/2026-07-08-dry-tooling-design.md`.
**Plan:** — not written yet (this phase's NEXT).

## Working setup (owner 2026-07-09)
This phase runs in its OWN worktree **`/root/clinic-bot-dry-2`** on branch **`dry-2`** (created off
master `34ceefb8`, right after dry-1 was merged + its `dry-postwork` branch deleted). **Copy
`.env.test` in FIRST** — a fresh worktree does NOT carry gitignored files, so tests fail with
32+32 spurious env errors until you do (process-observations 2026-07-09):
`cp /root/clinic-bot/.env.test /root/clinic-bot-dry-2/.env.test`. Merge `dry-2 → master` only on
the owner's explicit go (fast-forward if master hasn't moved; else expect a trivial `ledger.md`/
`backlog.md` conflict).

## Checklist
- [x] Design · commit `2ddabc65` (shared with dry-1 — §3 Phasing splits the two phases)
- [ ] Plan · commit ``
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
Concept **part ⑤ — the gates**. dry-1 built the mechanism (`tooling/dry/`: ast-grep blacklist ·
jscpd radar · grimp registry · SIZE ratchets · `check.sh` · the `dry` catalog skill). dry-2 wires
the dev cycle INTO it: Execute applies the design **§4.8** diff texts to the four `dev-*` skills and
adds one word to a hook, then rolls each edited skill through the LOCKED `skill-creator → /harden-skill`
pipeline, then a gate-canary acceptance proves the new gates actually fire.

## LOCKED decisions
- **Owner AUTHORIZED the §4.8 dev-skill edits 2026-07-08 (standing, no per-edit re-ask)** — scoped
  to the §4.8 texts only. This is the ONLY dev-* skill / hook editing allowed; anything beyond §4.8
  still needs the owner (CLAUDE.md «owner-governed»).
- **Order is HARD: dry-2 only AFTER dry-1** — the gates reference the `dry` skill, `docs/system/dry-registry.md`,
  and `tooling/dry/check.sh`, all shipped by dry-1 (CLOSED 2026-07-09, Post-work `f441a2af`).
- The four §4.8 edits (design change 10): dev-design reuse-gate · dev-plan catalog-check +
  `REUSE-CATALOG` ledger line · dev-execute «don't write the 3rd duplicate» · dev-post-work **new
  step 3 «dry gate»** (full renumber 0→9, so dry findings land BEFORE `/test-quality`·`/audit`·review).
- Hook one-worder: add `REUSE-CATALOG` to `REQUIRED_GATES` in `.claude/hooks/require-selfverify.sh`
  (the hook already enforces a keyword list — cheapest enforcement, proven mechanism).
- Every edited skill is (re)born via `skill-creator` (structure + description-trigger optimization +
  trigger eval), THEN `/harden-skill` — never hand-rolled (CLAUDE.md exception-3 pipeline).

## SCOPE of next step (Plan)
Author `docs/development/plans/2026-07-08-tooling-dry-2.md` — a TDD task breakdown that: (1) applies
each §4.8 diff text to its skill (`dev-design`/`dev-plan`/`dev-execute`/`dev-post-work`) + the hook
one-worder; (2) runs the `skill-creator → /harden-skill` rollout per edited skill; (3) a gate-canary
acceptance — prove a plan missing `REUSE-CATALOG` is BLOCKED by the hook, and that dev-post-work's new
step 3 runs `tooling/dry/check.sh`. Plan asks the owner NOTHING (close every fork at Design; the §4.8
texts are already fixed) — see `feedback_plan_stage_no_questions`.

## READ-FIRST (Plan session)
1. Design **§4.8** — the verbatim diff texts for the four skills + the hook (do NOT paraphrase; the
   Plan tasks apply them as written). Plus §3 Phasing (change 10, the phase boundary).
2. The four target skills as they stand today: `.claude/skills/dev-design/`, `dev-plan/`,
   `dev-execute/`, `dev-post-work/` (+ `.claude/rules/process.md` route) — to slot the §4.8 texts.
3. dry-1's shipped surface the gates call: `tooling/dry/check.sh` (the ONE gate entry point — now with
   the 0-pairs floor-guard + `size_ratchet --check`, Post-work `f441a2af`), `docs/system/dry-registry.md`,
   and `.claude/skills/dry/`.
4. `.claude/hooks/require-selfverify.sh` — the `REQUIRED_GATES` keyword list the one-worder extends.

## GOTCHAS
- **`require-selfverify.sh` reads `$CLAUDE_PROJECT_DIR` (the MAIN worktree), not the session cwd**
  (process-observations #80, 2026-07-08): a sibling worktree's dirty plan can BLOCK an unrelated
  commit. Workaround proven in dry-1: split `git add` and `git commit` into separate calls, commit
  with explicit pathspec. If dry-2 runs in its own worktree, expect the same.
- dev-* skill edits are **owner-governed** — pre-authorized ONLY for the §4.8 texts. Do not "improve"
  anything else in those skills; surface any other idea as an owner-proposal.
- `/harden-skill` on a catalog/judgment skill takes a STOP branch (no hook) — but the dev-* skills are
  PROCESS skills with steps, so their harden runs the full path. Don't copy dry-1's `dry`-skill
  best-effort branch here.
- The gate-canary acceptance must actually TRIP the gates (a plan without `REUSE-CATALOG` → hook RED;
  step-3 `check.sh` runs), not just assert the text is present — dry-1's lesson: string-grep ≠ behaviour.

## NOT DONE / residual (mandatory)
- Seed only — NO stage of dry-2 executed yet (Plan/Execute/Post-work all pending). Everything above is
  grounded from the design + backlog row, not from work done this session.
- The §4.8 texts have not been re-validated against the CURRENT dev-* skills this session; the Plan
  session must diff them (the skills may have shifted since 2026-07-08).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-08-tooling-dry-2.md`.

## OUT of scope
The mechanism itself (dry-1, CLOSED — do not re-touch `tooling/dry/**`); anything beyond the §4.8
diff texts + the one hook word; ANY `CLAUDE.md` edit; the deferred dry-1 review hardening (see git
log `f441a2af` message + the dry-1 Post-work ledger residuals).
