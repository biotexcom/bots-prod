# Воронка контактов (contact funnel)

> Этот файл — спецификация. Не реализовано. Зависит от batch-distribution.

## Зачем
После звонка нужно решить что делать с контактом. Бизнес-контекст: программа суррогатного материнства. Девушка звонит контактам из базы, результат звонка определяет дальнейшую судьбу контакта.

## Связь с batch-distribution

batch-distribution отвечает за механику: new → assigned → called.
contact-funnel добавляет бизнес-правила **после** `called`: что делать дальше в зависимости от результата разговора.

batch-distribution выдаёт только `WHERE status = 'new'`. Контакты с любым другим статусом от contact-funnel (interested, rejected, archived...) не выдаются.

## Правило: кнопка ◀️ К списку НЕ показывается пока девушка не выбрала disposition

После **любого** результата (ANSWER, NOANSWER, BUSY, FAIL, Unknown) девушка **обязана** выбрать одну из кнопок disposition. Только после выбора появляется ◀️ К списку.

---

## Голосовые сообщения операторов — справочник

Что девушка реально слышит в трубке (стандартные фразы операторов Узбекистана и СНГ):

| # | Что слышит девушка | Что это значит |
|---|-------------------|---------------|
| 1 | Длинные гудки → тишина | Никто не берёт трубку |
| 2 | Короткие гудки / "Абонент занят" | Линия занята (разговаривает) |
| 3 | "Аппарат абонента выключен или находится вне зоны действия сети" | Телефон выключен ИЛИ нет связи — одна фраза на два случая |
| 4 | "Абонент временно недоступен" | Плохой приём, роуминг, перегрузка сети |
| 5 | "Набранный номер не существует" | Номера нет в сети оператора |
| 6 | "Неправильно набран номер. Проверьте номер и перезвоните" | Ошибка в формате номера. **Внимание:** иногда звучит когда абонент в роуминге! |
| 7 | "Абонент в сети не зарегистрирован" | SIM давно не используется, номер отключён |
| 8 | "Обслуживание абонента временно приостановлено" | Нет денег на счету абонента или заблокирован оператором |
| 9 | "Абонент временно заблокирован" | Большой минус на счету |

---

## Кнопки после дозвона (ANSWER)

После ANSWER (дозвонилась, `seconds_talk > 0`) карточка показывает 6 кнопок (без ◀️):

| Кнопка | Иконка | Что значит | Статус контакта | Действие |
|--------|--------|-----------|-----------------|----------|
| Хочет в программу | 🟢 | Горячий лид, готова участвовать | `wants_program` | Закрепить за девушкой. Уведомить менеджера |
| Интересно, думает | 💬 | Тёплый лид, не решила | `thinking` | Закрепить за девушкой навсегда |
| Не интересно | 👎 | Отказ | `rejected` | Убрать навсегда |
| Мужчина | 👨 | Ответил мужчина, не целевой | `wrong_gender` | Убрать навсегда |
| Не поговорили | 🔁 | Подняла но бросила, не слышно, "не могу" | `not_talked` | Вернуть в пул через 1 день |
| Ничего не слышно | 🔇 | Тишина, помехи, обрыв связи | `no_audio` | Вернуть в пул через 1 день |

## Кнопки после недозвона (NOANSWER, BUSY, FAIL, Unknown)

После любого результата **без разговора** карточка показывает 7 кнопок (без ◀️), разделённых на две группы:

**🔄 Перезвоним (контакт живой):**

| Кнопка | Иконка | Статус в БД | Оператор (справочник) | Возврат в пул |
|--------|--------|------------|----------------------|---------------|
| Гудки, не берёт | 🔔 | `no_answer` | #1 | 3 дня |
| Занято | ☎️ | `busy` | #2 | 3 дня |
| Выключен / вне зоны | 📴 | `phone_off` | #3 | 3 дня |
| Временно недоступен | ⏳ | `unavailable` | #4 | 3 дня |
| Заблокирован | 🔒 | `blocked` | #8, #9 | 30 дней |

