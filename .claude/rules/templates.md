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
11. **Bilingual UI via `_t(ru, uz)` (MANDATORY)** — every trainee-facing string (message text, button label, popup, topic name via helper) returns `_t(ru=..., uz=...)` from `libs.i18n`. Default lang is `ru`; `LangMiddleware` flips to `uz` when `event.from_user.language_code` matches. Hardcoded Russian is allowed ONLY for persisted values (DB/Redis enum strings — PM-1), log event names (snake_case), exception messages, code comments/docstrings. Existing enums (City, BloodType) use `_city_display()` / `_blood_type_display()` helpers. Every templates file MUST carry a test asserting the UZ branch via `_lang_var.set("uz")`. Topic names for `bot.create_forum_topic(name=...)` go through a helper (e.g. `topic_title()`) that calls `_t(ru, uz)` — language resolved at creation time per trainee
12. **`libs/templates/` organization by middleware — MANDATORY, DRY, single source of truth.** Generic access / UX / content-filter strings live in `libs/templates/`, NOT in per-feature `templates/access.py`. Layout:

    | File | Class | For which middleware |
    |------|-------|----------------------|
    | `libs/templates/manager_access.py` | `ManagerAccessTemplates` | `ManagerAccessMiddleware` (role check in private DM) — `no_access`, `deactivated` |
    | `libs/templates/content_filter.py` | `ContentFilterTemplates` | `ContentFilterMiddleware` — `use_menu_buttons` (default_msg), `send_text` (per-state rule reply) |
    | `libs/templates/topic.py` | `TopicTemplates` | `TopicAccessMiddleware` for supergroup forum topics (call_bot/topic, visa_bot/topic) — `no_access`, `use_menu_buttons`, `cleared` |

    All bilingual via `libs.i18n._t(ru, uz)`. Features import from `libs.templates.<file>`; creating per-feature duplicates is FORBIDDEN — always use shared libs. Default fallback for `ContentFilterMiddleware` is `use_menu_buttons` (softer UX) — don't introduce feature-local `text_only` duplicates.
