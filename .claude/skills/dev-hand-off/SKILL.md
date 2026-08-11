---
name: dev-hand-off
description: Format and integrity rules for the per-phase hand-off file docs/development/handoff/<phase>.md. Invoke whenever you write or update a hand-off — at the end of every cycle stage — so the next session inherits a complete briefing plus every subtlety you discovered.
---

# Hand-off — write the phase briefing

**LANGUAGE — the hand-off (and every dev-cycle artifact) is written EXCLUSIVELY in English.** Precise,
unambiguous, tool-friendly. Converse with the owner in his own language; the WRITTEN artifacts are
always English.

## What it is (and why it matters)
- ONE file per phase: `docs/development/handoff/<phase>.md`. `<phase>` = the phase's kebab-case
  slug, SAME stem as its design doc (design `2026-07-03-cost-tracking-design.md`
  → hand-off `cost-tracking.md`).
- It is the COMPLETE briefing for the NEXT session: reading ONLY this file + the docs it links,
  that session does the next step without guessing.
- It must carry not just the skeleton but EVERY subtlety you discovered this session — gotchas,
  dead ends, decisions, "watch out for X". If you noticed it and did not write it, it is LOST at
  `/clear`. Add such notes the moment you learn them; never trust memory across `/clear`.
- A thin or vague hand-off is a DEFECT — it makes the next session hallucinate.

## The file — copy this template, fill EVERY field, delete the hints
```markdown
# Hand-off — <phase name>

**Backlog row:** `docs/development/backlog.md` → <section> → "<phase>".
**Design:** `docs/development/plans/<...>-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/<...>.md`  (or: — not written yet)

## Checklist
- [ ] Design · commit `<hash>`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
<one short paragraph: the goal>

## LOCKED decisions
- <decision already settled — never re-litigate> — <why>

## SCOPE of next step
<the concrete files / changes for the NEXT stage only>

## READ-FIRST
1. <exact doc / spec / source the next session must open, + why> (phase-specific, not generic)

## GOTCHAS
- <every trap, edge case, dead end, subtlety you hit or foresee>

## NOT DONE / residual (mandatory)
- <everything this stage did NOT do, skipped, left flaky, or could not verify — with why>
  (truly nothing → write exactly: "none — honestly")

## Self-review (mandatory)
- <≥1 finding from the fresh-eyes pass, or exactly: "clean pass — <what was checked>">

## NEXT
<stage> — invoke `dev-<stage>` → <deliverable path>.

## OUT of scope
<what the next session must NOT touch>
```

## Updating at the end of a stage
Open the EXISTING file (do not recreate it):
- Tick the finished stage with its work-commit hash (see the hash rule below).
- Re-aim SCOPE / READ-FIRST / GOTCHAS / NEXT at the UPCOMING stage.
- Keep prior LOCKED decisions; append any new ones.
- Fold in everything you learned this session (especially GOTCHAS).
- Refresh `## NOT DONE / residual` — this section is hook-enforced; it never disappears.
- State how many observations this session journaled to the selfheal DB
  (`tooling/selfheal/journal.py`; usage: `docs/system/tooling/selfheal.md` §Journaling). An honest zero is
  allowed but must be STATED in the hand-off, never silent.
- Sync the backlog row's Status to the new `NEXT:`.

## Integrity rules (MANDATORY)
- Write ONLY what you have context for. Tick a stage ONLY if YOU completed it. Never invent
  progress or decisions.
- Evidence or it didn't happen: every "done / clean / green / verified" claim names its proof —
  the command + result (`pytest …` → `5559 passed`), a file:line, or a commit sha. Unprovable →
  it goes under NOT DONE as "not verified", never as a tick.
- **SETTLED != VERIFIED** — the three CARRIED CLAIMS rules below govern every LOCKED entry and
  every line this stage copies forward from the stage before it.
- `## Self-review` is MANDATORY in every hand-off (hook-enforced on commit, same gate as NOT
  DONE). Right before the hand-off commit, re-read this stage's own work with fresh eyes and
  answer four questions: what did I MISS · what did I do TWICE · what could be SIMPLER · where
  did TIME leak. Record ≥1 concrete finding (each actionable: a file, a step, a habit), or —
  only when the pass genuinely found nothing — the exact line `clean pass — <what was checked>`.
  A finding here is a repair candidate, not an apology: it is the stage's own contribution to
  the estate's defect list. Never grade your own repair — the section reports, it does not
  certify.
- `## NOT DONE / residual` is MANDATORY in every hand-off (hook-enforced on commit). Honest
  emptiness is "none — honestly"; deleting the section is a gate violation.
- Commit hash = the stage's WORK commit. Commit the work FIRST, read its short hash, write it
  into the checklist, THEN commit the hand-off — never tick a hash you have not created yet.
- Keep the hand-off and its backlog row in SYNC — update BOTH together; the row's Status = the
  new `NEXT:` — AND purge/correct any decision text this stage REVERSED: a refuted step must not
  survive in the row description, the seed, or the hand-off body (a dead «raise max_turns»
  outlived its refutation `9cf06ffa` and was caught only at Plan).
