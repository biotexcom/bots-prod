# Owner Topic — Design Document

> Owner управляет ботом через forum topic в группе. Меню с кнопками, загрузка CSV, очистка топика, контроль доступа.

---

## 1. Цель

Перенести admin flow (загрузка CSV) из личного чата в forum topic группы. Добавить меню с кнопками, очистку топика, контроль доступа по роли owner. Разделить dev/prod на два бота с разными топиками.

---

## 2. Роли

Таблица `public.managers` (public schema — шарится между ботами).

| Роль | Где работает | Что может |
|------|-------------|-----------|
| **owner** | Топик в группе | Загрузить CSV, очистить топик, видеть меню |
| **manager** | Личка с ботом | /start → обзвон контактов |
| **accountant** | (зарезервировано) | Будущие фичи |

```python
class ManagerRole(StrEnum):
    OWNER = "owner"
    MANAGER = "trainee"
    ACCOUNTANT = "accountant"
```

---

## 3. Конфиг

Новые поля в `Settings`:

```python
owner_group_id: int       # ID группы с топиком
owner_thread_id: int      # ID топика (разный для dev/prod)
```

---

## 4. Два бота (dev/prod)

Механизм уже есть: `IS_TEST_MODE = os.getenv("ENV") == "test"` → `.env.test` / `.env`.

```env
# .env (prod)
BOT_TOKEN=<prod bot token>
OWNER_GROUP_ID=-1001234567890
OWNER_THREAD_ID=5
DEBUG=false

# .env.test (dev)
BOT_TOKEN=<dev bot token>
OWNER_GROUP_ID=-1001234567890
OWNER_THREAD_ID=42
DEBUG=true
```

Одна группа, два топика, два бота. Prod и dev не пересекаются.

---

## 5. Файловая структура

```
call_bot/
  topic/                            # Всё что связано с группой/топиком
    __init__.py
    callbacks.py                    # TopicMenuCallback(CallbackData, prefix="topic_menu")
    menu.py                         # MenuItem, MENU_ITEMS, build_menu_keyboard()
    ensure_menu.py                  # ensure_menu() — создать/обновить меню при старте
    handlers.py                     # on_upload, on_clear, on_csv_received
    access_middleware.py            # TopicAccessMiddleware — доступ только owner
    message_tracker.py              # MessageTracker(BaseRequestMiddleware) — session middleware
    auto_delete.py                  # schedule_delete() — удалить сообщения через N сек

  models/
    manager.py                      # Manager(BaseModel) — id, telegram_id, name, role, is_active
    enums.py                        # ManagerRole(StrEnum): owner, manager, accountant

  repositories/
    manager_repo.py                 # get_by_telegram_id(), get_active_by_role()

  config.py                         # + owner_group_id, owner_thread_id
```

---

## 6. Меню — масштабируемая система кнопок

**CallbackData factory:**

```python
# topic/callbacks.py
class TopicMenuCallback(CallbackData, prefix="topic_menu"):
    action: str
```

**Реестр кнопок:**

```python
# topic/menu.py
@dataclass(frozen=True, slots=True)
class MenuItem:
    label: str
    action: str

MENU_ITEMS: list[MenuItem] = [
    MenuItem("📤 Загрузить CSV", "upload"),
    MenuItem("🗑 Очистить", "clear"),
]

def build_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for item in MENU_ITEMS:
        builder.button(
            text=item.label,
            callback_data=TopicMenuCallback(action=item.action),
        )
    builder.adjust(2)  # две кнопки в ряд
    return builder.as_markup()
```

**Добавить новую кнопку = 1 строка в MENU_ITEMS + 1 case в handlers.py.**

**ensure_menu() — при старте бота:**

```python
# topic/ensure_menu.py
async def ensure_menu(bot, chat_id, thread_id, tracker):
    existing_id = tracker.get_menu_message_id()
    if existing_id:
        try:
            await bot.edit_message_text(
                chat_id=chat_id, message_id=existing_id,
                text=menu_text, reply_markup=keyboard,
            )
            return
        except TelegramBadRequest:
            pass  # сообщение удалено — отправим новое
    msg = await bot.send_message(
        chat_id=chat_id, message_thread_id=thread_id,
        text=menu_text, reply_markup=keyboard,
    )
    tracker.set_menu_message_id(msg.message_id)
```

