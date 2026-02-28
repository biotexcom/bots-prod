# Phase 14 — Manager Feature Design
## Problem
`manager_start/` and `manager_dialog/` are separate features without access control. No middleware checks if the user is a registered manager. No content filtering in private chat. Architecture plan has `manager_access/` + `cleanup/` as separate features — this is wrong, should be one self-contained module like `topic/`.
## Decision
Merge `manager_start/` + `manager_dialog/` into `features/manager/`. Add two middleware. Drop `cleanup/` — ContentFilterMiddleware replaces it.
## Two Middleware
### ManagerAccessMiddleware (на родительском роутере `manager`)
- On parent router: `router.message.outer_middleware` + `router.callback_query.outer_middleware`
- Checks `managers` table via `ManagerReader` protocol
- `manager is None` -> reply "No access" once (TTLCache 24h, maxsize=10_000), then silent
- `not manager.is_active` -> reply "Deactivated" once (same TTLCache), then silent
- Messages are NOT deleted (private chat, no one else sees them)
- Active manager -> `data["manager"] = manager`, pass to handler
### ContentFilterMiddleware (на dialog sub-router)
- On dialog sub-router ONLY: `dialog_router.message.outer_middleware` (NOT callback_query)
- /start ловится РАНЬШЕ — handlers/start.py в start_router. До dialog не доходит
- Любое сообщение дошедшее до dialog = мусор → reply + `schedule_delete()` both after 3s → block
- Проверка content_type НЕ нужна — блокируется всё
- callback_query (кнопки диалога) проходят свободно — middleware не на callback_query
## Sub-router Order (CRITICAL)
```python
# setup() в __init__.py
register_all(router)   # 1. start_router — ловит /start
router.include_router(dialog)  # 2. dialog — ContentFilterMW блокирует остальное
```
Порядок критичен! Если dialog до start_router — /start попадёт в ContentFilterMW и будет удалён.
## Flow
```
/start     → AccessMW ✅ → start_router ловит → ГОТОВО
Текст      → AccessMW ✅ → start_router не ловит → dialog → ContentFilterMW → удалить
Фото       → AccessMW ✅ → start_router не ловит → dialog → ContentFilterMW → удалить
Кнопка     → AccessMW ✅ → dialog обрабатывает (ContentFilterMW не на callback_query)
Не менеджер → AccessMW ❌ → "нет доступа" (1 раз) → блок
```
## File Structure
```
features/manager/
  __init__.py               # setup() -> Router + AccessMW(parent) + Dialog(+ContentFilterMW)
  states.py                 # ManagerSG (moved from states/manager.py)
  templates.py              # All texts: access + content filter + dialog + start
  middleware/
    access.py               # ManagerAccessMiddleware + TTLCache
    content_filter.py       # ContentFilterMiddleware (вешается на dialog, не на parent)
  handlers/
    __init__.py             # register_all(router) — start_router ПЕРВЫЙ
    start.py                # /start -> dialog_manager.start()
  dialog/
    __init__.py             # create_dialog() -> Dialog (3 windows)
    windows/
      batch_list.py         # unchanged
      contact_card.py       # unchanged
      call_result.py        # unchanged
```
## Shared Utility
Extract `schedule_delete()` + `_delete_after()` + `_pending` from `topic/middleware/topic_access.py` into `call_bot/common/schedule_delete.py`. Both `topic/` and `manager/` import from there.
## Templates
`manager/templates.py` combines:
- `ManagerTemplates.no_access()` -> `_t(ru="У вас нет доступа", uz="Сизда рухсат йўқ")`
- `ManagerTemplates.deactivated()` -> `_t(ru="Ваш доступ отключён", uz="Сизнинг рухсатингиз бекор қилинган")`
- `ManagerTemplates.text_only()` -> `_t(ru="В этом боте нельзя писать", uz="Бу ботда ёзиш мумкин эмас")`
- All existing texts from `ManagerDialogTemplates` and `ManagerStartTemplates`
## What Gets Deleted
- `features/manager_start/` — entirely
- `features/manager_dialog/` — entirely
- `states/manager.py` — moved into feature
## Dependencies
- `cachetools` — new dependency for TTLCache
## Scalability
Same pattern as `topic/`: one role = one feature. Adding `accountant/` later = copy the pattern with its own middleware, handlers, templates. Zero coordination between features.
