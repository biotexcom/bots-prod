# Call Bot — Архитектурный план

> CRM-бот для обзвона кандидаток в суррогатные матери.
> Документ описывает ЧТО строим, ИЗ ЧЕГО, и В КАКОМ ПОРЯДКЕ.
> Код пишется при разработке — здесь только архитектура и решения.

---

## 1. Что делает MVP

Менеджер открывает бота → видит список из 10 контактов → нажимает на контакт → видит карточку с данными → нажимает "📞 Позвонить" (tel: ссылка, набирает через UnitTalk) → после звонка нажимает "Дозвонилась" или "Не дозвонилась" → возвращается к списку.

Админ загружает контакты через CSV файл.

Owner загружает контакты через CSV в forum topic группы. Менеджеры работают в личке с ботом.

Больше ничего. Все остальные фичи — потом, отдельными итерациями.

---

## 2. Стек

| Технология | Зачем |
|-----------|-------|
| **aiogram 3.24+** | Бот-фреймворк. Router isolation, Filters, Flags, middleware |
| **aiogram-dialog** | UI менеджера. Одно сообщение перерисовывается между окнами, встроенная навигация, виджеты (Select, Button, Url). Не надо вручную edit/delete сообщения |
| **Dishka** | Dependency Injection. APP scope (один раз) для Supabase клиента, REQUEST scope (каждый апдейт) для сервисов. auto_inject — не нужен @inject на хэндлерах |
| **Supabase** | PostgreSQL БД + Python async client. Миграции — чистые SQL файлы |
| **Pydantic v2** | Модели данных, Settings. Валидация, типизация |
| **structlog** | Логирование с контекстом. Middleware привязывает user_id → все логи автоматически содержат его |
| **stamina** | Retry для внешних вызовов (Telegram API, Supabase). Jitter, логирование, отключение в тестах одной строкой |
| **Ruff** | Линтер + форматтер. Заменяет flake8 + isort + black |
| **phonenumbers** | Валидация и нормализация телефонов. Парсинг в E.164, дефолтный регион UZ |
| **mypy strict** | Строгая типизация. Python 3.12+ typing |

---

## 3. Два бота (dev/prod)

Одна группа, два топика, два бота. Prod и dev не пересекаются.

Механизм: `IS_TEST_MODE = os.getenv("ENV") == "test"` → `.env.test` / `.env`.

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

---

## 4. Роли

Таблица `public.managers` (public schema — шарится между ботами).

| Роль | Где работает | Что может |
|------|-------------|-----------|
| **owner** | Топик в группе | Загрузить CSV, очистить топик, добавить менеджера |
| **manager** | Личка с ботом | /start → обзвон контактов |
| **trainee** | Личка с ботом | То же что manager (стажёр) |
| **accountant** | (зарезервировано) | Будущие фичи |

```python
class ManagerRole(StrEnum):
    OWNER = "owner"
    MANAGER = "manager"
    TRAINEE = "trainee"
    ACCOUNTANT = "accountant"
```

Регистрация менеджеров: owner добавляет telegram_id в таблицу через Supabase UI, затем через кнопку "➕ Добавить менеджера" в топике генерирует ссылку.

---

## 5. База данных

### 5.1 Таблица contacts

| Поле | Тип | Обязательное | Назначение |
|------|-----|:---:|-----------|
| id | serial | ✅ | Первичный ключ |
| phone | varchar(20) | ✅ | Номер телефона |
| name | varchar(100) | — | Имя |
| city | varchar(100) | — | Город |
| age | integer | — | Возраст |
| height | integer | — | Рост (см) |
| weight | integer | — | Вес (кг) |
| children_count | integer | — | Количество детей |
| cesarean_count | text | — | Кесарево: 0, 1, 2, больше |
| blood_type | varchar(10) | — | Группа крови (I+, II- и т.д.) |
| source | varchar(20) | — | Откуда пришла (manual / facebook / whatsapp / recommendation) |
| created_at | timestamptz | авто | Дата создания (DEFAULT NOW()) |
| updated_at | timestamptz | авто | Дата обновления (триггер) |

