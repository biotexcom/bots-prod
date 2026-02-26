# Call Bot — Архитектурный план

> CRM-бот для обзвона кандидаток в суррогатные матери.
> Документ описывает ЧТО строим, ИЗ ЧЕГО, и В КАКОМ ПОРЯДКЕ.
> Код пишется при разработке — здесь только архитектура и решения.

---

## 1. Что делает MVP

Менеджер открывает бота → видит список из 10 контактов → нажимает на контакт → видит карточку с данными → нажимает "📞 Позвонить" (tel: ссылка, набирает через UnitTalk) → после звонка нажимает "Дозвонилась" или "Не дозвонилась" → возвращается к списку.

Админ загружает контакты через CSV файл.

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
| **mypy strict** | Строгая типизация. Python 3.12+ typing |

---

## 3. База данных

### 3.1 Единственная таблица — contacts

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
| has_cesarean | boolean | — | Было ли кесарево |
| blood_type | varchar(10) | — | Группа крови (I+, II- и т.д.) |
| source | varchar(20) | — | Откуда пришла (manual / facebook / whatsapp / recommendation) |
| created_at | timestamptz | авто | Дата создания (DEFAULT NOW()) |
| updated_at | timestamptz | авто | Дата обновления (триггер) |

12 полей. Обязательные при создании — только id (автоинкремент) и phone. Всё остальное nullable, заполняется когда данные есть.

### 3.2 Миграции — правила

Миграции — чистые SQL файлы с порядковым номером в папке `db/migrations/`.

- `001_initial.sql` — создание таблицы contacts + триггер updated_at
- Каждое следующее изменение — новый файл (`002_add_status.sql`, `003_add_call_results_table.sql` и т.д.)
- **Никогда** не редактировать старые миграции после применения
- Применять через Supabase Dashboard (SQL Editor) или Supabase CLI

### 3.3 Что добавится потом (отдельные миграции)

- `status` поле (new / assigned / called / archived) — когда добавим пачки
- `assigned_to`, `batch_number`, `assigned_at` — когда добавим назначение менеджерам
- `archive_reason` — когда добавим автоархивацию
- Таблица `call_results` — когда добавим историю звонков
- Таблица `managers` — когда понадобится хранить менеджеров в БД (пока хардкод в конфиге)

---

## 4. Flow менеджера (aiogram-dialog)

### 4.1 Три окна MVP

```
/start
  └── BatchListWindow (список 10 контактов)
        │
        │  нажал на контакт [1..10]
        ▼
      ContactCardWindow (карточка с данными)
        │
        ├── [📞 Позвонить] → tel: ссылка → UnitTalk набирает номер
        │
        ├── [✍️ Результат] 
        │     │
        │     ▼
        │   CallResultWindow
        │     ├── [✅ Дозвонилась] → сохранить → назад к списку
        │     └── [❌ Не дозвонилась] → сохранить → назад к списку
        │
        └── [◀️ К списку] → назад к BatchListWindow
```

### 4.2 Как работает aiogram-dialog здесь

Бот отправляет ОДНО сообщение. При переключении между окнами это же сообщение перерисовывается. Никакого мусора в чате.

- **BatchListWindow** — getter загружает 10 контактов из Supabase, Select виджет рисует кнопки [1..10], при клике записывает contact_id в dialog_data и переключает на ContactCardWindow
- **ContactCardWindow** — getter загружает контакт по id из dialog_data, Format выводит заполненные поля, Url виджет рисует кнопку "📞 Позвонить" с tel: ссылкой, Button переключает на CallResultWindow
- **CallResultWindow** — две кнопки (дозвонилась / нет), при клике вызывает CallResultService.record(), показывает "✅ Сохранено", переключает назад на BatchListWindow

### 4.3 Навигация

- Вперёд: `dialog_manager.switch_to(State)`
- Назад: `dialog_manager.switch_to(State)` или виджет `Back()`
- Передача данных между окнами: `dialog_manager.dialog_data["contact_id"] = ...`
- Загрузка данных для окна: `getter` функция — вызывается автоматически при показе окна

### 4.4 Кнопка "Позвонить"

`Url` виджет aiogram-dialog с `tel:{phone}`. На мобильном телефоне менеджера при нажатии сразу открывается звонилка. Если UnitTalk установлен как SIP-приложение по умолчанию — звонок идёт через него.

Работает только на мобильных. На десктопном Telegram может не сработать — но менеджеры звонят с телефона, это не проблема.

---

## 5. Flow админа

Админ определяется по telegram_id из конфига (Settings.admin_ids).

**MVP — только загрузка CSV:**

1. Админ отправляет `/upload` → бот просит CSV файл
2. Админ отправляет .csv файл → ImportService парсит, дедуплицирует по phone, вставляет в contacts
3. Бот отвечает: "✅ Импорт: 45 из 50 (5 дубликатов пропущено)"

**CSV формат:**

Минимум — колонка `phone`. Остальные колонки (name, city, age, height, weight, children_count, has_cesarean, blood_type, source) опциональные. Что есть — заполняется, чего нет — NULL.

---

