тепекакикак# Development Plan
All content in this file MUST be in English.
## 1. Rules
### 1.1 Spec files = business logic (MANDATORY)
Files in `docs/call/`, `docs/potential/`, `docs/visa/` describe **business logic**, not code. Single source of truth for business rules (button texts, colors, statuses, timers, streak thresholds, disposition effects, events payloads, card modes).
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
Completed phases: see `docs/plans/` + `PROGRESS.md` + `git log --oneline`.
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
### potential
New pipeline package `potential/` alongside `call_bot/` and `visa_bot/`. Full architecture: `docs/potential/architecture.md`. Business specs: `docs/potential/*.md`.

**All phases commit to `master` only.** No deploy tags, no `main` merges during development. Production deploy is decided separately, outside this plan.

**State persistence rule (MANDATORY — all potential phases):** every piece of per-user / per-session state (FSM data, flow-in-progress data, session fields, caches with semantic meaning, locks, counters) lives in Redis. Zero in-memory module-level dicts or sets holding user data. Bot restart must NOT lose any in-progress trainee flow. aiogram FSM uses `RedisStorage`; custom state uses `Redis` Hash/String keys with explicit key schemas. Only truly transient process-local state is allowed in memory: `asyncio.Task` strong-reference sets (`_pending: set[Task]` with `add_done_callback(set.discard)`) and TTLCaches where the cache miss is acceptable post-restart (e.g. denied-user lookup cache).

**Bilingual UI rule (MANDATORY — all potential phases S1b-S7):** every UI-text the trainee sees — topic titles, message bodies, button labels, placeholders, popups, hints, auto-criteria suggestions — MUST go through `libs.i18n._t(ru, uz)`. The language is picked from `_lang_var` ContextVar (set by `LangMiddleware` from `event.from_user.language_code`, default `ru`). Hardcoded Russian strings in `potential/` are forbidden except: persisted values (event_type, reason_code, FilterCategory — stability rule PM-1), log event names (snake_case), exception messages, code comments/docstrings. Existing enum values (City, BloodType) use the `_city_display()`/`_blood_type_display()` helpers in `libs/i18n.py`. Every templates file MUST have at least one test that asserts the UZ branch via `_lang_var.set("uz")`. See `docs/potential/architecture.md §0` for full details.

#### Phase S4b: Align potential with call_bot router pattern
**Context:** Phase S4 shipped Track A handlers using a non-standard wiring pattern. Three concrete problems:

1. **Security gap.** `potential/features/potential_pipeline/__init__.py::setup()` creates a bare router without any access middleware. Any Telegram user can craft a `PotCard` / `PeriodSub` callback and hit DB-writing handlers. `call_bot/features/trainee/__init__.py::setup()` has `ManagerAccessMiddleware`; potential is missing it entirely.
2. **Isolation gap.** `TopicFilter` exists in `libs/telegram/filters.py` (built in S1b, unit-tested) but is NOT wired in potential. A trainee writing in the "📞 Обзвон" topic leaks events into the potential router. Also no `F.chat.type == PRIVATE` filter — events from supergroups could reach the router.
3. **Non-standard wiring.** S4 introduced `wire_track_a(dp, container)` called from `main.py` lifespan AFTER Dishka setup, because `libs/flows/` constructors take closure-based `on_save` / `cancel_to` that can't `@inject` REQUEST-scope services. Feature setup is split across `auto_discover()` (normal path) and `lifespan` (Track A path), breaking symmetry with call_bot.

**Reference (target) patterns — MUST be read before writing the plan:**
- `call_bot/features/trainee/__init__.py` — `setup()` with `ManagerAccessMiddleware` + `PrivateChatFilter` + `register_all`.
- `call_bot/features/trainee/handlers/__init__.py` — `register_all` includes all sub-routers in one place; `ContentFilterMiddleware` attached per sub-router that accepts messages.
- `call_bot/features/topic/__init__.py` — `setup()` with `TopicAccessMiddleware` + `ContentFilterMiddleware` with FSM-state rules.
- `.claude/rules/middleware.md §19` — security checklist for feature routers.
- `.claude/rules/handlers.md §37` — libs/flows consumer contract (consumer owns SAVE/CANCEL via `@inject`).
- `.claude/rules/main.md` — boot order (`auto_discover(container)` async, called from lifespan after Dishka setup).
- `.claude/rules/templates.md §12` — libs/templates organization per middleware.

**Goal:** Unified wiring pattern across call_bot and potential. `libs/flows/` stays in `libs/` (visa_bot will reuse it). All Track A business logic (compute_track_a, PeriodService, renderers, templates, PM-S4-1..10 guard-rails) preserved.

**Deliverables (target end state):**