12 полей. Обязательные при создании — только id (автоинкремент) и phone. Всё остальное nullable, заполняется когда данные есть.

### 5.2 Таблица managers

```sql
CREATE TABLE IF NOT EXISTS public.managers (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    telegram_id bigint NOT NULL UNIQUE,
    name text NOT NULL,
    real_name text,
    role text NOT NULL DEFAULT 'manager',
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_managers_telegram_id ON public.managers (telegram_id);
CREATE INDEX idx_managers_role_active ON public.managers (role) WHERE is_active = true;
```

### 5.3 Миграции — правила

Миграции — чистые SQL файлы с порядковым номером в папке `db/migrations/`.

- `001_initial.sql` — создание таблицы contacts + триггер updated_at
- Каждое следующее изменение — новый файл (`002_add_status.sql`, `003_add_call_results_table.sql` и т.д.)
- **Никогда** не редактировать старые миграции после применения
- Применять через Supabase Dashboard (SQL Editor) или Supabase CLI

### 5.4 Что добавится потом (отдельные миграции)

- `assigned_to`, `batch_number`, `assigned_at` — когда добавим назначение менеджерам
- `archive_reason` — когда добавим автоархивацию
- Таблица `call_results` — когда добавим историю звонков

---

## 6. Flow менеджера (личка, aiogram-dialog)

### 6.1 Bot description (до первого /start)

При старте бота — `set_my_description()` и `set_my_short_description()` на узбекском (prod) / русском (dev). Описание видно как заставка при первом открытии бота.

Bot command: `/start — Ишни қайтадан бошлаш ва контактлар рўйхатини олиш`

### 6.2 /start — инструкция

Каждый `/start` → подробная инструкция как работать + кнопка [Тушундим ✅] (Понятно).

### 6.3 Получить список

После [Тушундим] → кнопка [Рўйхат олиш] (Получить список) → 10 кнопок:

```
"Контактлар (10):"
[1] [2] [3] [4] [5]
[6] [7] [8] [9] [10]
[Янги рўйхат]
```

[Янги рўйхат] (Новый список) → предыдущие 10 заменяются на новые 10.

### 6.4 Анкета контакта

Нажал [3] → карточка контакта (только заполненные поля):

```
👤 Анна Иванова
📞 +998901234567
🏙 Ташкент
📅 28 | 📏 165 | ⚖️ 55
👶 2 | 🔪 1 | 🩸 II+
```

Кнопки:
- [📞 Позвонить] → tel: ссылка
- [✍️ Результат] → Дозвонилась / Не дозвонилась
- [◀️ Назад] → к списку [1]...[10]

Одно сообщение перерисовывается (aiogram-dialog). Если старое нельзя редактировать (>48ч) — удаляет и отправляет новое.

### 6.5 ManagerAccessMiddleware

Middleware на private chat router. Проверяет при каждом действии:
- telegram_id не в managers → "Сизда рухсат йўқ" (Нет доступа)
- is_active=false → "Сизнинг рухсатингиз бекор қилинган" (Деактивирован)
- is_active=true → пропустить, передать manager в data

Деактивация — owner меняет is_active в Supabase UI.

### 6.6 Catch-all handler (последний роутер)

Любое сообщение в личке (текст, фото, видео, стикер, голосовое) кроме `/start` → "Бу ботда ёзиш мумкин эмас" (Нельзя писать) → оба сообщения удаляются через 3 сек.

---

## 7. Flow owner-а (forum topic в группе)

Owner работает в forum topic группы. Не aiogram-dialog (не работает в группах), а plain inline keyboard + CallbackData factory.

### 7.1 Меню

При старте бота `ensure_menu()` отправляет (или обновляет) сообщение с inline-кнопками в топик:
- 📤 Загрузить CSV
- 🗑 Очистить
- ➕ Добавить менеджера

Добавить новую кнопку = 1 строка в `MENU_ITEMS` + 1 case в `handlers.py`.

### 7.2a Добавить менеджера

