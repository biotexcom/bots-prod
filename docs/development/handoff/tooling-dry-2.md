# Hand-off — tooling-dry-2 (the GATES; concept part ⑤)

**Backlog row:** `docs/development/backlog.md` → `### infra` → "tooling-dry-2".
**Design:** `docs/development/plans/2026-07-08-tooling-dry-design.md` (§3 Phasing + §4.8). Shared
multi-phase design (dry-1 + dry-2), commit `2ddabc65`.
**Seed concept (owner-LOCKED):** `docs/development/plans/2026-07-08-dry-tooling-design.md`.
**Plan:** `docs/development/plans/2026-07-08-tooling-dry-2.md` (READ FIRST — the Execute session
works FROM THE PLAN; it embeds the final verbatim texts, anchor-validated 2026-07-09, so the
design §4.8 is background, not the copy source).

## Working setup (owner 2026-07-09)
This phase runs in its OWN worktree **`/root/clinic-bot-dry-2`** on branch **`dry-2`** (off master
`34ceefb8`). `.env.test` already provisioned (copied 2026-07-09). Merge `dry-2 → master` only on
the owner's explicit go.

## Checklist
- [x] Design · commit `2ddabc65` (shared with dry-1 — §3 Phasing splits the two phases)
- [x] Plan · commit `8f9d815b`
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
Concept **part ⑤ — the gates**. dry-1 built the mechanism; dry-2 wires the dev cycle INTO it:
apply the §4.8 texts to the four `dev-*` skills + one word to `require-selfverify.sh`, add a
gate-wiring drift-lock test, roll each edited skill through `skill-creator → /harden-skill`, and
prove with live canaries that the gates actually fire.

## LOCKED decisions
- **Owner AUTHORIZED the §4.8 dev-skill edits 2026-07-08 (standing, no per-edit re-ask)** — scoped
  to the §4.8 texts + the plan's applied-syncs (C1–C3) + the LOCKED harden spine (C6). Anything
  else in those files still needs the owner.
- **Order HARD: edits (T1–T5) → rollout (T6–T9) → acceptance (T10)** — design §4.8.6.
- The four §4.8 edits: dev-design reuse-gate · dev-plan catalog-check + `REUSE-CATALOG` gate ·
  dev-execute «don't write the 3rd duplicate» · dev-post-work new step 3 «dry gate» (renumber 0–9).
- Hook one-worder: `REUSE-CATALOG` → `REQUIRED_GATES` in `.claude/hooks/require-selfverify.sh`.
- Rollout per skill: `skill-creator` pass (structure + written trigger verdict; eval loop ONLY if
  a description actually changes — plan C5) then one owner-authorized `/harden-skill` run.

## SCOPE of next step (Execute)
Work the plan task-by-task (T1→T11), TDD per task, one commit per task, ALL in
`/root/clinic-bot-dry-2`. New file: `tests/tooling/dry/test_gate_wiring_drift.py` (grows one test
fn per edit task). Acceptance artifacts under `others/dry2-acceptance/` (gitignored, never staged).

## READ-FIRST (Execute session)
1. The plan `2026-07-08-tooling-dry-2.md` IN FULL — Global constraints + Clarify log C1–C12 are
   binding; the final texts live in Tasks 1–5 (copy from the PLAN, not the design).
2. Design §4.8.6 + §5.6 (rollout mandate; skill-creator-missing fallback).
3. `tooling/dry/check.sh` (untouched dry-1 surface T10 exercises).

## GOTCHAS
- **Worktree hook bypass (plan C12):** the plan/ledger gates resolve repo root from the SESSION
  cwd (`/root/clinic-bot`), so commits into this worktree are NOT inspected by the hooks — the
  discipline (separate add/commit, complete ledgers) is on you; observation filed.
- **/harden-skill must target the WORKTREE paths** (`/root/clinic-bot-dry-2/.claude/skills/…`)
  and must NOT copy hook scripts into `$CLAUDE_PROJECT_DIR` (= the MAIN worktree) — the
  commit-gate is already installed; plan T6–T9 step 3 has the guard.
- **Gates go LIVE only at merge (plan C7)** — sessions load skills/hooks from `/root/clinic-bot`
  master; the acceptance proves the worktree copies by explicit path, which is valid because the
  script logic (not registration) changed.
- **T10(c) violation canary:** if the RED run fires on anything OTHER than the probe file, that
  is REAL new debt — handle per gate rules before closing the task; probe must be deleted after
  (`git status --short` clean is part of the DoD).
- The §4.8.5 renumber touches `dev-ledger-gate.sh` MESSAGE text (§8→§9, plan C3) — text only,
  zero logic; the gate itself is completeness-based and renumber-safe (verified at Plan).
- dry-1 lesson stands: string-grep ≠ behaviour — T10's probes ARE the acceptance, the drift-locks
  are only the regression insurance.

## NOT DONE / residual (mandatory)
- No Execute work started — Tasks 1–11 all pending; the four skills, the hook, and the test file
  are untouched in this worktree (verified: all 7 target strings grep-ABSENT at Plan).
- The rollout's expected «description unchanged» verdicts (plan C5) are a Plan-time prediction,
  not a verified fact — Execute records the real per-skill verdicts.
- Full `pytest tests/` NOT run this session (only `tests/tooling/` surfaces are touched by the
  plan; the full suite belongs to Post-work step 0). `check.sh` GREEN run evidence is from THIS
  worktree, 2026-07-09.
- process-observations: **2 rows appended this session** (design-text rot between phases; sibling-
  worktree hook bypass).

## ⚠️ Owner — proposals (review after the fact)
- applied-sync (planned for Execute, per CLAUDE.md exception 2): dev-plan «SEVEN»→«EIGHT» gate
  count (C1) · dev-post-work step-3 enumeration extended to shipped check.sh (jscpd self-test +
  SIZE ratchet, C2) · `dev-ledger-gate.sh` §8→§9 message text (C3) · `require-selfverify.sh`
  header-comment line naming REUSE-CATALOG (T3).
- Process candidates (observations, for retro): hooks derive repo root from `git -C` when
  present; seed hand-offs mark deferred verbatim texts' enumerations as «sync at apply time».

## NEXT
Execute — invoke `dev-execute` → work `docs/development/plans/2026-07-08-tooling-dry-2.md` T1→T11.

## OUT of scope
`tooling/dry/**` (dry-1 CLOSED — check.sh untouched); anything in the dev-* skills / hooks beyond
the plan's Tasks 1–5 texts + C1–C3 syncs + the harden spine; ANY `CLAUDE.md` edit; merge to
master; deploy; the deferred dry-1 review hardening (git log `f441a2af`).
