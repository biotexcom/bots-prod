# Hand-off — selfheal (ф1 Core)

**Backlog row:** `docs/development/backlog.md` → «### selfheal» (bottom section) → "selfheal-ф1 — Core".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (READ FIRST — the full spec: §§1–8, decision blocks D1–D30, build inventory §3).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `b21e4bcd`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
selfheal-ф1 "Core" — the first construction phase of the instruction-estate self-repair machine: the `selfheal` Postgres DB (6 tables + estate seed + K-remainder seed rows + metrics backfill from old session records) · rules `.claude/rules/selfheal.md` + `.claude/rules/agent-models.md` · the 3-line self-heal order block in CLAUDE.md · ONE owner-click hook batch (session-start numbers line, hand-off self-review section, compaction hook pair + gitignore guard, ConfigChange watchman, worktree-exemption removal) · text sanitization + secret/PII redaction at the DB-write choke point. Exact contents per artifact: design §3 (Build inventory) items A–E + J's ф1 guards.

## LOCKED decisions
- **Owner 2026-07-21: retro proposals П2–П15 (retro-reports/2026-07-18.md) are UNPARKED.** ф1 seeds them into `repairs` as ACTIVE queue rows (not waiting-owner) so the first working Saturdays pick them up by priority. Exceptions — do NOT seed duplicates for items the construction already absorbs: П13 (dev-ai-brain trigger → solved structurally at ф2), П14 (right-sized testing → D24 goal-function hypothesis), П15 (first-pass-clean code → D24 hypothesis); seed those three as references "covered by construction", closing automatically when their phase ships.
- ONE design serves all nine phases; no further designs are written (design D30, owner). ф1–ф5 by hand (Plan→Execute→Post-work each); ф6–ф9 autonomous.
- The machine runs ONLY after ALL construction phases are built; then a trial period (2 Saturday runs to a `selfheal/trial` branch, owner reviews the diff) — D27.2.
- Everything data-shaped lives in the DB; files exist only for instructions (D19). No Telegram delivery of anything — the owner asks in-session (D29 owner-rejected list).
- Doors map D18 (skills open · pure moves open · rules after the rules-gate · prod brains propose-only · hooks/settings = owner button forever) + circuit breaker D27.1 + limits D22 (frozen config).
- Verifier independence per D29-C3: probe registered at trip time; verifier dispatched by conductor/DB, NEVER by the fixer; two-tier GREEN (fact | model-opinion→provisional).
- Advisor policy D26: attempt 1 = Sonnet fixer + `--advisor claude-opus-4-8` (consult BEFORE committing to an approach); attempt 2 = Fable as MAIN, no advisor (Fable-as-advisor unavailable + encrypted — verified 2026-07-21).
- Naming: `selfheal` everywhere (rule, engine `tooling/selfheal/`, DB); "optimizer" is dead.
- Out of scope forever for this design: night CODE runs, live-run auto-acceptance, prod-brain repairs, Telegram (D30).

