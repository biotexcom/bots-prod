# Архитектура: монорепо surrogacy

**Status (2026-04-22):** rewrite from scratch planned. Current codebase contains no `visa_bot/` implementation — it was removed in Phase S4c. These specs are preserved for the future rewrite.

## Зачем монорепо

Оба домена (call_bot и visa_bot) живут в одном процессе:
- **Один Telegram бот-токен** → один `Bot`, один `Dispatcher`
- **Одна Supabase база** (разные схемы: `call_bot`, `visa_bot`, общая `public.managers`)
- **Одна группа с топиками** (`topic_group_id`) — каждый домен слушает СВОЙ `topic_thread_id`
- Общие middleware (Error, Logging, Lang), модели (Manager), утилиты (schedule_delete)
- Общий `public.managers` — один менеджер управляет обоими доменами

Один процесс, один Dispatcher, один Bot, один main.py. Домены не мешают друг другу потому что `TopicAccessMiddleware` фильтрует по `thread_id`.

Архитектурные паттерны собраны из двух проектов:
- **call-bot** — скелет: auto_discover, Dishka DI, features, providers, middleware chain
- **koki-bot** — мясо: OCR pipeline, GeminiService, Redis кеш, edit_or_send, scheduler

---

## 1. Три пакета: libs + call_bot + visa_bot

```
libs/      — общий код. НЕ импортирует из call_bot или visa_bot
call_bot/  — домен обзвона. Импортирует из libs, НЕ из visa_bot
visa_bot/  — домен виз. Импортирует из libs, НЕ из call_bot
main.py    — точка входа. Импортирует из всех трёх
```

**Зачем libs:** Config, Manager, Supabase client, Redis, middleware (Error, Logging), schedule_delete — одинаковые для обоих ботов. Дублировать = два места для правки.

**Зачем разделение:** call_bot не знает про Girl. visa_bot не знает про Contact. Если завтра добавишь третий бот — ещё один пакет, ноль правок в существующих.

---

## 2. Структура проекта

