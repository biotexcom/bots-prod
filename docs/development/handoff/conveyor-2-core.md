# Hand-off — conveyor-2-core (ф4)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф4 conveyor-2-core".
**Design:** `docs/development/plans/2026-07-14-conveyor-2-core-design.md` (the phase spec).
Parent spec of record: `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` — open
ONLY where a plan task cites it. The parent SURVIVES until ф9's Post-work — never delete it here.
**Plan:** `docs/development/plans/2026-07-14-conveyor-2-core-plan.md` (READ FIRST — fully
self-contained: 18 tasks, all signatures inline, clarify log C1–C17, coverage map).

## Checklist
- [x] Design · commit `e83d7786`
- [x] Plan · commit `1245d126`
- [x] Execute · commits `6074f781`(T1)…`62faec33`(T18) — all 18 tasks TDD-green
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The CORE of the doctor conduit: when a girl's lab work reads «собрано», she REACHES the right
doctor, fully delivered. Doctor-side tables + registry, the silent dispatch trigger on
`ANALYSES_COLLECTED` with an always-leaves retry sweep, doctor board card + personal topic +
full delivery composition, guard/whitelist, the manager-facing blue 🥼 line, the close
seatbelt, the 👑 replace.

## LOCKED decisions
- **Task ceiling ф4 = 18 and the plan holds EXACTLY 18** — if any task must split at Execute,
  STOP and go back to the owner (§4.23-A hatch; natural ф4b cut = T9+T10 delivery).
- **The OWNER is a WRITER in both doctor groups** (owner 2026-07-14) — plan T12 implements the
  lab-guard bypass parity; MANAGERS stay read-only (plain «нет доступа»). The owner-message
  ATTRIBUTION obligation is ф5 (§4.18-A1 ROLE from `managers`) + ф7 (`doctor_message` storage)
  — recorded so those sessions cannot drop it.
- Design decisions D1–D7 are SETTLED (design §2). Plan-level resolutions C1–C17 are SETTLED
  too (plan §5) — notably: C1/C16 `DispatchResult` carries `duty` + `slots` and the
  `sent_to_doctor` payload stores both (ADDITIVE keys, parent §4.10 extension principle);
  C2 `CollectedSlot.files` is a tuple (multi-file slots); C7 NO eager-anchor f&f doctor-side
  (dispatch is already background — sequential awaits); C10 `TopicService` provide STAYS in
  `LabProvider` for ф4.
- Grill-3/5 HARD constraints: per-case append-only `file_no` FROZEN at capture, ONE assignment
  site (`record_round`, T8); ONE `post_to_topic` choke point + drift-lock (T8).
- At-least-once delivery: retried dispatch may re-post files — accepted; `SENT_TO_DOCTOR` is
  the commit mark (SELECT-then-skip on `send_id`).
- Migrations: registry in `call_bot/023`, cases in NEW `db/migrations/doctor/001` — namespace
  `doctor` LAST in `MIGRATION_NAMESPACES`; fresh-DB count 37 → 39.
- Cross-app imports FORBIDDEN — only `libs/lab_link` (read port) + new `libs/doctor_link`.

## SCOPE of next step
**Post-work** (`dev-post-work`) — the sequential quality gate: `/lint` → `/test-quality` →
`/audit` (+ the reviewer fan-out via `/pr-review-toolkit:review-pr`), fix every finding, then
close the phase (delete plan + hand-off + backlog row, seed ф5). Execute is DONE: all 18 tasks
green; full `pytest tests/` = 6506 passed / 1 xfailed, confirmed 3× flake-free.

## EXECUTE RESULTS (for Post-work)
- **Baseline→final:** 6384 → 6506 passed (+122 tests), 1 xfailed unchanged.
- **3 plan amendments** (committed before code): `afde91ad` additive `CaseHeader` on the snapshot
  (topic rebuild) · `adaa08bb` `GroupSender.send_media_group` method moved T10→T8 (its first
  consumer) · `9e27a6e3` `CaseHeader.checklist` for the 📋 LIST toggle.
