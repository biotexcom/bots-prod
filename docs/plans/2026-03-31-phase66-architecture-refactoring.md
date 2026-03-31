# Phase 66: Architecture Refactoring — Extract Services + Split Render

> **Тип:** рефакторинг (без изменения бизнес-логики)
> **Причина:** аудит по python-layered-architecture выявил fat handlers с 7-8 DI-зависимостями, бизнес-логику в presentation layer, дублирование правила "mark + skip system errors"
> **Spec файлы для обновления после фазы:** `docs/call/trainee/call.md`, `docs/call/trainee/call-refresh.md`, `docs/call/trainee/contact-funnel.md`, `docs/call/trainee/sheets-sync.md` — обновить секции "Файлы" (новые сервисы + render split)

---

## Scope

7 конкретных изменений. Бизнес-логика не меняется — только перемещение кода между слоями.

### 1. CallService — extract из card.py:on_call + on_call_impl

**Что:** бизнес-логика инициации звонка переезжает из handler в сервис.

**Сейчас (card.py:on_call, строки 107–168):**
- Получает менеджера через `ManagerAuthChecker` → берёт `sip_line`
- Fallback на `settings.call.sip_line`
- Вызывает `on_call_impl()` → Unitalk API → map exceptions в CallError
- На `WRONG_PHONE`: `disposition_writer.move_to_trash()` (repo из handler!)
- `call_state.set_error()` или `call_state.set_calling()`
- Рендерит карточку

**Станет (services/call_service.py):**

```python
class CallService:
    __slots__ = (
        "_call_history", "_call_initiator", "_call_marker",
        "_call_state", "_disposition_writer",
        "_manager_reader", "_settings",
    )

    def __init__(
        self,
        call_initiator: CallInitiator,
        call_history: CallHistoryReader,
        call_state: RedisCallState,
        call_marker: ContactCallMarker,
        disposition_writer: ContactDispositionWriter,
        manager_reader: ManagerAuthChecker,
        settings: Settings,
    ) -> None: ...

    async def call(
        self, telegram_id: int, contact_id: int, phone: str,
    ) -> ContactState:
        """Инициировать звонок. Возвращает ContactState (CALLING или ERROR).

        Внутри:
        1. manager_reader.get_by_telegram_id(telegram_id) → sip_line (fallback settings)
        2. Unitalk direct_call → map exceptions в CallError
        3. WRONG_PHONE → disposition_writer.move_to_trash(contact_id, "dead_number", trashed_by=0)
        4. Ошибка → call_state.set_error() → return ContactState(before_call_error=error)
        5. Успех → call_state.set_calling(lang=_lang_var.get()) → return ContactState(started_at=now, phone=phone)

        Note: reads _lang_var ContextVar for language (set by LangMiddleware, propagated automatically).
        """
```

**Handler после (card.py:on_call):**

```python
async def on_call(
    callback: CallbackQuery,
    callback_data: TraineeAction,
    contact_caller: FromDishka[ContactCaller],          # NEW: сервис звонка
    card_fetcher: FromDishka[CardDataFetcher],
    trainee_session: FromDishka[RedisTraineeSession],   # renamed: session → trainee_session
) -> None:
    assert callback.bot is not None
    assert callback_data.contact_id is not None
    telegram_id = callback.from_user.id
    contact_id = callback_data.contact_id

    data = await card_fetcher.get_card_data(telegram_id, contact_id)
    new_state = await contact_caller.call(telegram_id, contact_id, data.contact.phone)

    await render_card(
        callback.bot, telegram_id,
        replace(data, call_state=new_state),
        trainee_session,
    )
    if new_state.started_at is not None:
        await callback.answer(ContactCardTemplates.call_initiated())
    else:
        await callback.answer()
```

**Deps handler:** 8 → 3 (ContactCaller, CardDataFetcher, RedisTraineeSession)

**on_call_impl() — удаляется** из card.py. Логика маппинга exceptions → CallError переезжает в CallService.call().

**Note:** `call_marker: FromDishka[ContactCallMarker]` в текущем on_call — мёртвая зависимость (не используется в on_call, только в on_refresh). Удаляется при рефакторинге.

---

### 2. CallService — extract из card.py:on_refresh

**Что:** бизнес-логика проверки результата через History API переезжает из handler в сервис.

