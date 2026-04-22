# Call Bot

## Structured logging (MANDATORY)
Every new or changed code MUST have `structlog` logging. No code without logs. See `.claude/rules/logging.md` for patterns.

## Python 3.13+
Uses **Python 3.13+**. Use modern syntax: `X | None` instead of `Optional[X]`, `list[int]` instead of `List[int]`, PEP 695 generics (`class Foo[T]:`), `TypeIs`, `ReadOnly`, `type` statement.

## Environment files
- **`.env`** — mirrors production server. Same values as AWS. NOT for local development
- **`.env.test`** — local dev/test config (local Postgres, local Redis). Loaded when `ENV=test`
- **`.env.example`** — template committed to git

## Architecture Plan
Phase tracker: `.claude/rules/development-plan.md`.
Implementation plans: `docs/plans/YYYY-MM-DD-<feature-name>.md` — write before each phase.

## Development workflow (MANDATORY)
1. **Brainstorm** — `superpowers:brainstorming` when task is unclear or involves architecture
2. **Plan** — `superpowers:writing-plans` for implementation plan with TDD steps
3. **Review plan** — read global skills one by one **in main context** (no subagents), check plan against each (see `development-plan.md` section 2)
4. **Execute** — implement tasks from plan directly in main context. **No subagents for plan writing or execution** — they lose context, summarize instead of reading, and skip details
5. **Post-work** — mandatory sequence below (section "Post-work command sequence")

## Post-work command sequence — STRICTLY SEQUENTIAL

**Full cycle** — after each development phase. Run each command in the exact numbered order. Finish the previous command + fix its findings BEFORE starting the next one. No parallel execution, no subagent delegation:
1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues — THEN proceed to (2)
2. `/test-quality` — hypothesis + manual mutation analysis, verify test quality — THEN proceed to (3)
3. `/audit` — audit: complexity, dead code, security, typing, error handling — THEN proceed to (4)
4. **Manual diff review in main context, 6 sequential passes, NO subagents** — THEN proceed to (5):
    1. Code review — style, patterns, project rules compliance (.claude/rules/*.md)
    2. Code simplifier — duplication, over-abstraction, YAGNI violations
    3. Silent-failure hunter — swallowed exceptions, inadequate fallbacks
    4. Type design — new Protocols / dataclasses / Pydantic models
    5. Comment analyzer — comment accuracy + WHY vs WHAT
    6. Test coverage — gaps, untested branches, missing edge cases
    Do NOT invoke `/pr-review-toolkit:review-pr` — that skill spawns subagents (violates "no subagents" rule).
5. `/commit` — commit the result — THEN proceed to (6)
6. `/progress` — update PROGRESS.md

Skipping steps is **not allowed**. Changing the order is **not allowed**. Running steps in parallel is **not allowed**. Delegating any step to a subagent is **not allowed**.
Note: `/test` (full suite) is NOT in the post-work chain — subagents run tests per task during execution. Full suite run manually before merge to main.

## Periodic optimization (after all development phases complete or before production deploy)
- `/perf` — Python performance: anti-patterns, data structures, caching, materialization
- `/db-audit` — Database: indexes, query patterns, schema types, N+1 detection
- `/e2e` — full-flow scenario tests for all features

## Code quality checks (run manually to audit entire project)
- `/patterns` — design pattern anti-patterns: God classes, unnecessary abstractions, SOLID violations
- `/idioms` — Python idioms: non-idiomatic code, anti-patterns, missing modern Python 3.13+ features
- `/mock-sync` — verify mock_server matches current aiogram + Telegram Bot API, fix gaps, write tests

## Test execution
**During call_bot development:** `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15 sec). Do NOT run visa_bot tests.
**Full suite (before merge to main):** `pytest tests/` (~50 sec).
Tests run in parallel via `pytest-xdist` (`-n auto --dist loadgroup` in pyproject.toml).
- **DB tests** must be marked `pytestmark = pytest.mark.xdist_group("call_bot_db")` at module level (potential/call_bot share the same DB schema — single worker avoids cleanup conflicts)
- **All other tests** run in parallel across workers automatically
- When adding new test files that use real asyncpg (`test_pool` fixture), always add the `xdist_group("call_bot_db")` marker
- mutmut is NOT used (broken on Python 3.13) — use manual mutation analysis instead

## Potential pipeline package (Phase S1b+)
Separate top-level package `potential/` alongside `call_bot/` and `visa_bot/`. Handles the "⭐ Потенциальные" Private Chat Topic workflow for trainees. Architecture: `docs/potential/architecture.md`. Business specs: `docs/potential/*.md`.
- **S1b DONE (2026-04-21):** package scaffold, `candidate_events` table, `contacts.pipeline_added_at`, namespaced migration runner, `libs/telegram/` generics, `libs/common/time.py`, `CallTopicService`, disposition + webapp contact integration, trainee /start creates both topics, potential /start renders empty-list placeholder. All UI-texts bilingual ru/uz via `_t(ru, uz)`.
- **Pending S2–S7:** main card, tracks A/B/C, finals, history, filters, LLM integration, topic lifecycle (hide_if_empty, TopicFilter wiring)
- **Mandatory for every phase:** bilingual UI via `libs.i18n._t(ru, uz)` for every trainee-facing string. Hardcoded Russian forbidden except persisted enum values (PM-1), log event names, exception messages, code comments. See `docs/potential/architecture.md §0` and `.claude/rules/templates.md §11`.

## Git workflow
- **`master`** — development branch. All work happens here
- **`main`** — production branch. Deploy via `git merge master` into `main` then push
- Never commit directly to `main`. Always develop on `master`, merge to `main` when ready to deploy
- No feature branches. Rollback via `git revert` or `git reset` by commit hash

## Markdown formatting in rules/progress
No blank lines between items in `.claude/rules/*.md`, `PROGRESS.md`. Only exception: one blank line before a markdown table (required for rendering) and before new section headers. Every blank line wastes context tokens.
