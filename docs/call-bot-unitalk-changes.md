# Call-bot: Интеграция с Unitalk — что нужно изменить

## Текущий флоу (что есть сейчас)

```
/start → batch_list (окно 1)
  BatchService.get_batch() → SELECT * FROM contacts WHERE status='new' LIMIT 10
  Менеджер видит 10 контактов

→ нажимает контакт → contact_card (окно 2)
  Кнопки: [tel:{phone}]  [Результат]  [Назад]

→ нажимает "Результат" → call_result (окно 3)
  Кнопки: [Дозвонилась]  [Не дозвонилась]

→ CallResultService.record() → UPDATE contacts SET status='called'/'not_reached'
→ возврат на batch_list
```

**Проблемы:**
- `tel:{phone}` — ссылка, бот не знает был ли звонок
- Ручные кнопки — менеджер может нажать "Дозвонилась" не звоня
- Без блокировки — можно запросить новый батч не обработав текущий
- `status='new'` одноразово — контакт обзвонили раз и всё, круга нет
- Нет разделения — все менеджеры тянут из одного пула

---

## Новый флоу (что должно быть)

```
/start → batch_list (окно 1)
  FSM пустой? → BatchService.get_batch() → сохранить 10 в Redis FSM
  FSM не пустой? → показать текущие 10 из FSM
  Все обработаны? → кнопка [Новый список]

→ нажимает контакт → contact_card (окно 2)
  Кнопки: [Позвонить]  [Назад]
  (НЕТ кнопки "Результат" — статус приходит автоматически)

→ нажимает "Позвонить"
  POST https://api.unitalk.cloud/api/phones/directCall?sip={sip}&number={phone}&meta={contact_id}
  Unitalk звонит на линию менеджера → менеджер поднимает трубку → соединение с клиентом

→ звонок завершён → Unitalk шлёт вебхук CALL_END
  Бот получает state + meta(contact_id) → обновляет статус в FSM батче
  Карточка обновляется автоматически

→ все 10 обработаны → кнопка [Новый список]
→ нажимает [Новый список] → старое сообщение редактируется на новый батч
```

---

## Unitalk API — что используем

### 1. DirectCall — инициация звонка

```
POST https://api.unitalk.cloud/api/phones/directCall
  ?sip=10000           # SIP-линия менеджера
  &number=380731234545 # номер клиента (международный формат)
  &meta=contact_123    # ID контакта — вернётся в вебхуке
```

**Успех:** `{"status": "Success", "message": "Called"}`

**Ошибки:**
- `Sip not found` — линия не найдена
- `Sip not ready` — линия не может принять звонок (оффлайн)
- `Wrong phone` — неверный номер клиента
- `Meta info is too big` — meta > 1000 символов

**Авторизация:** `Authorization` header с API токеном (генерируется в `my.unitalk.cloud`)

### 2. Webhook CALL_END — результат звонка

Настраивается в личном кабинете Unitalk → "Обработка событий".
Unitalk делает POST на наш endpoint после завершения звонка.

```json
{
  "event": "CALL_END",
  "call": {
    "id": 1091944,
    "state": "ANSWER",
    "meta": "contact_123",
    "from": "380505557182",
    "to": ["10000"],
    "secondsFullTime": 19,
    "secondsTalk": 9,
    "source": "API_CALL",
    "direction": "OUT"
  }
}
```

### 3. Статусы звонка (поле `state` в вебхуке)

| state | Значение | Контакт обработан? |
|---|---|---|
| `ANSWER` | Дозвонились, разговор состоялся | Да |
| `NOANSWER` | Не взяли трубку | Да |
| `BUSY` | Занято / сброс | Да |
| `FAIL` | Сбой соединения | Да |
| `CHANUNAVAIL` | Номер недоступен | Да |
| `UNREACHABLE` | Абонент вне зоны | Да |
| `NOT_EXIST` | Номер не существует | Да |

Любой статус = контакт обработан. Нет "плохих" результатов — каждый звонок завершается одним из этих статусов.

---

## Изменения по файлам

### 1. Config — новые настройки

**Файл:** `call_bot/config.py`

Добавить:
```python
unitalk_api_url: str = "https://api.unitalk.cloud/api"
unitalk_api_token: str        # Authorization header
unitalk_webhook_secret: str   # для верификации входящих вебхуков
```

**Файл:** `.env`
```
UNITALK_API_URL=https://api.unitalk.cloud/api
UNITALK_API_TOKEN=...
UNITALK_WEBHOOK_SECRET=...
```

### 2. Managers — поле sip_line

**БД миграция:**
```sql
ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS sip_line text;
```

**Модель:** `call_bot/models/manager.py`
```python
sip_line: str | None = None  # SIP-линия для Unitalk directCall
```

### 3. UnitalkService — новый сервис