**Сейчас (card.py:on_refresh, строки 170–279):**
- `call_state.get_state()` → проверить CALLING
- Таймер < 15 сек → "подождите"
- Конвертация timestamps → Europe/Kyiv timezone
- `call_history.get_call_history()` → Unitalk History API
- Фильтр `phone.lstrip("+") in entry.to`
- Поиск финальной записи (`state is not None and seconds_full_time > 0`)
- Найдена → `call_state.set_result()` + `call_marker.mark_called()` (skip NOMONEY/BUSYOUT)
- Ещё идёт → "звонок ещё идёт"
- Потерялся → `call_state.clear_calling()`
- API ошибка → "сбой телефонии"

**Новая модель (models/refresh_result.py):**

```python
@dataclass(frozen=True, slots=True)
class RefreshResult:
    """Результат проверки через History API."""
    too_early: bool = False       # < 15 сек — попап "подождите"
    still_calling: bool = False   # записи есть, не финальные — попап "ещё идёт"
    api_error: bool = False       # History API недоступен — попап "сбой"
    state_changed: bool = False   # результат найден или потерялся — перерисовать карточку
```

**Станет (services/call_service.py — тот же класс, второй метод):**

```python
    # Доп. зависимости для refresh (в __init__):
    # _call_history: CallHistoryReader
    # _call_marker: ContactCallMarker

    async def refresh(
        self, telegram_id: int, contact_id: int,
    ) -> RefreshResult:
        """Проверить результат звонка через History API.

        Внутри:
        1. call_state.get_state() → не CALLING? → return RefreshResult()
        2. time.time() - started_at < 15 → return RefreshResult(too_early=True)
        3. convert timestamps → Europe/Kyiv → call_history.get_call_history()
        4. filter phone.lstrip("+") in entry.to
        5. find final (state not None and seconds_full_time > 0)
        6. found → call_state.set_result() + mark_if_not_system() → RefreshResult(state_changed=True)
        7. entries exist but not final → RefreshResult(still_calling=True)
        8. no entries → call_state.clear_calling() → RefreshResult(state_changed=True)
        9. API error → RefreshResult(api_error=True)
        """
```

**Handler после (card.py:on_refresh):**

```python
async def on_refresh(
    callback: CallbackQuery,
    callback_data: TraineeAction,
    history_refresher: FromDishka[CallHistoryRefresher],   # NEW
    card_fetcher: FromDishka[CardDataFetcher],
    trainee_session: FromDishka[RedisTraineeSession],      # renamed
) -> None:
    assert callback.bot is not None
    assert callback_data.contact_id is not None
    telegram_id = callback.from_user.id
    contact_id = callback_data.contact_id

    result = await history_refresher.refresh(telegram_id, contact_id)

    if result.too_early:
        await callback.answer(ContactCardTemplates.refresh_too_early(), show_alert=True)
        return
    if result.still_calling:
        await callback.answer(ContactCardTemplates.refresh_still_calling(), show_alert=True)
        return
    if result.api_error:
        await callback.answer(ContactCardTemplates.refresh_api_error(), show_alert=True)
        return

    # state_changed → re-render card; otherwise just ack (not in CALLING state)
    if result.state_changed:
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        _lang_var.set(data.call_state.lang)
        await render_card(callback.bot, telegram_id, data, trainee_session)
    await callback.answer()
```

**Deps handler:** 5 → 3 (CallHistoryRefresher, CardDataFetcher, RedisTraineeSession)

---

### 3. SheetsReportService — extract из disposition.py

**Что:** Google Sheets sync переезжает из handler в сервис.

**Сейчас (disposition.py:on_disposition, строки 89–161):**
- `manager_reader.get_by_telegram_id()` → проверка email
- Нет email → кидает alert (popup в handler)
- `build_row()` из 13 примитивов контакта
- `sheets.create_spreadsheet()` + `share()` + `setup_header()` + `manager_writer.update_spreadsheet_id()` (если первый раз)
- `sheets.append_row()` — fire-and-forget через `_pending: set[Task]`
- Module-level `_pending` и `_SHEETS_RETRY_ON`

**Новое исключение (errors.py):**

```python
class NoEmailError(UserError):
    """Manager has no email — cannot create Sheets report."""
    def __init__(self, *, manager_id: int) -> None:
        self.manager_id = manager_id
        super().__init__(f"Manager {manager_id} has no email")
```

**Станет (services/sheets_report_service.py):**

