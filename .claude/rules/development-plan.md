тепекакикак# Development Plan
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
3. `~/.claude/skills/postgres-patterns/SKILL.md` — asyncpg CRUD, Pool DI, indexes, data types, N+1, batch inserts, Docker Postgres, testing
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
### 3.1a Test scope (MANDATORY)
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
Completed: Phases 17–76a. See `git log --oneline` + `docs/plans/` + `PROGRESS.md`.
#### Phase 77a: Rewrite call_bot repositories to asyncpg
Scope: call_bot only. visa_bot stays on Supabase. Dev/test on local Postgres (already installed). Design: `docs/plans/2026-04-06-phase77a-design.md`
1. **Config** — add `database_url: str` to Settings. Keep `SUPABASE_URL`/`SUPABASE_KEY` for visa_bot. Envs: prod `DATABASE_URL=postgresql://bots:PASSWORD@postgres:5432/bots`, local `.env.test` has `DATABASE_URL` (dev bot) + `DATABASE_TEST_URL` (pytest)
2. **InfraProvider** — add `asyncpg.create_pool(dsn)` as `Pool` (APP scope). Keep Supabase `AsyncClient` for visa_bot
3. **Move + refactor manager** — `libs/repositories/manager_repo.py` → `call_bot/repositories/manager_repo.py`. Move protocols from `libs/repositories/protocols.py` → `call_bot/repositories/protocols.py`. Move `libs/providers/manager.py` → `call_bot/providers/manager.py`. Schema changes: `name` → `pseudonym`, `password` → `unitalk_password`, add `email_password`, add `unitalk_login` (13 columns total, see design doc)
4. **Rewrite call_bot repos** — `contact_repo.py`, `contact_phone_repo.py`, `manager_repo.py`: `.table().select().eq()` → `pool.fetch("SELECT ... WHERE $1", ...)`. RPC calls → `pool.fetchval("SELECT call_bot.assign_batch($1,$2,$3)", ...)`
5. **Update call_bot providers** — `AsyncClient` → `Pool` in all call_bot provider signatures
6. **Remove @stamina.retry** from call_bot repos (localhost, no network failures)
7. **Migration SQL** — `call_bot.managers` table (13 columns: id, telegram_id, pseudonym, real_name, email, email_password, spreadsheet_id, unitalk_login, unitalk_password, sip_line, role, is_active, created_at) + seed trainee data
8. **Rename refactor** — update all `manager.name` → `manager.pseudonym` and `manager.password` → `manager.unitalk_password` across codebase (templates, handlers, tests)
9. **Tests** — replace `supabase` fixture with `asyncpg.Pool` to local test DB for call_bot tests
Rules to update: `database.md` (asyncpg patterns), `dependency-injection.md` (Pool + AsyncClient coexistence), `project-structure.md` (manager move)
#### Phase 77b: Docker Postgres + prod deployment + migration runner
Prerequisite: upgrade AWS t3.micro → t3.small (2GB RAM).
1. **Rewrite migrations** — delete all 16 old Supabase migrations (`001_initial.sql`...`drop_contacts_phone.sql`) + delete `setup_local.sql`. Create single `db/migrations/call_bot/001_init.sql` = final schema (clean, no Supabase grants/roles). Future changes: `002_xxx.sql`, `003_xxx.sql` etc.
2. **`db/migrate.py`** — migration runner: creates `applied_migrations` table, scans `db/migrations/call_bot/*.sql`, applies new ones in order. Runs at bot/API startup before any DB access
3. **Add Postgres to compose.yaml** — `postgres:17` image, named volume, healthcheck, `depends_on` for bot/api, `logging: journald` (tag `bots-postgres`, persistent across restarts like other services). `DATABASE_URL=postgresql://bots:${POSTGRES_PASSWORD}@postgres:5432/bots`
4. **Startup integration** — `main.py` and `api_main.py` call `run_migrations(pool)` before polling/serving. First deploy: `001_init.sql` creates all tables. Subsequent deploys: only new migrations applied
5. **Switch prod** — update `.env` on server with `DATABASE_URL`, deploy, verify. Data starts empty — managers via topic, contacts via CSV import
6. **Cleanup** — remove dead `sip_line` from `CallBotConfig`. Remove `supabase` from `pyproject.toml` (only after visa_bot also migrates)
Rules to update: `main.md` (Docker Postgres connection), `database.md` (migration workflow)
#### Phase 77c: Postgres backups
1. **pg_dump cron** — daily backup to `/backups/` volume, keep 7 days, rotation script
2. **Verify restore** — test restore from backup to fresh DB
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
#### Phase 80: Rework disposition buttons — merge dead numbers + add hints
Two problems: (1) 2 buttons for dead numbers (`🚫 Номер не существует` + `❌ Неправильный номер`) — trainees confused, both go to trash. (2) Trainees don't know which button to press — buttons have short labels without context of what they heard from the carrier.
**Part A: Merge dead-number buttons**
Merge into one: `🚫 Номер мёртвый` / `🚫 Raqam ishlamaydi`. Covers: не существует, неправильный, не зарегистрирован.
1. **Replace 2 dispositions with 1** — remove `NOT_EXISTS` + `WRONG_NUMBER` from `Disposition`, add `DEAD_NUMBER = "dead_number"`. Update `NOT_REACHED_DISPOSITIONS`, `TRASH_DISPOSITIONS`
2. **Template** — replace `btn_not_exists()` + `btn_wrong_number()` with `btn_dead_number()`: `🚫 Номер мёртвый` / `🚫 Raqam ishlamaydi`
3. **Render** — replace 2 entries in `_NOT_REACHED_BUTTONS` with 1: `(Disposition.DEAD_NUMBER, DispositionTemplates.btn_dead_number)`
4. **TrashReason** — replace `NOT_EXISTS` + `WRONG_NUMBER` with `DEAD_NUMBER`. Update `move_to_trash` callers
5. **Backward compat** — old `not_exists`/`wrong_number` values in DB still work for display (add to `_SELECTED_TEXT` as aliases)
6. **Sheets** — update `_SELECTED_TEXT` and `_SHEETS_POTENTIAL_ICON` if needed
7. **No DB migration** — disposition stored as text, old values display fine
**Part B: Add descriptions/hints to disposition buttons**
Trainees hear carrier voice prompts but don't know which button matches. Add short descriptions under each button or in a header message explaining what the trainee heard → which button to press. Examples:
- `🔔 Гудки, не берёт` → hint: "длинные гудки, никто не отвечает" / "signal ketdi, javob bermayapti"
- `📴 Абонент выключен` → hint: "голос: абонент выключен или вне зоны" / "abonent o'chirilgan"
- `🚫 Номер мёртвый` → hint: "голос: номер не существует / другой номер / не зарегистрирован"
Design decision: hints as subtitle text below buttons (two-line buttons) or as a header message before button grid. Decide during brainstorming.
Rules to update: `handlers.md` (disposition count 7→6)
Specs to update: `docs/call/trainee/contact-funnel.md` (merge rows, add hints), `docs/call/system/sip-cause-codes.md`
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