```
Owner жмёт "➕ Добавить менеджера"
  │
  ├─ Бот: "Введите Telegram ID менеджера"
  │
  ├─ Owner вводит: 7172139170
  │   ├─ Не число → "Неверный формат, введите число"
  │   ├─ Нет в таблице managers → "Менеджер с таким ID не найден в базе"
  │   └─ Найден → "✅ Ссылка: t.me/callbot"
  │
  └─ Owner пересылает ссылку менеджеру
```

Owner заранее добавляет менеджера в таблицу managers через Supabase UI (telegram_id, name, role). Бот только проверяет наличие и генерирует ссылку.

### 7.2 Загрузка CSV

```
Owner жмёт "📤 Загрузить CSV"
  │
  ├─ Бот: "📎 Отправьте CSV файл" (message_id в FSM data)
  │
  ├─ Owner отправляет contacts.csv
  │   ├─ Удаляем сообщение с файлом
  │   └─ Редактируем сохранённое: "⏳ Обрабатываю..."
  │
  └─ Готово → редактируем то же сообщение:
       ✅ "Импорт: 45 новых, 5 уже в базе"
       или
       ❌ "Строка 3: невалидный номер '+123'"
```

Одно сообщение живёт весь flow, редактируется на каждом шаге. Меню не трогается.

FSM стратегия: `USER_IN_TOPIC` — state привязан к (chat_id, user_id, thread_id).

### 7.3 Clear — очистка топика

Удаляет все tracked сообщения + сбрасывает FSM. Меню (ensure_menu) **не tracked** — clear его не удаляет.

### 7.4 Контроль доступа — TopicAccessMiddleware

- Проверяет `thread_id` — если не наш топик, пропускает дальше
- Проверяет роль в БД — только `ManagerRole.OWNER` проходит
- CallbackQuery от не-owner → popup "🚫 У вас нет доступа"
- Message от не-owner → бот отвечает "🚫 У вас нет доступа", оба сообщения удаляются через 3 сек

### 7.5 Auto-delete

`schedule_delete()` — безопасное удаление через N секунд. `_pending: set[asyncio.Task]` держит ссылку на task, GC не убьёт до завершения.

---

## 8. CSV — формат и валидация

### 8.1 Формат файла

Обязательная колонка — `phone`. Остальные опциональные. Порядок колонок неважен.

| Колонка | Тип | Валидация |
|---------|-----|-----------|
| phone | text | `phonenumbers` (E.164, дефолтный регион UZ) |
| name | text | max 100 символов |
| city | text | enum узбекских областей (см. ниже) |
| age | int | 0–100 |
| height | int | 0–250 |
| weight | int | 0–300 |
| children_count | int | 0–20 |
| cesarean_count | text | `0`, `1`, `2`, `больше` |
| blood_type | text | `I+`, `I-`, `II+`, `II-`, `III+`, `III-`, `IV+`, `IV-`, `не знаю` |
| source | text | max 20 символов |

### 8.2 Области (city)

Ташкент, Андижанская, Бухарская, Джизакская, Кашкадарьинская, Навоийская, Наманганская, Самаркандская, Сурхандарьинская, Сырдарьинская, Ташкентская, Ферганская, Хорезмская, Каракалпакстан.

### 8.3 Порядок проверок (fail fast — первая ошибка останавливает)

**Уровень файла:**
1. Не документ / не `.csv` расширение → ошибка
2. Кодировка: UTF-8 → Windows-1251 → ошибка
3. Пустой файл → ошибка
4. Битый CSV / не парсится → ошибка
5. Автодетекция разделителя (`,` / `;`) через `csv.Sniffer`

**Уровень заголовков:**
6. Нормализация: `strip().lower()` всех названий колонок
7. Дублирующиеся названия колонок → ошибка
8. Нет колонки `phone` → ошибка
9. Неизвестная колонка → ошибка
10. Нет строк данных (только заголовки) → ошибка

**Уровень строки (fail fast):**
11. Неверное количество колонок в строке → ошибка
12. phone пустой → ошибка
13. phone невалидный (`phonenumbers`) → ошибка
14. phone дубль внутри файла → ошибка
15. int поле не число / дробное → ошибка
16. height/weight/age/children_count вне диапазона → ошибка
17. blood_type не из enum → ошибка
18. city не из списка областей → ошибка
19. cesarean_count не `0`/`1`/`2`/`больше` → ошибка
20. name > 100 символов → ошибка
21. source > 20 символов → ошибка