```
surrogacy/                               ← корень, один репо, один деплой
│
├ main.py                                ← точка входа: один Bot, один Dispatcher, polling
├ pyproject.toml                         ← один файл зависимостей
├ .env                                   ← один файл переменных (один BOT_TOKEN)
│
├ libs/                                  ← общий код (оба домена импортируют)
│  ├ __init__.py
│  ├ config.py                           ← Settings + CallBotConfig + VisaBotConfig
│  ├ errors.py                           ← BaseAppError (общий предок ошибок)
│  ├ logging_config.py                   ← structlog setup
│  ├ i18n.py                             ← _t(ru, uz), _plural_ru(), _lang_var ContextVar
│  ├ bot_info.py                         ← setup_bot_info(bot, **texts) — параметризованный
│  │
│  ├ common/
│  │  ├ schedule_delete.py               ← fire-and-forget удаление сообщений
│  │  └ message_tracker.py               ← track/clear через FSM data (оба домена)
│  │
│  ├ ocr/                                ← OCR транспорт (generic, без доменной логики)
│  │  ├ textract_service.py              ← image → raw text (@stamina.retry)
│  │  ├ gemini_service.py                ← image + prompt + schema → dict (@stamina.retry)
│  │  └ errors.py                        ← OcrApiError(InfraError), OcrExtractionError(UserError)
│  │
│  ├ middleware/
│  │  ├ __init__.py                      ← get_global_middleware() → [Error, Logging, Lang]
│  │  │
│  │  ├ dispatcher/                      ← dp.update.outer_middleware — ВСЕ updates проходят
│  │  │  ├ error_handler.py              ← TelegramErrorMiddleware — logger.exception, Sentry captures
│  │  │  ├ logging_context.py            ← LoggingContextMiddleware (structlog contextvars)
│  │  │  └ lang.py                       ← LangMiddleware(supported, default) — ContextVar per user
│  │  │
│  │  ├ feature/                         ← router.middleware / outer_middleware — после фильтров роутера
│  │  │  ├ topic_access.py               ← TopicAccessMiddleware(group_id, thread_id, roles) — outer
│  │  │  └ manager_access.py             ← ManagerAccessMiddleware(texts, roles) — inner (после F.chat.type)
│  │  │
│  │  └ dialog/                          ← dialog.message.outer_middleware — на sub-router
│  │     └ content_filter.py             ← ContentFilterMiddleware(rules) — блокирует мусор
│  │
│  ├ models/
│  │  ├ manager.py                       ← Manager(BaseModel, frozen) — public.managers
│  │  └ enums.py                         ← ManagerRole (owner, manager, operator)
│  │
│  ├ repositories/
│  │  ├ protocols.py                     ← ManagerAuthChecker, ManagerRoleReader, etc.
│  │  └ manager_repo.py                  ← ManagerRepository (public schema, @stamina.retry)
│  │
│  └ providers/
│     ├ __init__.py                      ← get_libs_providers() → [Infra, Manager]
│     ├ infra.py                         ← APP scope: Settings, Supabase, Bot, Redis
│     └ manager.py                       ← REQUEST: ManagerRepo → AnyOf[Repo, Protocols...]
│
├ call_bot/                              ← домен: обзвон контактов (см. .claude/rules/project-structure.md)
│
├ visa_bot/                              ← домен: визовый трекер
│  ├ __init__.py
│  ├ errors.py                           ← VisaBotError(BaseAppError) — domain errors
│  ├ country_config.py                   ← CountryConfig + UA/MD/UZ конфиги
│  │
│  ├ common/
│  │  ├ constants.py                     ← DB_SCHEMA = "visa_bot"
│  │  └ date_utils.py                    ← parse_date, format_date_ru, today_for_country
│  │
│  ├ models/
│  │  ├ enums.py                         ← Country, GirlStatus, ExtensionType, StaySource
│  │  ├ girl.py                          ← Girl(BaseModel, frozen)
│  │  ├ passport.py                      ← Passport(BaseModel, frozen)
│  │  ├ stay.py                          ← Stay(BaseModel, frozen)
│  │  ├ extension.py                     ← Extension(BaseModel, frozen)
│  │  ├ program.py                       ← Program(BaseModel, frozen)
│  │  └ ocr.py                           ← PassportOcrResult, StampOcrResult (frozen dataclass)
│  │
│  ├ repositories/
│  │  ├ protocols.py                     ← GirlReader, GirlWriter, PassportReader, etc. (ISP)
│  │  ├ girl_repo.py                     ← GirlRepository (visa_bot schema, @stamina.retry)
│  │  ├ passport_repo.py
│  │  ├ stay_repo.py
│  │  ├ extension_repo.py
│  │  └ program_repo.py
│  │
│  ├ services/
│  │  ├ protocols.py                     ← PassportRecognizer, StampRecognizer, VisaCalculator, CardRenderer
│  │  ├ visa_calculator.py               ← VisaCalculator — sliding_window / fixed_program
│  │  ├ passport_ocr.py                  ← промпт + PassportOcrResult (полный: ФИО + номер + даты)
│  │  ├ stamp_ocr.py                     ← промпт + StampOcrResult (страна + дата + direction)
│  │  ├ alert_service.py                 ← AlertService — daily alerts per girl
│  │  └ card_builder.py                  ← CardBuilder — collect data + format card text
│  │
│  ├ providers/
│  │  ├ __init__.py                      ← get_visa_providers() auto-discovery
│  │  ├ girl.py, passport.py, stay.py, extension.py, program.py
│  │  └ ocr.py
│  │
│  ├ features/
│  │  ├ __init__.py                      ← auto_discover() → list[Router]
│  │  └ topic/                           ← единственная фича — топик визового трекера
│  │     ├ __init__.py                   ← setup() + TopicAccessMiddleware(visa settings)
│  │     ├ callbacks.py                  ← TopicMenuCallback, CardActionCallback
│  │     ├ keyboards.py                  ← card_keyboard(girl_id, config)
│  │     ├ menu.py                       ← build_menu_keyboard(), MENU_ITEMS
│  │     ├ provide_menu.py
│  │     ├ states.py                     ← TopicSG (waiting_passport_photo, waiting_date, etc.)
│  │     ├ templates/                    ← per-handler templates (Russian, через _t для расширяемости)
│  │     └ handlers/
│  │        ├ __init__.py                ← register_all()
│  │        ├ add_girl.py                ← фото паспорта → OCR → создание девушки
│  │        ├ girl_list.py               ← список девушек с пагинацией
│  │        ├ girl_card.py               ← карточка девушки (edit_or_send)
│  │        ├ upload_stamps.py           ← фото штампов → OCR → stays
│  │        ├ manual_dates.py            ← ручной ввод дат (кнопки по странам)
│  │        ├ pregnancy/                 ← папка: большой флоу (7 шагов "Родила")
│  │        │  ├ __init__.py             ← create_router()
│  │        │  ├ enter_days.py           ← ввод/обновление дней беременности
│  │        │  ├ born.py                 ← 7-шаговый флоу Родила (дата, кесарево, телефоны, can_return)
│  │        │  └ miscarriage.py          ← срыв + подтверждение
│  │        ├ calc_date.py               ← расчёт на указанную дату
│  │        ├ archive.py                 ← завершение программы (🏁)
│  │        └ clear.py                   ← очистка чата + FSM
│  │        # Правило: если хендлер > 150 строк — разбить на папку (как pregnancy/)
│  │
│  ├ templates/
│  │  └ bot_description.py               ← описание visa-bot (setup_bot_info)
│  │
│  └ workers/
│     ├ scheduler.py                     ← asyncio.create_task + while True + _safe_run
│     ├ dedup.py                         ← Redis was_sent/mark_sent TTL 24h
│     └ tasks/
│        └ daily_digest.py               ← ежедневная проверка алертов
│
├ db/
│  └ migrations/
│     ├ libs/                            ← public.managers (общая таблица)
│     ├ call_bot/                        ← call_bot schema + contacts
│     └ visa_bot/                        ← visa_bot schema + girls, passports, stays, extensions, programs
│
└ tests/
   ├ conftest.py                         ← общие fixtures (env, stamina, supabase, cleanup)
   ├ strategies.py                       ← Hypothesis strategies
   ├ mock_server/                        ← FakeTelegramServer + UpdateBuilder + ChatState
   ├ libs/                               ← тесты libs/ (middleware, models, repos, ocr, providers)
   ├ call_bot/                           ← тесты call_bot/ (см. project-structure.md)
   └ visa_bot/                           ← тесты visa_bot/
      ├ conftest.py                      ← create_test_girl
      ├ features/, models/, repositories/, services/
      └ scenarios/                       ← multi-step E2E tests
```