- **DI blast radius wider than the plan's BLAST-GREP** (Execute discovery, not a defect): making
  `LabSinkProvider` depend on `DoctorDispatchService` (+ `DoctorDispatchProvider`→`DoctorDispatcher`)
  coupled the WHOLE potential provider graph to the doctor port. Every isolated container test that
  wires the sink / potential providers now provides a mocked `DoctorDispatcher` or
  `DoctorDispatchService` (touched: `tests/apps/{lab,potential,call_bot,doctor}/providers/…`,
  `tests/apps/lab/scenarios/conftest.py` + 3 lab-sink scenario tests, `e2e_harness.py` overrides
  the sink to dispatch-less). Verify the Post-work reviewer agrees this coupling is the intended
  seam, not accidental.
- **E2E flake fixed forward:** e2e_bot's real sink fired a doctor dispatch f&f on every
  `analyses_collected` with no seeded registry → a rare cross-test race. `E2ETestProvider` now
  overrides the sink to `EventCandidateLabSink(pool)` (dispatch-less); the doctor conveyor E2E lives
  in `tests/apps/doctor/scenarios/` with its own container. 3× clean full-suite confirms.
- **Docs synced (Step 6):** new `docs/system/apps/doctor/core.md`, new
  `docs/system/apps/doctor/logging-events.md`, new manager skill `potential-track-b-conveyor`;
  updated track-b / intake / general-board / events-catalog / potential logging-events / list /
  qa-report. `dev-ai-brain` = N/A (no LLM surface).

## READ-FIRST
1. The plan, in full — it is the working spec; §0 lists the per-task sources.
2. Plan §5 Clarify log C1–C17 — the resolutions Execute must not re-derive.
3. `others/acceptance/anylysis/` — open the 16 real files at T9 (composer ground truth).
4. Design §4.16 + parent §4.23-A only if the 18-task budget comes under pressure.

## GOTCHAS
- **Uzbek leak:** dispatch runs in the lab operator's `uz` context — every doctor render calls
  `force_ru()`; T7 has the `_lang_var.set("uz")` test. Doctor templates still `_t(ru, uz)`.
- **Enum-before-writer:** `EventType(...)` coercion at the repo boundary
  (`candidate_event.py:23`) crashes every reader on an unknown event_type string — T13 (enum +
  folds) MUST land before T14 (writer). The graph enforces it; don't reorder.
- **Stray dirty files:** `docs/development/plans/2026-07-10-dry-4-research-brief.md` and
  `tooling/dry/probe/kpi.json` belong to the parallel dry-4 session — keep them OUT of every
  ф4 commit (stage by explicit pathspec, never `git add -A`).
- **Album rules:** `sendMediaGroup` = 2–10 items strictly (mock rejects <2 the same way);
  a 1-item pack goes as a single send (C3); documents albums must be ALL
  `InputMediaDocument`; a video `file_id` inside a documents album → 400 MEDIA_INVALID —
  hence re-upload + D6 fallback (T10). Composer owns the ≤10 split (C17).
- **Video ≥50 MB cannot upload via cloud Bot API** — D6 fallback is the designed path; the
  local Bot API server is a conveyor-wide deploy prerequisite, NOT a ф4 task.
- **Double-dispatch race:** sweep skips rows younger than 2 min (`_IN_FLIGHT_WINDOW`); inline
  attempt writes `SENT_TO_DOCTOR` only after `dispatch_case` returns; round keyed by
  `send_id` in the snapshot (idempotent re-entry returns recorded ids).
- **Deploy-day zero-change:** fold branches ADDITIVE; T13's legacy-replay fixture
  (`ok`/`treatment_needed`/`rejected` prod shapes) asserts byte-identical states — it is a
  drift-lock written green by construction, NOT a TDD red (marked so in the plan).
- **Registry mis-seed:** no active primary duty → `DoctorNotConfiguredError` → sweep retries +
  1 h `doctor_dispatch_stuck` at ERROR (error topic; dedup absorbs the repeat) — never a
  silent drop. T18 failure scene proves recovery after seeding.
- **`get_libs_providers` is a MANUAL list** — ф4 adds NO libs provider (doctor providers
  auto-discover app-side; `main.py` needs the 3 composition-root lines + `e2e_harness.py` the
  container line — both enumerated in T12).
