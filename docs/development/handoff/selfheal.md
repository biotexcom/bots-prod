# Hand-off — selfheal-ф5 (CLAUDE.md rewrite)

**Backlog row:** `docs/development/backlog.md` → «### selfheal» → "selfheal-ф5 — CLAUDE.md rewrite".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (READ FIRST — §D
CLAUDE.md, §I file deaths, D4 blocks, D13 "where to find things" map, D28 compact-instructions;
ONE design serves all nine phases, no further designs; it lives until ф9's Post-work).
**Plan:** `docs/development/plans/2026-07-23-selfheal-f5-plan.md` (the Execute contract — map,
6 TDD tasks, full draft texts, owner-checkpoint protocol).

## Checklist
- [x] Plan · commit `404d1248`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The full CLAUDE.md rewrite (design §D): the D4 principle blocks · the D13 "where to find
things" map · a D28 "# Compact instructions" section · everything else moves to rules or dies
(pure verbatim moves = open door via `/prove-pure-move`). CLAUDE.md drops its agent-model-tier
copy (§C). The root-CLAUDE.md door OPENS via the rules-gate at the end of the phase (owner
2026-07-23). After ф5 finishes, the TRIAL starts: the first 2 Saturday runs commit to a
dedicated branch, the owner reviews the diff, «ok» → normal mode. ф6–ф9 then run autonomously.

## LOCKED decisions (ф1–ф4 ones stand — never re-litigate)
- ONE design for all nine phases; no further designs (D30 map, owner-locked 2026-07-21).
- Limits FROZEN (D22); doors reopening is the owner's alone (D27.2); ф4 works caps stand.
- Machine time UTC (D25); only the systemd trigger is 03:00 Europe/Kyiv.
- Report = DB rows only, NO Telegram (owner word, ф4).
- The $10/run budget meters the REPAIR LOOP only (owner «оставить 10», 2026-07-22 — CLOSED).
- File accumulators are DEAD (ф4 T10); observations via `uv run python -m tooling.selfheal.journal`.
- NEW (owner, this Plan session 2026-07-23): **1а** — the CLAUDE.md door opens via the rules-gate
  (D18), one owner click on the hook diff at Execute T3; **2а** — pure verbatim moves commit
  autonomously with `/prove-pure-move` proof, the REWRITTEN CLAUDE.md is shown in chat at T4 and
  commits only on the owner's «ok»; **3** — governance home = the doors table in `selfheal.md`,
  CLAUDE.md keeps ONE line; the old «owner-governed» block + its 3 exceptions die as superseded.
- Budget line reflects the 2026-07-22 correction (shared Max 20x, rate-limit is the resource) —
  the design D4 "$200/mo" wording is superseded; full block moves verbatim to
  `.claude/rules/claude-budget.md` (plan clarify 4).

## SCOPE of next step (Execute)
Run the plan's 6 tasks IN ORDER (T1→T6): T1 budget pure move + first guard anchor · T2
engineering/process/markdown pure moves + 4 repoints · T3 hook batch (rules-gate covers root
CLAUDE.md + tag-hook repoint) — **owner «да» checkpoint** · T4 the rewrite itself — **owner «ok»
checkpoint on the full new text in chat** · T5 doors-row flip + spec check · T6 harden
`claude-md.md` guardrails sync. Every task = own commit; moves proven by `/prove-pure-move
<pre-task-sha> md`.

## READ-FIRST
1. The plan `2026-07-23-selfheal-f5-plan.md` end to end — it embeds the full draft texts (new
   CLAUDE.md, three new rule files, guardrails block) and the exact repoint lines; no guessing.
2. Design §D4/§D13/§D28/§D18 — the why of every block.
3. `tests/test_selfheal_guards.py` — the guard file every task extends (`_DEAD_CLAUDE_ANCHORS`
   grows monotonically; the shape test lands at T4).
4. `.claude/hooks/rules-gate.sh` + `tooling/selfheal/batteries/battery-c.sh` — T3's targets.

