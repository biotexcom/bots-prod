# Development Plan — Status Tracker
## Current Phase: Phase 10 — Config + cleanup old code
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
| 10 | Config + cleanup old code | not started | Удалить handlers/admin/, filters/roles.py, states/admin.py, ADMIN_IDS/MANAGER_IDS. Добавить owner_group_id, owner_thread_id, bot_lang в Settings |
| 11 | Import service rework | not started | phonenumbers, 21 проверка (fail fast), enums (blood_type, city, cesarean_count), csv.Sniffer, кодировка |
| 12 | i18n + templates | not started | i18n.py (_t, _plural_ru, _plural_uz), split messages.py → per-feature templates.py, templates/bot_description.py |
| 13 | Topic module | not started | features/topic/ — callbacks, menu, ensure_menu, handlers, TopicAccessMiddleware на свой роутер |
| 14 | Manager access + cleanup handler | not started | features/manager_access/ + features/cleanup/ — middleware на свой роутер |
| 15 | Manager flow rework | not started | /start → инструкция → [Получить список] → [1]...[10] → анкета. _setup_bot_info(), set_my_commands |
| 16 | Integration + smoke tests | not started | Полная интеграция, smoke tests, проверка обоих flow (topic + private chat) |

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