**Все строки валидны:**
22. Bulk insert, пропуская дубли из БД (phone уже в базе)
23. Результат: "✅ Импорт: 45 новых, 5 уже в базе"

### 8.4 Формат ошибки

```
❌ Строка 5: height "999" — допустимо 0–250

Формат CSV:
- Обязательно: phone
- Опционально: name, city, age, height, weight, children_count, cesarean_count, blood_type, source
```

Одна ошибка — стоп. Исправил → загрузил снова.

### 8.5 CSV injection защита

Strip `=`, `+`, `-`, `@`, `\t`, `\r` в начале значений.

---

## 9. Файловая структура

```
call-bot/
├── main.py                           # Точка входа: Bot, Dispatcher, Dishka container, middleware, polling
├── config.py                         # Pydantic Settings: bot_token, supabase_url, supabase_key, owner_group_id, owner_thread_id, bot_lang, debug
├── errors.py                         # Иерархия ошибок: CallBotError → ContactNotFoundError, BatchExhaustedError, ImportValidationError
│
├── db/
│   └── migrations/
│       ├── 001_initial.sql           # Таблица contacts + триггер updated_at
│       ├── 002_add_status.sql        # Поле status в contacts
│       ├── 003_managers.sql          # Таблица public.managers (с real_name)
│       └── 004_cesarean_count.sql   # has_cesarean (bool) → cesarean_count (text)
│
├── models/                           # Pydantic модели (бизнес-объекты, не ORM)
│   ├── contact.py                    # Contact модель (cesarean_count вместо has_cesarean)
│   ├── manager.py                    # Manager(BaseModel) — id, telegram_id, name, real_name, role, is_active
│   └── enums.py                      # ManagerRole(StrEnum): owner, manager, trainee, accountant
│
├── repositories/                     # Data access — ТОЛЬКО запросы к Supabase
│   ├── contact_repo.py              # get_by_id, get_batch, bulk_insert, get_by_phone, mark_called
│   └── manager_repo.py             # get_by_telegram_id(), get_active_by_role()
│
├── services/                         # ВСЯ бизнес-логика, сервис не знает про Telegram
│   ├── protocols.py                  # Protocol интерфейсы репозиториев (ContactReader, ContactWriter, ManagerReader)
│   ├── batch_service.py              # Выдача пачки из 10 контактов менеджеру
│   ├── call_result_service.py        # Запись результата звонка
│   └── import_service.py             # Парсинг CSV, валидация, дедупликация, вставка в БД
│
├── templates/                        # Все тексты бота — frozen dataclass
│   └── messages.py                   # TopicTemplates (рус), ManagerTemplates (_t), BotDescriptionTemplates (_t)
│
├── topic/                            # Owner topic — группа с forum topic
│   ├── __init__.py
│   ├── callbacks.py                  # TopicMenuCallback(CallbackData, prefix="topic_menu")
│   ├── menu.py                       # MenuItem, MENU_ITEMS, build_menu_keyboard()
│   ├── ensure_menu.py                # ensure_menu() — создать/обновить меню при старте
│   ├── handlers.py                   # on_upload, on_clear, on_csv_received
│   ├── access_middleware.py          # TopicAccessMiddleware — доступ только owner
│   ├── message_tracker.py           # MessageTracker(BaseRequestMiddleware) — session middleware
│   └── auto_delete.py               # schedule_delete() — удалить сообщения через N сек
│
├── dialogs/                          # aiogram-dialog — окна менеджера (личка)
│   └── manager/
│       ├── __init__.py               # Dialog(batch_list, contact_card, call_result)
│       └── windows/
│           ├── batch_list.py         # Список 10 контактов (getter + Select виджет)
│           ├── contact_card.py       # Карточка + 📞 Позвонить (getter + Url + Button)
│           └── call_result.py        # Дозвонилась / Не дозвонилась (Button → сохранить → назад)
│
├── handlers/                         # Тонкие хэндлеры — routing + delegation
│   ├── __init__.py                   # get_all_routers() — auto-discovery через pkgutil
│   ├── manager/
│   │   ├── __init__.py               # Router("manager") + router-level error handler
│   │   └── start.py                  # /start → инструкция → список контактов
│   └── cleanup/
│       └── __init__.py               # Catch-all: стороннее сообщение → удаление через 3 сек
│
├── states/                           # FSM States
│   ├── manager.py                    # ManagerSG: batch_list, contact_card, call_result
│   └── topic.py                      # TopicSG: waiting_csv
│
│
├── middlewares/
│   ├── error_handler.py              # TelegramErrorMiddleware — глобальный
│   ├── logging_context.py            # structlog: user_id, username в контексте логов
│   ├── chat_action.py               # @flags.chat_action → "бот печатает..."
│   └── manager_access.py            # ManagerAccessMiddleware — is_active проверка в личке
│
├── providers/                        # Dishka DI провайдеры
│   ├── infra_provider.py             # APP scope: Settings, Supabase AsyncClient
│   └── service_provider.py           # REQUEST scope: repos, services
│
└── common/
    └── constants.py                  # BATCH_SIZE = 10, VALID_REGIONS, VALID_BLOOD_TYPES, etc.
```

