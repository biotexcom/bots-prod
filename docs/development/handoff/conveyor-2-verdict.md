# Hand-off — conveyor-2-verdict (ф5)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф5 conveyor-2-verdict".
**Design:** `docs/development/plans/2026-07-14-conveyor-2-verdict-design.md` (the full ф5 spec).
Parent spec of record: `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md`
(survives until ф9's Post-work; map §4.23-A amended 2026-07-14 — ф5а inserted).
**Plan:** `docs/development/plans/2026-07-14-conveyor-2-verdict-plan.md` (READ FIRST — the
zero-context 15-task TDD plan; it embeds every signature, payload shape, label string and
file:line ground truth the Execute session needs).

## Checklist
- [x] Design · commit `85b9c978`
- [x] Plan · commit `9d4f830a`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The doctor PRONOUNCES. ф4 delivered the girl into the doctor's group; ф5 makes the topic talk:
the doctor brain (first conveyor LLM surface), verdict-kind buttons, the interrogation-to-
completeness flow, `record_response` with hard code invariants, the `doctor_verdict` event
(motivation + evidence — the "copy of the doctor" corpus), the pinned normalized verdict, and
the manager card's bare 🟢/🔴 close of the blue line.

## LOCKED decisions (never re-litigate)
- **ф5а `conveyor-2-group-engine` inserted** (owner 2026-07-14): batching · per-topic FIFO/
  dialog-state re-key · rebuild-before-send + §4.18-B1/B2 are NOT ф5 work — ф5 ships only A1
  speaker attribution + A5 silent pass. Do not sneak batching in.
- **Supplement stays EMPTY until ф6**: no supplement writer in ф5; the donor question after a
  doctor-1 reject is brain-rule-only (design §4.2 rule 8) — no tool, answer to history.
- **Owner is a WRITER in both doctor groups**: ROLE resolves him via `managers` as a named
  speaker with role «менеджер» (plan Clarify 9); `doctor_message` storage = ф7.
- Verdict kinds are 3-valued; the 4 buttons' first two merge into `approved` at the event.
- Brain verbatim TEXT at Execute; LOGIC pinned per file in design §4.2 (`dev-ai-brain`
  larger-brain path — do not improvise logic).
- No DB migration in ф5 — JSONB/text rides existing columns.
- FSM keying stays USER_IN_TOPIC (G1 ACCEPTED — document in code, do not "fix"; ф5а re-keys).
- Plan-level seams (settled at Plan, grounded in code — see the plan's Clarify log): `duty`
  rides in the `doctor_verdict` payload (fold discriminator) · `ToolContext.case_id` +
  `ToolSignals.verdict_*` additive fields · rebuild truth = the `VERDICT_COMMITTED` case-event
  payload (text/tail/glyphs) · `outcome_ok` = the code-set `verdict_committed` signal.

## SCOPE of next step
**Execute** (`dev-execute`) — implement the plan's 15 tasks IN ORDER (tasks 5/6 may run any time
before their dependents). One commit per task, TDD steps as written. The plan is the single
work source; the design + parent sections are the WHY behind it.

## READ-FIRST
1. The plan — in full, before any code (every task names exact files/signatures/tests).
2. Design §4.2 (brain logic pins — Task 12 writes ONLY this) + §5 Grill dispositions.
3. Parent §4.7 (verbatim button labels + example dialog) + §4.16-B (invariants) — only when a
   plan task cites them; the plan already embeds the operative strings.
4. `apps/lab/features/dialog/handlers.py` + `libs/flows/brain_dialog.py` — the mirrored engine
   seams (feed_input / confirm_turn / marker family).
5. `tests/apps/doctor/scenarios/test_doctor_dispatch_e2e.py` + `tests/apps/lab/e2e/
   test_lab_dialog_e2e.py` — the two harness precedents Task 13 composes.

## GOTCHAS
- **Stage/commit hook:** `git add` and `git commit` must be SEPARATE Bash calls
  (require-selfverify.sh blocks combined calls — hit live this session).
- **Parallel-session dirty files** `docs/development/plans/2026-07-10-dry-4-research-brief.md` +
  `tooling/dry/probe/kpi.json` are NOT ours — never stage them (pathspec commits only).
- **EventType coercion gotcha:** Task 1 lands `DOCTOR_VERDICT` BEFORE any writer (ф4 T13→T14
  precedent) — keep the task order.
- **Registry poisoning:** MCP tool tests call `clear_registry()` between tests (xdist lesson);
  the provider `register_surface` is guarded by `in SURFACES`.
- **G6:** `ensure_verdict_keyboard` is the ONE derivation (tap handlers AND anchor post AND
  rebuild); tap handlers re-check `has_verdict_committed` before acting.
- **G10:** the candidate event is the commit point; `commit_verdict_surface` steps 2–4 degrade
  on failure (log, continue), steps 5–6 propagate; rebuild re-posts from the latest
  `VERDICT_COMMITTED` case event when `verdict_message_id` is null.
- **Uzbek leak:** every doctor render entrypoint calls `force_ru()`; the one Uzbek output
  (`plan[].text_uz`) passes `guard_uzbek_latin` inside `record_response` (invariant 7).
- **Silent pass:** engine event name is `brain_dialog_silent_pass` (libs family — Clarify 11);
  mixed marker+body → drop line + WARNING, deliver body.
- **`by_thread` is group-scoped** (thread ids unique per group only) — always pass
  `registry.doctor_ids(chat_id)`.
- **Nurse repeat flag is a literal `False`** at both call sites (ф9 wires it) — deliberate.
- **The probe found a stale spec:** `docs/system/apps/lab/normalizer/doctor-operator.md` is a
  RETIRED sketch — Task 15 deletes it (reference grep included); never treat as current.
- **Dispatch idempotency is at-least-once, NOT concurrency-safe** (ф4 residual, owner-proposal
  below) — no ф5 write may assume single delivery.
- **Task 14 probes hit the live model** (the only live steps) — run on the LAB stand; a red
  probe fixes WORDING only; a logic defect → STOP, back to the owner.

## NOT DONE / residual (mandatory)
- Execute / Post-work not started (this session = Plan only; zero production code written).
- Brain behaviour remains UNVERIFIED by construction until Task 14 probes + live acceptance
  (design §6 carries this consciously; 9 probes specified in plan Task 14).
- The design's change-3 `.env`/`.env.test` row was NOT carried into the plan — superseded by
  code reality (brain dirs default in-repo, `libs/core/config.py:85-100`; plan Clarify 1). The
  Settings default IS the config; no env edits ship.
- Full suite NOT run this session (only the targeted green baseline: legacy replay + doctor
  suite → 75 passed, 2026-07-14); the plan gates the full `pytest tests/` at Task 13.
- process-observations: this session appended 0 lines (honest zero — no rule/skill defect
  noticed; the stale setup-script clause was phase-doc staleness, resolved in the plan).
- Pre-existing dirty files (dry-4 brief + kpi.json) are parallel-session work — left unstaged.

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
Execute — invoke `dev-execute` → implement
`docs/development/plans/2026-07-14-conveyor-2-verdict-plan.md` (15 tasks, one commit each).

## OUT of scope
- ф5а: batching · FIFO/dialog-state re-key · rebuild-before-send · B1/B2 (seeded at ф5's
  Post-work per the amended map).
- ф6+: gates/toasts · plan hints · rounds 2+ · reject branching/forward/switch/stop renders ·
  supplement writer · `doctor_message`/badges/inbox/`read_case_file` (ф7) · triage/shelf (ф8) ·
  program questions/assembled decisions/repeat machinery (ф9).
- The dispatch mechanism (ф4 — consumed, not rebuilt); deployment (owner big-bang).
- `.claude/rules/*`, `CLAUDE.md`, settings, hooks — read-only (one sanctioned exception ships
  in Task 15: the `timezone.md` registry-row wording, the standing applied-sync exception —
  list it in the Execute hand-off's owner block).
