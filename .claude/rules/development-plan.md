# Development Plan — Status Tracker
## Current Phase: 23 (Protocols + TypedDict) ✅
Source: `call-bot-architecture-plan.md`. Unitalk spec: `docs/call-bot-unitalk-changes.md`.
Full phase history: `git log --oneline`.
## Unitalk Integration Phases (17–22)
### Phase 17: Infrastructure — RedisStorage + Config + DB migration ✅ (5c9bafe)
- `MemoryStorage()` → `RedisStorage()` in `main.py`
- `config.py` + `.env`: `redis_url`, `unitalk_api_url`, `unitalk_api_token`, `unitalk_webhook_secret`
- DB migration: `ALTER TABLE managers ADD COLUMN sip_line text` (prod + test)
- `models/manager.py`: `sip_line: str | None = None`
- Rules updated: `architecture.md`, `handlers.md`
### Phase 18: UnitalkService — API client + provider ✅ (12d920a)
- `services/unitalk_service.py` — `UnitalkService.direct_call(sip, number, meta)`
- `services/protocols.py` — `CallInitiator` protocol
- `providers/unitalk.py` — `UnitalkProvider` (APP scope)
- `errors.py` — `SipNotFoundError`, `SipNotReadyError`, `WrongPhoneError`
- Rules updated: `architecture.md`, `error-handling.md`
### Phase 19: Circular batch — FSM batch in Redis + cursor ✅
- `BatchService.get_batch(last_contact_id)` — circular cursor with wrap-around
- `BatchService.calc_start_position()` — manager spread across contact pool
- `ContactReader`: `get_batch_after()`, `count_all()`, `get_id_at_offset()`
- Batch stored in `dialog_data` (FSM/Redis), status icons (⬜/✅/❌)
- `NEW_BATCH_BUTTON` — visible when all contacts processed
- `call_result.py` → writes `call_state` to FSM batch (no DI, no service)
- Deleted: `CallResultService`, `CallResultProvider`, `CallResult`
- Rules updated: `architecture.md`
### Phase 20: Dialog — manager UI update (Unitalk Call button) ✅
- `contact_card.py` — replaced `tel:{phone}` Url with `Button(on_click=on_call)` → `CallInitiator.direct_call()`
- Merged `call_result.py` into `contact_card.py` — reached/not_reached buttons on same window
- Deleted `call_result.py` + `ManagerSG.call_result` state — dialog simplified from 3 to 2 windows
- `sip_line` stored in `dialog_data` by batch_list_getter, `phone` by contact_card_getter
- 5 call status templates + updated help_instruction + removed 3 dead templates
- Rules updated: `handlers.md`
### Phase 21: Webhook — CALL_END from Unitalk ✅ (7d9c740)
- `webhook/unitalk.py` — `handle_call_end()` aiohttp handler with `X-Webhook-Secret` verification
- `webhook/models.py` — `CallEndPayload`, `CallData` Pydantic models
- `webhook/server.py` — `create_webhook_app()` + `run_webhook_server()` alongside polling
- `services/webhook_result_store.py` — `WebhookResultStore` Redis hash (store/get/consume)
- `providers/webhook.py` — `WebhookProvider` (APP scope: Redis + WebhookResultStore)
- Composite meta `contact_id:telegram_id` in `on_call_impl` for webhook correlation
- Getters merge webhook results via `consume_results()` — auto-update FSM batch
- Conditional widget visibility: `when="no_result"` / `when="has_result"`
- `main.py` — `setup_dialogs()` moved to `main()` for `bg_factory` capture
- Rules updated: `architecture.md`, `handlers.md`
### Phase 22: Manager management — topic UI ✅
- Fixed `RedisStorage` key builder: `DefaultKeyBuilder(with_destiny=True)` for aiogram-dialog
- `ManagerWriter` protocol + `get_all()`, `get_by_id()`, `update_active()` in repo
- `ManagerActionCallback(prefix="mgr")` — list/detail/activate/deactivate/back
- `handlers/managers.py` — paginated list + card + activate/deactivate + FSM cleanup
- `providers/storage.py` — `StorageProvider` (APP: BaseStorage for FSM cleanup)
- `templates.py` — `format_name`, manager list/card/button templates
- `menu.py` — "👥 Менеджеры" button added
- Rules updated: `architecture.md`, `handlers.md`
### Phase 23: Protocols + TypedDict — type-safe boundaries ✅
- ISP-протоколы для всех репозиториев и сервисов по use-case потребителя
- Split `services/protocols.py` → `repositories/protocols.py` + `services/protocols.py`
- Repository protocols (8): `ContactBatchReader`, `ContactPhoneChecker`, `ContactByIdReader`, `ContactBulkWriter`, `ManagerAuthChecker`, `ManagerRoleReader`, `ManagerListReader`, `ManagerActiveWriter`
- Service protocols (5): `BatchFetcher`, `CsvImporter`, `WebhookResultWriter`, `WebhookResultConsumer` + existing `CallInitiator`
- MessageTracker protocols: `BulkMessageTracker` + `NamedMessageTracker` → `FSMMessageTracker` impl
- Refactor `managers.py` to use `FSMMessageTracker` with named keys `mgr_list`/`mgr_card`
- `BatchEntry(TypedDict)` in `features/trainee/types.py`
- Naming: `<Entity><Action>` — `ContactBatchReader`, `ManagerAuthChecker`
- Plan: `docs/plans/2026-03-03-phase23-message-tracker-protocols.md`
- Rules updated: `architecture.md`, `handlers.md`, `patterns.md`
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