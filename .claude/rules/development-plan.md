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
9. `~/.claude/skills/docker-patterns/SKILL.md` — Dockerfile, compose, volumes, lifecycle, logging, security hardening, multi-stage builds
10. `~/.claude/skills/docker-networking-images/SKILL.md` — bridge/host networks, DNS, healthchecks, ready-to-use compose snippets (postgres, redis, caddy)
11. `~/.claude/skills/redis-patterns/SKILL.md` — redis-py async, data structures, caching, error handling, Docker Redis, testing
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
Completed: Phases 17–77b. See `git log --oneline` + `docs/plans/` + `PROGRESS.md`.
#### Phase 77c: Postgres + Redis backups, data migration, prod deploy
1. **pg_dump cron** — daily backup to `/backups/` volume, keep 7 days, rotation script
2. **Verify restore** — test restore from backup to fresh DB
3. **Migrate data from Supabase → Postgres** — one-time script: pull contacts, managers, phones from Supabase → insert into local Postgres
3a. **Migrate Redis data** — one-time script: SCAN remote Redis → DUMP/RESTORE to local Docker Redis. All keys (FSM state, call state, session, menu). Run after `docker compose up -d redis` but before switching `REDIS_URL`
4. **Review CI/CD** — check `deploy.yml` / GitHub Actions: add `--remove-orphans` to `docker compose up`, verify new services (postgres, watchdog, redis) are handled correctly, ensure `.dockerignore` doesn't block `db/`
5. **Deploy to prod** — upgrade AWS t3.micro → t3.small. Add `POSTGRES_PASSWORD` + `DATABASE_URL` + `REDIS_URL=redis://redis:6379/0` to `.env` on server. Deploy sequence: `docker compose up -d postgres redis` → wait healthcheck → run Supabase migration script → run Redis migration script → `docker compose up -d` (all services). Verify migrations applied, watchdog started, data migrated
#### Phase 78: Redis Docker service + connection hardening
1. **Add Redis to docker-compose.yml** — `redis:7-alpine` image, named volume for AOF persistence, hybrid persistence (aof-use-rdb-preamble), maxmemory 256mb, noeviction policy, tcp-keepalive 300, healthcheck redis-cli ping, container memory 512M, backend network only
2. **Harden InfraProvider.redis()** — add socket_timeout=5, socket_connect_timeout=10, socket_keepalive=True, health_check_interval=30
3. **Remove stamina from Redis repos** — remove `@stamina.retry` from `redis_session.py` (11 methods) and `redis_call_state.py` (9 methods). Local Docker Redis = no retry needed (same as asyncpg in Phase 77a). Replace `delete()` → `unlink()` in `reset()` methods (large key cleanup)
4. **Update .env.example** — `REDIS_URL=redis://redis:6379/0` for Docker, comment with localhost alternative for dev
5. **Add Redis to watchdog** — `WATCH_CONTAINERS: "bot,api,postgres,caddy,redis"`
6. **bot/api depends_on redis** — `condition: service_healthy` in compose
7. **Local Docker Compose smoke test** — `docker compose up -d`, verify bot+API start with local Redis
Rules to update: `main.md` (Redis connection), `database.md` (Docker Redis section), `error-handling.md` (Redis stamina section)
#### Phase 79: Telegram webhook (replace polling)
1. **Add webhook endpoint** — `POST /webhook/telegram` in `api_main.py`, process updates via `dp.feed_webhook_update()`
2. **Register webhook** — `bot.set_webhook(url)` at startup, `bot.delete_webhook()` at shutdown
3. **Caddy route** — add `reverse_proxy /webhook/telegram api:8000` alongside existing Unitalk route
4. **Remove polling** — delete `dp.start_polling()` from `main.py`, bot process no longer needed as separate container (merge into API)
5. **Fallback** — keep polling mode for dev (`DEBUG=True` → polling, prod → webhook)
Rules to update: `main.md` (webhook mode), `project-structure.md`
#### Phase 80: Audio recorder — collect carrier auto-reply samples
Goal: record what trainees hear from carrier auto-replies (IVR) to build accurate disposition button labels.
1. **Lightweight Python client** — runs on trainee Ubuntu machines. Listens to Redis pub/sub for call events (CALL_START, CALL_ANSWER, CALL_END) from the bot
2. **Recording logic** — CALL_START → start `parecord` (PulseAudio system audio capture). CALL_ANSWER → stop recording, delete file (answered = not IVR). CALL_END without ANSWER → stop recording, save `call_{contact_id}_{timestamp}.wav`
3. **File storage** — saved locally on trainee machine in `~/call_recordings/`. Optional: upload to Telegram bot or shared folder
4. **Bot integration** — publish CALL_START/CALL_ANSWER/CALL_END events to Redis pub/sub channel (already have webhooks, just add publish)
5. **Deploy** — install script + systemd service on each trainee machine, add to autostart
Result: collection of real IVR audio samples from Uzbek carriers → use to write accurate Phase 81 button hints
#### Phase 81: Rework disposition buttons — merge dead numbers + add hints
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