---

## 3. Что в libs (общее)

Перенос из call_bot в libs УЖЕ СДЕЛАН (Phase 48). libs содержит: config, logging, i18n, errors, middleware (Error, Logging, Lang, TopicAccess, ManagerAccess, ContentFilter), models (Manager, ManagerRole), repositories (ManagerRepository), providers (Infra, Manager), common (schedule_delete, message_tracker), ocr (GeminiService, TextractService).

visa_bot импортирует из libs по тем же правилам что и call_bot. Детали libs — см. `.claude/rules/project-structure.md`.

---

## 4. Правила нейминга

Все имена на английском, но чтобы русскоязычному разработчику было понятно что за файл.

### Папки

| Папка | Что внутри | Русское описание |
|-------|-----------|-----------------|
| `models/` | Pydantic модели (Girl, Stay, Passport) | Описание данных из БД |
| `repositories/` | Запросы к Supabase (`girl_repo.py`) | Чтение/запись в БД |
| `services/` | Бизнес-логика (`visa_calculator.py`) | Расчёты, OCR, алерты |
| `providers/` | Dishka DI (`infra.py`, `girl.py`) | Связывание зависимостей |
| `middleware/` | Глобальные middleware | Обработка ДО хендлера |
| `features/` | Фичи по контексту (`topic/`) | Хендлеры + настройка middleware |
| `workers/` | Фоновые задачи (scheduler, dedup) | Алерты, дайджесты |
| `utils/` | Утилиты (`message.py`, `image.py`) | Вспомогательные функции |
| `common/` | Общий код (`date_utils.py`, `constants.py`) | Разделяемый код |
| `templates/` | Тексты бота (`bot_description.py`) | UI строки |

### Файлы visa_bot

| Файл | Что делает |
|------|-----------|
| `girl_repo.py` | `get_by_id()`, `create()`, `update_country()` |
| `visa_calculator.py` | `calculate() → CalcResult` |
| `gemini_service.py` | AI распознавание фото |
| `textract_service.py` | AWS OCR фото (альтернатива Gemini) |
| `ocr_service.py` | Пайплайн: скачать → обработать → AI → результат |
| `country_config.py` | `UA_CONFIG`, `MD_CONFIG`, `UZ_CONFIG` |
| `girl_context.py` | Middleware: загрузить girl из Redis → `data["girl"]` |
| `callbacks.py` | `TopicMenuCallback`, `CardActionCallback` |
| `keyboards.py` | `card_keyboard(girl_id, config)` |
| `states.py` | `TopicSG.waiting_passport_photo` |
| `templates.py` | Все тексты фичи |
| `message_tracker.py` | `track()`, `clear_all()` |
| `dedup.py` | `was_sent()`, `mark_sent()` |
| `image.py` | `preprocess_image()` — EXIF, deskew, contrast |
| `message.py` | `edit_or_send()`, `delete_user_message()` |

### Хендлеры visa_bot — имя = что делает менеджер

| Файл | Действие |
|------|---------|
| `add_girl.py` | Добавляет девушку (фото паспорта) |
| `girl_list.py` | Смотрит список девушек |
| `girl_card.py` | Открывает карточку девушки |
| `upload_stamps.py` | Загружает фото штампов |
| `manual_dates.py` | Вводит даты вручную |
| `pregnancy.py` | Вводит данные беременности |
| `calc_date.py` | Считает дни на дату |
| `archive.py` | Завершает программу |
| `clear.py` | Чистит чат |

---

## 5. Правило шаблонов

**Зачем:** Все тексты бота в одном месте на feature. Поменять текст = открыть один файл. Хендлеры не содержат строк.

**Правило:** Каждая фича имеет свой `templates/` dir с per-handler template files:
- `visa_bot/features/topic/templates/` — per-handler templates (add_girl, girl_card, etc.)
- `visa_bot/templates/bot_description.py` — описание бота (setup_bot_info)

**visa_bot шаблоны — русский, через `_t()` для расширяемости:**

```python
# visa_bot/features/topic/templates/add_girl.py

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class AddGirlTemplates:
    @staticmethod
    def ask_passport() -> str:
        return _t(
            ru="📸 Отправьте фото загранпаспорта",
            uz="📸 Отправьте фото загранпаспорта",  # пока русский, потом заменим
        )

    @staticmethod
    def processing() -> str:
        return _t(ru="⏳ Обрабатываю...", uz="⏳ Обрабатываю...")
```