```python
class SheetsReportService:
    """Записывает disposition в персональную Google Sheets таблицу девушки."""

    __slots__ = (
        "_manager_reader", "_manager_writer",
        "_settings", "_sheets",
    )

    def __init__(
        self,
        sheets: GoogleSheetsClient,
        manager_reader: ManagerAuthChecker,
        manager_writer: ManagerSpreadsheetWriter,
        settings: Settings,
    ) -> None:
        self._sheets = sheets
        self._manager_reader = manager_reader
        self._manager_writer = manager_writer
        self._settings = settings

# Module-level (NOT on instance) — shared across all requests, prevents GC of tasks
_pending: set[asyncio.Task[None]] = set()

    async def report(
        self,
        telegram_id: int,
        contact: Contact,
        call_state: ContactState,
        disposition: str,
    ) -> None:
        """Записать строку в Sheets. Кидает NoEmailError если email не заполнен.

        Внутри:
        1. manager_reader.get_by_telegram_id(telegram_id)
        2. Нет manager или нет email → raise NoEmailError
        3. build_row() из contact + call_state + disposition
        4. Нет spreadsheet_id → create + share + header + save id (await)
        5. append_row — fire-and-forget через _pending
        """
```

**Handler после (disposition.py:on_disposition):**

```python
async def on_disposition(
    callback: CallbackQuery,
    callback_data: TraineeAction,
    disposition_service: FromDishka[DispositionApplier],
    sheets_reporter: FromDishka[DispositionReporter],      # NEW
    card_fetcher: FromDishka[CardDataFetcher],
    trainee_session: FromDishka[RedisTraineeSession],      # renamed
) -> None:
    assert callback.bot is not None
    assert callback_data.contact_id is not None
    assert callback_data.value is not None

    telegram_id = callback.from_user.id
    contact_id = callback_data.contact_id
    disposition = callback_data.value

    # 1. Fetch card data
    try:
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
    except ContactNotFoundError:
        await callback.answer(ContactCardTemplates.contact_not_found(), show_alert=True)
        return

    # 2. Apply disposition
    await disposition_service.apply_disposition(
        contact_id=contact_id,
        disposition=disposition,
        telegram_id=telegram_id,
        unitalk_state=data.call_state.result.value if data.call_state.result else "UNKNOWN",
        seconds_talk=data.call_state.seconds_talk,
        cause=data.call_state.cause,
    )

    # 3. Sheets sync
    try:
        await sheets_reporter.report(
            telegram_id=telegram_id,
            contact=data.contact,
            call_state=data.call_state,
            disposition=disposition,
        )
    except NoEmailError:
        await callback.answer(DispositionTemplates.no_email_alert(), show_alert=True)
        logger.error("sheets_no_email", telegram_id=telegram_id)

    # 4. Re-render card
    try:
        fresh_data = await card_fetcher.get_card_data(telegram_id, contact_id)
    except ContactNotFoundError:
        patched_contact = replace(data.contact, disposition=disposition)
        fresh_data = replace(data, contact=patched_contact)

    await render_card(callback.bot, telegram_id, fresh_data, trainee_session)
    await callback.answer()
```

**Deps handler:** 7 → 4 (DispositionApplier, DispositionReporter, CardDataFetcher, RedisTraineeSession)

---

### 4. Протоколы — 3 новых в services/protocols.py

```python
@runtime_checkable
class ContactCaller(Protocol):
    """Карточка контакта — нажала 📞 Позвонить."""
    async def call(
        self, telegram_id: int, contact_id: int, phone: str,
    ) -> ContactState: ...

@runtime_checkable
class CallHistoryRefresher(Protocol):
    """Карточка контакта — нажала 🔄 Обновить."""
    async def refresh(
        self, telegram_id: int, contact_id: int,
    ) -> RefreshResult: ...

@runtime_checkable
class DispositionReporter(Protocol):
    """После disposition — записать результат в Google Sheets девушки."""
    async def report(
        self, telegram_id: int, contact: Contact,
        call_state: ContactState, disposition: str,
    ) -> None: ...
```

---

### 5. Providers — 2 новых

**providers/call_service.py:**

