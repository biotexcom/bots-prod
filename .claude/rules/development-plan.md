# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Current Phase: 36 — DONE
Source: `call-bot-architecture-plan.md`.
Full phase history: `git log --oneline`. Completed phases: 17–36.
### Phase 36A: Poller hardening
**Problem:** поллер крутится бесконечно, если вебхук уже доставил результат или Unitalk не вернул запись. При `bg.update()` язык всегда русский (ContextVar не установлен).
**Fixes:**
1. **Таймаут 10 минут** — `_MAX_POLL_DURATION = 600`. После 10 минут поллер логирует `poll_timeout`, отправляет `notify_error_topic()`, и завершается
2. **Проверка Redis перед каждым циклом** — если вебхук уже записал результат в Redis (`WebhookResultStore`), поллер логирует `poll_webhook_delivered` и завершается без дублирования записи
3. **Язык в bg.update()** — `ensure_polling()` принимает `lang: str` (из `_lang_var.get()` в геттере). Поллер ставит `_lang_var.set(lang)` перед `bg.update()` — карточка перерисовывается на языке пользователя
### Phase 36B: Шаг «пароль» в add_trainee
**Текущий флоу:** get_id → get_passport → get_pseudonym → get_email → upsert
**Новый флоу:** get_id → get_passport → get_pseudonym → get_email → **get_password** → upsert
- Новый шаг 5: `get_password.py` — ввод пароля после email
- Новое FSM-состояние `TopicSG.waiting_password`
- ContentFilterMiddleware rule для `waiting_password`
- Шаблон `templates/get_password.py`
- Пароль передаётся через `state.update_data(password=...)` и сохраняется в upsert
**Rules to update after implementation:**
- `.claude/rules/error-handling.md` #8 — добавить: поллер завершается по таймауту 10 мин + проверяет Redis
- `.claude/rules/handlers.md` #22 — обновить описание lifecycle поллера + lang propagation через поллер
- `.claude/rules/project-structure.md` — добавить `get_password.py` и `templates/get_password.py`
- `.claude/rules/topic-handlers.md` — обновить описание add_trainee флоу (5 шагов)
## Plan Quality Checklist (MANDATORY)
Before writing any implementation plan (`docs/plans/`), read these global skills FIRST:
- `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no God classes, no unnecessary abstractions
- `~/.claude/skills/python-performance/SKILL.md` — optimal data structures, no O(n²), lazy vs eager, caching
- `~/.claude/skills/supabase-postgres-best-practices/SKILL.md` — indexes on WHERE/JOIN/FK, data types, N+1, keyset pagination
Then write the plan applying this knowledge. Skipping is **not allowed**.
## Workflow
- One phase = one clean session
- Plan checklist BEFORE writing code (see above)
- Full cycle after phase: /lint → /test → /test-quality → /audit → /commit → /progress
- Minimal cycle for small fixes: /lint → /test → /commit
- Do NOT start the next phase without /clear — stale context causes mistakes
