# Call Bot

## Structured logging (MANDATORY)
Every new or changed code MUST have `structlog` logging. No code without logs. See `.claude/rules/logging.md` for patterns.

## Python 3.13+
Uses **Python 3.13+**. Use modern syntax: `X | None` instead of `Optional[X]`, `list[int]` instead of `List[int]`, PEP 695 generics (`class Foo[T]:`), `TypeIs`, `ReadOnly`, `type` statement.

## Architecture Plan
Phase tracker: `.claude/rules/development-plan.md`.
Implementation plans: `docs/plans/YYYY-MM-DD-<feature-name>.md` — write before each phase.

## Development workflow (MANDATORY)
1. **Brainstorm** — when user asks about architecture, new features, or "how to do X": invoke `superpowers:brainstorming` BEFORE answering. Discuss variants, choose approach
2. **Plan** — invoke `superpowers:writing-plans` to create implementation plan with TDD steps, code review via `superpowers:code-reviewer` agent
3. **Execute** — invoke `superpowers:executing-plans` or `superpowers:subagent-driven-development`. For new code: use `superpowers:test-driven-development` (test first → fail → implement → pass)
4. **Verify** — `/lint` → `/test` → `/commit` → `/progress`

## Plan quality checklist (MANDATORY before writing code)
See `development-plan.md` for full checklist. Read ALL global skills in full (not summaries) before writing the plan. After writing — review plan against remaining skills. 1M context fits everything.

## Post-work command sequence

**Full cycle** — after each development phase:
1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — write tests, run them, fix failures
3. `/test-quality` — hypothesis + manual mutation analysis, verify test quality
4. `/audit` — audit: complexity, dead code, security, typing, error handling
5. `/commit` — commit the result
6. `/progress` — update PROGRESS.md

**Minimal cycle** — for small fixes (typo, template, config):
1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — run tests, fix failures
3. `/commit` — commit the result

Skipping steps is **not allowed**. Changing the order is **not allowed**.

## Periodic optimization (after all development phases complete or before production deploy)
- `/perf` — Python performance: anti-patterns, data structures, caching, materialization
- `/db-audit` — Database: indexes, query patterns, schema types, N+1 detection
- `/e2e` — full-flow scenario tests for all features

## Code quality checks (run manually to audit entire project)
- `/patterns` — design pattern anti-patterns: God classes, unnecessary abstractions, SOLID violations
- `/idioms` — Python idioms: non-idiomatic code, anti-patterns, missing modern Python 3.13+ features
- `/mock-sync` — verify mock_server matches current aiogram + Telegram Bot API, fix gaps, write tests

## Upcoming priorities (delete after implementation)
 5. Воронка
  - Три статуса: cold → potential → in_program
  - Менеджер может перевести контакт в "потенциальные" — закрепляется за ним
  - "В программе" — конечная стадия

## Parallel test execution (pytest-xdist)
Tests run in parallel via `pytest-xdist` (`-n auto --dist loadgroup` in pyproject.toml).
- **DB tests** must be marked `pytestmark = pytest.mark.xdist_group("db")` at module level — this groups them into a single worker to avoid cleanup conflicts
- **All other tests** run in parallel across workers automatically
- When adding new test files that use real Supabase (`supabase` fixture), always add the `xdist_group("db")` marker
- mutmut is NOT used (broken on Python 3.13) — use manual mutation analysis instead

## Git workflow
Always work directly on `master`. No feature branches. Rollback via `git revert` or `git reset` by commit hash.

## Markdown formatting in rules/progress
No blank lines between items in `.claude/rules/*.md`, `PROGRESS.md`. Only exception: one blank line before a markdown table (required for rendering) and before new section headers. Every blank line wastes context tokens.