**🗑 Мусор (номер мёртвый, не перезванивать):**

| Кнопка | Иконка | Статус в БД | Оператор (справочник) | Возврат в пул |
|--------|--------|------------|----------------------|---------------|
| Номер не существует | 🚫 | `not_exists` | #5, #7 | Навсегда |
| Неправильно набранный номер | ❌ | `wrong_number` | #6 | Навсегда |

### Логирование (ОБЯЗАТЕЛЬНО)

Каждое нажатие кнопки disposition — всегда в логи:
```
logger.info("disposition_selected",
    contact_id=contact_id,
    telegram_id=telegram_id,
    phone=phone,
    sip_line=sip_line,
    disposition="no_answer",
    unitalk_state="NOANSWER",
    unitalk_cause=16,
    seconds_talk=0,
    seconds_full=12,
    call_date="2026-03-30 17:31",
)
```

Если девушка выбрала disposition, которое **не совпадает** с тем что вернул Unitalk — дополнительно **error в topic**:
```
logger.error("disposition_mismatch",
    contact_id=contact_id,
    telegram_id=telegram_id,
    phone=phone,
    sip_line=sip_line,
    unitalk_state="NOANSWER",
    unitalk_cause=16,
    trainee_disposition="not_exists",
    seconds_talk=0,
    seconds_full=12,
    call_date="2026-03-30 17:31",
)
```
Это помогает калибровать Unitalk: через месяц посмотрим статистику и поймём какие состояния Unitalk неточные.

---

## Сводные таблицы: что записываем в БД

### 1. ANSWER (дозвонилась) — девушка выбирает из 6 кнопок

| Девушка нажала | Статус в БД | called? | processed? | Цвет кнопки | Возврат | Действие |
|---------------|------------|---------|------------|-------------|---------|----------|
| 🟢 Хочет в программу | `wants_program` | Да | Да | Зелёный | Закреплён навсегда | Закрепить + уведомить |
| 💬 Интересно, думает | `thinking` | Да | Да | Зелёный | Закреплён навсегда | Закрепить за девушкой |
| 👎 Не интересно | `rejected` | Да | Да | Красный | Навсегда | — |
| 👨 Мужчина | `wrong_gender` | Да | Да | Красный | Навсегда | — |
| 🔁 Не поговорили | `not_talked` | Да | Да | Красный | 1 день → new | — |
| 🔇 Ничего не слышно | `no_audio` | Да | Да | Красный | 1 день → new | — |

### 2. Не дозвонилась — девушка выбирает из 7 кнопок

| Девушка нажала | Статус в БД | called? | processed? | Цвет кнопки | Возврат | streak++ |
|---------------|------------|---------|------------|-------------|---------|----------|
| 🔔 Гудки, не берёт | `no_answer` | Да | Да | Красный | 3 дня → new | Да |
| ☎️ Занято | `busy` | Да | Да | Красный | 3 дня → new | Да |
| 📴 Выключен / вне зоны | `phone_off` | Да | Да | Красный | 3 дня → new | Да |
| ⏳ Временно недоступен | `unavailable` | Да | Да | Красный | 3 дня → new | Да |
| 🔒 Заблокирован | `blocked` | Да | Да | Красный | 30 дней → new | Нет |
| 🚫 Номер не существует | `not_exists` | Да | Да | Красный | Навсегда | Нет |
| ❌ Неправильно набранный номер | `wrong_number` | Да | Да | Красный | Навсегда | Нет |

### 3. Системные ошибки — БЕЗ кнопок disposition, автоматически