- These edits + their commits are PRE-AUTHORIZED — do them automatically, never ask.
- SEED exception (at Post-work, creating the NEXT phase's hand-off): fill Links / WHAT / SCOPE /
  READ-FIRST / NEXT from that phase's DESIGN + backlog row, and tick NO stage. This is grounded
  from existing docs — not invented progress. The seed's CONTENT is English like every dev-cycle
  artifact — INCLUDING the backlog row this session writes for the new phase (proven: the fix-4
  seed's Russian lived in the backlog row + design append `12a586a7`, and the next session paid a
  wholesale translation pass). Verbatim quotes — UI strings, owner wordings — stay in their
  original language inside «…»; never translate a string somebody will grep for.
- SEED + deferred verbatim texts: a descriptive enumeration embedded in a verbatim text quoted
  for a later phase — a count, a file list, a status table — is tagged «sync at apply time»: the
  later phase re-derives it from the tree before pasting, never trusts the seed's copy verbatim.
  Reason: a multi-phase design's prose rots silently between its phases while still reading as
  settled (proven: dry-1's §4.8.5 check.sh sub-step enumeration predated Post-work `f441a2af`'s
  jscpd self-test + SIZE ratchet addition — handled only via plan C2's applied-sync step).

### CARRIED CLAIMS — a line copied forward is a claim, not a fact (MANDATORY)
A carried line reads as current because it sits in a current file. That is exactly why it is
re-earned AT THE MOMENT it is carried, by these three rules:
1. **SETTLED != VERIFIED.** LOCKED protects a DECISION, never an unproven FACT — an entry
   asserting an external-API limit, a keying identity, a symbol/attribute name, or a version
   carries its source (doc URL / file:line / command+output). UNCITED, it is tagged
   "claim — verify at Design" and stays OUT of LOCKED, however many stages already repeated it.
   Live: «bots cannot delete messages older than 48 hours» sat in a LOCKED block with no cited
   source, rode TWO hand-offs as a settled constraint and shaped a leftover-sweep edge — the Bot
   API cap binds a USER's messages; a bot deletes its OWN group messages at any age
   (retro 2026-07-18 §2).
2. **Re-verify WHEN you carry it — and a TEST claim is re-verified exactly like a code claim.**
   For every CARRIED-OVER item (a residual / NOT DONE line, a GOTCHA, a test-debt note):
   re-verify it at the moment it is carried forward, or re-write it as a dated claim — never copy
   it forward unchanged as if still current. TEST claims are the ones habitually skipped, and they
   are re-verified exactly like the code claims beside them: an «X is untested» line is re-checked
   by NAMING the test file and the test name you searched for (`grep -rn "X" tests/` →
   `<file>::<test_name>`), and is DELETED the moment a covering test is found. Live:
   «_IN_FLIGHT_WINDOW boundary untested» was copied forward though two tests had covered both
   sides since the previous phase — while the CODE list one bullet above it had been re-checked
   properly (retro 2026-07-18 §2).
3. **A numeric gotcha is written as the CHECK that yields it, never as the number.** Migration
   number, port, id, count — the number ages the moment the namespace grows, the check does not.
   Write «free migration number: `ls db/migrations/call_bot/`», never «021 is taken». Live:
   «021 is taken» was already two migrations stale when the next session read it, and that Plan
   session had to `ls` the directory itself to get the real number (retro 2026-07-18 §2).

## Final self-check — run RIGHT BEFORE the hand-off commit (the skip-ledger)
Walk this list; every item is either satisfied or gets an explicit line under `## NOT DONE /
residual` with the reason — an unexplained miss is a defect, a silent one is caught by the hook:
1. Stage ticked with its real WORK-commit hash (hash rule above).
2. SCOPE / READ-FIRST / GOTCHAS / NEXT re-aimed at the upcoming stage.
3. `## NOT DONE / residual` AND `## Self-review` refreshed (hook-enforced: the commit is
   BLOCKED without either — an empty Self-review heading counts as missing).
4. Every "done/clean/green/verified" claim in the file carries its evidence.
5. journaled-observation count stated (honest zero allowed, stated).
6. Backlog row Status = the new NEXT; no reversed/refuted decision text survives in the row or seed.
7. CARRIED CLAIMS (above) walked: every LOCKED entry and every carried-over item is sourced or
   tagged "claim — verify at Design"; every carried test-debt line names the test file + the
   test name searched; every numeric gotcha is written as the check that yields it.
The hook (`dev-ledger-gate.sh`) deterministically enforces item 3 only; items 1–2 and 4–7 are
this checklist's discipline — that is the honest ceiling.

## Not here (other skills own the TIMING)
WHEN to create (end of Design) → `dev-design`. WHEN to delete + seed the next phase (Post-work)
→ `dev-post-work`. This skill owns the FORMAT (including how a seeded hand-off looks) + integrity.
