# Hand-off — selfheal-hook-shadow

**Backlog row:** `docs/development/backlog.md` → §selfheal → "selfheal-hook-shadow".
**Design:** — not written yet (born at Design: `docs/development/plans/<date>-selfheal-hook-shadow-design.md`).
**Plan:** — not written yet.

## Checklist
- [ ] Design · commit `<hash>`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
PRE-PHASE 2 before selfheal-ф7 (owner word 2026-08-11): shadow-doubler verification so the
machine can repair HOOKS itself. The FIXED hook installs as a shadow beside the still-enforcing
old one; on EVERY real firing both run and see the same live process context (mechanically
satisfies `process.md`'s LIVE-FIRE rule — the scenario battery faked exactly what hooks read,
repair 258), only the old one decides; the shadow logs agree/disagree. Promotion ladder
`shadow → warn → enforce` after N consecutive real agreements; ONE disagreement auto-reverts to
last-known-good. Industry anchors from the backlog row: GitHub Scientist (control+candidate in
one real invocation), Diffy noise-floor, OPA Gatekeeper `dryrun → warn → deny` (research
2026-08-11, session 293d8b91).

## LOCKED decisions
- PILOTS = the parked hook repairs: 457 (`require-harden-marker.sh`), 332/436 (the
  checkout-claim pair), 719 (`block-git-push.sh`) — backlog row, owner word 2026-08-11.
  «sync at apply time»: re-read those repair rows from the selfheal DB at Design; their
  status may have moved since this seed.
- Row 551 is NOT a pilot — removed at pre-phase-1 Plan (2026-08-11): its finding was the
  checker's `_CITATION` regex phantom (same as repair 550), closed `obsolete` at pre-phase-1
  T12; there was never a hook defect there to shadow.
- Rule row 550 (`selfheal.md`) deliberately NOT here — left to the machine's own re-equip
  lane (proven on repair 19, 2026-08-11).
- Shadow execution lives in hook CONTENT + engine (door_hook + owner-word engine edits);
  `settings.json` WIRING is never touched (the doors table, `.claude/rules/selfheal.md`).

## SCOPE of next step
Design stage: a fresh design doc `docs/development/plans/<date>-selfheal-hook-shadow-design.md`
from the backlog row — the shadow-runner mechanism, the agree/disagree log, the promotion
ladder's N, the auto-revert, and how the engine launches/judges a shadowed hook repair.
Per `.claude/rules/agent-models.md` this is a NEW system's design → Fable + ultracode.

## READ-FIRST
1. `docs/development/backlog.md` → the "selfheal-hook-shadow" row — the concept, pilots and
   industry anchors, all owner-worded 2026-08-11.
2. `docs/system/tooling/selfheal.md` — the SHIPPED machine this phase extends (front gates,
   janitor, ready queue, env-death accounting, breaker legs, catch-up report — all landed at
   pre-phase 1, commits `8f5ebd21f`…`f708f5eed`).
3. `.claude/rules/process.md` §Hard boundaries — the LIVE-FIRE probe rule this phase exists to
   mechanize (repair 258's evidence), and the hooks door row in `.claude/rules/selfheal.md`.
4. `tooling/selfheal/engine/hook_repair.py` + `batteries.py` — the existing hook-repair belts
   the shadow ladder composes with, and `psql -d selfheal` rows 457/332/436/719 (the pilots).

## GOTCHAS
- The scenario battery stays NECESSARY, never SUFFICIENT, for hooks that read their own
  process context (`process.md` LIVE-FIRE) — the shadow mechanism is the sufficiency half;
  do not let the design retire the battery.
- `.claude/settings.json` is READ-ONLY forever — a shadow must ride INSIDE the registered
  hook script's content, never via new wiring.
- Pre-phase 1's front gates changed conductor test semantics: with doors OPEN every conductor
  test runs the preflight through the shim (`CLAUDE_SHIM_PREFLIGHT`); a hook-shadow test
  touching the conductor inherits that.

## NOT DONE / residual (mandatory)
- Nothing started — this is a seed; no stage has run. The design doc does not exist yet.

## Self-review (mandatory)
- Seed pass only: content grounded in the backlog row + pre-phase-1's shipped state; the pilot
  list is tagged «sync at apply time» because repair-row statuses move between sessions.

## NEXT
Design — invoke `dev-design` → `docs/development/plans/<date>-selfheal-hook-shadow-design.md`.

## OUT of scope
`settings.json` and hook WIRING · the OOM cause (repair 803) · selfheal-ф7's skills merge ·
any frozen-limit change · bot code (`apps/`, `libs/`, `webapp/`) · deploy / `main` merge.
