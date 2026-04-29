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
All phases S1a–S11 DONE. New pipeline package `potential/` alongside `call_bot/`. Full architecture: `docs/potential/architecture.md`. Business specs: `docs/potential/*.md`. See `CLAUDE.md` for the per-phase done summary and `docs/plans/` for implementation plans.

<!-- Phase S11 DONE 2026-04-28 -->
#### Phase S11 (DONE 2026-04-28): List UI overhaul — readability pass per `docs/potential/potential-list-ui.md`

**Source of truth:** `docs/potential/potential-list-ui.md` — the spec describes EVERY detail (header format, name shortening rules, all state texts, sorting, filter presets, button colors, popups, empty states, pre-mortem). The implementation plan = HOW to ship the spec, not WHAT to ship. Read the spec first, then write the plan.

**Workflow BEFORE writing code (MANDATORY per `CLAUDE.md` §"Development workflow" + this file §3.1):**
1. **Skip brainstorm** — scope is fully defined by `docs/potential/potential-list-ui.md`. No design decisions left.
2. **Write implementation plan** at `docs/plans/2026-04-XX-phase-s11.md` using `superpowers:writing-plans` skill format. Plan covers task breakdown + TDD steps + file list. Reference the spec for any "what should this look like" question.
3. **Read 14 skills in main context** per §2.1 + §2.2 — same skip set as S9/S10 (skip `fastapi-patterns`, `docker-patterns`, `docker-networking-images`; rendering + Redis + tests-heavy phase). Update plan in-place after each skill read.
4. **Pre-mortem (PM-S11-N entries)** — already enumerated in spec §10 (PM-S11-1 through PM-S11-14). Plan must reference each by ID with concrete mitigation step. Don't re-derive.
5. **Execute** — main context only, no subagents per `CLAUDE.md` post-work rule.
6. **Post-work cycle** — standard sequence at the end.

**Scope:** rewrite list rendering + filter UX per spec. No new business logic, no DB schema changes, no new event types. Pure UX/rendering refactor + filter consolidation. Closes the readability gap surfaced during S9 manual UAT (long absolute dates, 10-button filter overload, no priority signal).

**Key changes (each detailed in spec):**
1. **Header** — `🗓 пн, 27 апреля · N в работе` (day-of-week + relative count). With active filter: `· фильтр: 📌 На сегодня (9)`. No category counters in header (they live in filter menu).
2. **Name shortening** — one word as-is, two+ words → `Имя Ф.` / `Имя Ф. О.`. Bold name via `<b>`.
3. **Relative dates everywhere** — `М через 3 дня`, `задержка 7 дней`, `закончилось 5 дней назад`, `ещё 8 дней`. Absolute `DD.MM.YYYY` only in open card (precision matters there).
4. **Remove `⚠️`** — words `задержка` / `не пришла` / `закончилось` / `просрочено` carry overdue meaning. Existing templates `⏳⚠️ Задержка...` / `🧪⚠️ Должна была...` / `🤒⚠️ Лечение...` get the icon stripped.
5. **Track-based grouping (no visual headers)** — order: 🆕 → 🌙 → 🧪 → 🤒 → 💊 → 💭 → 💤 → 🔴 → 🏁❌. Within group: overdue first (DESC by days), then upcoming (by closeness). Category visible per-row by emoji prefix; no `━━━ HEADER ━━━` dividers.
6. **Two-track cards** — variant Б from spec: name on its own line, each active track with `↳` indent below.
7. **Filter reduced 10 → 5** — `📌 На сегодня` (new + overdue + today events, computed) + `🌙 Месячные` (full Track A) + `🧪 Анализы` (full Track B) + `💤 Простаивают` + `🔴 Отказы` (`REJECTED` + `NOT_JOINED` merged). Default view = `📌 На сегодня` on `/start`.
8. **Active filter on main keyboard** — `[🎯 Фильтр]` blue without filter, `[🎯 На сегодня]` green with active filter name. Same `style="success"` semantic as the inline-tab anchor.
9. **Pagination icons** — `[◀]` / `[▶]` show category emoji of last/first card on adjacent page. `⏮` / `⏭` no icon. Colors: green (live), red (dead-end). Popup texts on red — see spec §2.2.
10. **Refresh button `🔄`** — blue, beside filter. Re-renders with fresh data, **preserves** filter + page.
11. **LLM-shrink Track C description ≤20 chars** at save time — `GeminiLLMNormalizer` prompt update + hard `[:20]` clamp post-LLM. Removes truncate `…` from list rendering.
12. **Finals 🔴 / 🏁❌ in main list (bottom)** — `🔴 N дней назад` / `🏁❌ N дней назад`. Newest at top within finals block. NOT in filter `📌 На сегодня`.
13. **Empty state per filter** — `✨ Все на сегодня разобраны!` etc. (see spec §4). When list is empty: only filter button + 🔄 button visible, no number row, no pagination.
14. **Filter persistence** — `RedisPotentialSession.PotentialUIState.current_filter` migrated from old 10-value enum to new 5-value enum (mapping in spec §9.4). Fallback on unknown old value → default.

