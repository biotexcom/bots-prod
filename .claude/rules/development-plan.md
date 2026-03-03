# Development Plan — Status Tracker
## Current Phase: 17 (Unitalk integration started)
Source: `call-bot-architecture-plan.md`. Unitalk spec: `docs/call-bot-unitalk-changes.md`.
Full phase history: `git log --oneline`.
## Unitalk Integration Phases (17–22)
### Phase 17: Infrastructure — RedisStorage + Config + DB migration
- `MemoryStorage()` → `RedisStorage()` in `main.py`
- `config.py` + `.env`: `unitalk_api_url`, `unitalk_api_token`, `unitalk_webhook_secret`
- DB migration: `ALTER TABLE managers ADD COLUMN sip_line text`
- `models/manager.py`: `sip_line: str | None = None`
- Verify all existing features work with Redis instead of MemoryStorage
- **Rules to update after:** `architecture.md` (Project Structure — Redis), `handlers.md` (FSM storage — Redis)
### Phase 18: UnitalkService — API client + provider
- `services/unitalk_service.py` — `UnitalkService.direct_call(sip, number, meta)`
- `services/protocols.py` — `CallInitiator` protocol
- `providers/unitalk.py` — `UnitalkProvider` (APP scope)
- `errors.py` — `SipNotFoundError`, `SipNotReadyError`, `WrongPhoneError`
- **Rules to update after:** `architecture.md` (Project Structure — new files), `error-handling.md` (Unitalk errors in hierarchy)
### Phase 19: Circular batch — FSM batch in Redis + cursor
- Rewrite `BatchService.get_batch()` — circular with `last_contact_id` cursor
- Batch stored in FSM state (Redis), not DB status
- Manager start position spread: `(total / managers_count) * index`
- Batch lock: no new batch until all 10 processed
- Remove `CallResultService`, `CallResultProvider`, `ManagerSG.call_result`
- **Rules to update after:** `architecture.md` (remove call_result files, update batch_service), `handlers.md` (remove call_result window refs, update FSM data)
### Phase 20: Dialog — manager UI update
- `batch_list.py` — getter from FSM, status icons (⬜/✅/❌), [New list] button
- `contact_card.py` — remove `tel:{phone}`, add "Call" button → `UnitalkService.direct_call()`
- Delete `call_result.py` (third window entirely)
- `dialog/__init__.py` — remove third window
- `states.py` — remove `ManagerSG.call_result`
- `templates.py` — new texts ("Calling...", result, new list)
- **Depends on:** Phase 18 (UnitalkService), Phase 19 (FSM batch)
- **Rules to update after:** `handlers.md` (remove ManagerSG.call_result, update window descriptions, add "Call" flow)
### Phase 21: Webhook — CALL_END from Unitalk
- aiohttp HTTP server alongside polling (separate port)
- Endpoint `POST /webhook/unitalk` — receive `CALL_END`
- `X-Webhook-Secret` verification
- Parse `call.meta` → `contact_id`, `call.state` → status
- Update `call_state` in FSM batch via Redis
- Real-time card update via `bot.edit_message_text()` (mapping `contact_id → chat_id, message_id`)
- **Rules to update after:** `architecture.md` (webhook server in structure), `security.md` (Unitalk webhook verification)
### Phase 22: Manager management — topic UI
- New menu item "Managers" in owner topic
- `handlers/managers.py` — manager list, activate/deactivate buttons
- `ManagerWriter` protocol + `manager_repo.update_active()`
- Deactivation → clear manager FSM state in Redis
- `callbacks.py` — `ManagerActionCallback`
- `templates.py` — manager list texts
- **Rules to update after:** `architecture.md` (add managers.py to topic structure), `handlers.md` (manager activation flow)
### After all Unitalk phases: update CLAUDE.md
- Remove completed items from "Upcoming priorities" (Unitalk, batch lock, circular calling, manager separation)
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