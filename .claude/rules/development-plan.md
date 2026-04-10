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
Completed: Phases 17–80, 77c. See `git log --oneline` + `docs/plans/` + `PROGRESS.md`.
#### Phase 81: Webapp data embedding — dynamic HTML endpoint
Goal: eliminate 100-300ms API round-trip by embedding form data as JSON in HTML response. Server renders HTML with `<script id="__DATA__">` containing contact data — JS uses it instantly instead of fetching via separate API call.
1. **New endpoint `GET /webapp`** — `call_bot/api/routes/webapp/page.py`. Reads `contact_id` from query params, calls `FormReader.get_form()`, injects JSON into HTML template as `<script id="__DATA__" type="application/json">`. Falls back to plain HTML (no data) on error or missing contact_id
2. **HTML template** — read `webapp/index.html` once at startup (module-level), replace `<!--__DATA__-->` marker with embedded JSON per request
3. **Mount order in main.py** — `webapp_page_router` BEFORE `StaticFiles("/webapp")`. Dynamic endpoint catches `/webapp` (with query params), StaticFiles serves `/webapp/css/`, `/webapp/src/`, `/webapp/fonts/`, `/webapp/assets/`
4. **No auth on page endpoint** — `contact_id` is numeric (not guessable), URL only accessible via bot inline button. Auth stays on `GET /api/webapp/form/{id}` as fallback
5. **Tests** — test page endpoint: with valid contact_id (HTML contains `__DATA__` script), without contact_id (plain HTML), with invalid contact_id (fallback HTML). Test mount order (static files still serve css/js/fonts)
Rules to update: `main.md` (mount order), `project-structure.md` (new page.py)
Specs to update: none (no business logic change)
#### Phase 82: Instant callback response + batch from Redis
1. **`callback.answer()` first** — call at the start of every callback handler BEFORE business logic. Removes Telegram "thinking" spinner instantly
2. **Batch list from Redis** — "К списку" reads batch IDs from `trainee:session:batch` (Redis) instead of re-querying Postgres
3. **Remove `drop_pending_updates`** — remove from `main.py` after first successful webhook deploy (Phase 77c prerequisite)
Rules to update: `handlers.md` (callback.answer pattern)
4. **Add new SIP cause codes to `_KNOWN_COMBOS`** — FAIL/31 (`normal_unspecified`) and FAIL/65 (`reject_unimplemented`) seen in production. Currently trigger `unknown_call_combo` error log. Both parsed as `CallResult.FAIL` correctly — trainees choose disposition manually. Add to known combos to stop error spam. Test numbers: FAIL/65 → +998936594653 (contact 627), +998779641019 (contact 4620); FAIL/31 → +998904412424 (contact 4432)
#### Phase 82: Audio recorder — collect carrier auto-reply samples
Goal: record what trainees hear from carrier auto-replies (IVR) + collect state/cause per call to build mapping: "what trainee hears" → "what Unitalk returns".
1. **Lightweight Python client** — runs on trainee Ubuntu machines (systemd service). Listens to Redis pub/sub for call events
2. **Recording logic** — CALL_START → start `parecord` (PulseAudio, browser audio capture). CALL_ANSWER → stop recording, delete file (answered = not IVR). CALL_END without ANSWER → stop recording, save wav
3. **Metadata collection** — save `state` + `cause` from CALL_END event alongside each recording. Filename: `call_{contact_id}_{state}_{cause}_{timestamp}.wav`. Enables mapping: audio → state/cause pair
4. **Auto-transcription** — two models in parallel for comparison: ElevenLabs Scribe ($0.0037/min, WER 10-25% for Uzbek — FLEURS benchmark) + Google STT uz-UZ ($0.024/min, no published WER). Operators speak Uzbek first, then Russian. Both transcripts saved next to wav. After comparison: if equal quality → keep ElevenLabs (6x cheaper). Cost: ElevenLabs alone $14/mo, both $104/mo. Start with both, compare on 50 recordings, drop the worse one
5. **Upload to server** — auto-upload recordings + metadata to bots-prod (scp/rsync) for remote analysis
6. **Bot integration** — publish CALL_START/CALL_ANSWER/CALL_END events (with state/cause) to Redis pub/sub channel
7. **Deploy** — install script + systemd service on each trainee machine via SSH
Result: collection of wav + state/cause pairs → build table: "carrier says X" → Unitalk returns (state=Y, cause=Z) → correct disposition button
#### Phase 82: Rework disposition buttons — merge dead numbers + add hints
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
