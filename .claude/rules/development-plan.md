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
#### Phase 83: Add new SIP cause codes + auto-trash
1. **Add new SIP cause codes to `_KNOWN_COMBOS`** — FAIL/31 (`normal_unspecified`) and FAIL/65 (`reject_unimplemented`) seen in production. Currently trigger `unknown_call_combo` error log. Add to known combos to stop error spam
2. **FAIL/65 → auto-trash without disposition** — network rejected, unreachable via Unitalk. Card text: "🚫 Номер заблокирован оператором" / "🚫 Raqam bloklangan". Auto `move_to_trash(contact_id, trash_reason="blocked_by_carrier")` in webhook handler (same pattern as WRONG_PHONE in `call_service.py`). No disposition buttons shown
3. **FAIL/31, FAIL/41 → show retry card** — temporary/unspecified errors. Card text: "⚠️ Ошибка сети, попробуйте позже" / "⚠️ Tarmoq xatosi". Show 📞 Call button to retry. No auto-trash
4. **FAIL/1 → already handled** — `call_service.py` moves to trash as `dead_number` on WRONG_PHONE error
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
