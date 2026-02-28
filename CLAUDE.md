# Call Bot
## Python 3.13+
Uses **Python 3.13+**. Use modern syntax: `X | None` instead of `Optional[X]`, `list[int]` instead of `List[int]`, PEP 695 generics (`class Foo[T]:`), `TypeIs`, `ReadOnly`, `type` statement.
## Architecture Plan
Full development plan: `call-bot-architecture-plan.md`. Phase tracker: `.claude/rules/development-plan.md`.
## Post-work command sequence
**ALWAYS** run these commands **in this exact order** after any work, even if little code was written:
1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — write tests, run them, fix failures
3. `/test-quality` — hypothesis + mutmut, verify test quality
4. `/audit` — audit: complexity, dead code, security, typing, error handling
5. `/commit` — commit the result
6. `/progress` — update PROGRESS.md
Skipping steps is **not allowed**. Changing the order is **not allowed**.
## Upcoming priorities (delete after implementation)
- **Блокировка нового списка** — не выдавать новый батч пока менеджер не обработал все контакты из текущего (проверка по статусам в БД)
- **Интеграция с Unitalk** — подключить API телефонии: вебхуки Unitalk для отслеживания звонков, кнопки «Дозвонился»/«Не дозвонился» показывать только после реального звонка (валидация через Unitalk API/webhooks)
## Git workflow
Always work directly on `master`. No feature branches. Rollback via `git revert` or `git reset` by commit hash.
## Markdown formatting in rules/progress
No blank lines between items in `.claude/rules/*.md`, `PROGRESS.md`, `CLAUDE.md`. Only exception: one blank line before a markdown table (required for rendering). Every blank line wastes context tokens.