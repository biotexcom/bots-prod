# Hand-off — conveyor-2-fix-3

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-3".
**Design:** `docs/development/plans/2026-07-30-conveyor-2-fix-3-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-07-30-conveyor-2-fix-3-plan.md` (the 21-task execution route).

## Checklist
- [x] Design · commit `b9fdd3cf0`
- [x] Plan · commit `b9adbad27`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Twenty live-acceptance fixes of 2026-07-30 (items a–t): deterministic MRZ validation at read
time, the staged-code confirm (no model in the ✅ press path), a two-way instant-mirror bus,
list↔card accordion parity + date parity, the type-aware file sender, the lab-board
progress-bar redesign, General-topic lockdown, and six brain-text amendments (C32–C35 family).

## LOCKED decisions
- Item (f) mechanism = STAGED TOOL CALLS (design §2 matrix, A=460): tools validate + stage on
  the compose turn; ✅ executes staged payloads in a CODE-pinned precedence order; staging is
  OPT-IN per tool (`_stage_or_refuse` — an undeclared tool still hard-refuses); the weekday
  seatbelt reads the STAGED date, not `[[FACTS:]]` — never re-litigate toward payload-in-marker.
- Dates (owner in-session 2026-07-30): COLLECTED = collection-finished day · CANCELLED = cancel
  day · NO_SHOW = missed appointment date · ARRIVED = came day (derived from `lab_events`, no
  migration).
- No-send lab ask REFUSES until dispatched (owner in-session) — the General escape is dead.
- The lab General-DIALOG arm (general observer, `_run_general_relay`, general confirm) is
  DELETED with item (t) — owner approved this scope extension explicitly.