## GOTCHAS (carry-overs + new from Plan)
- CLAUDE.md sign-off: T4 commits NOTHING before the owner's «ok» on the full text pasted in chat;
  T3 installs NOTHING into `.claude/hooks/` before the owner's «да» on the diffs + battery table.
- rules-gate law: every commit staging a rule file with uppercase promises must ALSO stage the
  guard-test file — the plan arranges this per task; do not "optimize" the staging apart.
- The `"During development"` dead-anchor enters `_DEAD_CLAUDE_ANCHORS` ONLY at T4 — earlier it
  false-hits CLAUDE.md's own still-alive heading (plan clarify 8).
- T3 rollback must regenerate `.claude/approved-config.sha256` from the reverted tree — the sha
  test goes red otherwise.
- D28 provenance: "# Compact instructions" is NOT an official mechanism (docs verified
  2026-07-23; repair 132) — ship it as guidance; do not restate the "official" claim anywhere.
- `/prove-pure-move` md mode keeps EVERY non-blank line; intended `<`/`>` pairs (repoints,
  heading-rank changes) must be enumerated in the commit message and eyeballed (its rule (i)).
- Agent-tool worktrees IGNORE the `worktree.baseRef` pin — give any dispatched agent the expected
  HEAD sha and make it verify (bit ф4's Post-work live).
- `tests/libs/docs/test_docs_system_structure.py` pins `docs/system/tooling/selfheal.md`
  structure — T5's spec check expects NO edit; if one becomes needed, keep that lock in sync.

## NOT DONE / residual (mandatory)
- The plan is written, NOT executed — no estate file has moved yet; CLAUDE.md is still the
  85-line original (`404d1248` touches only `docs/` + probe kpi).
- The repair loop has still never run against a real `claude` — doors-in-DB stay closed until the
  owner + the trial (after ф5).
- The TRIAL (2 Saturdays on a dedicated branch) happens AFTER ф5 — not part of ф5 itself.
- Rot checker live yield unjudgeable until ф6 passportization (144 artifacts in newborn grace).
- Open repairs waiting on the owner (unchanged): `retro18-p9-brain-cyrillic-guard`, repair 59
  (others/ sweep); post-work journaled 130, 131. NEW this session: 132 (D28 provenance — design
  doc is ephemeral, the CORRECTED wording lives in the plan/hand-off), 133 (doors table lacks a
  Commands row vs D19 — owner wording needed).
- Hook fire-log accounting (D7) still has no substrate — owner button (proposal row exists).
- Deferred ф4 test coverage (reasoned, unchanged): exception-path tests for `retro.revert_landed`
  + `archive.py` OSError branches + `checker.scan_artifact` absolute-path branch.
- `process.md` «Hard boundaries» still calls `.claude/rules/*` READ-ONLY while the rules door is
  open since ф2 — surfaced in the plan's improvement notes, NOT fixed (out of ф5 scope).

## Self-review (mandatory)
- MISS (caught in-session): my first governance proposal kept the full «owner-governed» block in
  CLAUDE.md — the owner + design D15 corrected it to «one line + the doors table»; recorded as
  clarify 3 so Execute does not resurrect the block.
- Process finding: the owner rejected the structured multiple-choice question tool — plain
  Russian questions in chat worked; future Plan sessions should ask that way from the start
  (time leaked on one rejected tool call + two re-explanations).
- Fresh-eyes pass over the finished plan ran as §6 (16 gates); cross-ref grep + placeholder grep
  clean; RED probes for both new guards executed live, not assumed.
- Observations journaled this session: 2 (repairs 132, 133).

## NEXT
Execute — invoke `dev-execute` → work `docs/development/plans/2026-07-23-selfheal-f5-plan.md`
tasks T1→T6 (two owner checkpoints inside: T3 «да», T4 «ok»).

## OUT of scope
The TRIAL itself (owner-gated, after ф5) · ф6–ф9 (autonomous) · reopening the DB `state.doors`
switch (owner-only) · editing `.claude/hooks/**`/`settings.json` outside the T3 owner-clicked
batch · prod brains · Telegram delivery · frozen owner limit values · the Commands doors-table
row (repair 133, owner) · any non-CLAUDE.md estate restructuring (ф7/ф8 own those).
