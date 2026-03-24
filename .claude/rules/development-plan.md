# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Plan Quality Checklist (MANDATORY)
Before writing any implementation plan (`docs/plans/`), read these global skills FIRST:
- `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no God classes, no unnecessary abstractions
- `~/.claude/skills/python-performance/SKILL.md` — optimal data structures, no O(n²), lazy vs eager, caching
- `~/.claude/skills/supabase-postgres-best-practices/SKILL.md` — indexes on WHERE/JOIN/FK, data types, N+1, keyset pagination
- `~/.claude/skills/python-layered-architecture/SKILL.md` — layer violations, wrong imports direction, misplaced logic
- `~/.claude/skills/python-idioms/SKILL.md` — anti-patterns (mutable defaults, bare except, range(len)), modern syntax
- `~/.claude/skills/async-python-patterns/SKILL.md` — fire-and-forget tasks, blocking calls in async, missing cancellation
- `~/.claude/skills/error-handling-patterns/SKILL.md` — bare except, swallowed errors, missing validation at boundaries
Read each SKILL.md **in full** (including all references/), not just the summary. 1M context allows this. Skipping is **not allowed**.
Then write the plan applying this knowledge.
## Plan Review (MANDATORY — after writing plan, before implementation)
After the plan is written, read ALL remaining global skills and review the plan against them:
- `~/.claude/skills/structured-logging/SKILL.md` — missing log statements, wrong log levels, PII in logs
- `~/.claude/skills/tighten-types/SKILL.md` — loose types, missing annotations, Any usage
- `~/.claude/skills/try-except/SKILL.md` — broad except, by-catch risk, swallowed errors
- `~/.claude/skills/pre-mortem/SKILL.md` — fragile spots, implicit assumptions, likely failures
- `~/.claude/skills/python-testing-strategies/SKILL.md` — missing test cases, wrong test type
- `~/.claude/skills/test-quality/SKILL.md` — untested edge cases, mutation gaps
Read each in full. Then re-check the plan: report issues found, fix the plan, then proceed to implementation.
## Workflow (MANDATORY — superpowers skills)
- **Brainstorm first** — `superpowers:brainstorming` when task is unclear or involves architecture decisions
- **Plan** — `superpowers:writing-plans` for implementation plan with TDD steps + `superpowers:code-reviewer` agent review
- **TDD for new code** — `superpowers:test-driven-development`: write failing test → implement → pass. NOT for renames/refactoring
- **Execute** — `superpowers:executing-plans` or `superpowers:subagent-driven-development`
- One phase = plan + review + implement in same session (1M context fits all)
- Plan checklist BEFORE writing plan (see above)
- Plan review AFTER writing plan, BEFORE implementation (see above)
- Full cycle after phase: /lint → /test → /test-quality → /audit → /commit → /progress
- Minimal cycle for small fixes: /lint → /test → /commit
- /clear between phases — previous phase context is noise for the next one
## Completed Phase Cleanup
After a phase is done and committed: delete its description from this file. Keep only one-line reference with commit hash. Full details live in PROGRESS.md and `docs/plans/`.
## Current Phase: 55
Full phase history: `git log --oneline`. Completed phases: 17–54, 51.
Phase 44 (Trainee handlers) complete — see `docs/plans/2026-03-20-phase44-trainee-handlers.md`.
Phase 45 (FastAPI webhook) complete — see `docs/plans/2026-03-21-phase45-fastapi-webhook.md`.
Phase 46 (Sentry + notify_error removal) complete — see `docs/plans/2026-03-21-phase46-sentry-notify-removal.md`.
Phase 47 (Lifecycle → Router Events) complete — see `docs/plans/2026-03-21-phase47-lifecycle-to-router-events.md`.
Phase 48 (Monorepo Preparation) complete — see `docs/plans/2026-03-22-phase48-monorepo-prep.md`.
Phase 49 (Test Reorganization) complete — see `docs/plans/2026-03-22-phase49-test-reorganization.md`.
Phase 52 (Production Deploy) complete — see `docs/plans/2026-03-23-phase52-production-deploy.md`. Commits: 7044755, 6cca1e0.
Phase 50 (OCR Generic Refactor) complete — see `docs/plans/2026-03-23-phase50-ocr-generic-refactor.md`. Commits: 9833df4..a7deca4.
Phase 51 (API refactor + Sentry webhook) complete — see `docs/plans/2026-03-24-phase51-api-refactor-sentry.md`. Commits: da61efe..a4f6048.
Phase 53 (Per-Trainee SIP Line) complete — see `docs/plans/2026-03-23-phase53-per-trainee-sip.md`. Commit: 35df2d4.
Phase 54 (Webhook Payload Fix) complete — see `docs/plans/2026-03-23-phase54-webhook-payload-fix.md`. Commit: a99e665.
## Phase 55: Remove Poller + /start Resumes Batch
**Goal:** Remove `CallPollerService` (webhook is reliable, poller never needed). Change `/start` so trainee continues from where she left off instead of restarting from the beginning. Reduce calling flag TTL to 1 minute.
**Context & motivation:**
- Unitalk confirmed: `meta=null` webhooks are non-API calls (incoming/manual). Our API calls always get `meta` back correctly.
- Production logs (24 Mar): poller started 1 time, found result 0 times. Webhook delivered every result. Poller is dead code.
- Current `/start` does full `session.reset()` + `call_state.reset()` — trainee loses her position (`last_contact_id`) and restarts from `calc_start_position`. She keeps getting the same contacts.
- `_CALLING_TTL = 660` (11 min) was sized for poller's 10-min max duration. Without poller, 1 min is enough for webhook delivery.
**Changes:**
### Part A: Remove poller (deletion — many files)
1. **Delete** `call_bot/services/call_poller.py` — `CallPollerService` (260 lines)
2. **Delete** `call_bot/common/active_pollers.py` — `register_poller`, `cancel_poller`, `get_active_pollers`, `poller_done_callback`
3. **Delete** `call_bot/providers/call_poller.py` — `CallPollerProvider`
4. **Delete** `call_bot/services/protocols.py: CallPollerEnsurer` — remove protocol (keep other protocols in file)
5. **Modify** `call_bot/features/trainee/handlers/card.py` — remove `ensure_polling()` call from `on_call_impl()`. After `direct_call()` succeeds, just log + return (webhook will deliver result)
6. **Modify** `call_bot/features/trainee/handlers/start.py` — remove `cancel_poller` / `get_active_pollers` imports and the "Cancel stale pollers" loop
7. **Modify** `call_bot/features/trainee/__init__.py` — remove `restore_active_pollers` from `router.startup()`
8. **Modify** `call_bot/providers/__init__.py` — `get_all_providers()` auto-discovers, but verify `call_poller.py` deletion removes it
9. **Delete tests:** `tests/call_bot/services/test_call_poller.py`, `tests/call_bot/common/test_active_pollers.py`, `tests/call_bot/providers/test_call_poller_provider.py` (if exists)
10. **Update tests** that mock/reference poller: card handler tests, start handler tests, scenario tests
### Part B: /start resumes batch position
11. **Add** `RedisTraineeSession.reset_keep_cursor()` — deletes `batch` and `msg_id` fields but **preserves `last_contact_id`**
12. **Modify** `cmd_start` in `start.py`:
    - Remove `has_active_call` guard (no more blocking /start)
    - Replace `session.reset()` → `session.reset_keep_cursor()`
    - Keep `call_state.reset()` (old call results not needed)
13. **Modify** `on_understood` in `batch.py` — when `last_contact_id` exists in session, use it as cursor for `get_batch()` instead of `calc_start_position`. Only compute `calc_start_position` for truly new trainees (no `last_contact_id`)
### Part C: Reduce calling TTL
14. **Modify** `call_bot/repositories/redis_call_state.py` — `_CALLING_TTL = 60` (1 min, was 660)
### Part D: TelegramErrorHandler replaces Sentry entirely
15. **Create** `libs/common/telegram_error_handler.py` — `TelegramErrorHandler(logging.Handler)` + `setup_telegram_error_handler()`. Catches all ERROR+ logs from stdlib logging (structlog writes through it), sends `bot.send_message()` to error topic. Duplicate suppression, traceback formatting, 4000-char Telegram limit. Adapted from leeds_bot.
16. **Modify** `main.py` — add `setup_telegram_error_handler(bot, ...)`, remove `sentry_sdk.init()` + `import sentry_sdk`
17. **Modify** `api_main.py` — add `setup_telegram_error_handler(bot, ...)`, remove `sentry_sdk.init()` + `import sentry_sdk`, remove `sentry.router` include
18. **Delete** `libs/api/routes/sentry.py` — replaced by TelegramErrorHandler
19. **Delete** `tests/libs/api/test_sentry.py` — tests for deleted route
20. **Remove** `sentry_dsn`, `sentry_webhook_secret` from `libs/config.py: Settings` — Sentry gone. Keep `error_topic_group_id` + `error_topic_id` (used by TelegramErrorHandler)
21. **Remove** `SENTRY_DSN`, `SENTRY_WEBHOOK_SECRET` from `.env`, `.env.test`, `.env.example`, `.github/workflows/deploy.yml`. Keep `ERROR_TOPIC_GROUP_ID` + `ERROR_TOPIC_ID`
22. **Remove** `sentry-sdk` from `pyproject.toml` dependencies
23. **Cleanup** Sentry Internal Integration in Sentry UI (manual — delete integration + alert rule)
**Size:** ~300 lines deleted, ~50 lines new, ~30 lines changed
**Rules to update after:** `project-structure.md` (remove poller files, remove sentry route, add telegram_error_handler), `handlers.md` (#16 poller lifecycle), `error-handling.md` (#3 remove Sentry entirely → TelegramErrorHandler, #8 remove background poller), `main.md` (remove restore_active_pollers + sentry_sdk.init, add error handler setup), `async.md` (remove poller task references), `dependency-injection.md` (#14 remove sentry route mention)
**Depends on:** nothing
