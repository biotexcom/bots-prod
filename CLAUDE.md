# Call Bot

## Structured logging (MANDATORY)
Every new or changed code MUST have `structlog` logging. No code without logs. See `.claude/rules/logging.md` for patterns.

## Python 3.13+
Uses **Python 3.13+**. Use modern syntax: `X | None` instead of `Optional[X]`, `list[int]` instead of `List[int]`, PEP 695 generics (`class Foo[T]:`), `TypeIs`, `ReadOnly`, `type` statement.

## Environment files
- **`.env`** — mirrors production server. Same values as AWS. NOT for local development
- **`.env.test`** — local dev/test config (local Postgres, local Redis). Loaded when `ENV=test`
- **`.env.example`** — template committed to git

## Architecture Plan
Phase tracker: `.claude/rules/development-plan.md`.
Implementation plans: `docs/plans/YYYY-MM-DD-<feature-name>.md` — write before each phase.

## Development workflow (MANDATORY)
1. **Brainstorm** — `superpowers:brainstorming` when task is unclear or involves architecture
2. **Plan** — `superpowers:writing-plans` for implementation plan with TDD steps
3. **Review plan** — read global skills one by one **in main context** (no subagents), check plan against each (see `development-plan.md` section 2)
4. **Execute** — implement tasks from plan directly in main context. **No subagents for plan writing or execution** — they lose context, summarize instead of reading, and skip details
5. **Post-work** — mandatory sequence below (section "Post-work command sequence")

## Post-work command sequence — STRICTLY SEQUENTIAL

**Full cycle** — after each development phase. Run each command in the exact numbered order. Finish the previous command + fix its findings BEFORE starting the next one. No parallel execution of the numbered steps themselves.

