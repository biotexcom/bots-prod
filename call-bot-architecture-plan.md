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

Middleware на родительском роутере `features/manager/` (message + callback_query). Проверяет при каждом действии:
- telegram_id не в managers → "Сизда рухсат йўқ" (один раз, потом молчит 24ч через TTLCache)
- is_active=false → "Сизнинг рухсатингиз бекор қилинган" (один раз, потом молчит 24ч)
- is_active=true → пропустить, передать manager в data["manager"]

Сообщения НЕ удаляются (личный чат, никто больше не видит).
TTLCache(maxsize=10_000, ttl=86400) — после первого ответа молчит 24ч.
Деактивация — owner меняет is_active в Supabase UI.

### 6.6 ContentFilterMiddleware

Middleware на dialog sub-router (только message, НЕ callback_query).
/start ловится раньше (handlers/start.py) — до dialog не доходит.
Любое сообщение дошедшее до dialog = мусор → "Бу ботда ёзиш мумкин эмас" → оба сообщения удаляются через 3 сек.
Проверка content_type не нужна — блокируется всё.
Отдельной фичи `cleanup/` нет — фильтрация внутри `manager/`.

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

## 9. Архитектура: Feature Module Pattern

### 9.1 Принцип

Каждая фича = папка в `features/` с функцией `setup() → Router`. Добавить фичу = создать папку. Удалить = удалить папку. **Ноль правок в main.py.**

Фичевый middleware цепляется к роутеру фичи (а не к dp) — влияет только на свои хендлеры.

**Feature с несколькими flow → sub-routers.** Каждый flow (upload, clear, add_manager) получает свой Router в `handlers/`. Sub-routers включаются в общий feature Router через `include_router()`. Общий middleware (TopicAccessMiddleware) на feature Router — наследуется на все sub-routers. Специфичный middleware/фильтр — на sub-router. `handlers/__init__.py` экспортирует sub-routers или `register_all(router)`.

Провайдеры DI — по одному на домен, автообнаружение через `get_all_providers()`.

```python
# features/__init__.py — автообнаружение
def auto_discover() -> list[Router]:
    for module_info in pkgutil.iter_modules(__path__):
        module = importlib.import_module(f"{__name__}.{module_info.name}")
        if hasattr(module, "setup"):
            routers.append(module.setup())
    return routers

# main.py — composition root
for router in auto_discover():
    dp.include_router(router)
```

### 9.2 Файловая структура

