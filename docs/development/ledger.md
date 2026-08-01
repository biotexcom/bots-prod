# Ledger — primary-and-transition · PLAN (2026-08-01)

Session model Opus 5 + xhigh — matches `agent-models.md` («Plan / Execute (code against ready
decisions) → Opus 5 + xhigh»); ultracode deliberately NOT used (the table: at Plan it adds
nothing over plain xhigh, since subagents are forbidden for the stage's work). NO subagent was
dispatched at any step. This file REPLACES the Design ledger of the same phase (that copy lives
in `git log`, design closed at `0a368ee5f`).

Checkout note: the write gate blocked the first attempt — another live session held the
checkout claim (journal `collision … holder=18d6ce63…`). The owner said the previous session
had finished its commits, so the claim was taken over for this session and the takeover was
journalled to `.git/checkout-claim-log.txt` (`owner-authorized-takeover`). Master had moved
`5403ffb36 → c7f089b69` meanwhile (two selfheal/tooling commits, files disjoint from this
phase).

## Step ledger

- [x] Step 1: DONE — read in full: the design (306 lines) · `CLAUDE.md` + `process.md` +
  `.claude/rules/{architecture,error-handling,logging,testing,database,dependency-injection,
  timezone,handlers,handlers-potential,middleware,templates,selfheal,agent-models}.md` (all
  auto-loaded) · source: `mcp_producer_tools.py` (the 5 named regions + the registration
  block), `mcp_producer_messages.py` (whole), `lab_sink.py` (whole), `libs/lab_link` (whole),
  `enums.py` (whole), `snapshot.py` (whole), `send_service.py` (whole), `doctor_dispatch.py`
  (whole), `lab_intake_service.py::record`+`_report_blood`+`mark_collected`,
  `lab_repo.py::{create_send,get,set_snapshot,read_snapshot,apply_to_snapshot}`,
  `effective_program.py`, `fresh_cycle.py`, `verdict_plan.py` (whole), `compute_analyses.py`
  (whole), `compute_doctor_1st/2nd.py` (the verdict arms), `program_age_block.py::
  {compute_conduit_gates,donor_switch_after_reject,conduit_gates_for_card}`,
  `advisor_context.py` (the STATE half), `mirror.py::{_push_lab,_rebuild_program,
  _repaint_identity}`, `doctor_sink.py::program_switched_by_doctor`, `card_data.py`,
  `analysis_service.py` (the legacy verdict write), `lab_link.py` adapter, `delivery.py` +
  `board_service.py` round_kind arms; tests: `test_mcp_producer_tools.py` (harness + the
  came-gate block), `test_lab_sink.py`, `test_send_service.py` (rebuild block),
  `test_mirror.py` (lab block), `test_logging_events.py` ×2, `test_rule_guards_drift.py`
  (pairing guard), `test_skill_size_drift.py`, `test_brain_corpus_integrity.py`,
  `test_brain_prose_duplication.py`, `rules-gate.sh`. look-back: I re-checked whether anything
  in the design rested on a file I had only grepped — `compute_doctor_2nd.py` was the
  hand-off's named gap, so I opened its duty arms and confirmed the 🥼🥼 line folds
  `duty=donor_verdict`, which is what change 7's routing depends on. Nothing else was left at
  grep depth.
- [x] Step 2: DONE — READ IN FULL: `python-idioms`, `error-handling-patterns`,
  `structured-logging`, `python-testing-strategies` (the four always), plus
  `python-layered-architecture` (two new modules), `python-design-patterns` (the new frozen
  value object), `postgres-patterns` (new SQL reads + jsonb keys), `test-quality` (fold + gate
  matrix), and the `dry` SKILL with ALL 11 `cards-*.md` shards + `docs/system/dry-registry.md`.
  SKIPPED with proof (each recorded in the plan's §2 table): `async-python-patterns` (no new
  task/cancellation — the hook rides the shipped awaited post-commit path),
  `telegram-features` + `mock-telegram-server` (no new bot method, handler or update type),
  `redis-patterns` (no key touched), `fastapi-patterns` (no route), `python-performance` (one
  O(n) in-memory fold + two indexed single-row reads), `docker-*` (no deployment change),
  `context7` (the phase names NO library/SDK/API/CLI). `harden-skill` templates are named for
  T13/T14 rather than read now — they are the doc task's own first step. look-back: I asked
  whether `telegram-features` was a real skip given T6 repaints a board card — it is: T6 calls
  only the already-wired `_edit_board_card`/`_rename_topic`, so no Telegram surface is new and
  mock parity is untouched.
- [x] Step 3: DONE — External-API ledger: **no external dep exists to verify** — the phase
  names no library, SDK, API, CLI or service; every line of the ledger is filled N/A WITH its
  proof (plan §3), and `_EXTERNAL_RETRY_REGISTRY` gains no row (asyncpg is the "Pool
  reconnects, no stamina" category per `error-handling.md` §4). In its place I verified 25
  INTERNAL load-bearing facts at source, each with a file:line or a runnable probe — including
  four probes actually RUN: (a) absent symbols (`EventType.ANALYSIS_ACCEPTED`,
  `track_state.primaries`, `services.duty_routing`, `is_surrogate_rejected`,
  `latest_surrogate_verdict`); (b) the three panels' sizes and their exact set diffs
  (35/12/37; `surrogate_donor − surrogate = {amh, infection_smears, us_pelvis_afc}`);
  (c) `merge_snapshot_for_program` DROPS a fill the new panel does not ask for; (d) two
  targeted pytest runs proving today's opposite behaviour (4 passed / 3 passed). Reuse: the
  catalog ledger in plan §3 names the shards read and the symbol-shard greps
  (`primar|accepted|carry|ordered_duty|duty_for|surrogate_rejected|latest_surrogate` over
  potential/lab/libs → no neighbour); the design's own probe report covers every concept, and
  the one component I ADDED at Plan (`duty_routing.py`) falls under a concept that probe
  already queried. look-back: the reuse question I nearly skipped was whether the fold could
  reuse `doctor_dispatch_fold.send_id_int` — it can technically, but its warning event name
  (`doctor_event_payload_malformed`) would mislabel a lab milestone in the logs, so the fold
  parses locally (C16). I also caught, and killed, a would-be SECOND home for "what is a
  surrogate rejection" (C3).
- [x] Step 4: DONE — design re-review found FOUR real gaps and closed all of them in the plan
  rather than patching around them: C1 the mirror never offers an ARRIVED send, so design
  change 4 would have shipped as dead code; C4 the supplement header lies for a
  donor→surrogate transition; C6 `round_kind="secondary"` would suppress the anketa album for
  the receiving doctor; C10 a rescheduled top-up loses its routing stamp. None of the four
  contradicts the design's DECISIONS (D1-D4 stand), so no return to Design was owed — each is
  a completion of a named change, with the precedent it follows cited. Per
  `feedback_plan_stage_no_questions` the owner was asked nothing; C1-C16 record every
  resolution with its evidence. look-back: I re-read design §7 twice to be sure C9
  (reschedule loses accepted fills) is genuinely OUT of scope — it is (block E owns the
  reschedule gates), so it is reported to the owner instead of silently fixed.
- [x] Step 5: DONE — plan written to
  `docs/development/plans/2026-08-01-primary-and-transition-plan.md` via
  `superpowers:writing-plans`' structure (task shape, bite-sized TDD steps, no placeholders),
  overridden by this cycle as the skill demands: cycle save path, no superpowers executor
  header, and NO end-of-plan question. 14 tasks, each with exact files, interfaces with
  signatures, full-text failing fixtures for the load-bearing ones, run commands, expected
  failure text, DoD with concrete values (34 of 37 slots pre-ticked; the exact 3 remaining
  ids) and a risk/rollback line. look-back: I checked the plan against the "no placeholders"
  law — the only two unresolved paths are the two test files whose location I could not pin
  without guessing, and each carries the exact `grep`/`ls` command to find it, which is a
  located instruction, not a TBD.
- [x] Step 6: DONE — self-verified in main context (no subagent); the
  `## Self-verify (gate — Plan)` block carries all 16 items, each PASS or an argued N/A, with
  its proof inline. Findings fixed during the pass: the CROSS-REFS sweep caught two Clarify
  ids cited from the wrong task; PATH-PIN promoted two guessed test paths to explicit LOCATE
  commands; BLAST-GREP added the `test_snapshot_merge_property.py` and the brain
  prose-duplication rows after I re-read what T9/T13 actually touch. look-back: the item I
  almost signed off cheaply was RED-FIXTURES — "new module → ImportError" is exempt, but the
  behaviour-reversing fixtures are not, so I ran the two pytest commands and recorded their
  counts rather than asserting redness from reading.
- [x] Step 7: DONE — test scope is the ONE canonical `pytest tests/` (`testing.md` §1), stated
  in the plan's «Test scope» section with the test-PG container prerequisite; per-task narrow runs are named as the
  edit-loop convenience only, and T7 + T14 run the full suite explicitly. look-back: I
  deliberately did NOT enumerate a "fast subset" — that shortcut is retired and rots.
- [x] Step 8: DONE — §6's PASS block confirmed present and complete before starting this step;
  this ledger written and staged; hand-off updated to `NEXT: Execute` via `dev-hand-off`;
  backlog row synced; committed (pre-authorized). look-back: the one thing I re-checked before
  committing was that the phase edits NO `.claude/rules/*` file — it does not (C7), so the
  rules door, its wording-reader subagent and its journal row are all correctly NOT owed here.
