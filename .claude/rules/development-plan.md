# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Current Phase: 44
Full phase history: `git log --oneline`. Completed phases: 17–43.
Monorepo libs/ extraction (Phases 38–42) complete — see `docs/plans/2026-03-13-monorepo-libs-extraction.md`.
Trainee refactor plan: `docs/refactor-trainee-card.md` (reviewed against all global skills 2026-03-20).
Phase 43 (Redis storage) complete — see `docs/plans/2026-03-20-phase43-redis-storage.md`.
## Phase 44: Trainee handlers — dialog → callback handlers + render
- Create `call_bot/features/trainee/render.py`, `callbacks.py`, `handlers/card.py`, `handlers/batch.py`
- Create `call_bot/services/trainee_card_service.py` + CardDataFetcher protocol
- Rewrite `handlers/start.py` — remove dialog_manager, use Redis session (`session.reset()` + `call_state.reset()`)
- Rewrite `features/trainee/__init__.py` — remove dialog, add callback routers
- Rewrite `call_poller.py` — bg.update → CardDataFetcher + render_card
- Add Redis cleanup on trainee deactivation — `trainee_list_router` calls `session.reset()` + `call_state.reset()` when owner deactivates trainee
- Delete `dialog/`, `states.py`, `types.py`, `common/bg.py`
- Rewrite tests: contact_card, batch_list, call_poller
- **Rules to update:** `project-structure.md` (dialog/ removed, render/callbacks/handlers added), `handlers.md` (remove dialog references for trainee)
## Phase 45: FastAPI webhook service
- Create `call_bot/api/` — main.py, routes/unitalk.py, routes/sentry_alert.py, routes/health.py, Dockerfile
- Create `call_bot/models/unitalk.py` — CallEndPayload, CallData, HistoryCallEntry
- Move `call_bot/models/import_result.py` from `services/results.py`
- Delete `call_bot/webhook/` (aiohttp server)
- Update `main.py` — remove webhook server
- Rewrite webhook tests → FastAPI TestClient
- **Rules to update:** `project-structure.md` (webhook/ → api/), `main.md` (remove webhook server)
## Phase 46: Sentry + notify_error removal
- Add `sentry_sdk.init()` to bot `main.py` and `call_bot/api/main.py`
- Add `sentry_dsn` + `sentry_webhook_secret` to `libs/config.py` Settings
- Simplify `libs/middleware/dispatcher/error_handler.py` — remove notify callback
- Simplify `libs/middleware/__init__.py` — remove notify param from `get_global_middleware()`
- Remove `_notify_errors` closure from `main.py`
- Delete `libs/common/notify_error.py`
- Remove notify_error_topic calls from `call_poller.py`, `contact_card_actions.py`
- Delete `tests/common/test_notify_error.py`, update `tests/middleware/test_error_handler.py`
- **Rules to update:** `project-structure.md` (notify_error removed), `error-handling.md` (Sentry replaces notify_error_topic), `middleware.md` (no notify callback), `main.md` (sentry_sdk.init)
## Plan Quality Checklist (MANDATORY)
Before writing any implementation plan (`docs/plans/`), read these global skills FIRST:
- `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no God classes, no unnecessary abstractions
- `~/.claude/skills/python-performance/SKILL.md` — optimal data structures, no O(n²), lazy vs eager, caching
- `~/.claude/skills/supabase-postgres-best-practices/SKILL.md` — indexes on WHERE/JOIN/FK, data types, N+1, keyset pagination
- `~/.claude/skills/python-layered-architecture/SKILL.md` — layer violations, wrong imports direction, misplaced logic
- `~/.claude/skills/python-idioms/SKILL.md` — anti-patterns (mutable defaults, bare except, range(len)), modern syntax
- `~/.claude/skills/async-python-patterns/SKILL.md` — fire-and-forget tasks, blocking calls in async, missing cancellation
- `~/.claude/skills/error-handling-patterns/SKILL.md` — bare except, swallowed errors, missing validation at boundaries
Then write the plan applying this knowledge. Skipping is **not allowed**.
## Workflow
- One phase = one clean session
- Plan checklist BEFORE writing code (see above)
- Full cycle after phase: /lint → /test → /test-quality → /audit → /commit → /progress
- Minimal cycle for small fixes: /lint → /test → /commit
- Do NOT start the next phase without /clear — stale context causes mistakes