**Files under impact** — see spec §9.3 for the full file list. High-level:
- `potential/services/track_state/` — new pure functions: `priority.py`, `sort_key.py`, `formatting.py` (relative dates).
- `potential/features/potential_pipeline/templates/` — modified: `list.py`, `period_templates.py`, `analysis_templates.py`, `track_c.py`, `filter_menu.py`.
- `potential/features/potential_pipeline/render/` — modified: `list_view.py`, `formatting.py`, `track_a_line.py`, `track_b_line.py`.
- `potential/features/potential_pipeline/callbacks.py` — new `PotRefresh` callback.
- `potential/features/potential_pipeline/handlers/list.py` — refresh handler, popups for red pagination buttons.
- `potential/services/llm_normalizer.py` — Track C prompt update + post-LLM clamp.
- `potential/repositories/redis_potential_session.py` — `current_filter` migration logic.
- `potential/models/enums.py` — `FilterCategory` reduced to 5 values; old values get a migration map.
- New tests in `tests/potential/features/potential_pipeline/render/` and `tests/potential/services/track_state/`.

**Drift-locks (MANDATORY tests, per spec §10):**
- Walk every `TrackStateKind` enum value → assert there's a relative-date template for it.
- Walk every `FilterCategory` enum value → assert there's an empty-state text + label for it.
- Source-grep for `⚠️` in `potential/features/potential_pipeline/templates/` → must return 0 matches (spec §11).
- Hypothesis test for name shortening: 1-word, 2-word, 3-word, 4-word RU + UZ names.

**Manual UAT after fix (mandatory before merge to main):**
1. `/start` → list opens with `📌 На сегодня` filter active by default. New contacts (🆕) at top, then overdue, then today events.
2. Open contact «Б Анализы сданы (вердикт)» → close back to list → SAME filter + SAME page restored.
3. Switch filter to `🌙 Месячные` → list re-rendered, only Track A active. Counter in filter button shows correct number.
4. Pagination: navigate to page 2 → `[◀]` shows last category from page 1, `[▶]` shows first category from page 3 (or red if no page 3).
5. Click red `[⏮]` on page 1 → popup `Вы на первой странице`. RU + UZ both verified (`_lang_var.set("uz")`).
6. Two-track contact (e.g. «Д Лечится» with both 💊 and 🤒) → rendered with `↳` marker on two rows.
7. Track C contact → description ≤20 chars (LLM normalized).
8. Empty state: clear filter to `📌 На сегодня`, finish all today's contacts → `✨ Все на сегодня разобраны!` shown, no number buttons, no pagination.
9. `🔄` button → re-renders preserving filter + page. New webhook event mid-session → next 🔄 surfaces it.
10. Bilingual: every popup, header, empty state checked in UZ via `_lang_var.set("uz")`.

**Update specs and rules (MANDATORY — part of phase completion per rule 1.1)**
- `docs/potential/potential-list-ui.md` — already rewritten as part of S11 (this file IS the spec). Mark as "Phase S11" applied.
- `docs/potential/architecture.md` — add §21 "List view (Phase S11)" — pointer to `potential-list-ui.md`. Brief summary of architectural changes (track-based grouping, computed filter `today_inbox`, filter consolidation 10→5).
- `.claude/rules/templates.md §11` — note that `⚠️` icon is FORBIDDEN in track-state templates (spec §11). Words carry the meaning.
- `.claude/rules/handlers.md` — add `PotRefresh` callback prefix to the prefix uniqueness inventory (currently 12 prefixes). New prefix proposal: `r` (single char to save callback_data budget).
- `.claude/rules/dependency-injection.md` — no change (no new providers).
- `CLAUDE.md` — append S11 DONE bullet next to S10.
- This file (development-plan.md) — remove S11 from pending; bump done range to "S1a–S11 DONE".

**Post-work:** standard cycle (`/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` (or manual 6-pass) → `/commit` → `/progress`).

**Persistent rules that survive S9 (still apply to any future phase):**

**State persistence rule (MANDATORY):** every piece of per-user / per-session state (FSM data, flow-in-progress data, session fields, caches with semantic meaning, locks, counters) lives in Redis. Zero in-memory module-level dicts or sets holding user data. Bot restart must NOT lose any in-progress trainee flow. aiogram FSM uses `RedisStorage`; custom state uses `Redis` Hash/String keys with explicit key schemas. Only truly transient process-local state is allowed in memory: `asyncio.Task` strong-reference sets (`_pending: set[Task]` with `add_done_callback(set.discard)`) and TTLCaches where the cache miss is acceptable post-restart (e.g. denied-user lookup cache).

**Bilingual UI rule (MANDATORY):** every UI-text the trainee sees — topic titles, message bodies, button labels, placeholders, popups, hints, auto-criteria suggestions — MUST go through `libs.i18n._t(ru, uz)`. The language is picked from `_lang_var` ContextVar (set by `LangMiddleware` from `event.from_user.language_code`, default `ru`). Hardcoded Russian strings in `potential/` are forbidden except: persisted values (event_type, reason_code, FilterCategory — stability rule PM-1), log event names (snake_case), exception messages, code comments/docstrings. Existing enum values (City, BloodType) use the `_city_display()`/`_blood_type_display()` helpers in `libs/i18n.py`. Every templates file MUST have at least one test that asserts the UZ branch via `_lang_var.set("uz")`. See `docs/potential/architecture.md §0` for full details.
