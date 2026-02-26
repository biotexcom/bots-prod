# Templates — UI Texts
## CRITICAL
1. **All bot texts in `templates/messages.py`** — never hardcode strings in handlers, dialogs, or services
2. **Frozen dataclass** — `@dataclass(frozen=True, slots=True)` for `ManagerTemplates`, `AdminTemplates`
3. **Methods are `@staticmethod`** — return `str`, accept only primitives as arguments
## HIGH
4. **f-string substitution** — use f-strings, not `.format()` or `%`
5. **Separation by role** — `ManagerTemplates` for manager-facing texts, `AdminTemplates` for admin-facing texts
6. **Emoji in templates only** — if emoji needed, put it in the template method, not in handler code
## MEDIUM
7. **Multiline via `textwrap.dedent`** — for long messages, use dedent to keep code readable
8. **No HTML/Markdown in templates** — aiogram-dialog widgets handle formatting; templates return plain text
