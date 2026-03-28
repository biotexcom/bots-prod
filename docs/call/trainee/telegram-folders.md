# Автоматическое перемещение в папку Telegram

## Зачем
После успешной отправки сообщения контакту — автоматически добавить чат с ним в папку "Biotexcom" в Telegram менеджера. Менеджер открывает папку и видит всех, кому девушка написала. Не нужно вручную организовывать чаты.

## Как работает

```
Сообщение отправлено (tg_sent = true)
    ↓
TelethonClient: получить список папок менеджера
    ↓
Папка "Biotexcom" существует?
    ├── Да → добавить чат в папку
    └── Нет → создать папку → добавить чат в папку
    ↓
Готово (менеджер видит чат в папке)
```

## Флоу А: Папка уже существует

```
1. Отправка сообщения успешна (→ telegram-message.md Флоу А)
2. TelethonClient.add_to_folder(user, "Biotexcom")
   → Telethon: messages.getDialogFilters() — получить все папки
   → Найти папку с title = "Biotexcom"
   → Добавить user в include_peers
   → Telethon: messages.updateDialogFilter(filter) — сохранить
3. Лог: folder_contact_added, user_id=..., folder="Biotexcom"
```

## Флоу Б: Папки нет — создаём

```
1. Отправка сообщения успешна
2. TelethonClient.add_to_folder(user, "Biotexcom")
   → Telethon: messages.getDialogFilters() — получить все папки
   → Папка "Biotexcom" не найдена
   → Telethon: messages.updateDialogFilter(
       id=<next_free_id>,
       filter=DialogFilter(
           title="Biotexcom",
           include_peers=[user],
       )
     )
3. Лог: folder_created, folder="Biotexcom"
4. Лог: folder_contact_added, user_id=..., folder="Biotexcom"
```

Папка создаётся **один раз** при первом добавлении. Дальше все контакты добавляются в существующую.

## Флоу В: Контакт уже в папке

```
1. Отправка сообщения успешна
2. TelethonClient.add_to_folder(user, "Biotexcom")
   → Папка найдена
   → user уже в include_peers → ничего не делаем
3. Лог: folder_contact_already_exists, user_id=...
```

Идемпотентно — повторное добавление не ломает ничего.

## Флоу Г: Ошибка добавления в папку

```
1. Отправка сообщения успешна (сообщение УЖЕ отправлено)
2. TelethonClient.add_to_folder(user, "Biotexcom") → ошибка
3. logger.warning("folder_add_failed", ...) — НЕ error, потому что основная задача (сообщение) выполнена
4. Карточка: "✅ Отправлено в Telegram" — статус НЕ меняется
```

Ошибка добавления в папку **не влияет** на статус отправки. Сообщение отправлено — это главное. Папка — бонус. Трейни не видит ошибку.

## Лимиты Telegram

| Ограничение | Значение |
|-------------|----------|
| Максимум папок | 10 (без Premium), 20 (с Premium) |
| Максимум чатов в папке | 100 (без Premium), 200 (с Premium) |
| Максимум pinned в папке | 100 |

При 20 контактах в день → 100 за неделю. С Premium (200 лимит) хватит на ~1.5 недели. Если папка заполнилась — `logger.warning("folder_full")`, контакт не добавляется, трейни ничего не видит.

## Когда папка переполнена

Менеджер должен периодически **архивировать** обработанных — удалять из папки вручную (или мы добавим автоочистку позже, сейчас YAGNI).

## Название папки

- По умолчанию: `"Biotexcom"` — из конфига `Settings.call.telegram_folder_name`
- Менеджер может переименовать папку в Telegram вручную → **бот её не найдёт**, создаст новую
- Поиск строго по `title == folder_name`, регистрозависимый

## Данные

### Settings — новое поле
```python
class CallBotConfig(BaseModel):
    # ... существующие + Telethon ...
    telegram_folder_name: str = "Biotexcom"
```

### RedisCallState — без изменений
Добавление в папку не сохраняется в Redis. Это side-effect, не состояние. Если бот перезапустился — контакт уже в папке (Telegram хранит папки на своей стороне).

## Код

### TelethonClient — новый метод
```python
class TelethonClient:
    async def add_to_folder(self, user: InputPeerUser, folder_name: str) -> None:
        """Add user chat to a folder. Create folder if not exists."""
        ...
```

### Интеграция с telegram-message.md
В `TelegramSenderService.send()` после успешной отправки:
```python
async def send(self, phone: str, pseudonym: str) -> None:
    text = TelegramMessageTemplates.outgoing_message(...)
    user = await self._client.send_message(phone, text)
    # Best-effort: добавить в папку, не ломать основной флоу
    try:
        await self._client.add_to_folder(user, self._folder_name)
    except Exception:
        logger.warning("folder_add_failed", phone=phone)
```

Ошибка добавления в папку **catch + warning**, никогда не пробрасывается наверх. Основной флоу (отправка сообщения) не должен ломаться из-за папки.

## Порядок вызовов

```
on_send_telegram (handler)
    → TelegramSenderService.send(phone, pseudonym)
        → TelethonClient.send_message(phone, text)     # шаг 1: отправить
        → TelethonClient.add_to_folder(user, folder)   # шаг 2: папка (best-effort)
    → RedisCallState.set_tg_result(sent=True)
    → render_card(...)
```

## Что видит менеджер в Telegram

До:
```
Все чаты
├── Чат 1
├── Чат 2
├── ...
```

После первой отправки:
```
Все чаты | Biotexcom
                ├── Иванова Мария (+998901234567)
```

После нескольких:
```
Все чаты | Biotexcom
                ├── Иванова Мария
                ├── Петрова Анна
                ├── Сидорова Елена
                └── ...
```

Папка появляется в боковой панели Telegram как обычная папка чатов.