```python
class CallServiceProvider(Provider):
    """REQUEST scope: CallService → ContactCaller + CallHistoryRefresher."""
    scope = Scope.REQUEST

    @provide
    def call_service(
        self,
        call_initiator: CallInitiator,
        call_history: CallHistoryReader,
        call_state: RedisCallState,
        call_marker: ContactCallMarker,
        disposition_writer: ContactDispositionWriter,
        manager_reader: ManagerAuthChecker,
        settings: Settings,
    ) -> AnyOf[CallService, ContactCaller, CallHistoryRefresher]:
        return CallService(
            call_initiator=call_initiator,
            call_history=call_history,
            call_state=call_state,
            call_marker=call_marker,
            disposition_writer=disposition_writer,
            manager_reader=manager_reader,
            settings=settings,
        )
```

**providers/sheets_report.py:**

```python
class SheetsReportProvider(Provider):
    """REQUEST scope: SheetsReportService → DispositionReporter.

    _pending set lives module-level in sheets_report_service.py (shared across requests).
    Service itself is REQUEST scope — deps (ManagerAuthChecker, ManagerSpreadsheetWriter) are REQUEST.
    """
    scope = Scope.REQUEST

    @provide
    def sheets_reporter(
        self,
        sheets: GoogleSheetsClient,
        manager_reader: ManagerAuthChecker,
        manager_writer: ManagerSpreadsheetWriter,
        settings: Settings,
    ) -> AnyOf[SheetsReportService, DispositionReporter]:
        return SheetsReportService(
            sheets=sheets,
            manager_reader=manager_reader,
            manager_writer=manager_writer,
            settings=settings,
        )
```

---

### 6. Split render.py → render_card.py + render_batch.py

**render_card.py (~270 строк) — переименование render.py + удаление batch-функций:**

Остаётся:
- `_edit_or_send()` — общая функция (batch импортирует)
- `format_card_text(contact: Contact, call_state: ContactState, disposition: Disposition | None)` — **УПРОЩЕНИЕ: было 10+ params**
- `build_card_keyboard(contact_id, flags)`
- `build_disposition_keyboard(contact_id, disposition_type)`
- `render_card(bot, telegram_id, data, trainee_session)`
- `_NO_CALL_COMBOS`, `_show_call_after_result()`
- `_ANSWER_BUTTONS`, `_NOT_REACHED_BUTTONS`

Удаляется (переезжает в render_batch.py):
- `_is_processed()`
- `contact_button_style()`
- `format_batch_text()`
- `build_batch_keyboard()`
- `render_batch_list()`

**format_card_text — упрощение сигнатуры:**

Было:
```python
def format_card_text(
    *, phone, name, city, age, height, weight,
    children_count, cesarean_count, blood_type, state, disposition
) -> tuple[str, CardFlags]:
```

Станет:
```python
def format_card_text(
    contact: Contact,
    call_state: ContactState,
    disposition: Disposition | None = None,
) -> tuple[str, CardFlags]:
```

Внутри функции: `contact.phone`, `contact.name`, `contact.city`, и т.д. Логика та же.

**Note:** `cesarean_count` в Contact — `CesareanCount | None` (enum). Шаблон `ContactCardTemplates.contact_card()` ожидает `str | None`. Конвертация `str(contact.cesarean_count.value) if contact.cesarean_count else None` переезжает внутрь `format_card_text` (раньше была в `render_card()`).

`render_card()` упрощается — нет распаковки 10 полей:

Было:
```python
text, flags = format_card_text(
    phone=data.contact.phone,
    name=data.contact.name,
    city=data.contact.city,
    age=data.contact.age,
    height=data.contact.height,
    weight=data.contact.weight,
    children_count=data.contact.children_count,
    cesarean_count=(str(data.contact.cesarean_count.value) if data.contact.cesarean_count else None),
    blood_type=data.contact.blood_type,
    state=data.call_state,
    disposition=data.contact.disposition,
)
```

Станет:
```python
text, flags = format_card_text(data.contact, data.call_state, data.contact.disposition)
```

**render_batch.py (~100 строк) — новый файл:**

```python
from call_bot.features.trainee.render_card import _edit_or_send
# + собственные импорты

_DEFAULT_STATE = ContactState()

def _is_processed(state: ContactState) -> bool: ...
def contact_button_style(state: ContactState) -> str: ...
def format_batch_text(batch, states) -> tuple[str, BatchFlags]: ...
def build_batch_keyboard(batch, states, all_processed) -> InlineKeyboardMarkup: ...
async def render_batch_list(bot, telegram_id, batch, states, msg_id, trainee_session) -> None: ...
```

