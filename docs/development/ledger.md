# Ledger — lab-two-rooms · PLAN (2026-08-06)

Session model **Opus 5 (1M)** — matches the `agent-models.md` row «Plan / Execute (code against
ready decisions) → Opus 5 + xhigh»; the model check ran at session start and was said to the
owner in one line before working. Session ran in worktree `lab-two-rooms-design` (branch
`worktree-lab-two-rooms-design`, base master `97683d567`) — the design commits live here, not on
master. Subagents: **ZERO** (`process.md` hard boundary — Plan authors and self-reviews in main
context). Owner questions asked: **ZERO** (the Plan stage asks the owner nothing; the one
veto-candidate, the UZ chief-doctor tag word, is reported in chat as 🟡).

## Step ledger

- [x] Step 1 (Read everything, in full): DONE — design `2026-08-06-lab-two-rooms-design.md`
  (378 lines) · queue `2026-08-05-lab-acceptance-queue.md` §11–§16 (the decision rows, read
  whole) · `docs/system/apps/lab/general-board.md` (493) + `intake.md` (826) · the auto-loaded
  rules + `handlers-potential.md` (path-scoped, this phase touches `apps/potential/**` and
  `libs/flows/**`) · SOURCE read in full: `apps/lab/{config.py, providers/lab.py,
  repositories/lab_partners_repo.py, features/board/{__init__,handlers,render,card_ops,filters}.py,
  services/{send_service,board_service}.py, features/dialog/{__init__,handlers,runner}.py,
  providers/dialog.py}` · `libs/{middleware/feature/topic_group_guard.py, topics/topic_service.py,
  templates/topic_group.py, telegram/speech.py, providers/vision.py, vision/classifier.py,
  llm/gemini/client.py, models/enums.py}` · `main.py` lifespan + `_setup_webhook` ·
  `scheduled_jobs.py` lab arms · `lab_intake_service._sync_card`/`_recreate_card` ·
  `tests/mock_server/server.py` + `tests/mock_server/tests/test_api_parity_drift.py`.
  look-back: what did I re-check — the ONE thing I nearly took from the design without proof was
  the migration numbers; counting `db/migrations/call_bot/` showed 024–026 already taken (C1).
  What did I miss first time — I read the guard's `is_bot` branch and accepted the design's
  «echo is impossible» claim before noticing it covers `Message` only, not
  `MessageReactionUpdated` (C4). Both are now clarify rows, not executor traps.
- [x] Step 2 (Skill checklist + audit trail): DONE — READ IN FULL: `python-idioms` ·
  `error-handling-patterns` · `structured-logging` · `python-testing-strategies` (the four
  always-read) + `python-layered-architecture` · `python-design-patterns` ·
  `async-python-patterns` · `telegram-features` · `postgres-patterns` · `redis-patterns` ·
  `docker-patterns` · `test-quality` · `mock-telegram-server` (file-map + topic matches).
  SKIPPED with proof, each recorded in the plan §1: `fastapi-patterns` (no route added) ·
  `python-performance` (no hot path — the mirror is I/O-bound behind a 20/min pacer) ·
  `docker-networking-images` (no new topology, no third-party image) · the six webapp skills
  (no webapp file touched) · `tighten-types` / `try-except` (Execute-time audit skills).
  look-back: I first recorded `mock-telegram-server` as MISSING after `cat`-ing the PROJECT
  skills path; the self-verify pass caught it, `ls ~/.claude/skills/` proved it exists, and both
  the audit line and the (bogus) estate-defect proposal were corrected. Habit taken: a
  «file absent» claim is only true after checking the path the loader actually uses.
