# Hand-off — primary-and-transition

**Backlog row:** `docs/development/backlog.md` → medtrack → "primary-and-transition".
**Design:** `docs/development/plans/2026-08-01-primary-and-transition-design.md` (READ FIRST — the full spec).
**Plan:** — not written yet

## Checklist
- [x] Design · commit `0a368ee5f`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
One cycle has ONE set of PRIMARIES (the cycle's first panel). The manager owns the round —
reschedule, cancel, and the program itself — until the round's FIRST ACCEPTED analysis; from
that moment the program changes only by a doctor's authorization, and any later
transition/combination is a doctor-ordered top-up of the panel DIFF (carry-forward snapshot —
the lab collects only what is missing, in ANY lab). Entry into primaries is refused on standing
decisions (donor age · prior surrogate refusal · donor cross-verdict).

## LOCKED decisions
- Boundary = the round's FIRST ACCEPTED analysis (owner in this session: «от первого
  принятого») — ONE definition for BOTH this phase's program wall and lab-topic-dialog block
  E's reschedule/cancel gates. Never re-litigate «uploaded vs accepted».
- D1: the boundary fact travels as a mirrored `candidate_events` milestone
  (`ANALYSIS_ACCEPTED`, idempotent per send, fired on EVERY accept) + the fold
  `compute_primaries` — never a live lab_link read in a gate path.
- D3: post-boundary, the manager-surface `set_switch_program` refuses regardless of
  `decided_by`; doctor switches ride the shipped `program_switched_by_doctor` only.
- D2: top-up send = carry-forward snapshot via the shipped `merge_snapshot_for_program`
  (design §4.6) — no explicit subset-panel machinery.
