тепекакикак# Development Plan
All content in this file MUST be in English.
## 1. Rules
### 1.1 Spec files = business logic (MANDATORY)
Files in `docs/call/`, `docs/selection/`, `docs/visa/` describe **business logic**, not code. Single source of truth for business rules (button texts, colors, statuses, timers, streak thresholds, disposition effects, events payloads, card modes).
- **After every phase:** update specs to match implementation. Delete outdated, add new behavior
- **In every phase plan:** last task MUST list which `docs/*/` files to create, update, merge, or delete
- A phase is NOT complete until specs match the code
- **Specs must cover 100% of business logic** — every button, text, state, event payload, transition. If a behavior is in code but not in specs — spec is wrong, fix it. If a spec describes a behavior that's not in code — code is wrong, fix it.
- **Spec consolidation is valid:** if implementation proves two spec files overlap — merge. If a file grew too big — split. Goal is clarity, not preserving original file set.
### 1.2 Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes.
### 1.3 Language (MANDATORY)
All rules, plans, phase descriptions, and comments in this file — English only.
## 2. Plan writing
### 2.1 Skill checklist BEFORE writing plan
Read each global skill **in full** (SKILL.md + all references/), ONE BY ONE, **in the main context** using Read tool. After reading each — check the plan idea against it. Then move to next skill. 1M context fits everything. Skipping is **not allowed**. **Never delegate skill reading to subagents** — subagents summarize and lose details. You must read every file yourself.
Skills to read before writing:
1. `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no God classes
2. `~/.claude/skills/python-performance/SKILL.md` — data structures, no O(n²), caching
3. `~/.claude/skills/postgres-patterns/SKILL.md` — asyncpg CRUD, Pool DI, indexes, data types, N+1, batch inserts, Docker Postgres, testing
4. `~/.claude/skills/python-layered-architecture/SKILL.md` — layers, imports direction, placement
5. `~/.claude/skills/python-idioms/SKILL.md` — anti-patterns, modern syntax
6. `~/.claude/skills/async-python-patterns/SKILL.md` — fire-and-forget, blocking, cancellation
7. `~/.claude/skills/error-handling-patterns/SKILL.md` — bare except, swallowed errors
8. `~/.claude/skills/fastapi-patterns/SKILL.md` — DishkaRoute, FromDishka, response_model+from_attributes, auth via dishka_container, error codes
9. `~/.claude/skills/docker-patterns/SKILL.md` — Dockerfile, compose, volumes, lifecycle, logging, security hardening, multi-stage builds
10. `~/.claude/skills/docker-networking-images/SKILL.md` — bridge/host networks, DNS, healthchecks, ready-to-use compose snippets (postgres, redis, caddy)
11. `~/.claude/skills/redis-patterns/SKILL.md` — redis-py async, data structures, caching, error handling, Docker Redis, testing
12. `~/.claude/skills/telegram-features/SKILL.md` — Bot API 7.0–9.6 + aiogram 3.x: handlers, middleware vs filter order, FSM strategies, keyboards (colored buttons 9.4), forum topics (private chats 9.3/9.4), callback_data 64-byte limit, `sendMessageDraft` streaming (9.5), error matrix (`TelegramBadRequest`/`TelegramNotFound`/`TelegramForbiddenError`/`TelegramRetryAfter`), webhook setup (secret_token, allowed_updates opt-in), Mini App initData HMAC, rate limits, version gates, alt libs (Hydrogram for file >20MB). Also 22 references/ for deep dives (forum-topics, text-streaming, mini-apps, error-handling, webhooks, etc.)
### 2.2 Plan review AFTER writing, BEFORE implementation
Read remaining skills one by one **in the main context** (no subagents). After each — re-check the plan, report issues, fix:
1. `~/.claude/skills/structured-logging/SKILL.md` — log levels, PII, event names
2. `~/.claude/skills/tighten-types/SKILL.md` — loose types, missing annotations
3. `~/.claude/skills/try-except/SKILL.md` — broad except, by-catch risk
4. `~/.claude/skills/pre-mortem/SKILL.md` — fragile spots, implicit assumptions
5. `~/.claude/skills/python-testing-strategies/SKILL.md` — missing test cases
6. `~/.claude/skills/test-quality/SKILL.md` — untested edge cases, mutation gaps
## 3. Workflow
### 3.1 Development cycle (MANDATORY)
1. **Brainstorm** — `superpowers:brainstorming` when task is unclear or involves architecture
2. **Plan** — `superpowers:writing-plans` for implementation plan with TDD steps
3. **Review plan** — read skills per 2.1 and 2.2 above
4. **Execute** — implement tasks from plan directly in main context. No subagents for plan writing or execution — they lose context and skip details. Read the plan, execute step by step, run tests after each task
5. **Post-work** — mandatory sequence below
6. **/clear** between phases — previous phase context is noise
### 3.1a Git workflow (MANDATORY)
- **`master`** — development branch. All work happens here
- **`main`** — production branch. Deploy via `git merge master` into `main` then push
- Never commit directly to `main`. Always develop on `master`, merge to `main` when ready to deploy
### 3.1b Test scope (MANDATORY)
- **call_bot work:** `pytest tests/call_bot/ tests/libs/` (~15s). Never run visa_bot tests during call_bot development
- **visa_bot work:** `pytest tests/visa_bot/ tests/libs/`
- **Full suite (before merge to main only):** `pytest tests/`
### 3.2 Post-work sequence (MANDATORY — never skip, never reorder)
1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test-quality` — hypothesis + manual mutation analysis
3. `/audit` — complexity, dead code, security, typing, error handling
4. `/pr-review-toolkit:review-pr` — multi-agent diff review
5. `/commit` — commit the result
6. `/progress` — update PROGRESS.md
## 4. Pending phases
### call_bot
Completed: Phases 17–86 (edit-only message updates, commits ccb57e8..dd43fff), 77c. See `git log --oneline` + `docs/plans/` + `PROGRESS.md`.
#### Phase 86: Remove edit_or_send fallback — edit-only message updates ✅ DONE (dd43fff)
**Problem:** `_edit_or_send` in `render_card.py` falls back to `delete + send_message` when `edit_message_text` fails. The new message ID replaces the old one in Redis, but the old message may not get deleted. Result: orphan messages accumulate in chat, `/start` can't delete them (ID lost).
**Solution:** Remove the fallback. Keep only `edit_message_text`. If edit fails — log and return. No new messages created, no IDs lost, `/start` deletes everything reliably. Rename `_edit_or_send` → `_edit_message` (name must match actual behavior after fallback removal). Drop `session` parameter from the entire render chain (`_edit_message`, `render_card`, `render_batch_list`, `fire_and_forget_render`, `fire_and_forget_batch_render`) — it was only used to persist the new message ID after the send fallback.
**Error handling table** (all cases for `edit_message_text`):
| Error text | aiogram exception | Log level | When | Action |
|---|---|---|---|---|
| `message is not modified` | `TelegramBadRequest` | `debug` | Text + keyboard unchanged | Return silently (no-op, not an error) |
| `message to edit not found` | `TelegramNotFound` | `warning` | User deleted the message | Return. User presses /start to get new message |
| `message can't be edited` | `TelegramBadRequest` | `warning` | Message too old or from another bot | Return. User presses /start |
| `MESSAGE_ID_INVALID` | `TelegramBadRequest` | `warning` | Invalid ID (Redis stale after restart) | Return. User presses /start |
| `bot was blocked by the user` | `TelegramForbiddenError` | `warning` | User blocked the bot | Return. Nothing to do |
Rationale for log levels: `debug` is filtered in prod and dev by default — "not modified" is a routine no-op (happens on duplicate refresh clicks) and must not reach the Telegram error topic via `TelegramErrorHandler`. `warning` stays below ERROR so it also does not spam the error topic, but is visible when troubleshooting.
1. **Rename + simplify `_edit_or_send()` → `_edit_message()` in `render_card.py`** — remove `delete_message` + `send_message` fallback block (~15 lines). New body: `try: await bot.edit_message_text(...)` → `except TelegramBadRequest as e: if "message is not modified" in str(e): logger.debug(...) else: logger.warning(...); return` → `except (TelegramNotFound, TelegramForbiddenError): logger.warning(...); return`. Remove unused imports (`contextlib`, `TelegramAPIError` if no longer used after cleanup).
2. **Drop `session` parameter from the render chain** — update signatures of `_edit_message` (remove), `render_card` (remove), `render_batch_list` in `call_bot/features/trainee/render_batch.py` (remove), `fire_and_forget_render` (remove), `fire_and_forget_batch_render` (remove). Update the import in `render_batch.py` (`from ... import _edit_or_send` → `from ... import _edit_message`). Update all call sites: trainee handlers in `call_bot/features/trainee/handlers/` (batch.py, card.py, start.py), webhook handlers in `call_bot/api/routes/call_end.py` and `call_answer.py`, any other caller touching these functions. Each call site stops injecting/passing `RedisTraineeSession` into render if it was only there for rendering.
3. **Update tests in `tests/call_bot/features/trainee/test_render.py`** — remove `test_not_modified_deletes_old_and_sends_new`, `test_message_deleted_sends_new`, `test_bad_request_other_sends_new`. Keep `test_edit_success` (update signature — no `session` arg). Add four new tests: `test_not_modified_returns_silently` (TelegramBadRequest "message is not modified" → debug log, no `send_message`, no `delete_message`), `test_not_found_returns_silently` (TelegramNotFound → warning, no resend), `test_bad_request_returns_silently` (TelegramBadRequest "message can't be edited" → warning, no resend), `test_forbidden_returns_silently` (TelegramForbiddenError → warning, no resend). Update any handler/render tests that constructed mocks with `session` param.
4. **Update specs and rules (MANDATORY — part of phase completion per rule 1.1)**
   - `docs/call/rules.md` — update the "Одно сообщение, много состояний" section. Current line: `_edit_or_send()` — edit; если не получилось — send новое, обновить `msg_id` в Redis` → new line describing edit-only behavior: `_edit_message()` — edit; при ошибке лог и return; новое сообщение не создаётся, потерянное msg_id восстанавливается через /start`.
   - `docs/call/trainee/call.md` — replace `Оба рендера безопасны — _edit_or_send graceful` with `Оба рендера безопасны — _edit_message игнорирует ошибки edit (сообщение удалено / бот заблокирован / контент не изменился)`.
   - `docs/call/trainee/onboarding.md` — verify /start behavior description still matches (message 3 edit → batch list); add note that if user deleted message 3 between onboarding and first action, `_edit_message` returns silently and user must /start again to recover.
   - `docs/call/trainee/batch-list.md` — verify no fallback mention; if card→batch edit fails now returns silently, document the recovery path (`/start`).
   - `.claude/rules/handlers.md` §15 — rewrite the "Edit-or-send fallback" entry: replace with "Edit-only: `_edit_message()` in `render_card.py` tries `edit_message_text()`, catches `TelegramBadRequest`/`TelegramNotFound`/`TelegramForbiddenError`, logs and returns. No fallback send. If msg_id becomes stale (user deleted message), user recovers via /start."
   - `.claude/rules/handlers.md` §17 — keep the `/start` deletion description; verify it still holds since msg_id stays correct (edit-only can't lose the ID the way the old fallback could).
   - `.claude/rules/project-structure.md` — update the render_card.py inline comment if it mentions `_edit_or_send`.
#### Phase 83: Add new SIP cause codes + retry card for FAIL/31, FAIL/41 + auto-trash for FAIL/65
**Context:** current code treats `(FAIL, 41)` as "💔 Звонок оборвался" in `_NO_CALL_COMBOS` — no retry button. In reality the Uzbek carrier's auto-response is "номер временно не может быть вызван" (temporary, may come back). Manager Sevinch (telegram_id=8494534813) repeatedly hit this on phone +998771032392 and asked for a retry. Code needs alignment with actual carrier semantics.
1. **Add new SIP cause codes to `_KNOWN_COMBOS`** in `call_bot/api/routes/call_end.py` — add `("FAIL", 31)` (`normal_unspecified`) and `("FAIL", 65)` (`reject_unimplemented`) seen in production. Currently trigger `unknown_call_combo` error log. Add to known combos to stop error spam.
2. **FAIL/65 → auto-trash without disposition** — carrier rejected, unreachable via Unitalk. Card text: "🚫 Номер заблокирован оператором" / "🚫 Raqam bloklangan". Auto `move_to_trash(contact_id, trash_reason="blocked_by_carrier")` in webhook handler (same pattern as WRONG_PHONE in `call_service.py`). No disposition buttons shown.
3. **FAIL/31, FAIL/41 → show retry card** — temporary errors, number may come back. **Remove `("FAIL", 41)` from `_NO_CALL_COMBOS` in `render_card.py`** (currently hides the 📞 button). In `_RESULT_BY_COMBO` (`contact_card.py`) add separate entries with different texts:
   - **`("FAIL", 41)`** → exact carrier voice text: "📵 Номер временно не может быть вызван" / "📵 Raqam vaqtincha chaqirib bo'lmaydi" (new template `call_result_temporarily_unreachable`). Matches what the Uzbek mobile operator tells the caller.
   - **`("FAIL", 31)`** → generic temporary error text: "⚠️ Ошибка сети, попробуйте позже" / "⚠️ Tarmoq xatosi, keyinroq qayta urining" (new template `call_result_network_error`). Normal-unspecified cause, no specific operator message.
   
   Both show 📞 Call button to retry. No auto-trash. Replace the existing `call_result_dropped` usage for `(FAIL, 41)` (current text "💔 Звонок оборвался" is misleading — the call didn't drop, the carrier refused routing because the subscriber is temporarily unreachable).
4. **Update `dead_number_detected` warning log** in `call_end.py:68` — narrow to `(FAIL, 1)` only. Remove `(FAIL, 41)` from the set since it's no longer "dead number"-class.
5. **FAIL/1 → already handled** — `call_service.py` moves to trash as `dead_number` on WRONG_PHONE error.
6. **Tests (MANDATORY)** — add test cases in `tests/call_bot/api/routes/test_call_end.py` covering all four combos: FAIL/31 renders retry card + 📞, FAIL/41 renders retry card + 📞 with new text, FAIL/65 auto-trashes the contact, unknown cause still logs `unknown_call_combo`. Add render tests in `tests/call_bot/features/trainee/test_render.py` verifying `_NO_CALL_COMBOS` and `_RESULT_BY_COMBO` entries.
7. **Update specs and rules (MANDATORY — part of phase completion per rule 1.1)**
   - `docs/call/trainee/call.md` — update the call-result-state table: (FAIL, 41) text changes from "💔 Звонок оборвался" to "📵 Номер временно не может быть вызван" + note that 📞 retry button is now shown. Add (FAIL, 31) with same behavior. Add (FAIL, 65) with auto-trash "🚫 Номер заблокирован оператором".
   - `docs/call/rules.md` — update error-handling section if it enumerates cause codes.
   - `.claude/rules/unitalk-api.md` — update the "Call states in `api/history/get`" table with the new FAIL/31 and FAIL/65 rows. Revise the note on "Cause code reliability" since FAIL/41 is NOT a dead number — document correct carrier semantics (temporary unroutable vs permanent rejection).
   - `.claude/rules/handlers.md` §15 — add a note about `_NO_CALL_COMBOS` change (FAIL/41 now permits retry).
### selection
New pipeline package `selection/` alongside `call_bot/` and `visa_bot/`. Full architecture: `docs/selection/architecture.md`. Business specs: `docs/selection/*.md`.

**Deploy strategy:** commit every phase to `master` with full post-work sequence. Merge `master → main` (deploy to prod) per tag:
- `[DEPLOYABLE]` — merge to `main` after phase completion (user-visible value)
- `[INTERNAL]` — merge stays on `master` until bundled with next deployable phase (infrastructure without UI)

#### Phase S1a: Call_bot — Google Sheets demontage + add_trainee 5→3 `[DEPLOYABLE]`
**Context:** Selection replaces Google Sheets completely. Before building selection we remove the Sheets dependency from call_bot so they don't conflict. Also simplify `add_trainee` flow (email + password steps become unnecessary after Sheets goes).
1. **Delete Google Sheets packages** — `libs/google_sheets/`, `libs/providers/google_sheets.py`, `call_bot/services/sheets_report_service.py`, `call_bot/providers/sheets_report.py`, `DispositionReporter` protocol from `call_bot/services/protocols.py`. Remove imports in `main.py`, `api_main.py`, `call_bot/providers/__init__.py`.
2. **Remove Sheets calls from handlers** — `call_bot/features/trainee/handlers/disposition.py` drops `sheets_reporter.report(...)` fire-and-forget. `call_bot/api/routes/webapp/contact.py` drops `sheets_reporter.report_manual_add(...)`. No background Sheets writes remain.
3. **Drop `managers.spreadsheet_id` column** — migration `db/migrations/call_bot/002_remove_sheets.sql` with `ALTER TABLE call_bot.managers DROP COLUMN IF EXISTS spreadsheet_id`. Keep `email` + `email_password` (useful later). Update `libs/models/manager.py` + `libs/repositories/manager_repo.py` + tests.
4. **Simplify add_trainee flow 5 → 3 steps** — remove `call_bot/features/topic/handlers/add_trainee/get_email.py` + `get_password.py`. Remove `GetEmailTemplates` + `GetPasswordTemplates` in templates/. Remove `TopicSG.waiting_email` + `waiting_password` states. Update `ContentFilterMiddleware` rules in `call_bot/features/topic/__init__.py`. New flow: `get_id → get_passport → get_pseudonym → upsert`.
5. **Clean `.env` / `libs/config.py`** — drop `GOOGLE_SHEETS_CREDENTIALS_JSON`, `GOOGLE_SA_EMAIL`, any OAuth2 tokens. Remove corresponding Settings fields.
6. **Update / delete tests** — delete `tests/libs/google_sheets/`, `tests/call_bot/providers/test_sheets_report_provider.py`, `tests/call_bot/services/test_sheets_report_service.py`, `tests/call_bot/features/topic/handlers/add_trainee/test_get_email.py`, `test_get_password.py`. Update `test_disposition_handler.py` + `test_contact.py` to drop Sheets assertions.
7. **Update specs and rules (MANDATORY)**
   - **docs/call/**: remove all mentions of "таблица" / "spreadsheet" / "Sheets" / "Результаты" in `trainee/*.md` + `topic/*.md` + `rules.md`. Typically 1 paragraph per file referencing Sheets reporting — replace with "данные в БД, отчёты owner через SQL".
   - **docs/selection/**: no changes (architecture already written).
   - **.claude/rules/project-structure.md**: remove `libs/google_sheets/` and related files from the file map; remove `GoogleSheetsProvider` / `SheetsReportProvider` entries; note `add_trainee` is now 3 steps.
   - **.claude/rules/database.md**: update `call_bot.managers` description (drop `spreadsheet_id`, leave 12 columns).
   - **.claude/rules/dependency-injection.md**: remove `GoogleSheetsProvider` + `SheetsReportProvider` entries.
   - **.claude/rules/handlers.md**: remove §21 "Disposition sheets sync" entirely; remove §26 mentions of `manually_added` → Potential sheet — replace with "contact create через Mini App → БД, никаких Sheets".
   - **CLAUDE.md**: no changes (Sheets not mentioned).

#### Phase S1b: Selection foundation — DB, models, Redis, topic, empty list `[DEPLOYABLE]`
**Context:** Foundation for `selection/` package. No tracks yet — trainee sees the topic `⭐ Потенциальные` with an empty list (or placeholder message if no candidates). Existing `wants_program`/`thinking`/`manually_added` contacts get `added_to_pipeline` events via data migration so list populates right away.
1. **Create `selection/` package structure** per `docs/selection/architecture.md` §2.1 — `errors.py`, `common/`, `models/`, `repositories/`, `services/`, `providers/`, `features/potential_pipeline/`. Add `get_all_providers()` auto-discovery.
2. **Migration `db/migrations/selection/001_init.sql`** — `candidate_events` table + `ALTER TABLE contacts ADD COLUMN pipeline_added_at timestamptz` + indexes (`idx_events_contact_created_desc`, `idx_events_type`, `idx_contacts_pipeline_active` partial). Update `db/migrate.py` with `MIGRATION_NAMESPACES` dict (+ migration on `applied_migrations` to add `namespace` column with PK `(namespace, filename)`).
3. **Models (frozen dataclass + Pydantic)** — `CandidateEvent` (Pydantic BaseModel), `FinalState`+`FinalStatus`, `CardMode`, `PeriodTrackState`/`AnalysisTrackState`/`OtherTrackState` stubs, `ListPageData`, `CandidateRow`.
4. **`CandidateEventsRepository`** — generic `append`/`append_many` + read methods per §2.1. JSONB codec already registered in `InfraProvider` (§P1 confirmed).
5. **`ContactRepository` additions** — new methods for §3.7 transactions: `add_to_pipeline`, `join_program`, `archive`, `return_to_queue`, `reject`. `complete_and_schedule` in `CandidateEventsRepository` for period_started→coke_course transition.
6. **`RedisPotentialSession`** — Hash CRUD with TTL-free keys (cleanup via deactivation procedure §18). Fields: `thread_id`, `msg_id`, `page`, `filter`, `opened_contact_id`.
7. **`libs/telegram/topics.py` + `protocols.py`** — generic Bot API wrappers (`create_topic`, `hide_topic`, `unhide_topic`, `delete_topic`) + `TopicManager` Protocol.
8. **`libs/telegram/edit_message.py`** — extract from `call_bot/features/trainee/render_card.py::_edit_message`. Optional `session` param for topic-dead recovery. Update call_bot `render_card.py` to import from libs.
9. **`libs/telegram/filters.py::TopicFilter`** — generic `BaseFilter` comparing `message_thread_id` to expected value from reader callback.
10. **`libs/common/time.py`** — `BUSINESS_TZ = ZoneInfo("Asia/Tashkent")` + `business_today()`.
11. **`PotentialTopicService`** — `ensure_topic` (with `stamina.retry`), `hide_if_empty`, `refresh_work_message` (full code per §6.5).
12. **Dishka providers** — `PotentialSessionProvider` (APP), `CandidateEventsProvider` (REQUEST), `ContactSelectionProvider` (REQUEST), `TopicServiceProvider` (REQUEST). Register in `main.py` + `api_main.py`.
13. **Event isolation in Dispatcher** — `events_isolation=storage.create_isolation()` in `create_dp()` per §7.0.
14. **`RedisTraineeSession` extension** — add `save_call_topic_thread_id` / `get_call_topic_thread_id` methods for call_bot trainee topic.
15. **Call_bot `/start` trainee handler** — before onboarding: `ensure_call_topic(tid)` via `TopicManager` Protocol, save thread_id, pass `message_thread_id` to all send_message calls.
16. **Call_bot disposition service** — after `apply_disposition(wants_program|thinking|manually_added)`: `topic_manager.ensure_potential_topic(tid)` with try/except `TopicCreationError` → log warning, don't rollback disposition.
17. **Call_bot Mini App `contact` create** — same `ensure_potential_topic(tid)` after insert.
18. **Selection `/start` handler in Потенциальные topic** — `refresh_work_message` + render empty list "Пока нет кандидаток, закончи обзвон, они здесь появятся" (если нет девушек).
19. **TopicFilter on trainee router** — `call_bot/features/trainee/__init__.py` filter to Обзвон topic only; selection router filter to Потенциальные topic only.
20. **Data migration (§6.8)** — existing `wants_program/thinking/manually_added` contacts get `added_to_pipeline` events + `pipeline_added_at` backfill. Idempotent (`NOT EXISTS` guards).
21. **Tests** — integration tests for `CandidateEventsRepository` (`xdist_group("db")`), `RedisPotentialSession` (fakeredis), `PotentialTopicService` (mock bot), data migration test. Mock tests for topic creation + hide_if_empty + refresh. Update `tests/call_bot/features/trainee/test_start.py` for topic ensure logic.
22. **Update specs and rules (MANDATORY)**
   - **docs/selection/**: verify `architecture.md` §2 (file tree) + §3 (patterns) + §6 (Topics Lifecycle) + §10 (migration) match implementation. Mark S1b DONE in §17.
   - **docs/call/trainee/onboarding.md**: update to mention trainee now works in "📞 Обзвон" topic specifically (not entire DM).
   - **docs/selection/potential-pipeline.md**: verify language rules (Russian/Uzbek) match implementation.
   - **.claude/rules/project-structure.md**: add `selection/` full file tree; add `libs/telegram/` (topics, filters, edit_message, protocols); add `libs/common/time.py`; add `libs/flows/` placeholder.
   - **.claude/rules/dependency-injection.md**: add 4 new providers (`PotentialSessionProvider`, `CandidateEventsProvider`, `ContactSelectionProvider`, `TopicServiceProvider`); add `TopicManager` Protocol.
   - **.claude/rules/database.md**: add `candidate_events` table schema + `pipeline_added_at` column on contacts + indexes.
   - **.claude/rules/handlers.md**: add §28 "Thread-aware trainee router — Обзвон + Потенциальные" with TopicFilter pattern.
   - **.claude/rules/middleware.md**: add event_isolation requirement; mention thread_id filter.
   - **CLAUDE.md**: add "Selection pipeline package" section referencing `docs/selection/architecture.md`.

#### Phase S2: Main card Режим 1 + list + pagination `[DEPLOYABLE]`
**Context:** Trainee sees the list of her candidates with real data. Tracks display as "empty" for now (no flows implemented yet). Card opens with 8 buttons visible but most disabled via `popup_if`. All 3 compute functions and card mode dispatcher work.
1. **`compute_track_a/b/c` — empty-only implementations** — return `TrackState(kind="empty")` always. Real state logic lands in S4/S5/S6.
2. **`compute_finality` + `compute_card_mode`** — full (per §5.2a/b). Modes NORMAL + IN_PROGRAM active; OTHER_ACTIVE/REJECTED/NOT_JOINED return placeholder rendering until S5/S6.
3. **`ListPageService.fetch_page`** — full TaskGroup implementation per §5.5 (rows + counts + events batch). `ContactSelectionReader.get_page` + `get_filter_counts` stubs (counts return 0 for all categories until S7).
4. **`TraineeCardService.fetch_card`** — reads contact + phones + events.
5. **Render list** (`selection/features/potential_pipeline/render/list_view.py`) — 10 rows, 5-button pagination (`⏮ ◀ стр.N/M ▶ ⏭`). Empty state text if no candidates.
6. **Render main card Режим 1** (`render/main_card.py`) — top block (name, age, city, BMI, phones, blood type, children) + middle separator + two empty track lines + 8-button layout per `main-card.md`.
7. **Callbacks** (`callbacks.py`) — `PotListPage`, `PotListOpen`, `PotCard` (5 classes per §3.6). Handler `on_open_contact` sets `CardSG.viewing` state + `contact_id` in FSM data.
8. **`styled_button` helper** — `libs/telegram/colored_button.py` per §3.9.
9. **Disabled buttons via popup_if** — all 8 track buttons (`PERIOD`, `ANALYSES`, `OTHER`, `FINAL`, `HISTORY`, `RETURN_TO_QUEUE`, `ARCHIVE`, `BACK_TO_LIST`) show popup "⚠️ Функция в разработке" via `pre=False` + `popup_if`. Only `BACK_TO_LIST` + `ARCHIVE` + `RETURN_TO_QUEUE` actually work in S2? → confirm: only `BACK_TO_LIST` works. Others disabled until their phase.
10. **Fire-and-forget render** — integrate existing `_pending_renders` pattern from call_bot trainee.
11. **Tests** — scenario test "disposition → топик создан → /start → список 1 строка → открыть карточку → Режим 1". List pagination test. Card mode compute tests. Property tests for `compute_finality` (hypothesis). Mock_server for handler tests.
12. **Update specs and rules (MANDATORY)**
   - **docs/selection/main-card.md**: verify top block rendering matches. Verify Режим 1 exactly as implemented. Update if discrepancy.
   - **docs/selection/potential-list-ui.md**: verify 10-row format + 5-button pagination + empty state text.
   - **docs/selection/architecture.md**: §5.5 verify pagination code matches; §3.6 verify callbacks match. Mark S2 DONE in §17.
   - **.claude/rules/handlers.md**: add selection list/card handlers section; thin handlers rule.
   - **.claude/rules/project-structure.md**: add `selection/features/potential_pipeline/render/` + `handlers/` file tree.

#### Phase S3: LLM infrastructure + 3 FSM constructors `[INTERNAL]`
**Context:** Pure infrastructure fase — no user-visible changes. Builds the reusable constructors and LLM client that Phases S4–S6 consume. Merge to `master` with full test coverage; `main` deploy bundles with S4.
1. **`LLMNormalizer`** — `selection/services/llm_normalizer.py`. Gemini Flash-Lite via `google-genai` SDK. `normalize_bilingual(text, source_lang)` → `NormalizedResult` (with `reason_ru`, `reason_uz`, `original_lang`, `normalized_by_llm`, `llm_failed`). Stamina retry + graceful degradation per §3.12. System prompt for medical/casual Russian ↔ Uzbek normalization.
2. **`NormalizedResult` model** — `selection/models/llm.py`, frozen dataclass slots.
3. **`libs/flows/text_input_llm.py::TextInputWithLLMFlow`** — constructor per §4.1. `TextInputLLMConfig` dataclass. Handles Step 1 (prompt) → Step 2 (LLM confirm) / Step 2 failed (graceful fallback) → Step 2a (manual) → Step 2b (manual confirm) → save. Returns `Router`.
4. **`libs/flows/date_picker.py::DatePickerFlow`** — constructor per §4.2. Uses `aiogram-calendar` library. `DatePickerConfig` dataclass.
5. **`libs/flows/preconfirm.py::PreconfirmTextInputFlow`** — constructor per §4.3. Wraps `TextInputWithLLMFlow`. `PreconfirmConfig` with `suggestion_builder` + `on_suggestion_picked` + `text_input` nested config. `Suggestion` dataclass.
6. **`selection/common/popup.py::popup_if`** — helper per §3.11.
7. **`selection/common/hints.py::compute_hint` + `HintTable`** — per §3.10.
8. **Dishka provider** — `LLMNormalizerProvider` (APP scope, takes `httpx.AsyncClient` + Settings).
9. **Parametrized tests** — `tests/libs/flows/test_text_input_llm.py` param over 12 flow-like configs (mocked `on_save`). Same for DatePicker (9 configs) and Preconfirm (2 configs). Property tests for `compute_hint` boundary values (hypothesis). LLMNormalizer tests with mocked httpx — success path, retry path, degradation path, bilingual validation.
10. **Update specs and rules (MANDATORY)**
   - **docs/selection/architecture.md**: §3.12 (LLM) + §4 (constructors) + §3.10/3.11 — verify code matches; update if discrepancies. Mark S3 DONE in §17.
   - **docs/selection/potential-pipeline.md**: verify "Общий паттерн FSM+LLM" section reflects actual constructor API + manual fallback UX on llm_failed.
   - **.claude/rules/project-structure.md**: add `libs/flows/` (3 files), `selection/common/` (2 files), `selection/services/llm_normalizer.py`, `selection/models/llm.py`.
   - **.claude/rules/dependency-injection.md**: add `LLMNormalizerProvider`.
   - **pyproject.toml**: add `aiogram-calendar` dependency.
   - **.env.example + settings**: add `GEMINI_API_KEY` field.

#### Phase S4: Track A — period + coke cycle `[DEPLOYABLE]`
**Context:** First real track. Trainee schedules "waiting menses" → when it arrives starts "coke course" → finishes → cycle closes. Uses `DatePickerFlow` + `TextInputWithLLMFlow` from S3. Multi-event transaction `[💊 Пьёт коки]` (period_started + coke_course_scheduled) validates transactional plumbing.
1. **`compute_track_a` — full implementation** — all states per `main-card.md` (empty, waiting_period, waiting_period_overdue, coke_day_N, coke_last_day, coke_overdue_unconfirmed, closed_success, closed_negative).
2. **Handlers `[⏳ Месячные]`** — start DatePickerFlow for `expected_date`; on select → `action_scheduled(kind=period_waiting)`.
3. **Handler `[💊 Пьёт коки]`** (from sub-card "Ждём месячные") — DatePickerFlow for `start_date`; on select → transaction `complete_and_schedule` (action_completed(period_started) + action_scheduled(coke_course)).
4. **Handler `[✅ Закончила курс]`** — single-event `action_completed(coke_course_finished)` + render closed state.
5. **Handler `[📅 Перенести]`** — DatePickerFlow → `action_extended`.
6. **Handler `[❌ Отменить]` (waiting_period)** — TextInputWithLLMFlow → `action_cancelled(period_cancelled)` with bilingual reason.
7. **Handler `[❌ Перестала пить]` (coke_course)** — TextInputWithLLMFlow → `action_cancelled(stopped_coke)`.
8. **Sub-cards render** (`render/sub_period.py`, `render/sub_coke.py`) — minimal (name + status + dynamic hint + buttons + `[◀ Назад]`). `HintTable`s in `templates/period_templates.py`.
9. **Main card Режим 1 displays real state** — строка трека А changes between empty / waiting / active coke / closed records.
10. **Tests** — scenario "waiting → coke start → day 21 → finished" + "waiting → cancel with reason" + "coke → stopped with reason" + "перенести". Property tests for `compute_track_a` (hypothesis over event sequences). Render tests for sub-cards + main-card state lines.
11. **Update specs and rules (MANDATORY)**
   - **docs/selection/period-flow.md**: verify ALL flows (waiting + coke + cancel + перенести + перестала пить) match implementation exactly. Update text/buttons/icons if discrepancy. Consider merge with `main-card.md` Track A states section if overlap too large — pick clearer structure.
   - **docs/selection/main-card.md**: verify "Все состояния трека А" table + Track A row rendering.
   - **docs/selection/db-schema.md**: verify payloads for `action_scheduled(kind=period_waiting|coke_course)` + `action_completed(period_started|coke_course_finished)` + `action_cancelled(period_cancelled|stopped_coke)`.
   - **docs/selection/architecture.md**: mark S4 DONE in §17.
   - **.claude/rules/project-structure.md**: add Track A handlers + templates files.

#### Phase S5: Track B — analyses + treatment + retake `[DEPLOYABLE]`
**Context:** Second track with doctor verdicts (ok / treatment / rejected). Treatment cycle (text input + end date) + retake uses same flows recursively. Режим 3 "Не подходит" on main card after doctor rejection.
1. **`compute_track_b` — full** — all states per `main-card.md` (empty, appointed, overdue_not_arrived, submitted, overdue_no_result, treating, treating_overdue, retake_appointed, retake_overdue, retake_submitted, retake_overdue_no_result, closed_success, closed_negative, rejected).
2. **Handlers analyses assignment** — `[🧪 Анализы]` → DatePickerFlow → `action_scheduled(kind=analysis)`. `[📅 Перенести]` → `action_extended`.
3. **Handler `[✅ Пришла]`** — `analysis_submitted` event.
4. **Handler `[❌ Не пришла]`** — TextInputWithLLMFlow → `action_cancelled(no_show)` with bilingual.
5. **Handlers doctor verdict** — `[✅ Всё ок]` / `[🤒 Лечение]` / `[🔴 Не подходит]`.
   - OK → `analysis_result(verdict=ok)` → cycle closes
   - Treatment → TextInputWithLLMFlow (description) + DatePickerFlow (end_date) → `analysis_result(verdict=treatment_needed)` + `action_scheduled(kind=treatment)`
   - Rejected → TextInputWithLLMFlow (doctor reason) → `contact_rejected` + `UPDATE contacts.rejected_at` (multi-event transaction).
6. **Treatment sub-card** — buttons `[🧪 Пересдача]` / `[📅 Продлить]` / `[❌ Не лечилась]`.
   - Пересдача → DatePickerFlow → `action_scheduled(kind=analysis, is_retake=True, previous_treatment_event_id)`
   - Продлить → TextInputWithLLMFlow (added_description) + DatePickerFlow → `action_extended` with bilingual
   - Не лечилась → TextInputWithLLMFlow → `action_cancelled(not_treated)`.
7. **Main card Режим 3** — after `contact_rejected`: display `🧪🔴 Не подходит по анализам` + reason + `[🗑 В архив]` / `[◀ К списку]` / `[✏️]` / `[📜]` buttons only.
8. **Sub-cards** (`render/sub_analyses.py`, `render/sub_treatment.py`) with HintTables.
9. **Tests** — scenarios "назначила → сдала → всё ок" + "...→ treatment → пересдача → ok" + "→ rejected → Режим 3" + "не пришла с причиной" + "продлить лечение".
10. **Update specs and rules (MANDATORY)**
   - **docs/selection/analyses-flow.md**: verify ALL cards + all flows + verdict logic match.
   - **docs/selection/main-card.md**: verify Track B states table + Режим 3 rendering.
   - **docs/selection/db-schema.md**: verify `action_scheduled(analysis|treatment)`, `action_extended`, `action_cancelled(no_show|not_treated)`, `analysis_submitted`, `analysis_result(ok|treatment_needed|rejected)`, `contact_rejected`.
   - **docs/selection/architecture.md**: mark S5 DONE in §17.
   - **.claude/rules/project-structure.md**: add Track B handlers + templates.

#### Phase S6: Track C + finals (programme / not joined / archive / queue) `[DEPLOYABLE]`
**Context:** All finalization paths. `[💭 Другое]` track with exclusivity rule (blocks А/Б). `[🏁 Финал]` with preconditions. Archive with auto-criteria suggestions. Return to queue with history suggestion. `PreconfirmTextInputFlow` used for archive + callback-flow.
1. **`compute_track_c` — full** — empty, active, overdue, closed_success, closed_negative.
2. **Handler `[💭 Другое]` with exclusivity** — `popup_if` when track A/B active ("⚠️ Сначала отмени активные действия"). Otherwise `TextInputWithLLMFlow` (description) + `DatePickerFlow` (end_date) → `action_scheduled(kind=other)` with bilingual.
3. **Handlers `[✅ Готово]` / `[📅 Перенести]` / `[❌ Отменить]`** — standard pattern (completed / extended / cancelled).
4. **Handler `[⏳ Месячные]` / `[🧪 Анализы]` when C active** — popup "⚠️ Сначала закрой Другое".
5. **Handler `[🏁 Финал]`** — check preconditions (`coke_course_finished` + `analysis_result(ok)` events exist). If not met → popup "⚠️ Доступно после коки + анализы ok". Otherwise render sub-card with 2 buttons.
6. **`[✅ Попала в программу]`** — single-step save. Transaction: `contact_joined_program` event + `UPDATE contacts.status='in_program', in_program_at=now()`. Render Режим 4. Fire-and-forget `hide_if_empty` if last candidate.
7. **`[🏁❌ Не попала]`** — `TextInputWithLLMFlow` → `contact_not_joined_program` with bilingual. Render Режим 5.
8. **`[🗑 В архив]`** — `PreconfirmTextInputFlow` with auto-criteria (age out of range / cesarean ≥2 / no children / doctor rejection). Save → transaction `contact_archived` event + `UPDATE contacts.archived_at` + RPC `move_to_trash`. Confirmation card with `[◀ К списку]`.
9. **`[↩️ В обзвон]`** — `PreconfirmTextInputFlow` with history last-cancellation suggestions. Save → transaction `contact_returned_to_queue` event + `UPDATE contacts.status=HOT/WARM, assigned_to=NULL, available_from=now()+30d`. Confirmation card.
10. **Finalization cards rendering** — Режим 2 (C active, hides A/B), Режим 4 (in_program), Режим 5 (not_joined), Режим 3 already in S5.
11. **Tests** — scenarios "другое → готово", "другое → попытка месячные → popup", "финал недоступен → popup", "→ попала в программу", "→ не попала + возврат в обзвон", "архив с авто-критерием", "возврат в обзвон с history suggestion".
12. **Update specs and rules (MANDATORY)**
   - **docs/selection/other-flow.md**: verify all flows + exclusivity.
   - **docs/selection/final-flow.md**: verify conditions + two buttons + Mode 4/5.
   - **docs/selection/archive-flow.md**: verify auto-criteria + doctor-reject reuse + manual fallback via Preconfirm.
   - **docs/selection/callback-flow.md**: verify history suggestion + 30-day available_from.
   - **docs/selection/main-card.md**: verify Modes 2/4/5.
   - **docs/selection/db-schema.md**: verify `action_scheduled(other)`, `contact_joined_program`, `contact_not_joined_program`, `contact_archived`, `contact_returned_to_queue` payloads.
   - **docs/selection/architecture.md**: mark S6 DONE in §17.
   - **.claude/rules/project-structure.md**: add Track C + archive + callback + final handlers.

#### Phase S7: History + filters + polish `[DEPLOYABLE]`
**Context:** Final UX polish. `[📜 История]` sub-card with chronological event log + session separators (different trainees). 10 filter categories with live counts + menu UI. Pagination refinement. Any remaining edge cases.
1. **History sub-card** (`render/history_view.py`) — read all events for contact, render chronologically with emoji per event type. Use `reason_ru` or `reason_uz` based on `_lang_var.get()`. Add session separators: `━━━ Работа trainee {name} ({period}) ━━━` based on `added_to_pipeline` → `contact_returned_to_queue` chain. Current session marked `← ты`.
2. **Empty-history handling** — disabled `[📜 История]` button with popup when no events besides `added_to_pipeline`.
3. **`get_filter_counts` real implementation** — single SQL with `COUNT(*) FILTER (WHERE ...)` for 10 categories. No caching — fresh on every click per `potential-list-ui.md`.
4. **Filter category predicates** — 10 functions mapping `FilterCategory` to SQL `WHERE` fragment (joined with events or on contacts). Example: `OVERDUE` = any active track with past date.
5. **Filter menu UI** — `render/filter_view.py`, 10 buttons + `[🗑 Сбросить]` + `[◀ Назад]`. Active category `style="success"`, count=0 categories `style="danger"` (disabled).
6. **Header update** — `📋 Потенциальные (5/47 • Фильтр: ⏳ Ждут месячные)` when filter active.
7. **`return_to` state** — when opening card: store current `page` + `filter` in FSM data; `[◀ К списку]` restores exact page+filter.
8. **`PotFilter` callback handlers** — select category, reset, back.
9. **Polish edge cases** — name truncation in list (first + last only), phone icons (⭐📱💬), BMI zones, hint plural forms ("1 день / 2 дня / 5 дней"), translation cache-miss behavior (fallback show original text with warning emoji).
10. **Tests** — scenario "history chronology with 2 trainee sessions", "filter → counts correct", "filter → empty result", "polish: long name truncation", "BMI zones", "plural forms via `_plural_ru`".
11. **Update specs and rules (MANDATORY)**
   - **docs/selection/history.md**: verify chronology rendering + session separators + visibility rules.
   - **docs/selection/potential-list-ui.md**: verify filter menu + counts + header + all 10 categories.
   - **docs/selection/main-card.md**: verify top block polish (BMI, phone icons, truncation).
   - **docs/selection/architecture.md**: mark S7 DONE in §17. Celebrate completion.
   - **.claude/rules/project-structure.md**: add history + filter handlers/templates.
   - **.claude/rules/testing.md**: add selection scenario tests + property tests for `compute_*`.
   - **CLAUDE.md**: update selection section to note all 7 phases shipped.

### visa_bot
Completed: V1–V4a. See `docs/plans/` + `PROGRESS.md`.
#### V4b: Girl duplicates
Level 1 (same passport), level 2 (name+DOB, new passport). Pause flow, blacklist, restore from blacklist. Spec: `girls/add-girl.md`.
#### V5: Girl list
Load all active, calculate days, sort by urgency. Filters (📋🇺🇦🇲🇩🇺🇿🤰⏸). Pagination (◀️ 2/3 ▶️). Spec: `girls/girl-list.md`.
#### V6a: Card — card_builder + UA
`card_builder.py`, render 9 Ukraine flows, pregnancy block, Moldova block. Spec: `girls/girl-card.md`, `girls/cards-ukraine.md`.
#### V6b: Card — MD + UZ + buttons + toggle
Render 2 Moldova flows, 2 Uzbekistan flows. Buttons by state. Toggle history (🔽/🔼). Navigation (◀️ Back). Spec: `girls/cards-moldova.md`, `girls/cards-uzbekistan.md`, `girls/buttons-keyboard.md`.
#### V7: Stamp photo upload
OCR stamps (Textract → Gemini, array results). Batch upload + [Done]. Passport number check. Passport change. All 10 flows (A–K). Spec: `actions/photo-stamps.md`.
#### V8: Manual date entry
Smart buttons by state (UA: exit/extension/expulsion/residence, MD: exit, UZ: exit). Rebuild after each input. Date validation. Spec: `actions/manual-dates.md`.
#### V9: Pregnancy — input/update/miscarriage
Input days, update term, miscarriage + confirmation. 🤰 block in card (5 states). Passport alerts. Spec: `actions/pregnancy.md`.
#### V10: Pregnancy — Birth
7-step flow (date, cesarean, phones, can_return). phonenumbers validation. post_birth_records + post_birth_phones. Block 📥/✏️ until filled. UA only. Spec: `actions/pregnancy.md`, `system/post-birth.md`.
#### V11: Completion + pause
🏁 Complete: buttons by state (UZ+born → 🏁+🖤, others → 🖤+🔄). Pause card (UA/MD with 📥✏️, UZ with 🔓). Restore. Spec: `actions/archive.md`.
#### V12: Calculate by date
🇲🇩/🇺🇦 buttons in card. Date input, recalculate. Independent dates in UZ. FSM data, reset on close. Spec: `actions/calc-date.md`.
#### V13: Alerts
Scheduler (APScheduler or asyncio). AlertService — 5 alert types. Daily digest in general topic. Redis dedup. Spec: `system/alerts.md`.
#### V14: Integration + deploy
main.py — discover visa features. Config (visa_bot topic_thread_id). E2E tests. Deploy.