- [x] Step 3 (Best solution + codebase study + External-API ledger): DONE — deps verified, each
  with its source: **aiogram 3.29.1 / Bot API 10.1** (installed package — `ChatPermissions` 16
  fields, `ChatAdministratorRights` 17, `SetChatMemberTag` EXISTS, `SetMessageReaction`,
  `Approve/DeclineChatJoinRequest`, `CreateChatInviteLink`, `SetChatPermissions`,
  `MessageReactionUpdated`, `ChatJoinRequest`, the `message_reaction`/`chat_join_request`
  observers, and a probe of `resolve_used_update_types()` proving it returns only REGISTERED
  types) · **Telegram Bot API `setWebhook`** (core.telegram.org, fetched live — the default
  excludes `chat_member`/`message_reaction`/`message_reaction_count`, a list REPLACES, and
  `message_reaction` needs bot-admin + explicit opt-in) · **PyroTGFork** (PyPI JSON + docs,
  fetched live — 2.2.24 newest, `requires_python>=3.9`, 2.2.19/2.2.20 yanked, `Client` kwargs,
  `invoke()` for raw TL, `create_supergroup`/`promote_chat_member`/`set_chat_permissions`/
  `create_chat_invite_link`/`set_chat_title`/`set_chat_photo`, `DeletedMessagesHandler` +
  `RawUpdateHandler`) · **google-genai** (the whole surface proven against the in-repo consumer
  `libs/vision/classifier.py`: client build, `aio.models.generate_content`, `errors.APIError`,
  SDK-native `HttpRetryOptions`, `usage_metadata` → `usage_to_cost`) · **asyncpg/Postgres**
  (migration count + the fresh-DB pin read from source) · **the mock server** (route map read
  from `server.py`, the parity regex read from its drift-lock). Reuse: all 11 `dry` card shards
  + `SKILL.md` read, symbol shards grepped, and the reuse probe RE-RUN with the plan's own
  concept list — pasted into plan §3. THREE facts carry the explicit «unverifiable-at-Plan»
  flag with the probe that settles each (plan §2 row 3).
  look-back: what did I call — everything a task names. What did I miss — the first pass took
  the design's «Gemini 3.5 Flash» on faith; checking `libs/core/config.py` proved
  `gemini_flash_model` already holds exactly that string, so the plan reuses the setting instead
  of hardcoding a model name. Time leak: two doc pages 404'd before I found the handler index —
  fetching the index FIRST is cheaper than guessing deep-links.
- [x] Step 4 (Re-review the design for completeness): DONE — 18 clarify rows, every one closed
  in-plan. The four that changed the executable shape: C1 (migration numbers 024–026 are TAKEN →
  027–029 + the fresh-DB count 56→59), C4 (the reaction echo the design's `is_bot` claim does not
  cover), C6 (bot-authored room texts were unspecified — now «both rooms, always», Claude's
  sentence translated for the twin), C7 (a reschedule reuses surfaces, so `room_send_surfaces`
  rows must be TRANSFERRED between sends in one transaction). C5 replaced an ambiguous
  high-level handler with the raw update whose field set is documented. NOTHING was left for the
  executor to guess and no design decision was re-opened.
  look-back: I checked whether any finding was big enough to send the design back — none is: all
  four are gaps INSIDE decided architecture, not wrong architecture. C8 (one UZ tag word the
  owner never said) is the only place I chose wording; it is flagged 🟡 rather than invented
  silently.
- [x] Step 5 (Write the plan): DONE — `docs/development/plans/2026-08-06-lab-two-rooms-plan.md`,
  1585 lines: context briefing · skill audit trail · the External-API ledger · the reuse ledger ·
  norms & safeguards · an 18-row clarify log · a task graph of 33 tasks over S0–S6 · per-task
  files/interfaces/TDD/DoD/rollback · the knowledge-sync task naming its templates per file · the
  spec-coverage map · the RED-fixture evidence · the PATH-PIN list.
  look-back: the shape I re-checked twice is the knowledge-sync task — the skill's own proven
  failure (`3bce22c0`: «sync the docs» with no template named) is exactly what a tired executor
  reproduces, so T31 is a TABLE of file → template → content.
- [x] Step 6 (Self-verify gate): DONE — 17 items, all PASS or N/A, including the eight named
  gates (OBSERVABILITY · ERROR-SURFACING · GROUND-TRUTH · CROSS-REFS · RED-FIXTURES · PATH-PIN ·
  BLAST-GREP · REUSE-CATALOG). Findings FIXED during the pass, not left as notes: the stale
  `C13`→`C12` pointer; the `force_uz()` count (the plan said «eight» from the queue, the tree has
  31 — corrected with the measurement); the missing daemon error-topic attachment (it runs
  OUTSIDE the bot process, so nothing forwards for it — now a T3 requirement); the missing
  T9→T16 and T7/T11→T15 dependency edges; T0 missing from the coverage map; and the
  `mock-telegram-server` mis-read from Step 2.
  look-back: the gate earned its cost — six real defects, four of which would have cost an
  Execute stop. What I did twice: reading the guard file (once for access, once for the echo
  question) — a single targeted read with both questions in mind would have been cheaper.
- [x] Step 7 (Test scope): DONE — `uv run pytest tests/` is the one canonical command, stated as
  the per-task run-command norm in plan §6 (narrowing to a subdir is allowed only inside the
  edit-run loop; every done/green claim runs the full suite). No enumerated subset appears
  anywhere in the plan. look-back: re-checked that no task body smuggles a narrower command as
  «the» command — none does.
- [x] Step 8 (Finish): DONE — this ledger, the hand-off updated to `NEXT: Execute` via
  `dev-hand-off`, the backlog row synced, and one commit carrying all of it. No push, no deploy
  (owner's ask only). look-back: the hand-off's GOTCHAS keep the four Plan-born corrections
  (C1/C4/C6/C7) at the top, because a fresh Execute session reads the hand-off before the plan.
