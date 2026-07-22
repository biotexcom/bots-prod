# Hand-off — selfheal-ф5 (CLAUDE.md rewrite)

**Backlog row:** `docs/development/backlog.md` → «### selfheal» → "selfheal-ф5 — CLAUDE.md rewrite".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (READ FIRST — §D
CLAUDE.md, §I file deaths, D4 blocks, D13 "where to find things" map, D28 compact-instructions;
ONE design serves all nine phases, no further designs; it lives until ф9's Post-work).
**Plan:** — not written yet

## Checklist
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The full CLAUDE.md rewrite (design §D): the D4 principle blocks · the D13 "where to find
things" map · a D28 "# Compact instructions" section (steers what the context compressor
preserves: current stage/task, open owner questions, file paths, exact error texts, incl. the
`docs/compact-snapshots/` exception) · everything else moves to rules/skills or dies (pure
verbatim moves = open door via `/prove-pure-move`). CLAUDE.md drops its agent-model-tier copy
(the rule `.claude/rules/agent-models.md` is already the edited one, design §C). After ф5
finishes, the TRIAL starts: the first 2 Saturday runs commit to a dedicated branch, the owner
reviews the diff, «ok» → normal mode. ф6–ф9 then run autonomously through the machine.

## LOCKED decisions (ф1–ф4 ones stand — never re-litigate)
- ONE design for all nine phases; no further designs (D30 map, owner-locked 2026-07-21).
- Limits are FROZEN (D22); only the owner moves them. Doors are CLOSED; reopening is the
  owner's alone (D27.2). The ф4 works caps (retro $8 / mock-sync $3 / checkup $2) and the
  other ф4 engineering defaults stand unless the owner says a number.
- Machine time is UTC end-to-end (D25); only the systemd trigger is 03:00 Europe/Kyiv.
- Report = DB rows only, NO Telegram (owner word, ф4).
- The $10/run budget meters the REPAIR LOOP only; works spend is split accounting on top
  (owner «оставить 10», 2026-07-22 — CLOSED, do not re-ask).
- File accumulators are DEAD (ф4 T10): observations go through
  `uv run python -m tooling.selfheal.journal`; report = DB rows.

## SCOPE of next step (Plan)
A zero-context TDD plan for the CLAUDE.md rewrite: which block moves where (rules/ skill/
dies), the D13 map content, the D28 section text, the zero-broken-links guard over every
citation of moved text, and the guard tests. Read the current CLAUDE.md end to end and map
every block to a destination BEFORE writing tasks.

## READ-FIRST
1. Design §D (the ф5 contract) + §I (remaining repoints) + D4/D13/D28 — the why of every block.
2. The CURRENT root `CLAUDE.md` end to end — the material being rewritten.
3. `.claude/rules/selfheal.md` «Doors» — root CLAUDE.md's door is CLOSED (owner ask per edit);
   the ф5 rewrite runs as an owner-authorized restructure, and the door itself is revisited AT
   ф5 — settle the mechanics with the owner at Plan.
4. `.claude/rules/agent-models.md` — already canonical; CLAUDE.md's copy just drops (§C).

## GOTCHAS (carry-overs)
- CLAUDE.md is owner-governed with NO mechanical guard (`rules-gate.sh` matches only
  `.claude/rules/*.md`) — every ф5 edit needs the owner's explicit sign-off; plan the
  restructure as one reviewed diff, not incremental silent edits.
- Pure verbatim moves are an OPEN door only via `/prove-pure-move` (own commit, verbatim proof);
  any reworded move is a closed-door edit — separate the two lists at Plan.
- The zero-broken-links guard pattern from ф4 T10 (`tests/test_selfheal_guards.py`) is the
  precedent for citation repoints — extend it, do not invent a second mechanism.
- Agent-tool worktrees IGNORE the `worktree.baseRef` pin — a dispatched worktree agent may sit
  on month-old `main`; give it the expected HEAD sha and make it verify (bit ф4's Post-work
  live: both mutating reviewers spawned on `6478d6c4` and had to be re-pointed).
- `tests/libs/docs/test_docs_system_structure.py` pins `docs/system/tooling/selfheal.md`
  structure (incl. the "For the owner" section) — if the rewrite moves owner-facing text, keep
  that spec in sync.

## NOT DONE / residual (mandatory)
- The repair loop has still never run against a real `claude` — doors stay closed until the
  owner + the trial (after ф5). No paid session has exercised the fixer/verifier chain.
- The TRIAL (2 Saturdays on a dedicated branch, owner diff review) happens AFTER ф5 — it is
  the gate to ф6–ф9 autonomy, not part of ф5 itself.
- Rot checker live yield is unjudgeable until ф6 passportization (144 artifacts in newborn
  grace / without passports at ф4's live pass) — do not read zero findings as "clean estate".
- Open repairs waiting on the owner (unchanged): `retro18-p9-brain-cyrillic-guard`, repair 59
  (others/ sweep). Post-work journaled repairs 130 (works seam untyped — typed per-leg parse
  deferred) and 131 (package rollback not sha-pinned; comment made honest, real pin needs its
  own change).
- Hook fire-log accounting (D7) still has no substrate — owner button (proposal row exists).
- Deferred test coverage (ф4 Post-work, reasoned): exception-path subprocess/filesystem tests
  for `retro.revert_landed` + `archive.py` OSError branches, and the absolute-path artifact
  branch in `checker.scan_artifact` — all mirror already-tested sibling patterns, low yield.

## Self-review (mandatory)
- MISS (caught in-phase): both mutating reviewer worktrees spawned on stale `main`
  (`6478d6c4`) despite the baseRef pin — recovered by hand-building worktrees at the right sha
  and re-pointing the agents; recorded above as a standing gotcha.
- The seed itself: grounded in design §C/§D/§I + the backlog map + ф4's residuals; no stage
  ticked, nothing invented.
- Observations journaled this session: 2 (repairs 130, 131).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-22-selfheal-f5-plan.md` (or dated
at writing). ф5 is unblocked: ф4 closed at Post-work.

## OUT of scope
The TRIAL itself (owner-gated, after ф5) · ф6–ф9 (autonomous) · reopening doors (owner-only) ·
editing `.claude/hooks/**`/`settings.json` (owner button) · prod brains · Telegram delivery ·
frozen owner limit values · any non-CLAUDE.md estate restructuring (ф7/ф8 own those).
