# Phase 22: Manager Management — Topic UI

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add a "Managers" button to the owner topic menu that shows a paginated list of trainee managers with activate/deactivate controls and FSM cleanup on deactivation.

**Architecture:** New sub-router `handlers/managers.py` in the topic feature. Uses `ManagerActionCallback` CallbackData for all interactions. Two messages: list (sent once, edited on pagination/refresh) and card (sent on first click, edited on subsequent clicks, deleted on "back"). FSM data tracks `mgr_card_msg_id` and `mgr_list_msg_id`. On deactivation, clears trainee's FSM + aiogram-dialog state in Redis via `BaseStorage` from DI.

**Tech Stack:** aiogram CallbackData, inline keyboards, FSM data, Supabase update, Redis FSM cleanup

---

## Context

Currently the owner topic has buttons for CSV upload, adding managers, and clearing messages. But there's no way to **view** the list of trainee managers or **activate/deactivate** them without direct DB access. This phase adds a full manager management UI to the owner topic.

## Pre-requisite: Fix RedisStorage key builder

**Bug found:** `main.py:48` creates `RedisStorage.from_url(url)` without `with_destiny=True`. aiogram-dialog uses non-default `destiny` values (`aiogd:stack:main`, `aiogd:context:{intent_id}`) for dialog state storage. Without `with_destiny=True`, `DefaultKeyBuilder.build()` raises `ValueError` on any dialog interaction. This must be fixed first.

---

## Task 1: Fix RedisStorage key builder in main.py

**Files:**
- Modify: `main.py:48`
- Modify: `tests/test_main.py`

**Step 1: Write the failing test**

```python
# tests/test_main.py — add test
def test_create_dp_storage_supports_destiny():
    """RedisStorage must use with_destiny=True for aiogram-dialog."""
    from unittest.mock import patch
    from aiogram.fsm.storage.base import StorageKey

    with patch.dict("os.environ", {
        "BOT_TOKEN": "123:fake",
        "SUPABASE_URL": "https://x.supabase.co",
        "SUPABASE_KEY": "fake",
        "OWNER_GROUP_ID": "1",
        "OWNER_THREAD_ID": "1",
    }):
        from call_bot.config import get_settings
        get_settings.cache_clear()
        dp = create_dp()
        key = StorageKey(bot_id=1, chat_id=1, user_id=1, destiny="aiogd:stack:main")
        # Should NOT raise ValueError
        dp.storage.key_builder.build(key, "data")
        get_settings.cache_clear()
```

**Step 2: Run test — expect FAIL**

**Step 3: Fix `main.py:48`**

```python
# Change:
storage = RedisStorage.from_url(get_settings().redis_url)
# To:
storage = RedisStorage.from_url(
    get_settings().redis_url,
    key_builder=DefaultKeyBuilder(with_destiny=True),
)
```

Add import: `from aiogram.fsm.storage.base import DefaultKeyBuilder`

**Step 4: Run test — expect PASS**

**Step 5: Commit:** `fix: add with_destiny=True to RedisStorage for aiogram-dialog compatibility`

---

## Task 2: Add ManagerWriter protocol + repo methods + get_by_id

**Files:**
- Modify: `call_bot/services/protocols.py`
- Modify: `call_bot/repositories/manager_repo.py`
- Modify: `call_bot/providers/manager.py`
- Test: `tests/repositories/test_manager_repo.py`

**Step 1: Write failing tests** (use existing test fixtures/conftest patterns)

**Step 2: Implement**

Add to `call_bot/services/protocols.py` — new `ManagerWriter` protocol:
```python
@runtime_checkable
class ManagerWriter(Protocol):
    """Write access to managers."""
    async def update_active(self, manager_id: int, *, is_active: bool) -> Manager: ...
```

Add to `ManagerReader` protocol:
```python
async def get_all(self) -> list[Manager]: ...
async def get_by_id(self, manager_id: int) -> Manager | None: ...
```