---

### 7. Мелкие фиксы

**7a. CallError → models/enums.py:**

Из `errors.py` убрать `CallError(StrEnum)` и перенести в `models/enums.py`. Обновить все импорты:
- `call_bot/models/call_state.py`: `from call_bot.errors import CallError` → `from call_bot.models.enums import CallError`
- `call_bot/repositories/redis_call_state.py`: аналогично
- `call_bot/services/batch_service.py`: аналогично (импортирует CallError для _is_processed в WRONG_PHONE check)
- `call_bot/features/trainee/render_card.py`: аналогично
- `call_bot/services/call_service.py`: новый файл — сразу импортирует из `models.enums`
- Тесты: `tests/call_bot/features/trainee/test_render.py`, `tests/call_bot/features/trainee/test_render_disposition.py`

**7b. ContactTrash.cesarean_count: str → CesareanCount:**

В `models/contact_trash.py`:
```python
# Было:
cesarean_count: str | None = None
# Станет:
cesarean_count: CesareanCount | None = None
```

Добавить импорт `CesareanCount` из `models.enums`.

**7c. NoEmailError — новое исключение:**

В `errors.py`:
```python
class NoEmailError(UserError):
    """Manager has no email — cannot sync to Sheets."""
    def __init__(self, *, manager_id: int) -> None:
        self.manager_id = manager_id
        super().__init__(f"Manager {manager_id} has no email")
```

**7d. uvloop в main.py:**

`uvloop` уже установлен (transitive dep от uvicorn). Заменить `asyncio.run(main())` на `uvloop.run(main())` — быстрее event loop для I/O-bound бота (Redis, HTTP, Telegram API).

В `main.py`:
```python
# Было:
if __name__ == "__main__":
    asyncio.run(main())

# Станет:
if __name__ == "__main__":
    import uvloop
    uvloop.run(main())
```

Убрать `import asyncio` из top-level если больше нигде не используется в файле (проверить).

**7e. Переименование session → trainee_session:**

Во ВСЕХ handler-файлах trainee feature:
- `handlers/start.py`: `session:` → `trainee_session:` (в cmd_start + вызов send_onboarding)
- `handlers/batch.py`: `session:` → `trainee_session:`
- `handlers/card.py`: `session:` → `trainee_session:`
- `handlers/disposition.py`: `session:` → `trainee_session:`
- `handlers/onboarding.py`: `session:` → `trainee_session:` (в `send_onboarding()` сигнатура + тело + `on_next_step()`)

**Важно:** `send_onboarding(message, telegram_id, session)` вызывается из start.py — обе стороны (сигнатура + call site) должны измениться одновременно.

---

## Полный список файлов

### Новые файлы (7)

| # | Файл | Что |
|---|------|-----|
| 1 | `services/call_service.py` | CallService: call() + refresh() |
| 2 | `services/sheets_report_service.py` | SheetsReportService: report() |
| 3 | `models/refresh_result.py` | RefreshResult frozen dataclass |
| 4 | `providers/call_service.py` | DI: CallService → ContactCaller + CallHistoryRefresher |
| 5 | `providers/sheets_report.py` | DI: SheetsReportService → DispositionReporter |
| 6 | `features/trainee/render_batch.py` | Batch rendering (из render.py) |
| 7 | `features/trainee/render_card.py` | Card rendering (переименование render.py) |

### Изменённые файлы (13)

| # | Файл | Что меняется |
|---|------|-------------|
| 1 | `services/protocols.py` | +3 протокола: ContactCaller, CallHistoryRefresher, DispositionReporter |
| 2 | `features/trainee/handlers/card.py` | on_call: 8→3 deps, on_refresh: 5→3 deps. Удалить on_call_impl(). session→trainee_session |
| 3 | `features/trainee/handlers/disposition.py` | 7→4 deps. Удалить sheets sync + _pending + _SHEETS_RETRY_ON. session→trainee_session |
| 4 | `features/trainee/handlers/batch.py` | Импорт render→render_batch. session→trainee_session |
| 5 | `features/trainee/handlers/start.py` | session→trainee_session (+ send_onboarding call site) |
| 6 | `features/trainee/handlers/onboarding.py` | session→trainee_session (+ send_onboarding signature) |
| 7 | `api/routes/unitalk.py` | Импорт render→render_card |
| 8 | `errors.py` | Убрать CallError(StrEnum), +NoEmailError |
| 9 | `models/enums.py` | +CallError(StrEnum) (перенос из errors.py) |
| 10 | `models/contact_trash.py` | cesarean_count: str → CesareanCount |
| 11 | `models/call_state.py` | Импорт CallError: errors → models.enums |
| 12 | `repositories/redis_call_state.py` | Импорт CallError: errors → models.enums |
| 13 | `services/batch_service.py` | Импорт CallError: errors → models.enums |

