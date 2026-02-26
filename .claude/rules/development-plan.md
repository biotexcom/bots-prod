# Development Plan — Status Tracker
## Current Phase: Phase 7 — main.py + integration
Source: `call-bot-architecture-plan.md`

| # | Phase | Status | Update rules after |
|---|-------|--------|-------------------|
| 1 | Infrastructure (config, errors, constants, migration, .env) | done (5de92db) | — |
| 1.5 | DB infra + mock server (schema, env files, test fixtures) | done (9094a47) | — |
| 2 | Models + Repository (Contact, contact_repo, protocols) | done (1dbf7b8) | — |
| 3 | Services (batch, call_result, import) | done (35f1dc0) | — |
| 4 | DI + Middleware (providers, error/logging/chat_action) | done (8baf361) | — |
| 5 | Manager dialogs (states, windows, templates) | done (0152806) | handlers.md — refine based on real code |
| 6 | Admin handlers (upload CSV, roles filter) | done (95ce974) | handlers.md — add admin patterns |
| 7 | main.py + integration | not started | architecture.md — final project structure |

## Rules Update Schedule
| After phase | What to update |
|-------------|---------------|
| 5 (dialogs) | `handlers.md` — refine aiogram-dialog patterns based on real code |
| 6 (admin) | `handlers.md` — add admin handler patterns |
| 7 (main.py) | `architecture.md` — final project structure |
| Feature "Callback reminders" | Create `workers.md` |
| Feature "Contact statuses" | Create `business-logic.md` |

## Workflow
- One phase = one clean session
- After completing a phase: /lint → /test → /test-quality → /audit → /commit → /progress
- Do NOT start the next phase without /clear — stale context causes mistakes
