# 🥼 1-й врач — полный flow (S39)

## Обзор

🥼 1-й врач — вердикт врача по результатам анализов. Trainee назначает дату приёма, затем фиксирует результат (готова / лечение / не подходит / перенос).

**Точка входа:** подменю 🧪🥼🤒 → кнопка `🥼 1-й врач`.
**Независимость:** trainee МОЖЕТ нажать 🥼 без предварительной сдачи 🧪 — полная свобода.

## Dispatch

| Состояние `doctor_1st_kind` | Клик → |
|---|---|
| EMPTY | Свой календарь — `doctor_1st_entry_picker` (S39) |
| ACTIVE | Суб-карточка: 🟢 Готова / 🤒 Лечение / 🔴 Не подходит / 📅 Перенести / ◀ Назад |
| CLOSED_SUCCESS | Календарь → новый приём (re-entry) |
| CLOSED_NEGATIVE | Календарь → новый приём (re-entry) |

## Суб-карточка 🥼 (ACTIVE)

```
┌──────────────┬──────────────┐
│ 🟢 Готова    │ 🤒 Лечение   │
├──────────────┼──────────────┤
│ 📅 Перенести │ 🔴 Не подходит│
├──────────────┴──────────────┤
│       ◀ Назад               │
└─────────────────────────────┘
```

## Events

| Действие | Event | Payload |
|---|---|---|
| Назначить дату | `ACTION_SCHEDULED` | `kind=doctor_1st, appointment_date` |
| 🟢 Готова | `ANALYSIS_RESULT` | `previous_event_id, verdict=ok` |
| 🤒 Лечение | `ANALYSIS_RESULT` + `ACTION_SCHEDULED` | `verdict=treatment_needed` + `kind=treatment, end_date, short_ru/uz, full_ru/uz` |
| 🔴 Не подходит | `ANALYSIS_RESULT` | `verdict=rejected, short_ru/uz, full_ru/uz` |
| 📅 Перенести | `ACTION_EXTENDED` | `previous_event_id, new_appointment_date, short_ru/uz, full_ru/uz` |

## Flow 1: Назначение → 🟢 Готова

1. Подменю → 🥼 (СИНЯЯ)
2. Календарь → дата приёма → `ACTION_SCHEDULED(kind=doctor_1st)`
3. **Главная:** `🟡 🥼 28 мая через 13 дн.`
4. Подменю → 🥼 (ЗЕЛЁНАЯ) → суб-карточка
5. 🟢 Готова → календарь (когда был приём) → `ANALYSIS_RESULT(verdict=ok)`
6. **Главная:** `🟢 🥼 28 мая`

## Flow 2: 🤒 Лечение (ЕДИНСТВЕННЫЙ автопереход в проекте)

1-4 как Flow 1.
5. 🤒 Лечение → LLM текст (что назначил врач) → календарь (дата окончания лечения)
6. **Два события в одной транзакции:**
   - `ANALYSIS_RESULT(verdict=treatment_needed)` → 🥼 закрывается ✅
   - `ACTION_SCHEDULED(kind=treatment, end_date, short_ru/uz, full_ru/uz)` → 🤒 открывается
7. **Главная:** `🟢 🥼 28 мая` + `🟡 🤒 10 июн. через 13 дн.` + accordion

**Дополнение при ACTIVE 🤒:** если 🤒 уже ACTIVE и trainee нажимает 🤒 Лечение в 🥼 → текст дополняется через `\n+ `, дата обновляется. По сути = `📅 Продлить` через 🥼.

## Flow 3: 🔴 Не подходит + GLOBAL STOP (S39)

1-4 как Flow 1.
5. 🔴 Не подходит → LLM текст → календарь (дата отказа) → `global_stop_on_doctor_rejection()`
6. **Compound flow (S39):** stage 1 → LLM нормализация → FSM stash (zero DB writes). Stage 2 → calendar pick → `ANALYSIS_RESULT(verdict=rejected)` + `CONTACT_REJECTED` атомарно.
7. **Главная:** `🔴 🥼 28 мая` + accordion. **ВСЕ кнопки КРАСНЫЕ**, кроме 🗑 В архив (СИНЯЯ).

### doctor_rejected — правила

- Срабатывает **ТОЛЬКО** от 🥼 1-го врача
- 🥼🥼 отказ → НЕ doctor_rejected, контакт продолжает как Сурмама
- При doctor_rejected: все кнопки danger, ↩️ В обзвон danger, 🗑 В архив primary (архив ожидаем)
- **GLOBAL STOP (S41):** `global_stop_on_doctor_rejection(card=)` закрывает ВСЕ активные треки в одной транзакции: period(waiting), coke(active), treatment(active), other(active), DIF(rescheduled), flight(rescheduled). Expandable описания сохраняются из текущего card state.
- **S45:** `CONTACT_REJECTED` event also closes 🧪 analyses and 🥼🥼 doctor_2nd (both as `CLOSED_SUCCESS` via per-stage compute). No extra events needed — compute functions process the existing `CONTACT_REJECTED`.

## Flow 4: 📅 Перенести → 🟢 Готова

1-4 как Flow 1.
5. 📅 Перенести → LLM текст → календарь → `ACTION_EXTENDED`
6. **Главная:** `🟡 🥼 5 июн.` + accordion
7. Позже → суб-карточка (с accordion) → 🟢 Готова → календарь → `ANALYSIS_RESULT(verdict=ok)`
8. **Главная:** `🟢 🥼 5 июн.` + accordion сохраняется

## Flow 5: Просрочка

`🟠 🥼 28 мая ⚠️ 3 дн. назад`. Суб-карточка та же.

## Навигация

- ◀ Назад → подменю 🧪🥼🤒
- Переносы неограниченны

## S42 updates
- **track_context=doctor_1st**: все verdict flow'ы (ok, rejected, treatment) используют `track_context="doctor_1st"` для показа track line 🥼 на flow screen.
- **Stage 2 calendar с track line**: compound flow'ы (verdict_treatment, verdict_rejected) передают `track_context="doctor_1st"` + `full_ru_override` + `full_uz_override` в `show_stage2_calendar`, чтобы календарь показывал track line с введённым текстом.
- **dynamic_prompt для дополнения лечения**: если лечение уже существует, prompt меняется на `«⚠️ Дополни текущее лечение»`.
- **⛔ destructive prompt для продления**: `treatment_prolong_flow` показывает `«⛔ Лечение будет перезаписано»` вместо generic prompt.
