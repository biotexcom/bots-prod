# 🥼🥼 2-й врач — полный flow (S39)

## Обзор

🥼🥼 2-й врач — вердикт по донорству. Актуален для программы `Сурмама + донор`. Определяет финальный статус программы: одобрил = `Сурмама + донор`, отказал = `Сурмама`.

**Точка входа:** подменю 🧪🥼🤒 → кнопка `🥼🥼 2-й врач`.
**Независимость:** trainee может нажать 🥼🥼 в любое время. Полная свобода.

## Dispatch

| Состояние `doctor_2nd_kind` | Клик → |
|---|---|
| EMPTY | Свой календарь — `doctor_2nd_entry_picker` (S39) |
| ACTIVE | Суб-карточка: 🟢 Готова / 🔴 Не подходит / ◀ Назад / 📅 Перенести |
| CLOSED_SUCCESS | Календарь → новый приём (re-entry) |
| CLOSED_NEGATIVE | Календарь → новый приём (re-entry) |

## Суб-карточка 🥼🥼 (ACTIVE)

```
┌──────────────┬──────────────┐
│ 🟢 Готова    │ 🔴 Не подходит│
├──────────────┼──────────────┤
│ ◀ Назад      │ 📅 Перенести │
└──────────────┴──────────────┘
```

## Events

| Действие | Event | Payload |
|---|---|---|
| Назначить дату | `ACTION_SCHEDULED` | `kind=donor_2nd, appointment_date` |
| 🟢 Готова | Календарь → `ANALYSIS_DONOR_RESULT` + `set_program_type(surrogate_donor)` | `previous_event_id, verdict=ok, donor_expected_at` |
| 🔴 Не подходит | LLM текст → календарь → `ANALYSIS_DONOR_RESULT` | `previous_event_id, verdict=rejected, donor_expected_at, short_ru/uz, full_ru/uz` |
| 📅 Перенести | `ACTION_EXTENDED` | `previous_event_id, new_appointment_date, short_ru/uz, full_ru/uz` |

## Динамика программы

| Событие 🥼🥼 | Программа |
|---|---|
| 🟢 Готова (одобрил) | → `🎯 Сурмама + донор` (даже если изначально "Сурмама") |
| 🔴 Не подходит (отказал) | → `🎯 Сурмама` (даже если изначально "Сурмама + донор") |

**🥼🥼 отказ НЕ вызывает doctor_rejected.** 2-й врач решает только вопрос донорства. Контакт продолжает как обычная сурмама. Кнопки в обычных цветах.

## Flow 1: Назначение → 🟢 Готова (донор одобрен)

1. Подменю → 🥼🥼 (СИНЯЯ)
2. Календарь → дата приёма → `ACTION_SCHEDULED(kind=donor_2nd)`
3. **Главная:** `🟡 🥼🥼 2 июн. через 18 дн.`
4. Подменю → 🥼🥼 (ЗЕЛЁНАЯ) → суб-карточка
5. 🟢 Готова → календарь (когда был приём) → `ANALYSIS_DONOR_RESULT(verdict=ok)`
6. **Главная:** `🟢 🥼🥼 2 июн.`, программа → `🎯 Сурмама + донор`

## Flow 2: 🔴 Не подходит (донор отклонён)

1-4 как Flow 1.
5. 🔴 Не подходит → LLM текст (причина) → календарь → `ANALYSIS_DONOR_RESULT(verdict=rejected)`
6. **Главная:** `🔴 🥼🥼 2 июн.` + accordion, программа → `🎯 Сурмама`
7. **Кнопки обычные** (НЕ doctor_rejected!)

## Flow 3: 📅 Перенести → 🟢 Готова

1-4 как Flow 1.
5. 📅 Перенести → LLM текст → календарь → `ACTION_EXTENDED`
6. **Главная:** `🟡 🥼🥼 10 июн.` + accordion
7. Позже → суб-карточка → 🟢 Готова → `ANALYSIS_DONOR_RESULT(verdict=ok)`
8. Программа → `🎯 Сурмама + донор`

## Flow 4: Просрочка

`🟠 🥼🥼 2 июн. ⚠️ 3 дн. назад`. Суб-карточка та же.

## Навигация

- ◀ Назад → подменю 🧪🥼🤒
- Переносы неограниченны

## S45 updates
- **`scheduled_event_id`**: verdict buttons (🟢 Готова / 🔴 Не подходит) use `doctor_2nd.scheduled_event_id` as `previous_event_id` — not monolith `track_b.analysis_result_event_id`. Event chain: `ACTION_SCHEDULED(kind=doctor_2nd)` → `scheduled_event_id` stored → handler reads it → writes `ANALYSIS_DONOR_RESULT(previous_event_id=scheduled_event_id)`.
- **CONTACT_REJECTED**: closes ACTIVE doctor_2nd as `CLOSED_SUCCESS` via per-stage compute. If already closed (verdict given), rejection is ignored.
