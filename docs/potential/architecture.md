> ⚠️ **OUTDATED — pending S14–S18 rewrite (session 2026-05-04).**
>
> This spec describes pre-S14 behavior and is **NOT a source of truth for the upcoming card/list/flow overhaul**. The authoritative design lives in:
> - `docs/plans/2026-05-02-phase-s14-design.md` §7.7 — 16 правил (header, track-lines, icons, finalization paths, sub-card layout)
> - `docs/plans/2026-05-02-phase-s15-design.md` — donor verdict (sur+donor program, 2-й врач)
> - `docs/plans/2026-05-04-phase-s16-design.md` — ДИФ + Финал (Track D)
> - `docs/plans/2026-05-04-phase-s17-design.md` — preconfirm UX (архив + обзвон)
> - `docs/plans/2026-05-04-phase-s18-design.md` — list view overhaul
> - `.claude/rules/development-plan.md` Phase entries — high-level pointers + 22 numbered rules
>
> This file is updated AFTER each phase implementation per `.claude/rules/development-plan.md §1.1`. Until then — read the design docs, not this file.

---

# Архитектура воронки "Потенциальные"

Архитектурная спека для имплементации. Дополняет бизнес-спеки (`potential-pipeline.md`, `main-card.md`, `potential-list-ui.md`, `analyses-flow.md`, `period-flow.md`, `other-flow.md`, `archive-flow.md`, `callback-flow.md`, `final-flow.md`, `history.md`, `db-schema.md`).

> Это **спека архитектуры**, не план имплементации. Какие слои, где что лежит, какие паттерны. План с TDD-шагами будет в `docs/plans/` после согласования этой спеки.

**Phase S13 (2026-05-02) — применено:** payload-схема LLM-событий канонизирована — ключи строго `short_ru/short_uz/full_ru/full_uz` (legacy `reason_*`/`description_*`/`doctor_*`/`added_description_*` удалены отовсюду — services + Protocol params + читатели в `track_state/`). Render-слой главной карточки + 5 mode-баннеров + 2 sub-cards (sub-treatment, sub-other) добавили `<blockquote expandable>{full_*}</blockquote>` accordion после track-line. LLM-сбои классифицируются на 3 категории (`NormalizedResult.error_category` + `SaveContext.error_category`) с UI-баннерами. Compound-flow SAVE рендерит главную карточку. Унифицированный `flow_prompt_text_input` (`«Введите текст…»`) для всех 12 text-input-flows.

---

## 0. Двуязычие UI (MANDATORY для всех фаз S1b-S7)

**Правило:** любой UI-текст, который видит trainee, обязан быть билингвальным `ru/uz` через `libs.i18n._t(ru, uz)`. Язык выбирается автоматически из `_lang_var` ContextVar, которую устанавливает `LangMiddleware` по `event.from_user.language_code` (default `ru`).

**К билингвальным UI-текстам относятся:**
- Имена топиков (`createForumTopic(name=...)`) — выбор языка на момент создания топика
- Тексты сообщений (headers, body, placeholders, confirmations, error popups)
- Тексты кнопок (inline + reply)
- Заголовки сабкард и шагов флоу
- Динамические подсказки (hints per `HintTable` в templates)
- Попапы для disabled-кнопок (§3.11 `popup_if`)
- Auto-criteria в `PreconfirmTextInputFlow` (`Suggestion.label`)

**Что НЕ билингва:**
- Имена event_type / reason_code / FilterCategory (persisted в БД/Redis — stability rule PM-1)
- Log event names (snake_case, машинно-читаемые)
- Exception messages (идут в логи, не показываются пользователю)
- Комментарии в коде и docstrings
- Русские энум-values уже существующих типов (City, BloodType) — для них есть `_city_display()`/`_blood_type_display()` helpers в `libs/i18n.py`

**Паттерн в коде:**

```python
from dataclasses import dataclass
from libs.i18n import _t

@dataclass(frozen=True, slots=True)
class PeriodTemplates:
    @staticmethod
    def waiting_header() -> str:
        return _t(
            ru="⏳ Ждём месячные",
            uz="⏳ Oylik kutyapmiz",
        )
```

**Константы/топик-имена** — helper функция, которая вызывает `_t(...)`:

```python
# potential/common/constants.py
TOPIC_TITLE_RU: Final[str] = "⭐ Потенциальные"
TOPIC_TITLE_UZ: Final[str] = "⭐ Potensial"

def topic_title() -> str:
    return _t(ru=TOPIC_TITLE_RU, uz=TOPIC_TITLE_UZ)
```

**Где LLM сохраняет обе версии сразу** (см. §3.12) — reason_ru + reason_uz в `candidate_events.payload`, отдельный render-слой не нужен: `payload[f"reason_{_lang_var.get()}"]`.

**Где делается перевод enum-значений** (City "Ташкент" → "Toshkent", BloodType) — уже готовые хелперы `_city_display()`/`_blood_type_display()` в `libs/i18n.py`. Используем их в рендере карточек.

**Тесты:** каждый UI-templates файл обязан иметь минимум один тест, который проверяет узбекскую версию через `_lang_var.set("uz")`:

```python
async def test_header_uses_uzbek_when_lang_is_uz() -> None:
    from libs.i18n import _lang_var
    token = _lang_var.set("uz")
    try:
        assert "Oylik kutyapmiz" in PeriodTemplates.waiting_header()
    finally:
        _lang_var.reset(token)
```

**Правило completion фазы:** фаза не считается завершённой пока `grep "Потенциал\|Обзвон\|Ждём\|кнопка\|выбери\|нажми\|отмени" potential/ --include="*.py" | grep -v _t` не даёт 0 результатов (кроме test-файлов и constants).

---

## 1. Размещение в структуре проекта — верхнеуровневый пакет `potential/`

Воронка живёт **рядом** с `call_bot/` и `visa_bot/`, а не внутри `call_bot/features/`. Обоснование:

