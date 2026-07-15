# Hand-off — conveyor-2-plans-gates (ф6)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф6 conveyor-2-plans-gates".
**Design:** `docs/development/plans/2026-07-15-conveyor-2-plans-gates-design.md` (the phase spec;
the parent `2026-07-09-conveyor-2-doctor-design.md` §4.23-A row ф6 + its §4.x slices stay the
deeper source).
**Plan:** `docs/development/plans/2026-07-15-conveyor-2-plans-gates-plan.md` (READ FIRST — the
zero-context 16-task execution spec; its "Context briefing" lists everything else to open).

## Checklist
- [x] Design · commit `d5f9b1b6`
- [x] Plan · commit `cdbd4cac`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The manager finally SEES the doctor conduit: verdict plans render live on card + list, the
ДИФ/Вылет gates arm computed from verdict kind + program (owner-approved toasts), doctor-1
rejects branch (donor try / full stop), rounds 2+ loop with SECONDARY cards, plan-step linkage
marks launched flows, ОЖИДАЕТСЯ joins the doctor + lab STATE, and the CALENDAR strip +
FACTS-weekday seatbelt turn ф1's probe 7 green.

## LOCKED decisions (never re-litigate)
- Big-bang: not on prod until fully ready; later-phase gaps are «closes at фN by design», never
  stubbed (`feedback_conveyor_no_interim_stubs`).
- Brain INSTRUCTION text English-only; code↔brain vocabularies are imported enums.
- The ф5а conductor is the substrate (CHAT_TOPIC keying, `libs/flows/topic_turns.py`, D5 double
  lock) — build ON it. Specs: `topic-turns.md`, `doctor/verdict.md`.
- **Stale-✅ = variant А** (owner 2026-07-15): pre-check before the toast (honest toast), stale
  press becomes a batch context line, runner drops it when the round is already committed.
- **Design §2 option calls** (ConduitGates beside ProgramAgeBlock · SECONDARY = creation-time
  retake flag · plan_step channels (tool arg for 🧪, code-stamped for the ф6 🤒 UI flow) ·
  donor-try «нет» writes no new event · per-app ОЖИДАЕТСЯ composers · strip in
  `apps/potential/common/` · zero new candidate_events types) — settled; the Plan reverses NONE.
- **Plan-stage decisions now ALSO locked** (each grounded in a code fact, plan Clarify log):
  «Сдаёт:» text = SENT_TO_LAB `full_ru` · conveyor d2 rejects join `latest_donor_verdict` ·
  forward hooks in `EventCandidateDoctorSink.doctor_verdict` (supervised f&f) · `round_kind`
  read from SENT_TO_LAB `is_retake` and threaded through the widened `dispatch_case` port ·
  weekday seatbelt in `producer_dialog.on_confirm` pre-turn via `feed_input` directive ·
  ОЖИДАЕТСЯ rides `DialogMeta.context` + `CaseBrainFacts.plan_remaining_ru` ·
  `try_begin_exclusive` is async, `submit_exclusive` unchanged.

