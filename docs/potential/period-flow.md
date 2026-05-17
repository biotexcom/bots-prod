# Track A — 🌙 Месячные / 💊 Коки (S31/S32)

## Обзор

Track A — повторяющийся цикл: месячные → коки → месячные → коки…
Менеджер назначает ВСЁ вручную. Никакие действия не цепляются автоматически.

## Подменю 🌙💊 (S31 + S26)

На главной карточке кнопка `🌙💊` → подменю с двумя отдельными кнопками:

```
┌──────────────┬──────────────┐
│ 🌙 Месячные  │ 💊 Коки      │
├──────────────┴──────────────┤
│          ◀ Назад            │
└─────────────────────────────┘
```

**S26:** кнопки `✏️ Изменить`, `↩️ В обзвон`, `🗑 В архив` УБРАНЫ из подменю — только действия + `◀ Назад`.

Подменю показывает: полный header + ВСЕ track lines всех треков (🌙, 💊, 🧪, 🥼, 🤒, 🥼🥼, 🔖, 💉, ✈️).

**Цвета кнопок в подменю:**
- 🌙 Месячные: ЗЕЛЁНАЯ если WAITING, иначе СИНЯЯ
- 💊 Коки: ЗЕЛЁНАЯ если ACTIVE, иначе СИНЯЯ
- Красных кнопок внутри подменю НЕТ

## Полная свобода (S32)

Trainee может нажать ЛЮБУЮ кнопку в ЛЮБОМ порядке. Ограничений нет.
- 💊 Коки можно начать без месячных
- 🌙 Месячные можно начать без коков
- Оба этапа независимы друг от друга

## Dispatch — 🌙 Месячные

| Состояние `period_kind` | Клик → |
|---|---|
| EMPTY | Календарь (ожидаемая дата) |
| WAITING | Суб-карточка: 🟢 Начались / 📅 Перенести / ❌ Отказ / ◀ Назад |
| STARTED | Календарь (новый цикл) |
| CANCELLED | Календарь (новый цикл) |

## Dispatch — 💊 Коки

| Состояние `coke_kind` | Клик → |
|---|---|
| EMPTY | Календарь (дата начала коков) |
| ACTIVE | Суб-карточка: 🟢 Готово / 📅 Продлить / ❌ Перестала / ◀ Назад |
| FINISHED | Календарь (новый цикл) |
| STOPPED | Календарь (новый цикл) |

## Track lines

| Состояние | Формат |
|---|---|
| WAITING future | `🟡 🌙 25 мая через 5 дн.` |
| WAITING today | `🟡 🌙 сегодня` |
| WAITING overdue | `🟠 🌙 5 мая ⚠️ 2 дн. назад` |
| STARTED (period done) | `🟢 🌙 13 мая` |
| CANCELLED | `❌ 🌙 13 мая` + accordion |
| COKE_ACTIVE | `🟡 💊 3 июня 5/21` |
| COKE overdue | `🟠 💊 3 мая 21/21 ⚠️ 4 дн. назад` |
| COKE finished | `🟢 💊 2 июня 19/21` |
| COKE stopped | `❌ 💊 20 мая 7/21` + accordion |

**Counter:** `{actual_days}/{total}`, где `total = 21 × (1 + extension_count)`.

**Важно:** при CANCELLED период + закрытые коки — показываются ОБЕ линии (и `❌ 🌙` и `🟢/❌ 💊`). Действие с одним этапом НИКОГДА не стирает линию другого.

## Суб-карточка 🌙 (WAITING)

```
┌──────────────┬──────────────┐
│ 🟢 Начались  │ 📅 Перенести │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Отказ     │
└──────────────┴──────────────┘
```

### 🟢 Начались
Календарь (дата начала) → `ACTION_COMPLETED(reason_code=period_started)` → period_kind=STARTED.

### 📅 Перенести
LLM текст → календарь (новая дата) → `ACTION_EXTENDED`. Accordion с причиной.

### ❌ Отказ
LLM текст → календарь (дата) → `ACTION_CANCELLED(reason_code=period_cancelled)`. period_kind=CANCELLED.

### ◀ Назад
→ подменю 🌙💊 (НЕ главная карточка).

## Суб-карточка 💊 (ACTIVE)

```
┌──────────────┬──────────────┐
│ 🟢 Готово    │ 📅 Продлить  │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Перестала │
└──────────────┴──────────────┘
```

### 🟢 Готово
Календарь (дата окончания) → `ACTION_COMPLETED(reason_code=coke_course_finished)`.

### 📅 Продлить
LLM текст → `COKE_EXTENDED`. Counter: `/21` → `/42` → `/63`.

### ❌ Перестала
LLM текст → календарь (дата остановки) → `ACTION_CANCELLED(reason_code=stopped_coke)`.

### ◀ Назад
→ подменю 🌙💊 (НЕ главная карточка).

## Events

| Действие | Event | Payload |
|---|---|---|
| Назначить месячные | `action_scheduled` | `kind=period_waiting, expected_date` |
| Перенести месячные | `action_extended` | `previous_event_id, new_expected_date, short_ru/uz, full_ru/uz` |
| Начались | `action_completed` | `previous_event_id, reason_code=period_started, period_date` |
| Отказ (месячные) | `action_cancelled` | `previous_event_id, reason_code=period_cancelled, short_ru/uz, full_ru/uz` |
| Начать коки | `action_scheduled` | `kind=coke_course, start_date` |
| Продлить коки | `coke_extended` | `previous_event_id, start_date, short_ru/uz, full_ru/uz` |
| Готово (коки) | `action_completed` | `previous_event_id, reason_code=coke_course_finished, end_date` |
| Перестала (коки) | `action_cancelled` | `previous_event_id, reason_code=stopped_coke, stop_date, short_ru/uz, full_ru/uz` |

## Навигация

- ◀ Назад на суб-карточке → подменю 🌙💊
- ◀ Назад в подменю → главная карточка
- Переносы и продления неограниченны
- Ограничений на даты в календарях НЕТ
