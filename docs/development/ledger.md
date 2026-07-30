# Step ledger — conveyor-2-fix-3 PLAN (2026-07-30, Fable session)

Deliverable: `docs/development/plans/2026-07-30-conveyor-2-fix-3-plan.md`. This file REPLACES
the fix-3 Design ledger (that copy lives in `git log`).

## Step ledger
- [x] Step 1: DONE — read in full: the design doc, hand-off, backlog row, case-bank §C32–C35,
  CLAUDE.md + process.md + every auto-loaded rule + `handlers-potential.md`; source:
  `mcp_producer_tools.py` (2155 lines), `producer_dialog.py`, `brain_dialog.py`, `mrz.py`,
  `read_file.py`, `passport_dates.py`, `document_reader.py:140-270`, lab side
  (`board_service/send_service/lab_repo/intake_render/render/templates/card_ops/handlers
  (dialog+board)/runner/lab_send_watchman`), `lab_link` port + adapter + `send.py`,
  `topic_group_guard.py`, `topic_service.py`, potential renders (`list.py/formatting.py/
  idle_line.py/track_b_analyses_line.py/compute_analyses.py/analysis_templates.py/
  sub_track_b_menu.py/submenu_handler.py`), `producer_outcome.py`, `confirm_deps.py`,
  `producer.py`/`unfinished_confirms.py` providers, `unfinished_confirms_repo.py`,
  `stale_confirms.py`, `redis_potential_session.py`, `media_albums.py`, `dm_files.py`,
  `lab_sink.py`, `candidate_events.py` provider, the brain files (8-producer,
  5-reason-quality, dialog-output, passport-authenticity, normalizer CLAUDE.md + the
  auto-loaded rest). look-back: re-checked the doctor side had not been skipped — read the
  `relay_executor` deliver seam + doctor board bootstrap; the gap caught late was
  `confirm_turn`'s doctor consumer, found by grep before writing (became plan Clarify 1).
- [x] Step 2: DONE — skills READ IN FULL: python-idioms · error-handling-patterns ·
  structured-logging · python-testing-strategies · telegram-features · async-python-patterns ·
  postgres-patterns · python-layered-architecture · python-design-patterns ·
  mock-telegram-server · test-quality · superpowers:writing-plans. READ IN PART:
  redis-patterns (§CRITICAL–HIGH; no new Redis structure this phase — proof in the plan §2).
  SKIPPED with proof: fastapi-patterns (no `api/` file in the design's §3 table), docker-*
  (no deploy/compose change), python-performance (no hot path — mirror volume is button-press
  scale by design), webapp/js/ios skills (no `webapp/` file), tighten-types/try-except
  (Execute-time audit skills per dev-plan §2). Full audit trail = plan §2. look-back:
  re-walked the File Map against the design table once more — redis-patterns was the only
  borderline row; recorded as a partial-with-proof rather than a silent skip.
- [x] Step 3: DONE — External-API ledger (plan §3): aiogram via GroupSender/Bot — verified at
  `group_sender.py:126-329` + `topic_service.py:50-115` (constructor/call/kwargs), errors per
  the in-repo catch sets, retry = session middleware only; Telegram photo-look constraints —
  EAFP contract carried from `_reupload_document_as_photo:640-675` (limit values not
  load-bearing); asyncpg — existing pool shapes (`lab_repo.closed_at:195` as the query
  template); MRZ stdlib — RUN probe at Plan: `verify_td3` on the C32 43-char line → all-False,
  the true 44-char line → all-True, and the 44-exact regex misses the 43-char line;
  `DocumentReaderService.read` signature verified at `:177`; mock-server coverage checked
  against the skill's supported list (no new Telegram method introduced). Catalog: ALL 8 dry
  card shards + `dry-registry.md` + 4 symbol shards (potential/lab/doctor/libs) read; reuse
  probe = the design's 2026-07-30 run (plan adds no concept beyond it); the FilePair
  dry-backlog row (backlog.md:110) folds into T1. Blast-greps run and recorded in the plan:
  note_uz tests (9 files), general-arm tests, confirm-machinery consumers (incl.
  `main.py:265`, mock drain `client.py:54,142`), `make_async_container` sites (54),
  `LabDispatcher.deliver` callers (incl. `relay_executor.py:293` send_id=None), brain
  drift-lock pins (`test_brain_rules_drift.py:33`), migration count
  (`test_migrate_fresh_db.py:77` `applied == 49`). look-back: the deliver-caller grep was the
  catch — without it the T18 port narrowing would have broken doctor→lab relays red at
  Execute.
- [x] Step 4: DONE — design completeness re-review: 4 precision findings folded into the
  plan's Clarify log (confirm_turn stays for the doctor press path · the mirror must hook all
  3 candidate_events write paths · the MRZ candidate scan must be looser than the 44-exact
  regex · the drift-lock FACTS pin re-shapes with the brain delta); none contradicts the
  design — no return-to-Design; the owner was asked NOTHING (Plan-stage rule). look-back:
  re-ran the decision-reversal sweep the design's own self-review recommended (grep every
  mention of the old FACTS contract) — that is what surfaced the drift-lock pin.
- [x] Step 5: DONE — plan written to
  `docs/development/plans/2026-07-30-conveyor-2-fix-3-plan.md`: 21 tasks, dependency graph
  with the T9 checkpoint (two Execute sessions per the LOCKED decision), per-task
  files/interfaces/TDD steps/DoD/risk, authored RU-UZ strings for items (c)/(t)/(r), the
  knowledge-sync task enumerates the harden-skill templates by name, spec-coverage map has no
  orphans. Superpowers `writing-plans` structure applied with the dev-plan §5 overrides (save
  path, no executor header, no end question). look-back: scanned for placeholder patterns
  («TBD», bare «add tests», «similar to») — none; the two unknown test homes carry exact
  locate commands instead of guessed paths.
- [x] Step 6: DONE — self-verify gate run item by item; `## Self-verify (gate — Plan)` block
  in the plan with every item PASS/N/A incl. the eight named gates; CROSS-REFS mechanically
  grepped after final numbering (21 task headings; every `T*`/`Task *`/`Clarify *` pointer
  resolves — command output in session). look-back: the one fix during the pass was
  tightening T12's header wording (the date leaves the bold header and rides the status line)
  so the executor cannot read it two ways.
- [x] Step 7: DONE — test scope pinned: full `pytest tests/` is the ONLY done/green command in
  every task (testing.md §1); narrowed paths appear only inside TDD inner loops. look-back:
  verified no task claims a subset run as its green evidence.
- [x] Step 8: DONE — this ledger; hand-off updated to `NEXT: Execute` with the Plan commit
  hash; backlog row synced; commits pre-authorized. selfheal journal: 0 observations this
  session (honest zero — no estate defect tripped; doors=closed respected, nothing repaired).
  look-back: confirmed the hand-off carries the four Plan-discovered gotchas verbatim so
  Execute never rediscovers them.