| Unitalk вернул | Статус в БД | called? | processed? | Цвет кнопки | Кнопки в карточке |
|---------------|------------|---------|------------|-------------|-------------------|
| NOMONEY | не меняется | Нет | Нет | Синий | 📞 + ◀️ |
| BUSYOUT | не меняется | Нет | Нет | Синий | 📞 + ◀️ |
| WRONG_PHONE | `dead_number` | Да | Да | Красный | ◀️ (навсегда мусор) |
| SIP_NOT_FOUND | не меняется | Нет | Нет | Синий | 📞 + ◀️ |
| SIP_BUSY | не меняется | Нет | Нет | Синий | 📞 + ◀️ |
| API_DOWN | не меняется | Нет | Нет | Синий | 📞 + ◀️ |

### 4. Автоматическое архивирование

| Условие | Статус | Возврат |
|---------|--------|---------|
| `noanswer_streak >= 5` (5 раз подряд 🔔/☎️/📴/⏳) | `archived` | 60 дней → автовозврат в `new` |

---

## Полный список статусов контакта

batch-distribution + contact-funnel вместе (19 статусов):

| Status | Кто ставит | Значение | Выдаётся другим? | Возврат? |
|--------|-----------|----------|-------------------|----------|
| `new` | batch-distribution | Свободен, в пуле | Да | — |
| `assigned` | batch-distribution | Выдан девушке | Нет | /start → reconcile |
| `called` | batch-distribution | Обзвонён, ждёт disposition | Нет | Девушка нажмёт кнопку |
| `wants_program` | девушка (🟢) | Горячий лид | Нет, закреплён навсегда | Логика возврата — позже |
| `thinking` | девушка (💬) | Думает | Нет, закреплён навсегда | Логика возврата — позже |
| `not_talked` | девушка (🔁) | Подняла но не поговорили | Нет | 1 день → `new` |
| `no_audio` | девушка (🔇) | Тишина / помехи при ANSWER | Нет | 1 день → `new` |
| `no_answer` | девушка (🔔) | Гудки, не берёт | Нет | 3 дня → `new` |
| `busy` | девушка (☎️) | Занято | Нет | 3 дня → `new` |
| `phone_off` | девушка (📴) | Выключен / вне зоны | Нет | 3 дня → `new` |
| `unavailable` | девушка (⏳) | Временно недоступен | Нет | 3 дня → `new` |
| `blocked` | девушка (🔒) | Заблокирован | Нет | 30 дней → `new` (автоматически) |
| `not_exists` | девушка (🚫) | Номер не существует | Нет | Навсегда |
| `wrong_number` | девушка (❌) | Неправильно набранный номер | Нет | Навсегда |
| `rejected` | девушка (👎) | Отказ | Нет | Навсегда |
| `wrong_gender` | девушка (👨) | Мужчина | Нет | Навсегда |
| `dead_number` | автоматически | WRONG_PHONE (Unitalk отклонил) | Нет | Навсегда |
| `archived` | автоматически | 5× подряд no_answer/busy/phone_off/unavailable | Нет | 60 дней → `new` (автоматически) |
| `in_program` | менеджер | В программе | Нет | Навсегда |

## Две таблицы в БД

| Таблица | Что хранит | Статусы |
|---------|-----------|---------|
| `contacts` | Рабочие контакты | `new`, `assigned`, `called`, `wants_program`, `thinking`, `not_talked`, `no_audio`, `no_answer`, `busy`, `phone_off`, `unavailable`, `blocked`, `archived`, `in_program` |
| `contacts_trash` | Мусор (навсегда) | `rejected`, `wrong_gender`, `dead_number`, `not_exists`, `wrong_number` |

**Когда контакт попадает в мусор:**
1. Удаляется из `contacts`
2. Добавляется в `contacts_trash` с причиной (`trash_reason`), датой, `contact_id` исходного контакта
3. `contacts_trash` хранит историю: phone, name, trash_reason, trashed_at, trashed_by (telegram_id девушки)

**При загрузке CSV (купленная база):**
- Проверяем дубли в `contacts` И в `contacts_trash` — не добавляем если уже есть или отработан
- Номер в `contacts` (любой статус) → не добавлять
- Номер в `contacts_trash` → не добавлять (уже звонили, отработан)
- Номер нигде нет → добавить