---

## 10. Сервисы — кто за что отвечает

| Сервис | Ответственность |
|--------|----------------|
| **BatchService** | Получить 10 контактов для менеджера |
| **CallResultService** | Записать результат звонка |
| **ImportService** | Парсинг CSV, валидация (phonenumbers, диапазоны, enums), дедупликация, bulk insert |

Каждый сервис:
- Принимает repository через конструктор (Dishka инжектит)
- Не знает про aiogram (Message, CallbackQuery, Bot) — только бизнес-данные
- Возвращает frozen dataclass с результатом
- Логирует через structlog

---

## 11. Repositories — data access

| Метод | Что делает |
|-------|-----------|
| `contact_repo.get_by_id(id)` | Один контакт по ID |
| `contact_repo.get_batch(count)` | N контактов для пачки |
| `contact_repo.get_by_phone(phone)` | Поиск по номеру (дедупликация) |
| `contact_repo.bulk_insert(rows)` | Массовая вставка из CSV |
| `contact_repo.update(id, **fields)` | Обновить поля контакта |
| `manager_repo.get_by_telegram_id(tg_id)` | Менеджер по telegram_id |
| `manager_repo.get_active_by_role(role)` | Активные менеджеры по роли |

Repository — тонкая обёртка над Supabase client. Никакой бизнес-логики.

---

## 12. Middleware — порядок подключения

| # | Middleware | Уровень | Зачем |
|---|-----------|---------|-------|
| 1 | **TelegramErrorMiddleware** | dp.update.outer_middleware | Глобальный catch: retry rate limit, игнор "not modified", лог blocked |
| 2 | **LoggingContextMiddleware** | dp.update.outer_middleware | user_id и username в structlog контексте |
| 3 | **ChatActionMiddleware** | dp.message.middleware | "Бот печатает..." на долгих операциях |
| 4 | **TopicAccessMiddleware** | topic router | Проверка роли owner в топике |
| 5 | **ManagerAccessMiddleware** | private chat router | Проверка telegram_id в managers + is_active |

---

## 13. Error handling

### Глобальный (middleware)

TelegramErrorMiddleware:
- `TelegramRetryAfter` → подождать и повторить
- `TelegramBadRequest "message is not modified"` → игнорировать
- `TelegramForbiddenError` → залогировать

### Router-level

- `manager/` — ContactNotFoundError, BatchExhaustedError
- `topic/` — ImportValidationError → показать ошибку + формат CSV

### Иерархия ошибок (errors.py)

```
CallBotError (базовая)
├── ContactNotFoundError    — контакт не найден в БД
├── BatchExhaustedError     — нет контактов в пуле
└── ImportValidationError   — ошибка валидации CSV
```

---

## 14. Dishka — Dependency Injection

### APP scope (один раз при старте)

- **Settings** — из .env / .env.test
- **Supabase AsyncClient** — `acreate_client()`, `yield` для lifecycle

