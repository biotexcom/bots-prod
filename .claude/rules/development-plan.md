какикак# Development Plan
All content in this file MUST be in English.
## 1. Rules
### 1.1 Spec files = business logic (MANDATORY)
Files in `docs/call/` describe **business logic**, not code. Single source of truth for business rules (button texts, colors, statuses, timers, streak thresholds, disposition effects).
- **After every phase:** update specs to match implementation. Delete outdated, add new behavior
- **In every phase plan:** last task MUST list which `docs/call/` files to create or update
- A phase is NOT complete until specs match the code
### 1.2 Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes.
### 1.3 Language (MANDATORY)
All rules, plans, phase descriptions, and comments in this file — English only.
## 2. Plan writing
### 2.1 Skill checklist BEFORE writing plan
Read each global skill **in full** (SKILL.md + all references/), ONE BY ONE. After reading each — check the plan idea against it. Then move to next skill. 1M context fits everything. Skipping is **not allowed**.
Skills to read before writing:
1. `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no God classes
2. `~/.claude/skills/python-performance/SKILL.md` — data structures, no O(n²), caching
3. `~/.claude/skills/supabase-postgres-best-practices/SKILL.md` — indexes, data types, N+1
4. `~/.claude/skills/python-layered-architecture/SKILL.md` — layers, imports direction, placement
5. `~/.claude/skills/python-idioms/SKILL.md` — anti-patterns, modern syntax
6. `~/.claude/skills/async-python-patterns/SKILL.md` — fire-and-forget, blocking, cancellation
7. `~/.claude/skills/error-handling-patterns/SKILL.md` — bare except, swallowed errors
8. `~/.claude/skills/fastapi-patterns/SKILL.md` — DishkaRoute, FromDishka, response_model+from_attributes, auth via dishka_container, error codes
### 2.2 Plan review AFTER writing, BEFORE implementation
Read remaining skills one by one. After each — re-check the plan, report issues, fix:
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
4. **Execute** — ALWAYS `superpowers:subagent-driven-development` (one subagent per task, two-stage review after each)
5. **Post-work** — mandatory sequence below
6. **/clear** between phases — previous phase context is noise
### 3.2 Post-work sequence (MANDATORY — never skip, never reorder)
1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — run all tests, fix failures
3. `/test-quality` — hypothesis + manual mutation analysis
4. `/audit` — complexity, dead code, security, typing, error handling
5. `/pr-review-toolkit:review-pr` — multi-agent diff review
6. `/commit` — commit the result
7. `/progress` — update PROGRESS.md
## 4. Pending phases
### call_bot
Completed: Phases 17–73. See `git log --oneline` + `docs/plans/` + `PROGRESS.md`.
#### Phase 74: Migrate enums to Russian display values
Enums currently store Uzbek values (`Toshkent`, `Andijon`, `bilmayman`, `ko'proq`). Migrate to Russian for consistency — Russian is the primary language, Uzbek gets mapping.
1. **City enum** — `Toshkent` → `Ташкент`, `Andijon` → `Андижан`, etc. All 14 regions
2. **DB migration** — UPDATE all `city` values in `contacts` and `contacts_trash` tables
3. **CesareanCount enum** — `ko'proq` → `3+` or Russian equivalent. Evaluate during planning
4. **BloodType enum** — `bilmayman` → `Не знаю`. Standard values (I+, II-, etc.) stay as-is
5. **CesareanCount enum → integer** — remove StrEnum, store as integer 0–5. DB migration: `"0"→0, "1"→1, "2"→2, "ko'proq"→3`. Change column type text → integer
6. **Uzbek mapping** — add ru→uz translation dict in `libs/i18n.py`. Display language depends on Telegram `language_code` (set by LangMiddleware). Used in: bot card (`lang=uz`), Mini App (`language_code=uz`), Google Sheets (always Uzbek)
7. **Tighten model types** — `contact.py` + `contact_trash.py`: `city: str` → `City | None`, `blood_type: str` → `BloodType | None`, `cesarean_count: CesareanCount` → `int | None`. Update `contact_card.py` templates, `render_card.py`, `sheets_report_service.py` (remove `.value` for cesarean), `import_service.py` (validate int range instead of enum set)
8. **Normalize names to Title Case** — DB migration: UPDATE `contacts.name` and `contacts_trash.name` to Title Case (each word capitalized: `МУХАББАТХОН` → `Мухаббатхон`, `мухаббатхон абдурахманова` → `Мухаббатхон Абдурахманова`). Also enforce Title Case on save in API (Phase 75) and import (import_service)
9. **Update all references** — templates, card rendering, sheets report, tests
Rules to update: `database.md` (enum values), `project-structure.md` (i18n mapping)
Specs to update:
- `docs/call/trainee/contact-funnel.md` — enum values in disposition tables
- `docs/call/trainee/edit-contact.md` — CesareanCount buttons (integer instead of enum), City/BloodType display values
- `docs/call/trainee/sheets-sync.md` — column examples with new Russian values, Uzbek display note
- `docs/call/trainee/telegram-message.md` — City display example
- `docs/call/system/sip-cause-codes.md` — if any enum display values referenced
New spec to create:
- `docs/call/system/i18n-mapping.md` — complete ru↔uz mapping table for all enum values (City, BloodType, CesareanCount labels)
#### Phase 75a: DB migration + API endpoints
1. **DB migration** — new `contact_phones` table (contact_id FK, phone, country_code, is_primary, has_telegram, telegram_username, has_whatsapp) + `contact_phones_trash` (same schema, FK → contacts_trash). Migrate existing `contacts.phone` → first row in `contact_phones` as primary. Drop `contacts.phone` column. Update `move_to_trash` RPC to copy phones to `contact_phones_trash` before deleting contact
2. **ContactPhone model** — `call_bot/models/contact_phone.py`: Pydantic model for `contact_phones` table row
3. **Phone repository** — `call_bot/repositories/contact_phone_repo.py`: CRUD for `contact_phones` (get by contact_id, upsert batch, delete)
4. **initData auth** — `call_bot/api/routes/webapp/auth.py`: HMAC-SHA-256 validation of Telegram initData (header `Authorization: tma <initData>`). Auth schemas in `schemas.py`: `TelegramUser`, `InitData`. Dependency returns `TelegramUser`
5. **Access check** — `contact.assigned_to == telegram_id` from initData, otherwise 403. Prevents editing other trainees' contacts
6. **API file structure** — `call_bot/api/routes/webapp/`: `__init__.py` (router assembly), `form.py` (GET + PUT анкета), `schemas.py` (`FormResponse`, `FormUpdateRequest`, `PhoneData`, `TelegramUser`, `InitData`), `auth.py`
7. **`GET /api/webapp/form/{contact_id}`** — returns JSON with 8 fields + phones array
8. **`PUT /api/webapp/form/{contact_id}`** — accepts JSON with fields + phones array, validates all per spec rules, `name.title()` before save. Single submit — MainButton sends everything at once, server resolves phone diff (added/changed/deleted)
9. **Error responses** — 422 with error codes (e.g. `age_out_of_range`), 404 contact not found, 401 invalid initData, 403 not your contact. No bilingual texts — frontend resolves error codes to user's language
10. **Tests** — pytest for each endpoint, validation rules, auth, access check, phone diff logic
Business logic spec: `docs/webapp/edit-form.md`
Rules to update: `project-structure.md` (webapp/ API, contact_phone model/repo), `database.md` (contact_phones table)
New spec to create:
- `docs/call/system/contact-phones.md` — contact_phones table schema, FK, primary logic, migration from contacts.phone
#### Phase 75b: Bot code migration to contact_phones
Depends on: Phase 75a (contact_phones table + API ready)
1. **Contact model** — `contact.py`: remove `phone: str`, add `phones: list[ContactPhone]`. Update all code that reads `contact.phone`
2. **contact_repo.py** — JOIN with `contact_phones` or separate query in `get_by_id`, `assign_batch`, `get_assigned_contacts`
3. **call_service.py** — `directCall` gets primary phone from `contact.phones` instead of `contact.phone`
4. **render_card.py** — show primary phone + Telegram/WhatsApp icons from `contact.phones`
5. **sheets_report_service.py** — primary phone from `contact.phones`
6. **import_service.py** — insert phone into `contact_phones` instead of `contacts.phone`
7. **Tests** — update all tests that use `contact.phone`, mock ContactPhone data
Rules to update: `handlers.md` (card shows multiple phones)
Specs to update:
- `docs/call/trainee/edit-contact.md` — phones now multiple, add/edit/delete/primary logic
- `docs/call/trainee/sheets-sync.md` — primary phone from contact_phones table
- `docs/call/trainee/call.md` — directCall uses primary phone from contact_phones
#### Phase 76: Bot integration (edit button + webhooks)
Depends on: Phase 75 (API) + Webapp W1–W3 (form ready)
1. **✏️ button in card** — `WebAppInfo(url=...)` inline button, appears after CALL_ANSWER and with ANSWER result
2. **CALL_ANSWER webhook handler** — on CALL_ANSWER event update card, show ✏️ button. Parse meta (contact_id, telegram_id) same as CALL_END
3. **web_app_data handler** — bot receives data after save → re-renders card with updated data
4. **CALL_END during editing** — store result, show disposition buttons after Mini App closes
5. **Tests** — mock_server tests for new handlers
Rules to update: `handlers.md` (Mini App, CALL_ANSWER handler), `project-structure.md` (webapp/ directory)
Specs to update:
- `docs/call/trainee/call.md` — CALL_ANSWER state, Mini App flow, CALL_END during edit
- `docs/call/trainee/contact-funnel.md` — edit mode interaction with disposition
#### Phase 77: Migrate Postgres to local Docker
Prerequisite: upgrade AWS t3.micro → t3.small (2GB RAM). Then:
1. **Add Postgres to docker-compose.yml** — `postgres:17` image, named volume for data persistence, healthcheck
2. **Migrate data** — `pg_dump` from Supabase prod → `pg_restore` into local Postgres. Recreate schemas (`call_bot`, `visa_bot`, `public`), RPC functions, indexes
3. **Replace Supabase SDK with asyncpg** — rewrite all repositories (contact_repo, manager_repo, girl_repo, passport_repo, etc.) from `.table().select().eq().execute()` to parameterized SQL. ~15 repo files
4. **Update InfraProvider** — replace `acreate_client(url, key)` with `asyncpg.create_pool(dsn)`. Change DI type from `AsyncClient` to `asyncpg.Pool`
5. **Update .env** — replace `SUPABASE_URL`/`SUPABASE_KEY` with `DATABASE_URL=postgresql://user:pass@localhost:5432/bots`
6. **pg_dump backup cron** — daily backup to `/backups/` volume, keep 7 days
7. **Remove supabase dependency** — delete `supabase` from `pyproject.toml`, remove Supabase CLI usage
Rules to update: `database.md` (asyncpg patterns), `dependency-injection.md` (Pool instead of AsyncClient), `project-structure.md`
#### Phase 78: Migrate Redis to local Docker
1. **Add Redis to docker-compose.yml** — `redis:7-alpine` image, named volume for AOF persistence
2. **Update .env** — `REDIS_URL=redis://redis:6379/0` (Docker network, not remote)
3. **Verify FSM storage + call state + webhook store** — all work on local Redis
4. **Remove remote Redis dependency** — update connection config
Rules to update: `main.md` (Redis connection)
#### Phase 79: Telegram webhook (replace polling)
1. **Add webhook endpoint** — `POST /webhook/telegram` in `api_main.py`, process updates via `dp.feed_webhook_update()`
2. **Register webhook** — `bot.set_webhook(url)` at startup, `bot.delete_webhook()` at shutdown
3. **Caddy route** — add `reverse_proxy /webhook/telegram api:8000` alongside existing Unitalk route
4. **Remove polling** — delete `dp.start_polling()` from `main.py`, bot process no longer needed as separate container (merge into API)
5. **Fallback** — keep polling mode for dev (`DEBUG=True` → polling, prod → webhook)
Rules to update: `main.md` (webhook mode), `project-structure.md`
#### Phase 80: Merge dead-number dispositions into one button
Currently 2 buttons for dead numbers: `🚫 Номер не существует` + `❌ Неправильный номер`. Девушки путаются — оба в мусор. Merge into one: `🚫 Номер мёртвый` / `🚫 Raqam ishlamaydi`. Covers: не существует, неправильный, не зарегистрирован.
1. **Replace 2 dispositions with 1** — remove `NOT_EXISTS` + `WRONG_NUMBER` from `Disposition`, add `DEAD_NUMBER = "dead_number"`. Update `NOT_REACHED_DISPOSITIONS`, `TRASH_DISPOSITIONS`
2. **Template** — replace `btn_not_exists()` + `btn_wrong_number()` with `btn_dead_number()`: `🚫 Номер мёртвый` / `🚫 Raqam ishlamaydi`
3. **Render** — replace 2 entries in `_NOT_REACHED_BUTTONS` with 1: `(Disposition.DEAD_NUMBER, DispositionTemplates.btn_dead_number)`
4. **TrashReason** — replace `NOT_EXISTS` + `WRONG_NUMBER` with `DEAD_NUMBER`. Update `move_to_trash` callers
5. **Backward compat** — old `not_exists`/`wrong_number` values in DB still work for display (add to `_SELECTED_TEXT` as aliases)
6. **Sheets** — update `_SELECTED_TEXT` and `_SHEETS_POTENTIAL_ICON` if needed
7. **No DB migration** — disposition stored as text, old values display fine
Rules to update: `handlers.md` (disposition count 7→6)
Specs to update: `docs/call/trainee/contact-funnel.md` (merge rows), `docs/call/system/sip-cause-codes.md`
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