**Тест-файлы (обновить импорты + split):**
- `tests/call_bot/features/trainee/test_render.py` → split на test_render_card.py + test_render_batch.py
- `tests/call_bot/features/trainee/test_render_disposition.py` → обновить импорты (render→render_card, CallError→models.enums)
- + новые тесты для CallService и SheetsReportService

**НЕ меняется (проверено):**
- `features/trainee/handlers/__init__.py` — НЕ импортирует из render (только из handlers/)
- `features/trainee/callbacks.py` — НЕ импортирует CallError или render

### Удалённые файлы (1)

| Файл | Почему |
|------|--------|
| `features/trainee/render.py` | Переименован в render_card.py, batch вынесен в render_batch.py |

---

## Rules/CLAUDE.md обновления после фазы

| Файл | Что обновить |
|------|-------------|
| `.claude/rules/project-structure.md` | Добавить call_service.py, sheets_report_service.py, refresh_result.py, render_card.py, render_batch.py. Удалить render.py. Обновить providers/ |
| `.claude/rules/architecture.md` | Обновить #9 ISP: добавить ContactCaller, CallHistoryRefresher, DispositionReporter |
| `.claude/rules/handlers.md` | Обновить #19: on_call → через ContactCaller. Обновить #20: on_refresh → через CallHistoryRefresher. Добавить #21: sheets sync через DispositionReporter |
| `.claude/rules/error-handling.md` | Добавить NoEmailError в иерархию |
| `.claude/rules/dependency-injection.md` | Добавить CallServiceProvider, SheetsReportProvider |
| `CLAUDE.md` | Нет изменений |
| `docs/call/trainee/call.md` | Обновить секцию "Файлы": +call_service.py, render.py→render_card.py |
| `docs/call/trainee/call-refresh.md` | Обновить секцию "Файлы": +call_service.py |
| `docs/call/trainee/contact-funnel.md` | Обновить секцию "Файлы" если упоминает disposition handler |
| `docs/call/trainee/sheets-sync.md` | Обновить: sheets sync теперь в sheets_report_service.py |
| `docs/call/trainee/batch-list.md` | Обновить: render.py→render_batch.py |

---

---

### 8. Performance optimizations (из аудита по python-performance)

**8a. TraineeCardService — 3 параллельных await вместо последовательных**

`call_bot/services/trainee_card_service.py:26-28` — горячий путь (каждый рендер карточки).

Было (последовательно, ~7-19ms):
```python
contact = await self._reader.get_by_id(contact_id)
state = await self._call_state.get_state(telegram_id, contact_id)
msg_id = await self._session.get_msg_id(telegram_id)
```

Станет (параллельно, ~5-15ms):
```python
async with asyncio.TaskGroup() as tg:
    contact_task = tg.create_task(self._reader.get_by_id(contact_id))
    state_task = tg.create_task(self._call_state.get_state(telegram_id, contact_id))
    msg_id_task = tg.create_task(self._session.get_msg_id(telegram_id))
contact = contact_task.result()
state = state_task.result()
msg_id = msg_id_task.result()
```

**8b. GoogleSheetsClient — LRU-кеш для open_by_key()**

`libs/google_sheets/client.py` — каждый `append_row()` вызывает `open_by_key(spreadsheet_id)` (лишний HTTP запрос к Sheets API).

Фикс: `functools.lru_cache` по spreadsheet_id на объект Spreadsheet. Или `dict[str, Spreadsheet]` на экземпляре (APP scope, один инстанс):
```python
def __init__(self, gc: AsyncGspreadClientManager) -> None:
    self._gc = gc
    self._spreadsheets: dict[str, gspread.Spreadsheet] = {}

async def _get_spreadsheet(self, spreadsheet_id: str) -> gspread.Spreadsheet:
    if spreadsheet_id not in self._spreadsheets:
        self._spreadsheets[spreadsheet_id] = await asyncio.to_thread(
            self._gc.open_by_key, spreadsheet_id,
        )
    return self._spreadsheets[spreadsheet_id]
```