Add to `call_bot/repositories/manager_repo.py`:
```python
async def get_all(self) -> list[Manager]:
    """All managers, ordered: active first, then by id."""
    response = (
        await self._client.table("managers")
        .select("*")
        .order("is_active", desc=True)
        .order("id")
        .execute()
    )
    return [Manager.model_validate(row) for row in response.data]

async def get_by_id(self, manager_id: int) -> Manager | None:
    """Get manager by DB id."""
    response = (
        await self._client.table("managers")
        .select("*")
        .eq("id", manager_id)
        .execute()
    )
    if not response.data:
        return None
    return Manager.model_validate(response.data[0])

async def update_active(self, manager_id: int, *, is_active: bool) -> Manager:
    """Toggle manager active status. Returns updated Manager."""
    response = (
        await self._client.table("managers")
        .update({"is_active": is_active})
        .eq("id", manager_id)
        .execute()
    )
    return Manager.model_validate(response.data[0])
```

Update `call_bot/providers/manager.py` — expose `ManagerWriter`:
```python
@provide
def manager_repo(self, client: AsyncClient) -> AnyOf[ManagerRepository, ManagerReader, ManagerWriter]:
    return ManagerRepository(client)
```

**Step 3: Run tests — expect PASS**

**Step 4: Commit:** `feat: add ManagerWriter protocol with update_active, get_all, get_by_id`

---

## Task 3: Add name formatting + manager templates

**Files:**
- Modify: `call_bot/features/topic/templates.py`
- Test: `tests/features/topic/test_templates.py`

**Step 1: Write failing tests**

Test `format_name`:
- `real_name="Иванова Анна Петровна"` → `"Иванова А.П."`
- `real_name="Петрова Мария"` → `"Петрова М."`
- `real_name=None`, `name="Камила"` → `"Камила"`
- `real_name=""` → use `name`

Test `manager_list_header`, `manager_list_item`, `manager_card`, `btn_*` templates.

**Step 2: Implement** — add all static methods to `TopicTemplates`:

```python
@staticmethod
def format_name(*, name: str, real_name: str | None) -> str:
    if not real_name:
        return name
    parts = real_name.split()
    if len(parts) == 1:
        return parts[0]
    surname = parts[0]
    initials = ".".join(p[0] for p in parts[1:]) + "."
    return f"{surname} {initials}"

@staticmethod
def manager_list_header(*, page: int, total_pages: int) -> str:
    if total_pages <= 1:
        return "📋 Менеджеры:"
    return f"📋 Менеджеры (стр. {page}/{total_pages}):"

@staticmethod
def manager_list_item(*, index: int, display_name: str, is_active: bool, sip_line: str | None) -> str:
    icon = "✅" if is_active else "❌"
    sip = f" — SIP: {sip_line}" if sip_line else ""
    return f"{index}. {icon} {display_name}{sip}"

@staticmethod
def manager_card(*, display_name: str, telegram_id: int, role: str, sip_line: str | None, is_active: bool) -> str:
    icon = "✅ Активна" if is_active else "❌ Неактивна"
    sip = sip_line or "—"
    return f"👤 {display_name}\nTelegram ID: {telegram_id}\nРоль: {role}\nSIP: {sip}\nСтатус: {icon}"

@staticmethod
def btn_managers() -> str:
    return "👥 Менеджеры"

@staticmethod
def manager_deactivated() -> str:
    return "Менеджер деактивирован"

@staticmethod
def manager_activated() -> str:
    return "Менеджер активирован"

@staticmethod
def btn_deactivate() -> str:
    return "❌ Деактивировать"

@staticmethod
def btn_activate() -> str:
    return "✅ Активировать"

@staticmethod
def btn_back_to_list() -> str:
    return "◀️ К списку"

@staticmethod
def manager_list_empty() -> str:
    return "📋 Менеджеры:\n\nСписок пуст"
```

**Step 3: Run tests — expect PASS**

**Step 4: Commit:** `feat: add manager list/card templates with name formatting`

---

## Task 4: Add ManagerActionCallback + menu item

**Files:**
- Modify: `call_bot/features/topic/callbacks.py`
- Modify: `call_bot/features/topic/menu.py`