1. **`libs/telegram/filters.py`** — add `PrivateChatFilter(BaseFilter)` that passes when event is 1-on-1 DM (checks `chat.type == ChatType.PRIVATE` for Message, `message.chat.type` for CallbackQuery, False for InaccessibleMessage).

2. **`libs/templates/`** reorganized by middleware (per `.claude/rules/templates.md §12`):
   - `libs/templates/manager_access.py::ManagerAccessTemplates` — `no_access`, `deactivated` bilingual.
   - `libs/templates/content_filter.py::ContentFilterTemplates` — `use_menu_buttons`, `send_text` bilingual.
   - `libs/templates/topic.py::TopicTemplates` — existing 3 methods, adds uz translations (currently ru-only).

3. **Delete `call_bot/features/trainee/templates/access.py`** (duplicate). Update:
   - `call_bot/features/trainee/templates/__init__.py` — remove `AccessTemplates` re-export.
   - `call_bot/features/trainee/__init__.py` — import `ManagerAccessTemplates` from libs; replace inline `F.chat.type == PRIVATE` with `PrivateChatFilter()`.
   - `call_bot/features/trainee/handlers/__init__.py` — import `ContentFilterTemplates.use_menu_buttons` from libs instead of `AccessTemplates.text_only()`.
   - `tests/call_bot/features/trainee/test_templates.py` — remove `TestAccessTemplates` class (tests migrate to `tests/libs/templates/`).

4. **`libs/flows/text_input_llm.py`** contract change:
   - Remove `on_save`, `cancel_to` fields from `TextInputLLMConfig`.
   - Remove constructor `llm=` kwarg; inside `_on_input`, resolve LLM via `@inject` + `FromDishka[LLMNormalizer]`.
   - Expose public helper `build_save_context(cb, state, entity_id_key="contact_id") -> SaveContext` for consumers.
   - Constructor registers ONLY: entry → waiting_input, text → waiting_confirm, EDIT → waiting_manual, manual text → waiting_manual_confirm. No SAVE, no CANCEL handlers.

5. **`libs/flows/date_picker.py`** contract change:
   - Remove `on_selected`, `cancel_to` fields from `DatePickerConfig`.
   - Constructor registers calendar navigation only (month-nav). No DAY-select handler, no CANCEL handler.
   - Expose `build_date_context(cb, state, entity_id_key) -> tuple[int, int, int]` (telegram_id, entity_id, entry_msg_id) helper.

6. **`libs/flows/preconfirm.py`** — analogous changes; consumer registers suggestion-pick handler.

7. **`libs/flows/` tests rewritten** — test only FSM transitions + LLM-via-@inject fixture.

8. **5 Track A flow modules rewritten** as `create_xxx_router() -> Router` (no arguments). Each registers libs/flows FSM constructor + its own `@inject`-decorated SAVE/CANCEL handlers:
   - `create_period_waiting_router()` — DatePicker FSM + @inject day-select handler → `PeriodWaitingSaver.save_waiting_period` + re-render main card; @inject CANCEL → re-render main card.
   - `create_coke_start_router()` — DatePicker FSM + @inject day-select → `CokeStartTransition.start_coke_from_waiting` + re-render; @inject CANCEL → re-render sub-period.
   - `create_period_reschedule_router()` — similar → `PeriodReschedule.reschedule_waiting` + re-render sub-period.
   - `create_period_cancel_router()` — TextInputLLM FSM + @inject SAVE (on both `waiting_confirm` + `waiting_manual_confirm` states, `FlowStepCb.filter(F.step == SAVE)`) → `PeriodCanceller.cancel_waiting_period` + re-render main card; @inject CANCEL → re-render sub-period. The @inject handler uses `build_save_context` helper.
   - `create_coke_stop_router()` — analogous → `CokeStopper.stop_coke`.
   All @inject handlers call `state.clear()` before business logic (PM-S3-4) or `state.set_state(None)` on cancel (PM-S4-3 preserves FSM data for subsequent sub-card clicks).

9. **`potential/features/potential_pipeline/handlers/__init__.py::register_all(router)`** — add all 6 Track A sub-routers + `create_sub_card_buttons_router()` (existing back/finish/coke_finish handler, keep as-is). Pattern mirrors `call_bot/features/trainee/handlers/__init__.py`: ContentFilterMiddleware attached per flow sub-router that accepts messages (period_cancel + coke_stop), NOT on parent.

10. **`potential/features/potential_pipeline/__init__.py::setup(container)`** — becomes async, mirrors `call_bot/features/trainee/__init__.py::setup()`:
    - Resolve `session = await container.get(RedisPotentialSession)` once.
    - `ManagerAccessMiddleware` (no_access + deactivated from `ManagerAccessTemplates`, `allowed_roles=frozenset({ManagerRole.TRAINEE})`, `data_key="trainee"`) on `router.message.outer_middleware` + `router.callback_query.outer_middleware`.
    - `PrivateChatFilter()` on `router.message.filter` + `router.callback_query.filter`.
    - `TopicFilter(reader=session.get_thread_id)` on both `.filter()` observers.
    - Call `register_all(router)`.

