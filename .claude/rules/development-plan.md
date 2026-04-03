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
Completed: Phases 17–72. See `git log --oneline` + `docs/plans/` + `PROGRESS.md`.
#### Phase 73: last_call_cause + call button after disposition + FAIL/41 fix + Sheets improvements
1. **Add `last_call_cause` to DB** — `integer` column in `call_bot.contacts` and `call_bot.contacts_trash`. Save cause alongside state in `mark_called`. Copy `last_call_status` + `last_call_cause` to trash in `move_to_trash`. Goal: SQL analytics state+cause vs disposition after 2 weeks
2. **Call button after disposition** — same `📞 Позвонить` button as first call, shown next to `◀️ К списку` after disposition:
   - Show: `not_talked`, `no_audio`, `no_answer`, `busy`
   - Hide: `phone_off`, `unavailable`, `blocked`, `rejected`, `wrong_gender`, `not_exists`, `wrong_number`, `wants_program`, `thinking`
3. **FAIL/41 text fix** — separate text for FAIL/41: `💔 Звонок оборвался` (currently shows same `❌ Неверный номер` as FAIL/1). FAIL/1 text unchanged. Call button behavior unchanged for now — wait for data from `last_call_cause`
4. **Google Sheets improvements**:
   - Bilingual sheet names via `_t()`: results sheet `_t(ru="Результаты", uz="Natijalar")`, potential sheet `_t(ru="Потенциальные", uz="Potentsial")`. Move to templates, not hardcoded in `call_report.py`
   - Trim columns on results sheet — `resize(cols=len(hdr))` in `setup_header()`, same as potential sheet
   - Migrate old spreadsheets: on `append_row`, if sheet1 is still named "Лист1" (default Google name) → rename to "Результаты"/"Natijalar" + trim extra columns. Happens once per spreadsheet, no manual script needed
   - Potential sheet "Qaror" column: emoji-only (`🟢`, `💬`) instead of full text. Results sheet keeps full text
Rules to update: `database.md`, `project-structure.md`, `handlers.md`, `sip-cause-codes.md`
Specs to update:
- `docs/call/trainee/call.md` — FAIL/41 separate text+button, call button after disposition table
- `docs/call/trainee/contact-funnel.md` — disposition table: add "call after" column, update FAIL/41 row
- `docs/call/system/sip-cause-codes.md` — split FAIL/1 vs FAIL/41
#### Phase 74: Card editing during CALL_ANSWER
1. **CALL_ANSWER webhook handler** — when `CALL_ANSWER` arrives, update card: show `✏️ Редактировать` button. Parse meta (contact_id, telegram_id) same as CALL_END
2. **Edit mode** — trainee taps ✏️ → card enters edit mode. Fields editable one by one: name, city, age, height, weight, children_count, cesarean_count, blood_type. Each field: show current value → trainee types new → save to DB → next field or done
3. **CALL_END during edit** — if CALL_END arrives while editing: show call result status at bottom of card, but DO NOT show disposition buttons until edit is finished. Editing continues uninterrupted
4. **Edit complete → disposition** — when trainee finishes editing (✅ Done or last field saved), disposition buttons appear (based on call result that arrived earlier)
5. **Edit without CALL_ANSWER** — ✏️ button also available after disposition (for correcting data post-call). Not only during active call
Rules to update: `handlers.md` (edit mode, CALL_ANSWER handler), `project-structure.md` (new files)
Specs to update:
- `docs/call/trainee/call.md` — CALL_ANSWER state, edit mode flow, CALL_END during edit
- `docs/call/trainee/contact-funnel.md` — edit mode interaction with disposition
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
