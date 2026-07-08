# Step ledger — conveyor-1-fix-2a (Plan session, 2026-07-08)

Prior ledgers (this phase's Design; earlier phases) are in `git log`. This session:
`dev-plan` §1–§8 over the fix-2a slice.

## Step ledger
- [x] Step 1 (Read everything): DONE — read in full: the design doc, hand-off, `CLAUDE.md`,
  `process.md`, and the touched code — `render.py`, `intake_render.py`, `board_service.py`,
  `send_service.py`, `board/handlers.py`, `templates.py`, `libs/topics/topic_service.py`,
  `libs/telegram/group_sender.py`, `libs/telegram/markdown_html.py`, `config.py`,
  `topic_sweep_source.py`, `dialog/handlers.py`, `lab_intake_service.py`, `mcp_producer_tools.py`,
  `tests/mock_server/methods/forum.py`.
- [x] Step 2 (Skills + audit): DONE — READ: `telegram-features` (forum-topics.md — General=thread 1,
  editGeneralForumTopic rename-only), `mock-telegram-server` (editGeneralForumTopic gap),
  `async-python-patterns` (strong-ref f&f, asyncio.Lock), project rules `error-handling`/`logging`/
  `testing` (in-context, authoritative). SKIP: `python-idioms` (no new idiom surface),
  `layered-architecture`/`design-patterns` (no new layer/abstraction — card_ops = thin render fns),
  `postgres`/`redis`/`fastapi` (no migration/SQL/route/new key), `test-quality` (thin render/handler).
- [x] Step 3 (Reuse + External-API ledger): DONE — deps verified: aiogram 3.29.1 +
  `Bot.edit_general_forum_topic` (hasattr probe); General thread=1 + editGeneralForumTopic
  rename-only (forum-topics.md:37,41); editForumTopic icon omit-to-keep (forum-topics.md:29); topic
  error strings (forum-topics.md:189-194); mock gap editGeneralForumTopic (grep server.py);
  **context7 sweep** of aiogram exception tree (`/websites/aiogram_dev_en` — errors.html +
  check_response) confirms `_EDIT_ERRORS`/eager-block catches are the correct current classes and
  RetryAfter is absorbed by GroupSender (defensive-only in the eager block). Reuse
  strategy: merge 3 card-edit dups + 2 card-post blocks → `card_ops.py`; reuse
  `ensure_personal_topic`/`_mavzu_btn`/`_INTAKE_TASKS`/`md_to_telegram_html`/`snapshot.collected`/
  `on_stage`; generalize `STATUS_GLYPH`→`status_glyph(status,collected)`; rewrite orphaned
  `bootstrap_board` (hide+create → editGeneralForumTopic).
- [x] Step 4 (Re-review design completeness): DONE — clarify log C1–C11 closes every open mechanic
  (General thread id, degrade-HTML, board-topic retirement, general-dialog key, guard interplay,
  pool determinism, debounce window). No design gap → no return-to-Design.
- [x] Step 5 (Write plan): DONE — `docs/development/plans/2026-07-08-conveyor-1-fix-2a-plan.md`
  (context briefing + skill audit + External-API ledger + norms + clarify log + 15-task graph +
  per-task TDD/DoD/risk + spec-coverage map).
- [x] Step 6 (Self-verify): DONE — `## Self-verify (gate — Plan)` block present, all 15 items PASS
  (incl. the 7 named gates OBSERVABILITY/ERROR-SURFACING/GROUND-TRUTH/CROSS-REFS/RED-FIXTURES/
  PATH-PIN/BLAST-GREP). RED-FIXTURES probed against live code this session.
- [x] Step 7 (Test scope): DONE — fast subset `pytest tests/apps/lab/ tests/libs/ tests/mock_server/`
  named per task; full `pytest tests/` for the cross-cutting mock-parity.
- [x] Step 8 (Finish): DONE — ledger (this file) + hand-off (`NEXT: Execute`) + backlog row updated;
  committed (pre-authorized).