11. **`auto_discover` chain becomes async + takes container:**
    - `call_bot/features/__init__.py::auto_discover(container)` — async.
    - `visa_bot/features/__init__.py::auto_discover(container)` — async.
    - `potential/features/__init__.py::auto_discover(container)` — async.
    - `libs/common/discovery.py::discover_routers(path, package, priority=None, container=None)` — async, introspects `setup()` signature and passes `container` if accepted.

12. **`main.py` lifespan step 5a** (per `.claude/rules/main.md`):
    - Remove `wire_track_a` import + call.
    - After `setup_dishka_aiogram(...)`, iterate: `for r in await discover_call_features(container) + await discover_visa_features(container) + await discover_potential_features(container): dp.include_router(r)`.
    - `create_dp()` no longer calls `auto_discover` internally.

13. **Delete files:**
    - `potential/features/potential_pipeline/handlers/track_a/assembly.py` (wire_track_a no longer needed).
    - `call_bot/features/trainee/templates/access.py` (duplicate).

14. **Update S4 tests:**
    - 5 Track A flow module tests — adapt to new `create_xxx_router()` no-args signature.
    - Handler tests that relied on closure-based on_save → rewrite as @inject handler tests via `MockTelegramBot` + `PotentialMockHolder` (already has `period_service` mock).
    - `tests/libs/flows/*` — update for new contract (no on_save/cancel_to in configs).

15. **Update specs:**
    - `docs/potential/architecture.md` §17 — mark S4b DONE after implementation; update §3.3 (libs/flows contract changed: consumer registers SAVE/CANCEL with @inject).
    - `.claude/rules/project-structure.md` — add `libs/templates/manager_access.py` + `content_filter.py` + `libs/telegram/filters.py::PrivateChatFilter`; remove `potential/features/potential_pipeline/handlers/track_a/assembly.py` + `call_bot/features/trainee/templates/access.py`.
    - `.claude/rules/dependency-injection.md` §22 — simplify: `PeriodServiceProvider` REQUEST scope; no lifespan wiring tricks.
    - `.claude/rules/handlers.md` §34-36 — update Track A pattern descriptions to match new wiring (no wire_track_a; `setup()` includes all sub-routers).
    - `PROGRESS.md` — add Phase S4b entry (created/modified files, how it works, key decisions, test results).

**Constraints — MUST NOT break:**
- `compute_track_a` event fold — identical signature and behavior.
- `PeriodService` 6 methods + 6 narrow Protocols — unchanged.
- Renderers (`track_a_line`, `sub_period`, `sub_coke`, `main_card`, `formatting`) — unchanged.
- Templates (`period_templates.py`) — unchanged.
- Events written to `candidate_events` — identical payloads.
- PM-S4-1..10 guard-rails — ALL preserved:
  - PM-S4-1: `OnSelected` / `CancelTo` signatures with `entity_id` — now the consumer-registered @inject handler receives entity_id from `build_save_context` / `build_date_context`.
  - PM-S4-3: cancel paths use `state.set_state(None)`, not `state.clear()` — consumer-registered CANCEL handler does this.
  - PM-S4-5 / PM-S4-6: FK/ContactNotFound races unhandled by design — middleware logs, trainee sees no error.
  - PM-S4-7..10: unchanged (repo-level + service docstrings).
- Test count ≥ 1697 (current Phase S4 baseline) after refactor.

**Task breakdown (plan writer expands into TDD steps):**
1. Create `libs/templates/manager_access.py` + `content_filter.py` (bilingual).
2. Update `libs/templates/topic.py` (add uz translations).
3. Add `PrivateChatFilter` to `libs/telegram/filters.py` + unit tests.
4. Delete `call_bot/features/trainee/templates/access.py`; update imports in call_bot trainee + tests.
5. Refactor `libs/flows/text_input_llm.py` (remove on_save/cancel_to/llm arg; expose `build_save_context`; @inject LLM).
6. Refactor `libs/flows/date_picker.py` (remove on_selected/cancel_to; expose `build_date_context`).
7. Refactor `libs/flows/preconfirm.py` (similar).
8. Update `libs/flows/` tests for new contract.
9. Rewrite 5 Track A flow modules as `create_xxx_router()` no-args + @inject SAVE/CANCEL handlers.
10. Update `potential/features/potential_pipeline/handlers/__init__.py::register_all` to include 6 Track A routers with per-router ContentFilterMiddleware on period_cancel + coke_stop only.
11. Rewrite `potential/features/potential_pipeline/__init__.py::setup(container)` — async, middleware + filters + register_all.
12. Make `auto_discover(container)` async chain (call_bot, visa_bot, potential) + update `libs/common/discovery.py`.
13. Update `main.py` lifespan — remove wire_track_a, add async auto_discover loop.
14. Delete `potential/features/potential_pipeline/handlers/track_a/assembly.py`.
15. Update S4 tests for new router shape.
16. Update specs + rules + architecture + PROGRESS.md.
17. Run full post-work sequence (/lint → /test-quality → /audit → /commit → /progress).

