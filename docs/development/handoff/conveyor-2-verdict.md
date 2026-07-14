# Hand-off — conveyor-2-verdict (ф5)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф5 conveyor-2-verdict".
**Design:** `docs/development/plans/2026-07-14-conveyor-2-verdict-design.md` (READ FIRST — the
full ф5 spec; it DERIVES from the parent and cites the exact parent slices).
Parent spec of record: `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md`
(survives until ф9's Post-work; map §4.23-A amended 2026-07-14 — ф5а inserted).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `85b9c978`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The doctor PRONOUNCES. ф4 delivered the girl into the doctor's group; ф5 makes the topic talk:
the doctor brain (first conveyor LLM surface), verdict-kind buttons, the interrogation-to-
completeness flow, `record_response` with hard code invariants, the `doctor_verdict` event
(motivation + evidence — the "copy of the doctor" corpus), the pinned normalized verdict, and
the manager card's bare 🟢/🔴 close of the blue line.

## LOCKED decisions (never re-litigate)
- **ф5а `conveyor-2-group-engine` inserted** (owner 2026-07-14): §4.18-A2/A3/A4 debounce
  batching · per-topic FIFO/dialog-state re-key · rebuild-before-send + §4.18-B1/B2 are NOT ф5
  work — ф5 ships only A1 speaker attribution + A5 silent pass. Do not sneak batching in.
- **Supplement stays EMPTY until ф6** (supersedes the ф4-seed gotcha «ф5 fills the supplement»):
  the doctor-1→doctor-2 forward is §4.1-6..8 = ф6 per the map, so no supplement writer in ф5.
  ф5's slice of §4.1-6 is brain-rule-only: the donor question asked IN WORDS, answer to history,
  no tool (design §4.2 rule 8).
- **Owner is a WRITER in both doctor groups** (owner 2026-07-14, carried from ф4): ROLE resolves
  him via the `managers` table as a named speaker (design §4.4); `doctor_message` storage = ф7.
- Verdict kinds are 3-valued (`approved`/`cure_first`/`rejected`); the 4 buttons' first two
  choices merge into `approved` at the event (parent §4.10 snapshot note; design §4.7).
- Brain verbatim TEXT at Execute; its LOGIC is pinned per file in design §4.2 (`dev-ai-brain`
  larger-brain path — do not improvise logic at Execute).
- No DB migration in ф5 — JSONB/text rides existing columns (parent §4.10 extension principle).

## SCOPE of next step
**Plan** (`dev-plan`) — a zero-context TDD plan from design §3/§4 (11 changes → ~14 tasks,
ceiling 16; exceed → STOP, back to the owner). Known task-shaping constraints:
- `EventType.DOCTOR_VERDICT` lands in the same task as (or before) its first writer (the
  coercion gotcha — ф4 T13→T14 precedent).
- The mandated consumer grep: EVERY reader of `candidate_events` gets an explicit task
  (design §4.9 checklist: folds · advisor renderer + `_DOCTOR_EVENTS` · reports · legacy-replay
  drift-lock untouched-green).
- Interface-token drift-locks ride the same task that introduces each token (`[[SILENT:`,
  tool arg names — design §4.10).
- `ensure_verdict_keyboard` is ONE pure derivation used by tap handlers AND rebuild (Grill G6).
- Brain probes (9 named in design §4.10) are Execute-stage scripts under `others/acceptance/`.
- Plan re-checks the gitignored `potential-normalizer/` setup-script parity + the §4.23-E2
  brain-lock include list for the new surface (design §4.3).

## READ-FIRST
1. Design §3 + §4 (the task source) and §5 Grill dispositions — G1/G6/G10 are plan constraints.
2. Parent §4.7 (button states + example dialog — verbatim strings), §4.16-B (invariants),
   §4.13 (STATE blocks), §4.23-G (corpus weaving).
3. `apps/lab/features/dialog/handlers.py` + `libs/flows/brain_dialog.py` — the dialog engine ф5
   mirrors/extends (confirm/outcome_ok/on_success seams).
4. `apps/potential/mcp_producer_tools.py` (`_not_confirmed`, surface gating, `deliver_committed`
   flag pattern) — the `record_response` template.
5. `apps/doctor/models/snapshot.py` (the `# ф5 fills` placeholders) + `apps/doctor/services/
   board_service.py` (post/pin/repaint seams).

## GOTCHAS
- **G1 (accepted for ф5):** FSM keying is per `(chat, user, thread)` — two writers in one topic
  = two dialog states on ONE Claude session (`dialog_key=case_id`); only the FSM owner can ✅.
  Document in code; ф5а re-keys. Do NOT "fix" it inside ф5.
- **Uzbek leak:** every doctor-side render entrypoint calls `force_ru()` (ф4 Grill-1); the one
  Uzbek output (`plan[].text_uz`) is guarded by `guard_uzbek_latin` at the `record_response`
  seam (design §4.6-7).
- **Commit is not atomic (G10):** the event is the commit point; on_success order is fixed in
  design §4.8; UI heals passively; rebuild re-posts the verdict from the LATEST event when
  `verdict_message_id` is null.
- **Rebuild keyboards (G6):** a swept topic must NOT resurrect kind buttons on a decided case.
- **The probe found a stale spec:** `docs/system/apps/lab/normalizer/doctor-operator.md` is a
  RETIRED normalizer-era sketch — do not treat as current; ф5's spec home is
  `docs/system/apps/doctor/`.
- **Dispatch idempotency is at-least-once, NOT concurrency-safe** (ф4 residual, owner-proposal
  below) — no ф5 write may assume single delivery.
- Nurse verdict right exists only on the repeat flag — machinery lands in ф9, so in ф5 the flag
  is ALWAYS absent → nurse politely refused (brain) / tool-refused (code). Deliberate.

## NOT DONE / residual (mandatory)
- Plan / Execute / Post-work not started (this session = Design only).
- Brain behaviour is UNVERIFIED by construction until Execute's probes + live acceptance — the
  design carries this consciously (§6); 9 probes named in §4.10.
- The parent grill's Plan constraints (ordinal file numbers · Redis debounce buffer · deliveries
  map) — the first applies to ф5 (file_no ordinals, already ф4-shipped); the other two are
  ф5а/ф7 scope, untouched here.