```
call-bot/
├── main.py                           # Composition root: auto-discover features + providers, wire middleware, start polling
│
├── call_bot/
│   ├── config.py                     # Pydantic Settings: bot_token, supabase_url, supabase_key, owner_group_id, owner_thread_id, bot_lang, debug
│   ├── errors.py                     # Иерархия ошибок: CallBotError → ContactNotFoundError, BatchExhaustedError, ImportValidationError
│   ├── logging_config.py             # structlog: setup_logging(json_logs)
│   │
│   ├── models/                       # Pydantic модели (бизнес-объекты, не ORM)
│   │   ├── contact.py                # Contact модель (cesarean_count вместо has_cesarean)
│   │   ├── manager.py                # Manager(BaseModel) — id, telegram_id, name, real_name, role, is_active
│   │   └── enums.py                  # ManagerRole(StrEnum): owner, manager, trainee, accountant
│   │
│   ├── repositories/                 # Data access — ТОЛЬКО запросы к Supabase
│   │   ├── contact_repo.py           # get_by_id, get_batch, bulk_insert, get_by_phone, mark_called
│   │   └── manager_repo.py           # get_by_telegram_id(), get_active_by_role()
│   │
│   ├── services/                     # ВСЯ бизнес-логика, сервис не знает про Telegram
│   │   ├── protocols.py              # Protocol интерфейсы (ContactReader, ContactWriter, ManagerReader)
│   │   ├── results.py                # ImportResult, CallResult — frozen dataclass
│   │   ├── batch_service.py          # Выдача пачки из 10 контактов менеджеру
│   │   ├── call_result_service.py    # Запись результата звонка
│   │   └── import_service.py         # Парсинг CSV, валидация, дедупликация, вставка в БД
│   │
│   ├── i18n.py                       # _t(), _plural_ru(), _plural_uz() — общие хелперы
│   │
│   ├── templates/                    # Тексты бота НЕ привязанные к фичам
│   │   └── bot_description.py        # BotDescriptionTemplates — set_my_description, set_my_commands
│   │
│   ├── common/
│   │   └── constants.py              # BATCH_SIZE = 10, VALID_REGIONS, VALID_BLOOD_TYPES, etc.
│   │
│   ├── providers/                    # Dishka DI — один провайдер на домен
│   │   ├── __init__.py               # get_all_providers() — автообнаружение провайдеров
│   │   ├── infra.py                  # APP scope: Settings, Supabase AsyncClient
│   │   ├── contact.py                # REQUEST: ContactRepository → ContactReader + ContactWriter
│   │   ├── batch.py                  # REQUEST: BatchService
│   │   ├── call_result.py            # REQUEST: CallResultService
│   │   ├── import_.py                # REQUEST: ImportService
│   │   └── manager.py               # REQUEST: ManagerRepository → ManagerReader (Phase 8)
│   │
│   ├── middleware/                    # Глобальные middleware (на dp.update)
│   │   ├── __init__.py               # get_global_middleware() → list
│   │   ├── error_handler.py          # TelegramErrorMiddleware — retry, not modified, forbidden
│   │   └── logging_context.py        # structlog: user_id в контексте логов
│   │
│   └── features/                     # Feature modules — LEGO blocks
│       ├── __init__.py               # auto_discover() → list[Router]
│       │
│       ├── manager/                  # Manager private chat (Phase 14)
│       │   ├── __init__.py           # setup() → Router + ManagerAccessMiddleware + Dialog
│       │   ├── states.py             # ManagerSG (batch_list, contact_card, call_result)
│       │   ├── templates.py          # ManagerTemplates — access + filter + dialog + start
│       │   ├── middleware/
│       │   │   ├── access.py         # ManagerAccessMiddleware + TTLCache (на родителе)
│       │   │   └── content_filter.py # ContentFilterMiddleware (на dialog sub-router)
│       │   ├── handlers/
│       │   │   ├── __init__.py       # register_all(router) — ПОРЯДОК: start_router ДО dialog!
│       │   │   └── start.py          # /start → dialog_manager.start()
│       │   └── dialog/
│       │       ├── __init__.py       # create_dialog() → Dialog (3 windows)
│       │       └── windows/
│       │           ├── batch_list.py # Список 10 контактов (getter + Select)
│       │           ├── contact_card.py # Карточка + tel: ссылка
│       │           └── call_result.py  # Дозвонилась / Не дозвонилась
│       │
│       ├── topic/                    # Owner topic — группа с forum topic
│       │   ├── __init__.py           # setup() → Router + TopicAccessMiddleware + include sub-routers
│       │   ├── states.py             # TopicSG (waiting_csv, waiting_manager_id)
│       │   ├── callbacks.py          # TopicMenuCallback(CallbackData)
│       │   ├── menu.py               # MenuItem, MENU_ITEMS, build_menu_keyboard()
│       │   ├── templates.py          # TopicTemplates — меню, CSV result, access_denied (рус only)
│       │   ├── provide_menu.py       # provide_menu(bot) — отправить меню при старте
│       │   ├── handlers/
│       │   │   ├── __init__.py       # register_all(router) — include sub-routers + error handler
│       │   │   ├── upload.py         # upload_router: on_upload, on_csv_received, on_non_csv
│       │   │   ├── clear.py          # clear_router: on_clear
│       │   │   ├── add_manager.py    # add_manager_router: on_add_manager, on_manager_id_entered
│       │   │   └── errors.py         # topic_error_handler (на общий topic_router)
│       │   ├── services/
│       │   │   └── message_tracker.py # MessageTracker — FSM-based msg ID tracking
│       │   └── middleware/
│       │       └── topic_access.py   # TopicAccessMiddleware (schedule_delete из common/)
│       │
│       └── admin_upload/             # CSV upload (owner-only)
│
└── db/
    └── migrations/
        ├── 001_initial.sql           # Таблица contacts + триггер updated_at
        ├── 002_add_status.sql        # Поле status в contacts
        ├── 003_managers.sql          # Таблица public.managers (с real_name)
        └── 004_cesarean_count.sql    # has_cesarean (bool) → cesarean_count (text)
```

### 9.3 Как добавить новую фичу (пример: статистика)

```
1. Создать features/stats/__init__.py с setup() → Router
2. Создать providers/stats.py с StatsProvider (Dishka)
3. Создать services/stats_service.py
4. Готово — main.py подхватит автоматически
```

### 9.4 Порядок роутеров

```python
# features/__init__.py
PRIORITY: dict[str, int] = {}
routers.sort(key=lambda r: PRIORITY.get(r.name, 0))
```

Отдельной фичи `cleanup/` нет — ContentFilterMiddleware на dialog sub-router внутри `manager/`.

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

## 12. Middleware — два уровня

### Глобальные (middleware/__init__.py → dp.update.outer_middleware)

| # | Middleware | Зачем |
|---|-----------|-------|
| 1 | **TelegramErrorMiddleware** | retry rate limit, игнор "not modified", лог blocked |
| 2 | **LoggingContextMiddleware** | user_id в structlog контексте |

Автообнаружение через `get_global_middleware()`. Меняются раз в никогда.

### Фичевые (на роутере фичи в setup())

| Middleware | Фича | Зачем |
|-----------|-------|-------|
| **TopicAccessMiddleware** | `features/topic/` | Проверка роли owner в топике |
| **ManagerAccessMiddleware** | `features/manager/` (родительский роутер) | Проверка telegram_id + is_active + TTLCache |
| **ContentFilterMiddleware** | `features/manager/` (dialog sub-router) | Блокировка всех сообщений дошедших до dialog |

Цепляются к роутеру фичи — не влияют на другие фичи.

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

### Один провайдер на домен (providers/)