---

## 7. Flow загрузки CSV в топике

```
Owner жмёт "📤 Загрузить CSV"
  │
  ├─ Бот отправляет: "📎 Отправьте CSV файл"
  │   (message_id сохраняется в FSM data)
  │
  ├─ Owner отправляет contacts.csv
  │   ├─ Удаляем сообщение с файлом
  │   └─ Редактируем сохранённое сообщение: "⏳ Обрабатываю..."
  │
  └─ Готово → редактируем то же сообщение:
       ✅ "Импорт: 45 из 50 (5 дубликатов)"
       или
       ❌ "Ошибка: нет колонки phone"
```

Одно сообщение живёт весь flow, редактируется на каждом шаге. Меню не трогается. Если owner передумал — жмёт "🗑 Очистить" → FSM сброшен, сообщение удалено.

FSM стратегия: `USER_IN_TOPIC` — state привязан к (chat_id, user_id, thread_id).

---

## 8. Clear — очистка топика

```python
async def on_clear(callback, state, message_tracker):
    await state.clear()                              # сброс FSM
    ids = message_tracker.get_tracked_ids(chat_id)   # все tracked сообщения
    await bot.delete_messages(chat_id, ids[:100])     # bulk delete (до 100 за раз)
    message_tracker.clear(chat_id)                    # очистка трекера
    await callback.answer("✅ Очищено", show_alert=True)
```

Меню (ensure_menu message) **не tracked** — clear его не удаляет.

---

## 9. Контроль доступа — TopicAccessMiddleware

Один middleware, регистрируется на router для callback_query и message.

```python
class TopicAccessMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        thread_id = data.get("event_thread_id")
        if thread_id != self._topic_thread_id:
            return await handler(event, data)  # не наш топик

        from_user = data.get("event_from_user")
        manager = await manager_repo.get_by_telegram_id(from_user.id)

        if manager and manager.role == ManagerRole.OWNER:
            return await handler(event, data)  # ✅ owner

        # ❌ не owner
        if isinstance(event, CallbackQuery):
            await event.answer("🚫 У вас нет доступа", show_alert=True)
            return None

        if isinstance(event, Message):
            reply = await event.answer("🚫 У вас нет доступа")
            schedule_delete(bot, chat_id, [event.message_id, reply.message_id], 3.0)
            return None
```

---

## 10. Auto-delete — безопасное удаление через N секунд

```python
_pending: set[asyncio.Task[None]] = set()

async def _delete_after(bot, chat_id, message_ids, delay):
    await asyncio.sleep(delay)
    try:
        await bot.delete_messages(chat_id=chat_id, message_ids=message_ids)
    except TelegramBadRequest:
        pass

def schedule_delete(bot, chat_id, message_ids, delay=3.0):
    task = asyncio.create_task(_delete_after(bot, chat_id, message_ids, delay))
    _pending.add(task)
    task.add_done_callback(_pending.discard)
```

`_pending` set держит ссылку на task — GC не убьёт до завершения.

---

## 11. Регистрация менеджеров

**TODO:** определить механизм регистрации:
- **Вариант A:** Owner добавляет telegram_id вручную (через Supabase UI или команду бота)
- **Вариант B:** Deep link — owner генерирует код, менеджер переходит по `t.me/bot?start=CODE`

Решение отложено. Пока owner добавляет менеджеров вручную в таблицу.

---

## 12. Миграция БД — таблица managers

```sql
-- 003_managers.sql
CREATE TABLE IF NOT EXISTS public.managers (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    telegram_id bigint NOT NULL UNIQUE,
    name text NOT NULL,
    role text NOT NULL DEFAULT 'trainee',
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_managers_telegram_id ON public.managers (telegram_id);
CREATE INDEX idx_managers_role_active ON public.managers (role) WHERE is_active = true;
```