**Subagent rule:** steps 1, 2, 3, 5, 6 MUST run in the main context — NO subagent delegation (they summarize and lose details). Step 4 is the **ONLY exception** — subagents are **REQUIRED** there, because review needs independent evaluation; the main context cannot give a fresh look at code it just wrote (confirmation bias):
1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues — main context only — THEN proceed to (2)
2. `/test-quality` — hypothesis + manual mutation analysis, verify test quality — main context only — THEN proceed to (3)
3. `/audit` — audit: complexity, dead code, security, typing, error handling — main context only — THEN proceed to (4)
4. `/pr-review-toolkit:review-pr` — **subagents REQUIRED** (the only step where they're allowed). Review needs independent evaluation — fresh context catches the confirmation bias that the author cannot. Each agent does ONE pass (code-review / simplifier / silent-failure / type-design / comment / test-coverage). Parallel OK — they don't share state. If the tool is unavailable, fall back to manual 6-pass review in main context. Fix every finding — THEN proceed to (5)
5. `/commit` — commit the result — main context only — THEN proceed to (6)
6. `/progress` — update PROGRESS.md — main context only

Skipping steps is **not allowed**. Changing the order is **not allowed**. Running the numbered steps in parallel is **not allowed**. Using subagents in any step OTHER than step 4 is **not allowed**.
Note: `/test` (full suite) is NOT in the post-work chain — subagents run tests per task during execution. Full suite run manually before merge to main.

## Periodic optimization (after all development phases complete or before production deploy)
- `/perf` — Python performance: anti-patterns, data structures, caching, materialization
- `/db-audit` — Database: indexes, query patterns, schema types, N+1 detection
- `/e2e` — full-flow scenario tests for all features

## Code quality checks (run manually to audit entire project)
- `/patterns` — design pattern anti-patterns: God classes, unnecessary abstractions, SOLID violations
- `/idioms` — Python idioms: non-idiomatic code, anti-patterns, missing modern Python 3.13+ features
- `/mock-sync` — verify mock_server matches current aiogram + Telegram Bot API, fix gaps, write tests

## Test execution
**Test suite:** `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15 sec). Full suite `pytest tests/` identical (single-bot codebase after S4c).
Tests run in parallel via `pytest-xdist` (`-n auto --dist loadgroup` in pyproject.toml).
- **DB tests** must be marked `pytestmark = pytest.mark.xdist_group("call_bot_db")` at module level (potential/call_bot share the same DB schema — single worker avoids cleanup conflicts)
- **All other tests** run in parallel across workers automatically
- When adding new test files that use real asyncpg (`test_pool` fixture), always add the `xdist_group("call_bot_db")` marker
- mutmut is NOT used (broken on Python 3.13) — use manual mutation analysis instead

## Potential pipeline package (Phase S1b+)
Separate top-level package `potential/` alongside `call_bot/`. Handles the Потенциальные workflow for trainees. Architecture: `docs/potential/architecture.md`. Business specs: `docs/potential/*.md`.
- **S5c DONE (2026-04-24):** S5b's `ReplyKeyboardMarkup` replaced by an inline-tab anchor message above the main message (Bot API 9.4 colored buttons, `style="success"` active / `style="primary"` inactive). Single `TabSwitch` callback handler routes both targets via `TabRenderCoordinator` (REQUEST scope, 7 deps — Facade per S5c plan §Layered). `/start` batch-deletes every previously-tracked bot message via `bot.delete_messages` chunks of 100 (`RedisTraineeSession.cleanup_msg_ids` LIST), then re-installs anchor + main; one-shot legacy drain + `ReplyKeyboardRemove` wipe handle S5b → S5c migration (PM-S5c-3). Already-active tab tap shows bilingual toast `Эта вкладка уже активна` / `Bu tab allaqachon faol`.
- **S5b DONE (2026-04-23):** forum-topics removed; single private DM. One main message per chat identified by `main_msg_id` on `RedisTraineeSession`. Webhooks write `RedisCallState` unconditionally and render only when `active_tab == "obzvon"` AND `current_contact_id == webhook.contact_id`. Onboarding cascade removed; `/start` renders the batch list directly.
- **S6 DONE (2026-04-25):** Track C ("Другое") + финализация (программа/не попала/архив/возврат). 4 новых сервиса (`OtherService`/`FinaleService`/`ArchiveService`/`ReturnToQueueService`), 2 pure-функции (`compute_track_c`, `compute_finale_preconditions` → `FinalePreconditions` dataclass, met=False при ANY финализационном событии). Архитектура архива: тот же `id` живёт в `contacts` ↔ `contacts_trash` (миграция 005 — drop CASCADE + contacts_trash.id preserve + assign_batch NOT EXISTS финализационных событий). Все sub-card CallbackData (`PeriodSub`/`TrackBSub`/`TrackCSub`/`FinalSub`) теперь несут `contact_id` (фикс KeyError после fresh SAVE). DB-level dedup финализации через partial UNIQUE indexes (joined_program + archived). `remove_contact_from_all_batches` сканирует оба keyspace при возврате в обзвон. Подробности — `docs/plans/2026-04-24-phase-s6.md` + `docs/potential/architecture.md §17`.
- **S7 DONE (2026-04-26):** History sub-card (chronological events + per-trainee session separators + ← ты marker + truncation @3500 chars; `[📜 История]` button red via `style="danger"` when empty); 10-category filter system (live `FilterCountsService.compute_counts` 2-query budget — `get_active_ids` + `get_batch_for_contacts`; in-process fold; `matches_filter` pure dispatch); colored 2x5 menu (`PotFilterMeta` prefix `flm:` disjoint from `PotCard`; `PotFilterPick` prefix `flt:`); list header `(matched/total • Фильтр: label)`; page-clamp on filter shrink (PM-S7-3); S6 follow-ups: UniqueViolation→FinaleWriteError translation, 12 `original_lang: str → Literal["ru","uz"]` Protocol tightenings, 3 dispatcher safe_fetch_card wraps. New services: `FilterCountsService`, `HistoryService` (facade over `CardFetcher` + `ManagerListReader.get_all` — PM-S7-12: history outlives `is_active=false`). `HistoryFetcher` + `FilterCountsReader` Protocols. Подробности — `docs/plans/2026-04-26-phase-s7.md`.
- **S8 DONE (2026-04-26):** E2E QA automation via `mock_server`. Mock_server upgrade — 4 validators (`callback_data ≤ 64 UTF-8 bytes`, `text ≤ 4096`, `caption ≤ 1024`, `parse_mode=HTML` allowlist) + `BotProfile` per-language storage for `setMyName/Description/ShortDescription` + paired `getMy*` readers + `sendChatAction`. Validator returns translate to `TelegramBadRequest` via aiogram's session — catches the false-green class PM-S8-1 mitigates. 12 helper-functions (`assert_button_style`, `assert_inline_keyboard_grid`, `assert_message_html_bold`, `seed_fsm_state`, etc.) with positive + negative meta-tests. `e2e_bot` fixture in `tests/potential/scenarios/conftest.py` boots production `create_dp(storage)` against `MockTelegramBot`; `_S8TestProvider` overrides ONLY external boundaries (Pool/Bot/Redis/Storage/Settings/LLM/httpx). 30 scenario tests across blocks 1.A-1.H + source-grep drift-lock for the 21 `FlowStepAction.CANCEL` registrations. Hybrid bug-tracking: `docs/plans/BUGS-FOUND-IN-S8.md` with `bug-S8-01` (ContentFilterMiddleware blocks text in `VerdictTreatmentSG.waiting_input` — xfailed strict). Test-suite count 2065 → 2250 (+185 net, plus 1 xfailed). `fakeredis[lua]` added (RedisEventIsolation needs `EVALSHA`); `aiogram>=3.27.0` (Bot API 9.6 types); `pytest-timeout` for per-test budget. Manual click-testing now optional pre-deploy sanity check. Подробности — `docs/plans/2026-04-26-phase-s8.md`.
- **S9 DONE (2026-04-27):** `ContentFilterMiddleware` refactored to single global instance attached to `dp.message.outer_middleware` (NOT `dp.update.outer_middleware` — that level sees `event=Update`, not `Message`; verified against `telegram-features` SKILL §"The middleware vs filter hierarchy"). `LangMiddleware` and aiogram's built-in `FSMContextMiddleware` both live on `dp.update.outer_middleware` and run before event-type dispatch, so `_lang_var` and `data["state"]` are ready when our middleware fires. Command bypass: messages whose text/caption starts with `/` always reach handlers (preserves `/start` onboarding). Feature `register_all(parent, content_mw)` registers `<state, ContentRule>` pairs at startup; `register()` raises `ValueError` on conflict. Closes `bug-S8-01` (text in `VerdictTreatmentSG.waiting_input` no longer swallowed by the trainee block-all middleware). 24 state→rule registrations across 12 text-input `StatesGroup`s in the potential pipeline; trainee surface registers zero (callback-only). Drift-lock test `tests/libs/middleware/test_content_filter_drift.py` walks every SG subclass and asserts each `waiting_input` / `waiting_manual` State is registered. `discover_routers` generalized to pass kwargs by parameter name. Architectural deviation from canonical aiogram per-router pattern documented in `docs/potential/architecture.md §19` + `.claude/rules/middleware.md §15`. Подробности — `docs/plans/2026-04-27-phase-s9.md`.
- **S10 DONE (2026-04-28):** PotCard dispatch reads `contact_id` from `RedisPotentialSession.opened_contact_id` (already persisted on `PotListOpen` since S2) instead of FSM. Closes the pre-existing "Сессия истекла" cliff that fired on every main-card action button after a compound-flow `state.clear()` (verdict_treatment / verdict_rejected / treatment_cancel / treatment_prolong / archive / return-to-queue / 6 date pickers). 7 reader sites refactored: `handlers/card.py` (3), `track_a/dispatcher.py`, `track_b/dispatcher.py`, `track_c/dispatcher.py`, `handlers/history.py` (2). FSM stays the per-flow scratch — flow ENTRY handlers still `state.update_data(contact_id=…)`; flow internals (date-picker SAVE, text-input LLM SAVE) consume FSM as before. Spec's proposed dedicated accessor methods (`get_/set_/clear_current_contact_id`) DROPPED per YAGNI: the field already existed and `save_ui_state(...)` is the only writer in every callsite. Drift-lock test `tests/potential/features/potential_pipeline/handlers/test_card_no_fsm_read.py` source-greps the 5 dispatch files for `state.get_data()` / `*.get("contact_id")` / `*["contact_id"]` (must be 0). E2E regression `tests/potential/scenarios/test_card_actions_after_save.py` asserts `📜 История` works after a simulated FSM clear. New repository tests cover lifecycle (`set → get → clear`), per-trainee isolation, and TTL constant (30 days, well above 7-day floor from S9 persistent rule). Подробности — `docs/plans/2026-04-27-phase-s10.md`; architecture §20 + handlers.md §38.
- **Mandatory for every phase:** bilingual UI via `libs.i18n._t(ru, uz)` for every trainee-facing string. Hardcoded Russian forbidden except persisted enum values (PM-1), log event names, exception messages, code comments. See `docs/potential/architecture.md §0` and `.claude/rules/templates.md §11`.

## Git workflow
- **`master`** — development branch. All work happens here
- **`main`** — production branch. Deploy via `git merge master` into `main` then push
- Never commit directly to `main`. Always develop on `master`, merge to `main` when ready to deploy
- No feature branches. Rollback via `git revert` or `git reset` by commit hash

## Markdown formatting in rules/progress
No blank lines between items in `.claude/rules/*.md`, `PROGRESS.md`. Only exception: one blank line before a markdown table (required for rendering) and before new section headers. Every blank line wastes context tokens.
