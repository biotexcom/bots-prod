# Hand-off — conveyor-2-lab-enrich (ф3)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф3 conveyor-2-lab-enrich".
**Design:** the MULTI-PHASE parent `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md`
is the spec of record — read its §4.23-A map row ф3, plus the sliced sections §4.6-6/7/8 and
§4.11 (`blood_type_verified`). ф3 has NO own phase-design yet: writing it is this phase's Design
stage (refine the parent slice into a phase spec, as ф2 did with §4.20).
**Plan:** — not written yet.

## Checklist
- [ ] Design · commit `<hash>`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Lab-side enrichment of the doctor conduit: the УЗИ (ultrasound) Slot fields + panel fixes
(анкета/questionnaire slot, fluoro removal, AFC — antral follicle count), the blood hook, and the
`⚠️ УЗИ` card line. Slices §4.6-6/7/8 + §4.11 `blood_type_verified` of the parent design. ф3 is
INDEPENDENT of ф2 (both depend only on ф1, which is DONE); the owner may still re-slice.

## LOCKED decisions
- The parent design `2026-07-09-conveyor-2-doctor-design.md` is the single spec of record for all
  nine phases and SURVIVES until ф9's Post-work — never delete it here.
- ф3's scope = the parent's §4.23-A map row ф3 (+ §4.6-6/7/8, §4.11). Do not pull in ф4+ scope.
- Each Plan ≤16 tasks (exceed → owner re-slices) — a hard conveyor-2 constraint.

## SCOPE of next step
**Design** (`dev-design`) — frame ф3, choose the approach, pressure-test it, and write the
phase-specific design doc `docs/development/plans/<date>-conveyor-2-lab-enrich-design.md` that
refines the parent §4.23-A ф3 slice into an implementable spec. Create/refresh this hand-off at
Design completion (tick Design with its commit).

## READ-FIRST
1. Parent design `2026-07-09-conveyor-2-doctor-design.md` — §4.23-A (the nine-phase map, row ф3),
   §4.6-6/7/8 (УЗИ slot fields + panel fixes), §4.11 (`blood_type_verified`, blood hook).
2. The ф1 lab intake / slotting code the enrichment builds on: `apps/lab/services/slotting.py`
   (`SlottingInput`, `apply_slotting`, `is_complete`), `apps/lab/services/lab_intake_service.py`,
   `apps/lab/models/snapshot.py`, `apps/lab/features/board/` (card render + УЗИ line).
3. The dry catalog (`.claude/skills/dry/SKILL.md`) BEFORE designing new slot/render helpers —
   the lab already has slotting + board-render machinery to reuse.

## GOTCHAS
- ф1 fixture traps that recur in lab tests: `period_started` is a ReasonCode (NOT an EventType);
  `contact_passports.doc_type` is a closed Literal; HISTORY renders only the CURRENT cycle.
- Timezone: any manager-facing date/day arithmetic uses `business_today()` / `now_tashkent()`
  from `libs/core/timezone.py` — never a naive clock (see `.claude/rules/timezone.md`).
- Migrations land in `db/migrations/{call_bot,potential,lab,conduit}/` namespaced dirs; never
  edit an applied migration — ship a new `NNN_*.sql`.

## NOT DONE / residual (mandatory)
- Everything — this is a SEED created at ф2's Post-work. No ф3 stage has run: Design has not
  started, no phase-design doc exists yet, no plan, no code.
- ф2 capture is NOT DEPLOYED (the whole conveyor-2 waits for the owner's big-bang; cherry-pick to
  prod is blocked by the apps-move, per the Обзвон-1 deploy-blocker note). ф3 inherits this.
- Open owner-decision items carried from ф2's Post-work (see «### conveyor-2» owner proposals in
  git log / the parent design §4.23-H) are the owner's call, not ф3 work.

## NEXT
Design — invoke `dev-design` → `docs/development/plans/<date>-conveyor-2-lab-enrich-design.md`.

## OUT of scope
- ф4+ scope (core tables/groups/dispatch, verdict, plans-gates, messaging, triage, questions).
- ф2 capture behaviour (done) and any redesign of the parent §4.x sections.
- Deployment — separate, owner-authorised step.