**Файл:** `call_bot/services/unitalk_service.py`

```python
class UnitalkService:
    """Клиент Unitalk API — инициация звонков."""

    def __init__(self, api_url: str, api_token: str) -> None:
        self._api_url = api_url
        self._api_token = api_token

    async def direct_call(self, *, sip: str, number: str, meta: str) -> None:
        """POST /phones/directCall — звонок на линию менеджера."""
        # httpx.AsyncClient POST
        # meta = contact_id для связи с вебхуком
        # Ошибки: SipNotFoundError, SipNotReadyError, WrongPhoneError
```

**Протокол:** `call_bot/services/protocols.py`
```python
class CallInitiator(Protocol):
    async def direct_call(self, *, sip: str, number: str, meta: str) -> None: ...
```

**Провайдер:** `call_bot/providers/unitalk.py`
```python
class UnitalkProvider(Provider):
    @provide(scope=Scope.APP)
    def service(self, settings: Settings) -> AnyOf[UnitalkService, CallInitiator]:
        return UnitalkService(settings.unitalk_api_url, settings.unitalk_api_token)
```

### 4. Батч в Redis FSM вместо DB status

**Сейчас:** `BatchService.get_batch()` → `SELECT WHERE status='new' LIMIT 10`
**Будет:** батч хранится в FSM state менеджера в Redis

**FSM data структура:**
```python
{
    "batch": [
        {"contact_id": 123, "phone": "+380...", "name": "Мохинур", "call_state": None},
        {"contact_id": 124, "phone": "+380...", "name": "Нигора", "call_state": "ANSWER"},
        # ... 10 контактов
    ]
}
```

`call_state`:
- `None` — ещё не звонили
- `"ANSWER"`, `"NOANSWER"`, `"BUSY"`, `"FAIL"`, `"CHANUNAVAIL"`, `"UNREACHABLE"`, `"NOT_EXIST"` — результат от Unitalk

**Без TTL** — батч живёт в Redis пока все 10 не обработаны. Единственный способ сбросить — все получат статус от Unitalk.

**BatchService изменения:**
- `get_batch()` — теперь круговой (не `status='new'`, а по курсору менеджера)
- Возвращает следующие 10 контактов от `last_contact_id` менеджера

### 5. Круговой обзвон

**Сейчас:** `SELECT * FROM contacts WHERE status='new' ORDER BY id LIMIT 10`
**Будет:** `SELECT * FROM contacts WHERE id > {last_contact_id} ORDER BY id LIMIT 10`

Если дошли до конца — начинаем сначала (`WHERE id > 0`).

Курсор `last_contact_id` хранится в FSM state менеджера (Redis).

**Разделение между менеджерами** — разные стартовые позиции, чтобы не пересекались часто. Например:
- Менеджер 1: курсор начинает с id=0
- Менеджер 2: курсор начинает с id=5000
- Менеджер 3: курсор начинает с id=10000

Стартовая позиция рассчитывается: `(total_contacts / total_managers) * manager_index`.

### 6. Диалог — изменения окон

**Убрать:**
- Окно `call_result` (третье окно) — целиком. Ручные кнопки "Дозвонилась"/"Не дозвонилась" больше не нужны
- Кнопка `tel:{phone}` — заменяется на "Позвонить"

**Изменить `batch_list` (окно 1):**
- Геттер берёт данные из FSM (не из BatchService напрямую)
- Каждый контакт показывает иконку статуса:
  - ⬜ — не звонили
  - ✅ — ANSWER (дозвонились)
  - ❌ — NOANSWER/BUSY/FAIL/... (не дозвонились)
- Когда все 10 обработаны → появляется кнопка [Новый список]
- [Новый список] → BatchService.get_batch() → обновить FSM → редактировать сообщение

**Изменить `contact_card` (окно 2):**
- Убрать `Url("tel:{phone}")` кнопку
- Добавить кнопку "Позвонить" → `on_call_click`:
  1. Взять `sip_line` из `data["manager"]`
  2. Взять `phone` из контакта
  3. `UnitalkService.direct_call(sip=sip_line, number=phone, meta=str(contact_id))`
  4. Обновить карточку: "Звоню..."
- Показать результат звонка когда придёт вебхук

### 7. Вебхук — приём результатов от Unitalk

**Новый endpoint** — нужен HTTP сервер для приёма вебхуков.

Варианты:
- **aiohttp** рядом с polling (отдельный порт)
- **Telegram webhook mode** вместо polling (если перейдём)

Вебхук handler:
1. Получить POST от Unitalk с `CALL_END`
2. Достать `call.meta` → `contact_id`
3. Достать `call.state` → статус звонка
4. Найти менеджера по `call.to[0]` (SIP-линия)
5. Обновить `call_state` в FSM батче менеджера
6. Если карточка открыта на этом контакте → обновить через `bot.edit_message_text()`