- **Размер:** 12 FSM+LLM флоу + 9 календарей + 3 трека + список + карта + 20+ типов событий = крупнейший business domain в проекте
- **Свой event store:** таблица `candidate_events` (append-only) — отдельная модель данных, не часть контактов
- **Свой топик:** Private Chat Topic "⭐ Потенциальные" — отдельный от топика "Обзвон"
- **Свой /start, свой Redis namespace, свой набор FSM** — самодостаточный domain
- **Не засоряет call_bot/** — если бы potential жил в `call_bot/features/potential/`, пришлось бы либо создавать подструктуру `call_bot/features/potential/models|repositories|services/` (ломая соглашение где models/ лежит в корне пакета), либо добавлять potential-файлы в `call_bot/services/` и `call_bot/repositories/` удваивая объём этих папок
- **Логическое соседство с `visa_bot/`:** оба — отдельные business domain'ы в одном проекте; `call_bot/` не расширяется, а остаётся своим domain'ом (обзвон)

Зависимости однонаправленные:

```
potential/  →  call_bot/  (импортирует Contact, ContactByIdReader)
potential/  →  libs/      (middleware, flows, models, providers)
call_bot/   ✗  potential/ (никогда не импортирует обратно)
visa_bot/   ✗  potential/ (не связаны)
```

---

## 2. Полное дерево файлов и папок

### 2.1 Новый пакет `potential/`

```
potential/
  __init__.py
  errors.py                              # PotentialError(BaseAppError) + domain errors
                                         # (EventNotFoundError, TopicCreationError, LLMApiError, ...)
  common/
    __init__.py
    constants.py                         # PAGE_SIZE=10, TOPIC_TITLE, category keys, FILTER_NAMES

  models/
    __init__.py
    enums.py                             # EventType(StrEnum) — 20+ типов событий
                                         # TrackKind(StrEnum) — "A" / "B" / "C"
                                         # TrackStateKind(StrEnum) — "empty" / "waiting" / "active" / "closed"
                                         # FilterCategory(StrEnum) — 10 категорий фильтра
                                         # ReasonCode(StrEnum) — позитивные + негативные коды
                                         # FinalStatus(StrEnum) — "joined" / "rejected" / "not_joined"
    candidate_event.py                   # CandidateEvent (Pydantic, frozen) — строка candidate_events
    track_state.py                       # PeriodTrackState / AnalysisTrackState / OtherTrackState
                                         # (frozen dataclass slots=True) — результат compute_track_*
    candidate_row.py                     # CandidateRow (frozen dc) — данные для одной строки списка
                                         # (id, name, track_a_state, track_b_state, track_c_state, final_status)
    list_page.py                         # ListPageData (frozen dc) — rows + pagination + counts per category
    history_entry.py                     # HistoryEntry (frozen dc) — запись для render_history

  repositories/
    __init__.py
    protocols.py                         # EventReader / EventWriter / EventBulkReader (ISP)
                                         # — ContactPotentialReader (список по assigned_to с pagination)
                                         # — ContactStatusWriter (move_to_trash / set_in_program)
    candidate_events_repo.py             # CandidateEventsRepository(Pool) — generic API:
                                         #   append(event) -> int                   # один INSERT
                                         #   append_many(events) -> list[int]       # транзакционная пачка
                                         #   get_for_contact(cid) -> list[Event]
                                         #   get_batch_for_contacts(ids) -> dict[cid, list[Event]]
                                         #   get_counts_by_category(tid) -> dict[FilterCategory, int]
                                         # Бизнес-типизация событий — в service-слое (строит CandidateEvent,
                                         # вызывает append). Repo не знает доменов.
                                         # Мульти-event + UPDATE contacts — в ContactRepository (§3.7).
    redis_potential_session.py           # RedisPotentialSession(Redis) — единственный источник
                                         # UI-состояния trainee в топике ⭐ Потенциальные.
                                         # Ключ: pot:session:{tid} (Redis Hash)
                                         # Поля:
                                         #   thread_id         — ID топика в DM trainee (создаётся динамически)
                                         #   msg_id            — ID рабочего сообщения (списка/карточки)
                                         #   page              — текущая страница списка
                                         #   filter            — активная категория фильтра (или NULL)
                                         #   opened_contact_id — какая девушка сейчас открыта (NULL если список)
                                         # TTL: 30 дней, обновляется через EXPIRE при каждом write
                                         # (неактивные trainee очищаются автоматически).
                                         # НЕ дублируется в БД (managers). Подробно — §6.9.

  services/
    __init__.py
    protocols.py                         # ListPageFetcher / TopicManager / LLMNormalizer
                                         # EventAppender (append + invalidate caches)
    track_state/                         # Event sourcing: чистые функции, без классов
      __init__.py
      period.py                          # def compute_track_a(events: list[CandidateEvent], *, now) -> PeriodTrackState
      analysis.py                        # def compute_track_b(events, *, now) -> AnalysisTrackState
      other.py                           # def compute_track_c(events, *, now) -> OtherTrackState
    list_service.py                      # ListPageService
                                         # fetch_page(tid, filter, page) -> ListPageData
                                         # счётчики категорий + отфильтрованная страница
    topic_service.py                     # PotentialTopicService
                                         # ensure_topic(tid) -> thread_id (createForumTopic если нет)
                                         # hide_if_empty(tid) -> None (editForumTopic hidden=True)
                                         # delete_work_message(tid) -> None
    llm_normalizer.py                    # LLMNormalizer — httpx client, нормализация + перевод
                                         # async normalize(text, *, target_lang) -> NormalizedResult

  providers/
    __init__.py                          # get_all_providers() — auto-discovery
    candidate_events.py                  # REQUEST: CandidateEventsRepository → EventReader/Writer/BulkReader
    contact_potential.py                 # REQUEST: ContactPotentialReader (тонкий reader поверх Pool)
    list_service.py                      # REQUEST: ListPageService (6 deps)
    potential_session.py                 # APP: RedisPotentialSession (разделяет Redis с call_bot)
    topic_service.py                     # REQUEST: PotentialTopicService (Bot + RedisPotentialSession)
    track_state.py                       # REQUEST: 3 computer-wrapper'а (если нужно DI через Protocol
                                         # — либо handlers вызывают чистые функции напрямую без Protocol)
    llm_normalizer.py                    # APP: LLMNormalizer (httpx.AsyncClient + settings)

  features/
    __init__.py                          # auto_discover() → [potential_pipeline]
    potential_pipeline/
      __init__.py                        # setup() → Router + ManagerAccessMW + ContentFilterMW
                                         # + thread filter + sub-router инклюды
      callbacks.py                       # 4 CallbackData-класса по UI-экранам:
                                         # PotListPage / PotListOpen (список)
                                         # PotFilter (меню фильтра)
                                         # PotCard (главная карточка — contact_id в FSM data, не в callback)
                                         # PotFlow (шаги FSM+LLM флоу)
                                         # + StrEnum'ы: ListAction, FilterCategory, CardAction, FlowStep
                                         # Детали и обоснование — §3.6 Callback data design
      states.py                          # FSM groups — по одной на flow конструктор
                                         # 12 StatesGroup для text-input + 9 для date-picker + меню фильтра
                                         # + CardSG.viewing — контекст открытой карточки (хранит contact_id в state data)
      render/
        __init__.py
        list_view.py                     # render_list(tid, page_data) — 10 строк + клавиатура
        filter_view.py                   # render_filter_menu(tid, page_data) — меню с 10 кнопками
        main_card.py                     # render_main_card(tid, contact_id, events)
                                         # собирает 5 режимов по состоянию треков
        sub_card.py                      # render_sub_card(tid, contact_id, track_kind, events)
                                         # саб-карточка конкретного трека
        history_view.py                  # render_history(tid, contact_id) — с разделителями сессий
      handlers/
        __init__.py                      # register_all(router) — include всех sub-router'ов
        start.py                         # /start в топике потенциальных
        list.py                          # пагинация + [N] → открытие карточки
        filter_menu.py                   # [🎯 Фильтр] + выбор категории + применение
        main_card.py                     # 8 кнопок главной + навигация к режимам 3/4/5
        period_flow.py                   # трек А — конфигурирует TextInputFlow + DatePickerFlow инстансы
        analyses_flow.py                 # трек Б — то же
        other_flow.py                    # трек C
        archive_flow.py                  # 3 варианта архивации
        callback_flow.py                 # возврат в обзвон
        final_flow.py                    # финал (попала / не попала)
        history_view.py                  # [📜 История] → render_history
      templates/
        __init__.py                      # re-exports
        list_templates.py                # заголовок, строки, nav кнопки, счётчики
        filter_templates.py              # названия категорий, "Сбросить", "Назад"
        main_card_templates.py           # шапка, 5 режимов, 8 кнопок, попапы
        period_templates.py              # тексты трека А (prompts, confirms)
        analyses_templates.py            # тексты трека Б
        other_templates.py               # тексты трека C
        archive_templates.py
        callback_templates.py
        final_templates.py
        history_templates.py             # разделители сессий, форматы записей
```

### 2.2 Новое в `libs/` — универсальные конструкторы

```
libs/flows/                              # UI-конструкторы, переиспользуются из любого бота
  __init__.py
  text_input_llm.py                      # TextInputWithLLMFlow — 12 инстансов в potential
  date_picker.py                         # DatePickerFlow — 9 инстансов в potential

libs/common/topics.py                    # helpers для Private Chat Topics:
                                         # create_private_topic(bot, chat_id, name, icon?) -> int
                                         # hide_topic(bot, chat_id, thread_id) -> None
                                         # delete_topic(bot, chat_id, thread_id) -> None
                                         # (НЕ новый пакет, кладу в существующий libs/common/)
```

### 2.3 БД миграция

```
db/migrations/potential/
  001_init.sql                           # таблицы:
                                         # - candidate_events (append-only event store)
                                         # - contacts_trash (уже могла быть, проверить)
                                         # (двуязычность хранится в payload.reason_ru + reason_uz)
                                         # индексы: idx_events_contact, idx_events_contact_created,
                                         # idx_events_type, idx_events_contact_type_desc
                                         # RPC: append_candidate_event (если нужна транзакционность)
```

### 2.4 Изменение runner'а миграций — `db/migrate.py`

Сейчас сканирует только `db/migrations/call_bot/`. Дополняем:

```python
# было:
MIGRATIONS_DIR = Path("db/migrations/call_bot")

# станет:
MIGRATION_NAMESPACES = {
    "call_bot": Path("db/migrations/call_bot"),
    "potential": Path("db/migrations/potential"),
}
# applied_migrations PK = (namespace, filename)
```

Изменения ~20-30 строк. Таблица `applied_migrations` получает колонку `namespace` (`text not null`), PK меняется на `(namespace, filename)`. Существующие строки заполняются `namespace='call_bot'` в миграции.

### 2.5 Тесты (зеркало `potential/`)

```
tests/potential/
  conftest.py                            # PotentialMockHolder, _PotentialTestProvider
  models/                                # enum + model тесты
  repositories/
    test_candidate_events_repo.py        # pytestmark = pytest.mark.xdist_group("db")
    test_redis_potential_session.py
    test_contact_potential_reader.py
  services/
    track_state/                         # чистые функции — property-based tests через hypothesis
      test_period.py                     # compute_track_a + property: детерминизм, fold-инвариант
      test_analysis.py                   # compute_track_b
      test_other.py                      # compute_track_c
      test_finality.py                   # compute_finality (3 финала)
      test_card_mode.py                  # compute_card_mode (5 режимов)
    test_list_service.py
    test_topic_service.py                # mock Bot API
    test_llm_normalizer.py               # mock httpx
  providers/                             # provider protocol compliance
  features/potential_pipeline/
    conftest.py
    test_start.py
    test_list.py
    test_filter_menu.py
    test_main_card.py
    test_period_flow.py
    test_analyses_flow.py
    test_other_flow.py
    test_archive_flow.py
    test_callback_flow.py
    test_final_flow.py
    test_history_view.py
    test_templates.py
  scenarios/                             # E2E multi-step
    test_full_pipeline.py                # disposition → топик создан → трек А+Б → финал
    test_reject_to_archive.py            # Не подходит → архив
    test_callback_flow.py                # возврат в обзвон с причиной

tests/libs/flows/                        # универсальные тесты конструкторов
  test_text_input_llm.py                 # параметризованный — все 12 инстансов
  test_date_picker.py                    # параметризованный — все 9 инстансов

tests/libs/common/
  test_topics.py
```

---

## 3. Архитектурные паттерны

### 3.1 Layered Architecture (по умолчанию)

Тот же подход что в `call_bot/` и `visa_bot/`:

```
Handler (thin: parse → call service → render) → Service (business) → Repository (data)
```

Правила (из `.claude/rules/architecture.md`):
- Зависимости направлены вниз
- Handler возвращает render или callback-answer
- Service возвращает frozen dataclass
- Repository возвращает Pydantic BaseModel
- Protocol в `services/protocols.py` — интерфейсы которые handler потребляет, реализации в `services/*.py`
- `__slots__` / `dataclass(slots=True)` на всех моделях и сервисах

### 3.2 Event Sourcing + чистые функции для треков

Состояние трека **не хранится** — вычисляется из событий:

```python
# potential/services/track_state/period.py
def compute_track_a(
    events: list[CandidateEvent],
    *,
    now: date,
) -> PeriodTrackState:
    """Чистая функция: (события, текущая дата) → текущее состояние трека А.

    Фильтрует события трека А по типу, находит последнее активное,
    считает overdue относительно now, возвращает frozen dataclass.
    """
    ...
```

Почему **чистые функции, без классов:**
- Нет состояния → нет smell'ов (как в `python-design-patterns/SKILL.md` "Start with functions")
- Легко тестируются — передай события и `now`, проверь результат
- Переиспользуются: рендер списка (`list_service`) и рендер главной карточки (`render_main_card`) вызывают одну и ту же функцию
- Нет Protocol'а вокруг — import прямой
- Нельзя случайно мутировать → `frozen dataclass` на выходе

Почему **не в классе `TrackComputer(Protocol)`:**
- Classes over functions только когда нужно состояние или >2 метода — у нас ни того ни другого
- DI через Protocol даст overhead без пользы

Единственный state-pattern внутри: `match state.kind:` в рендере (см. `python-design-patterns/SKILL.md` Pattern 2 — Enum + dict dispatch).

### 3.3 Strategy + Factory для двух типов flow-конструкторов

Проблема: в `potential-pipeline.md` описан единый паттерн FSM+LLM (12 мест) и единый паттерн календаря (9 мест). Без конструктора это 12+9 = **21 копия одинакового кода**.

Решение — **Strategy через closure** (см. `python-design-patterns/SKILL.md` Pattern 1 + 6). Конструктор принимает config и возвращает готовый `Router`:

**`libs/flows/text_input_llm.py`:**

```python
@dataclass(frozen=True, slots=True)
class TextInputLLMConfig:
    """Конфиг для одной точки использования (12 штук)."""
    states_group: type[StatesGroup]       # свой FSM на каждый flow
    prompt_text: Callable[[int, int], Awaitable[str]]          # (contact_id, tid) → промпт
    confirm_text: Callable[[str, str], str]                     # (оригинал, LLM) → Шаг 2
    manual_text: str                                             # Шаг 2а
    on_save: Callable[[SaveContext], Awaitable[None]]            # сохранение → event append
    cancel_to: Callable[[CallbackQuery], Awaitable[None]]        # куда по [◀ Отмена]
    cancel_action: str                                           # PotentialAction.action для cancel callback


def create_text_input_router(
    config: TextInputLLMConfig,
    *,
    llm: LLMNormalizer,
) -> Router:
    """Возвращает Router с полным FSM+LLM циклом.

    Хендлеры:
    - on_start (callback_query с action=config.cancel_action → set FSM waiting_input)
    - on_text (FSM waiting_input → LLM normalize → Шаг 2)
    - on_save_llm (callback_query Шаг 2 [✅])
    - on_edit_manual (callback_query Шаг 2 [✏️] → FSM waiting_manual)
    - on_text_manual (FSM waiting_manual → Шаг 2б)
    - on_save_manual (callback_query Шаг 2б [✅])
    - on_cancel (callback_query [◀ Отмена] → config.cancel_to)
    """
    ...
```

Каждая точка использования (в `handlers/period_flow.py`, `analyses_flow.py` и т.д.) только **собирает конфиг и вызывает фабрику:**

```python
# handlers/analyses_flow.py — пример "Не лечилась"
def _build_not_treated_router(deps: FlowDeps) -> Router:
    return create_text_input_router(
        TextInputLLMConfig(
            states_group=NotTreatedSG,
            prompt_text=AnalysesTemplates.not_treated_prompt,
            confirm_text=AnalysesTemplates.not_treated_confirm,
            manual_text=AnalysesTemplates.not_treated_manual,
            on_save=deps.analyses_service.save_not_treated,
            cancel_to=deps.render_main_card,
            cancel_action="analyses_not_treated_start",
        ),
        llm=deps.llm,
    )
```

**`libs/flows/date_picker.py`** — аналогично, использует `aiogram-calendar` (библиотека из `pyproject.toml`):

```python
@dataclass(frozen=True, slots=True)
class DatePickerConfig:
    states_group: type[StatesGroup]
    header_text: Callable[[int, int], Awaitable[str]]           # (contact_id, tid) → заголовок
    on_selected: Callable[[date, SelectContext], Awaitable[None]]
    cancel_to: Callable[[CallbackQuery], Awaitable[None]]
    cancel_action: str

def create_date_picker_router(config: DatePickerConfig) -> Router: ...
```

**Вынос в `libs/flows/`** — потому что:
- `visa_bot/` тоже имеет места где нужен календарь (даты штампов)
- Будущие боты могут использовать
- Общий UI-паттерн, не специфичный для call_bot

### 3.4 Protocol-based Dependency Injection

По правилам `.claude/rules/dependency-injection.md`:

- **APP scope** — stateless singleton'ы: `Settings`, `Pool`, `Redis`, `Bot`, `LLMNormalizer`, `RedisPotentialSession`
- **REQUEST scope** — per-request: репозитории, сервисы (`CandidateEventsRepository`, `ListPageService`, `PotentialTopicService`)
- **ISP** — один Protocol на use-case (не `Repository` с 20 методами, а `EventReader`, `EventWriter`, `EventBulkReader`)
- **`AnyOf`** для Protocol алиасов одного объекта
- **Auto-discovery:** `potential/providers/__init__.py` сканирует подмодули (аналогично `call_bot/providers/`)

`main.py` собирает контейнер:
```python
container = make_async_container(
    *libs.providers.get_libs_providers(),
    *call_bot.providers.get_all_providers(),
    *potential.providers.get_all_providers(),
    FastapiProvider(),
)
```

### 3.5 Fire-and-forget render (as-is из call_bot)

Паттерн `fire_and_forget_render` + `_pending_renders: set[asyncio.Task]` + `add_done_callback` — переиспользуем без изменений. Применим к `render_list`, `render_main_card`, `render_sub_card`, `render_history`.

Единая функция `_edit_message` копируется из `call_bot/features/trainee/render_card.py` (или выносится в `libs/telegram/edit_message.py` — обсуждаемо). Обрабатывает:

| Ошибка | Действие |
|---|---|
| `TelegramBadRequest "message is not modified"` | `logger.debug`, return (routine no-op) |
| `TelegramNotFound` | `logger.warning`, return (user deleted message) |
| `TelegramForbiddenError` | `logger.warning`, return (bot blocked) |
| `TelegramBadRequest "TOPIC_CLOSED"` / `"TOPIC_DELETED"` / `"MESSAGE_THREAD_INVALID"` / `"THREAD_NOT_FOUND"` | `logger.warning`, **сбросить `thread_id` в Redis** (`RedisPotentialSession.clear_thread_id(tid)`), return. Следующее действие trainee → `ensure_topic` создаст новый топик |

Не делает fallback `send_message` ни в каком случае — только edit. Потерянное состояние восстанавливается через `/start` или следующее действие.

Те же ошибки ловятся **в handler'ах, создающих новые сообщения** в топик (`send_message` с `message_thread_id`) — если Telegram бросает topic-dead ошибку, handler сбрасывает `thread_id` и вызывает `ensure_topic` сразу (этот путь — send, не edit, поэтому может пересоздать).

### 3.6 Callback data design — 4 класса по UI-экранам + `contact_id` в FSM

Telegram ограничивает `callback_data` жёстким лимитом **64 UTF-8 байта** на кнопку (`BUTTON_DATA_INVALID` если превысить). Один "fat" класс с 5–6 полями (`action`, `contact_id`, `value`, `page`, `filter`, `date`) ломается на реальных данных: `"pot:analyses_not_treated_start:1234567890:some_value:3:wants_period:2026-04-30"` = 78 байт → `ValueError` при `.pack()` в проде.

Правильное решение — **4 узких класса** по UI-экранам + хранение `contact_id` в FSM data (стандартный паттерн aiogram "partial CallbackData, rest in FSM"):

```python
# potential/features/potential_pipeline/callbacks.py
from enum import StrEnum
from aiogram.filters.callback_data import CallbackData

# ===== СПИСОК =====

class PotListPage(CallbackData, prefix="list_page"):
    """Клик по кнопке пагинации в списке."""
    page: int

class PotListOpen(CallbackData, prefix="list_open"):
    """Клик по [N] — открыть карточку контакта."""
    contact_id: int

# ===== МЕНЮ ФИЛЬТРА =====

class FilterCategory(StrEnum):
    TODAY = "today"
    OVERDUE = "overdue"
    WAITING_PERIOD = "waiting_period"
    COKE = "coke"
    ANALYSES = "analyses"
    OTHER = "other"
    NEW = "new"
    IDLE = "idle"
    REJECTED = "rejected"
    NOT_JOINED = "not_joined"
    RESET = "reset"

class PotFilter(CallbackData, prefix="filter"):
    """Выбор категории в меню фильтра."""
    category: FilterCategory

# ===== ГЛАВНАЯ КАРТОЧКА (8 кнопок) =====

class CardAction(StrEnum):
    PERIOD = "period"                    # [⏳ Месячные] трек А
    ANALYSES = "analyses"                # [🧪 Анализы] трек Б
    OTHER = "other"                      # [💭 Другое] трек C
    FINAL = "final"                      # [🏁 Финал]
    HISTORY = "history"                  # [📜 История]
    RETURN_TO_QUEUE = "return_to_queue"  # [↩️ В обзвон] — не "callback", чтобы не путать с callback_query
    ARCHIVE = "archive"                  # [🗑 В архив]
    BACK_TO_LIST = "back_to_list"        # [◀ К списку]

class PotCard(CallbackData, prefix="card"):
    """Клик по кнопке карточки. contact_id читается из FSM data, не из callback."""
    action: CardAction

# ===== ШАГИ FSM+LLM ФЛОУ =====

class FlowStep(StrEnum):
    SAVE_LLM = "save_llm"                # ✅ Сохранить (LLM-версия, шаг 2)
    EDIT_MANUAL = "edit_manual"          # ✏️ Исправить → шаг 2а
    SAVE_MANUAL = "save_manual"          # ✅ Сохранить (ручной текст, шаг 2б)
    CANCEL = "cancel"                    # ◀ Отмена

class PotFlow(CallbackData, prefix="flow"):
    """Кнопка внутри FSM+LLM флоу. flow_type и contact_id в FSM data."""
    step: FlowStep
```

**Контракт `contact_id` в FSM:**

При открытии карточки handler обязан положить `contact_id` в FSM data и установить `CardSG.viewing`:

```python
@router.callback_query(PotListOpen.filter())
async def on_open_contact(callback, callback_data: PotListOpen, state: FSMContext):
    await state.update_data(contact_id=callback_data.contact_id)
    await state.set_state(CardSG.viewing)
    await render_main_card(callback.bot, callback.from_user.id, callback_data.contact_id)
```

Все последующие handler'ы карточки и флоу читают `contact_id` из state data — один источник истины, невозможно случайно адресовать чужой контакт.

**Размеры (проверка на границу):**

| Callback | Пример `.pack()` | Байт |
|---|---|---|
| `PotListPage(page=5)` | `list_page:5` | 11 |
| `PotListOpen(contact_id=9_999_999_999)` | `list_open:9999999999` | 20 |
| `PotFilter(category=WAITING_PERIOD)` | `filter:waiting_period` | 21 |
| `PotCard(action=RETURN_TO_QUEUE)` | `card:return_to_queue` | 20 |
| `PotFlow(step=SAVE_MANUAL)` | `flow:save_manual` | 16 |

Максимум ~21 байт, лимит 64 — запас **более чем в 2 раза**.

**Правило:** каждый класс `CallbackData` обязан иметь параметризованный тест на 64-байтовую границу с реальными максимальными значениями (`callback-data.md` → "Validation tests"):

```python
# tests/potential/features/potential_pipeline/test_callbacks.py
@pytest.mark.parametrize("cb,desc", [
    (PotListOpen(contact_id=9_999_999_999_999_999), "worst-case contact_id"),
    (PotFilter(category=FilterCategory.WAITING_PERIOD), "longest filter category"),
    (PotCard(action=CardAction.RETURN_TO_QUEUE), "longest card action"),
    (PotFlow(step=FlowStep.SAVE_MANUAL), "longest flow step"),
])
def test_callback_fits_in_64_bytes(cb, desc):
    packed = cb.pack()
    assert len(packed.encode("utf-8")) <= 64, f"{desc}: {len(packed.encode())} bytes in {packed!r}"
```

### 3.7 Transactional writes — атомарность multi-step действий

Правило: **одно действие trainee, требующее ≥ 2 записи в БД → оборачивается в asyncpg-транзакцию**. Без транзакции падение между записями оставит контакт в сломанном состоянии (событие закрытия без события открытия, event без UPDATE contacts, и т.д.).

**6 multi-step действий (из спек):**

| Кнопка / флоу | Записи в БД |
|---|---|
| **Disposition `wants_program`/`thinking`/`manually_added` → попадание в воронку** (auto в call_bot disposition service / webapp contact create) | `added_to_pipeline` event + `UPDATE contacts SET pipeline_added_at=$at, assigned_to=$tid, status='hot'\|'warm'`. Если контакт уже был в воронке раньше (повторное попадание) — `pipeline_added_at` **перезаписывается** новой датой (список сортируется по актуальному попаданию) |
| `[💊 Пьёт коки]` (period-flow) | `action_completed(period_started)` + `action_scheduled(coke_course)` |
| `[✅ Попала в программу]` (final-flow) | `contact_joined_program` event + `UPDATE contacts SET status='in_program', in_program_at=$now` |
| `[🗑 В архив]` (archive-flow) | `contact_archived` event + `UPDATE contacts SET archived_at=$now` + RPC `move_to_trash(contact_id)` |
| `[↩️ В обзвон]` (callback-flow) | `contact_returned_to_queue` event + `UPDATE contacts SET status=HOT/WARM, assigned_to=NULL, available_from=$now+30`. `pipeline_added_at` **не трогаем** (остаточное значение, контакт больше не в списке Потенциальных) |
| `[🔴 Не подходит]` (analyses-flow) | `contact_rejected` event + `UPDATE contacts SET rejected_at=$now` |

**Одно-step действия** (`action_scheduled` при назначении, одиночный `action_cancelled`, одиночный `action_extended`) — транзакция не нужна, один INSERT атомарен сам по себе.

**Паттерн — транзакция в репо-методе:**

```python
class ContactRepository:
    async def join_program(
        self, contact_id: int,
        coke_event_id: int, analysis_event_id: int,
        *, at: datetime,
    ) -> None:
        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                """INSERT INTO call_bot.candidate_events
                   (contact_id, event_type, payload, created_at, created_by)
                   VALUES ($1, 'contact_joined_program', $2, $3, $4)""",
                contact_id, _build_payload(...), at, trainee_tg_id,
            )
            await conn.execute(
                """UPDATE call_bot.contacts
                   SET status = 'in_program', in_program_at = $1
                   WHERE id = $2""",
                at, contact_id,
            )
        # exit без exception → COMMIT автоматически
        # exit с exception → ROLLBACK автоматически
```

**Где живёт — в `ContactRepository`** (не в `CandidateEventsRepository`), потому что метод одновременно пишет в `candidate_events` и `contacts`. Имена методов соответствуют бизнес-действиям:
- `ContactRepository.join_program(contact_id, coke_event_id, analysis_event_id, *, at)`
- `ContactRepository.archive(contact_id, reason_code, reason, lang, normalized_by_llm, *, at)` — включает RPC `move_to_trash`
- `ContactRepository.return_to_queue(contact_id, reason_code, reason, previous_event_id, *, at, available_from, status)`
- `ContactRepository.reject(contact_id, reason, lang, normalized_by_llm, *, at)`

Исключение — `[💊 Пьёт коки]` пишет только в `candidate_events` (оба события в одну таблицу), поэтому метод живёт в `CandidateEventsRepository`:
- `CandidateEventsRepository.complete_and_schedule(contact_id, completed_payload, scheduled_payload, *, at, created_by)`

**Service layer не знает про транзакции** — вызывает один метод репо и доверяет атомарности. Это `layer-contracts.md` → "Repository = data access only, transactions are a DB concern".

**Error handling:** если транзакция откатилась из-за exception → пробрасываем наверх, handler показывает trainee "Ошибка, попробуй ещё раз" через `callback.answer(show_alert=True)`. Никакого частичного состояния.

### 3.8 Timezone — бизнес-время `Asia/Tashkent`

Сервер работает в UTC (AWS eu-central-1). Бизнес в Узбекистане (`Asia/Tashkent`, UTC+5). Разница 5 часов — в окне **с 19:00 UTC до полуночи UTC** серверная дата отстаёт от ташкентской на 1 день. Все date-вычисления (`today - expected_date`, динамические подсказки, счётчики "осталось N дней") должны использовать **бизнес-время**, не серверное, иначе подсказки врут на день.

**Одна константа + одна функция:**

```python
# libs/common/time.py
from datetime import date, datetime
from zoneinfo import ZoneInfo

BUSINESS_TZ = ZoneInfo("Asia/Tashkent")

def business_today() -> date:
    """Текущая дата в бизнес-часовом поясе (Asia/Tashkent, UTC+5).
    Использовать везде где считаем дни: compute_track_*, динамические подсказки,
    дефолтный месяц в календаре, авто-критерии архива по возрасту."""
    return datetime.now(BUSINESS_TZ).date()
```

**Где используется:**
- `compute_track_a/b/c(events, *, now: date)` — caller передаёт `business_today()`
- Динамические подсказки на sub-cards и на главной (`💡 Осталось N дней`, `⚠️ Задержка N дней`)
- Дефолтный месяц в `aiogram-calendar` (открывается на месяце `business_today()`)
- Авто-критерии архива по возрасту (`archive-flow.md`)
- Фильтр `📅 Сегодня` в списке (`list_service`)

**Правило:** **`date.today()` запрещён** в коде potential. Используем только `business_today()`. Линтер-правило / code review guard.

**Что НЕ меняется:**
- Хранение business-дат в `candidate_events.payload` — ISO date strings без TZ (`"2026-04-22"`). Это **бизнес-даты**, не моменты времени
- Системные timestamps (`created_at`, `archived_at`, `rejected_at`, `in_program_at`) — `timestamptz` колонки, значения ставим через SQL `now()` (Postgres сам пишет UTC). В Python-коде не формируем — доверяем БД

### 3.9 Coloured buttons — Bot API 9.4+

Спека `main-card.md` и `potential-list-ui.md` использует 3 цвета кнопок. Маппинг на Telegram `InlineKeyboardButton.style`:

| Цвет в спеке | `style` | Когда |
|---|---|---|
| Синий | `"primary"` | Обычная доступная кнопка (дефолт UX) |
| Зелёный | `"success"` | Активная (выбрана в фильтре), подтверждения (`[✅ Сохранить]`, `[✅ Готово]`, `[✅ Попала в программу]`) |
| Красный | `"danger"` | Неактивная (условие не выполнено, счётчик=0, нечего сбрасывать). Клик → попап с объяснением |

**Никакой "gray"** — в Telegram его нет. Default (без `style`) не используется — все кнопки селекшна получают один из 3 стилей.

**Helper в `libs/telegram/colored_button.py`:**

```python
from typing import Literal
from aiogram.types import InlineKeyboardButton

type ButtonStyle = Literal["primary", "success", "danger"]

def styled_button(
    text: str,
    callback_data: str,
    *,
    style: ButtonStyle = "primary",
) -> InlineKeyboardButton:
    """Inline-кнопка с одним из 3 цветов (Bot API 9.4+, aiogram 3.25+).
    
    На клиентах Telegram < 9.4 style молча игнорируется — кнопка показывается
    обычной. У корпоративных trainee актуальные клиенты, проблем нет."""
    return InlineKeyboardButton(text=text, callback_data=callback_data, style=style)
```

**Version requirement:** `style` поле добавлено в aiogram 3.25.0 (Bot API 9.4). Проверить при реализации `aiogram.__version__`, поднять зависимость в `pyproject.toml` если ниже.

**Обработка disabled-клика:** для `danger`-кнопок handler вызывает `callback_answer.text = "⚠️ ..."` с объяснением (через `@flags.callback_answer(pre=False)` — см. §B7 в audit-заметках). Сама кнопка остаётся в UI — только цвет показывает её недоступность.

### 3.10 Dynamic hints — единый `compute_hint` + таблицы per flow

Много мест в спеке показывают динамический текст по разнице дней (`days_diff = target_date - business_today()`):

- `period-flow.md`: `💡 Осталось 7 дней` / `⏰ Сегодня ожидаем` / `⚠️ Задерживается 3 дня` / `🔴 Задержка 5 дней`
- `analyses-flow.md` (ждём результат): `💡 Обычный срок 2-3 дня` / `⏰ Уже можно узнать` / `⚠️ N дней без результата`
- `analyses-flow.md` (лечение): `💡 Осталось N дней` / `⏰ Сегодня последний день` / `🔴 Прошло N дней — определись`
- `other-flow.md`: `💡 Осталось N дней` / `⏰ Сегодня срок` / `⚠️ Срок прошёл N дней назад`
- `main-card.md`: те же подсказки в строках треков

Без унификации — 5+ if-цепочек с дублями. Выделяем в данные-таблицы:

```python
# potential/common/hints.py
from collections.abc import Callable
from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class HintRule:
    predicate: Callable[[int], bool]   # (days_diff) -> bool
    template: str                       # шаблон с {n} (подставляется abs(days_diff))

type HintTable = tuple[HintRule, ...]

def compute_hint(days_diff: int, table: HintTable) -> str:
    """Возвращает текст первого совпавшего правила.
    days_diff > 0 — осталось, == 0 — сегодня, < 0 — просрочка."""
    for rule in table:
        if rule.predicate(days_diff):
            return rule.template.format(n=abs(days_diff))
    return ""
```

**Таблицы живут в templates per-flow** (обычные данные, не логика):

```python
# potential/features/potential_pipeline/templates/period_templates.py
PERIOD_WAITING_HINTS: HintTable = (
    HintRule(lambda d: d >= 3, "💡 Осталось {n} дней"),
    HintRule(lambda d: d in (1, 2), "⏰ Осталось {n} дня"),
    HintRule(lambda d: d == 0, "⏰ Сегодня ожидаем"),
    HintRule(lambda d: -3 <= d <= -1, "⚠️ Задерживается на {n} дней — уточни"),
    HintRule(lambda d: d <= -4, "🔴 Задержка {n} дней — что-то не так"),
)
```

**Использование в render:**

```python
from libs.common.time import business_today
from potential.common.hints import compute_hint
from .templates.period_templates import PERIOD_WAITING_HINTS

days_diff = (expected_date - business_today()).days
hint = compute_hint(days_diff, PERIOD_WAITING_HINTS)
```

**Склонение "день/дня/дней"** — уже есть `_plural_ru(n, "день", "дня", "дней")` в `libs/i18n.py`. Шаблоны используют `{n}` для числа, а сам правильный падеж — либо в фиксированном тексте (`"осталось {n} дня"` — только для 2-4), либо применяется поверх через расширенный formatter (если нужна гибкость для uz-версий).

**Тесты:** параметризованный test per table — проверяет что каждое правило срабатывает на пограничных значениях days_diff (−∞, −5, −1, 0, 1, 2, 3, +∞).

### 3.11 Popup helper для disabled-кнопок

Паттерн "если условие не выполнено → показать попап и выйти" повторяется для всех `danger`-кнопок (§3.9). Чтобы не копипастить:

```python
# potential/common/popup.py
from aiogram.utils.callback_answer import CallbackAnswer

def popup_if(
    callback_answer: CallbackAnswer, *,
    condition: bool, text: str,
) -> bool:
    """True если показали попап (handler должен немедленно вернуться).
    Используется в связке с @flags.callback_answer(pre=False) — см. §7.3."""
    if condition:
        callback_answer.text = text
        return True
    return False
```

**Использование:**

```python
@router.callback_query(PotCard.filter(F.action == CardAction.FINAL))
@flags.callback_answer(pre=False)
@inject
async def on_final(
    callback, callback_data, callback_answer, state: FSMContext,
    fetcher: FromDishka[CardDataFetcher],
):
    data = await state.get_data()
    card = await fetcher.fetch(data["contact_id"])
    
    if popup_if(callback_answer,
                condition=not card.coke_finished or not card.analyses_ok,
                text="⚠️ Доступно после курса коки + успешных анализов"):
        return
    
    # ... normal flow — переход к флоу Финала
```

Тексты попапов — в templates per-handler, не зашиваем в handler-код.

### 3.12 LLM — одна нормализация = две версии (ru + uz)

`LLMNormalizer` делает **один** Gemini structured-output запрос, возвращает **обе языковые версии сразу** — `ru` и `uz`. Эти две версии записываются прямо в `candidate_events.payload` как `reason_ru` + `reason_uz`. Render при чтении просто берёт `payload[f"reason_{_lang_var.get()}"]` — без lazy-перевода, без кэша, без отдельного `TranslationService`, без таблицы переводов.

**Промпт** (structured output через `google-genai` SDK):

```python
class NormalizedPair(BaseModel):
    ru: str        # нормализованный русский
    uz: str        # нормализованный узбекский

# Промпт: "Нормализуй грамматику оригинала на его языке и переведи на другой. 
# Верни JSON с полями ru и uz."
```

**Retry через stamina + graceful degradation:**

```python
import stamina, httpx
from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class NormalizedResult:
    reason_ru: str
    reason_uz: str
    original_lang: str            # "ru" или "uz" — что ввела trainee
    normalized_by_llm: bool       # False если LLM упал, reason_ru == reason_uz == оригинал
    llm_failed: bool = False

class LLMNormalizer:
    async def normalize_bilingual(self, text: str, *, source_lang: str) -> NormalizedResult:
        try:
            pair = await self._call_with_retry(text, source_lang=source_lang)
            return NormalizedResult(
                reason_ru=pair.ru, reason_uz=pair.uz,
                original_lang=source_lang, normalized_by_llm=True,
            )
        except (httpx.HTTPError, TimeoutError) as e:
            logger.error("llm_failed", error=str(e), text_length=len(text))
            # Graceful degradation: оба поля = оригинальный текст
            return NormalizedResult(
                reason_ru=text, reason_uz=text,
                original_lang=source_lang, normalized_by_llm=False, llm_failed=True,
            )

    @stamina.retry(
        on=(httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError),
        attempts=3, timeout=10, wait_initial=0.5, wait_max=4.0,
    )
    async def _call_with_retry(self, text: str, *, source_lang: str) -> NormalizedPair:
        ...
```

**Рендер Шага 2 (обычный случай):**

```
👩 {Имя}
🤒 Лечение
Ты написала: bepushtlik, 2 hafta antibiotik
Исправил: bepushtlik, 2 hafta antibiotik kursi        # показываем на языке интерфейса trainee
Так правильно?
[✅ Сохранить]  [✏️ Исправить]  [◀ Отмена]
```

**Рендер Шага 2 при `llm_failed=True`:**

```
👩 {Имя}
🤒 Лечение
⚠️ Не удалось обработать текст (проблема с сетью)
Твой текст: "{оригинал}"
[✅ Сохранить как есть]  [✏️ Исправить вручную]  [◀ Отмена]
```

В payload события записывается `normalized_by_llm=False`, `reason_ru == reason_uz == оригинал`. Owner видит в логах серию `llm_failed` → проверяет Gemini key / квоту.

**При чтении (рендер карточки / истории):**

```python
from libs.i18n import _lang_var

lang = _lang_var.get()                 # "ru" или "uz" — интерфейс trainee
reason = event.payload[f"reason_{lang}"]
```

Мгновенно. Никакого LLM-вызова при рендере.

**Места использования LLM:**
- Только **при save** в FSM+LLM флоу (12 инстансов TextInputWithLLMFlow + 2 инстанса PreconfirmTextInputFlow при клике "Своя причина")
- Нигде больше

**В архитектуре:**
- `NormalizedResult` — модель в `potential/models/llm.py` (новый файл)
- `LLMNormalizer.normalize_bilingual()` — единственный публичный API, внутри retry + degradation
- `TextInputWithLLMFlow` проверяет `result.llm_failed` и рендерит соответствующий Шаг 2

### 3.13 Observability — структурированные логи + метрики

Все значимые события в potential логируются через `structlog.get_logger(__name__)` с фиксированным набором полей. Это позволяет owner'у искать паттерны через `logs` / Grafana (при добавлении dashboard позже).

**Правила логирования:**

- `logger.info` — нормальные события (flow steps, event appends, topic lifecycle)
- `logger.warning` — ожидаемые edge cases (topic dead, has_topics_enabled=False, LLM слишком медленный)
- `logger.error` — infra проблемы (LLM failed, DB errors) → TelegramErrorHandler пересылает в error-топик
- **Никакого PII** — только `contact_id`, `telegram_id`, `event_id`. Имена, телефоны, reason-тексты — **никогда** в логах

**Таблица ключевых log-событий:**

| event_name | Уровень | Когда | Поля |
|---|---|---|---|
| `pipeline_flow_started` | info | Trainee стартанула flow (нажала кнопку входа) | `flow_type`, `contact_id`, `telegram_id` |
| `pipeline_flow_step` | info | Переход между шагами FSM+LLM | `flow_type`, `step`, `contact_id`, `telegram_id` |
| `pipeline_flow_cancelled` | info | `[◀ Отмена]` на любом шаге | `flow_type`, `step`, `contact_id`, `telegram_id` |
| `event_appended` | info | CandidateEvent записан в БД | `event_type`, `event_id`, `contact_id`, `telegram_id`, `reason_code` |
| `llm_call_succeeded` | info | Gemini вернул результат | `text_length`, `original_lang`, `latency_ms` |
| `llm_call_retried` | warning | Retry через stamina сработал | `attempt`, `error_type` |
| `llm_failed` | error | Все 3 попытки упали → graceful degradation | `error_type`, `text_length` |
| `topic_created` | info | `createForumTopic` успех | `telegram_id`, `thread_id` |
| `topic_ensure_skipped_existing` | debug | Кэш thread_id в Redis, без API-call | `telegram_id`, `thread_id` |
| `topic_dead` | warning | Получили `TOPIC_CLOSED`/`TOPIC_DELETED`/`MESSAGE_THREAD_INVALID` при edit | `telegram_id`, `thread_id`, `error_string` |
| `topic_create_failed` | error | `createForumTopic` упал (stamina retry исчерпан) | `telegram_id`, `error_type` |
| `ownership_denied_on_open` | warning | Попытка открыть чужую карточку (если вдруг включим проверку в будущем) | `telegram_id`, `contact_id` |
| `filter_applied` | debug | Trainee выбрала категорию фильтра | `telegram_id`, `category`, `matched_count` |
| `list_rendered` | debug | Рендер страницы списка | `telegram_id`, `page`, `filter`, `total` |

**Пример использования в handler:**

```python
import structlog
logger = structlog.get_logger(__name__)

async def on_save_not_treated(..., contact_id: int, reason_ru: str, reason_uz: str, ...):
    event_id = await events.append(CandidateEvent(
        event_type="action_cancelled",
        contact_id=contact_id,
        payload={
            "reason_code": "not_treated",
            "reason_ru": reason_ru, "reason_uz": reason_uz,
            "original_lang": original_lang, "normalized_by_llm": not llm_failed,
        },
        created_by=telegram_id,
    ))
    logger.info(
        "event_appended",
        event_type="action_cancelled",
        event_id=event_id,
        contact_id=contact_id,
        telegram_id=telegram_id,
        reason_code="not_treated",
    )
```

**ContextVars:** `LoggingContextMiddleware` уже биндит `telegram_id` / `chat_id` / `update_type` в `structlog.contextvars` — не передаём явно в каждом log-вызове, автоматически добавляется в JSON-output.

**Log level в production:** `logger = INFO`, `structlog = JSONRenderer`. В dev — `DEBUG` + `ConsoleRenderer` (уже настроено в `libs/logging_config.py`).

**Метрики (будущее, не Phase 1):** если в будущем добавим Grafana + Loki — можно строить дашборды по log-полям. Сейчас — только структурированные логи, дашборд TBD.

### 3.14 UX responsiveness — параллелизм + fire-and-forget

**Правило:** любое действие trainee должно ощущаться мгновенным. Никаких "кнопка нажата → жду 3 сек → ничего не происходит". Три механизма обязательны:

**1) Мгновенный ответ на callback:**
`CallbackAnswerMiddleware(pre=True)` отвечает на callback **до handler'а** — крутилка на кнопке пропадает сразу. Детали — §7.3.

**2) Параллельный fetch данных** через `asyncio.TaskGroup`:

Render карточки требует **несколько независимых источников** (события, телефоны, state). Делать их **параллельно**, не последовательно:

```python
async def fetch_card_data(contact_id: int, telegram_id: int) -> CardData:
    async with asyncio.TaskGroup() as tg:
        events_task = tg.create_task(events_repo.get_for_contact(contact_id))
        phones_task = tg.create_task(phones_repo.get_by_contact_id(contact_id))
        state_task = tg.create_task(redis_state.get_for_contact(telegram_id))
    # 1x latency вместо 3x — каждый запрос ~10мс, итог ~10мс, не 30мс
    return CardData(
        contact=await contacts.get(contact_id),
        events=events_task.result(),
        phones=phones_task.result(),
        state=state_task.result(),
    )
```

Применимо везде где **≥2 независимых read-запросов**: render карточки, render списка (события + counts фильтра), render истории.

**3) Fire-and-forget для side effects, которые не влияют на UI:**

Действия которые НЕ влияют на то что видит trainee прямо сейчас — запускаем в фоне через `fire_and_forget` (§3.5 паттерн из call_bot):

| Действие | Почему fire-and-forget |
|---|---|
| `topic_service.hide_if_empty(telegram_id)` после финала | Trainee уже увидела финальную карточку → скрытие топика через 500мс никто не заметит |
| Метрики / analytics события | Не влияют на UI |
| Удаление старого рабочего сообщения при /start | Trainee ждёт новое сообщение, старое удаляется параллельно |
| Дополнительные логи если тяжёлые | Не блокируем handler |

**НЕ делать fire-and-forget для:**
- LLM call (результат нужен в UI Шаг 2 — trainee ждёт)
- `event_appended` в БД (подтверждение действия — trainee должна увидеть результат после save)
- Переход между шагами FSM (state должен быть установлен до render)

**4) Throttling + duplicate-click защита** — §7.0 `events_isolation` + существующий `ThrottleMiddleware`. Второй клик на ту же кнопку не блокирует UI, просто не создаёт дубликат.

**Итог:** trainee нажимает кнопку → крутилка исчезает мгновенно → handler работает ≤200мс (параллельные read'ы + transactional write) → сообщение edit'ится → trainee видит результат. Ощущение "мгновенной реакции".

---

## 4. Два конструктора флоу (детально)

### 4.1 `TextInputWithLLMFlow` — 12 инстансов

Используется везде где trainee пишет свободный текст, LLM нормализует, trainee подтверждает. 12 мест в спеке (`potential-pipeline.md` → раздел "Общий паттерн: FSM ввод текста с LLM-нормализацией").

**Жизненный цикл одного инстанса:**
1. Handler вызывает `PotentialAction(action="<flow>_start", contact_id=X).pack()` на кнопке
2. Конструкторский хендлер ловит action → ставит FSM `<flow>_waiting_input`, сохраняет contact_id в state data
3. Пользователь пишет текст → ContentFilterMiddleware пропускает (правило: `text` allowed) → FSM handler читает текст, удаляет сообщение trainee, зовёт `llm.normalize(text, target_lang=_lang_var.get())`
4. Рендерит Шаг 2 (подтверждение) → ставит FSM `<flow>_waiting_confirm`
5. Trainee жмёт `[✅ Сохранить]` → конструктор вызывает `config.on_save(SaveContext(text, lang, normalized_by_llm=True, contact_id, tid))` → возврат на main card
6. Либо `[✏️ Исправить]` → FSM `<flow>_waiting_manual` → аналогично Шаги 2а/2б
7. На любом шаге `[◀ Отмена]` → `config.cancel_to(callback)`

**Что отдаёт каждый конкретный handler-файл:**
- Конфиг с templates (prompts, confirms, manual, error messages)
- `on_save` callback — вызывает service → service append'ит CandidateEvent → возврат
- `cancel_to` callback — обычно `render_main_card`

### 4.2 `DatePickerFlow` — 9 инстансов

Используется для выбора дат (назначение анализов, перенос, окончание лечения, дата начала коки и т.д.). 9 мест в спеке (`potential-pipeline.md` → раздел "Общий паттерн: календарь выбора даты").

**Жизненный цикл:**
1. Handler на main card / sub-card вызывает callback с `action="<flow>_pick_date"`, `contact_id=X`
2. Конструктор ставит FSM, рендерит календарь (через `aiogram-calendar`)
3. Trainee навигирует месяцы/годы — кнопки календаря (это всё обрабатывается либой)
4. Trainee тапает дату → callback от либы → конструктор вызывает `config.on_selected(date, SelectContext(contact_id, tid))`
5. `on_selected` вызывает service → service append'ит event → render возврат

**Валидация дат** — бот не валидирует, trainee выбирает осознанно (см. `potential-pipeline.md` → "Валидация дат — бот не валидирует").

### 4.3 `PreconfirmTextInputFlow` — 2 инстанса (обёртка над 4.1)

Два флоу (`archive-flow.md` и `callback-flow.md`) **добавляют шаг-0 до ввода текста**: показывают trainee кнопки-подсказки из данных контакта (авто-критерии для архива — возраст/КС/дети; последняя причина из истории для обзвона). При клике на подсказку — быстрый save одним кликом без LLM. При клике `[✏️ Своя причина]` — продолжение как обычный `TextInputWithLLMFlow`.

Чтобы не копипастить шаг-0 дважды — обёрточный конструктор:

```python
@dataclass(frozen=True, slots=True)
class Suggestion:
    code: str           # reason_code для события
    label: str          # текст кнопки (локализованный)
    reason_text: str    # готовый текст причины (попадает в payload.reason)

@dataclass(frozen=True, slots=True)
class PreconfirmConfig:
    states_group: type[StatesGroup]   # свой FSM для шага-0
    prompt_text: Callable[[SaveCtx], Awaitable[str]]         # заголовок "Возможные причины..."
    suggestion_builder: Callable[[SaveCtx], Awaitable[list[Suggestion]]]  # кнопки подсказок
    manual_button_text: str                                    # "✏️ Своя причина"
    on_suggestion_picked: Callable[[Suggestion, SaveCtx], Awaitable[None]]  # быстрый save
    text_input: TextInputLLMConfig                             # конфиг внутреннего LLM-флоу
    cancel_to: Callable[[CallbackQuery], Awaitable[None]]

def create_preconfirm_router(config: PreconfirmConfig, *, llm: LLMNormalizer) -> Router:
    """Возвращает Router: шаг-0 (подсказки) + вложенный TextInputWithLLMFlow (шаги 1-3)."""
```

Два использования:

| Флоу | `suggestion_builder` | `on_suggestion_picked` |
|---|---|---|
| `archive-flow` | Авто-критерии (возраст, кесарево, дети, врачебная причина если есть) → `Suggestion(code="auto_criteria", ...)` или `Suggestion(code="doctor_reject_reused", ...)` | Транзакция: `contact_archived` event + `move_to_trash` RPC |
| `callback-flow` | Последнее событие-отмена из истории → `Suggestion(code="history_last", reason_text="...")` | Транзакция: `contact_returned_to_queue` event + UPDATE contacts |

При клике `[✏️ Своя причина]` конструктор переключает state в `config.text_input.states_group.waiting_input` — дальше стандартный `TextInputWithLLMFlow`. `reason_code` для таких сохранений — `"manager_custom"`.

### 4.4 Тесты для конструкторов

Каждый конструктор тестируется **параметризованно — один тест на все N инстансов:**

```python
@pytest.mark.parametrize("flow_name", ALL_TEXT_INPUT_FLOWS)  # 12 имён
async def test_full_cycle(flow_name, mock_bot, mock_llm, fsm):
    router = build_flow_router(flow_name)
    # запуск → ввод → confirm → save → проверка вызова on_save
    ...
```

Для `PreconfirmTextInputFlow` — два параметризованных теста:
- шаг-0 (клик на подсказку → быстрый save, LLM не вызывается)
- fallback в TextInputWithLLMFlow через `[✏️ Своя причина]` (проверка что внутренний флоу запускается с правильным config'ом)

Сверху — специфичные тесты на каждый `on_save` / `on_suggestion_picked` (что именно записывается в БД).

---

## 5. Event Sourcing

### 5.1 Схема

Полная схема — в `db-schema.md`. Здесь только архитектурная суть:

- **`candidate_events`** — append-only таблица. Каждое действие trainee = событие. Никогда не UPDATE, никогда не DELETE.
- **20+ типов событий** (`EventType` StrEnum): `added_to_pipeline`, `action_scheduled`, `action_extended`, `action_cancelled`, `action_completed`, `analysis_result`, `contact_rejected`, `contact_archived`, `contact_returned_to_queue`, `contact_joined_program`, `contact_not_joined_program` и т.д.
- **`payload` JSONB** — специфичные поля события (дата, kind, reason_code, reason, lang, normalized_by_llm)
- **`created_at`, `created_by`** — метаданные (кто и когда сделал)

### 5.2 Вычисление текущего состояния

Чистая функция `compute_track_*(events, *, now)`:

```python
def compute_track_a(
    events: list[CandidateEvent],
    *,
    now: date,
) -> PeriodTrackState:
    track_events = [e for e in events if _is_track_a(e)]
    if not track_events:
        return PeriodTrackState(kind="empty")

    last = track_events[-1]
    match last.event_type:
        case EventType.ACTION_SCHEDULED if last.payload["kind"] == "waiting_period":
            expected = date.fromisoformat(last.payload["expected_date"])
            if expected >= now:
                return PeriodTrackState(kind="waiting_period", expected=expected, overdue=False)
            return PeriodTrackState(
                kind="waiting_period", expected=expected, overdue=True,
                overdue_days=(now - expected).days,
            )
        case EventType.ACTION_SCHEDULED if last.payload["kind"] == "coke":
            # считаем день N из 21
            ...
        case EventType.ACTION_COMPLETED:
            return PeriodTrackState(kind="closed_success", ...)
        case EventType.ACTION_CANCELLED:
            return PeriodTrackState(kind="closed_negative", reason=last.payload["reason"], ...)
```

### 5.2a Finality — контакт ушёл из списка

Отдельная функция определяет **финальное состояние контакта** — 3 исхода, при которых контакт пропадает из активного списка Потенциальных:

```python
# potential/services/track_state/finality.py
from datetime import date
from enum import StrEnum
from dataclasses import dataclass

class FinalStatus(StrEnum):
    JOINED = "joined"                        # contact_joined_program → contact.status='in_program'
    ARCHIVED = "archived"                    # contact_archived + move_to_trash
    RETURNED_TO_QUEUE = "returned_to_queue"  # contact_returned_to_queue → assigned_to=NULL + available_from

@dataclass(frozen=True, slots=True)
class FinalState:
    status: FinalStatus
    at: date
    reason: str | None = None                # для ARCHIVED / RETURNED_TO_QUEUE

def compute_finality(events: list[CandidateEvent]) -> FinalState | None:
    """None если контакт ещё активный в Потенциальных."""
    for e in reversed(events):
        match e.event_type:
            case "contact_joined_program":
                return FinalState(FinalStatus.JOINED, e.created_at.date())
            case "contact_archived":
                return FinalState(FinalStatus.ARCHIVED, e.created_at.date(), e.payload.get("reason"))
            case "contact_returned_to_queue":
                return FinalState(FinalStatus.RETURNED_TO_QUEUE, e.created_at.date(), e.payload.get("reason"))
    return None
```

Используется в:
- **`ListPageService`** — фильтрует контакты с `compute_finality() is not None` из выдачи списка (их физически нет в `contacts.assigned_to`, но страховка на event-уровне)
- **Action-гарды** — запрет любых новых `action_*` событий на финализированном контакте
- **Card mode compute** (см. ниже) — `IN_PROGRAM` режим при `FinalStatus.JOINED`

### 5.2b Card mode — какой из 5 режимов рисовать

Отдельная функция в render-слое решает режим главной карточки на основе треков + событий + finality:

```python
# potential/features/potential_pipeline/render/main_card.py
from enum import StrEnum

class CardMode(StrEnum):
    NORMAL = "normal"               # Режим 1 — треки А + Б
    OTHER_ACTIVE = "other_active"   # Режим 2 — 💭 Другое
    REJECTED = "rejected"           # Режим 3 — 🔴 Не подходит (interim)
    IN_PROGRAM = "in_program"       # Режим 4 — 💉 В программе (финал)
    NOT_JOINED = "not_joined"       # Режим 5 — 🏁❌ Не попала (interim)

def compute_card_mode(
    events: list[CandidateEvent],
    tracks: tuple[PeriodTrackState, AnalysisTrackState, OtherTrackState],
    final: FinalState | None,
) -> CardMode:
    """Один источник истины для выбора режима главной карточки (main-card.md §5 режимов)."""
    if final and final.status == FinalStatus.JOINED:
        return CardMode.IN_PROGRAM       # Режим 4
    # REJECTED и NOT_JOINED — interim, контакт остаётся в списке
    if any(e.event_type == "contact_rejected" for e in events):
        return CardMode.REJECTED         # Режим 3
    if any(e.event_type == "contact_not_joined_program" for e in events):
        return CardMode.NOT_JOINED       # Режим 5
    if tracks[2].kind != "empty":
        return CardMode.OTHER_ACTIVE     # Режим 2
    return CardMode.NORMAL               # Режим 1
```

`render_main_card` вызывает один раз, потом `match mode:` — одна ветка на режим.

**Почему две разные функции:** `compute_finality` отвечает "контакт в списке или ушёл" (для фильтра списка, action-гардов). `compute_card_mode` — "какой UI рисовать в карточке". Разные задачи, разные места вызова.

### 5.3 Где вызываем

- **`render_main_card`** — получает все события контакта, вызывает `compute_track_a/b/c` параллельно (TaskGroup), `compute_finality`, `compute_card_mode` → рисует режим
- **`ListPageService`** — для каждого контакта на странице вызывает `compute_track_*` и собирает `CandidateRow` (только то что нужно для строки списка: тип состояния + дата)
- **Фильтры списка** — категория фильтра мэппится на предикат над `TrackState` (например `FilterCategory.OVERDUE` → `state.overdue is True` для любого трека). См. `list_service.py`

### 5.4 Производительность

- На главной карточке — все события одного контакта (~10-50 штук), вычисление за микросекунды
- На списке — N контактов × ~10-50 событий = ~1000 событий. Одним запросом `SELECT * FROM candidate_events WHERE contact_id = ANY($1::bigint[]) ORDER BY contact_id, created_at` + группировка в питоне. На 100 контактов = один запрос + O(n) группировка
- Фильтр счётчики — отдельный query с `COUNT() FILTER (WHERE …)` для каждой категории (1 запрос, ~10мс)

Caching не нужен — данные всегда свежие, стоимость низкая.

### 5.5 Pagination performance — OFFSET + параллельные запросы

У trainee ≤ 100 активных контактов, до 10 страниц по 10 строк. Навигация (`⏮ ◀ стр.N/M ▶ ⏭`) требует **произвольных прыжков** между страницами — keyset pagination не подходит, используем OFFSET/LIMIT.

**Trade-off известный** (`postgres-patterns` §10 рекомендует keyset, не OFFSET):

| Подход | Latency | Прыжки `⏮/⏭/стр.N`? | Наш выбор |
|---|---|---|---|
| Keyset | ~3-5мс независимо от размера | ❌ нельзя произвольно | ❌ |
| OFFSET/LIMIT | ~5мс@100, ~15мс@500, ~50мс@1000 | ✅ все 5 кнопок | ✅ |

На ≤100 контактах разница 2-5мс неотличима для trainee. Спека `potential-list-ui.md` требует все 5 кнопок → OFFSET/LIMIT.

**Роадмап оптимизации** (если объём вырастет):
- **До 500 контактов на trainee** — OFFSET даёт < 30мс, оставляем как есть
- **500-1000** — переход на **Redis-кэш списка ID**: `SET list:ids:{tid} [1,5,12,...]`, пагинация = срез массива, БД читает только 10 записей по `ANY($1::bigint[])`. Все 5 кнопок работают, счётчики из `len(ids)`. Инвалидация кэша при append новых событий
- **1000+** — пересматриваем целиком (будут другие bottleneck'и помимо пагинации)

**Архитектура fetch_page** — 3 запроса, два первых параллельно через `asyncio.TaskGroup`:

```python
# potential/services/list_service.py
async def fetch_page(self, tid: int, filter_: FilterCategory | None, page: int) -> ListPageData:
    async with asyncio.TaskGroup() as tg:
        # Запрос 1: страница — 10 контактов по фильтру, ORDER BY pipeline_added_at DESC
        rows_task = tg.create_task(
            self._reader.get_page(tid, filter_, offset=page * 10, limit=10)
        )
        # Запрос 2: counts по всем 10 категориям фильтра — один SQL с COUNT() FILTER
        counts_task = tg.create_task(
            self._reader.get_filter_counts(tid)
        )
    # Запрос 3: события для 10 контактов страницы — ANY($1::bigint[])
    events_by_id = await self._events_repo.get_batch_for_contacts(
        [r.id for r in rows_task.result()]
    )
    return ListPageData(
        rows=[build_row(r, events_by_id[r.id]) for r in rows_task.result()],
        counts=counts_task.result(),
    )
```

**Latency:** 2 параллельных запроса (~40мс) + 1 последовательный (~15мс) = **~55мс** на полный рендер страницы.

**Error handling:** `TaskGroup` при падении одного из параллельных запросов кидает `ExceptionGroup`. Handler списка обрабатывает через `except* (asyncpg.PostgresError, ConnectionError, TimeoutError)` → `logger.error("list_fetch_failed", telegram_id=tid, page=page, filter=filter_, exc_info=exc)`. **Ошибка автоматически попадает в error-топик через `TelegramErrorHandler`** — owner видит и разбирается. **Trainee деталей ошибки не видит** — сообщение остаётся в прошлом состоянии, крутилка на кнопке пропала через `CallbackAnswerMiddleware(pre=True)`. При следующем клике попробует снова (транзиентные ошибки часто сами уходят).

**Обязательные индексы** (в `db/migrations/potential/001_init.sql`):

```sql
-- Частичный индекс: быстрый фильтр по trainee + сортировка
CREATE INDEX idx_contacts_pipeline_active
    ON call_bot.contacts (assigned_to, pipeline_added_at DESC)
    WHERE status IN ('hot', 'warm')
      AND archived_at IS NULL
      AND in_program_at IS NULL;

-- Уже в плане (§10.1): события по контактам пачкой
CREATE INDEX idx_events_contact_created_desc
    ON call_bot.candidate_events (contact_id, created_at DESC);
```

**Денормализация `contacts.pipeline_added_at`:**

Сортировка списка — **по дате попадания в воронку** (из `potential-list-ui.md`). Это timestamp первого `added_to_pipeline` события. Два варианта:
- **JOIN к events** при каждом запросе страницы — лишний overhead
- **Денормализовать** поле `contacts.pipeline_added_at timestamptz` — при insert `added_to_pipeline` события триггер/RPC обновляет поле. Сортировка использует индекс без JOIN

**Выбираем денормализацию** — частый read-путь окупает одно поле + один UPDATE при попадании в воронку (редкое событие).

**Counts фильтра — один запрос с `FILTER`:**

```sql
-- Все 10 категорий фильтра одним запросом
SELECT
    COUNT(*) FILTER (WHERE /* сегодня */) AS today,
    COUNT(*) FILTER (WHERE /* просрочка */) AS overdue,
    COUNT(*) FILTER (WHERE /* waiting_period */) AS waiting_period,
    ...
