# System — access + content filter + throttle (middleware on the call-list surface)

Technical twin of `ai/surfaces/qa-assistant/call/skills/call-access/SKILL.md`. Source of truth: `call_bot/` + `libs/middleware/`.

## Middleware stack on the trainee router

Set up in `call_bot/features/trainee/__init__.py::setup`:
1. `ManagerAccessMiddleware` — `router.message.outer_middleware` + `router.callback_query.outer_middleware` (access gate; sub-routers inherit).
2. `PrivateChatFilter` — `router.message.filter` + `router.callback_query.filter` (rejects group chats).
3. `ContentFilterMiddleware` — GLOBAL (one instance built in `main.py::create_dp`, on `dp.message.outer_middleware`); the trainee feature only registers its state rules in `register_all`.
4. Dispatcher-level on `dp.callback_query.middleware()`: `CallbackAnswerMiddleware(pre=True)` (instant ack) BEFORE `ThrottleMiddleware`.

## ManagerAccessMiddleware (`libs/middleware/feature/manager_access.py`)

One-time denial reply then silence (TTLCache `_denied`, 24h); positive cache `_allowed` (60s). Denied callback → `event.answer(text, show_alert=False)`; denied message → `event.answer(text)`. Texts: `no_access` = `У вас нет доступа` / `Sizda ruxsat yo'q`; `deactivated` = `Ваш доступ отключён` / `Sizning ruxsatingiz bekor qilingan` (`libs/templates/manager_access.py`). The deactivation handler calls `deny_user()` to add the id to `_denied` directly. Reasons: unknown user / deactivated / wrong role.

## ContentFilterMiddleware (`libs/middleware/dialog/`)

call-list registers exactly ONE rule (`handlers/__init__.py::register_all`): `AddContactSG.waiting_phone` → `ContentRule(allowed={"text"}, error_msg=ContentFilterTemplates.send_text)`. Logic:
- text/caption starting with `/` → bypass (commands reach handlers).
- `state is None` (the button-only call-list surface) → block with the default `use_menu_buttons` = `👆 Используйте кнопки меню` / `👆 Menyu tugmalaridan foydalaning`.
- `state` set + rule found → check `content_type in rule.allowed`; wrong type → `send_text` = `✍️ Отправь текстом, пожалуйста` / `✍️ Iltimos, matn yuboring`.
- A blocked message + the bot reply are removed after 3s (`schedule_delete`); the persistent prompt stays. Templates in `libs/templates/content_filter.py`.

## ThrottleMiddleware (`libs/middleware/dispatcher/throttle.py`)

Callback debounce: in-memory `TTLCache(maxsize=10_000, ttl=1.0)` keyed by `(user_id, callback_data)`. Rapid repeat → `logger.debug("throttle_blocked")` and `return None` (silently dropped). `CallbackAnswerMiddleware(pre=True)` answers all callbacks instantly so the spinner clears.

## Contact-not-found popup

`ContactCardTemplates.contact_not_found()` = `Контакт удалён или не найден` / `Kontakt o'chirilgan yoki topilmadi`, shown when a tapped batch button points to a contact no longer in `contacts` (e.g. trashed but still in the Redis batch list until the next batch). See `system/batch-list.md`.

## Files

`call_bot/features/trainee/__init__.py`, `call_bot/features/trainee/handlers/__init__.py`, `libs/middleware/feature/manager_access.py`, `libs/middleware/dialog/` (content filter), `libs/middleware/dispatcher/throttle.py`, `libs/templates/manager_access.py`, `libs/templates/content_filter.py`, `libs/telegram/filters.py` (`PrivateChatFilter`). Cross-link `system/add-contact.md`, `system/batch-list.md`. Full middleware rules: `.claude/rules/middleware.md`.