### 8. Убрать/изменить

| Что | Было | Стало |
|---|---|---|
| `CallResultService` | Ручной запись результата | Убрать или переделать на автоматический от вебхука |
| `call_result_service.py` | `record(contact_id, reached)` | Не нужен — статус приходит от Unitalk |
| `CallResultProvider` | Провайдер для CallResultService | Убрать или заменить на UnitalkProvider |
| Окно `call_result` | 3-е окно диалога | Убрать целиком |
| `ManagerSG.call_result` | Стейт диалога | Убрать |
| `contact.status` в БД | `'new'`, `'called'`, `'not_reached'` | Не используется для текущего батча (батч в Redis) |
| `tel:{phone}` | URL кнопка | Заменить на callback "Позвонить" → Unitalk API |

### 9. Новые файлы

```
call_bot/
  services/
    unitalk_service.py          ← UnitalkService (directCall API client)
  providers/
    unitalk.py                  ← UnitalkProvider (APP scope)
  errors.py                     ← + SipNotFoundError, SipNotReadyError, WrongPhoneError
```

### 10. Изменяемые файлы

```
call_bot/
  config.py                     ← + unitalk_api_url, unitalk_api_token, unitalk_webhook_secret
  models/manager.py             ← + sip_line: str | None
  services/protocols.py         ← + CallInitiator протокол
  services/batch_service.py     ← круговой get_batch() с курсором
  features/manager/
    states.py                   ← убрать ManagerSG.call_result
    dialog/windows/
      batch_list.py             ← геттер из FSM, иконки статусов, кнопка [Новый список]
      contact_card.py           ← кнопка "Позвонить" → UnitalkService, убрать tel:
      call_result.py            ← УДАЛИТЬ файл
    dialog/__init__.py          ← убрать третье окно
    templates.py                ← новые тексты (звоню, результат, новый список)
main.py                         ← + HTTP сервер для вебхуков (или отдельный runner)
db/migrations/                  ← ADD sip_line TO managers
.env                            ← + UNITALK_* переменные
```

### 11. Деактивация менеджера → очистка FSM

Когда owner деактивирует менеджера (`is_active = false`), автоматически:
1. Очистить FSM state менеджера в Redis (батч, курсор — всё)
2. Контакты из батча возвращаются в общий пул (ничего не теряется — они и так в БД)

**Где:** в `ManagerService` (или в хендлере деактивации) — после `UPDATE managers SET is_active = false` вызвать `RedisStorage.reset_state(chat_id=manager.telegram_id)`.

### 12. Управление менеджерами — новый хендлер в topic

**Новый пункт меню** в топике owner'а: "Менеджеры"

**Флоу:**
```
Owner нажимает [Менеджеры] в меню топика
→ Бот показывает список менеджеров с кнопками:
  1. Мохинур (trainee) ✅ активна     [Деактивировать]
  2. Нигора (trainee) ❌ неактивна     [Активировать]
  3. Олег (manager) ✅ активен         [Деактивировать]

→ Owner нажимает [Деактивировать] у Мохинур
→ UPDATE managers SET is_active = false WHERE id = ...
→ Очистить FSM state Мохинур в Redis
→ Список обновляется: Мохинур теперь ❌

→ Owner нажимает [Активировать] у Нигоры
→ UPDATE managers SET is_active = true WHERE id = ...
→ Список обновляется: Нигора теперь ✅
```

**Новые файлы:**
```
call_bot/features/topic/handlers/
  managers.py                   ← managers_router: список, активировать/деактивировать
```

**Изменяемые файлы:**
```
call_bot/features/topic/
  callbacks.py                  ← + ManagerActionCallback(CallbackData)
  menu.py                       ← + пункт "Менеджеры" в MENU_ITEMS
  templates.py                  ← + тексты списка менеджеров
  handlers/__init__.py          ← + include managers_router
call_bot/services/protocols.py  ← + ManagerWriter протокол (activate/deactivate)
call_bot/repositories/manager_repo.py ← + update_active(manager_id, is_active)
```

**ManagerWriter протокол:**
```python
class ManagerWriter(Protocol):
    async def update_active(self, manager_id: int, is_active: bool) -> None: ...
```

---

## Вопросы для решения при планировании

1. **HTTP сервер для вебхуков** — aiohttp рядом с polling или переход на webhook mode?
2. **Обновление карточки в реальном времени** — как обновить сообщение менеджера когда придёт вебхук? Нужен маппинг: `contact_id → (chat_id, message_id)`
3. **Что если вебхук не придёт** — таймаут? Кнопка "Отметить вручную"?
4. **Стартовые позиции курсоров** — пересчитывать при добавлении нового менеджера?
5. **Storage** — сейчас `MemoryStorage()`, нужен `RedisStorage()` для персистентного FSM
