# Development Plan — Status Tracker
## Current Phase: All MVP phases complete
Source: `call-bot-architecture-plan.md`
## Completed Phases (core MVP)

| # | Phase | Status |
|---|-------|--------|
| 1 | Infrastructure (config, errors, constants, migration, .env) | done (5de92db) |
| 1.5 | DB infra + mock server (schema, env files, test fixtures) | done (9094a47) |
| 2 | Models + Repository (Contact, contact_repo, protocols) | done (1dbf7b8) |
| 3 | Services (batch, call_result, import) | done (35f1dc0) |
| 4 | DI + Middleware (providers, error/logging) | done (8baf361) |
| 5 | Manager dialogs (states, windows, templates) | done (0152806) |
| 6 | Admin handlers (upload CSV, roles filter) | done (95ce974) |
| 7 | main.py + integration | done (246ac70) |

## New Phases (owner topic + rework)

| # | Phase | Status | What |
|---|-------|--------|------|
| 7.5 | Architecture refactoring | done (881c33c) | Feature Module Pattern: features/ auto-discovery, split ServiceProvider, providers/ auto-discovery, middleware/ auto-discovery |
| 8 | Manager model + repo + migration | done (ff62ccc) | ManagerRole enum, Manager model, manager_repo, 003_managers.sql, ManagerReader protocol |
| 9 | Contact rework | done (6c1aa44) | cesarean_count вместо has_cesarean, 004_cesarean_count.sql, обновить model/repo/service |
| 10 | Config + cleanup old code | done (4527d3e) | OwnerFilter(ManagerReader) вместо AdminFilter, owner_group_id/owner_thread_id/bot_lang в Settings, удалить AdminSG |
| 11 | Import service rework | done (fbe0cc1) | phonenumbers, 21 проверка (fail fast), enums (blood_type, city, cesarean_count), csv.Sniffer, кодировка |
| 12 | i18n + templates | done (ab2c32b) | i18n.py (_t, _plural_ru, _plural_uz), split messages.py → per-feature templates.py, templates/bot_description.py |
| 13 | Topic module | done (c84246e) | features/topic/ — callbacks, menu, provide_menu, handlers, TopicAccessMiddleware, MessageTracker |
| 13.5 | Topic refactoring | done (f265c46) | Split handlers.py → handlers/ (sub-router per flow: upload, clear, add_manager), states.py, errors.py |
| 14 | Manager feature | done (8bce9e6) | features/manager/ — объединение manager_start+manager_dialog, ManagerAccessMiddleware (родитель) + ContentFilterMiddleware (dialog), schedule_delete в common/ |
| 15 | Manager flow rework | done (3303645) | /help command, _setup_bot_info() (set_my_name/description/commands), help_instruction bilingual, removed unused instruction() |
| 16 | Integration + smoke tests | done (6c5ba5d) | Smoke tests, routing bug fix (private-chat filter), orphaned test cleanup, architecture docs update |

## Rules Update Schedule

| After phase | What to update |
|-------------|---------------|
| 7.5 (Refactoring) | `architecture.md` — обновить project structure. `handlers.md` — заменить get_all_routers на features/auto_discover |
| 8 (Manager model) | `architecture.md` — добавить manager слой |
| 10 (Cleanup) | `handlers.md` — убрать admin patterns, AdminFilter |
| 12 (i18n) | `templates.md` — добавить _t(), BOT_LANG, разделение по языкам |
| 13 (Topic) | `handlers.md` — добавить topic patterns (CallbackData, FSM, ensure_menu) |
| 14 (Manager access) | `handlers.md` — middleware для private chat |
| 16 (Integration) | `architecture.md` — финальная структура проекта |

## Workflow
- One phase = one clean session
- After completing a phase: /lint → /test → /test-quality → /audit → /commit → /progress
- Do NOT start the next phase without /clear — stale context causes mistakes