> **TODO (будущее):** Отдельный вход для рекламных лидов (`contacts_ads`) с другой логикой проверки дубликатов. Реклама = человек сам пришёл → мусор и архив не блокируют. Реализация позже.

## Категории в таблице контактов (вид менеджера)

Dashboard с цифрами по каждой категории:

| Категория | Таблица | Статусы | Описание |
|-----------|---------|---------|----------|
| 🔵 Холодные | `contacts` | `new` + ожидающие таймер | Пул. `new` выдаётся, остальные ждут |
| 🟡 Тёплые | `contacts` | `thinking` | Думают, закреплены за девушкой |
| 🟢 Горячие | `contacts` | `wants_program` | Хотят в программу! |
| ✅ В программе | `contacts` | `in_program` | Конечная стадия |
| 📦 Архив | `contacts` | `archived`, `blocked` | Автовозврат: `blocked` 30 дней, `archived` 60 дней → `new` |
| 🗑 Мусор | `contacts_trash` | `rejected`, `wrong_gender`, `dead_number`, `not_exists`, `wrong_number` | Отдельная таблица, навсегда |

## Возврат в пул

| Статус | Через сколько | Куда |
|--------|--------------|------|
| `no_answer` | 3 дня | → `new` |
| `busy` | 3 дня | → `new` |
| `phone_off` | 3 дня | → `new` |
| `unavailable` | 3 дня | → `new` |
| `not_talked` | 1 день | → `new` |
| `no_audio` | 1 день | → `new` |
| `blocked` | 30 дней | → `new` (автоматически) |
| `archived` | 60 дней | → `new` (автоматически) |

Реализация: **ленивая проверка в `assign_batch()` RPC** — без cron. Postgres сам фильтрует "созревшие" контакты при выдаче batch:

```sql
-- Обновлённая RPC функция assign_batch
WHERE id > p_after_id
AND (
    -- Обычные new
    status = 'new'
    -- Не дозвонились: вернуть через 3 дня
    OR (disposition IN ('no_answer','busy','phone_off','unavailable')
        AND disposition_at < now() - interval '3 days')
    -- Не поговорили: вернуть через 1 день
    OR (disposition IN ('not_talked','no_audio')
        AND disposition_at < now() - interval '1 day')
    -- Заблокирован: вернуть через 30 дней
    OR (status = 'blocked'
        AND disposition_at < now() - interval '30 days')
    -- Архив: вернуть через 60 дней
    OR (status = 'archived'
        AND disposition_at < now() - interval '60 days')
)
```

Менеджер не участвует — всё автоматически. Контакт "возвращается" в пул в момент когда кто-то запрашивает batch. Если `disposition_at` = NULL (новый контакт) — сравнение вернёт NULL → строка не попадёт через OR с датой, но попадёт через `status = 'new'`. Если после возврата опять 5× не дозвонились — снова `archived` на 60 дней.

## Счётчик попыток

Колонка `noanswer_streak int DEFAULT 0` в таблице contacts:
- `no_answer` / `busy` / `phone_off` / `unavailable` → `noanswer_streak += 1`
- ANSWER (любой disposition) → `noanswer_streak = 0` (сброс)
- `noanswer_streak >= 5` → статус `archived`

## Закрепление за девушкой

`wants_program` и `thinking` — контакт закреплён за девушкой (`assigned_to` сохраняется). Другие девушки не получат. Девушка видит в отдельном списке "Мои контакты".

## Передача менеджеру

Девушка нажала 🟢 "Хочет в программу" → менеджер видит уведомление в топике:
```
🟢 Новый потенциальный контакт!
📞 +998901234567
👤 Имя Фамилия
🏙 Ташкент
👩 Девушка: @trainee_username
📊 Разговор: 42 сек
```

Менеджер может перевести в `in_program` — конечная стадия.

## Карточка контакта — примеры экранов

### ANSWER — до выбора disposition
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

