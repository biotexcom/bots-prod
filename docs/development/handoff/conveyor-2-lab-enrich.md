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

## Carry-in from ф2 Post-work — the Design MUST fold these in (owner decision 2026-07-13)
Four capture (ф2) residuals from the ф2 Post-work reviewer fan-out (full context in the close
commit `310264cb` body). They are NOT lab-enrich topic, but the owner folded them into ф3 so this
Design accounts for them. All touch only the `brain_dialogs` capture store, never the live lab UI.
Design each into the plan (or explicitly reject with a reason):

1. **Concurrent-operator dialog attribution.** The `open()` orphan is already FIXED (re-check after
   `find_or_create`, `libs/llm/capture/recorder.py`). RESIDUAL: the open-handle registry keys on
   `(surface, dialog_key)` where the lab `dialog_key` is the TOPIC (`send_id` / `-lab_id`), not the
   operator. Two lab operators typing in ONE topic at once → last-writer-wins, so operator A's ✅
   (`leave_claude_surface` → `close_for`) can close operator B's `brain_dialogs` row instead.
   **DECIDED — Variant A (owner 2026-07-13):** key the open-handle registry on
   `(surface, dialog_key, operator_id)` — each operator gets their OWN dialog per topic, so two
   operators never share a slot and A's ✅ can only ever close A's own dialog. Touches:
   `libs/llm/capture/model.py` (`DialogMeta.registry_key` → add the operator id to the tuple),
   `recorder.py` (`open`/`close_for`), AND — CRITICAL, do not miss — every `close_for` /
   `leave_claude_surface(surface, tid, …)` call site must now pass the operator id too, or the close
   key won't match the open key and the dialog leaks open. Reconcile with ф3's lab-side edits
   (shared files). Test: two operators, one topic, interleaved opens → two distinct `brain_dialogs`
   rows, each closed by its OWN operator's terminal action.

2. **Lost capture tail on graceful restart.** `libs/llm/engine/claude_runner.py::drain_pending_streams()`
   awaits every in-flight fire-and-forget stream, but `main.py`'s lifespan shutdown never calls it —
   so a deploy/restart can drop the last enqueued-but-unwritten turns of an in-flight dialog. NOT a
   Redis problem: the store is Postgres (durable); the fix is ORDER at shutdown — `await
   drain_pending_streams()` before `container.close()` in the `main.py` lifespan shutdown. One line,
   low risk; pre-existing + best-effort by design (D7 re-attaches on the next `open()`).

3. **`_close_capture` key source (Low).** `libs/flows/brain_dialog.py::_close_capture` passes
   `deps.dialog_key` to `close_for`, while `open()` registers under `meta.registry_key`. Current call
   sites agree, but it is an unenforced convention — a future adapter mismatch makes `close_for`
   silently no-op, leaking an open dialog. Fix: derive the close key from `capture_meta` (one source)
   or assert equality.

4. **`test_dialog_id_drift` is presence-only.** `tests/libs/llm/capture/test_dialog_id_drift.py`
   greps for `signals.dialog_id` PRESENCE, not per-write-tool count — a future write tool that omits
   the two-way `payload.dialog_id` stamp could ship green. Fix: assert per-tool (or count the stamps).
   Relevant because ф3 may add/adjust lab write tools.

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
- The 4 ф2-capture carry-in items above are folded into THIS Design by owner decision
  (2026-07-13). Item 1 is DECIDED — Variant A (per-operator registry key); items 2–4 are
  implementation only. All still need designing + coding in ф3 (nothing done yet).

## NEXT
Design — invoke `dev-design` → `docs/development/plans/<date>-conveyor-2-lab-enrich-design.md`.

## OUT of scope
- ф4+ scope (core tables/groups/dispatch, verdict, plans-gates, messaging, triage, questions).
- Any redesign of the parent §4.x sections (the 4 capture carry-ins above are bug/hardening fixes,
  NOT a redesign of the capture spec).
- Deployment — separate, owner-authorised step.