### REQUEST scope (каждый апдейт)

- **ContactRepository**, **ManagerRepository**
- **BatchService**, **CallResultService**, **ImportService**

`setup_dishka(router=dp, container=container, auto_inject=True)`

---

## 15. Конфигурация (.env)

```env
# .env (prod)
BOT_TOKEN=<prod bot token>
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_KEY=eyJ...
OWNER_GROUP_ID=-1001234567890
OWNER_THREAD_ID=5
BOT_LANG=uz
DEBUG=false

# .env.test (dev)
BOT_TOKEN=<dev bot token>
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_KEY=eyJ...
OWNER_GROUP_ID=-1001234567890
OWNER_THREAD_ID=42
BOT_LANG=ru
DEBUG=true
```

**Удалено:** `ADMIN_IDS`, `MANAGER_IDS` — заменены на таблицу `public.managers`.

**Удалено из кода:** `handlers/admin/`, `states/admin.py`, `filters/roles.py` (AdminFilter).

**Seed:** owner вручную добавляет себя в таблицу managers через Supabase UI (telegram_id, name, role=owner).

---

## 16. Templates — тексты бота

Все тексты в отдельном файле, не захардкожены в handlers/dialogs.

Frozen dataclass. Три класса:
- **TopicTemplates** — всегда русский (для owner). Меню, ошибки CSV, результат импорта, доступ запрещён
- **ManagerTemplates** — узбекский (prod) / русский (dev). Инструкция, список контактов, анкета, результат
- **BotDescriptionTemplates** — описание бота для Telegram (description, short_description, команды)

### Языки

- Topic (owner) — всегда русский, без `_t()`
- Private chat (менеджер) — `_t(ru, uz)` функция, переключение через `BOT_LANG` env
- `BOT_LANG=uz` (prod), `BOT_LANG=ru` (dev)

```python
_lang = os.getenv("BOT_LANG", "uz")

def _t(ru: str, uz: str) -> str:
    return ru if _lang == "ru" else uz
```

---

## 17. Auto-discovery хэндлеров

`handlers/__init__.py` → `get_all_routers()` через `pkgutil.iter_modules()`. Добавить хэндлер = создать файл. Без правок в main.py.

---

## 18. main.py — порядок инициализации

1. Настроить structlog (JSON если `not debug`, console если `debug`)
2. Загрузить Settings
3. Создать Dishka container (InfraProvider + ServiceProvider)
4. Создать Bot и Dispatcher
5. Подключить middleware (error → logging → chat_action → manager_access)
6. Подключить роутеры через get_all_routers() (cleanup router последний)
7. Подключить topic router (menu, handlers, access middleware)
8. Подключить aiogram-dialog (manager_dialog + setup_dialogs)
9. Подключить Dishka (setup_dishka с auto_inject=True)
10. `_setup_bot_info()` — set_my_description, set_my_short_description, set_my_commands
11. ensure_menu() — создать/обновить меню в топике
12. Запустить polling

---

## 19. Фичи на будущее

Каждая фича — отдельная итерация.

| # | Фича | Что добавить |
|---|------|-------------|
| 1 | **Назначение менеджерам** | Миграция: поля assigned_to, batch_number. Блокировка пачки |
| 2 | **Комментарий** | Окно CommentWindow. Таблица call_results |
| 3 | **Заинтересованность** | Окно InterestWindow. Поле interest |
| 4 | **Перезвонить** | Окно CallbackDateWindow. ReminderService + scheduled task |
| 5 | **Дозаполнение анкеты** | Окно FillDataWindow. Только пустые поля |
| 6 | **Статистика** | StatsService + окно |
| 7 | **Автоархивация** | 3 недозвона → архив. Миграция: archive_reason |
| 8 | **FB Lead Ads** | Webhook handler. Авто-импорт лидов |
| 9 | **Экспорт CSV** | Кнопка в топике. Выгрузка результатов |
| 10 | **Регистрация менеджеров** | Deep link или ручное добавление. TODO |
| 11 | **Telegram/WhatsApp номера** | Отдельная таблица phone_numbers, связь many-to-one |
