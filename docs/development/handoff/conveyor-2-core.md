# Hand-off — conveyor-2-core (ф4)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф4 conveyor-2-core".
**Design:** the MULTI-PHASE parent `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md`
is the spec of record — read its §4.23-A map row ф4 (line ~2059), plus the sliced sections it
names (below). ф4 has NO own phase-design yet: writing it is this phase's Design stage (refine the
parent slice into a phase spec, as ф2/ф3 did). The parent design SURVIVES until ф9's Post-work —
never delete it.

## Checklist
- [ ] Design · commit `<hash>`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The CORE of the doctor conduit: when a girl's lab work reads «собрано», she REACHES the right
doctor, fully delivered. This is the big structural phase — all the doctor-side tables, the
dispatch trigger on completion, the group/guard mechanics, the full delivery of her case to the
doctor, and the manager-facing blue 🥼 line. Slices §4.10 · §4.5 · §4.16-C · §4.6-1..5/9/10 · §4.1-1..5
· §4.2 · §4.4-4 · §4.8-1 · §4.11 `sent_to_doctor` of the parent design.

## LOCKED decisions
- The parent design `2026-07-09-conveyor-2-doctor-design.md` is the single spec of record for all
  nine phases and SURVIVES until ф9's Post-work — never delete it here.
- ф4's scope = the parent's §4.23-A map row ф4 (+ the sliced §4.x sections it names). Do NOT pull
  in ф5+ scope (verdict, plans-gates, messaging, triage, questions).
- Each Plan ≤16 tasks (exceed → owner re-slices) — a hard conveyor-2 constraint. ф4's budget is
  ~15–16, the TIGHTEST so far — Design must watch the task count and flag early if it won't fit
  (the owner may re-slice ф4 into ф4a/ф4b).
- **§5 Grill items 3–5 are HARD Plan constraints for ф4–ф7** (per the backlog «### conveyor-2»
  header): ordinal file numbers · Redis debounce buffer · deliveries-map single seam. Design must
  account for these three.
- ф4 depends on ф2 (`conveyor-2-capture`) AND ф3 (`conveyor-2-lab-enrich`) — BOTH CLOSED
  (ф2 `d0c71083`..`9dbe87f7`; ф3 `89a7247f`..`5542e6e2`). No blocking deps remain.

## SCOPE of next step
**Design** (`dev-design`) — frame the ф4 problem, choose the approach, pressure-test it, write the
phase design doc `docs/development/plans/<date>-conveyor-2-core-design.md` refining the parent
§4.23-A row ф4 slice. Then create/refresh THIS hand-off with NEXT: Plan.

## READ-FIRST
1. Parent design `2026-07-09-conveyor-2-doctor-design.md` — §4.23-A (the nine-phase map, row ф4,
   line ~2059) AND every sliced section it names: §4.10 (ALL doctor-side tables) · §4.5 · §4.16-C
   · §4.6-1..5/9/10 (incl. the 👑 replace) · §4.1-1..5 (+§4.15-5 close seatbelt) · §4.2 · §4.4-4 ·
   §4.8-1 + the passport pin · §4.11 `sent_to_doctor` + the readers checklist · the blue 🥼 line.
2. The ф3 lab-enrich code the dispatch consumes: `apps/lab/services/lab_intake_service.py`
   (`mark_collected` / the collected sink), `libs/lab_link/__init__.py` (the `CandidateLabSink`
   reverse port + `LabDispatcher` forward port — ф4 is where the doctor-side dispatch plugs in),
   `apps/potential/adapters/lab_sink.py` (how milestones fold back today).
3. The ф2 capture seam (`libs/llm/capture/`, `libs/flows/brain_dialog.py`) — the doctor brain in
   ф5 will record via it; ф4 sets up the tables/dispatch it hangs off.
4. The dry catalog (`.claude/skills/dry/SKILL.md`) BEFORE designing new tables / services /
   renderers — the pipeline already has event-store, session, render, and Dishka-provider
   machinery to reuse.

## GOTCHAS
- **Budget pressure is real** — ф4 is the widest slice (~15–16 tasks) against a HARD ≤16 ceiling.
  If Design sees it won't fit, flag the owner for a re-slice BEFORE Plan, don't cram.
- **NO migration was needed in ф3** — but ф4 adds "all tables" (§4.10), so ф4 almost certainly
  DOES add migrations. That flips several ф3 assumptions: the `test_migrate_fresh_db.py` applied
  count WILL change (ф3 kept it at 37), and `/db-audit` becomes a triggered Post-work gate.
- **Boundary discipline** — the potential↔lab seam is via `libs/lab_link/` Protocols ONLY
  (`potential` must not import `apps/lab/**`; labels/data ride the sink payload as primitives).
  ф4's doctor-side dispatch must respect the same seam pattern (a `libs/` port, not a cross-app
  import).
- **Timezone** — any manager-facing date/day arithmetic uses `business_today()` / `now_tashkent()`
  from `libs/core/timezone.py` — never a naive clock (see `.claude/rules/timezone.md`).
- **The blue 🥼 line** is manager-facing UI — every string via `_t(ru, uz)` + a UZ-branch test
  (bilingual UI rule).

## NOT DONE / residual (mandatory)
- This is a SEED created at ф3's Post-work — NO ф4 stage has run yet. Design is the first step.
- ф4's own phase design does not exist yet — writing it IS the Design stage.
- **Carry-forward from ф3 Post-work (owner-proposals, surfaced to the owner, NOT ф3-blocking)** —
  four hardening items the ф3 reviewers raised that touch code ф4 will also touch, so ф4's Design
  should decide whether to fold them in:
  1. Malformed УЗИ finding entry → `logger.warning` (never reaches the error topic); a finding-
     shaped bug on OUR producer side is silently dropped. Pre-existing C22 tolerant-parse pattern,
     extended to the finding kind. `apps/potential/services/track_state/compute_analyses.py`.
  2. Rejected `blood_type` from the LLM tool dropped with ZERO log (mirrors the advisory-field
     convention). A systematic prompt regression would fire no signal. `apps/lab/mcp_tools.py`.
  3. `blood_type` crosses the sink chain as bare `str` (validated once at the tool boundary);
     typing it `BloodType` end-to-end (`libs/lab_link` Protocol + adapter + service) would make a
     future writer structurally unable to persist garbage. `BloodType` already lives in
     `libs/models/enums.py`.
  4. `finding_entries` / `Slot.has_finding` is not tied to `PanelItem.kind == "ultrasound"` —
     a hallucinated `has_finding` on a non-УЗИ slot would render as a ⚠️ УЗИ line. Docstrings were
     corrected in ф3 (`5542e6e2`); the code cross-check is a defense-in-depth decision left open.
- **ф3 is NOT DEPLOYED** (whole conveyor-2 waits for the owner's big-bang; cherry-pick to prod is
  blocked by the apps-move, per the Обзвон-1 deploy-blocker note). ф4 inherits this.

## NEXT
Design — invoke `dev-design` → write `docs/development/plans/<date>-conveyor-2-core-design.md`
refining the parent §4.23-A row ф4 slice, then refresh this hand-off with NEXT: Plan.

## OUT of scope
- ф5+ scope (verdict/doctor-brain, plans-gates, messaging, triage-buttons, questions).
- Any redesign of the parent §4.x sections — ф4 IMPLEMENTS its slice, it does not re-design the spec.
- Deployment — separate, owner-authorised step.
