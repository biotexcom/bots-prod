# Hand-off — conveyor-2-fix-6 (brain repair, conveyors 1+2)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-6".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (READ FIRST —
§4.5b is THIS phase; §4.0 standards · §4.6 reconciliation · §4.7 riders R1–R3; §4.8
brain-text protocol. ONE design serves all fix phases — it survives until the LAST closes).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `4890f272` — the shared conveyor-2-fix design; §4.5b (this phase)
  added by owner order 2026-07-26 in the same doc.
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
ALL brain work in ONE phase, after the code-only fix-1..fix-5 (fix-5 CLOSED at Post-work
2026-07-27 — commits `3230fa2b`+`4b4c074f`+`2cd88ff4` on top of Execute's 17 tasks). Apply
the ENTIRE case bank (`docs/development/conveyor-5-brain-case-bank.md`) to every brain it
names: doctor-operator (donor-try dialog REMOVED · «предварительно подходит»+«Досдать»
composition · scout-ask answering over the full package · accumulated cases) · producer
(case-3 transition-gate dialog: refusal/age doors, «объединить или полный переход?» ·
scout-ask flow) · lab-operator (accumulated + engine-contract entries) ·
potential-normalizer (conveyor-1 findings, e.g. the numbered-list threshold
self-contradiction, selfheal 78).

## LOCKED decisions (inherited — never re-litigate)
- Rider R1: brain texts are authored VERBATIM at Plan; the OWNER approves them before
  Execute applies (`ai/**` stays his button — CLAUDE.md doors). This phase exists by his
  2026-07-26 order.
- PROOF DUTIES (owner 2026-07-26, design §4.5b): whole-brain contradiction sweep per
  edited brain (R2 extended per-brain incl. paired files) · EVERY edit proven by a real
  probe RUN, 2–3 runs per case, judged on BEHAVIOUR (tool called / row exists / shape
  correct) — text without a green run = NOT DONE · reuse formulations that DEMONSTRABLY
  worked in live runs (worked-example anchoring beats prose — the F2-15/F2-20 lesson).
- Probe harness precedent: the observer belt `probe_lib.py` (fresh-session tid fix
  MANDATORY). Brains run Opus 5 everywhere (`77a5e772`, owner 2026-07-27).
- Конвейер-5 afterwards is polish-only (frozen-judge polygon); any NEW brain finding goes
  to the case bank, never applied ad hoc.
- fix-5 code truths the brains must be taught to match (all shipped, suite-pinned):
  `record_donor_answer` DELETED (role separation absolute — a donor question never
  reaches the surrogate doctor nor vice versa) · forwards carry ALL cycle submissions
  (`donor_slice` gone) · queen sweep + instant sink path fire after ANY verdict incl.
  rejected · questions are per-PERFORMER (doctor-1 / doctor-2 / lab), one open ask each ·
  the DM write standard: ✏️ retired, typed text open on every writing surface, ◀ eternal.

## SCOPE of next step (Plan)
Per `dev-plan` + design §4.5b: enumerate every brain artifact to edit (doctor-operator ·
producer · lab-operator · potential-normalizer bundles under `ai/`), author the VERBATIM
texts (R1), map each case-bank entry to its brain + its probe case, and write the
run-proof protocol per edit. The ledger-delta sweep (design §4.6 intake rule) opens the
Plan: any F2 entry newer than 2026-07-24 → assign or defer explicitly.

## READ-FIRST
1. Design §4.5b + §4.8 (brain-text protocol) + §4.7 riders — the phase's own contract.
2. `docs/development/conveyor-5-brain-case-bank.md` — the ENTIRE input corpus, incl. the
   five duties fix-5 recorded (question-accordion voice, lab-question ask/answer voices,
   producer transition-gate anchors).
3. `ai/surfaces/` bundles of the four brains — the artifacts to edit (owner's door!).
4. `git log --oneline 16daf81b~1..` — fix-5's commits carry the code truths listed above;
   read the FULL message of any commit whose behaviour you teach.
5. `docs/system/apps/doctor/core.md` + `docs/system/apps/potential/normalizer/` — synced
   specs describing the shipped code the brains must match.

## GOTCHAS
- The dev window is REAL and stated (design §4.5b): the dev stand currently runs fix-5
  code with OLD brain texts — the doctor-1 brain still names the deleted
  `record_donor_answer` tool. That is THIS phase's job; do not patch ad hoc before Plan.
- `ai/**` is propose-only until the owner clicks — Plan lands the verbatim texts for his
  approval; Execute applies only what he approved.
- fix-5 Post-work updated the LLM-facing `ask_doctor` tool DESCRIPTION in code
  (mcp_producer_tools.py — «before OR after lab workup», per-performer belts): brain texts
  referencing the old «only before workup» framing must align.
- Probe runs are rate-limit-shaped work on the shared Max 20x subscription
  (`.claude/rules/claude-budget.md`) — batch probe sessions, watch headroom.
- Session-mechanics traps that cost time in fix-5 (still true): `pytest` is NOT on PATH
  (`.venv/bin/pytest`); never pipe a proving command; `git add` and `git commit` in
  SEPARATE Bash calls; `build_symbols` BEFORE the suite after any public-symbol change;
  `tooling/dry/check.sh` STAGES generated artifacts — check `git status` before committing.

## NOT DONE / residual (mandatory)
- Nothing of this phase has started — this is a seed (Plan is the first undone stage).
- Inherited residue relevant here: `compute_analyses(events, *, now)` dead parameter is
  journaled as selfheal repair 188 (not this phase's scope); the per-performer question
  RENDER consumer step is its own backlog row («per-performer question render»), NOT part
  of fix-6 (code, not brains).

## Self-review (mandatory)
- Seed integrity: Links/WHAT/SCOPE/READ-FIRST/NEXT grounded in design §4.5b + the fix-6
  backlog row + fix-5's closing state; no stage ticked beyond the shared Design commit.
  What a fresh session could miss: the case bank is the INPUT corpus and the R1
  owner-approval gate sits BETWEEN Plan and Execute — both stated above.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-24-conveyor-2-fix-6-plan.md`
(texts verbatim, case→brain→probe map, run-proof protocol; ledger-delta sweep first).

## OUT of scope
Any code change beyond what approved brain texts strictly require · the «досдача»/re-take
MECHANICS (Conveyors 3–4) · Конвейер-5 polygon work · the per-performer question RENDER
row (code, separate) · any deploy or merge to `main`.
