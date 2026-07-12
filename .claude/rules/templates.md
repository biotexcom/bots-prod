# Templates — UI Texts
## CRITICAL
1. **Per-feature `templates.py`** — each feature keeps its own templates in `features/<name>/templates.py`. Never hardcode strings in handlers, dialogs, or services.
2. **Frozen dataclass** — `@dataclass(frozen=True, slots=True)` per template class.
3. **Methods are `@staticmethod`** — return `str`, accept only primitives as arguments.
4. **`i18n.py` for bilingual** — `_t(ru, uz)`, `_plural_ru()`, `_plural_uz()` in `libs/core/i18n.py`. Language determined per-user via `_lang_var` ContextVar (set by `LangMiddleware`, default `"ru"`).
## HIGH
5. **f-string substitution** — use f-strings, not `.format()` or `%`.
6. **Separation by feature** — each feature keeps its own `templates.py`. Shared texts live in `libs/templates/` per middleware.
7. **Emoji in templates only** — if emoji needed, put it in the template method, not in handler code.
8. **Non-feature texts** — `libs/bot_info.py` for lifecycle texts (`set_my_description`, `set_my_commands`).
## MEDIUM
9. **Multiline via `textwrap.dedent`** — for long messages, keeps code readable.
10. **No HTML/Markdown unless rendering requires it** — for accordion blocks (`<blockquote expandable>`), set `parse_mode="HTML"` on the calling render and HTML-escape user-provided fields at the embedding boundary.
11. **Bilingual UI via `_t(ru, uz)` (MANDATORY)** — every trainee-facing string (message text, button label, popup) returns `_t(ru=..., uz=...)`. Default lang is `ru`; `LangMiddleware` flips to `uz` when `event.from_user.language_code` matches. Hardcoded Russian is allowed ONLY for: persisted DB / Redis enum strings, log event names (snake_case), exception messages, code comments / docstrings. Existing enums (City, BloodType) use `_city_display()` / `_blood_type_display()` helpers. Every templates file MUST carry a test asserting the UZ branch via `_lang_var.set("uz")`.
12. **`libs/templates/` organization by middleware — DRY, single source of truth.** Generic access / UX / content-filter strings live in `libs/templates/`, NOT in per-feature `templates/access.py`.

| File | Class | Used by |
|------|-------|---------|
| `libs/templates/manager_access.py` | `ManagerAccessTemplates` | `ManagerAccessMiddleware` — `no_access`, `deactivated` |
| `libs/templates/content_filter.py` | `ContentFilterTemplates` | `ContentFilterMiddleware` — `use_menu_buttons` (default_msg), `send_text` (per-state rule reply) |
| `libs/templates/main_keyboard.py` | `build_tab_row`, `TabSwitch`, `tab_already_active_popup`, `*_LABELS` | inline-tab anchor row |
| `libs/templates/flows.py` | `flow_prompt_text_input` | generic FALLBACK prompt; each flow normally supplies its own per-action text (see handlers-potential.md §39) |

All bilingual via `libs.core.i18n._t(ru, uz)`. Features import from `libs.templates.<file>`; per-feature duplicates are FORBIDDEN. Default fallback for `ContentFilterMiddleware` is `use_menu_buttons` (softer UX).
13. **`«short»` + `<blockquote expandable>` accordion.** Track-state lines (track-A / track-B / sub-treatment / sub-other / mode banners) embed `«{short_ru/uz}»` from the latest LLM event's `short_*` field. After every line with non-empty `full_ru/full_uz`, append `<blockquote expandable>{full_*}</blockquote>` with HTML-escape at the embedding boundary. `parse_mode="HTML"` is mandatory on every render that emits the accordion. Helper `format_full_text_block(full_ru, full_uz)` does cross-lang fallback + escape.
14. **LLM / Claude error banners** — `ClaudeBannerTemplates` in `libs/templates/claude_banners.py` holds the bilingual `⚠️` banner strings; `classify_error(text)` returns a frozen `ClassifiedError(text=…, category=…)` (kw_only; `category` is a 6-member Literal). The transient/serious severity split is REMOVED — EVERY category routes through the single choke point `log_claude_error()` → `logger.error` → error topic; `category` stays as a log field. User-facing banners go ONLY through `classified.banner_or(<surface fallback>)` — for `unknown` it substitutes the surface's own «could not …» wording (a direct `.text` read is a drift-locked violation). `rate_limit` requires a rate-limit-shaped substring (`rate limit` / `rate_limit` / `ratelimit` / `429`); bare `limit`/`rate` falls to `unknown`; `credit`/`usage limit` → `credit_limit` (the $200/mo Agent-SDK pool banner). Shared by every Claude surface (potential normalizer + QA assistant).
