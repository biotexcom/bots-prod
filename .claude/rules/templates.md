# Templates — UI Texts
## CRITICAL
1. **Per-feature `templates.py`** — each feature keeps its own templates in `features/<name>/templates.py`. Never hardcode strings in handlers, dialogs, or services
2. **Frozen dataclass** — `@dataclass(frozen=True, slots=True)` per template class
3. **Methods are `@staticmethod`** — return `str`, accept only primitives as arguments
4. **`i18n.py` for bilingual** — `_t(ru, uz)`, `_plural_ru()`, `_plural_uz()` in `libs/i18n.py`. Language determined per-user via `_lang_var` ContextVar (set by `LangMiddleware`, default `"ru"`). Topic templates (Russian only) don't import it
## HIGH
5. **f-string substitution** — use f-strings, not `.format()` or `%`
6. **Separation by feature** — each feature keeps its own `templates.py` (e.g. `trainee/templates/batch_list.py`). Shared texts live in `libs/templates/` per middleware.
7. **Emoji in templates only** — if emoji needed, put it in the template method, not in handler code
8. **Non-feature texts** — `libs/bot_info.py` for lifecycle texts (set_my_description, set_my_commands)
## MEDIUM
9. **Multiline via `textwrap.dedent`** — for long messages, use dedent to keep code readable
10. **No HTML/Markdown in templates** — aiogram-dialog widgets handle formatting; templates return plain text
11. **Bilingual UI via `_t(ru, uz)` (MANDATORY)** — every trainee-facing string (message text, button label, popup) returns `_t(ru=..., uz=...)` from `libs.i18n`. **Phase S11 — `⚠️` icon FORBIDDEN in track-state list templates (potential-list-ui.md §11):** the words «задержка» / «не пришла» / «закончилось» / «срок прошёл» carry overdue meaning by themselves; the icon was redundant. Affected templates were stripped in S11 — do not reintroduce. Hint-table strings (sub-card hints) and popup/error strings retain `⚠️` because they signal warning levels in different surfaces. Default lang is `ru`; `LangMiddleware` flips to `uz` when `event.from_user.language_code` matches. Hardcoded Russian is allowed ONLY for persisted values (DB/Redis enum strings — PM-1), log event names (snake_case), exception messages, code comments/docstrings. Existing enums (City, BloodType) use `_city_display()` / `_blood_type_display()` helpers. Every templates file MUST carry a test asserting the UZ branch via `_lang_var.set("uz")`. Inline-tab anchor row (S5c): `libs/templates/main_keyboard.py` exports `build_tab_row(active_tab)` returning two coloured `InlineKeyboardButton`s (active = `style="success"`, inactive = `style="primary"`, Bot API ≥ 9.4 + aiogram ≥ 3.25) with bilingual labels via `_t`. Same module exports `TabSwitch(CallbackData, prefix="tab")` (co-located with its only producer to preserve `libs/`-purity layering), `tab_already_active_popup()` (bilingual toast text), and the `OBZVON_LABELS` / `POTENTIAL_LABELS` / `ALL_TAB_LABELS` `_Final[frozenset[str]]` constants — kept as a stability lock for the bilingual labels.
12. **`libs/templates/` organization by middleware — MANDATORY, DRY, single source of truth.** Generic access / UX / content-filter strings live in `libs/templates/`, NOT in per-feature `templates/access.py`. Layout:

    | File | Class | For which middleware |
    |------|-------|----------------------|
    | `libs/templates/manager_access.py` | `ManagerAccessTemplates` | `ManagerAccessMiddleware` (role check in private DM) — `no_access`, `deactivated` |
    | `libs/templates/content_filter.py` | `ContentFilterTemplates` | `ContentFilterMiddleware` — `use_menu_buttons` (default_msg), `send_text` (per-state rule reply) |

    All bilingual via `libs.i18n._t(ru, uz)`. Features import from `libs.templates.<file>`; creating per-feature duplicates is FORBIDDEN — always use shared libs. Default fallback for `ContentFilterMiddleware` is `use_menu_buttons` (softer UX) — don't introduce feature-local `text_only` duplicates.

    **Phase S9 — `ContentRule` registration moves to `register_all`.** The `ContentFilterTemplates.use_menu_buttons()` and `send_text()` strings still live in `libs/templates/content_filter.py` — features no longer construct their own `ContentFilterMiddleware` instances. Each feature's `register_all(parent, content_mw)` registers its rules via `content_mw.register(state.state, ContentRule(frozenset({"text"}), ContentFilterTemplates.send_text()))`. The `_lang_var` ContextVar is request-scoped, so the bilingual reply text resolves at fire time per the user's language; the registered rule object captures the SAME rule for every language (rule equality is structural).


12. **Phase S13 — `«short»` + `<blockquote expandable>` + LLM error banners.** Track-state lines (track-A / track-B / sub-treatment / sub-other / mode banners) embed `«{short_ru/uz}»` (from latest LLM-event `short_*`) inline in the line. After every line with non-empty `full_ru/full_uz`, append `<blockquote expandable>{full_*}</blockquote>` (HTML-escape applied at the embedding boundary). Mandatory `parse_mode="HTML"` on every render that emits the accordion (sub_treatment + sub_other + main_card). Pure helper `format_full_text_block(full_ru, full_uz) -> str` does cross-lang fallback + html.escape. LLM-failure surface uses `format_llm_error_banner(category)` from `potential.features.potential_pipeline.render.llm_error_banner` — 3 categories (`transient`/`system`/`content`) with bilingual templates in `LLMErrorBannerTemplates` (🔴/🚫/⚠️). DL-S13-5 worst-case main-card length stays ≤4096 chars. New `format_day_month(date)` helper in `weekday.py` returns "DD месяц" Russian genitive month name / "DD oy" Uzbek (used in track-A closed-state lines).