- `outcome_mismatch_banner` is deleted with NOTHING user-facing in its place (owner: error topic
  only; the card line is the manager's signal).
- Doctor surfaces are OUT of the mirror scope (owner: «врачей не трогай вообще»).
- One phase, no sub-phase split (fix-1..6 precedent); Execute runs in TWO sessions with the
  plan's CHECKPOINT after Task 9 (session A = T1–T9, session B = T10–T21).
- Brain deltas are written VERBATIM in design §4.1/4.6/4.7/4.11/4.14/4.15/4.19 — re-show them to
  the owner in chat and get his go BEFORE Task 19 applies them (fix-6 precedent), do not
  re-draft.
- Plan-stage additions (Plan 2026-07-30, in the plan's Clarify log — never re-litigate):
  `confirm_turn` STAYS in `libs/flows/brain_dialog.py` (doctor press consumer) · the mirror
  hooks ALL THREE candidate_events write paths (EventWriter wrap + lab_sink + doctor_sink) ·
  skip_push = ContextVar · sync/background press split and the precedence map are CODE-pinned
  as listed in plan Clarify 7 · `LabDispatcher.deliver` narrows to a required `send_id`.

## SCOPE of next step
Execute session A: plan Tasks 1–9 in order (T5/T7 may float inside the session) —
`libs/telegram/file_send.py` + reroutes → staged tool calls → the code-executed ✅ press →
the deletion dividend (+ `potential/005` migration, count 49→50) → MRZ read-time validation →
note_uz removal (+ `lab/011`, count 50→51) → donor-blocked toast → mirror manager half →
mirror lab half. Then the CHECKPOINT hand-off update. Every task: failing test first, full
`pytest tests/` green before its commit.

## READ-FIRST
1. The plan — in FULL, before any edit; each task carries the file:line anatomy, interfaces,
   the authored RU/UZ strings and the red condition its first test must reproduce.
2. The design §4 sections of the session's tasks (the plan cites, the design explains WHY).
3. `apps/potential/mcp_producer_tools.py` + `producer_dialog.py` — the two files T2–T4 rewrite;
   read them before touching (they changed at fix-2/fix-6; line refs in the plan were verified
   2026-07-30).
4. Plan §Clarify log — 16 closed decisions; if reality contradicts one, STOP and re-check the
   cited line before improvising.

## GOTCHAS
- `confirm_turn` is a LIVE doctor dependency (`apps/doctor/features/dialog/handlers.py:617`) —
  Task 4 deletes only the producer-side consumers; touching the engine function is a
  regression (`test_confirm_commit.py` guards).
- `tests/test_brain_rules_drift.py:33` pins the 3-key `[[FACTS:]]` line — it goes RED the
  moment Task 19 applies the 8-producer delta; re-pin in the SAME task, never before.
- The C32 43-char misread line does NOT match `passport_dates._MRZ_TD3_LINE2` (44-exact) —
  Task 5's candidate scan must be the looser `{25,50}` matcher or the validator never sees the
  misread (Plan probe proved it).
- `apps/doctor/services/relay_executor.py:293` passes `send_id=None` for a round-less case —
  Task 18's `deliver` narrowing must land WITH the kept-pending refusal there or doctor→lab
  relays crash.
- `verify_mrz` needs the RAW MRZ line; the eye's transcription rides inside `facts.fields`
  values — reuse `passport_dates._from_mrz`'s line-scan shape, generalized (plan T5).
- `LabSend.appointment_date` is NULLABLE — the (j) NO_SHOW arm needs the `closed_at` fallback.
- Multi-tool press is non-transactional BY DESIGN — link may commit while send refuses;
  re-entry stages only the remainder (plan T3 step 5 pins the exact refusal handling).
- Delivery-class tools execute in a supervised BACKGROUND task post-redraw — never make the
  press await the GroupSender queue; add the new drain helpers to
  `tests/mock_server/client.py` (T3 deliveries, T8 mirror) and REMOVE the confirm drain (T4).
- The mirror wrap must skip the press path's own event (skip ContextVar) or the card
  double-renders; a mirror failure must NEVER fail the write (outer catch in `on_event`).
- The instruction-message sweep has a PROD half at deploy — T17 adds it to the deploy notes
  here; do not forget it at merge time.
- `deliver`'s native reply-to-anchor quote degrades when the background anchor has not landed
  yet (T16) — the rebuilt-topic branch (`board_service.py:136`) is the precedent.
- `timezone.md` gains its came/collected rows IN THE SAME T11 commit (keep-in-sync mandate) +
  the zero-context wording-reader dispatch (rules door contract).
- No new `waiting_*` state anywhere — staged confirm reuses BrainDialogSG; if Execute finds
  otherwise, the content-filter drift-lock will demand a ContentRule.
- The 9 `note_uz` test files + the general-arm tests re-shape, don't blanket-delete — some pin
  adjacent behaviour (caption budget property, girl-topic relay coverage).
- Migration count `tests/libs/test_migrate_fresh_db.py:77`: T4 sets 50, T6 sets 51 — keep the
  task order or the count test whipsaws.

## NOT DONE / residual (mandatory)
- No code written yet — Plan only; no test executed beyond the Plan-time MRZ probe
  (`verify_td3` red/green pair, output in the session log). `pytest tests/` NOT run this
  session (no code changed before the doc commit).
- Brain deltas still not owner-re-approved as texts (the verbatim re-show gate sits in Task 19).
- The one-time instruction-sweep script (T17) is specified to its contract, not written —
  Execute detail as planned.
- The two locate-at-execute test homes (read_file MRZ tests, submenu-gate tests) carry locate
  commands in the plan, not pinned paths — resolve at T5/T7.
- selfheal journal: 0 observations this session (honest zero — no estate defect tripped).

## Self-review (mandatory)
- Fresh-eyes finding: the design's "retired" list reads as if `confirm_turn` dies — only a
  grep for its consumers exposed the doctor press dependency. Lesson (repair candidate for
  dev-design): a design's deletion list should carry a consumers-grep per symbol the way the
  relocation rule does for paths; Execute inherits the corrected scope via plan Clarify 1.
- Time leak: reading all four dry-symbol shards in full (~2.4k generated lines) bought little
  over the cards+registry; the REUSE-CATALOG gate could scope symbol shards to grep-on-demand.
  Left as a proposal for the owner report, not applied (rules door discipline).

## NEXT
Execute — invoke `dev-execute` → plan Tasks 1–9 (session A), checkpoint, then Tasks 10–21.

## OUT of scope
Doctor-surface mirroring; archive/trash/обзвон gating; conveyor-5 polygon items (bake-off,
relay-drop, latency); the per-performer question render row (own backlog row); the WAITING_*
stranded-button catch-all (pre-deploy list); the group (doctor/lab) confirm press mechanics —
already code-executed, untouched; `confirm_turn`/`_confirm_turn_body` in `libs/flows/
brain_dialog.py` (doctor's engine — only producer callers die).
