# Ledger — conveyor-2-group-engine (ф5а) DESIGN session 2026-07-14

Deliverable: `docs/development/plans/2026-07-14-conveyor-2-group-engine-design.md`.
Delegated session (owner: «you know better what to do in this design») — every autonomous decision
is numbered D1–D6 in the doc's §2 so the owner can veto by number; deviations from seeded options
are flagged in the hand-off's «⚠️ Owner — proposals».

## Step ledger
- [x] Step 1 (Triage): DONE — NON-TRIVIAL (a concurrency subsystem retrofitted onto two live group
  surfaces sharing one engine with a third DM surface) → full chain.
- [x] Step 2 (Appetite): DONE — one working day; Discover held to it (no web fan-out needed, see
  Step 3).
- [x] Step 3 (Discover): DONE.
  · Local reads IN FULL: parent §4.18/§4.5/§4.23-A + §5 grill · `docs/system/apps/doctor/verdict.md`
    · `apps/doctor/features/dialog/handlers.py` · `libs/flows/brain_dialog.py` (676 lines)
    · `apps/lab/features/dialog/handlers.py` · `apps/potential/services/doctor_dispatch.py`
    · `apps/doctor/services/{dialog_service,speakers,verdict_rights}.py` · `apps/doctor/config.py`
    · `main.py` · `libs/llm/engine/{claude_runner,claude_process_manager (209–368),
    redis_session_store,normalizer_surface}.py` · `libs/llm/mcp/registry.py` ·
    `libs/middleware/dialog/content_filter.py` · providers (doctor operator, lab dialog) ·
    `apps/lab/features/board/handlers.py::on_premature_file` + `intake_batch.py` ·
    `libs/api/routes/telegram.py` · `scheduled_jobs.py` cadences · migrations dirs.
  · External-dependency checks (authoritative source = the INSTALLED aiogram package, never
    memory): `FSMStrategy.CHAT_TOPIC` exists and maps `(chat, chat, thread)`; DM keys identical to
    USER_IN_TOPIC because chat_id==user_id in private (`aiogram/fsm/strategy.py::apply_strategy`);
    `events_isolation` locks on the strategy-derived key (`aiogram/fsm/middleware.py:41`);
    `DEFAULT_REDIS_LOCK_KWARGS = {"timeout": 60}` (`aiogram/fsm/storage/redis.py:22`). No web/API
    bet in this phase → no research agents launched and no `others/` spike owed (nothing external
    is load-bearing beyond aiogram, which is verifiable at installed source; this line is the
    mandated skip statement).
  · KEY facts re-verified at file:line before entering the doc: content filter skips groups
    (`content_filter.py:88`) · group text during `normalizing` silently drops (StateFilter shape
    `handlers.py:141` + catch-all `:152`) · session key = `target.chat_id`
    (`brain_dialog.py::_turn_task_body` → `claude_runner.py::run_once` → `send(telegram_id=…)` →
    pointer keying in `redis_session_store.py`) · doctor `session_store=None`
    (`apps/doctor/providers/operator.py`) · `_already_sent` unlocked SELECT
    (`doctor_dispatch.py:213`) · manual `StorageKey` precedent
    (`ad_telegram/features/intake/handlers.py:138`) · main.py violations measured live (`ruff
    check main.py --select C901,PLR0912,PLR0915` → exactly the 3 seeded findings) · the 7 unmarked
    scenario modules enumerated by grep at HEAD (the seed said 6 — count corrected with evidence).
  · **Reuse verdict:** extend `libs.flows.brain_dialog` + compose `libs.telegram.group_sender` /
    `libs.llm.engine.redis_session_store` / `libs.llm.engine.claude_runner` / `libs.llm.mcp.registry`;
    build new `libs/flows/topic_turns.py` (no catalog neighbour — probe report pasted in the doc's
    «New components/concepts»; `apps.lab.features.board.intake_batch` deliberately NOT merged —
    wrong-abstraction tripwire + extraction floor, verdict recorded for the new card). Probe run:
    `uv run python -m tooling.dry.probe.reuse_probe "topic turn queue, …" --area libs/flows …` →
    772 generic raw matches, 0 duplicate families in area. All dry card shards + registry read.
- [x] Step 4 (Define): DONE — doc §1 (context · drivers · success criteria · out-of-scope), MADR
  shape.
- [x] Step 5 (Clarify): DONE — resolved autonomously under the owner's delegation; every
  resolution is a numbered decision (D1–D6) or a §4 literal (constants, formats, event names); the
  two owner-visible deviations (D3 mechanism, D5 rights semantics) are flagged for veto in the
  hand-off's proposals block instead of a blocking question.
- [x] Step 6 (Brainstorm): DONE — `superpowers:brainstorming` invoked for the solution discipline;
  3 options generated per core mechanism (re-key: global strategy / manual FSMContext / state out
  of FSM · FIFO: Redis queue+conductor / events_isolation / DB journal · dispatch lock: asyncio /
  advisory / claim row).
- [x] Step 7 (Decide): DONE — two weighted matrices (doc §2 D1 + D3; weights set before scoring,
  sensitivity stated); the remaining calls are single-dominant-criterion decisions with the reason
  in D2/D4/D5/D6.
- [x] Step 8 (Grill): DONE — `pre-mortem` invoked in design-grill mode (its AskUserQuestion/output
  ritual skipped per dev-design §8); doc §5: 6 pre-mortem causes + 2 red-team items + inversion
  sweep + prerequisite feasibility; the peek-then-commit durability contract and the rebuild-streak
  cap were BORN in the grill and folded back into §4.2.
- [x] Step 9 (Write the design doc): DONE —
  `docs/development/plans/2026-07-14-conveyor-2-group-engine-design.md`: numbered §1–§7 + «New
  components/concepts», 13-change §3 table, spec/brain sync plan (§4.13).
- [x] Step 10 (Self-review): DONE — doc §6 (contradictions · duplication · ambiguity · scope ≤16
  with the named cut line · outcome coverage of every carried finding · no unproven load-bearing
  assumption).
- [x] Step 11 (Finish): DONE — this ledger; hand-off updated (Design ticked with the work-commit
  hash, re-aimed at Plan) + backlog row synced + «⚠️ Owner — proposals» carries the veto list;
  owner review of the doc happens asynchronously (delegated session) — flagged under the
  hand-off's NOT DONE, veto-by-number. Two rows appended to
  `docs/development/process-observations.md` (stated in the hand-off). Commits pathspec-scoped IN
  THE COMMIT COMMAND (the dry gate auto-stages its artifacts, so the index is not a reliable proxy
  — ф5's own observation applied); the parallel session's dirty files (`tooling/dry/probe/kpi.json`,
  `2026-07-10-dry-4-research-brief.md`) never named in any pathspec.

## Live defects found during Discover (reported, fix designed — doc §1/§4.4)
1. Group-dialog Claude session keyed by the GROUP chat id while cleanup clears `dialog_key` — lab
   cross-topic session contamination + dead `clear_memory`/`stop`.
2. Doctor surface memory-less + process-per-question ⇒ no multi-turn context through the real
   wiring (invisible to E2E-with-mocked-manager and to direct brain probes).