**Step 1: Implement**

Add to `callbacks.py`:
```python
class ManagerActionCallback(CallbackData, prefix="mgr"):
    action: str           # "list", "detail", "activate", "deactivate", "back"
    manager_id: int = 0   # DB id (for detail/activate/deactivate)
    page: int = 0         # page number (for list pagination)
```

Add to `menu.py` MENU_ITEMS (insert before "clear"):
```python
MenuItem(action="managers", label_fn=TopicTemplates.btn_managers),
```

**Step 2: Commit:** `feat: add ManagerActionCallback and managers menu item`

---

## Task 5: Add StorageProvider for FSM cleanup via DI

**Files:**
- Create: `call_bot/providers/storage.py`

The deactivation handler needs `BaseStorage` to clear trainee FSM in Redis. Since `BaseStorage` isn't in the DI container, create a provider. This creates a separate `RedisStorage` instance pointing to the same Redis — different connection pool but same data. Acceptable for the low-frequency cleanup operation.

```python
# call_bot/providers/storage.py
"""Storage DI provider — BaseStorage for FSM cleanup operations."""

from aiogram.fsm.storage.base import BaseStorage, DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage
from dishka import Provider, Scope, provide

from call_bot.config import get_settings


class StorageProvider(Provider):
    """APP scope: BaseStorage for direct FSM manipulation."""

    scope = Scope.APP

    @provide
    def storage(self) -> BaseStorage:
        """RedisStorage with destiny support for aiogram-dialog keys."""
        return RedisStorage.from_url(
            get_settings().redis_url,
            key_builder=DefaultKeyBuilder(with_destiny=True),
        )
```

Auto-discovered by `providers/__init__.py` — no edits elsewhere needed.

**Commit:** `feat: add StorageProvider for FSM cleanup via DI`

---

## Task 6: Implement managers sub-router

**Files:**
- Create: `call_bot/features/topic/handlers/managers.py`
- Modify: `call_bot/features/topic/handlers/__init__.py`
- Test: `tests/features/topic/handlers/test_managers.py`

### Design

The sub-router has 6 handlers:

| Handler | Trigger | Action |
|---------|---------|--------|
| `on_managers` | `TopicMenuCallback(action="managers")` | Send list message |
| `on_manager_page` | `ManagerActionCallback(action="list")` | Edit list message (pagination) |
| `on_manager_detail` | `ManagerActionCallback(action="detail")` | Send/edit card message |
| `on_back_to_list` | `ManagerActionCallback(action="back")` | Delete card message |
| `on_manager_deactivate` | `ManagerActionCallback(action="deactivate")` | DB update + clear Redis + delete card + edit list |
| `on_manager_activate` | `ManagerActionCallback(action="activate")` | DB update + delete card + edit list |

**FSM data keys:** `mgr_list_msg_id: int`, `mgr_card_msg_id: int | None`

**Pure functions (testable without Telegram):**
- `build_list_text(managers, page)` → str
- `build_list_keyboard(managers, page)` → InlineKeyboardMarkup
- `build_card_text(manager)` → str
- `build_card_keyboard(manager)` → InlineKeyboardMarkup
- `_clear_trainee_fsm(storage, bot_id, telegram_id)` → None

### Step 1: Write tests for pure functions

Test `build_list_text` with managers, empty list, pagination.
Test `build_list_keyboard` with/without pagination arrows.
Test `build_card_text` shows real_name, role, sip.
Test `build_card_keyboard` shows deactivate for active, activate for inactive.

### Step 2: Implement `handlers/managers.py`

Key implementation details:

**`_clear_trainee_fsm`:**
```python
async def _clear_trainee_fsm(storage: BaseStorage, bot_id: int, telegram_id: int) -> None:
    # 1. Clear normal FSM
    base_key = StorageKey(bot_id=bot_id, chat_id=telegram_id, user_id=telegram_id)
    await storage.set_state(base_key, state=None)
    await storage.set_data(base_key, data={})

    # 2. Clear aiogram-dialog stack + contexts
    stack_key = StorageKey(bot_id=bot_id, chat_id=telegram_id, user_id=telegram_id,
                           destiny="aiogd:stack:main")
    stack_data = await storage.get_data(stack_key)
    intent_ids: list[str] = stack_data.get("intents", [])
    await storage.set_data(stack_key, data={})

    for intent_id in intent_ids:
        ctx_key = StorageKey(bot_id=bot_id, chat_id=telegram_id, user_id=telegram_id,
                             destiny=f"aiogd:context:{intent_id}")
        await storage.set_data(ctx_key, data={})
```

**`on_manager_detail`** — uses `manager_reader.get_by_id(callback_data.manager_id)`.

**`on_manager_deactivate`** — injects `storage: FromDishka[BaseStorage]` via DI:
```python
@router.callback_query(ManagerActionCallback.filter(F.action == "deactivate"))
@inject
async def on_manager_deactivate(
    callback: CallbackQuery,
    callback_data: ManagerActionCallback,
    state: FSMContext,
    manager_reader: FromDishka[ManagerReader],
    manager_writer: FromDishka[ManagerWriter],
    storage: FromDishka[BaseStorage],
) -> None:
    assert callback.bot is not None
    msg = callback.message
    assert isinstance(msg, Message)

    updated = await manager_writer.update_active(callback_data.manager_id, is_active=False)
    await _clear_trainee_fsm(storage, callback.bot.id, updated.telegram_id)

    # Delete card, refresh list
    data = await state.get_data()
    card_msg_id = data.get(_MGR_CARD_MSG)
    if card_msg_id:
        try:
            await callback.bot.delete_message(msg.chat.id, card_msg_id)
        except Exception:
            pass
        await state.update_data({_MGR_CARD_MSG: None})

    managers = await manager_reader.get_all()
    list_msg_id = data.get(_MGR_LIST_MSG)
    if list_msg_id:
        text = build_list_text(managers, page=0)
        kb = build_list_keyboard(managers, page=0)
        await callback.bot.edit_message_text(
            text, chat_id=msg.chat.id, message_id=list_msg_id, reply_markup=kb,
        )

    await callback.answer(TopicTemplates.manager_deactivated(), show_alert=True)
```

### Step 3: Register in `handlers/__init__.py`

```python
from call_bot.features.topic.handlers.managers import create_router as create_managers_router

def register_all(router: Router) -> None:
    router.include_router(create_upload_router())
    router.include_router(create_clear_router())
    router.include_router(create_add_manager_router())
    router.include_router(create_managers_router())  # NEW
    router.errors.register(topic_error_handler)
```

### Step 4: Run tests — expect PASS

### Step 5: Commit: `feat: add manager management sub-router with list/card/activate/deactivate`

---

## Task 7: Update rules + architecture docs

**Files:**
- Modify: `.claude/rules/architecture.md` — add `managers.py` to topic/handlers section
- Modify: `.claude/rules/handlers.md` — add rule 29 for manager management flow
- Modify: `.claude/rules/development-plan.md` — mark Phase 22 complete

**Commit:** `docs: update rules for phase 22 manager management`

---

## Verification

### Manual testing
1. Start bot → owner topic shows menu with "👥 Менеджеры" button
2. Click "👥 Менеджеры" → list message with numbered buttons
3. Click number → card message below list
4. Click different number → card edits to new manager
5. Click "❌ Деактивировать" → card deleted, list refreshed, status icon changed
6. Click "✅ Активировать" → card deleted, list refreshed
7. Click "◀️ К списку" → card deleted
8. Test pagination with >10 managers: arrows appear, page switching edits list
9. After deactivating: verify Redis FSM keys cleared for that trainee
10. Deactivated trainee writes to bot → ManagerAccessMiddleware rejects

### Automated testing
```bash
pytest tests/features/topic/ -v
pytest tests/repositories/test_manager_repo.py -v
pytest tests/test_main.py -v
```

### Post-phase cycle
```
/lint → /test → /test-quality → /audit → /commit → /progress
```