FROM call_bot.contacts c
LEFT JOIN call_bot.candidate_events e ON e.contact_id = c.id
WHERE c.assigned_to = $1 AND /* active условия */
```

`FILTER (WHERE ...)` — стандарт SQL, Postgres оптимизирует в один проход по таблице.

**Caching не делаем:**
- Redis-кэш страницы — инвалидация при каждом событии слишком сложна для 55мс выигрыша
- Кэш counts — counts меняются при каждом `action_scheduled`/`action_cancelled`, инвалидация per event ломает кэш-стратегию

**Что НЕ используем:**
- ❌ Keyset pagination — UX требует прыжки `⏮`/`⏭`
- ❌ Materialized view — overkill для 100 контактов
- ❌ Загрузка всего списка в FSM data — раздует Redis state, требует синхронизации при событиях

---

## 6. Topics Lifecycle

Private Chat Topics — фича Telegram Bot API 9.4+: топики внутри DM пользователя с ботом.

### 6.0 BotFather prerequisites (один раз перед релизом)

Перед первым деплоем owner **обязан разово настроить бота в @BotFather**:

1. Открыть `@BotFather` → `/mybots` → выбрать бота → `Bot Settings`.
2. Включить toggle **"Threaded Mode"** — это активирует Private Chat Topics для всех пользователей бота. Платная опция (Telegram Stars, ToS §6.2.6), размер платежа показывает BotFather при активации.
3. В BotFather Mini App → рекомендуется **запретить пользователям создавать и удалять топики самостоятельно**. Защита от случайного удаления `⭐ Потенциальные` trainee (gotcha: `deleteForumTopic` необратима, удаляет топик + все сообщения).

После этого `User.has_topics_enabled = True` для всех trainee автоматически, никаких действий с их стороны не нужно. **В коде бота нет проверки `has_topics_enabled`** — доверяем, что owner настроил. Если всё-таки `createForumTopic` отваливается с `TelegramBadRequest` — логируем в error-топик (TelegramErrorHandler), owner проверяет настройки BotFather.

### 6.1 Два топика у trainee

| Топик | Когда создаётся | Когда скрывается | `/start` здесь |
|---|---|---|---|
| `📞 Обзвон` | Первый `/start` trainee после деплоя (миграция на топики) | Никогда | Существующий call_bot ресет: онбординг + список батча |
| `⭐ Потенциальные` | Когда у trainee появляется первая девушка в воронке | Когда последняя девушка ушла (архив / обзвон / в программе) | Перезагрузить UI списка: удалить старое рабочее сообщение, создать новое |

`⭐ Потенциальные` **не создаётся заранее** — если у trainee ни одной девушки, топика нет в её DM. Это защита от пустых топиков.

### 6.2 Три источника создания `⭐ Потенциальные`

| Событие | Где происходит | Что делает бот |
|---|---|---|
| Сохранение диспозиции `wants_program` / `thinking` | `📞 Обзвон` | Через disposition-сервис вызывает `TopicManager.ensure_topic(tid)` |
| `manually_added` через Mini App | Mini App | Через contact-create endpoint вызывает `TopicManager.ensure_topic(tid)` |
| `/start` в `📞 Обзвон` с существующими девушками в БД | `📞 Обзвон` | Проверяет `SELECT EXISTS FROM contacts WHERE assigned_to=tid AND status IN ('hot','warm') AND в_воронке`; если есть — ensure_topic |

`/start` в `⭐ Потенциальные` **не создаёт топик** — топик уже должен существовать чтобы trainee отправила туда команду. Это только refresh UI.

### 6.3 Что если trainee вручную удалила топик

Telegram позволяет удалить топик в DM. Бот не пересоздаёт автоматически — ждёт retry из трёх источников выше (следующая диспозиция / Mini App / `/start` в обзвоне).

### 6.4 Что если Telegram API упал при создании

**Сценарий:** trainee жмёт `wants_program`, БД-записи (событие + assigned_to) прошли, `createForumTopic` упал (сеть / rate limit).

**Решение:**
1. Retry через `stamina.retry(attempts=3)` на `ensure_topic`
2. Если все 3 попытки упали — `logger.error("topic_create_failed")`, диспозицию **не откатываем**
3. Естественные retry позже: следующая диспозиция, Mini App, `/start` в обзвоне

**Обоснование:** диспозиция в БД важнее UI моментального создания топика. БД уже содержит всё нужное, отображение отложено.

### 6.5 `PotentialTopicService` (доменная оркестрация)

Высокоуровневый сервис в `potential/services/topic_service.py`. Использует низкоуровневые обёртки из `libs/telegram/topics.py` (stateless Bot API calls) + `RedisPotentialSession` для хранения `thread_id` и `msg_id`.

```python
class PotentialTopicService:
    __slots__ = ("_bot", "_session", "_topics")

    def __init__(
        self,
        bot: Bot,
        session: RedisPotentialSession,
        topics: TopicManager,  # протокол из libs/telegram/protocols.py
    ) -> None: ...

    async def ensure_topic(self, telegram_id: int) -> int:
        """Создать топик если нет. Сохранить thread_id в Redis. Вернуть thread_id.
        Использует @stamina.retry(attempts=3) поверх Bot API."""

    async def hide_if_empty(self, telegram_id: int) -> None:
        """Если candidates_count == 0 — editForumTopic(hidden=True) + очистить msg_id в Redis."""

    async def refresh_work_message(self, telegram_id: int) -> None:
        """При /start в топике ⭐ Потенциальные:
        - удалить старое рабочее сообщение из чата (если было)
        - очистить msg_id в Redis
        Следующий render создаст новое сообщение.
        thread_id НЕ сбрасываем — топик остаётся тот же."""
        old_msg_id = await self._session.get_msg_id(telegram_id)
        if old_msg_id is None:
            return  # нечего удалять
        with suppress(TelegramBadRequest, TelegramNotFound, TelegramForbiddenError):
            await self._bot.delete_message(chat_id=telegram_id, message_id=old_msg_id)
        await self._session.clear_msg_id(telegram_id)
        logger.info("potential_work_message_refreshed", telegram_id=telegram_id, old_msg_id=old_msg_id)