## 6. Файловая структура

```
call-bot/
├── main.py                           # Точка входа: Bot, Dispatcher, Dishka container, middleware, polling
├── config.py                         # Pydantic Settings: bot_token, supabase_url, supabase_key, admin_ids, manager_ids
├── errors.py                         # Иерархия ошибок: CallBotError → ContactNotFoundError, BatchExhaustedError
│
├── db/
│   └── migrations/
│       └── 001_initial.sql           # Таблица contacts + триггер updated_at
│
├── models/                           # Pydantic модели (бизнес-объекты, не ORM)
│   └── contact.py                    # Contact модель с полями таблицы
│
├── repositories/                     # Data access — ТОЛЬКО запросы к Supabase
│   └── contact_repo.py              # get_by_id, get_batch, bulk_insert, get_by_phone, mark_called
│
├── services/                         # ВСЯ бизнес-логика, сервис не знает про Telegram
│   ├── protocols.py                  # Protocol интерфейсы репозиториев (ContactReader, ContactWriter)
│   ├── batch_service.py              # Выдача пачки из 10 контактов менеджеру
│   ├── call_result_service.py        # Запись результата звонка (пока просто обновляет контакт)
│   └── import_service.py             # Парсинг CSV, дедупликация, вставка в БД
│
├── templates/                        # Все тексты бота — frozen dataclass
│   └── messages.py                   # ManagerTemplates, AdminTemplates
│
├── dialogs/                          # aiogram-dialog — окна менеджера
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
│   │   └── start.py                  # /start → dialog_manager.start(ManagerSG.batch_list)
│   └── admin/
│       ├── __init__.py               # Router("admin") + router-level error handler
│       └── upload.py                 # /upload + обработка CSV файла
│
├── states/                           # FSM States для aiogram-dialog
│   └── manager.py                    # ManagerSG: batch_list, contact_card, call_result
│
├── filters/                          # Кастомные фильтры aiogram
│   └── roles.py                      # AdminFilter — проверка по Settings.admin_ids
│
├── middlewares/
│   ├── error_handler.py              # TelegramErrorMiddleware — глобальный: retry TelegramRetryAfter, игнор "message is not modified", лог TelegramForbiddenError
│   ├── logging_context.py            # structlog: привязать user_id, username к контексту логов
│   └── chat_action.py               # @flags.chat_action → "бот печатает..." на долгих операциях
│
├── providers/                        # Dishka DI провайдеры
│   ├── infra_provider.py             # APP scope: Settings, Supabase AsyncClient (yield → aclose)
│   └── service_provider.py           # REQUEST scope: ContactRepository, BatchService, CallResultService, ImportService
│
└── common/
    └── constants.py                  # BATCH_SIZE = 10
```

---

## 7. Сервисы — кто за что отвечает

| Сервис | Ответственность |
|--------|----------------|
| **BatchService** | Получить 10 контактов для менеджера. MVP: просто берёт первые 10 из БД. Потом — назначение, блокировка пачки, дедупликация между менеджерами |
| **CallResultService** | Записать результат звонка. MVP: обновляет контакт. Потом — запись в отдельную таблицу call_results, автоархивация |
| **ImportService** | Парсинг CSV, нормализация телефонов (+998...), дедупликация по phone, bulk insert. Возвращает frozen dataclass ImportResult (total, imported, skipped, errors) |

Каждый сервис:
- Принимает repository через конструктор (Dishka инжектит)
- Не знает про aiogram (Message, CallbackQuery, Bot) — только бизнес-данные
- Возвращает frozen dataclass с результатом
- Логирует через structlog

---

## 8. Repositories — data access

| Метод | Что делает |
|-------|-----------|
| `contact_repo.get_by_id(id)` | Один контакт по ID |
| `contact_repo.get_batch(count)` | N контактов для пачки |
| `contact_repo.get_by_phone(phone)` | Поиск по номеру (дедупликация) |
| `contact_repo.bulk_insert(rows)` | Массовая вставка из CSV |
| `contact_repo.update(id, **fields)` | Обновить поля контакта |

Repository — тонкая обёртка над Supabase client. Никакой бизнес-логики. Принимает и возвращает Pydantic модели.

---

## 9. Middleware — порядок подключения

Порядок важен — первый middleware обрабатывает запрос первым.

| # | Middleware | Уровень | Зачем |
|---|-----------|---------|-------|
| 1 | **TelegramErrorMiddleware** | dp.update.outer_middleware | Глобальный catch: retry при rate limit, игнор "not modified", лог blocked |
| 2 | **LoggingContextMiddleware** | dp.update.outer_middleware | Привязать user_id и username к structlog — все последующие логи содержат контекст |
| 3 | **ChatActionMiddleware** | dp.message.middleware | "Бот печатает..." на хэндлерах с @flags.chat_action (загрузка CSV) |

---

## 10. Error handling — два уровня

### Глобальный (middleware)

TelegramErrorMiddleware ловит ошибки Telegram API из ВСЕХ хэндлеров:
- `TelegramRetryAfter` → подождать и повторить
- `TelegramBadRequest "message is not modified"` → игнорировать (двойной клик)
- `TelegramForbiddenError` → залогировать (пользователь заблокировал бота)