## SCOPE of next step (Execute)
Implement the plan's 16 tasks IN ITS ORDER (T1→T6, then T8 BEFORE T7, then T9→T16), each
red→green with its own pathspec commit. Exactly 16 — the ≤16 owner cap holds, no re-slice ask.
T13 includes the LIVE probe-7 re-run (dev bot up; RED before the brain edit is design-recorded,
GREEN after is the phase's acceptance evidence). T16 is the knowledge-sync + full-gate closer
(`pytest tests/` + `/lint` + `/mock-sync`).

## READ-FIRST
1. The PLAN top-to-bottom — context briefing, Norms (new log events), Clarify log (14 locked
   resolutions), then execute task-by-task; every hook point carries a file:line pin.
2. The design §4.x for the task at hand (the plan cites the exact section per task) + parent
   §4.16-D for the VERBATIM toast texts and §4.3/§4.4 for the verbatim render formats.
3. `dev-execute` (the stage skill) + `dev-ai-brain` BEFORE any brain-file edit (T7/T11/T13/T15).

## GOTCHAS (inherited + new from Plan)
- **CHAT_TOPIC re-key is global** (`main.py::create_dp`) — any new group FSM read mirrors it via
  `topic_storage_key`.
- **Reviewer worktrees must be removed BEFORE any repo-wide rglob drift-lock runs** (bit ф4).
- **`tests/tooling/dry` + wiring drift-locks fire only on FULL runs** — after any task adding a
  public symbol / provider / conductor registration, run `pytest tests/tooling/dry
  tests/test_conductor_wiring_drift.py` explicitly (the plan marks the tasks: T7, T15).
- **`SessionRoute` is frozen kw_only** — construct with keywords.
- **DROPPED commits (LTRIM) delete human lines** — the T15 drop-guard only drops the CODE-made
  synthetic line (log `synthetic_confirm_line_dropped`); never a human line.
- **The treatment flow is legacy-chained** — the conveyor entry (T12) must NOT reuse the legacy
  SAVE (it aborts on `scheduled_event_id is None` and writes an `ANALYSIS_RESULT` pair);
  `record_conveyor_treatment` writes ONLY the stamped `ACTION_SCHEDULED`.
- **`_already_sent` is send_id-only today** (proven) — T8's duty-scoping must be verified BOTH
  ways (d1 mark ≠ forward suppressor; d2 mark ≠ primary-sweep suppressor).
- **`text_input_cli` has NO `[[FACTS]]` channel** — plan_step for the 🤒 UI flow is
  code-stamped; do not «add FACTS» to that flow.
- **The gates read FOLDED states only** — `compute_conduit_gates` takes
  `Doctor1stState`/`Doctor2ndState`; the one events input goes through
  `donor_switch_after_reject` (§5-G7).
- **NEW (Plan): `GroupSender.send_photo` lacks `reply_parameters`** (proven) — T9 adds it AND
  threads through `card_ops.post_card_photo`; the mock server ignores the field today → mock
  parity (capture + mock-feature test + `/mock-sync`) is part of T9, not optional.
- **NEW (Plan): `build_doctor_*_lines` has TWO callers** — `render/track_line.py:104-105` AND
  `render/flow_screen.py:125,131`; missing the second breaks flow screens (blast-grep result,
  baked into T2).
- **NEW (Plan): `filter_counts_service.py:79` is the 2nd `CandidateRow(` construction** — the
  new `verdict_plan` field is DEFAULTED so it needs no edit; do not "fix" it.
- **NEW (Plan): probe-7 live runs cost real model calls** — run probe 7 only (not the whole
  belt) for the T13 before/after; the fresh-process grabля (README grabля 15: a fix in the tree
  ≠ a fix in the RUNNING process) — restart uvicorn after the brain edit, before the GREEN run.
- A parallel session has uncommitted `tooling/dry/*` + `dry-4-research-brief.md` changes in the
  tree — pathspec every commit, never `git add -A`.

## NOT DONE / residual
- **LIVE ACCEPTANCE of the doctor verdict flow still OWED** (owner-run, METHOD.md): the ф5
  9-probe suite over the batched INPUT format + `probe_10/11/12`. ф6 unblocks end-to-end
  acceptance; it does not perform it.
- **ф5-era by-design residuals unchanged:** G10 heal-on-rebuild, `donor_verdict_at` legacy
  field, duplicate `evidence_file_nos` tolerated, lab-sweep-keeps-memory, `run_once`
  placeholder posts bypass GroupSender.
- **Design-accepted grill residuals** (watch at acceptance): unmarked launches leave a hint
  step until the next verdict (G1); weekday-seatbelt false positives cost one extra confirm
  turn (G6); ОЖИДАЕТСЯ shares STATE's first-turn staleness (G8); microsecond optimistic-toast
  TOCTOU window between `try_begin_exclusive` and the run (G4 — both stale exits still enqueue
  the synthetic line).
- No code was written this session (Plan produces only docs) — every "proven/verified" claim
  in the plan cites its runnable probe or file:line; probe 7 GREEN is NOT yet earned (T13).
- process-observations appended this session: 0 (honest zero — no rule/skill defect noticed).

## NEXT
Execute — invoke `dev-execute` → implement
`docs/development/plans/2026-07-15-conveyor-2-plans-gates-plan.md` task-by-task (16 commits +
the T16 full gate).

## OUT of scope
- ф7+ (messaging/inbox/voice/`read_case_file`/deliveries map), ф8 (triage/shelf), ф9 (program
  questions §4.14 — incl. the §4.1-7 pure-donor surrogacy ask — multi-party decisions, repeat
  entries).
- Конвейер-3 treatment execution (pre-filled prescription UX, purchase control).
- The ф5а conductor / verdict-recording internals (shipped + specced) — T15 only ADDS the
  try-acquire seam.
- Deployment (owner big-bang). Do NOT merge to `main`.

## ⚠️ Owner — proposals (carried; owner decides — never self-applied)
- **main.md sync (owner-governed rule):** the lifespan gained the flat boot helpers
  (`_boot_infra` → `_boot_dispatcher` → `_discover_and_include_features` →
  `_post_startup_catchup` → `_shutdown`) and the startup step
  `conductor.flush_pending_on_startup()`. Proposed rows for main.md's «Lifespan startup /
  shutdown» lists when convenient.
- **applied-sync (planned at Execute, listed for visibility):** `timezone.md` gains a
  registry-table row for the CALENDAR strip composer (the rule's own «keep in sync» clause —
  standing narrow exception 2; plan T13).
