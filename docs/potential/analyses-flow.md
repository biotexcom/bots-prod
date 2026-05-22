# 🧪 Анализы — полный flow (S32)

## Обзор

🧪 Анализы — первый этап Track B. Trainee назначает дату сдачи анализов, затем фиксирует результат (пришла / не пришла / перенос).

**Точка входа:** подменю 🧪🥼🤒 → кнопка `🧪 Анализы`.

## Dispatch

| Состояние `analyses_kind` | Клик → |
|---|---|
| EMPTY | Выбор программы (если не выбрана) → Календарь (дата анализов) |
| ACTIVE | Суб-карточка: 🟢 Пришла / 📅 Перенести / ❌ Не пришла / ◀ Назад |
| CLOSED_SUCCESS | Календарь → пересдача (новый цикл, `is_retake=True`) |
| CLOSED_NEGATIVE | Календарь → пересдача (новый цикл, `is_retake=True`) |

## Front-door gate (только для 🧪)

При входе в 🧪 из EMPTY/CLOSED проверяется:

1. **Анкета** — 8 обязательных полей (имя, возраст, область, телефон, рост, вес, кесарево, дети). Группа крови НЕ обязательна. Если чего-то нет → popup `⚠️ Заполните: <список>`.
2. **Программа** (S39 — always-show для возраста ≤ 31):
   - Возраст ≤ 31 → экран выбора ВСЕГДА: `👶 Сурмама` / `🥚 Сурмама + донор` / `◀ Назад` + (если программа уже выбрана) `❓ Другое`
   - `❓ Другое` — сохраняет текущую программу, идёт прямо в календарь анализов (is_retake=True)
   - Возраст > 31 → автоматически `program_type = surrogate` (если NULL), затем пропускаем
   - Экран показывает header карточки + заголовок "Выбери программу"
   - Все кнопки СИНИЕ (styled_button primary)

## Суб-карточка 🧪 (ACTIVE)

```
┌──────────────┬──────────────┐
│ 🟢 Пришла    │ 📅 Перенести │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не пришла │
└──────────────┴──────────────┘
```

Суб-карточка показывает: compact header + track line (`🧪 25 мая через 10 дн.`) + accordion текст (если был перенос).

## Events

| Действие | Event | Payload |
|---|---|---|
| Назначить дату | `ACTION_SCHEDULED` | `kind=analysis, appointment_date, is_retake` |
| 🟢 Пришла | `ANALYSIS_SUBMITTED` | `previous_event_id, submitted_at` |
| 📅 Перенести | LLM текст → `ACTION_EXTENDED` | `previous_event_id, new_appointment_date, short_ru/uz, full_ru/uz` |
| ❌ Не пришла | LLM текст → календарь → `ACTION_CANCELLED` | `reason_code=no_show, cancel_date, short_ru/uz, full_ru/uz` |

## Flow 1: Назначение → 🟢 Пришла

1. Подменю → 🧪 Анализы (СИНЯЯ)
2. [Gate: анкета + программа]
3. Календарь → выбирает дату → `ACTION_SCHEDULED(kind=analysis)`
4. **Главная карточка:** `🟡 🧪 25 мая через 10 дн.`
5. Подменю → 🧪 (ЗЕЛЁНАЯ) → суб-карточка
6. 🟢 Пришла → календарь (когда пришла) → `ANALYSIS_SUBMITTED`
7. **Главная карточка:** `🟢 🧪 25 мая`, 🧪🥼🤒 СИНЯЯ

## Flow 2: 📅 Перенести → потом 🟢 Пришла

1-5 как Flow 1.
6. 📅 Перенести → LLM текст (причина) → календарь (новая дата) → `ACTION_EXTENDED`
7. **Главная карточка:** `🟡 🧪 1 июн. через 17 дн.` + accordion с причиной
8. Позже: суб-карточка (с accordion) → 🟢 Пришла → календарь → `ANALYSIS_SUBMITTED`
9. **Главная карточка:** `🟢 🧪 1 июн.` + accordion сохраняется

## Flow 3: 📅 Перенести → ❌ Не пришла

1-7 как Flow 2.
8. Суб-карточка → ❌ Не пришла → LLM текст → календарь → `ACTION_CANCELLED(reason_code=no_show)`
9. **Главная карточка:** `❌ 🧪 1 июн.` + accordion

## Flow 4: Просрочка

Дата анализов прошла, trainee ничего не нажал:
- **Главная карточка:** `🟠 🧪 10 мая ⚠️ 5 дн. назад`
- Суб-карточка та же: 🟢 Пришла / 📅 Перенести / ❌ Не пришла

## Flow 5: Пересдача (re-entry)

После CLOSED (🟢 или ❌) → нажатие 🧪 в подменю → календарь (новый цикл, `is_retake=True`).
Новый цикл НЕ сбрасывает другие этапы (🥼, 🤒, 🥼🥼).

## Навигация

- ◀ Назад на суб-карточке → подменю 🧪🥼🤒
- ◀ Отмена на календаре назначения → экран выбора программы (а не подменю)
- Переносы неограниченны

## S44 updates
- **Per-stage compute reads**: `_is_track_b_any_stage_active` reads `card.analyses.kind` / `card.doctor_1st.kind` / `card.treatment.kind` / `card.doctor_2nd.kind` instead of monolith `card.track_b.*_kind`. Fixes stale green button after analyses close.
- **Calendar cancel → program choice**: ◀ Отмена on the analyses date-picker calendar returns to the program choice screen, not the Track B submenu.
- **Reschedule calendar full header**: analyses reschedule compound flow stage 2 (calendar) uses `show_stage2_calendar` — renders full card header instead of plain-text title.
- **Sub-card status circles**: all three ACTIVE sub-cards (🧪 analyses waiting, 🥼 doctor 1st, 🤒 treatment) now render `status_circle()` (🟡 on-time / 🟠 overdue) prefix on their track line.
- **Accordion preservation on CLOSED_SUCCESS**: `compute_analyses` preserves `full_ru`/`full_uz` through `ANALYSIS_SUBMITTED` → `CLOSED_SUCCESS` transition. `build_analyses_lines` passes these to `TrackLine`.
- **S36 independence for analysis cycles**: new `ACTION_SCHEDULED(kind=analysis)` no longer resets doctor_1st / treatment / doctor_2nd per-stage state. Each stage persists until its own re-scheduling event.

## S42 updates
- **Program choice deferred write**: при выборе программы (Сурмама / Сурмама+донор) program_type пишется в FSM (`pending_program_type`), а НЕ в DB. Запись в DB происходит только при SAVE календаря. Отмена → DB не тронута.
- **Calendar header with card**: после выбора программы календарь показывает полный header карточки с program_type, а не минимальный заголовок.
- **compute_track_b: doctor_1st/doctor_2nd tracking**: события `doctor_1st` и `doctor_2nd` добавляются в `analysis_chain_ids`, позволяя `ANALYSIS_RESULT` с `previous_event_id` на doctor event корректно обрабатываться.
- **treatment_completed handler**: `ACTION_CANCELLED(treatment_completed)` теперь обрабатывается: `_treatment_kind = CLOSED_SUCCESS`, цепочки очищаются.
- **appointment_event_id preservation**: поле сохраняется через TREATMENT_ACTIVE state.
- **Expandable text preservation**: `full_ru`/`full_uz` из ACTION_EXTENDED сохраняются через ANALYSIS_SUBMITTED и отображаются на main card track line `doctor_1st_waiting`.
- **Program_type on all sub-cards**: все 8 суб-карточек передают `compute_effective_program` → `build_subcard_header`.
