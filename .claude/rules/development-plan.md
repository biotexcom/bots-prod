# Development Plan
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
- **Default:** `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s)
- **Full suite:** `pytest tests/` (identical after S4c single-bot collapse)
### 3.2 Post-work sequence — STRICTLY SEQUENTIAL (MANDATORY — never skip, never reorder, never parallel)
Execute each command in the exact numbered order. Wait for the previous command to finish + fix its findings before starting the next. No parallel execution of the numbered steps themselves.

**Subagent rule:** steps 1, 2, 3, 5, 6 MUST run in the main context — NO subagent delegation (main context knows project conventions; subagents summarize and lose details). Step 4 is the ONLY exception — subagents are REQUIRED there because review requires independent evaluation, and the main context cannot give a fresh look at code it just wrote (confirmation bias).

1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues — main context only — THEN proceed
2. `/test-quality` — hypothesis + manual mutation analysis — main context only — THEN proceed
3. `/audit` — complexity, dead code, security, typing, error handling — main context only — THEN proceed
4. `/pr-review-toolkit:review-pr` — **subagents REQUIRED** (the only step where they're allowed). Review needs independent evaluation — fresh context catches the confirmation bias that the author cannot. Each agent does ONE pass (code-review / simplifier / silent-failure / type-design / comment / test-coverage) on the full `main..HEAD` diff. Parallel OK — they don't share state. If the tool is unavailable, fall back to manual 6-pass review in main context. Fix every finding — THEN proceed.
5. `/commit` — commit the result — main context only — THEN proceed
6. `/progress` — update PROGRESS.md — main context only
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
All phases S1a–S8 DONE. New pipeline package `potential/` alongside `call_bot/`. Full architecture: `docs/potential/architecture.md`. Business specs: `docs/potential/*.md`. See `CLAUDE.md` for the per-phase done summary and `docs/plans/` for implementation plans.

**Persistent rules that survive S8 (still apply to any future phase):**

**State persistence rule (MANDATORY):** every piece of per-user / per-session state (FSM data, flow-in-progress data, session fields, caches with semantic meaning, locks, counters) lives in Redis. Zero in-memory module-level dicts or sets holding user data. Bot restart must NOT lose any in-progress trainee flow. aiogram FSM uses `RedisStorage`; custom state uses `Redis` Hash/String keys with explicit key schemas. Only truly transient process-local state is allowed in memory: `asyncio.Task` strong-reference sets (`_pending: set[Task]` with `add_done_callback(set.discard)`) and TTLCaches where the cache miss is acceptable post-restart (e.g. denied-user lookup cache).

**Bilingual UI rule (MANDATORY):** every UI-text the trainee sees — topic titles, message bodies, button labels, placeholders, popups, hints, auto-criteria suggestions — MUST go through `libs.i18n._t(ru, uz)`. The language is picked from `_lang_var` ContextVar (set by `LangMiddleware` from `event.from_user.language_code`, default `ru`). Hardcoded Russian strings in `potential/` are forbidden except: persisted values (event_type, reason_code, FilterCategory — stability rule PM-1), log event names (snake_case), exception messages, code comments/docstrings. Existing enum values (City, BloodType) use the `_city_display()`/`_blood_type_display()` helpers in `libs/i18n.py`. Every templates file MUST have at least one test that asserts the UZ branch via `_lang_var.set("uz")`. See `docs/potential/architecture.md §0` for full details.

#### Phase S9: ContentFilterMiddleware refactor — single global instance with feature registration

**Workflow BEFORE writing code (MANDATORY per `CLAUDE.md` §"Development workflow" + this file §3.1):**
1. **Brainstorm** (use `superpowers:brainstorming` if scope changes from below).
2. **Write implementation plan** at `docs/plans/2026-04-27-phase-s9.md` using `superpowers:writing-plans` skill format. The high-level spec below is the INPUT to the plan, not the plan itself.
3. **Read 16 skills in main context** per §2.1 + §2.2 below — same set as S8 (skip `fastapi-patterns`, `docker-patterns`, `docker-networking-images`; this phase is also test+infrastructure-heavy). Update plan in-place after each skill read.
4. **Pre-mortem (PM-S9-N entries)** — at minimum cover: feature forgets to register (drift-lock test handles it), same state registered twice (Task 1 raises `ValueError`), call_bot trainee surface that previously blocked ALL text now passes through if state is set (verify no production regression by running existing call_bot trainee tests), `LangMiddleware` order vs new global ContentFilter (LangMiddleware MUST run first — it sets `_lang_var` which `ContentFilterTemplates` reads).
5. **Execute** — main context only, no subagents per `CLAUDE.md` post-work rule.
6. **Post-work cycle** — standard sequence at the end of this entry.

**Closes:** `bug-S8-01` (`docs/plans/BUGS-FOUND-IN-S8.md`) — `ContentFilterMiddleware` blocks text in `VerdictTreatmentSG.waiting_input` (and ~10 other text-input states across potential pipeline). After S5b/S5c collapsed forum topics into a single private DM, the call_bot trainee `rules=None` block-all middleware fires BEFORE the potential-pipeline per-state middleware, swallowing valid text-input messages with the "Используйте кнопки меню" fallback.

**Problem (today's architecture):** 13 separate `ContentFilterMiddleware` instances are attached across feature sub-routers:
- 1 instance in `call_bot/features/trainee/handlers/__init__.py:35-37` with `rules=None` (block-all), attached to `batch_router` + `card_router` + `disposition_router`.
- 12 instances created by `_text_only_content_filter()` in `potential/features/potential_pipeline/handlers/__init__.py:121-141`, each attached to one text-input flow router (`period_cancel_router`, `coke_stop_router`, `analyses_cancel_router`, `verdict_treatment_router`, `verdict_rejected_router`, `treatment_prolong_router`, `treatment_cancel_router`, `other_text_router`, `other_reschedule_router`, `archive_flow_router`, `return_to_queue_router`, `not_joined_router`).

aiogram dispatches messages through sub-routers in `include_router` order. The `call_bot` trainee router is included BEFORE the `potential_pipeline` router → block-all middleware fires first → text never reaches the potential-pipeline state-specific rules.

**Goal:** ONE `ContentFilterMiddleware` instance attached to `dp.update.outer_middleware` with a single shared rules dict that every feature registers into at startup. Removes the "first sub-router wins" trap.

**Architectural decision (DOCUMENT in `docs/potential/architecture.md §19` + `.claude/rules/middleware.md` §15):** we deliberately deviate from the canonical aiogram pattern (per-router `outer_middleware` with local rules) for two reasons:
1. **Per-router middleware isolation broke after S5b.** Before S5b each feature lived in its own forum topic — different chats meant per-router middleware never collided. After S5b/S5c topics were removed (UX call documented in `docs/potential/architecture.md §17 row 9-10`), trainee + potential pipeline + future features all live in the SAME private DM. The first sub-router's `rules=None` block-all middleware now eats messages destined for the next sub-router's per-state rules — exactly the bug-S8-01 mechanism.
2. **The fallback message "Используйте кнопки меню" is a product UX requirement.** Trainees are first-time bot users; silent dispatcher-fallback ("not handled" log) is unacceptable. We need an active reply when the user types in a callback-only context. This rules out the alternative aiogram-canonical approach (`router.message.filter(F.text)` with no middleware + dispatcher fallback).

A single global middleware that knows ALL feature rules is the application-specific solution. Community references for the canonical pattern (which we deviate from): [aiogram official middleware docs](https://docs.aiogram.dev/en/latest/dispatcher/middlewares.html), [MasterGroosha aiogram-3-guide §filters-and-middlewares](https://mastergroosha.github.io/aiogram-3-guide/filters-and-middlewares/). The deviation is justified BUT must be explicitly documented so future maintainers don't "fix" it back to per-router pattern and re-introduce bug-S8-01.

**Scope:** infrastructure refactor only. NO behavior change for the happy path; trainee callback-only surfaces still get `use_menu_buttons` reply for stray text when no FSM state is active.

1. **Modify `libs/middleware/dialog/content_filter.py`** — make `ContentFilterMiddleware._rules` mutable + add `register(state: str, rule: ContentRule) -> None`. Validation: `register` raises `ValueError` if a state is registered twice with conflicting rules (drift safety — surfaces as a startup error, never silently). Logic in `__call__` becomes uniform across both legacy modes (rules empty / rules populated):
   - `state is None` → block with `default_msg`
   - `state is set` and rule found → check `event.content_type in rule.allowed`
   - `state is set` and no rule → pass through (let dispatcher route to whoever owns this state)
2. **Wire ONE instance in `main.py::create_dp`** — construct once with `default_msg=ContentFilterTemplates.use_menu_buttons()`, attach to `dp.update.outer_middleware(content_mw)` immediately after `LangMiddleware`. Stash on `dp["content_filter_mw"]` so feature `register_all` calls can access it.
3. **Refactor `call_bot/features/trainee/handlers/__init__.py`** — remove the local `ContentFilterMiddleware` instance and the 3 `outer_middleware(content_mw)` attachments on batch/card/disposition. The global instance covers them. No state registrations needed (call_bot trainee surface is callback-only, no text-input flows).
4. **Refactor `potential/features/potential_pipeline/handlers/__init__.py`** — remove `_text_only_content_filter()` + `_attach_text_flow()` helpers. `register_all(parent: Router, content_mw: ContentFilterMiddleware) -> None` accepts the shared middleware and registers ~22 state→`ContentRule({"text"}, send_text)` pairs (one per `waiting_input` / `waiting_manual` state across 12 text-input flows). **AUDIT first** — collect the exact list via `grep -rn "waiting_input\|waiting_manual" potential/features/potential_pipeline/handlers/` and `grep -rn "class .*SG(StatesGroup)" potential/features/potential_pipeline/handlers/`. Pin the count in the plan + drift-lock test. Each `parent.include_router(create_*_router())` line stays — the routers themselves no longer carry middleware.
5. **Update `auto_discover` signature** — VERIFY first via `grep -n "def auto_discover" call_bot/features/__init__.py potential/features/__init__.py` that both already accept `container: AsyncContainer | None = None` (claim from this plan written 2026-04-27 — may have drifted). Add a second optional kwarg `content_mw: ContentFilterMiddleware | None = None`. The shared `register_all` of each feature uses it to register its rules. main.py lifespan passes the global instance.
6. **Drift-lock test (`tests/libs/middleware/test_content_filter_drift.py`)** — boot the production container + dispatcher, walk every `StatesGroup` subclass exported under `potential.features.potential_pipeline.handlers.*` looking for `waiting_input` / `waiting_manual` states, assert each is registered in the global `ContentFilterMiddleware._rules` dict. Catches "added a new flow but forgot to register its state".
7. **Tests (MANDATORY)**:
   - **Update existing handler tests** in `tests/potential/features/potential_pipeline/handlers/track_*/` that boot per-flow Dispatchers — they now need to inject the shared middleware (or skip ContentFilter entirely if the test exercises a callback-only path).
   - **Update `tests/call_bot/features/trainee/handlers/test_*`** that asserted middleware count on batch/card/disposition routers — count drops from 1 to 0 (now global).
   - **New unit tests** `tests/libs/middleware/test_content_filter_global.py` — pos+neg per scenario: state=None blocks, state with allow-text rule passes text, state with allow-text rule blocks photo, state with no rule passes through (dispatcher decides).
   - **Remove `@pytest.mark.xfail`** from `tests/potential/scenarios/test_regression_S7uat.py::test_regression_text_not_blocked_in_waiting_input`. Test must turn green.
   - **Mark `bug-S8-01` resolved** in `docs/plans/BUGS-FOUND-IN-S8.md` (move from "Active xfails" to "Resolved" table with a one-line note + closing commit hash).
8. **Update specs and rules (MANDATORY — part of phase completion per rule 1.1)**
   - `.claude/rules/middleware.md` §15 — replace per-router `ContentFilterMiddleware` examples with the global-instance + `register(state, rule)` recipe.
   - `.claude/rules/templates.md` §12 — table for `libs/templates/content_filter.py` stays as-is (templates didn't change), but add a note that `ContentRule` registration now happens in feature `register_all`.
   - `.claude/rules/handlers.md` §32 (potential pipeline handlers) — replace the `_attach_text_flow` description with the global-registration pattern.
   - `docs/potential/architecture.md` — add §19 "ContentFilterMiddleware (Phase S9)" with the registration recipe + drift-lock contract.
   - `CLAUDE.md` — add S9 DONE bullet next to S8.

**Post-work:** standard cycle (`/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` (or manual 6-pass) → `/commit` → `/progress`).