| Провайдер | Scope | Что предоставляет |
|-----------|-------|-------------------|
| `infra.py` | APP | Settings, Supabase AsyncClient |
| `contact.py` | REQUEST | ContactRepository → ContactReader + ContactWriter |
| `batch.py` | REQUEST | BatchService |
| `call_result.py` | REQUEST | CallResultService |
| `import_.py` | REQUEST | ImportService |
| `manager.py` | REQUEST | ManagerRepository → ManagerReader |

Автообнаружение через `get_all_providers()` в `providers/__init__.py`.

Добавить сервис = создать `providers/stats.py` → подхватится автоматически.

```python
# main.py
container = make_async_container(*get_all_providers())
```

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

## 16. Templates — тексты бота (per-feature)

Тексты не захардкожены в handlers/dialogs. Каждая фича хранит свои шаблоны в `templates.py` рядом с хендлерами.

### Структура файлов

```
call_bot/
    i18n.py                              # _t(), _plural_ru(), _plural_uz() — общие хелперы
    features/
        manager_dialog/
            templates.py                 # batch_header, batch_empty, contact_card, call_result_saved
        manager_start/
            templates.py                 # instruction, button labels ("Тушундим ✅", "Рўйхат олиш")
        topic/
            templates.py                 # menu labels, CSV prompts/results, access_denied (рус only)
        manager_access/
            templates.py                 # no_access, deactivated
        cleanup/
            templates.py                 # catch_all_message
    templates/
        bot_description.py               # set_my_description, set_my_commands (lifecycle, не фича)
```

### Правила

- **Frozen dataclass** — `@dataclass(frozen=True, slots=True)`, `@staticmethod` методы
- **Per-feature** — шаблоны рядом с фичей. Удалил фичу = удалил шаблоны
- **`i18n.py`** — общий модуль: `_t()`, `_plural_ru()`, `_plural_uz()`. Импортируют фичи с bilingual текстами
- **Topic (owner)** — всегда русский, не импортирует `i18n.py`
- **Private chat (менеджер)** — `_t(ru, uz)` из `i18n.py`, переключение через `BOT_LANG` env

### Языки

- `BOT_LANG=uz` (prod), `BOT_LANG=ru` (dev)
- Topic — всегда русский, без `_t()`
- Private chat — `_t(ru, uz)`, переключение через env

### i18n.py

```python
from call_bot.config import get_settings

def _t(ru: str, uz: str) -> str:
    """Выбор языка по BOT_LANG."""
    return ru if get_settings().bot_lang == "ru" else uz

def _plural_ru(n: int, one: str, few: str, many: str) -> str:
    """1 контакт, 2 контакта, 5 контактов."""
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and (n % 100 < 10 or n % 100 >= 20):
        return few
    return many

def _plural_uz(n: int, one: str, other: str) -> str:
    """1 kontakt, 2 kontaktlar."""
    return one if n == 1 else other
```

### Пример: features/manager_dialog/templates.py

```python
from dataclasses import dataclass
from call_bot.i18n import _t

@dataclass(frozen=True, slots=True)
class ManagerDialogTemplates:
    @staticmethod
    def batch_header(*, count: int) -> str:
        return _t(
            ru=f"📋 Контакты для обзвона ({count}):",
            uz=f"📋 Qo'ng'iroq uchun kontaktlar ({count}):",
        )

    @staticmethod
    def contact_card(*, phone: str, name: str | None, ...) -> str:
        ...
```

### Пример: features/topic/templates.py (русский only)

```python
from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class TopicTemplates:
    @staticmethod
    def import_result(*, imported: int, skipped: int) -> str:
        return f"✅ Импорт: {imported} новых, {skipped} уже в базе"

    @staticmethod
    def access_denied() -> str:
        return "🚫 У вас нет доступа"
```

---

## 17. Auto-discovery

Три уровня автообнаружения — всё через `pkgutil.iter_modules()`:

| Что | Где | Функция |
|-----|-----|---------|
| Features (Router) | `features/__init__.py` | `auto_discover()` → `list[Router]` |
| Providers (Dishka) | `providers/__init__.py` | `get_all_providers()` → `list[Provider]` |
| Global middleware | `middleware/__init__.py` | `get_global_middleware()` → `list[BaseMiddleware]` |

Добавить что-то = создать файл в нужной папке. Ноль правок в main.py.

---

## 18. main.py — composition root

main.py — тонкий, собирает LEGO-блоки:

```python
async def main():
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)

    dp = Dispatcher(storage=MemoryStorage())

    # 1. Глобальные middleware (автообнаружение)
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)

    # 2. Features (автообнаружение — каждая фича = Router + свой middleware)
    for router in auto_discover():
        dp.include_router(router)

    setup_dialogs(dp)

    # 3. DI container (автообнаружение провайдеров)
    container = make_async_container(*get_all_providers())
    setup_dishka(container=container, router=dp, auto_inject=True)
    dp.shutdown.register(container.close)

    # 4. Bot info + ensure_menu + polling
    bot = Bot(token=settings.bot_token, ...)
    await _setup_bot_info(bot, settings)
    await ensure_menu(bot, settings)
    await dp.start_polling(bot)
```

Добавить фичу/провайдер/middleware = создать файл. main.py не меняется.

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