```

Ошибки удаления (`TelegramBadRequest "message can't be deleted"`, `TelegramNotFound`, `TelegramForbiddenError` если бот заблокирован) **swallow'им** — цель метода выполнена (Redis очищен, новое сообщение создастся), старое сообщение в чате не критично. Под `suppress` только эти 3 класса, остальные exception пробрасываются.

### 6.6 Где вызывается

- **call_bot disposition-сервис** — после сохранения `wants_program`/`thinking`/`manually_added` вызывает `TopicManager.ensure_topic(tid)` (через Protocol из `libs/telegram/protocols.py`, реализация — `PotentialTopicService` из potential)
- **potential archive/callback/final handlers** — после финализирующего события проверяют "это была последняя девушка?" и вызывают `hide_if_empty(tid)`
- **potential /start handler** (в `⭐ Потенциальные`) — `refresh_work_message(tid)` + рендер списка
- **call_bot /start handler** (в `📞 Обзвон`) — если есть девушки в воронке → `ensure_topic(tid)` как recovery

### 6.7 Низкоуровневые обёртки — `libs/telegram/topics.py`

Generic Bot API обёртки, stateless, переиспользуются любым доменом (potential, visa_bot, future bots):

```python
# libs/telegram/topics.py

async def create_topic(bot: Bot, chat_id: int, name: str, icon_emoji: str | None = None) -> int:
    """Bot API createForumTopic. Возвращает thread_id."""

