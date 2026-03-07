# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Current Phase: 33
Source: `call-bot-architecture-plan.md`.
Full phase history: `git log --oneline`. Completed phases: 17–32.
## Phase 32 (done) — Error handling audit + shared notify + except fixes
**Commit:** (pending)
**Summary:** Extracted shared `notify_error_topic()` to `common/notify_error.py`. Added `UserError`/`InfraError` intermediate classes. `WrongPhoneError` moved from `UnitalkError` to `UserError`. Removed `OcrError` intermediate class. `get_passport.py` uses reply+raise (middleware notifies). `contact_card.py` on_call notifies owner for SIP_NOT_FOUND/API_DOWN. `webhook/unitalk.py` notifies on store_result failure. Narrowed `except Exception` to `(ConnectionError, TimeoutError, RedisError)` in batch_list/contact_card. Added structlog to repos, handlers, middleware. Updated error-handling.md with error matrix.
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