- D4: a collected round routes to the doctor named by its ORDER context (`ordered_duty` stamp:
  plan-step doctor / transition's added side), falling back to the program mapping (§4.7).
- Cycle scoping: `compute_primaries` resets on `ADDED_TO_PIPELINE`; standing doctor blocks do
  NOT reset — lifted only by a newer doctor ruling (latest-wins).
- Owner deferred the stuck-round escape («это потом не сейчас») — see OUT of scope.

## SCOPE of next step
Plan the 10 numbered changes of design §3 into a TDD task list. Spine first (changes 1–2:
milestone + fold), then the two arms (3–5 walls/guards · 6–7 top-up/routing), then 8–10
(vocabulary docs · brain rule deltas · guards/spec sync). Files are named per change in the
design §3 table + §4 details.

## READ-FIRST
1. The design (path above) — all of §4; §4.3 and §4.7 carry the two non-obvious mechanics
   (send_to_lab program-lock closes the Review-[10] backdoor; `ordered_duty` overrides the
   program→duty mapping).
2. `apps/potential/mcp_producer_tools.py` — `_program_gate` (459) · `_run_set_switch_program`
   (895, the came-gate at 936-946 this phase REPLACES) · `_run_send_to_lab` (525, the
   program-persist branch at 676 the new lock protects).
3. `apps/potential/adapters/lab_sink.py` — `_write_milestone` (the idempotency shape the new
   `analysis_accepted` copies) + `apps/lab/services/lab_intake_service.py::record` (264-320,
   the post-commit hook point beside `_report_blood`).
4. `apps/lab/models/snapshot.py::merge_snapshot_for_program` +
   `apps/lab/services/send_service.py::rebuild_send_program` (430-473, the lab-side belt that
   moves) and `create_send` (the carry-forward branch home).
5. `apps/potential/services/doctor_dispatch.py` — `_dispatch_one_locked` (routing override
   site) · `_build_supplement` (reused for the top-up package) · `_FORWARD_PENDING_SQL`
   (80-99, stays untouched — primaries-only).
6. `apps/potential/services/track_state/effective_program.py` — the donor predicate pair the
   surrogate twin mirrors; `fresh_cycle.py` — the cycle-cut lifecycle set `compute_primaries`
   borrows.

## GOTCHAS
- The MCP input_schema enums are advisory — every new gate refuses at runtime, never trusts
  the schema (shipped pattern, `mcp_producer_tools.py:541-544`).
- `send_to_lab` AUTO-PERSISTS a differing program after dispatch (Review [10], line 676) —
  without the §4.3 program-lock this is a program-switch backdoor past the wall.
- `_program_gate` is shared by `send_to_lab` / `set_switch_program` / `ask_doctor` — the new
  surrogate-rejected block lands in it and therefore also refuses formal surrogate re-asks
  (deliberate, f9 pre-entry precedent); `reschedule_send` is age-ONLY by design — do NOT
  route it through `_program_gate` (its docstring warns).
- `deliver_to_doctor` has NO program gate — that is the lift path (design G4); never "fix" it.
- The milestone must fire on EVERY accepted file (self-heal, G1) while writing at most ONE row
  per send (`_milestone_exists` key `(contact_id, event_type, payload->>'send_id')`).
- `merge_snapshot_for_program` keeps a filled slot the new panel still asks for — a
  doctor-ordered REDO of a filled item is пересдача (Conveyor-4, `reset_slots` seam) — out of
  scope here.
- `round_kind` "primary"/"secondary" (`libs/doctor_link`) and `is_retake` keep their meanings —
  the PRIMARY vocabulary lands as the new fold/state names + additive payload keys only.
- The switch-vs-first-accept race (G2) is accepted as a seconds-class window — the mitigation
  is the LOUD divergent-rebuild refusal (ERROR page), not a lock across the lab_link seam.
- Legacy manual rounds (`ACTION_SCHEDULED(kind=analysis)`, no lab send) never flip the
  boundary (G9) — expected, close_send-only as today.
- Owner communication: no AskUserQuestion option buttons, plain-RU prose with a concrete
  example, no cycle jargon («семя») — memory `feedback_no_option_buttons_plain_ru` (two
  rejected asks this session before the lesson).

## NOT DONE / residual (mandatory)
- Spec/skill files NOT written — deltas enumerated in design §4.10 only; the harden-skill
  template pass (track-b.md · lab send-lifecycle · brain docs) is Execute's finalize step per
  the knowledge-sync gate.
- Exact brain rule FILE paths under `ai/surfaces/` not pinned (design §4.9 names the
  principles; Plan/Execute names the files — the producer + doctor operator rule dirs).
- `compute_doctor_2nd.py` not read line-by-line this session (duty-split symmetry verified by
  grep only) — Plan should open it when tasking change 7's tests.
- No weighted decision matrix (deliberate — one dominant criterion per fork, design §2).
- Selfheal observations journaled this session: 0 (honest zero — the one process finding went
  to private memory as owner-communication feedback, not an estate defect).

## Self-review (mandatory)
- Fresh-eyes finding 1: the design's §3 table row 3 says "came-gate replaced" while fix-3
  §4.14 wording survives in `set_switch_program`'s docstring and `rebuild_send_program`'s —
  Plan MUST task the decision-reversal sweep (`grep -rn "switch_after_came\|§4.14"`) so no
  stale came-gate text outlives Execute.
- Fresh-eyes finding 2 (time leak): two rejected AskUserQuestion rounds cost an owner
  interruption each — the lesson is memorized; the reusable fix candidate is a line in the
  dev-design skill's Clarify step (owner-facing questions: chat prose, no buttons) — proposed
  in the session report, NOT applied (door discipline: skill edit = its own decision).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-08-01-primary-and-transition-plan.md`.

## OUT of scope
- Reschedule/cancel gates themselves (lab-topic-dialog block E — that phase consumes
  `compute_primaries`, never builds a twin).
- The stuck-round escape (girl abandons mid-panel post-boundary) — owner-deferred to the
  lab-topic-dialog design.
- Пересдача of single items + external consultant (Conveyor-4); card renders of primaries
  state; money flows; identity-layer; any deploy.