✅ Дозвонилась (42 сек)

[🟢 Хочет в программу]
[💬 Интересно, думает]
[👎 Не интересно]
[👨 Мужчина]
[🔁 Не поговорили]
[🔇 Ничего не слышно]
```

### ANSWER — после выбора disposition
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

✅ Дозвонилась (42 сек)
🟢 Хочет в программу

[◀️ К списку]
```

### Не дозвонилась — до выбора disposition
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

📵 Не берёт трубку или недоступен

[🔔 Гудки, не берёт]
[☎️ Занято]
[📴 Выключен / вне зоны]
[⏳ Временно недоступен]
[🔒 Заблокирован]
[🚫 Номер не существует]
[❌ Неправильно набранный номер]
```

### Не дозвонилась — после выбора disposition
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

📵 Не берёт трубку или недоступен
🔔 Гудки, не берёт

[◀️ К списку]
```

### Системная ошибка — БЕЗ кнопок disposition
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

🛑 Деньги закончились, пополните баланс

[📞 Позвонить]
[◀️ К списку]
```

---

## Архитектура кода

### Новые файлы

| Файл | Что делает |
|------|-----------|
| `call_bot/features/trainee/handlers/disposition.py` | Хендлер: `on_disposition` callback → вызывает сервис → перерисовывает карточку |
| `call_bot/features/trainee/templates/disposition.py` | Тексты кнопок disposition (RU + UZ) |
| `call_bot/services/disposition_service.py` | Бизнес-логика: сохранить disposition, перенести в мусор, увеличить streak, уведомить менеджера |
| `call_bot/models/contact_trash.py` | Pydantic модель `ContactTrash` (frozen) |
| `call_bot/repositories/trash_repo.py` | CRUD для `contacts_trash` |
| `call_bot/providers/disposition.py` | DI: DispositionService |
| `call_bot/providers/trash.py` | DI: TrashRepository |

### Изменения в существующих файлах

| Файл | Что меняется |
|------|-------------|
| `call_bot/models/enums.py` | +4 enum-а (ContactStatus расширить, AnswerDisposition, NotReachedDisposition, TrashReason) |
| `call_bot/models/contact.py` | +disposition, +disposition_at, +disposition_by, +noanswer_streak |
| `call_bot/features/trainee/render.py` | +`build_disposition_keyboard()` — все keyboard-билдеры в одном месте. Убрать ◀️ до выбора disposition |
| `call_bot/features/trainee/handlers/__init__.py` | Подключить disposition sub-router |
| `call_bot/services/batch_service.py` | `reconcile_and_release` учитывает новые статусы |
| `call_bot/services/import_service.py` | Проверять дубли в `contacts_trash` |
| `call_bot/repositories/contact_repo.py` | +`set_disposition()`, +`move_to_trash()`, +`increment_streak()` |
| `call_bot/repositories/protocols.py` | +протоколы для новых методов |

### Поток данных

```
Webhook CALL_END → render_card() → показать карточку + disposition кнопки (без ◀️)
                                            ↓
Девушка нажала кнопку → disposition.py:on_disposition()
                                            ↓
DispositionService.apply_disposition()
  → если мусор (rejected/wrong_gender/not_exists/wrong_number):
      → contact_repo.move_to_trash() → DELETE + INSERT contacts_trash
  → если warm/hot (thinking/wants_program):
      → contact_repo.set_disposition() → status=warm/hot, disposition=..., assigned_to сохранить
  → если перезвон (no_answer/busy/phone_off/unavailable/blocked):
      → contact_repo.set_disposition() → status=called, disposition=...
      → contact_repo.increment_streak() (кроме blocked)
      → если streak >= 5 → status=archived
  → если не поговорили (not_talked/no_audio):
      → contact_repo.set_disposition() → status=called, disposition=...
  → logger.info("disposition_selected", ...)
  → если mismatch → logger.error("disposition_mismatch", ...)
                                            ↓