### Router-level (per module)

Каждый роутер (manager, admin) имеет свой `@router.error()` handler:
- `manager/` — ловит ContactNotFoundError (контакт удалён пока менеджер смотрел), BatchExhaustedError (контакты кончились)
- `admin/` — ловит ошибки импорта CSV

Хэндлеры не пишут try/except. Если сервис бросил ошибку — router error handler поймает и покажет понятное сообщение.

### Иерархия ошибок (errors.py)

```
CallBotError (базовая)
├── ContactNotFoundError    — контакт не найден в БД
├── BatchExhaustedError     — нет контактов в пуле
└── ImportError             — ошибка парсинга CSV
```

---

## 11. Dishka — Dependency Injection

### APP scope (один раз при старте, живёт до shutdown)

- **Settings** — загружается из .env
- **Supabase AsyncClient** — создаётся через `acreate_client()`, закрывается через `aclose()` при shutdown. Используется `yield` в провайдере — Dishka управляет lifecycle

### REQUEST scope (создаётся на каждый апдейт, умирает после обработки)

- **ContactRepository** — получает Supabase client из APP scope
- **BatchService** — получает ContactRepository
- **CallResultService** — получает ContactRepository
- **ImportService** — получает ContactRepository

Supabase клиент ОДИН на весь бот (APP scope). Репозитории и сервисы — лёгкие обёртки, создаются на каждый запрос (REQUEST scope).

`setup_dishka(router=dp, container=container, auto_inject=True)` — хэндлеры просто пишут `FromDishka[BatchService]` в сигнатуре, Dishka резолвит автоматически.

---

## 12. Lifespan

Supabase client lifecycle управляется через Dishka провайдер с `yield`:

1. Бот стартует → Dishka создаёт container → InfraProvider создаёт Supabase client (yield)
2. Бот работает → все запросы используют один client
3. Бот останавливается → Dishka закрывает container → InfraProvider выполняет код после yield → `aclose()`

Не нужны dp.startup/dp.shutdown хуки — Dishka всё делает сам.

---

## 13. Конфигурация (.env)

```
BOT_TOKEN=...
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_KEY=eyJ...
ADMIN_IDS=[123456789]
MANAGER_IDS=[111111111,222222222]
```

`MANAGER_IDS` — хардкод менеджеров на MVP. Потом заменим на таблицу managers в БД.

---

## 14. Templates — тексты бота

Frozen dataclass. Нельзя случайно изменить в рантайме. Все тексты видны в одном файле.

Два класса:
- **ManagerTemplates** — тексты для менеджера (заголовок пачки, пустая пачка, результат сохранён)
- **AdminTemplates** — тексты для админа (запрос CSV, результат импорта, ошибки)

---

## 15. Auto-discovery хэндлеров

`handlers/__init__.py` содержит `get_all_routers()` — сканирует папку через `pkgutil.iter_modules()`, находит все модули с атрибутом `router`, подключает автоматически.

Добавить новый хэндлер = создать файл в handlers/. Без правок в main.py.

---

## 16. main.py — порядок инициализации

1. Настроить structlog
2. Загрузить Settings
3. Создать Dishka container (InfraProvider + ServiceProvider + AiogramProvider)
4. Создать Bot и Dispatcher
5. Подключить middleware (error → logging → chat_action)
6. Подключить роутеры через get_all_routers()
7. Подключить aiogram-dialog (manager_dialog + setup_dialogs)
8. Подключить Dishka (setup_dishka с auto_inject=True)
9. Запустить polling

---

## 17. Фичи на будущее

Каждая фича — отдельная итерация. Новая миграция + новый сервис/окно. Существующий код не трогаем.

| # | Фича | Что добавить |
|---|------|-------------|
| 1 | **Статус контакта** | Миграция: поле status в contacts. Логика в BatchService |
| 2 | **Назначение менеджерам** | Миграция: поля assigned_to, batch_number. Блокировка пачки пока не обработана |
| 3 | **Комментарий** | Новое окно CommentWindow. Миграция: таблица call_results с полем comment |
| 4 | **Заинтересованность** | Новое окно InterestWindow. Поле interest в call_results |
| 5 | **Перезвонить** | Новое окно CallbackDateWindow. Поле callback_date. ReminderService + scheduled task |
| 6 | **Дозаполнение анкеты** | Новое окно FillDataWindow. Спрашивает только пустые поля |
| 7 | **Статистика** | StatsService + окно. Сколько обзвонила, конверсия |
| 8 | **Автоархивация** | Правила в CallResultService (3 недозвона → архив). Миграция: archive_reason |
| 9 | **Таблица managers** | Миграция: таблица managers. Заменить хардкод MANAGER_IDS |
| 10 | **FB Lead Ads** | Webhook handler. Автоматический импорт лидов |
| 11 | **Экспорт CSV** | Admin handler. Выгрузка результатов |
| 12 | **/cancel в upload flow** | Команда `/cancel` для выхода из состояния `AdminSG.waiting_csv` |