**8c. ManagerAccessMiddleware + TopicAccessMiddleware — TTLCache для allowed users**

`libs/middleware/feature/manager_access.py:105-108` и `topic_access.py:96-98` — каждый update от активной девушки/owner = DB query. Кешируются только denied.

Фикс: добавить `_allowed: TTLCache[int, Manager]` с TTL=60s:
```python
def __init__(self, ...) -> None:
    ...
    self._denied: TTLCache[int, bool] = TTLCache(maxsize=10_000, ttl=86400)
    self._allowed: TTLCache[int, Manager] = TTLCache(maxsize=1_000, ttl=60)
```

В обработке:
```python
if (manager := self._allowed.get(user_id)) is not None:
    data["manager"] = manager  # или data[self._data_key]
    return await handler(event, data)
# ... далее DB query ...
# После успешного lookup:
self._allowed[user_id] = manager
```

**8d. LangMiddleware — logger.info → logger.debug**

`libs/middleware/dispatcher/lang.py:42-47` — `logger.info("lang_detected")` на каждый Telegram update. Язык детерминирован и не меняется.

Фикс: заменить `logger.info` на `logger.debug`.

**8e. uvloop + eager_task_factory в main.py**

`main.py` — две строки для ускорения event loop:

```python
# В main():
loop = asyncio.get_running_loop()
loop.set_task_factory(asyncio.eager_task_factory)

# В __main__:
import uvloop
uvloop.run(main())
```

uvloop: 2-4x быстрее networking (Redis, HTTP, Telegram API).
eager_task_factory: мгновенное завершение синхронных корутин без overhead планировщика.

**8f. DB: apply_disposition RPC — два UPDATE → один**

`contact_funnel.sql` — `apply_disposition()` делает два UPDATE одной строки при auto-archive (streak >= 5):

Было:
```sql
UPDATE contacts SET status = p_status, noanswer_streak = ... WHERE id = p_contact_id
RETURNING noanswer_streak INTO v_new_streak;
-- Второй UPDATE если streak >= 5:
IF p_increment_streak AND v_new_streak >= 5 THEN
    UPDATE contacts SET status = 'archived' WHERE id = p_contact_id;
END IF;
```

Станет (один UPDATE):
```sql
UPDATE contacts
SET status = CASE
    WHEN p_increment_streak AND noanswer_streak + 1 >= 5 THEN 'archived'
    ELSE p_status
END,
noanswer_streak = CASE
    WHEN p_reset_streak THEN 0
    WHEN p_increment_streak THEN noanswer_streak + 1
    ELSE noanswer_streak
END,
disposition = p_disposition,
disposition_at = now(),
disposition_by = p_disposition_by
WHERE id = p_contact_id
RETURNING noanswer_streak;
```

Severity: Low (auto-archive = редкий путь). Но чище — один I/O вместо двух.

**8g. DB: assign_batch — EXPLAIN ANALYZE + индекс для blocked/archived**

`contact_funnel.sql` — assign_batch имеет 5 OR-веток. Ветки `status = 'blocked' AND disposition_at < ...` и `status = 'archived' AND disposition_at < ...` используют `idx_contacts_status_id (status, id)`, но **не покрывают disposition_at** → heap fetch.

Действие:
1. Запустить `EXPLAIN ANALYZE` на проде с реальными данными
2. Если Seq Scan или медленно → добавить partial index:
```sql
CREATE INDEX idx_contacts_status_disposition_at
    ON call_bot.contacts (status, disposition_at)
    WHERE status IN ('blocked', 'archived');
```

Severity: Low сейчас (мало контактов). Medium при 10K+ contacts.

**8h. Async: task names для debuggability**

`libs/common/schedule_delete.py:42`:
```python
# Было:
task = asyncio.create_task(_delete_after(bot, chat_id, message_ids, delay))
# Станет:
task = asyncio.create_task(
    _delete_after(bot, chat_id, message_ids, delay),
    name=f"delete-{chat_id}",
)
```

`libs/common/telegram_error_handler.py:27`:
```python
# Было:
task = asyncio.create_task(self._send(record))
# Станет:
task = asyncio.create_task(self._send(record), name="tg-error-send")
```

Severity: Low. Полезно для `asyncio.all_tasks()` при debugging.