render_card() → показать карточку + выбранный disposition + ◀️ К списку
```

---

## Код — enums и БД

### Enums (Python)

```python
# Механика обзвона — где контакт сейчас
class ContactStatus(StrEnum):
    NEW = "new"              # в пуле, можно выдать
    ASSIGNED = "assigned"    # выдан девушке
    CALLED = "called"        # обзвонён, ждёт disposition
    WARM = "warm"            # закреплён за девушкой (thinking)
    HOT = "hot"              # закреплён за девушкой (wants_program)
    ARCHIVED = "archived"    # 5× не дозвонились, ждёт 60 дней
    BLOCKED = "blocked"      # заблокирован оператором, ждёт 30 дней
    IN_PROGRAM = "in_program"  # конечная стадия


# Выбор девушки — один enum для ANSWER и не-ANSWER
class Disposition(StrEnum):
    # После ANSWER
    WANTS_PROGRAM = "wants_program"   # 🟢
    THINKING = "thinking"             # 💬
    REJECTED = "rejected"             # 👎 → мусор
    WRONG_GENDER = "wrong_gender"     # 👨 → мусор
    NOT_TALKED = "not_talked"         # 🔁
    NO_AUDIO = "no_audio"             # 🔇
    # После не-ANSWER
    NO_ANSWER = "no_answer"           # 🔔
    BUSY = "busy"                     # ☎️
    PHONE_OFF = "phone_off"           # 📴
    UNAVAILABLE = "unavailable"       # ⏳
    BLOCKED = "blocked"               # 🔒
    NOT_EXISTS = "not_exists"         # 🚫 → мусор
    WRONG_NUMBER = "wrong_number"     # ❌ → мусор


# Причина мусора (contacts_trash)
class TrashReason(StrEnum):
    REJECTED = "rejected"             # 👎 Не интересно
    WRONG_GENDER = "wrong_gender"     # 👨 Мужчина
    DEAD_NUMBER = "dead_number"       # WRONG_PHONE автоматически
    NOT_EXISTS = "not_exists"         # 🚫 Номер не существует
    WRONG_NUMBER = "wrong_number"     # ❌ Неправильно набранный номер


# Категории — frozenset-ы для бизнес-логики в сервисе
ANSWER_DISPOSITIONS: frozenset[Disposition] = frozenset({
    Disposition.WANTS_PROGRAM, Disposition.THINKING,
    Disposition.REJECTED, Disposition.WRONG_GENDER,
    Disposition.NOT_TALKED, Disposition.NO_AUDIO,
})

NOT_REACHED_DISPOSITIONS: frozenset[Disposition] = frozenset({
    Disposition.NO_ANSWER, Disposition.BUSY,
    Disposition.PHONE_OFF, Disposition.UNAVAILABLE,
    Disposition.BLOCKED, Disposition.NOT_EXISTS, Disposition.WRONG_NUMBER,
})

TRASH_DISPOSITIONS: frozenset[Disposition] = frozenset({
    Disposition.REJECTED, Disposition.WRONG_GENDER,
    Disposition.NOT_EXISTS, Disposition.WRONG_NUMBER,
})

STREAK_DISPOSITIONS: frozenset[Disposition] = frozenset({
    Disposition.NO_ANSWER, Disposition.BUSY,
    Disposition.PHONE_OFF, Disposition.UNAVAILABLE,
})

