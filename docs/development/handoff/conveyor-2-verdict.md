# Hand-off — conveyor-2-verdict (ф5)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф5 conveyor-2-verdict".
**Design:** NOT written yet — this phase's own design derives from the parent map row (see
below). Parent spec of record: `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md`
— open the sections the map row cites. The parent SURVIVES until ф9's Post-work.
**Plan:** — not written yet.

## Checklist
- [ ] Design · commit `<hash>`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The doctor PRONOUNCES. ф4 delivered the girl's card + files into the doctor's group; ф5 is the
verdict half: the doctor brain (the first LLM surface of the conveyor), the in-topic verdict flow,
the multi-party group dialog mechanics, the hard code invariants that gate a verdict, and the
`doctor_verdict` event that records the decision WITH its motivation + evidence (the "copy of the
doctor" vision). This is where the doctor conduit starts producing decisions, not just delivering.

## SCOPE of next step
**Design** (`dev-design`) — frame ф5, choose the approach, pressure-test it, write the phase design
doc `docs/development/plans/2026-07-<dd>-conveyor-2-verdict-design.md` from the parent map row §4.23-A
ф5 (design line ~2069):
- §4.13 doctor brain — surface passport, MINUS `read_case_file` (that tool is ф7) — + §4.23-G.
- §4.18-A group mechanics + B1/B2 (assembled decisions / repeat-entry ask); §4.7 verdict flow in
  the topic; §4.16-B verdict invariants (hard code layer).
- §4.11 `doctor_verdict` event (+ §4.1-9 attributed prescriptions); §4.3-A/B renders + the bare
  🟢/🔴 line; the verdict pin.
- Task budget ~15–16 (ф5+ ceiling = 16; exceed → back to the owner to re-slice).

## READ-FIRST
1. Parent design §4.23-A (line ~2040+) — the 9-phase map; the ф5 row (~2069) is the authoritative
   scope list. Then §4.13 (line 1099, doctor brain), §4.7 (line 622, verdict flow), §4.18 (line
   1611, group dialog), §4.16 (line 1350, hard code layer).
2. `dev-ai-brain` — ф5 ships the FIRST LLM surface of the conveyor (the doctor brain: CLAUDE.md +
   `.claude/rules/*`). ф4 shipped NONE, so there is no doctor-brain precedent inside this conveyor
   yet — mirror an existing surface (potential-normalizer / lab-operator brains under `ai/surfaces/`).
3. ф4 shipped code the verdict builds ON: `apps/doctor/` (board service, case repo, snapshot,
   registry), `libs/doctor_link` (the seam — extend, do not fork), the `doctor_cases`/
   `doctor_case_events` tables + `CaseRound.verdict_message_id`/`chosen_kind` fields (ф4 left them
   as `# ф5 fills` placeholders in `apps/doctor/models/snapshot.py`).
4. System spec `docs/system/apps/doctor/core.md` — the ф4 technical twin; ф5 extends it.

## LOCKED decisions (carried from ф4 — do not re-litigate)
- **Owner is a WRITER in both doctor groups** (owner 2026-07-14). ф4 shipped the lab-guard bypass
  parity; the owner-message ATTRIBUTION obligation is THIS phase: §4.18-A1 ROLE must resolve the
  owner (telegram_id 8788019226 per memory) as a writer via the `managers` table, same machinery
  as everyone else. `doctor_message` STORAGE is ф7 — ф5 only needs the ROLE resolution.
- `SENT_TO_DOCTOR` fold branches (`compute_doctor_1st`/`compute_doctor_2nd`) already read the
  dispatch; ф5 adds the VERDICT close (the fold's CLOSED_* branches already exist for the legacy
  manual flow — the conveyor verdict reuses `doctor_verdict` per §4.11).
- The doctor topic is multi-writer from day one (§4.23-A note): the brain cannot interrogate
  without the group-dialog mechanics — §4.18-A is IN ф5, not deferred.

## GOTCHAS
- **`EventType(...)` coercion** (`apps/potential/models/candidate_event.py:23`): any new
  `doctor_verdict`-shaped `EventType` member MUST land in the same task as (or before) its first
  writer, or every reader crashes on the unknown string — the ф4 `SENT_TO_DOCTOR` T13-before-T14
  ordering precedent.
- **Uzbek leak**: doctor renders run in the lab operator's `uz` context — every doctor-facing
  render calls `force_ru()` (ф4 precedent). The doctor BRAIN output language is a Design question
  (the brain writes to the doctor group — RU — but the normalizer-language rule may differ; decide
  at Design).
- **Deploy-day zero-change**: fold branches ADDITIVE; a legacy-replay drift-lock must stay
  byte-identical (the ф4 T13 pattern).
- **Doctor-2 supplement slot** ships EMPTY in ф4 (`supplement=None`, C13); ф5 fills the
  «Заключение 1-го врача» supplement.
- **The dispatch idempotency is at-least-once, NOT concurrency-safe** (see owner-proposal below) —
  if ф5 adds any dispatch-adjacent write, do not assume a single delivery.

## NOT DONE / residual (mandatory)
- The ф5 design/plan/execute/post-work are ALL not started — this is a fresh SEED (NEXT=Design).
- ф5 inherits NOT-DEPLOYED status (conveyor-2 waits for the owner's big-bang).
- process-observations: this seed appends 0 lines (the ф4 Post-work session appended 3, listed in
  the ф4 close commit — see git log).

## ⚠️ Owner — proposals (carried from ф4 Post-work — decide before/at ф5)
- **DESIGN-LEVEL — double-dispatch concurrency window** (ф4 Post-work reviewers code-reviewer +
  silent-failure-hunter, both CRITICAL/HIGH): the dispatch idempotency checks (`_already_sent`,
  `round_for_send`) are unlocked pre-side-effect SELECTs; two concurrent triggers for the same
  `(contact_id, send_id)` (sink double-fire during a slow video upload, or sweep-vs-inline) can
  both pass and double-post to the doctor group. This is the LOCKED at-least-once trade-off (§4.5,
  re-post accepted), so ф4 did NOT re-architect it — the docstrings are now honest about the gap.
  If the owner wants it CLOSED, the fix is a `pg_advisory_xact_lock(contact_id)` at the top of
  `dispatch_case`/`dispatch_one`, OR a unique-constraint `DISPATCH_STARTED` row on
  `(contact_id, send_id)` (a new migration) — a design decision + migration, out of Post-work scope.
- **code quality — 5 code-simplifier refactors** (ф4 Post-work, worktree; behaviour-preserving,
  deferred to keep Post-work scoped): registry-lookup dedup onto `DoctorRegistry.config_for_doctor`
  (used by board + sweep), remove the dead `round_no` param from `open_case_surface`, extract a
  `_send_by_kind` helper (photo/video/document dispatch, ~40 dup lines), hoist two local
  `styled_button` imports to module top, replace hand-rolled chunking with `itertools.batched`.
  Re-runnable via `/simplify` on `apps/doctor/`.
- **type-design hardening** (ф4 Post-work type-design-analyzer): a `file_no` uniqueness/monotonic
  `model_validator` on `DoctorCaseSnapshot` (risk: runs on every `model_validate` incl. legacy);
  collapse `CollectedFile.size_bytes`/`gs_uri` → `gcs_ref: tuple[str,int] | None`; `DispatchResult.
  slots` → `NamedTuple`; a `DoctorCaseNotFoundError(LookupError)` for the 4 bare `ValueError`s;
  a drift-lock test `set(DoctorLinkDuty.__args__) <= {m.value for m in DoctorDutyKind}`; a
  `DoctorRegistry` boot-time one-active-primary-per-duty assertion.
- **test hardening** (ф4 Post-work pr-test-analyzer): the `_IN_FLIGHT_WINDOW` boundary at exactly
  2 min is untested (`<` vs `<=` survives); `run_sweep_once` per-item exception isolation is
  untested (removing the try/except keeps tests green). Code is correct — coverage gaps only.
- **doc-debt**: plan-only citation codes (`T8`/`C1`/`Grill-N`) in ф4 code comments become
  unresolvable once the ф4 plan is deleted (this Post-work); a follow-up could inline the reason.

## NEXT
Design — invoke `dev-design` → write `docs/development/plans/2026-07-<dd>-conveyor-2-verdict-design.md`
from the parent §4.23-A ф5 map row, then create/keep this hand-off with `NEXT: Plan`.

## OUT of scope
- ф6+ scope: manager renders / plan hints / gates / rounds 2+ / reject branching (ф6);
  messaging / badges / inbox / `read_case_file` / `doctor_message` storage / deliveries map (ф7);
  triage / girl-less shelf (ф8); program questions (ф9).
- The dispatch mechanism itself (ф4, shipped) — ф5 consumes it, does not rebuild it.
- Deployment — separate, owner-authorised step.
