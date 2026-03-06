# Templates — UI Texts
## CRITICAL
1. **Per-feature `templates.py`** — each feature keeps its own templates in `features/<name>/templates.py`. Never hardcode strings in handlers, dialogs, or services
2. **Frozen dataclass** — `@dataclass(frozen=True, slots=True)` per template class
3. **Methods are `@staticmethod`** — return `str`, accept only primitives as arguments
4. **`i18n.py` for bilingual** — `_t(ru, uz)`, `_plural_ru()`, `_plural_uz()` in `libs/i18n.py`. Language determined per-user via `_lang_var` ContextVar (set by `LangMiddleware`, default `"ru"`). Topic templates (Russian only) don't import it
## HIGH
5. **f-string substitution** — use f-strings, not `.format()` or `%`
6. **Separation by feature** — `ManagerDialogTemplates` in `features/manager_dialog/templates.py`, `TopicTemplates` in `features/topic/templates.py`, etc.
7. **Emoji in templates only** — if emoji needed, put it in the template method, not in handler code
8. **Non-feature texts** — `libs/bot_info.py` for lifecycle texts (set_my_description, set_my_commands)
## MEDIUM
9. **Multiline via `textwrap.dedent`** — for long messages, use dedent to keep code readable
10. **No HTML/Markdown in templates** — aiogram-dialog widgets handle formatting; templates return plain text
