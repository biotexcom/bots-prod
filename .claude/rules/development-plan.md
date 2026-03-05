# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Current Phase: 26
Source: `call-bot-architecture-plan.md`.
Full phase history: `git log --oneline`. Completed phases: 17–25.
### After all Unitalk phases: update CLAUDE.md
- Remove completed items from "Upcoming priorities" (Unitalk, batch lock, circular calling, manager separation)
## Phase 26 — Trainee bugfixes + error handling + structured logging
### A. Bugs to fix (confirmed crashes)
**Bug 1: `KeyError: 'result_text'` — contact_card.py:56-68**
`ContactNotFoundError` path returns `has_result=True` without `result_text` key. `Format("\n{result_text}", when="has_result")` crashes on `format_map()`.
Fix: add `"result_text": ""` (or dedicated not-found text) to the return dict.
**Bug 2: `BatchExhaustedError` in `on_new_batch` — batch_list.py:164**
`batch_service.get_batch()` raises `BatchExhaustedError` when DB has no more contacts. `on_new_batch` has no try/except.
Fix: catch `BatchExhaustedError`, show toast via `callback.answer(text, show_alert=True)`.
**Bug 3: `_record_result` unsafe FSM access — contact_card.py:299**
`middleware_data["state"]` without `.get()`. Same pattern as Phase 25 bg.update() fix.
Fix: `fsm_context = middleware_data.get("state")` + conditional `update_data`.
**Bug 4: Webhook `store_result` unhandled — webhook/unitalk.py:58**
`store_result()` not in try/except. Redis failure → 500 → Unitalk retries indefinitely.
Fix: wrap in try/except, log error, still return 200.
**Bug 5: `on_call` unsafe FSM access — contact_card.py:274**
`middleware_data["state"]` without `.get()`. Same pattern as Bug 3.
Fix: defensive `.get("state")` + conditional `update_data`.
**Bug 6: `consume_results()` no try/except — batch_list.py:71, contact_card.py:71**
Both getters call `result_store.consume_results()` without error handling. Redis down → getter crash → dialog won't render.
Fix: wrap in try/except, fall back to empty dict `{}`, log warning.
### B. Error handling gaps (silent failures — no way to debug)
**Gap 1: `on_call_impl` — business errors not logged — contact_card.py:228-233**
`SipNotFoundError`, `SipNotReadyError`, `WrongPhoneError` — caught and returned as text to user, but NOT logged. These are handled here (not re-raised), so per "log OR raise" they must be logged at the handling site.
Fix: add `logger.warning()` for each with `contact_id`, `sip_line`.
**Gap 2: `unitalk_service.py` — API responses not logged**
- `_handle_api_error` (line 26): parses `response.json()` but raises WITHOUT logging the body. You never see what Unitalk returned on error.
- Success (line 92): logs `call_initiated` but NOT the response body/status.
- 5xx (line 86-87): `raise_for_status()` without logging response.
Fix: log full Unitalk response on EVERY call — `logger.info("unitalk_response", status=response.status_code, body=data)` on success, `logger.warning("unitalk_error_response", status=..., body=...)` on 4xx/5xx.
### C. Structured logging — trainee feature
Add `structlog` logging to trainee modules. Goal: see what data flows at every step.
**Levels:**
- `logger.info()` — business events (batch loaded, contact selected, call initiated, result received, new batch)
- `logger.warning()` — recoverable errors (batch exhausted, contact not found, sip missing, wrong phone, Redis fail)
- `logger.exception()` — unexpected errors
**Data to log (kwargs, NOT in message string):**
- `contact_id`, `telegram_id`, `manager_id` — always where available
- `batch_size`, `start_id`, `last_contact_id` — batch operations
- `call_state`, `seconds_talk` — call results
- `sip_line`, `phone` — call initiation (phone last 4 digits only — security)
**Files to add logging:**
- `batch_list.py` — batch_list_getter_impl (first load, FSM restore, webhook merge), on_new_batch
- `contact_card.py` — contact_card_getter_impl (card state transitions), on_call_impl (all outcomes), _record_result
- `start.py` — cmd_start (call protection guard, batch persistence)
- `access.py` — already has logging, verify completeness
### D. Structured logging — Unitalk (full request/response visibility)
**unitalk_service.py — log every API interaction:**
- Before request: `logger.info("unitalk_request", sip=..., meta=..., url=...)`
- Success: `logger.info("unitalk_response", status=..., body=...)` — full response body
- 4xx error: `logger.warning("unitalk_error_response", status=..., body=..., sip=..., number=...)` — BEFORE raising exception
- 5xx error: `logger.warning("unitalk_server_error", status=..., body=...)` — BEFORE raise_for_status
**webhook/unitalk.py — log every incoming webhook:**
- `logger.info("webhook_received", event=raw.get("event"))` — every request
- `logger.info("webhook_call_end", contact_id=..., telegram_id=..., unitalk_state=..., seconds_talk=..., meta=...)` — full parsed CALL_END data
- `logger.warning("webhook_store_failed", ...)` — Redis failure (new try/except from Bug 4)
- Keep existing: `webhook_result_stored`, `bg_update_failed`, `invalid_*`
**webhook_result_store.py — log Redis operations:**
- `logger.info("result_stored", telegram_id=..., contact_id=..., call_state=...)` — after HSET
- `logger.info("results_consumed", telegram_id=..., count=...)` — after HGETALL+DEL
### E. Test coverage gaps (bugs that tests should have caught)
**Bug 1 → `test_contact_card.py:121`** — `test_contact_not_found_returns_fallback` asserts `has_result=True` but does NOT check `result_text` exists in dict. Add: `assert "result_text" in result`.
**Bug 2 → `test_batch_list.py`** — `TestOnNewBatchLogic` only happy path. Missing: `batch_service.get_batch` raises `BatchExhaustedError` → verify toast shown via `callback.answer(show_alert=True)`.
**Bug 3 → `test_contact_card.py`** — No tests for `_record_result` at all. Add test: `middleware_data` without `"state"` key → no crash.
**Bug 4 → `test_unitalk_handler.py`** — Has test for `bg.update` failure, but NO test for `store_result()` raising exception (Redis down). Add test: `store_result` raises → still return 200.
**Bug 5 → `test_contact_card.py`** — No test for `on_call` when `middleware_data["state"]` is absent (bg.update context). Same pattern as Bug 3.
**Bug 6 → both getter tests** — No test for `consume_results()` raising exception in either `batch_list_getter_impl` or `contact_card_getter_impl`. Add: `result_store.consume_results` raises → getter falls back to empty `{}`, no crash.
**Scenario gaps (`test_manager_flow.py`):**
- No scenario for `ContactNotFoundError` during card view
- No scenario for "New batch" button when batch exhausted
- No scenario for Redis failure during webhook result merge
### Files reviewed (complete list)
`__init__.py`, `states.py`, `types.py`, `templates.py`, `middleware/access.py`, `middleware/content_filter.py`, `handlers/start.py`, `dialog/__init__.py`, `dialog/windows/onboarding.py`, `dialog/windows/batch_list.py`, `dialog/windows/contact_card.py`, `webhook/unitalk.py`, `webhook/models.py`, `webhook/server.py`, `services/webhook_result_store.py`, `services/batch_service.py`, `services/unitalk_service.py`
### Rules to update after phase
No rules changes needed — all fixes follow existing patterns from `logging.md`, `error-handling.md`, `handlers.md`. No new files or modules added.
## Phase 27 (draft) — Full call automation + Sentry alerts
**Goal:** Remove manual "reached/not reached" buttons. Webhook CALL_END decides automatically. Errors → Sentry + auto `not_reached`.
**Scope:**
- Handle all 4 Unitalk events: Новый звонок, Перенаправлен, Ответ, Завершён
- Remove MANUAL state from contact card (no more buttons after 60s timeout)
- Timeout fallback: webhook not received in N min → auto `not_reached` + Sentry alert
- Any Exception in call flow → auto `not_reached` + Sentry alert
- Add `sentry-sdk` dependency
**Depends on Phase 26 data:** logs will show real webhook timing and reliability → determine timeout value.
### Rules to update after Phase 27
- `handlers.md` — remove MANUAL state docs, add new webhook events handling, add Sentry pattern
- `project-structure.md` — add Sentry config, new webhook event handlers
- `error-handling.md` — add Sentry reporting pattern for call flow errors
- `CLAUDE.md` — update "Upcoming priorities"
## Plan Quality Checklist (MANDATORY)
Before writing any implementation plan (`docs/plans/`), read these global skills FIRST:
- `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no God classes, no unnecessary abstractions
- `~/.claude/skills/python-performance/SKILL.md` — optimal data structures, no O(n²), lazy vs eager, caching
- `~/.claude/skills/supabase-postgres-best-practices/SKILL.md` — indexes on WHERE/JOIN/FK, data types, N+1, keyset pagination
Then write the plan applying this knowledge. Skipping is **not allowed**.
## Workflow
- One phase = one clean session
- Plan checklist BEFORE writing code (see above)
- Full cycle after phase: /lint → /test → /test-quality → /audit → /commit → /progress
- Minimal cycle for small fixes: /lint → /test → /commit
- Do NOT start the next phase without /clear — stale context causes mistakes