HOT_DISPOSITIONS: frozenset[Disposition] = frozenset({Disposition.WANTS_PROGRAM})
WARM_DISPOSITIONS: frozenset[Disposition] = frozenset({Disposition.THINKING})
```

3 enum-а: `ContactStatus` (8), `Disposition` (13), `TrashReason` (5).
6 frozenset-ов для категорий — сервис проверяет `if disposition in TRASH_DISPOSITIONS` вместо if-цепочек.

### Архитектурные решения (из ревью)

- **`move_to_trash` — RPC в Postgres** (INSERT + DELETE атомарно в одной транзакции)
- **`TraineeAction` — добавить `value: str | None`** для передачи disposition в callback
- **`CardFlags` — добавить `disposition_type` и `selected_disposition`** для рендера кнопок
- **Уведомление менеджера при 🟢 — НЕ нужно.** Только логирование (info + error при mismatch)
- **`contacts_trash` — лог/история**, номер не уникальный, может повторяться
- **`reconcile_and_release` — менять не надо**, `get_assigned_ids` берёт только `assigned`, контакты `hot`/`warm` не тронет

### Таблица `contacts` — новые колонки

| Колонка | Тип | Зачем |
|---------|-----|-------|
| `disposition` | `text` | Последний выбор девушки (`wants_program`, `no_answer`, ...). Не перезаписывается при возврате в пул |
| `disposition_at` | `timestamptz` | Когда выбрала disposition |
| `disposition_by` | `bigint` | telegram_id девушки которая выбрала |
| `noanswer_streak` | `int DEFAULT 0` | Счётчик недозвонов подряд |

Существующие колонки **не меняются**:
- `status` — расширяем CHECK: `new, assigned, called, warm, hot, archived, blocked, in_program`
- `last_call_status` — что вернул Unitalk (для mismatch сравнения)
- `assigned_to` — telegram_id девушки (для закрепления warm/hot)

### Таблица `contacts_trash` — новая

| Колонка | Тип | Зачем |
|---------|-----|-------|
| `id` | `bigint PK` | Авто |
| `phone` | `text NOT NULL` | Телефон |
| `name` | `text` | Имя |
| `city` | `text` | Город |
| `age` | `int` | Возраст |
| `height` | `int` | Рост |
| `weight` | `int` | Вес |
| `children_count` | `int` | Кол-во детей |
| `cesarean_count` | `text` | Кесарево |
| `blood_type` | `text` | Группа крови |
| `trash_reason` | `text NOT NULL` | Причина (`TrashReason`) |
| `trashed_at` | `timestamptz DEFAULT now()` | Когда выкинули |
| `trashed_by` | `bigint` | telegram_id девушки (или NULL = автоматически) |
| `last_call_status` | `text` | Что вернул Unitalk |

### Как status и disposition работают вместе

| Событие | status | disposition |
|---------|--------|------------|
| Загрузили CSV | `new` | NULL |
| Выдали девушке | `assigned` | NULL |
| Webhook пришёл | `called` | NULL (ждёт кнопку) |
| Девушка: 🔔 Гудки | `called` → cron → `new` | `no_answer` |
| Девушка: 🟢 Хочет | `hot` | `wants_program` |
| Девушка: 💬 Думает | `warm` | `thinking` |
| Девушка: 👎 Не интересно | DELETE → `contacts_trash` | — |
| 5× no_answer | `archived` | `no_answer` (последний) |
| Cron 60 дней | `archived` → `new` | `no_answer` (остаётся) |

---

## TODO — будущие этапы (не реализуем сейчас)

1. **Google Sheets** — лог всех звонков, sync из БД каждые 5 мин (спек: `call-status-sheets.md`)
2. **Листы тёплых/горячих** — отдельные листы в Sheets для `thinking` и `wants_program`, отсеивание кандидатов
3. **Рекламные лиды** — таблица `contacts_ads`, автозагрузка из рекламы, отдельная логика дубликатов
4. **Логика возврата тёплых/горячих** — при каких условиях `wants_program`/`thinking` возвращаются в пул
5. **AI-ассистент для менеджера** — scheduled agent проверяет застрявших, пишет в топик, менеджер отвечает текстом, бот выполняет (продлить, вернуть в пул, в мусор). Claude API + контекст контакта + правила программы
6. **AI-транскрипция ANSWER** — скачать запись (Unitalk `link`), Whisper → текст, Claude → автоклассификация disposition. Только для ANSWER (не-ANSWER записей нет — ограничение Unitalk). Девушке не нужно нажимать кнопки — бот сам определит