- **testing.md §21 drain:** the new f&f dispatch task set MUST register
  `drain_pending_dispatch_tasks` in `tests/mock_server/client.py::_drain_all_renders` (T14) —
  without it E2E dies with ServerDisconnectedError after teardown.
- **detailed_rows:** `_seen_doctor_2nd` does NOT exist — the T17 handler code in the plan is
  already pinned to the real API (`_open` + `_seen_doctor_1st` only); don't invent the field.
- **Hook friction:** `require-selfverify.sh` R4 checks the literal `Reuse verdict:` LINE for a
  backticked key — keep keys on that line in any design-doc edit.
- **Mock parity:** `GroupSender.send_media_group` is new production surface → mock-feature
  test + `/mock-sync` in the SAME task (T10).

## NOT DONE / residual (mandatory)
- Post-work — not started (next session). Execute is DONE this session (all 18 tasks green).
- Carry-forward item 3 (BloodType typed end-to-end) — stays DEFERRED (owner-proposals ledger).
- ф4 ships NO doctor-group message handling/storage — phase map (brain ф5, `doctor_message`
  ф7); owner-attribution obligation recorded in LOCKED.
- Doctor-2 delivery's «Заключение 1-го врача» supplement slot ships EMPTY (`supplement=None`,
  C13); ф6 fills it.
- Existing lab topics keep the old 🤰👶 icon after the 👑 replace (icons set at creation).
- ф4 inherits NOT-DEPLOYED status (conveyor-2 waits for the owner's big-bang).
- The T13 timezone.md registry row applied-sync is DONE (commit `5f91a43e`) — listed under
  «⚠️ Owner — proposals» as applied-sync for after-the-fact review.
- process-observations: 1 line appended this session (`2026-07-14 … Execute · plan-blindspot`
  — the DI blast-grep gap; surfaced in «⚠️ Owner — proposals»).

## ⚠️ Owner — proposals
- **applied-sync (DONE at Execute T13, commit `5f91a43e`):** one row appended to
  `.claude/rules/timezone.md` reference map (doctor fold dispatch dates — Asia/Tashkent) —
  required by that rule's own «keep in sync» clause; review after the fact.
- **proposal:** move the `TopicService` provide from `apps/lab/providers/lab.py` to
  `libs/providers/` (its own docstring records that intent «when the doctor conduit also
  needs it»). ф4 deliberately does NOT do it (C10 — zero functional need; doctor providers
  resolve it from the shared container). Re-run: trivial pure move + `get_libs_providers`
  line; harden: none.
- **process-observation (DI blast-grep):** the Plan's BLAST-GREP self-verify counted the sink's
  CONSTRUCTOR sites (C14) but not the PROVIDER-graph fan-out — a provider dep that couples one
  app's graph to another's port ripples to EVERY container test, not just the constructor callers.
  Consider a Plan-gate note: «a new cross-app provider DEPENDENCY → grep every `make_async_container`
  that includes the depending provider, not just the class's constructor». Filed to
  `docs/development/process-observations.md`. Re-run: n/a; harden: the dev-plan BLAST-GREP wording.

## NEXT
Post-work — invoke `dev-post-work` → run the sequential quality gate over the ф4 diff
(`b3008db0..HEAD`), fix every finding, then close the phase + seed ф5 (capture is ф2; the doctor
BRAIN + verdict mechanics are ф5 per the parent map).

## OUT of scope
- ф5+ scope: verdicts/doctor brain/group-dialog mechanics (ф5), gates/plan hints/rounds 2+/
  reply chain/§4.1-6..8 branching (ф6), messaging/badges/inbox/`read_case_file`/deliveries
  map itself (ф7 — ф4 lays only the single post seam), triage/girl-less shelf (ф8),
  program questions (ф9).
- Any redesign of parent §4.x — ф4 IMPLEMENTS its slice; any redesign of the phase design —
  the plan implements IT (a discovered design flaw → STOP, back to Design).
- lab-access-mcp doctor-group management (groups seeded by hand for acceptance).
- Deployment — separate, owner-authorised step.