async def hide_topic(bot: Bot, chat_id: int, thread_id: int) -> None:
    """Bot API editForumTopic с hidden=True."""

async def unhide_topic(bot: Bot, chat_id: int, thread_id: int) -> None:
    """Bot API editForumTopic с hidden=False."""

async def delete_topic(bot: Bot, chat_id: int, thread_id: int) -> None:
    """Bot API deleteForumTopic."""
```

Protocol `TopicManager` — в `libs/telegram/protocols.py`. Его реализует `PotentialTopicService` (доменный), могут реализовать другие доменные сервисы.

### 6.8 Миграция существующих Потенциальных при деплое

На момент деплоя у trainee уже есть девушки "в работе" (через Google Sheets + `contacts.disposition IN ('wants_program', 'thinking', 'manually_added')` + `contacts.assigned_to` установлены). Им нужно появиться в новом топике.

**Разовый migration-скрипт** (выполняется при первом запуске после деплоя):

```sql
-- в db/migrations/potential/001_init.sql (секция data migration)
INSERT INTO call_bot.candidate_events (contact_id, event_type, payload, created_at, created_by)
SELECT
    c.id,
    'added_to_pipeline',
    jsonb_build_object('disposition', c.disposition, 'migrated_from_sheets', true),
    coalesce(c.called_at, now()),
    c.assigned_to
FROM call_bot.contacts c
WHERE c.disposition IN ('wants_program', 'thinking', 'manually_added')
  AND c.assigned_to IS NOT NULL
  AND c.status NOT IN ('in_program', 'archived')
  AND NOT EXISTS (  -- идемпотентно: не дублируем если уже есть
      SELECT 1 FROM call_bot.candidate_events e
      WHERE e.contact_id = c.id AND e.event_type = 'added_to_pipeline'
  );

-- Backfill pipeline_added_at для мигрированных контактов
-- (той же датой что called_at / now() — согласованно с INSERT выше)
UPDATE call_bot.contacts c
SET pipeline_added_at = coalesce(c.called_at, now())
WHERE c.disposition IN ('wants_program', 'thinking', 'manually_added')
  AND c.assigned_to IS NOT NULL
  AND c.status NOT IN ('in_program', 'archived')
  AND c.pipeline_added_at IS NULL;  -- идемпотентно
```

После миграции:
- Каждая trainee имеет список девушек в БД (`candidate_events.added_to_pipeline`)
- При первом `/start` в `📞 Обзвон` (или следующей диспозиции / Mini App действии) — создаётся `⭐ Потенциальные` топик и список
- Состояние треков для мигрированных — `🆕 Новая карточка` (нет других событий)
- Sheets-состояние (назначенные анализы / коки / лечение) **не переносится** — trainee заново назначает если актуально

### 6.9 Почему `thread_id` в Redis, а не в таблице `managers`

**Решение:** `thread_id` топика `⭐ Потенциальные` хранится **только в Redis** (`pot:session:{tid}.thread_id`), не в БД. Это **осознанное решение**, не пропуск.

**Обоснование:**

1. **`thread_id` — эфемерное UI-состояние, не бизнес-данные.** Аналогично `msg_id` рабочего сообщения: если потерять — всё пересоздаётся автоматически при следующем действии trainee. Не катастрофа.

2. **Telegram может "забрать" топик в любой момент:**
   - Trainee удалила топик вручную
   - Trainee удалила чат с ботом
   - Trainee заблокировала бота
   - Telegram мог внутренне измениться (edge case)
   
   Во всех случаях `thread_id` становится невалидным. Хранение в БД = stale data, всё равно надо ре-создавать через `createForumTopic`. В Redis = та же стоимость, плюс нет миграций БД.

3. **AOF persistence в Docker Redis уже настроен** (см. CLAUDE.md database.md): Redis переживает рестарт контейнера. Потеря возможна только при полной потере volume — катастрофа уровня "ушли все данные", где восстановление топиков — меньшая из проблем.

4. **Если Redis всё-таки потерялся** — при первом действии любой trainee `RedisPotentialSession.get_thread_id(tid)` вернёт `None` → `ensure_topic(tid)` создаст новый топик → запишет в Redis. **Автоматическое самовосстановление.** Owner ничего не делает.

5. **`managers` таблица уже имеет 13 полей** (см. CLAUDE.md §database.md). Добавление `potential_topic_thread_id` + `call_topic_thread_id` = миграция, шум, дублирование Redis-источника истины.

**Динамический lifecycle — сценарии восстановления:**

```
Сценарий А: первый раз запустили бота
  trainee нажимает /start в любом топике
  → handler зовёт topic_service.ensure_topic(tid)
  → Redis: HGET pot:session:{tid} thread_id = nil (пусто)
  → bot.create_forum_topic(chat_id=tid, name="⭐ Потенциальные", icon_color=yellow)
    → thread_id = 42
  → Redis: HSET pot:session:{tid} thread_id 42 + EXPIRE 30d
  → работает в thread_id=42

Сценарий Б: trainee удалила топик вручную
  trainee удаляет ⭐ Потенциальные в Telegram UI
  (бот НЕ получает уведомление — Telegram не шлёт update о удалении топика)
  
  Позже trainee жмёт что-то в старом кэшированном сообщении:
  → handler пытается edit_message в thread_id=42
  → TelegramBadRequest "TOPIC_DELETED" или "MESSAGE_THREAD_INVALID"
  → _edit_message ловит → session.clear_thread_id(tid)
  → Redis: HDEL pot:session:{tid} thread_id msg_id
  → return silently (никаких видимых изменений в UI)
  
  При следующем действии (например /start в Обзвоне):
  → ensure_topic(tid) → Redis nil → создаёт новый thread_id=87
  → рендер списка работает в новом топике

Сценарий В: trainee удалила чат с ботом / заблокировала
  Любой send_message → TelegramForbiddenError "bot was blocked"
  → handler логирует warning + swallow (ничего не делаем)
  
  Когда trainee разблокирует бота и зайдёт в чат:
  → старый thread_id невалиден (топик ушёл с чатом)
  → первый send_message вернёт MESSAGE_THREAD_INVALID
  → _edit_message clear_thread_id → ensure_topic создаёт новый
  → UI работает как с чистого листа

Сценарий Г: потеря Redis (крайний случай)
  Redis volume потерян / новый инстанс без AOF
  → все pot:session:{tid} исчезли
  → при первом действии любой trainee ensure_topic создаёт новый топик
  → старый топик (если ещё жив в Telegram) останется "осиротевшим" — бот в него больше не пишет
  → trainee видит новый топик, продолжает работать. Старый может удалить сама.
  
  Данные (candidate_events) НЕ теряются — они в Postgres. Восстановление UI автоматическое.