- ф5 inherits NOT-DEPLOYED status (conveyor-2 waits for the owner's big-bang).
- process-observations: this session appended 0 lines (honest zero — no rule/skill defect
  noticed; the supplement-gotcha conflict was a phase-doc issue, fixed in the map).
- Pre-existing dirty files `docs/development/plans/2026-07-10-dry-4-research-brief.md` +
  `tooling/dry/probe/kpi.json` are parallel-session work — left unstaged, not mine.

## ⚠️ Owner — proposals (carried from ф4 Post-work — decide before/at ф6)
- **DESIGN-LEVEL — double-dispatch concurrency window** (ф4 reviewers, CRITICAL/HIGH): the
  dispatch idempotency checks are unlocked pre-side-effect SELECTs; two concurrent triggers for
  the same `(contact_id, send_id)` can double-post. LOCKED at-least-once trade-off (§4.5); the
  close is a `pg_advisory_xact_lock(contact_id)` or a unique `DISPATCH_STARTED` row — a design
  decision + migration if wanted.
- **code quality — 5 code-simplifier refactors** (ф4, behaviour-preserving, re-runnable via
  `/simplify` on `apps/doctor/`): registry-lookup dedup · dead `round_no` param · `_send_by_kind`
  helper · hoist `styled_button` imports · `itertools.batched` chunking.
- **type-design hardening** (ф4): `file_no` monotonic validator · `gcs_ref` collapse ·
  `DispatchResult` → NamedTuple · `DoctorCaseNotFoundError` · duty/enum drift-lock · registry
  one-active-primary assertion.
- **test hardening** (ф4): `_IN_FLIGHT_WINDOW` 2-min boundary untested; `run_sweep_once`
  per-item exception isolation untested.
- **doc-debt** (ф4): plan-only citation codes (`T8`/`C1`/`Grill-N`) in code comments became
  unresolvable when the ф4 plan was deleted; a follow-up could inline the reasons.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-14-conveyor-2-verdict-plan.md`
(≤16 tasks; exceed → owner re-slice).

## OUT of scope
- ф5а: batching · FIFO/dialog-state re-key · rebuild-before-send · B1/B2 (seeded at ф5's
  Post-work per the amended map).
- ф6+: gates/toasts · plan hints · rounds 2+ · reject branching/forward/switch/stop renders ·
  supplement writer · `doctor_message`/badges/inbox/`read_case_file` (ф7) · triage/shelf (ф8) ·
  program questions/assembled decisions/repeat machinery (ф9).
- The dispatch mechanism (ф4 — consumed, not rebuilt); deployment (owner big-bang).