## SCOPE of next step (Plan for ф1 ONLY)
Design §3 items A (DB, 6 tables per D25 + seeds + backfill) · B (`selfheal.md` — full content list in §3-B) · C (`agent-models.md`) · D ф1-part (CLAUDE.md order block only) · E (the ф1 hook batch — prepare diffs + batteries; INSTALL is the owner's click) · J ф1 guards (gitignore guard, ConfigChange watchman, settings/hooks sha lock, invisible-Unicode scanner) · sanitization/redaction code. NOT ф2+ material (harden reform, rules-gate, engine, Saturday).

## READ-FIRST
1. The design doc IN FULL — especially §3 Build inventory (the builder's checklist) + D25 (schema) + D29 (C1/C2/C3 security fixes that shape ф1 artifacts).
2. `others/audit/2026-07-18-estate.md` — the seed data for the `artifacts` table (row-by-row inventory).
3. `others/audit/rule-guards-report.md` — the K-remainder items that become the first `repairs` seed rows.
4. `others/hooks-proposal/` (main checkout, gitignored — NOT in this worktree) — the compaction hook drafts; their hardcoded paths still point at `others/compaction-snapshots` and must be updated to `docs/compact-snapshots/` at install.
5. `others/retro_speed_mine.py` (main checkout) — the miner seed for the metrics backfill.
6. `.claude/hooks/require-harden-marker.sh` — the worktree exemption at line 19 that ф1 removes for machine sessions; `.claude/hooks/session-start.sh` — the hook the numbers line extends.

## GOTCHAS
- **OWNER DECISION 2026-07-21: the whole ф1 runs ON THIS WORKTREE BRANCH (`worktree-selfopt-bootstrap-design`), parallel to the conveyor work in the main checkout; the merge into master happens ONCE, at ф1's Post-work.** Practical consequences: (1) Plan and Execute sessions START IN THIS WORKTREE — `cd /root/clinic-bot/.claude/worktrees/selfopt-bootstrap-design && claude` (the hand-off/backlog/design are only on this branch until the merge); (2) at ф1 Post-work, merge the branch into master — fast-forward will NOT work (master moves under the conveyor); expect ONE small conflict on `docs/development/ledger.md` (single-page, ephemeral — take THIS branch's side) while backlog sections merge clean; (3) the ф1 hook batch installed on this branch does not affect main-checkout sessions until the merge — intended.
- The design gate `require-selfverify.sh` requires: stage and commit in SEPARATE Bash calls; a literal `## New components/concepts` heading (numbered variants are rejected); a literal `Reuse verdict:` line.
- `others/` is NOT copied into worktrees (gitignored) — hooks-proposal drafts, estate audit, research files live in the MAIN checkout's `others/` only. Research reports for this design: main checkout `others/research/` (fable-adversarial-review, skillopt-sleep-deep-read, advisor-mechanics, plugin-update-cleanup, mid-task-repair-interruption, selfopt-prior-art, reuse-probe) — this worktree also carries copies made during the session.
- `docs/development/ledger.md` is per-stage: the Design ledger currently occupies it; Plan overwrites it with its own.
- The interim Saturday retro timer (`optimizer/`, systemd `process-retro.timer`) KEEPS RUNNING during construction — it is absorbed only at ф4; do not touch it in ф1.
- Session records auto-delete at ~30 days (`cleanupPeriodDays`) — the ф1 metrics backfill should run EARLY in the phase to capture the maximum history window.
- The `state` table (6th) was added at finalization — older memory/summaries may say "5 tables"; the design (D25) is the truth.
- CLAUDE.md + `.claude/rules/*` + hooks are owner-governed: ф1's rule files and hook diffs are PREPARED by the session but land via the owner's explicit click (the hook batch is designed as ONE click; the second small click is at ф2).

## NOT DONE / residual (mandatory)
- The branch is deliberately NOT merged into master (owner decision — merge once at ф1 Post-work; see GOTCHAS #1). Until then, master's backlog/hand-off do not show this phase.
- ф3 probes deferred by design (recorded in D26): `--advisor` in headless `-p` with a valid pair · advisor key in CLI JSON `modelUsage` · JSONL shape of advisor consults · advisor billing itemization on the $200/mo line.
- The valid-pair advisor dialog was NOT end-to-end proven (the 2026-07-21 probe ran Fable-main, where the Opus advisor was rejected by the pairing rule; "Four" came from the main model). ф3's first task.
- Memory summaries (MEMORY.md index entries about this phase) not yet updated to the final design state — the closing session should refresh the `project_autonomous_self_repair_design.md` pointer at its end-of-session memory pass.
- process-observations.md lines appended this session: 0 (stated honestly — corrections were captured as memory feedback + design D-blocks instead; the accumulator itself is scheduled to die into the DB at ф4).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/<date>-selfheal-f1-plan.md` (≤16 tasks, TDD, against design §3 items A–E + J-ф1).

## OUT of scope
ф2+ material: harden reform, rules-gate, per-repair write gate, `tooling/selfheal/` engine, Saturday checker/miner, CLAUDE.md full rewrite, any autonomous operation (the machine does not run until construction completes). Prod brains, night code runs, Telegram — out of the whole design (D30).
