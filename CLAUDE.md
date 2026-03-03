# Call Bot
## Python 3.13+
Uses **Python 3.13+**. Use modern syntax: `X | None` instead of `Optional[X]`, `list[int]` instead of `List[int]`, PEP 695 generics (`class Foo[T]:`), `TypeIs`, `ReadOnly`, `type` statement.
## Architecture Plan
Full development plan: `call-bot-architecture-plan.md`. Phase tracker: `.claude/rules/development-plan.md`.
Implementation plans: `docs/plans/YYYY-MM-DD-<feature-name>.md` — write before each phase.
## Plan quality checklist (MANDATORY before writing code)
Before writing any implementation plan (`docs/plans/`), read these global skills FIRST:
- `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no unnecessary abstractions
- `~/.claude/skills/python-performance/SKILL.md` — optimal data structures, no O(n²), lazy vs eager, caching
- `~/.claude/skills/supabase-postgres-best-practices/SKILL.md` — indexes, query patterns, data types, N+1
Then write the plan applying this knowledge. The plan must produce optimized code from the start. Skipping is **not allowed**.
## Post-work command sequence
**Full cycle** — after each development phase:
1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — write tests, run them, fix failures
3. `/test-quality` — hypothesis + mutmut, verify test quality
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
- `/mock-sync` — verify mock_server matches current aiogram + Telegram Bot API, fix gaps, write tests
## Upcoming priorities (delete after implementation)
- **Блокировка нового списка** — не выдавать новый батч пока менеджер не обработал все контакты из текущего (проверка по статусам в БД)
- **Интеграция с Unitalk** — подключить API телефонии: вебхуки Unitalk для отслеживания звонков, кнопки «Дозвонился»/«Не дозвонился» показывать только после реального звонка (валидация через Unitalk API/webhooks)
- а еще автоматически ставит ьстатус довзонилась не дозвонилась и хранить в фсм стейт в редис 24 часа , что бы удалит ьэто поле с базы данных, что бы десять контактов и все обрабатываются в однос стейт
- еще надо сделать, что бы давались девушке конаткты не те что она обзванивала, а не по статусу new. то есть анкеты должны ть замкнутым кругом если их 10 тыс к примеру, они обзваниваются по кругу, если девушке дали 10, ей дают следующие 10 и надо подумать, что бы разным менеджерам давались разные области, что бы они пересекались не часто!!
- потам над опридумать, если менеджер зацепил девушку как потенциальную, как оставлять ее за менеджером и перносить в другую базу потенциальных, это уже будет по горячее база
- потом некоторые из них пойдут в программу, это уже другая база
 5. Воронка
  - Три статуса: cold → potential → in_program
  - Менеджер может перевести контакт в "потенциальные" — закрепляется за ним
  - "В программе" — конечная стадия
## Git workflow
Always work directly on `master`. No feature branches. Rollback via `git revert` or `git reset` by commit hash.
## Markdown formatting in rules/progress
No blank lines between items in `.claude/rules/*.md`, `PROGRESS.md`, `CLAUDE.md`. Only exception: one blank line before a markdown table (required for rendering). Every blank line wastes context tokens.