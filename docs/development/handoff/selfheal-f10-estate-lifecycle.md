# Hand-off — selfheal-f10 — estate lifecycle

**Backlog row:** `docs/development/backlog.md` → section «selfheal (autonomous
self-repair machine…)» → "selfheal-f10 — estate lifecycle".
**Design:** `docs/development/plans/2026-08-18-selfheal-f10-estate-lifecycle-design.md`
— a SEED, written 2026-08-18 (`3ec34cfc7`), not a completed Design stage: no
Design session pressure-tested it and this file is the phase's FIRST hand-off.
The Design stage confirms/extends that seed, then writes the real one-liner
here.
**Plan:** — not written yet

## Checklist
- [ ] Design · commit `<hash>`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The machine repairs estate artifacts well but cannot NOTICE on its own that one
broke, is dead, or is missing — every such finding today comes from a human
tripping over it. f10 closes that loop for skills AND commands: fix the usage
counter FIRST (it counts `Skill` invocations, not reads — a knowledge part is
READ, never invoked, so retirement decisions on today's number would delete the
most-used skills), then a cheap support probe per command, then `checkup_unused`
→ owner report with `owner_pinned` blocking outright, then diagnose why
`repeated_lookup` has never recorded a row. The machine reports; the owner
deletes. **NOT autonomous** — this phase builds the machine's senses; the
machine cannot build its own.

## LOCKED decisions
- Order inside the phase is FIXED by the backlog row: usage counter first,
  everything else rests on it (evidence in the row: `docker-patterns` counter
  read 0 against 28 real reads).
- Reuse verdict in the design seed: EXTEND, no new component — wire
  `miner.mine_window`, `checker.py`, `works.py::ingest_checkup`,
  `artifacts.owner_pinned`, `invocations` that already exist. The only new
  authoring is a support probe per command. (Seed §Reuse — re-verify these
  symbols at Design; claim — verify at Design.)
- Per-part registration shipped by f7b is what makes the numbers worth acting
  on: the `artifacts` registry holds one row per group part (61/51/56/83).

## SCOPE of next step
Design stage: read the seed design in full, pressure-test it against the live
engine (`tooling/selfheal/`), settle open questions, extend/correct the doc in
place, then create this hand-off's real content and set NEXT: Plan.

## READ-FIRST
1. The design seed above — the full item list and the counter-fix rationale.
2. `docs/system/tooling/selfheal.md` — the engine spec (registry, checkups,
   miner, journal), freshly synced by f7b.
3. Backlog row "selfheal-f10" — the owner-fixed inner order and the
   `skill-creator called unused one week before the phase that depends on it`
   evidence.
4. `tooling/selfheal/engine/checker.py` + `tooling/selfheal/miner.py` — the
   two components the seed says already produce the discarded signals (verify
   the exact symbol names; the seed's list is a claim, not a fact).

## GOTCHAS
- **Boundary with selfheal-ф8 (owner 2026-08-20 «давай»):** ф8's
  code-correspondence sensors — cited-symbol existence + git-sha
  changed-since — will cover ALL registry skills, not only specs. f10 must
  NOT build a duplicate staleness sense: f10 owns dead/unused detection
  (usage counter, support probes, checkup_unused), ф8b owns stale-vs-code
  (ф8 was split 2026-08-20 into ф8a MOVE + ф8b LIFECYCLE senses). The
  census split (one or two) is settled at ф8b's Design — read the research
  doc §5 Q1 (`docs/development/plans/2026-08-20-selfheal-f8-spec-lifecycle-research.md`).
- **The five engine proposals this seed originally parked for f10 are DONE**
  — owner-ordered hand-fix session 2026-08-20, each research-grounded,
  experiment-proven RED-first, own commit, row closed: 1239 seeder can no
  longer touch `state.doors`' value (`be8f1a673`) · 1315 parse ladder +
  rejected-equipment stash (`e75b42858`, new dep `json-repair`) · 1308
  checker exempts ephemeral cycle paths with a self-auditing license test
  (`b3ee29e47`) · 1317 fact-sheet auth + ETag cache + last-known fallback
  (`262fd62e4`) · 1314 mechanical gates before the verifier
  (`8e276407d`, `ConductorConfig.gates_cmd`). f10's Design should NOT
  re-plan them — but SHOULD know the new seams: `EPHEMERAL_CYCLE_PATHS`
  (checker), `CachedHttpFetcher` (versions), `gates_cmd` (conductor).
- 1317's token is WIRED (same day): the Saturday unit's ExecStart exports
  `GITHUB_TOKEN` live from `gh auth token` at every start (the box's gh
  login, biotexcom) — verified end-to-end at limit 5000. No owner action
  pending; a gh logout degrades the fact-sheet to anonymous by design.
- Also journaled at f7b's Post-work, estate-side: repair 1236 (the estate
  Unicode scan's UnicodeDecodeError skip can hide a poisoned file behind one
  invalid byte — `tests/test_selfheal_guards.py`, not engine). Repair 1237
  (prod-brain YAML) is CLOSED — owner-authorized hand fix `1d52b7635`.
- The home-lane engine (`home_estate.py` etc.) becomes a DEAD candidate only
  after TWO empty Saturdays (journaled at f7b as repair-row context); f10's
  dead-artifact senses must not race that clock.
- `selfheal: doors=closed` at the time of seeding (2026-08-20) — the breaker
  binds the repair machine, never a cycle stage's own deliverable
  (`.claude/rules/selfheal.md` §SCOPE).

## NOT DONE / residual (mandatory)
- Nothing of f10 has started — this is a seed: links, WHAT, SCOPE and
  READ-FIRST come from the design seed + backlog row; no stage is ticked.
- The seed design's symbol names (`mine_window`, `ingest_checkup`,
  `owner_pinned`, `invocations`) are NOT re-verified by this seeding session —
  claim, verify at Design.

## Self-review (mandatory)
- Seeded by f7b's Post-work (2026-08-20). Fresh-eyes check of the seed itself:
  the design file is thorough but was committed as a SEED (`3ec34cfc7` — the
  commit message's own word) with no Design-stage pressure test, so NEXT is
  Design, not Plan — the cheaper error would have been to trust the doc's
  completeness and skip the stage.

## NEXT
Design — invoke `dev-design` → confirm/extend
`docs/development/plans/2026-08-18-selfheal-f10-estate-lifecycle-design.md`,
then update this hand-off (NEXT: Plan).

## OUT of scope
- Everything f7b closed: the skills move is DONE (27 home skills → 251 parts
  in four groups + commands; `~/.claude/skills` is empty; history in git log).
- `tooling/selfheal/**` engine REPAIRS (doors closed; f10 EXTENDS the engine
  as a cycle deliverable, which the breaker does not bind).
- `.claude/settings.json` — owner's button, always.
- Prod brains (`ai/**`) — `door_brain` closed; repair 1237 waits there.