```

**Правило:** Redis — единственный источник истины для `thread_id`, `msg_id`, UI-state. Никогда не дублируем в БД. Никогда не кэшируем в памяти процесса (только Redis для кросс-процесс консистентности, даже при однопроцессном деплое — для устойчивости к рестартам).

---

### 6.10 Redis state lifecycle + cleanup (MANDATORY)

**Проблема которую предотвращаем:** Redis растёт бесконечно, накапливая осиротевшие ключи уволенных trainee, брошенные FSM-флоу, мёртвые `pot:session:{tid}` от девушек которые давно не заходили. Через полгода — 90% ключей мусор, память кончается, `allkeys-lru` начинает эвиктить живые данные.

**Решение — 3 правила, действующие по всему potential-коду:**

#### Правило 1: каждый Redis-ключ имеет объявленный cleanup-триггер

Любой ключ который создаёт potential-код должен быть задокументирован в таблице ниже с явным ответом "когда этот ключ перестаёт существовать". Добавляешь новый ключ — добавляешь строку в таблицу. Нет cleanup-триггера = нет ключа (в PR ревью блокируется).

| Ключ | Тип | Когда создаётся | Когда удаляется |
|---|---|---|---|
| `pot:session:{tid}` | Hash | Первое действие trainee в топике ⭐ Потенциальные (`HSET thread_id`) | **TTL 30 дней** (`EXPIRE pot:session:{tid} 2592000` на каждый write). Plus deactivation procedure (§18.1) `UNLINK` при `is_active=false` |
| `fsm:{bot_id}:{chat_id}:{user_id}:{thread_id}:state` | String | Вход в любой FSM-state (flow-конструктор) | **`await state.clear()` на терминальном переходе** (success OR cancel OR error). aiogram `RedisStorage` сам делает `DEL`. Плюс TTL 7 дней (см. «Правило 2» ниже) как страховка от брошенных флоу |
| `fsm:{bot_id}:{chat_id}:{user_id}:{thread_id}:data` | String (JSON) | `state.update_data(...)` внутри flow | Same as `state`: `state.clear()` → `DEL`. TTL 7 дней страховка |
| `fsm:{bot_id}:{chat_id}:{user_id}:{thread_id}:lock` | String | `events_isolation` захватывает handler | Auto-TTL 60 сек (aiogram default). Никакой ручной очистки |
| `call:session:{tid}` (наследник call_bot) | Hash | Первое действие trainee в топике 📞 Обзвон | TTL 30 дней + deactivation `UNLINK` |
| `call:state:{tid}` (наследник call_bot) | Hash | Начало звонка по конкретному контакту | `HDEL` при применении disposition (уже существует в коде call_bot) |

Для каждого нового типа ключа добавляешь строку ДО того как пишешь код. Если cleanup непонятен — дизайн плохой, сначала ответь на вопрос "когда удалится".

#### Правило 2: каждый FSM-flow вызывает `state.clear()` на ВСЕХ терминальных путях

aiogram `RedisStorage` удаляет ключи `:state` и `:data` только когда handler вызывает `await state.clear()` или `await state.set_state(None)`. Если flow завершается без этого — ключи висят вечно (storage keeps empty state).

**Обязательный паттерн в каждом `libs/flows/*` конструкторе и каждом potential-handler'е:**

```python
# Успех
await save_event(event)
await state.clear()             # ← ОБЯЗАТЕЛЬНО
await render_card(...)

# Cancel (кнопка ❌ Отмена)
await state.clear()             # ← ОБЯЗАТЕЛЬНО
await render_back_to_card(...)

# Error (domain exception)
try:
    await save_event(event)
except DomainError:
    await state.clear()         # ← ОБЯЗАТЕЛЬНО даже на ошибке
    await show_error(...)
    return
```

**Страховочный TTL 7 дней** на FSM-ключи (в дополнение к `state.clear()` в handler'ах):

```python
# main.py — настройка RedisStorage
from aiogram.fsm.storage.redis import RedisStorage, DefaultKeyBuilder

storage = RedisStorage.from_url(
    settings.redis_url,
    key_builder=DefaultKeyBuilder(with_destiny=True, with_bot_id=True),
    state_ttl=timedelta(days=7),    # ← новое
    data_ttl=timedelta(days=7),     # ← новое
)
```

Если trainee бросила flow на полпути (вышла из Telegram, перезагрузила телефон) — через 7 дней её FSM-ключи испарятся сами. Если вернётся раньше 7 дней — flow продолжится с того же шага (persistence работает). Это защита от "забытых" flow, не замена `state.clear()`.

Тесты на каждый flow-конструктор обязательно проверяют: после `on_save` / `on_cancel` / ошибочного пути `state.get_state() is None` и `state.get_data() == {}`.

#### Правило 3: запрещённые паттерны

- ❌ **Module-level dict/set с данными пользователей** — `_last_filter_date: dict[int, str] = {}` и подобное. Всё на Redis.
- ❌ **Redis List/Set без ограничения длины** — `LPUSH` без соответствующего `LTRIM` или TTL → растёт бесконечно. Либо фиксированная длина (`LTRIM 0 99`), либо TTL, либо переосмыслить структуру.
- ❌ **Redis-ключи без TTL и без явного cleanup-триггера** — "забытые" ключи. Добавляя новый ключ, если он не пишется только один раз на всю жизнь trainee (как `pot:session`), ставь TTL.
- ❌ **Кэш flow-состояния в closure / провайдере / `@lru_cache`** — любая структура в памяти процесса помимо Redis = потеря state при рестарте. Строго `state.update_data(...)` для всего что между шагами.
- ✅ **Единственное исключение — transient в памяти:** `_pending: set[asyncio.Task]` (держит strong refs на задачи + `task.add_done_callback(set.discard)` само чистит) и `TTLCache` от `cachetools` в middleware (денайнутые пользователи, где промах после рестарта допустим). Всё остальное — Redis.

#### Правило 4: периодическая ревизия ключей

Раз в квартал (или при добавлении новой Phase) — `redis-cli --scan | head -n 10000 | awk -F: '{print $1":"$2}' | sort -u` покажет префиксы. Каждый префикс должен быть в таблице из Правила 1. Если появился неизвестный — найти кто создаёт и либо добавить cleanup, либо удалить код.

Для прод-мониторинга: Grafana panel с `redis_db_keys{db="0"}` — если растёт монотонно без плато, значит что-то копится без cleanup.

---

## 7. Middleware + Thread Filter

### 7.0 Event isolation — required для FSM state

В `Dispatcher` обязательно включить **event isolation** — Redis SETNX-lock по FSM-ключу `(bot_id, chat_id, user_id, thread_id)`:

```python
# main.py (update в create_dp)
from aiogram.fsm.storage.redis import RedisStorage

storage = RedisStorage.from_url(settings.redis_url, ...)
dp = Dispatcher(
    storage=storage,
    fsm_strategy=FSMStrategy.USER_IN_TOPIC,
    events_isolation=storage.create_isolation(),   # ← обязательно
)
```

**Что делает:** пока handler с FSM-ключом X работает — следующий update для того же X ждёт завершения (до 60 сек default). Защищает state от параллельного доступа.

**Почему нужно в дополнение к существующему `ThrottleMiddleware`:**

| Механизм | Защищает от | Ключ блокировки | Когда хватает |
|---|---|---|---|
| `ThrottleMiddleware` (libs) | Даблклик на **одну и ту же** кнопку | `(user_id, callback_data)` | Быстрые handler'ы без длительной работы |
| `events_isolation` | Параллельных handler'ов для **одного state** (разные кнопки) | FSM storage key | Handler'ы с LLM-call'ами, мульти-step транзакциями |

**Пример где throttle не помогает:** trainee жмёт `[✅ Сохранить]` → handler вызывает LLM (3 сек) → в это время жмёт `[✏️ Исправить]` (другая callback_data — throttle пропускает). Без isolation оба handler'а выполняются параллельно, FSM state портится. С isolation — второй handler ждёт окончания первого.

Для potential **критично** из-за LLM-call'ов в FSM+LLM флоу (12 инстансов) и мульти-event транзакций (§3.7, 5 действий).

### 7.1 Переиспользуем as-is

**`ManagerAccessMiddleware`** — параметризован через конструктор:
```python
ManagerAccessMiddleware(
    no_access_text=AccessTemplates.no_access,
    deactivated_text=AccessTemplates.deactivated,
    allowed_roles=frozenset({ManagerRole.TRAINEE}),
    data_key="trainee",
)
```

Две кэш-структуры (`_denied` / `_allowed`) работают независимо для potential-роутера — свой экземпляр middleware, свои TTLCache. Никакой «общий кэш между call_bot и potential» не нужен.

**`ContentFilterMiddleware`** — набор `ContentRule` по FSM-state. Для каждой `StatesGroup` в `potential/features/potential_pipeline/states.py`:

```python
rules = {
    # 12 text-input flows — все разрешают только "text"
    NotTreatedSG.waiting_input.state: ContentRule(
        frozenset({"text"}),
        AnalysesTemplates.not_treated_send_text(),
    ),
    NotTreatedSG.waiting_manual.state: ContentRule(
        frozenset({"text"}),
        AnalysesTemplates.not_treated_send_text(),
    ),
    # ... 22 FSM-состояния (12 × 2 step'a + manual + confirm)
    #
    # 9 date-picker flows — блокируют ВСЕ сообщения (календарь только callback'и)
    WaitingPeriodDateSG.waiting_date.state: ContentRule(
        frozenset(),  # пусто = блокируем всё
        PeriodTemplates.use_calendar_buttons(),
    ),
    # ...
}
```

### 7.2 Thread Filter — новый

Handlers в potential должны срабатывать **только в топике Потенциальных**, не в топике Обзвон. Решение — фильтр на router:

```python
def setup() -> Router:
    router = Router(name="selection_pipeline")

    # Access middleware
    router.message.outer_middleware(ManagerAccessMiddleware(...))
    router.callback_query.outer_middleware(ManagerAccessMiddleware(...))

    # Thread filter — отличает топик Потенциальных от других.
    # thread_id у trainee — свой, хранится в Redis при создании топика.
    # Фильтр вычисляет в рантайме: берём thread_id из event, сравниваем с сохранённым в Redis.
    router.message.filter(PotentialTopicFilter())
    router.callback_query.filter(PotentialTopicFilter())
    ...
```

**`PotentialTopicFilter`** (новый, в `potential/features/potential_pipeline/filters.py`):
```python
class PotentialTopicFilter(BaseFilter):
    async def __call__(
        self,
        event: Message | CallbackQuery,
        session: FromDishka[RedisPotentialSession],  # ← inject
    ) -> bool:
        # Получить thread_id из event + сравнить с Redis
        ...
```

Альтернатива: положить thread_id в message chain через middleware + проверять в фильтре. Выбор решения — вопрос имплементации, но архитектурно: **thread filter — обязательный**, без него handler'ы сработают в топике Обзвона.

### 7.3 Callback answer — `pre=True` по умолчанию, `pre=False` для disabled-кнопок

В call_bot уже зарегистрирован `CallbackAnswerMiddleware(pre=True)` — отвечает на `CallbackQuery` мгновенно, до запуска handler'а. Крутилка на кнопке пропадает сразу, UX отзывчивый. Для potential — переиспользуем тот же middleware.

**Но:** для "красных" disabled-кнопок (§3.9 — `[🏁 Финал]` когда условия не выполнены, `[📜 История]` когда история пустая, `[🗑 Сбросить]` когда фильтр не выбран, фильтр-категория со счётчиком 0) нужен **попап с динамическим текстом** (`"⚠️ Доступно после курса коки + успешных анализов"` и т.д.). С `pre=True` это невозможно — middleware уже ответил.

**Решение:** per-handler флаг `@flags.callback_answer(pre=False)` — для handler'ов disabled-кнопок. Middleware отвечает после handler'а, handler задаёт `callback_answer.text` перед выходом.

```python
from aiogram.dispatcher.flags import flags
from aiogram.utils.callback_answer import CallbackAnswer

@router.callback_query(PotCard.filter(F.action == CardAction.FINAL))
@flags.callback_answer(pre=False)
@inject
async def on_final(
    callback: CallbackQuery,
    callback_data: PotCard,
    state: FSMContext,
    callback_answer: CallbackAnswer,
    fetcher: FromDishka[CardDataFetcher],
) -> None:
    data = await state.get_data()
    contact_id = data["contact_id"]
    card = await fetcher.fetch(contact_id)
    if not card.coke_finished or not card.analyses_ok:
        callback_answer.text = "⚠️ Доступно после курса коки + успешных анализов"
        return
    # ... normal flow: render sub-card финала
```

**Декоратор order (критично, из `callback-queries.md`):** `@router.callback_query(...)` → `@flags.callback_answer(...)` → `@inject` → `async def`. Нарушение порядка → middleware не видит флаг.

**Правило:** по умолчанию handler'ы наследуют `pre=True` (ничего делать не надо). Только handler'ы с возможной disabled-веткой ставят `@flags.callback_answer(pre=False)` + параметр `callback_answer: CallbackAnswer`.

Disabled-ветки в potential (из main-card.md / potential-list-ui.md):
- `[🏁 Финал]` — коки не допиты или анализы не ok
- `[📜 История]` — история пустая (только `added_to_pipeline`)
- `[⏳ Месячные]` / `[🧪 Анализы]` / `[💭 Другое]` — active other / active A/B (эксклюзивность треков)
- `[🗑 Сбросить]` в фильтре — ни одна категория не выбрана
- Фильтр-категория со счётчиком `(0)`
- `[↩️ В обзвон]` при `🔴 Не подходит` (врач запретил)

Остальные ~85% handler'ов — обычный `pre=True`, код проще.

---

## 8. DI Providers (полный список)

| Провайдер | Scope | Предоставляет | Зависит от |
|---|---|---|---|
| `PotentialSessionProvider` | APP | `RedisPotentialSession` | `Redis` |
| `CandidateEventsProvider` | REQUEST | `CandidateEventsRepository` → `AnyOf[EventReader, EventWriter, EventBulkReader]` | `Pool` |
| `ContactPotentialProvider` | REQUEST | `ContactPotentialReader` | `Pool` |
| `ListServiceProvider` | REQUEST | `ListPageService` → `ListPageFetcher` | `EventBulkReader`, `ContactPotentialReader`, `ContactPhoneReader` (из call_bot), 3 track computer references |
| `TopicServiceProvider` | REQUEST | `PotentialTopicService` → `TopicEnsurer` (shared Protocol) | `Bot`, `RedisPotentialSession` |
| `LLMNormalizerProvider` | APP | `LLMNormalizer` | `Settings`, `httpx.AsyncClient` |

Track computer не нужен через DI — это чистые функции, импортируются напрямую.

`get_all_providers()` в `potential/providers/__init__.py` автодискавер — аналогично `call_bot/providers/__init__.py`.

---

## 9. Reuse из `call_bot/` (что импортируем)

| Что | Откуда | Зачем |
|---|---|---|
| `Contact` | `call_bot.models.contact` | Read-only модель контакта для карточки и списка |
| `ContactByIdReader` | `call_bot.repositories.protocols` | Чтение контакта по id (REQUEST scope, шарится) |
| `ContactPhoneReader` | `call_bot.repositories.protocols` | Телефоны для рендера шапки карточки |
| `ContactStatusWriter` (новый?) | `call_bot.repositories.protocols` | UPDATE contact.status → IN_PROGRAM / ARCHIVED |
| `ContactFieldUpdater` | `call_bot.repositories.protocols` | Для `[✏️ Изменить]` Mini App формы — уже есть |
| `ManagerAccessMiddleware` | `libs.middleware.feature.manager_access` | Access-гвард (через libs, не call_bot) |
| `ContentFilterMiddleware` | `libs.middleware.dialog.content_filter` | FSM-based content filter |
| `primary_phone` | `call_bot.models.contact_phone` | Выделение основного телефона из списка |
| `_lang_var` | `libs.i18n` | Язык trainee для LLM target lang |

**Что call_bot НЕ импортирует из potential:** ничего напрямую. Связь только через интерфейсы в `libs/`:
- `disposition_service` (call_bot) зависит от `TopicManager(Protocol)` из `libs/telegram/protocols.py`
- Имплементация `TopicManager` — `potential/services/topic_service.py::PotentialTopicService`
- Связь провайдером `TopicServiceProvider` в `potential/providers/`
- Protocol в `libs/` потому что Private Chat Topics — общий Telegram паттерн, visa_bot / другие боты могут реализовать свой `TopicManager` без зависимости от potential

Это классический **Dependency Inversion** — consumer (call_bot) зависит от абстракции (`TopicManager` в libs), а не от реализации. Чистое Protocol-based DI.

---

## 10. Миграция БД

### 10.1 Структура

```sql
-- db/migrations/potential/001_init.sql

-- Денормализация: дата текущего попадания контакта в воронку.
-- Обновляется в той же транзакции что INSERT added_to_pipeline event (см. §3.7).
-- Для повторных попаданий (после contact_returned_to_queue) — перезаписывается.
-- Используется для сортировки списка "новые сверху" без JOIN к candidate_events (см. §5.5).
ALTER TABLE call_bot.contacts
    ADD COLUMN IF NOT EXISTS pipeline_added_at timestamptz;

-- candidate_events (append-only)
CREATE TABLE IF NOT EXISTS call_bot.candidate_events (
    id          bigserial PRIMARY KEY,
    contact_id  bigint NOT NULL REFERENCES call_bot.contacts(id) ON DELETE CASCADE,
    event_type  text NOT NULL,
    payload     jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at  timestamptz NOT NULL DEFAULT now(),
    created_by  bigint  -- telegram_id trainee или NULL для системных
);

CREATE INDEX IF NOT EXISTS idx_events_contact
    ON call_bot.candidate_events(contact_id);

CREATE INDEX IF NOT EXISTS idx_events_contact_created_desc
    ON call_bot.candidate_events(contact_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_events_type
    ON call_bot.candidate_events(event_type);

-- Частичный индекс для быстрого списка Потенциальных (см. §5.5)
CREATE INDEX IF NOT EXISTS idx_contacts_pipeline_active
    ON call_bot.contacts (assigned_to, pipeline_added_at DESC)
    WHERE status IN ('hot', 'warm')
      AND archived_at IS NULL
      AND in_program_at IS NULL;

-- contacts_trash — проверить что существует, добавить если нужно
-- Двуязычность хранится прямо в candidate_events.payload: `reason_ru` + `reason_uz` + `original_lang`
-- (см. §3.12 — LLM возвращает обе версии одним вызовом через structured output).
-- Отдельная таблица переводов не нужна.
```

Схема `call_bot` используется (не создаём отдельную `potential`) — потому что `candidate_events` ссылается на `call_bot.contacts` через FK, и логически это одна и та же БД одного бота.

### 10.2 Изменение `db/migrate.py`

```python
# было:
MIGRATIONS_DIR = Path("db/migrations/call_bot")

# станет:
MIGRATION_NAMESPACES = {
    "call_bot": Path("db/migrations/call_bot"),
    "potential": Path("db/migrations/potential"),
}

# applied_migrations теперь (namespace, filename) PK
# новая миграция (добавляется заранее):
ALTER TABLE applied_migrations
    ADD COLUMN namespace text NOT NULL DEFAULT 'call_bot';
ALTER TABLE applied_migrations
    DROP CONSTRAINT applied_migrations_pkey;
ALTER TABLE applied_migrations
    ADD PRIMARY KEY (namespace, filename);
```

---

## 11. Изменения в `call_bot/` (попутный рефакторинг)

Переход на Private Chat Topics + интеграция potential + демонтаж Google Sheets требуют изменений в call_bot. Это не отдельный feature request — это часть работы по potential.

### 11.1 Thread-aware router

Сейчас `call_bot/features/trainee/__init__.py` фильтрует только `F.chat.type == ChatType.PRIVATE`. После миграции на топики в DM trainee два топика (`📞 Обзвон` + `⭐ Потенциальные`) — нужно чтобы хендлеры call_bot работали **только** в `📞 Обзвон`, хендлеры potential — только в `⭐ Потенциальные`.

**Решение — generic topic filter в `libs/telegram/filters.py` (новый файл):**

```python
# libs/telegram/filters.py
from collections.abc import Awaitable, Callable
from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message

type ThreadIdReader = Callable[[int], Awaitable[int | None]]

class TopicFilter(BaseFilter):
    """Пропускает событие только если message_thread_id совпадает с expected.

    Если expected_thread_id is None (до миграции на топики) — пропускает всё.
    """
    __slots__ = ("_reader",)

    def __init__(self, reader: ThreadIdReader) -> None:
        self._reader = reader

    async def __call__(self, event: Message | CallbackQuery) -> bool:
        tid = event.from_user.id if event.from_user else None
        if tid is None:
            return True
        expected = await self._reader(tid)
        if expected is None:
            return True  # pre-migration compatibility
        actual = _extract_thread_id(event)
        return actual == expected
```

**Применение:**
- `call_bot/features/trainee/__init__.py` — `TopicFilter(reader=session.get_call_topic_thread_id)`
- `potential/features/potential_pipeline/__init__.py` — `TopicFilter(reader=session.get_potential_topic_thread_id)`

### 11.2 Расширение `RedisTraineeSession`

Добавляются поля + методы:

```python
# call_bot/repositories/redis_session.py
async def save_call_topic_thread_id(self, tid: int, thread_id: int) -> None: ...
async def get_call_topic_thread_id(self, tid: int) -> int | None: ...
```

Хранится в том же hash `call:session:{tid}` рядом с существующими полями (`batch`, `msg_id` и т.д.). Potential имеет свой `potential_topic_thread_id` в `pot:session:{tid}`.

### 11.3 Изменения в `/start` handler trainee

**`call_bot/features/trainee/handlers/start.py`:**

```python
# после существующего reset + reconcile:
thread_id = await topic_manager.ensure_call_topic(telegram_id)  # создать если нет
await trainee_session.save_call_topic_thread_id(telegram_id, thread_id)

# отправить онбординг в этот thread:
await send_onboarding(message, telegram_id, trainee_session, thread_id=thread_id)

# проверить воронку для recovery ⭐ Потенциальные:
has_candidates = await contact_reader.has_candidates_in_pipeline(telegram_id)
if has_candidates:
    await topic_manager.ensure_potential_topic(telegram_id)
```

Новая DI-зависимость в start handler: `TopicManager(Protocol)` из `libs/telegram/protocols.py`.

### 11.4 Триггеры создания `⭐ Потенциальные`

**`call_bot/services/disposition_service.py`:**

После `apply_disposition` если disposition ∈ `{wants_program, thinking, manually_added}`:

```python
try:
    await self._topic_manager.ensure_potential_topic(telegram_id)
except TopicCreationError:
    logger.warning("topic_create_deferred", telegram_id=telegram_id)
    # не откатываем — диспозиция сохранена, топик создастся позже
```

DI: добавить `TopicManager(Protocol)` в `DispositionService.__init__`.

**`call_bot/api/routes/webapp/contact.py`:**

После создания контакта через Mini App (`manually_added`) — тот же вызов `topic_manager.ensure_potential_topic(tid)` с тем же fallback.

### 11.5 Рендер — `message_thread_id` в send_message

`edit_message_text` не требует thread_id (определяется по message_id). Но `send_message` нужен thread_id.

Все точки вызова `send_message` в call_bot trainee:
- **Онбординг в `/start`** — 3 сообщения, передавать `message_thread_id=call_topic_thread_id`
- **Reply на ContentFilterMiddleware** — ошибки формата (удаляются через schedule_delete) — thread_id из события

### 11.6 Google Sheets демонтаж — выполнен отдельной фазой

Демонтаж Google Sheets (пакет `libs/google_sheets/`, `SheetsReportService`, `DispositionReporter` protocol, `NoEmailError`, поле `spreadsheet_id`, 6 настроек, зависимости `gspread` / `google-auth-oauthlib`) — **уже сделано**, см. серию коммитов `refactor(s1a):` на `master`. `add_trainee` flow **не трогали** — осталось 6 шагов как было. Далее по тексту архитектуры все упоминания Sheets — исторические.

### 11.7 Тесты для potential (новая инфраструктура)

- `tests/call_bot/features/trainee/` — добавить `message_thread_id` в UpdateBuilder + mock `TopicManager`
- `tests/call_bot/services/test_disposition_service.py` — проверить вызов `topic_manager.ensure_potential_topic`
- `tests/call_bot/api/routes/webapp/test_contact.py` — то же для manually_added
- `tests/mock_server/` — проверить что ChatState корректно моделирует `message_thread_id`

### 11.8 Документация / rules

**`.claude/rules/`:**
- `project-structure.md` — добавить `libs/telegram/` (topics, filters, edit_message, protocols)
- `database.md` — актуализировать описание `managers` таблицы под 12 колонок (уже сделано в S1a)
- `dependency-injection.md` — добавить `TopicManager(Protocol)` + его имплементацию
- `handlers.md` — обновить про `message_thread_id` в send_message + topic filters

### 11.9 Объём изменений

| Категория | Удаляем | Добавляем | Изменяем |
|---|---|---|---|
| Google Sheets демонтаж | ~15 файлов | 1 миграция | ~5 файлов |
| Thread filter + topic creation triggers | 0 | 1 filter (libs/telegram/filters.py) | ~6 файлов |
| Redis session расширение | 0 | 0 | 1 файл |
| add_trainee 5→3 шагов | ~4 файла | 0 | 2 файла |
| Тесты | ~8 | ~5 (новые) | ~15 |

**Итого:** ~30 файлов в call_bot + весь potential пакет (~60 файлов).

---

## 12. Scope guardrails — что мы НЕ делаем

Чтобы не утечь в фичеризм. Эти ограничения — явная договорённость (см. `potential-pipeline.md`, `potential-list-ui.md`, feedback-мемори):

- ❌ **Нет owner UI в боте** — owner через SQL/analytics
- ❌ **Нет Google Sheets интеграции** — удаляется в рамках этой работы (`sheets_report_service.py` и т.д.)
- ❌ **Нет bulk actions** в списке — только поштучно через карточку
- ❌ **Нет notifications / reminders** — никаких push'ей trainee о задачах
- ❌ **Нет авто-архивации** залежавшихся `🔴 Не подходит` — owner сам говорит trainee
- ❌ **Нет авто-переназначения** контактов между trainee — только SQL вручную
- ❌ **Нет валидации дат** в календаре — trainee осознанно выбирает
- ❌ **Нет real-time обновлений** списка — fresh-on-click, не push
- ❌ **Нет визуального сигнала "простаивает"** — через фильтр `💤 Простаивают`
- ❌ **Нет истории для trainee** на уровне пользователя ("мои результаты") — только `[📜 История]` одной девушки
- ❌ **Нет отката финальных решений** (Попала / Не попала / Не подходит) — только SQL для owner
- ❌ **Нет dual-write с Google Sheets во время релиза** — принимаем риск. Workflow: commit в master → проверяем на dev → deploy в prod. Откат при сбое = deploy прошлой версии + ручной SQL fix данных если критично. Sheets демонтируется сразу, без переходного периода

---

## 13. Решённые вопросы (из прошлых обсуждений)

1. **`_edit_message` в `libs/`** ✅ — выносим в `libs/telegram/edit_message.py`, call_bot и potential импортируют оттуда. Попутный мини-рефакторинг `call_bot/features/trainee/render_card.py`.

2. **`TopicManager` Protocol + обёртки — в `libs/`** ✅ — низкоуровневые Bot API вызовы (`create_topic`/`hide_topic`/`unhide_topic`/`delete_topic`) + Protocol контракт живут в `libs/telegram/topics.py` и `libs/telegram/protocols.py`. Доменная оркестрация (Redis записи, retry-политика) — в `potential/services/topic_service.py::PotentialTopicService`.

3. **Disposition → topic creation (транзакционность)** ✅ — `ensure_topic` c `@stamina.retry(attempts=3)`; если все ретраи упали — НЕ откатываем БД, логируем error. Топик создастся при следующей диспозиции / Mini App действии / `/start` в `📞 Обзвон`. Диспозиция в БД ценнее моментального UI.

4. **Миграция существующих Потенциальных на момент деплоя** ✅ — разовый SQL-скрипт в `001_init.sql` генерирует `added_to_pipeline` события для всех существующих `contacts.disposition IN (...) AND assigned_to IS NOT NULL`. Sheets-состояние (анализы/коки) не переносится — trainee заново назначит. Детали в §6.8.

5. **Три точки создания `⭐ Потенциальные`** ✅ — (1) сохранение диспозиции в `📞 Обзвон`, (2) `manually_added` через Mini App, (3) `/start` в `📞 Обзвон` если в БД есть девушки trainee в воронке. Детали в §6.2.

## 14. LLM provider — исследование по узбекскому

### 14.1 Что известно из peer-reviewed исследования (2025)

Статья [Tandfonline 2025: "Investigating linguistic errors in LLM generation of Uzbek text"](https://www.tandfonline.com/doi/full/10.1080/23311983.2025.2600519) протестировала три модели (GPT-5, Gemini 2.0 Pro, LLaMA 4) на корпусе из 240 узбекских выводов.

**Ключевые выводы исследования:**
- **Все три модели** показывают **систематические ошибки** в core grammar узбекского
- Морфологические ошибки = **>33% всех выходов**
- Конкретные проблемы для всех моделей:
  - Порядок суффиксов
  - Vowel harmony (гармония гласных)
  - Согласование (agreement)
  - **Различение sen/Siz** — формальное/неформальное обращение
- Поверхностная беглость — OK. Глубокая грамматика — поломана

**`sen/Siz` критичен для нас:** медицинская тема, разговор с женщинами — нужен вежливый `Siz`. Но LLM систематически ошибаются. Это **не решается выбором модели** — все ошибаются одинаково.

### 14.2 Practical implication

Поскольку **разница между моделями на uz — маленькая** (все ~одинаково плохи в грамматике, ~одинаково хороши на поверхностном уровне):

- Выбор модели определяется **инфраструктурой и ценой**, а не качеством
- **Fallback на trainee manual-correction (Шаг 2а в FSM+LLM паттерне) — обязателен** — уже есть в спеке `potential-pipeline.md`, не случайно
- Trainee всегда видит результат LLM и может исправить → ошибки LLM не ломают UX

### 14.3 Решение — Gemini 2.5 Flash-Lite

Почему:
1. **Инфра уже есть** — `libs/ocr/gemini_service.py` с `google-genai` SDK, API key в env
2. **Дешевле всех** — ~$0.02/$0.08 per 1M tokens (input/output); на нашем объёме ~$0.20/месяц
3. **Translation-optimized** — по документации Google оптимизирован под latency-sensitive tasks типа перевода
4. **Не хуже альтернатив на uz** — peer-reviewed benchmark показал что все топ-модели одинаково ошибаются на uz

Не выбираем:
- **Claude Haiku 4.5** — документация Anthropic явно пишет "trailing premium models" на multilingual, strong только на English/French/German/Spanish/Portuguese/Japanese/Chinese/Korean. Uzbek в их benchmark'ах отсутствует
- **GPT-5 nano** — новый SDK + новый key + тесты = 2 дня работы без доказанной пользы
- **LLaMA через Ollama** — локальная модель уступает всем трём коммерческим

### 14.4 Fallback план

Если на проде выясним что качество Gemini Flash-Lite неприемлемо:
1. `LLMNormalizer(Protocol)` — swappable через DI
2. Заготовлены альтернативные implementations: `GeminiFlashNormalizer` (полноразмерный Flash), `ClaudeHaikuNormalizer`
3. Смена провайдера — через `LLMNormalizerProvider.__init__` параметр
4. В плане имплементации — **Фаза 0.5 "тест Gemini Flash-Lite на 50 реальных uz фразах"**. Если <70% качество → попробовать Flash (больше) или Claude Haiku 4.5

---

## 15. Открытые вопросы (решим на этапе плана)

1. **`ALTER TABLE applied_migrations`** — техническая деталь runner'а миграций (10 строк Python в `db/migrate.py`). На архитектуру не влияет.

---

## 16. Переиспользование — итоговая сводка

| Паттерн/Компонент | Где реализован | Кто использует |
|---|---|---|
| `TextInputWithLLMFlow` | `libs/flows/text_input_llm.py` | 12 мест в potential |
| `DatePickerFlow` | `libs/flows/date_picker.py` | 9 мест в potential |
| `compute_track_a/b/c` | `potential/services/track_state/` | render main card + list service |
| `ManagerAccessMiddleware` | `libs/middleware/feature/manager_access.py` | call_bot/trainee + potential/potential_pipeline |
| `ContentFilterMiddleware` | `libs/middleware/dialog/content_filter.py` | call_bot/trainee + potential + call_bot/topic |
| `_edit_message` | `libs/telegram/edit_message.py` | call_bot/trainee + potential |
| Низкоуровневые Topic API | `libs/telegram/topics.py` | potential + потенциально другие боты |
| `TopicManager(Protocol)` | `libs/telegram/protocols.py` | call_bot disposition-сервис (consumer) + `PotentialTopicService` (implementation) |
| `PotentialTopicService` (доменная оркестрация) | `potential/services/topic_service.py` | disposition (call_bot через Protocol) + архив/обзвон/финал (potential) |
| `LLMNormalizer` | `potential/services/llm_normalizer.py` (или `libs/llm/` если используется за potential) | 12 FSM+LLM flows |

**Итого экономим** ~500-700 строк копипасты vs подход "делай всё явно в каждом флоу".

---

## 17. Следующие шаги

1. ✅ Архитектурная спека записана и согласована пункт за пунктом
2. ✅ **Phase S1b — DONE (2026-04-21).** План: `docs/plans/2026-04-21-phase-s1b-potential-foundation.md`. Реализовано: `potential/` package (models, repositories, services, providers, features), `libs/telegram/` (topics/protocols/filters/edit_message), `libs/common/time.py`, миграции `db/migrations/potential/001_init.sql` + `db/migrations/call_bot/003_applied_migrations_namespace.sql`, `CallTopicService` в call_bot, интеграция disposition + webapp contact + trainee /start. 1439 тестов проходят.
3. ✅ **Phase S2 — DONE (2026-04-21).** План: `docs/plans/2026-04-21-phase-s2-main-card-list.md`. Реализовано: расширен `TrackStateKind` на состояния S4-S6; пакет `potential/services/track_state/` (compute_track_a/b/c — пустые стабы, compute_finality + compute_card_mode полностью); `ListPageService.fetch_page` с 3-параллельным `TaskGroup` (page rows + counts + count_active); `TraineeCardService.fetch_card`; рендер списка (10 строк + 5 кнопок пагинации + кнопка фильтра) + рендер main card Режим 1 (+ баннеры Режимов 3/4/5); 5 `CallbackData` классов (≤21 байт каждый) + `CardSG.viewing` FSM; помощники `libs/telegram/colored_button.styled_button`, `potential/common/popup.popup_if`, `potential/common/hints.HintRule/compute_hint`. Handlers: `PotListPage`, `PotListOpen` (с `except* ContactNotFoundError`), `PotCard` (back_to_list + 7 popup-стабов), `PotFilter` (popup-стаб); обновлён /start (рендерит реальный список, если есть кандидатки). E2E scenario test пройден. 1548 тестов проходят.
4. ✅ Исследовать LLM для узбекского — зафиксировано в §14 (peer-reviewed 2025 исследование, выбрана Gemini 2.5 Flash-Lite по §14.3)
5. ✅ **Phase S3 — DONE (2026-04-21).** План: `docs/plans/2026-04-21-phase-s3-llm-and-flow-constructors.md`. Реализовано: `LLMNormalizer` Protocol (`potential/services/protocols.py`) + `GeminiLLMNormalizer` concrete (Gemini 2.5 Flash-Lite, structured output ru+uz в одном вызове, stamina retry_context 3× с экспоненциальным backoff на httpx/genai/pydantic, `asyncio.Semaphore(5)` для bounded concurrency, graceful degradation при исчерпании retries возвращает `NormalizedResult(llm_failed=True, reason_ru==reason_uz==original)`); три конструктора в `libs/flows/` (`TextInputWithLLMFlow` — 4-state FSM + LLM confirm + manual fallback, `DatePickerFlow` — wrapper над `aiogram_calendar.SimpleCalendar` с graceful locale fallback, `PreconfirmTextInputFlow` — step-0 suggestions + вложенный TextInputWithLLMFlow); `NormalizedPair` (Pydantic schema) + `NormalizedResult` (frozen slots dc) в `potential/models/llm.py`; `LLMNormalizerProvider` (APP, `AnyOf[LLMNormalizer, GeminiLLMNormalizer]`) auto-discovered. Вся логика FSM-флоу ложится в `RedisStorage` — restart-resilience verified тестом. `popup_if` + `compute_hint` из S2 переиспользуются. Логи `llm_call_succeeded/retried/failed`, `pipeline_flow_started/step/cancelled`, `date_picker_flow_started`. 44+ новых теста (models, service, provider, 3 flow constructors), включая property-based (hypothesis) и restart-resilience. Зависимость `aiogram-calendar>=0.6.0,<0.8.0` добавлена. Всего тестов: 1596.
6. ✅ **Phase S4 — DONE (2026-04-22).** План: `docs/plans/2026-04-22-phase-s4-track-a-period-coke.md`. Реализовано: `compute_track_a` полный event-fold (EMPTY/WAITING_PERIOD/COKE_ACTIVE/CLOSED_SUCCESS/CLOSED_NEGATIVE) с 4 hypothesis-property тестами; `PeriodTrackState` расширена 13 полями (expected/overdue_days/extension_count/waiting_event_id/coke_start/coke_day/coke_event_id/closed_at/closed_reason_code/coke_total_days/closed_reason_ru/uz); `ReasonCode` enum заполнен (PERIOD_STARTED/COKE_COURSE_FINISHED/PERIOD_CANCELLED/STOPPED_COKE), `TrackStateKind.COKE_CLOSED` удалён; `PeriodService` (6 методов: save_waiting_period/start_coke_from_waiting/reschedule_waiting/cancel_waiting_period/finish_coke/stop_coke) + 6 narrow ISP-протоколов + APP-scope provider; `libs/flows/date_picker.py::OnSelected` + `text_input_llm.py::cancel_to` расширены `entity_id` arg; `state.clear()` → `state.set_state(None)` на cancel путях (PM-S4-3 preserves FSM data); `build_track_a_line` — pure renderer для 8 main-card состояний; sub-cards `sub_period.py` + `sub_coke.py` с HintTables (waiting 5-rule, coke 3-rule); `PeriodSub` callback + 7 actions; dispatcher делегирует PotCard.PERIOD → handle_period_entry (inside S2's handle_pot_card_action, not sibling router — aiogram "first match wins"); 5 flow routers (period_waiting_picker, coke_start_picker, period_reschedule_picker, period_cancel_flow, coke_stop_flow) + sub_card_buttons (back/finish_coke); wire_track_a регистрируется в main.py lifespan после Dishka setup. 6 pre-mortem guard-rails (PM-S4-1..6) + 4 design гаrd-rails (PM-S4-7..10) задокументированы. E2E scenario: waiting → coke start → finished, cancel waiting, stop coke, reschedule — все проходят через реальный PeriodService + asyncpg Pool. 1699 тестов проходят (vs 1596 S3 baseline, +103 новых).
7. 🔜 **Phase S4b — Align potential with call_bot router pattern (pending).** План: `docs/plans/` (будет записан перед выполнением). Цель: рефактор `libs/flows/` contract (closure-based `on_save` → @inject handlers), перенос wiring из `main.py` lifespan обратно в `setup()` (как `call_bot/features/trainee/__init__.py`), добавление `ManagerAccessMiddleware` (security fix — sub-router работает без access control), wiring `TopicFilter` + нового `PrivateChatFilter` для изоляции топика. Подробности в `.claude/rules/development-plan.md` → Phase S4b. Бизнес-логика Track A (`compute_track_a`, `PeriodService`, renderers, templates, PM-S4-1..10) не меняется — только DI wiring + security.
8. ✅ **Phase S5 — DONE (2026-04-23).** План: `docs/plans/2026-04-22-phase-s5-track-b-analyses.md`. Реализовано: `compute_track_b` полный event-fold (EMPTY/ANALYSIS_ACTIVE/TREATMENT_ACTIVE/CLOSED_SUCCESS/CLOSED_NEGATIVE) с 6 hypothesis-property тестами + 22 сценариев; `AnalysisTrackState` расширена 18 полями (appointment + submitted + verdict + treatment + closed); `ReasonCode` enum заполнен 3 новыми кодами (NO_SHOW, NOT_TREATED, DOCTOR_REJECT), `TrackStateKind.TREATMENT_ACTIVE` добавлен; `AnalysisService` (9 методов: save_analyses_appointment/reschedule_analyses/mark_analysis_submitted/cancel_analyses_no_show/record_verdict_ok/record_verdict_treatment/record_verdict_rejected/prolong_treatment/cancel_treatment_not_treated) + 7 narrow ISP-протоколов + REQUEST-scope provider; 3 sub-card renderers (sub_analyses_waiting/sub_analyses_result/sub_treatment) с HintTables; track_b_line renderer для 14 main-card состояний; Mode 3 banner (`MainCardTemplates.mode_rejected_banner` уже из S2) + 7 мод-guard popup (popup_rejected_no_tracks/in_program/not_joined/other_active_blocks_ab/ab_active_blocks_other/archive_coming_soon/history_coming_soon); `TrackBSub` callback + 12 actions (`trkb:` prefix, ≤22 байта); 11 новых handler файлов в `track_b/` (dispatcher, analyses_picker (initial+retake), analyses_reschedule_picker, analyses_submit, analyses_cancel_flow, verdict_ok, verdict_treatment_flow (compound text+date), verdict_rejected_flow (2-event txn), treatment_retake_picker, treatment_prolong_flow (compound), treatment_cancel_flow, sub_card_buttons); `handle_pot_card_action` теперь делегирует ANALYSES → handle_analyses_entry (внутри S2 handler, "first match wins"); mode-guard блокирует PERIOD/ANALYSES/OTHER/FINAL клики на cached pre-final keyboards (PM-S5-9); `[🗑 В архив]` + `[📜 История]` в Mode 3 — стабы (S6/S7 wire реальные флоу); 12 PM-S5 pre-mortem hardening items документированы. Compound flows verdict_treatment + treatment_prolong — первые 2-stage flows (text + date); консумер вручную emit'ает calendar в stage 1 SAVE handler (без `create_date_picker_router` include — стадии 2 inline). 6 E2E scenarios через реальный AnalysisService + asyncpg Pool. AnalysisServiceProvider auto-discovered (REQUEST scope, AnyOf vends 7 protocols). visa_bot и contacts.rejected_at/archived_at/in_program_at column НЕ добавлены — статус выводится из событий.
9. ✅ **Phase S5b — DONE (2026-04-23).** План: `docs/plans/2026-04-23-phase-s5b-replace-topics-with-tabs.md`. Реализовано: форум-топики полностью удалены; единый private DM с persistent `ReplyKeyboardMarkup` на один button — противоположную вкладку (`📞 Обзвон` / `💎 Потенциальные`). Одно главное сообщение на чат, id хранится как `main_msg_id` в `RedisTraineeSession`. Новые поля: `active_tab` (obzvon|potential), `current_contact_id`, `keyboard_anchor_msg_id`. Вебхук CALL_END/CALL_ANSWER всегда пишет `RedisCallState`, но рендерит card только если `active_tab=="obzvon"` И `current_contact_id==webhook.contact_id` — иначе skip (новый `WebhookCardRenderer` инкапсулирует проверку). Онбординг (3-шаговый каскад + "Понял") удалён — `/start` сразу рендерит batch list. Tab-switch handlers (`F.text.in_(OBZVON_LABELS)` в trainee, `F.text.in_(POTENTIAL_LABELS)` в potential) диспетчеризируют переключение вкладок и рисуют корректный surface в `main_msg_id`. Dev `libs/dev/redis_hooks.py` теперь сохраняет `call:session:*` + `pot:session:*` через reload. Удалено: `libs/telegram/topics.py`, `libs/telegram/protocols.py`, `CallTopicService`/Provider, `PotentialTopicService`/Provider, `TopicFilter`, `TopicCreationError`, `topic_title()`, `TOPIC_*` константы, `OnboardingTemplates`, `_pending_topic_tasks` в webapp contact. `MainMessageService` (2 метода: render_main + install_initial_keyboard) + `WebhookCardRenderer` — новые координаторы (REQUEST scope).
10. ✅ **Phase S5c — DONE (2026-04-24).** План: `docs/plans/2026-04-24-phase-s5c-inline-tabs-batch-delete.md`. Реализовано: `ReplyKeyboardMarkup` из S5b заменён на **inline-tab anchor message** — отдельное сообщение над main_msg с двумя цветными `InlineKeyboardButton` (Bot API ≥ 9.4: active=`style="success"` зелёная / inactive=`style="primary"` синяя). Тап на неактивную → `editMessageReplyMarkup` на anchor (swap colours) + `editMessageText` на main (новое содержимое). Тап на уже активную → bilingual toast popup `Эта вкладка уже активна` / `Bu tab allaqachon faol`, без edits. Single `tab_switch_callback.py` handler на trainee router принимает оба target'а через `TabSwitch.filter()`; делегирует в `TabRenderCoordinator.switch_tab` (Facade — REQUEST scope, 7 deps: CardFetcher + ListPageFetcher + MainMessageService + 2 sessions + CallState + Settings). `/start` теперь atomically (a) `drain_legacy_keyboard_anchor` (one-shot S5b → S5c migration: HGET+HDEL via pipeline transaction=True) → (b) batch-delete всех tracked id из `cleanup_msg_ids` через `bot.delete_messages` чанками по 100 (Bot API ≤100 cap) → (c) если был legacy anchor, отправляет `ReplyKeyboardRemove` wipe (PM-S5c-3) → (d) install fresh anchor + main (оба id трекаются в `cleanup_msg_ids` для следующего `/start`). `RedisTraineeSession` поля: `anchor_msg_id` (заменил `keyboard_anchor_msg_id`), `cleanup_msg_ids` (новый Redis LIST `call:session:{tid}:cleanup`). Удалено: `tab_switch_to_obzvon.py`, `tab_switch_to_potential.py`, `main_reply_keyboard()`, `opposite_tab_label()`, `install_initial_keyboard()`. `MainMessageService` теперь имеет 3 метода: `install_main` → `(anchor_id, main_id)`, `update_anchor_tab(tid, active_tab)` (idempotent колор-swap), `render_main` (на flip также вызывает `update_anchor_tab`). PM-S5c-5: `update_anchor_tab` и `_batch_delete` НЕ глотают `TelegramForbiddenError` — пробрасывают для `@dp.errors`-handler. `TabSwitch` `CallbackData(prefix="tab")` живёт в `libs/templates/main_keyboard.py` рядом с `build_tab_row` (preserves libs-purity layering). 1551 теста проходят.
11. ✅ **Phase S6 — DONE (2026-04-25).** План: `docs/plans/2026-04-24-phase-s6.md` (review 18 skill subagents 2026-04-24, execution parallel subagents 2026-04-25). Реализовано: трек C ("Другое") + финализация (программа/не попала/архив/возврат в обзвон). Архитектура архива: один `id` живёт в `contacts` ↔ `contacts_trash` (миграция 005 убрала auto-id с trash, передаёт оригинальный contact.id), drop CASCADE с `candidate_events.contact_id` (история переживает архивацию), `assign_batch` фильтрует через `NOT EXISTS` финализационных событий. 4 новых сервиса: `OtherService` (Track C event-write, 4 метода), `FinaleService` (`mark_joined_program` транзакционный с DB-level dedup через partial UNIQUE index + `mark_not_joined_program` single-event без UPDATE contacts), `ArchiveService` (event + UPDATE status + `move_to_trash` в одной транзакции; doctor-reject reuse копирует `reason_ru`/`reason_uz` независимо), `ReturnToQueueService` (event + UPDATE contacts с `assigned_at=NULL`; status из LAST `added_to_pipeline`; `available_from = today + 30d` только в `contacts`). 2 pure-функции: `compute_track_c` (full event-fold, OtherTrackState с 11 полями, `ReasonCode.{DONE, OTHER_CANCELLED}`, reopen-after-close), `compute_finale_preconditions` (returns `FinalePreconditions` frozen dataclass; met=False если ANY финализационное событие; superseded `verdict=ok` при последующем `treatment_needed`/`rejected`). 3 S5c-discovered блокера зафиксированы первыми: `_NoExtrasCalendar` subclass (стрипает library Cancel/Today buttons из `aiogram_calendar.SimpleCalendar`), `contact_id` закодирован в каждой sub-card CallbackData (`PeriodSub`/`TrackBSub`/`TrackCSub`/`FinalSub` — фикс KeyError после fresh SAVE), `[◀ К списку]` в NORMAL+OTHER_ACTIVE main-card. Compound 2-stage flow для Track C (text+calendar): stage 1 SAVE пишет ZERO DB events (partial-flow safety), stage 2 делает re-fetch card + mode-stale guard + FSM validation. PreconfirmTextInputFlow consumers для archive (auto-criteria + doctor-reject reuse) и callback (history-last suggestion). Cross-trainee Redis cleanup `remove_contact_from_all_batches` (`pot:session:*` + `call:session:*`). Bilingual UI 100% (`_t(ru, uz)`, popup ≤ 200 chars, UZ ≠ RU snapshot tests). Subagent review 18 скиллов выявил 60+ findings (postgres CASCADE, design-patterns coordinator, async fire-and-forget, telegram callback budget) — все аккомодированы в плане до execution.
12. ✅ **Phase S7 — DONE (2026-04-26).** План: `docs/plans/2026-04-26-phase-s7.md`. Реализовано: история (sub-card с per-trainee session separators + truncation @3500 chars + кнопка `[📜 История]` красная при пустой истории), фильтры (10 категорий: TODAY/OVERDUE/WAITING_PERIOD/COKE/ANALYSES/OTHER/NEW/IDLE/REJECTED/NOT_JOINED + live counts через `FilterCountsService` 2-query budget + меню с цветными кнопками + reset/back), header `(matched/total • Фильтр: label)`, polish (page clamp на filter shrink), S6 follow-ups: F-Dedup-uniques (UniqueViolation→FinaleWriteError translation в mark_not_joined_program + return_to_queue) + F-Types (12 `original_lang: str → Literal["ru","uz"]` Protocols) + F-Simplifications (popup_archive_coming_soon dead-code removal) + F-ExceptStar partial (3 dispatcher entry-points: track_a/b/c). 4 новых service: `FilterCountsService` (REQUEST), `HistoryService` (REQUEST, facade over CardFetcher + ManagerListReader). `HistoryFetcher` + `FilterCountsReader` Protocols. `PotFilterMeta` (prefix `flm:`) + `PotFilterAction` (OPEN/RESET/BACK_TO_LIST). Pure functions: `matches_filter` (10-category dispatch), `build_session_segments` (PM-S7-5 synthetic head), `is_history_visible`, `format_event_line`. Bilingual UI 100%. Тесты: 2063+ (50+ new). Подробности — `docs/plans/2026-04-26-phase-s7.md`.
13. ✅ **Phase S8 — DONE (2026-04-26).** План: `docs/plans/2026-04-26-phase-s8.md` (16-skill review ledger, все 16 скиллов applied). Реализовано E2E QA automation поверх `tests/mock_server/`: (1) **Mock_server upgrade** — 4 валидатора (`callback_data ≤ 64 UTF-8 bytes`, `text ≤ 4096`, `caption ≤ 1024`, `parse_mode=HTML` allowlist) + `BotProfile` per-language storage для `setMyName/Description/ShortDescription` (заменили no-op stubs) + paired `getMy*` readers + `sendChatAction` endpoint. Validator returns транслируются в `TelegramBadRequest` через aiogram session — закрыло false-green класс багов PM-S8-1. (2) **Helper API** — 12 ассертивных helper'ов (`assert_button_style`, `assert_inline_keyboard_grid`, `assert_message_html_bold`, `assert_callback_answered_with_text`, `seed_fsm_state` через production `DefaultKeyBuilder(with_destiny=True, with_bot_id=True)`, `simulate_legacy_s5b_session` и др.) с pos+neg meta-тестами для каждого. (3) **`e2e_bot` fixture** в `tests/potential/scenarios/conftest.py` — boots production `create_dp(storage)` против `MockTelegramBot` (даёт `FSMStrategy.USER_IN_TOPIC`, `CallbackAnswerMiddleware(pre=True)`, `ThrottleMiddleware`, full middleware-chain). `_S8TestProvider` overrides ТОЛЬКО external boundaries (Pool/Bot/Redis/Storage/Settings/LLM/httpx); internal services + repos остаются real. `_filter_providers` отбрасывает InfraProvider/StorageProvider/UnitalkProvider/LLMNormalizerProvider чтобы override не конфликтовал. (4) **30 E2E сценариев** через 8 блоков (1.A full-flow, 1.B пагинация, 1.C filter UI, 1.F HTML escape, 1.H resilience + FSM round-trip) + source-grep drift-lock на 21 регистрацию `FlowStepAction.CANCEL`. (5) **Hybrid bug-tracking** — `docs/plans/BUGS-FOUND-IN-S8.md` с одним active xfail (`bug-S8-01`: `ContentFilterMiddleware` блокирует text в `VerdictTreatmentSG.waiting_input` — обнаружено `test_regression_S7uat.py`, кэп 5 xfail per PM-S8-14). Test-count 2065 → 2250 (+185 net). `fakeredis[lua]` добавлен (RedisEventIsolation требует EVALSHA). `aiogram>=3.27.0` (Bot API 9.6 types). Manual click-testing теперь optional pre-deploy sanity-check.

---

## 18. Pending tasks (не Phase 1, планы на будущее)

Задачи согласованы но **реализуются отдельно** от potential Phase 1. Зафиксированы здесь чтобы не потерять.

### 18.1 Trainee deactivation procedure

Когда owner переводит `managers.is_active = false` (trainee уволилась / временно отстранена) — нужно **полностью очистить её данные и перераспределить контакты**. Сейчас owner делает вручную через SQL. В будущем — команда в боте или UI.

**Что должно произойти:**

1. **Удалить все Redis ключи trainee:**
   - `pot:session:{tid}` — UI-состояние топика ⭐ Потенциальные (thread_id, msg_id, page, filter)
   - `call:session:{tid}` — состояние обзвона (batch, msg_id, onboarding)
   - `call:state:{tid}` — per-contact call state
   - `fsm:*:{tid}:*` — FSM state по всем сценариям
   - Если bot_id в ключе: pattern `SCAN` с `match`, `UNLINK` найденных ключей

2. **Освободить контакты в обзвоне:**
   ```sql
   UPDATE call_bot.contacts
   SET assigned_to = NULL, status = 'new'
   WHERE assigned_to = $tid AND status = 'assigned';
   ```
   Контакты возвращаются в пул для `batch-fetcher` (следующая trainee получит их).

3. **Передать девушки из Потенциальных другой trainee** (owner указывает кому — `new_tid`):
   ```sql
   UPDATE call_bot.contacts
   SET assigned_to = $new_tid
   WHERE assigned_to = $old_tid
     AND status IN ('hot', 'warm')
     AND archived_at IS NULL
     AND in_program_at IS NULL;
   ```
   Плюс для каждой переданной девушки — новое событие в `candidate_events`:
   ```json
   {
     "event_type": "contact_reassigned",
     "contact_id": 42,
     "payload": {
       "from_trainee_id": 8600100901,
       "to_trainee_id": 9700200902,
       "reason": "trainee_deactivated"
     }
   }
   ```
   Это даёт **audit-trail** — новая trainee видит в истории что девушку передали (не она "с нуля" начала).

4. **Скрыть топик ⭐ Потенциальные** у старой trainee через `editForumTopic(hidden=True)` или `deleteForumTopic`. Опционально — отправить прощальное сообщение в топик Обзвона.

5. **Добавить новое событие в `candidate_events`** для каждой переданной девушки — `contact_reassigned` (новый event_type, добавить в `db-schema.md` и `EventType` StrEnum).

### 18.2 Trainee activation (восстановление)

Обратный сценарий — когда `managers.is_active = false → true` (trainee вернулась). Пока ничего не делаем: topics/session создадутся заново при первом её действии. Если надо вернуть переданных девушек — owner вручную SQL (редко).

### 18.3 Реализация

**Не сейчас.** Phase 1 = базовый potential MVP. Deactivation procedure — отдельная задача после того как potential стабилизируется в проде. Оценка: 1-2 дня работы + тесты.

**Пока — workaround:** owner делает все 4 шага выше **через SQL руками**. В `README` или `docs/ops/deactivation.md` написать SQL-скрипт для owner'а как памятка.

## §19. ContentFilterMiddleware (Phase S9 — single global instance)

Phase S9 collapsed 13 per-router `ContentFilterMiddleware` instances (1 block-all on the trainee router + 12 text-only filters on potential text-input flows) into ONE global instance attached to `dp.message.outer_middleware`. `LangMiddleware` (which sets `_lang_var`) and aiogram's built-in `FSMContextMiddleware` (which populates `data["state"]`) both live on `dp.update.outer_middleware` and run before event-type dispatch, so by the time our middleware fires both ContextVars are ready.

### Registration recipe

```python
# 1. main.py::create_dp constructs the instance and attaches to dp.message.outer_middleware:
#    (NOT dp.update.outer_middleware -- event would be Update, not Message)
content_mw = ContentFilterMiddleware(default_msg=ContentFilterTemplates.use_menu_buttons())
dp["content_filter_mw"] = content_mw
dp.message.outer_middleware(content_mw)
# data["state"] is populated by aiogram's built-in FSMContextMiddleware
# (registered on dp.update.outer_middleware before event-type dispatch).

# 2. Lifespan forwards it to auto_discover:
content_mw = dp["content_filter_mw"]
call_routers = await discover_call_features(container, content_mw)
potential_routers = await discover_potential_features(container, content_mw)

# 3. Feature setup() forwards to register_all:
def setup(content_mw):
    register_all(router, content_mw)

# 4. register_all registers each text-input state:
def register_all(parent, content_mw):
    text_rule = ContentRule(frozenset({"text"}), ContentFilterTemplates.send_text())
    content_mw.register(VerdictTreatmentSG.waiting_input.state, text_rule)
    content_mw.register(VerdictTreatmentSG.waiting_manual.state, text_rule)
    # ... 22 more for 12 SGs total
```

### Command bypass

Messages whose `text` or `caption` starts with `/` bypass content filtering entirely (commands always reach handlers). This preserves `/start` onboarding and any future command surface, mimicking the OLD per-router design where `start_router` was a sibling without middleware.

### Architectural deviation rationale

Canonical aiogram (per [official docs](https://docs.aiogram.dev/en/latest/dispatcher/middlewares.html) and [MasterGroosha guide](https://mastergroosha.github.io/aiogram-3-guide/filters-and-middlewares/)) recommends per-router `outer_middleware` with local rules. We deviate for two reasons:

1. **Per-router isolation broke after S5b.** Before S5b each feature lived in its own forum topic, so per-router middleware never collided. After S5b/S5c removed topics (UX call documented in §17 row 9-10), trainee + potential pipeline live in the SAME private DM. The first sub-router's `rules=None` block-all middleware ate messages destined for the next sub-router's per-state rules — exactly the bug-S8-01 mechanism documented in `docs/plans/BUGS-FOUND-IN-S8.md`.

2. **The fallback message "Используйте кнопки меню" is a product UX requirement.** Trainees are first-time bot users; silent dispatcher-fallback is unacceptable. We need an active reply when a user types in a callback-only context. This rules out the alternative aiogram-canonical approach (`router.message.filter(F.text)` with no middleware + dispatcher fallback).

A single global middleware that knows ALL feature rules is the application-specific solution. The deviation is justified BUT must remain explicitly documented so future maintainers don't "fix" it back to the per-router pattern and re-introduce bug-S8-01.

### Drift-lock contract

`tests/libs/middleware/test_content_filter_drift.py` enforces three invariants on every CI run:

1. **Source-grep:** `re.compile(r"waiting_(input|manual)\s*=\s*State\(\)")` over `potential/features/potential_pipeline/handlers/` returns exactly 24 matches. New text-input flow lands → bump `EXPECTED_WAITING_STATE_COUNT` and `_TEXT_INPUT_GROUPS`.
2. **Live container:** boot the production Dispatcher via `create_dp(MemoryStorage())` + `auto_discover(content_mw=...)`, walk every `StatesGroup` subclass exported from `potential.features.potential_pipeline.handlers.*`, assert each `waiting_input` / `waiting_manual` State is in `dp["content_filter_mw"]._rules`.
3. **Cross-check:** live-container `len(_rules) >= EXPECTED_WAITING_STATE_COUNT` (catches a silently-skipped flow's `register_all`).


## §20 Card-context persistence (Phase S10)

Two stores hold per-trainee state across a card-view session:

| Store | Field | Lifecycle | Reader |
|-------|-------|-----------|--------|
| `RedisPotentialSession` | `opened_contact_id: int \| None` | set on `PotListOpen`; cleared on `BACK_TO_LIST`, on filter pick / reset (preserved through page navigation), and on `unlink` (deactivation cleanup) | `handle_pot_card_action` and every dispatch path that needs to know which contact the trainee is viewing |
| FSM `state.data` | `contact_id: int` | written by flow ENTRY handlers (`enter_period_picker`, `enter_analyses_picker`, `enter_other_flow`, `enter_archive_flow`, `enter_return_flow`); cleared by every flow's SAVE/CANCEL via `state.clear()` (39 call sites across `handlers/`) | flow internals only — date-picker SAVE, text-input LLM SAVE, picker confirm; NEVER the dispatch layer |

Rule: **the dispatch layer (`handle_pot_card_action`, all three track dispatchers, the two history handlers) reads `contact_id` from `RedisPotentialSession.opened_contact_id` only**. FSM is per-flow scratch and is gone the instant a SAVE fires. Adding a new `CardAction` does not require any FSM read at all — the resolved `contact_id` is passed down as a kw-only parameter from `handle_pot_card_action` into the dispatcher of choice.

### Tab-switch behaviour

`tab_render_coordinator._render_potential` clears `opened_contact_id` on switch INTO potential (it always renders the LIST, never a previously-open card). This is intentional: tab switch = navigation reset. `popup_contact_not_found` already covers a stale-card click on the obzvon side. The S10 spec text (`.claude/rules/development-plan.md`) initially proposed preserving the open card across tab switches; that idea was rejected in favour of the simpler "always render list" semantics — the bug repro never involved tab switching.

### Why the spec's proposed dedicated accessors were dropped

The S10 spec in `.claude/rules/development-plan.md` proposed adding `get_/set_/clear_current_contact_id` accessor methods to `RedisPotentialSession`. They were dropped per YAGNI: the field already existed (added in S2 as `opened_contact_id`) and `save_ui_state(...)` is the only writer in every callsite (each writer also touches `page` or `filter`, so dedicated accessors wouldn't simplify any callsite). The dispatch layer reads via `session.get_ui_state(tid)["opened_contact_id"]` — TypedDict access narrows correctly to `int | None`.

### Drift-lock test

`tests/potential/features/potential_pipeline/handlers/test_card_no_fsm_read.py` source-greps the 5 dispatch files for `state.get_data()` / `*.get("contact_id")` / `*["contact_id"]` and fails CI if any of them re-introduces the bug class. **Adding a new dispatcher** (e.g. hypothetical `track_d/dispatcher.py`) → add it to the `_SCOPE` tuple. Auto-discovery would mask the maintenance signal.

## §21 List view (Phase S11)

The trainee list (`💎 Потенциальные`) was overhauled per `docs/potential/potential-list-ui.md`. Pure UX/rendering refactor + filter consolidation; no DB schema changes, no new event types.

### Track-based grouping

`PriorityGroup` (potential/models/enums.py — 9-value IntEnum: NEW < WAITING_PERIOD < ANALYSES < TREATMENT < COKE < OTHER < IDLE < REJECTED < NOT_JOINED) drives both the visual order and the within-group sort. `compute_priority_group(row, today)` (potential/services/track_state/priority.py) short-circuits final modes (REJECTED, NOT_JOINED) before track inspection; otherwise dispatches by hottest active track via `pick_hottest_track` with tie-breaker A > B > C (PM-S11-13).

`compute_sort_key(row, today)` returns a 4-tuple `(group, within_group_key, -pipeline_ts, -id)`. The final `-id` element guarantees total ordering — sort is stable across re-renders even when every other field ties (PM-S11-5).

Both fields are precomputed once in `_build_candidate_row` and stored on `CandidateRow.priority_group` / `CandidateRow.sort_key`; renderers read the precomputed values (PM-S11-10). `ListPageService.fetch_page` sorts the full filtered list by `sort_key` BEFORE the filter slice, so within-group order stays stable across filter switches.

### Filter consolidation 10 → 5

`FilterCategory` was trimmed to `today_inbox` (NEW + overdue + today events) / `period` (Track A: WAITING_PERIOD + COKE_ACTIVE) / `analyses` (Track B: ANALYSIS_ACTIVE + TREATMENT_ACTIVE) / `idle` (all tracks CLOSED_*) / `finals` (REJECTED + NOT_JOINED merged). Default view = `today_inbox` on first render (spec §3.2 Inbox Zero).

Legacy 10-value Redis values are migrated by `parse_filter_or_default(raw)` (potential/services/track_state/filter_migration.py). Bare `FilterCategory(raw)` is FORBIDDEN in handler/coordinator code (drift-lock in `tests/potential/features/potential_pipeline/test_drift_locks_s11.py`).

### Pagination + refresh

Pagination buttons gain neighbour-icon hints: `◀` shows the priority-group icon of the last card on the previous page, `▶` shows the first card of the next page. `ListPageData` carries `prev_neighbour_row` / `next_neighbour_row` (PM-S11-3 spec §6.3) populated by `ListPageService.fetch_page` from the boundary indices.

Dead-end pagination uses sentinel callback values `page=0/-1/-2/-3` (each maps to a distinct bilingual popup). `handle_pot_list_page` short-circuits to `_DEAD_END_POPUP[page]()` when the value is non-positive; no fetch, no render.

`PotRefresh` (callback prefix `r`) re-renders preserving filter + page (subject to `fetch_page` page-clamp, so a shrunken set displays the last available page rather than empty).

### Track C ≤20-char list summary

`LLMNormalizer.normalize_short` (potential/services/llm_normalizer.py) compresses Track C descriptions to ≤20 chars per language. Hard `[:_SHORT_MAX].rstrip()` post-LLM clamp protects against PM-S11-2 hallucinations. `TextInputLLMConfig.llm_method: Literal["bilingual", "short"]` strategy lets each flow pick; Track C ENTRY (`other_text_flow.py`) sets `"short"`; all other flows default to `"bilingual"`. Drift-lock test asserts the Track C ENTRY config carries the new value.

### Presentation helpers

`relative_date.py`, `weekday.py`, `name_format.py` are pure presentation modules under `potential/features/potential_pipeline/render/` — no I/O, only `_lang_var` reads. `weekday.py` avoids `locale.setlocale` (process-wide global) by maintaining static RU/UZ maps. `name_format.shorten_name` handles 1-word (as-is), N-word (first + initials), hyphenated (one word), apostrophe-separated names; hypothesis-tested for PM-S11-7.