**8i. Async: gather → TaskGroup в trainee_list.py**

`call_bot/features/topic/handlers/trainee_list.py:193-207`:
```python
# Было:
await asyncio.gather(*(storage.set_data(...) for intent_id in intent_ids))
# Станет:
async with asyncio.TaskGroup() as tg:
    for intent_id in intent_ids:
        tg.create_task(storage.set_data(...))
```

TaskGroup отменяет siblings при ошибке. gather без `return_exceptions=True` оставляет orphaned coroutines.

Severity: Low — cleanup code, не hot path.

---

### 9. Error handling fixes (из аудита по error-handling-patterns)

**9a. OCR: log AND raise → только raise**

`libs/ocr/textract_service.py:37-38` и `libs/ocr/gemini_service.py:48-49`:
```python
# Было:
logger.error("textract_api_error", ...)  # лог тут
raise OcrApiError(...) from exc           # middleware тоже логирует → дубль

# Станет:
raise OcrApiError(...) from exc           # middleware залогирует один раз
```

**9b. Disposition sheets: logger.error → logger.exception**

`call_bot/features/trainee/handlers/disposition.py:150-152` (переедет в SheetsReportService):
```python
# Было:
except _SHEETS_RETRY_ON:
    logger.error("sheets_create_failed", manager_id=manager.id)  # нет traceback!

# Станет:
except _SHEETS_RETRY_ON:
    logger.exception("sheets_create_failed", manager_id=manager.id)  # с traceback
```

**9c. Webhook: Redis fail 200 → 500 (Unitalk retry)**

`call_bot/api/routes/unitalk.py:106-113`:
```python
# Было:
except (ConnectionError, TimeoutError):
    logger.exception("webhook_store_failed", ...)
    return Response(status_code=200)  # результат потерян навсегда!

# Станет:
except (ConnectionError, TimeoutError):
    logger.exception("webhook_store_failed", ...)
    return Response(status_code=500)  # Unitalk перешлёт webhook
```

**9d. WrongPhoneError: убрать phone из message**

`call_bot/errors.py:91`:
```python
# Было:
super().__init__(f"Wrong phone: {phone}")  # PII в message → может попасть в логи

# Станет:
super().__init__("Wrong phone format")  # без номера. self.phone для кода
```

**9e. Gemini: except Exception → конкретные типы**

`libs/ocr/gemini_service.py:45`:
```python
# Было:
except Exception as exc:  # ловит ВСЕХ включая баги SDK
    if isinstance(exc, (ConnectionError, TimeoutError)):
        raise
    raise OcrApiError(...) from exc

# Станет:
except (ConnectionError, TimeoutError):
    raise  # retryable, stamina handles
except google.api_core.exceptions.GoogleAPIError as exc:
    raise OcrApiError(...) from exc  # конкретный тип от SDK
```

---

## Что НЕ меняется

- Все существующие протоколы (7 шт): CallInitiator, CallHistoryReader, BatchFetcher, CsvImporter, CardDataFetcher, DispositionApplier, PassportRecognizer
- Все repo: contact_repo.py, redis_session.py, redis_call_state.py
- Все существующие сервисы (кроме trainee_card_service.py → TaskGroup): batch_service.py, import_service.py, disposition_service.py, unitalk_service.py, passport_ocr.py, dev_load.py
- Все templates (5 шт)
- Topic handlers

---

## Порядок выполнения (для плана)

1. **Модели + протоколы** — RefreshResult, CallError move, ContactTrash fix, NoEmailError, 3 протокола
2. **CallService** — services/call_service.py + provider
3. **SheetsReportService** — services/sheets_report_service.py + provider
4. **Split render** — render.py → render_card.py + render_batch.py + format_card_text simplification
5. **Thin handlers** — card.py, disposition.py, batch.py, start.py, onboarding.py (deps + imports + session rename)
6. **Update imports** — unitalk.py
7. **Performance + Async** — TraineeCardService TaskGroup, GoogleSheetsClient cache, middleware TTLCache, LangMiddleware debug, uvloop + eager_task_factory, apply_disposition single UPDATE, assign_batch EXPLAIN, task names, gather→TaskGroup
8. **Error handling** — OCR log+raise, sheets logger.exception, webhook 500, WrongPhoneError PII, Gemini except types
9. **Tests** — новые service тесты + обновление handler тестов
9. **Docs/rules update** — specs + rules + project-structure