#### Phase S5: Track B — analyses + treatment + retake
**Context:** Second track with doctor verdicts (ok / treatment / rejected). Treatment cycle (text input + end date) + retake uses same flows recursively. Режим 3 "Не подходит" on main card after doctor rejection.
**Bilingual UI (MANDATORY):** sub-card titles (analyses/treatment), doctor-verdict buttons (`[✅ Всё ок]`, `[🤒 Лечение]`, `[🔴 Не подходит]`), Режим 3 card banner + reason display, "пересдача"/"продлить"/"не лечилась" texts, all HintTables — all via `_t(ru, uz)`.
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
   - **docs/potential/analyses-flow.md**: verify ALL cards + all flows + verdict logic match.
   - **docs/potential/main-card.md**: verify Track B states table + Режим 3 rendering.
   - **docs/potential/db-schema.md**: verify `action_scheduled(analysis|treatment)`, `action_extended`, `action_cancelled(no_show|not_treated)`, `analysis_submitted`, `analysis_result(ok|treatment_needed|rejected)`, `contact_rejected`.
   - **docs/potential/architecture.md**: mark S5 DONE in §17.
   - **.claude/rules/project-structure.md**: add Track B handlers + templates.

#### Phase S6: Track C + finals (programme / not joined / archive / queue)
**Context:** All finalization paths. `[💭 Другое]` track with exclusivity rule (blocks А/Б). `[🏁 Финал]` with preconditions. Archive with auto-criteria suggestions. Return to queue with history suggestion. `PreconfirmTextInputFlow` used for archive + callback-flow.
**Bilingual UI (MANDATORY):** all mode banners (Режим 2/4/5), exclusivity popups, finale preconditions popup, archive auto-criteria `Suggestion.label` texts, callback-flow history suggestions, confirmation cards — all via `_t(ru, uz)`. The two `PreconfirmTextInputFlow` instances MUST localize both `suggestion_builder` labels AND inner `text_input` prompts.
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
   - **docs/potential/other-flow.md**: verify all flows + exclusivity.
   - **docs/potential/final-flow.md**: verify conditions + two buttons + Mode 4/5.
   - **docs/potential/archive-flow.md**: verify auto-criteria + doctor-reject reuse + manual fallback via Preconfirm.
   - **docs/potential/callback-flow.md**: verify history suggestion + 30-day available_from.
   - **docs/potential/main-card.md**: verify Modes 2/4/5.
   - **docs/potential/db-schema.md**: verify `action_scheduled(other)`, `contact_joined_program`, `contact_not_joined_program`, `contact_archived`, `contact_returned_to_queue` payloads.
   - **docs/potential/architecture.md**: mark S6 DONE in §17.
   - **.claude/rules/project-structure.md**: add Track C + archive + callback + final handlers.

#### Phase S7: History + filters + polish
**Context:** Final UX polish. `[📜 История]` sub-card with chronological event log + session separators (different trainees). 10 filter categories with live counts + menu UI. Pagination refinement. Any remaining edge cases.
**Bilingual UI (MANDATORY):** session-separator text, event-type emoji+label mapping, 10 filter category names, "Сбросить"/"Назад", filter counts header (`Потенциальные (5/47 • Фильтр: ⏳ Ждут месячные)`), plural forms via `_plural_ru` / `_plural_uz` — all via `_t(ru, uz)`. Final completion check (see architecture §0) MUST pass: zero hardcoded Russian UI strings outside templates/constants.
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
   - **docs/potential/history.md**: verify chronology rendering + session separators + visibility rules.
   - **docs/potential/potential-list-ui.md**: verify filter menu + counts + header + all 10 categories.
   - **docs/potential/main-card.md**: verify top block polish (BMI, phone icons, truncation).
   - **docs/potential/architecture.md**: mark S7 DONE in §17. Celebrate completion.
   - **.claude/rules/project-structure.md**: add history + filter handlers/templates.
   - **.claude/rules/testing.md**: add potential scenario tests + property tests for `compute_*`.
   - **CLAUDE.md**: update potential section to note all 7 phases shipped.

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
