# Phase S30 — 10 bug fixes: calendars, buttons, accordion, DIF/Flight entry, NOT_JOINED, fresh cycle

## Summary table

| # | What's broken | Scope |
|---|---|---|
| 1 | Period cancel flow has no calendar — date always = today | `period_cancel_flow.py` → compound 2-stage + service + fold |
| 2 | Button `❌ Не начались` misleading — should be `❌ Отказ` (refusal) | `period_templates.py` + `sub_period.py` |
| 3 | Coke extend button allows unlimited extensions — should limit to 1 | `sub_coke.py` render + handler guard + popup |
| 4 | Коки button stays blue when Другое active — should be red | `main_card.py` line 278 WAITING_COKE override |
| 5 | Track A loses accordion text on close (Месячные + Коки) | `period.py` fold + `track_a_line.py` render |
| 6 | DIF entry creates INJECTED (done) instead of RESCHEDULED (pending) — S29 Bug #13 not implemented | `dispatcher.py` + new `dif_entry_picker.py` |
| 7 | Flight entry creates FLOWN (finalization!) instead of RESCHEDULED (pending) — same as Bug 6 | `card.py` + new `flight_entry_picker.py` + `not_flown_flow.py` compound |
| 8 | NOT_JOINED blocks card — should stay NORMAL after "Не попала в программу" (moved from S26) | `enums.py` + `card_mode.py` + `finality.py` + `dif.py` + `main_card.py` |
| 9 | Анализы button stays blue when anketa incomplete — should be red | `main_card.py` keyboard builder |
| 10 | Contact after return-to-queue shows as IDLE instead of 🆕 NEW | `filter_predicates.py` + fold `is_fresh_cycle` flag |

---

## Bug 1: Missing calendar stage in period cancel flow

### Current flow (broken)
```
Main card → [🌙 Месячные] → Sub-period card → [❌ Не начались]
→ Flow screen (text input) → LLM normalize
→ IMMEDIATELY saves cancel_waiting_period(no date)
→ Main card (closed_at = created_at = today)
```

### Expected flow (fixed)
```
Main card → [🌙 Месячные] → Sub-period card → [❌ Отказ]
→ Flow screen (text input) → LLM normalize
→ Save LLM result to FSM (ZERO DB writes)
→ Calendar screen (stage 2) → trainee picks date
→ cancel_waiting_period(cancel_date=chosen) → Main card
```

### Screens

**Screen 1 — Main card** (WAITING_PERIOD active):
```
Каримова Саида
29 лет 📍 Кашкадарьинская
📏 158/50 (ИМТ 20)
🩸 IV(+) 👩‍👧 1 😞 3

📞 +998901110008⭐️🔮⚠

🎯 Сурмама

🟡 🌙 14 мая

[🌙 Месячные] [🧪 Анализы]     ← trainee taps 🌙 Месячные
[🔖 Другое]   [💉 ДИФ]
[✈️ Вылет]    [✏️ Изменить]
[↩️ В обзвон] [🗑 В архив]
[◀ К списку]
```

**Screen 2 — Sub-period card** "Ждём месячные":
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🌙 14 мая

[🟢 Начались]  [📅 Перенести]
[◀ Назад]      [❌ Отказ]       ← trainee taps ❌ Отказ
```

**Screen 3 — Flow screen** (text input, stage 1):
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🟡 🌙 14 мая

«Введите текст…»

[◀ Отмена]
```
Trainee types: "муж против" → LLM normalizes → result saved to FSM, NOT to DB.

**Screen 4 — Calendar** (stage 2, currently MISSING):
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🟡 🌙 14 мая
  «муж запретил программу»

«Выбери дату»

[       calendar widget       ]
[◀ Отмена]
```
Trainee picks date → `cancel_waiting_period(cancel_date=chosen)` → renders main card.

**Screen 5 — Main card** (after save):
```
Каримова Саида
...

❌ 🌙 12 мая              ← chosen date, NOT "today"
  «муж запретил программу»

[🌙 Месячные] [🧪 Анализы]
[🔖 Другое]   [💉 ДИФ]
[✈️ Вылет]    [✏️ Изменить]
[↩️ В обзвон] [🗑 В архив]
[◀ К списку]
```

### Screen variants — program type and overdue circles

**Program type** — the `🎯` line shows one of three variants depending on `contact.program_type`:
```
🎯 Сурмама                    ← program_type = "surrogate"
🎯 Сурмама + донор            ← program_type = "surrogate_donor"
(line absent)                  ← program_type = None
```

**Status circles** — `status_circle(expected, today)` returns:
```
🟡 🌙 20 мая                  ← on time (expected >= today)
🟠 🌙 10 мая ⚠️ 4 дн. назад  ← overdue (expected < today)
```
Same logic applies to ALL track lines (🌙, 💊, 🔖, 💉, ✈️).

---

## Bug 2: Button rename `❌ Не начались` → `❌ Отказ`

### Reason
"Не начались" means "didn't start" — implies a medical event (period didn't arrive). But this flow is a **refusal**: trainee writes a reason why the girl is stopping, then picks a date. "Отказ" (refusal) matches the actual semantics.

### Template change

| Method | Was (ru) | Was (uz) | Now (ru) | Now (uz) |
|---|---|---|---|---|
| `btn_period_not_started()` | `❌ Не начались` | `❌ Boshlanmagan` | `❌ Отказ` | `❌ Rad etish` |

Method renamed: `btn_period_not_started()` → `btn_refusal()`.

## Files affected

| File | Change |
|---|---|
| `potential/.../handlers/track_a/period_cancel_flow.py` | Convert from one-step to compound 2-stage. Add `waiting_cancel_date` to `PeriodCancelSG`. Stage 1 saves LLM result to FSM + shows calendar via `show_stage2_calendar`. Stage 2 reads FSM + calls `cancel_waiting_period(cancel_date=chosen)`. Add stage 2 cancel handler. |
| `potential/services/protocols.py` | Add `cancel_date: date` parameter to `PeriodCanceller.cancel_waiting_period()` |
| `potential/services/period_service.py` | Accept `cancel_date`, write `"cancel_date": cancel_date.isoformat()` to event payload |
| `potential/services/track_state/period.py` | Line 242: read `cancel_date` from payload, fallback to `ev.created_at.date()` for old events without the field |
| `potential/.../templates/period_templates.py` | Rename `btn_period_not_started()` → `btn_refusal()`. Update text: `❌ Не начались` → `❌ Отказ` (ru), `❌ Boshlanmagan` → `❌ Rad etish` (uz) |
| `potential/.../render/sub_period.py` | Update call: `btn_period_not_started()` → `btn_refusal()` |
| `potential/.../handlers/__init__.py` | Add `PeriodCancelSG.waiting_cancel_date` to calendar content filter registration (line ~249) |
| Tests: `test_period_cancel_flow.py` | Rewrite: compound flow (LLM → calendar → save), cancel at both stages |
| Tests: `test_period.py` | Add: `cancel_date` from payload → `closed_at`; missing `cancel_date` → fallback to `created_at` |
| Tests: `test_sub_period_render.py` | Update: `"❌ Не начались"` → `"❌ Отказ"` assertion (line 101) |
| `docs/potential/main-card.md` | Update sub-period button label |

## What stays unchanged
- `PeriodSubAction.WAITING_CANCEL` — callback enum value unchanged (persisted only in callback_data)
- `EventType.ACTION_CANCELLED` — event type stays the same
- `ReasonCode.PERIOD_CANCELLED` — reason code stays the same
- `track_a_line.py` rendering — already correct, just reads `closed_at` from fold state

## Backward compatibility
- Old events without `cancel_date` in payload: fold falls back to `ev.created_at.date()` (current behavior preserved)
- No migration needed — only payload evolution (adding a key is always safe per §JSONB payload evolution)

## Tests
- Compound flow: stage 1 LLM → FSM stash → calendar shown (stage 2)
- Stage 2 calendar pick → `cancel_waiting_period(cancel_date=chosen)` called
- Stage 1 cancel → returns to sub-period card
- Stage 2 cancel → returns to sub-period card
- Fold: `cancel_date` from payload → `closed_at`
- Fold: missing `cancel_date` (old events) → fallback to `created_at`
- Button text: verify `btn_refusal()` returns `❌ Отказ` / `❌ Rad etish`
- Content filter: new `waiting_cancel_date` state registered

---

## Bug 3: Coke extend button — limit of one extension

### Business rule
A coke course lasts **21 days**. A trainee can **extend** it exactly **one time** — that adds another 21 days (total 42). After that, extending again is **forbidden**. The trainee must finish the course (`🟢 Готово`) or stop it (`❌ Перестала`).

### How it works in the data
The fold in `period.py` tracks `extension_count`:
- Fresh coke start → `extension_count = 0`
- First `COKE_EXTENDED` event → `extension_count = 1`
- The sub-card keyboard receives this count from `PeriodTrackState.extension_count`.

### Current behavior (broken)

The `📅 Продлить` button is always **blue** (primary) and always opens the extend flow — even after the first extension. Nothing stops trainee from extending a second time.

**Sub-coke card, AFTER one extension (`extension_count == 1`):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

💊 3 июн. 1/42

┌──────────────┬──────────────┐
│ 🟢 Готово    │ 📅 Продлить  │  ← СИНЯЯ (primary) — пускает в flow
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Перестала  │
└──────────────┴──────────────┘
```
Trainee taps `📅 Продлить` → flow opens → can extend a SECOND time. **Should not happen.**

### Expected behavior (fixed)

**Sub-coke card, BEFORE any extension (`extension_count == 0`) — no change:**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

💊 3 июн. 1/21

┌──────────────┬──────────────┐
│ 🟢 Готово    │ 📅 Продлить  │  ← СИНЯЯ (primary) — flow opens normally
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Перестала  │
└──────────────┴──────────────┘
```
Trainee taps `📅 Продлить` → flow opens → extension saved → `extension_count` becomes 1. **This is OK.**

**Sub-coke card, AFTER one extension (`extension_count >= 1`) — the fix:**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

💊 3 июн. 1/42

┌──────────────┬──────────────┐
│ 🟢 Готово    │ 📅 Продлить  │  ← КРАСНАЯ (danger) — visual warning
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Перестала  │
└──────────────┴──────────────┘
```
Trainee taps the RED `📅 Продлить` → **toast popup** appears at the top of the screen, auto-disappears after ~3 seconds:
```
┌─────────────────────────────────────┐
│ ⚠️ Продлить можно только 1 раз     │
└─────────────────────────────────────┘
```
The flow does **NOT** open. Trainee stays on the sub-coke card. She can only `🟢 Готово` (finish) or `❌ Перестала` (stop).

### How the fix works step by step

1. **Render** (`sub_coke.py`): `build_sub_coke_keyboard` receives `extension_count` from `PeriodTrackState`. When `extension_count >= 1`, the `📅 Продлить` button renders with `style="danger"` (red) instead of `style="primary"` (blue). All other buttons stay the same.
2. **Handler guard** (dispatch for `COKE_EXTEND`): before entering the extend flow, check `card.track_a.extension_count >= 1`. If true → `callback.answer(popup_extend_limit())` (toast, `show_alert=False`) → `return`. The flow never starts.
3. **Template** (`period_templates.py`): new method `CokeActiveTemplates.popup_extend_limit()` returns:
   - ru: `⚠️ Продлить можно только 1 раз`
   - uz: `⚠️ Faqat 1 marta uzaytirish mumkin`

### Files affected

| File | Change |
|---|---|
| `potential/.../render/sub_coke.py` | `build_sub_coke_keyboard(contact_id, extension_count)`. When `extension_count >= 1` → `📅 Продлить` button uses `style="danger"`. |
| `potential/.../handlers/` (COKE_EXTEND dispatch) | Guard: fetch card → if `track_a.extension_count >= 1` → `callback.answer(popup_extend_limit())` → return. No flow entry. |
| `potential/.../templates/period_templates.py` | Add `CokeActiveTemplates.popup_extend_limit()` → bilingual toast text. |
| Tests | Render: `extension_count=0` → primary; `extension_count=1` → danger. Handler: popup fired, flow not entered. |

### What stays unchanged
- The `COKE_EXTEND` callback action enum value
- The `coke_extend_flow.py` flow itself (it just won't be reachable when `extension_count >= 1`)
- The `extension_count` fold logic in `period.py`

---

## Bug 4: Кнопка "Коки" синяя вместо красной когда "Другое" активно

### Проблема
На главной карточке, когда Track C (Другое) **активно**, все кнопки действий должны быть **красными** (danger) — визуальный сигнал trainee: "сначала закрой Другое". Попап при нажатии уже работает правильно: `⚠ Сначала закрой «Другое»`. Но кнопка `💊 Коки` остаётся **синей** (primary) вместо красной.

### Причина
`main_card.py` строка 278-279 — жёсткий override:
```python
if card.track_a.kind == TrackStateKind.WAITING_COKE:
    style_a = "primary"   # перезаписывает danger → primary
```
`_action_btn_style()` уже вернула `"danger"` (потому что `track_c.kind == OTHER_ACTIVE`), но override для WAITING_COKE перетирает результат без проверки Другого.

### Экран — сейчас (сломано)

Track C (Другое) активно + Track A в состоянии WAITING_COKE:
```
Каримова Саида
29 лет 📍 Кашкадарьинская
...

🟢 🌙 16 мая
🟢 🧪 14 мая
🟡 🧪 14 мая
  14 июн. через 31 дн.            ← Track C (Другое) АКТИВНО
  «Через месяц вернётся...»
🟢 🧪 15 мая

┌──────────────┬──────────────┐
│ 💊 Коки      │ 🧪 Анализы   │  ← Коки СИНЯЯ, остальные красные
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ       │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить  │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│         ◀ К списку          │
└─────────────────────────────┘
```
Trainee нажимает синюю `💊 Коки` → popup `⚠ Сначала закрой «Другое»` (работает). Но цвет кнопки не соответствует — должна быть красной.

### Экран — как должно быть (фикс)
```
... (то же самое)

┌──────────────┬──────────────┐
│ 💊 Коки      │ 🧪 Анализы   │  ← Коки КРАСНАЯ, как все остальные
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ       │
...
```
Попап `⚠ Сначала закрой «Другое»` при нажатии — уже работает, не трогаем.

### Фикс
Строка 278-279 в `main_card.py` — WAITING_COKE override только когда Track C **не** активно:
```python
if (card.track_a.kind == TrackStateKind.WAITING_COKE
        and card.track_c.kind != TrackStateKind.OTHER_ACTIVE):
    style_a = "primary"
```

### Files affected

| File | Change |
|---|---|
| `potential/.../render/main_card.py` | Line 278: WAITING_COKE override conditional on Track C not OTHER_ACTIVE |
| Tests | WAITING_COKE + OTHER_ACTIVE → danger; WAITING_COKE without Другое → primary |

---

## Bug 5: Track A (Месячные + Коки) теряет accordion текст при закрытии

### Бизнес-правило
Когда trainee делает действие с текстом (перенос, продление, отмена), этот текст показывается в accordion `«...»` на главной карточке. Текст должен **оставаться** на карточке пока trainee не сделает следующее действие с новым текстом. Track C (Другое) уже работает так. Track A (Месячные + Коки) — нет.

### Как работает Track C (правильно) — для сравнения

**Шаг 1.** Trainee создаёт "Другое" с текстом: `«Идёт на свадьбу 30 мая.»`
```
💭 14 июн. через 31 дн.
  «Идёт на свадьбу 30 мая.»       ← accordion виден
```
**Шаг 2.** Trainee нажимает `🟢 Готово` — закрывает без нового текста.
```
🟢 🔖 30 мая
  «Идёт на свадьбу 30 мая.»       ← текст СОХРАНИЛСЯ ✅
```

### Как ломается Track A — Месячные

**Шаг 1.** Trainee ждёт месячные. Переносит дату с причиной: `«муж в командировке»`
```
🟡 🌙 20 мая
  «муж в командировке»             ← accordion виден ✅
```
**Шаг 2.** Trainee нажимает `🟢 Начались` — месячные пришли, переход в WAITING_COKE.
```
🟢 🌙 16 мая                       ← текст ПОТЕРЯЛСЯ ❌
```
**Должно быть:**
```
🟢 🌙 16 мая
  «муж в командировке»             ← текст СОХРАНЁН ✅
```

### Как ломается Track A — Коки

**Шаг 1.** Trainee пьёт коки. Продлила курс с причиной: `«врач назначил ещё месяц»`
```
🟡 💊 3 июн. 1/42
  «врач назначил ещё месяц»        ← accordion виден ✅
```
**Шаг 2.** Trainee нажимает `🟢 Готово` — курс завершён, переход в CLOSED_SUCCESS.
```
🟢 💊 3 июн. 21/42                 ← текст ПОТЕРЯЛСЯ ❌
```
**Должно быть:**
```
🟢 💊 3 июн. 21/42
  «врач назначил ещё месяц»        ← текст СОХРАНЁН ✅
```

### Причина — 2 слоя

**Слой 1 — Fold** (`period.py`): при переходе в новое состояние, если событие не содержит текст, fold должен нести `full_ru`/`full_uz` из предыдущего состояния. Сейчас теряет в двух местах:
- Строка 175: `PERIOD_STARTED` → `WAITING_COKE` — нет `full_ru`
- Строка 191: `COKE_COURSE_FINISHED` → `CLOSED_SUCCESS` — нет `full_ru`

**Слой 2 — Render** (`track_a_line.py`): даже если fold передаст текст, рендер не ставит его в TrackLine:
- `_period_success_line()` (строка 22) — не передаёт `full_ru`
- `CLOSED_SUCCESS` линия (строка 96) — не передаёт `full_ru`

### Фикс

**Fold** (`period.py`): при переходах без текста — нести `state.full_ru`/`state.full_uz` вперёд:
```python
# PERIOD_STARTED → WAITING_COKE
state = PeriodTrackState(
    kind=TrackStateKind.WAITING_COKE,
    period_date=period_date,
    full_ru=state.full_ru,    # ← carry forward
    full_uz=state.full_uz,    # ← carry forward
)

# COKE_COURSE_FINISHED → CLOSED_SUCCESS
state = PeriodTrackState(
    kind=TrackStateKind.CLOSED_SUCCESS,
    ...
    full_ru=state.full_ru,    # ← carry forward
    full_uz=state.full_uz,    # ← carry forward
)
```

**Render** (`track_a_line.py`): передавать `full_ru`/`full_uz` в TrackLine для ВСЕХ состояний:
```python
# _period_success_line — принять и передать
def _period_success_line(period_date, today, full_ru="", full_uz=""):
    return TrackLine(
        sort_date=period_date,
        text=f"🟢 🌙 {format_day_month_short(period_date, today=today)}",
        full_ru=full_ru,
        full_uz=full_uz,
    )

# CLOSED_SUCCESS — передать
lines.append(
    TrackLine(
        sort_date=state.closed_at,
        text=f"🟢 💊 {date_str} {counter}",
        full_ru=state.full_ru,
        full_uz=state.full_uz,
    )
)
```

### Files affected

| File | Change |
|---|---|
| `potential/services/track_state/period.py` | `PERIOD_STARTED` и `COKE_COURSE_FINISHED`: carry `state.full_ru`/`state.full_uz` forward |
| `potential/.../render/track_a_line.py` | `_period_success_line` + `CLOSED_SUCCESS`: pass `full_ru`/`full_uz` to TrackLine |
| Tests | Fold: verify `full_ru` survives WAITING_COKE and CLOSED_SUCCESS transitions. Render: verify accordion in all Track A closed lines. |

---

## Bug 6: DIF entry creates INJECTED instead of RESCHEDULED (S29 Bug #13 not implemented)

### Бизнес-правило
ДИФ должен работать **точно как Другое**:
1. Не назначен → trainee нажимает `[💉 ДИФ]` → сразу календарь → выбирает дату → `DIF_RESCHEDULED` (жёлтая, **ожидание**)
2. Назначен → trainee нажимает `[💉 ДИФ]` → суб-карточка с кнопками (Уколола, Перенести, Пропустила, Назад)
3. `[🟢 Уколола]` → календарь → `DIF_INJECTED` (зелёная, **готово**)

Сейчас шаг 1 сразу создаёт `DIF_INJECTED` (готово) вместо `DIF_RESCHEDULED` (ожидание). Trainee не может "запланировать" ДИФ — он сразу закрывается как сделанный.

### Причина
S29 создала `dispatcher.py` с правильной маршрутизацией, но entry path вызывает `enter_dif_ok_picker` → `mark_dif_injected`. Должен вызывать новый entry handler → `reschedule_dif` (сервис уже существует).

### Текущий flow (сломано)

**Шаг 1 — Главная карточка (ДИФ не назначен):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская
...

🟢 🧪 4 мая
  «Визит к стоматологу, лечение кариеса, клиника Дент-Люкс»

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]       ← trainee нажимает
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

**Шаг 2 — Календарь:**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

«Выбери дату»
📅 < Май 2026 >
...
[◀ Отмена]
```
Trainee выбирает 14 мая →

**Шаг 3 — Главная карточка (СЛОМАНО — сразу INJECTED/зелёная):**
```
Каримова Саида
...

🟢 🧪 4 мая
  «Визит к стоматологу, лечение кариеса, клиника Дент-Люкс»
🟢 💉 14 мая                    ← ЗЕЛЁНАЯ = ГОТОВО. Должна быть жёлтая!

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
...
```
Trainee нажимает `[💉 ДИФ]` опять → снова открывается календарь (как будто ДИФ не назначен). Нет суб-карточки. Дата не обновляется.

### Ожидаемый flow (после фикса)

**Шаг 1 — Главная карточка (ДИФ не назначен):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская
...

🟢 🧪 4 мая
  «Визит к стоматологу, лечение кариеса, клиника Дент-Люкс»

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]       ← trainee нажимает
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

**Шаг 2 — Календарь (сразу, без суб-карточки, без LLM):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

«Выбери дату»
📅 < Май 2026 >
...
[◀ Отмена]
```
Trainee выбирает 14 мая → `reschedule_dif(new_date=14 мая)` → `DIF_RESCHEDULED` →

**Шаг 3 — Главная карточка (DIF_RESCHEDULED — жёлтая, ожидание):**
```
Каримова Саида
...

🟢 🧪 4 мая
  «Визит к стоматологу, лечение кариеса, клиника Дент-Люкс»
🟡 💉 14 мая                    ← ЖЁЛТАЯ = ОЖИДАНИЕ ✅

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
...
```

**Шаг 4 — Trainee нажимает `[💉 ДИФ]` → суб-карточка:**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

💉 14 мая

[🟢 Уколола]   [📅 Перенести]
[◀ Назад]      [❌ Пропустила]
```

**Шаг 5а — `[🟢 Уколола]` → календарь → `DIF_INJECTED`:**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

💉 14 мая

«Выбери дату»
📅 ...
[◀ Отмена]
```
Trainee выбирает 14 мая → `mark_dif_injected(dif_date=14 мая)` →
```
Каримова Саида
...

🟢 💉 14 мая                    ← ЗЕЛЁНАЯ = ГОТОВО ✅

[🌙 Месячные]  [🧪 Анализы]
...
```

**Шаг 5б — `[📅 Перенести]` → LLM + календарь → `DIF_RESCHEDULED` (новая дата):**
```
LLM экран:                          Календарь:
Каримова Саида                Каримова Саида
29 лет 📍 Кашкадарьинская           29 лет 📍 Кашкадарьинская

💉 14 мая                           💉 14 мая
                                     «врач перенёс на неделю»

«Введите текст…»                   «Выбери дату»
[◀ Отмена]                          📅 ...
                                    [◀ Отмена]
```
Trainee пишет "врач перенёс на неделю" → LLM → выбирает 21 мая →
```
Каримова Саида
...

🟡 💉 21 мая                    ← дата обновилась
  «врач перенёс на неделю»       ← accordion появился
```

**Шаг 5в — `[❌ Пропустила]` → LLM + календарь → `DIF_SKIPPED`:**
```
LLM экран:                          Календарь:
Каримова Саида                Каримова Саида
29 лет 📍 Кашкадарьинская           29 лет 📍 Кашкадарьинская

💉 14 мая                           💉 14 мая
                                     «боится уколов»

«Введите текст…»                   «Выбери дату»
[◀ Отмена]                          📅 ...
                                    [◀ Отмена]
```
Trainee пишет "боится уколов" → LLM → выбирает 12 мая →
```
Каримова Саида
...

❌ 💉 12 мая                    ← КРАСНАЯ = ПРОПУЩЕН
  «боится уколов»                ← accordion
```

### Повторное назначение ДИФ после закрытия

После `🟢 Уколола` (injected) или `❌ Пропустила` (skipped) — trainee нажимает `[💉 ДИФ]` → сразу календарь (как в шаге 2 выше) → новый `DIF_RESCHEDULED`. Fold использует last-event-wins — новый event заменяет старый.

### Технические изменения

**1. Новый entry handler** — `dif_entry_picker.py` (или модифицировать dispatcher):
- Открывает календарь
- При выборе даты вызывает `reschedule_dif(new_date=chosen)` (сервис уже существует, `short_ru`/`short_uz` опциональны)
- Cancel → возврат на главную карточку
- FSM state: новый `DifEntrySG.waiting_date` или переиспользовать существующий

**2. Dispatcher** (`track_d/dispatcher.py`):
- `dif_phase != "rescheduled"` → вызывать **новый** `enter_dif_entry_picker` вместо `enter_dif_ok_picker`
- `dif_phase == "rescheduled"` → суб-карточка (уже работает)

**3. `dif_ok_picker.py`** — остаётся для `[🟢 Уколола]` из суб-карточки. Без изменений.

**4. Content filter** — зарегистрировать `DifEntrySG.waiting_date` с calendar rule (если новый SG)

### Files affected

| File | Change |
|---|---|
| `potential/.../handlers/track_d/dif_entry_picker.py` | **New**: calendar picker → `reschedule_dif(new_date)`. Аналог `other_end_date_picker.py` но без LLM (только дата). |
| `potential/.../handlers/track_d/dispatcher.py` | Entry path: `enter_dif_ok_picker` → `enter_dif_entry_picker` |
| `potential/.../handlers/track_d/states.py` | Add `DifEntrySG.waiting_date` (если новый SG) |
| `potential/.../handlers/__init__.py` | Import + register new SG + content filter calendar rule |
| `potential/.../handlers/track_d/dif_ok_picker.py` | **No change** — remains for `[🟢 Уколола]` from sub-card |
| Tests | Entry flow creates `DIF_RESCHEDULED`; sub-card `[🟢 Уколола]` creates `DIF_INJECTED`; re-assignment after close works |

---

---

## Bug 7: Flight entry creates FLOWN instead of RESCHEDULED (same as Bug 6 but for ✈️ Вылет)

### Бизнес-правило
Вылет работает **точно как ДИФ** (Bug 6), с одним отличием: `[🟢 Улетела]` — это **финализация** (контакт переходит в IN_PROGRAM, коки автоматически останавливаются). Все остальные шаги идентичны.

1. Не назначен → trainee нажимает `[✈️ Вылет]` → сразу календарь → выбирает дату → `FLIGHT_RESCHEDULED` (жёлтая, **ожидание**)
2. Назначен → trainee нажимает `[✈️ Вылет]` → суб-карточка с кнопками (Улетела, Перенести, Не улетела, Назад)
3. `[🟢 Улетела]` → календарь → `FLOWN` (финализация — контакт = IN_PROGRAM)

Сейчас шаг 1 сразу создаёт `FLOWN` (контакт уходит в IN_PROGRAM) вместо `FLIGHT_RESCHEDULED` (ожидание).

### Причина
`card.py` строка 210-227: `if flight_phase != "rescheduled"` → вызывает `enter_fly_ok_picker` → `mark_flown`. Должен вызывать новый `enter_flight_entry_picker` → `reschedule_flight` (сервис уже существует).

### Entry flow — назначение даты вылета

**Шаг 1 — Главная карточка (Вылет не назначен):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская
📏 158/50 (ИМТ 20)
🩸 IV(+) 👶 1

🎯 Сурмама

🟢 💉 14 мая

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]    ← trainee нажимает ✈️ Вылет
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

**Шаг 2 — Календарь (сразу, без суб-карточки, без LLM):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

«Выбери дату»
📅 < Июнь 2026 >
...
[◀ Отмена]
```
Trainee выбирает 10 июня → `reschedule_flight(new_date=10 июня)` → `FLIGHT_RESCHEDULED` →

**Шаг 3 — Главная карточка (FLIGHT_RESCHEDULED — жёлтая, ожидание):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская
📏 158/50 (ИМТ 20)
🩸 IV(+) 👶 1

🎯 Сурмама

🟢 💉 14 мая
🟡 ✈️ 10 июня через 27 дн.     ← ЖЁЛТАЯ = ОЖИДАНИЕ ✅

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

**Вариант с программой Сурмама + донор:**
```
🎯 Сурмама + донор
```

**Вариант без программы:**
```
(строка 🎯 отсутствует)
```

**Вариант с просрочкой:**
```
🟠 ✈️ 5 мая ⚠️ 9 дн. назад    ← ОРАНЖЕВАЯ = ПРОСРОЧЕН
```

### Суб-карточка Вылет + `[📅 Перенести]`

**Шаг 4 — Trainee нажимает `[✈️ Вылет]` при FLIGHT_RESCHEDULED → суб-карточка:**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

✈️ 10 июня через 27 дн.

[🟢 Улетела]   [📅 Перенести]
[◀ Назад]      [❌ Не улетела]
```
Trainee нажимает `[📅 Перенести]` →

**Шаг 5 — LLM экран (track line без accordion — текста ещё нет):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

🟡 ✈️ 10 июня через 27 дн.

«Введите текст…»
[◀ Отмена]
```
Trainee пишет "билеты перенесли на неделю" → LLM →

**Шаг 6 — Календарь (НОВОЕ описание из LLM в accordion):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

🟡 ✈️ 10 июня через 27 дн.
  «билеты перенесли на неделю»

«Выбери дату»
📅 ...
[◀ Отмена]
```
Trainee выбирает 17 июня → `reschedule_flight(new_date=17 июня, short_ru=..., full_ru=...)` →

**Шаг 7 — Главная карточка (дата + accordion обновлены):**
```
Каримова Саида
...

🟢 💉 14 мая
🟡 ✈️ 17 июня через 34 дн.     ← дата обновилась
  «билеты перенесли на неделю»   ← accordion появился

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

### `[❌ Не улетела]` → LLM + календарь → `NOT_FLOWN`

**Шаг 4 — Суб-карточка (trainee нажимает `[❌ Не улетела]`):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

✈️ 10 июня через 27 дн.

[🟢 Улетела]   [📅 Перенести]
[◀ Назад]      [❌ Не улетела]    ← нажимает
```

**Шаг 5 — LLM экран:**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

🟡 ✈️ 10 июня через 27 дн.

«Введите текст…»
[◀ Отмена]
```
Trainee пишет "муж запретил в последний момент" → LLM →

**Шаг 6 — Календарь (НОВОЕ описание из LLM):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

🟡 ✈️ 10 июня через 27 дн.
  «муж запретил в последний момент»

«Выбери дату»
📅 ...
[◀ Отмена]
```
Trainee выбирает 8 июня → `mark_not_flown(not_flown_date=8 июня, short_ru=..., full_ru=...)` →

**Шаг 7 — Главная карточка:**
```
Каримова Саида
...

🟢 💉 14 мая
❌ ✈️ 8 июня                    ← КРАСНАЯ = НЕ УЛЕТЕЛА
  «муж запретил в последний момент»

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

**Важно:** текущий `not_flown_flow.py` — one-step (LLM → done, без календаря). Нужно конвертировать в compound 2-stage (LLM → календарь → save). Та же проблема что Bug 1 (period cancel).

**Повторное назначение:** после `❌ Не улетела` trainee нажимает `[✈️ Вылет]` → сразу календарь → новый `FLIGHT_RESCHEDULED`.

### `[🟢 Улетела]` → календарь → `FLOWN` → popup + **сразу список**

Это **финализация** — самое важное действие в системе. Контакт уходит в программу.

**Шаг 4 — Суб-карточка (trainee нажимает `[🟢 Улетела]`):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

✈️ 10 июня через 27 дн.

[🟢 Улетела]   [📅 Перенести]    ← нажимает 🟢 Улетела
[◀ Назад]      [❌ Не улетела]
```

**Шаг 5 — Календарь:**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

✈️ 10 июня через 27 дн.

«Выбери дату»
📅 ...
[◀ Отмена]
```
Trainee выбирает 10 июня → `mark_flown(flight_date=10 июня)` →

**Что происходит при FLOWN (всё в одной транзакции):**
1. Создаёт `FLOWN` event с выбранной датой
2. **Останавливает ВСЕ параллельные активные действия** — если в этот момент были активные коки, ожидание месячных, другое, ДИФ — всё автоматически закрывается
3. Контакт переходит в статус `IN_PROGRAM` — карточка блокируется, остаётся только Изменить и К списку

**Шаг 6 — Сразу СПИСОК** (не карточка!) + popup toast:
```
┌─────────────────────────────────────┐
│ ✈️ Улетела на программу            │  ← toast, пропадает ~3 сек
└─────────────────────────────────────┘

[список контактов]                     ← trainee сразу видит список
```
Контакт исчезает из рабочего списка (он в программе). Trainee продолжает работу с другими контактами.

**Примечание:** после `🟢 Улетела` повторное назначение Вылета **невозможно** — контакт в IN_PROGRAM, карточки больше нет.

### Полный сценарий A: Entry → Перенос → Не улетела

**Шаг 1 — Главная карточка (Вылет не назначен):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская
📏 158/50 (ИМТ 20)
🩸 IV(+) 👶 1

🎯 Сурмама

🟢 💉 14 мая

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]    ← нажимает ✈️ Вылет
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

**Шаг 2 — Календарь (entry):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

«Выбери дату»
📅 < Июнь 2026 >
...
[◀ Отмена]
```
Выбирает 10 июня → `reschedule_flight(new_date=10 июня)` →

**Шаг 3 — Главная карточка (вылет назначен):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская
📏 158/50 (ИМТ 20)
🩸 IV(+) 👶 1

🎯 Сурмама

🟢 💉 14 мая
🟡 ✈️ 10 июня через 27 дн.

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]    ← нажимает ✈️ Вылет
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

**Шаг 4 — Суб-карточка:**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

✈️ 10 июня через 27 дн.

[🟢 Улетела]   [📅 Перенести]    ← нажимает 📅 Перенести
[◀ Назад]      [❌ Не улетела]
```

**Шаг 5 — LLM экран:**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

🟡 ✈️ 10 июня через 27 дн.

«Введите текст…»
[◀ Отмена]
```
Пишет "билеты перенесли на неделю" → LLM →

**Шаг 6 — Календарь (НОВЫЙ accordion из LLM):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

🟡 ✈️ 10 июня через 27 дн.
  «билеты перенесли на неделю»

«Выбери дату»
📅 ...
[◀ Отмена]
```
Выбирает 17 июня → `reschedule_flight(new_date=17 июня, full_ru=...)` →

**Шаг 7 — Главная карточка (перенос сохранён):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская
📏 158/50 (ИМТ 20)
🩸 IV(+) 👶 1

🎯 Сурмама

🟢 💉 14 мая
🟡 ✈️ 17 июня через 34 дн.
  «билеты перенесли на неделю»

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]    ← нажимает ✈️ Вылет
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

**Шаг 8 — Суб-карточка (С accordion от переноса):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

✈️ 17 июня через 34 дн.
  «билеты перенесли на неделю»

[🟢 Улетела]   [📅 Перенести]
[◀ Назад]      [❌ Не улетела]    ← нажимает ❌ Не улетела
```

**Шаг 9 — LLM экран:**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

🟡 ✈️ 17 июня через 34 дн.
  «билеты перенесли на неделю»

«Введите текст…»
[◀ Отмена]
```
Пишет "муж запретил в последний момент" → LLM →

**Шаг 10 — Календарь (НОВЫЙ accordion из LLM):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

🟡 ✈️ 17 июня через 34 дн.
  «муж запретил в последний момент»

«Выбери дату»
📅 ...
[◀ Отмена]
```
Выбирает 15 июня → `mark_not_flown(not_flown_date=15 июня, full_ru=...)` →

**Шаг 11 — Главная карточка (не улетела):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская
📏 158/50 (ИМТ 20)
🩸 IV(+) 👶 1

🎯 Сурмама

🟢 💉 14 мая
❌ ✈️ 15 июня
  «муж запретил в последний момент»

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

### Полный сценарий B: Entry → Перенос → Улетела

**Шаги 1-7 — те же что сценарий A** (entry → назначен → перенос → accordion сохранён)

**Шаг 8 — Суб-карточка (С accordion от переноса):**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

✈️ 17 июня через 34 дн.
  «билеты перенесли на неделю»

[🟢 Улетела]   [📅 Перенести]    ← нажимает 🟢 Улетела
[◀ Назад]      [❌ Не улетела]
```

**Шаг 9 — Календарь:**
```
Каримова Саида
29 лет 📍 Кашкадарьинская

🎯 Сурмама

✈️ 17 июня через 34 дн.
  «билеты перенесли на неделю»

«Выбери дату»
📅 ...
[◀ Отмена]
```
Выбирает 17 июня → `mark_flown(flight_date=17 июня)` →
- `FLOWN` event
- Останавливает ВСЕ параллельные действия
- Контакт → `IN_PROGRAM`

**Шаг 10 — Сразу СПИСОК + popup:**
```
┌─────────────────────────────────────┐
│ ✈️ Улетела на программу            │  ← toast, пропадает ~3 сек
└─────────────────────────────────────┘

[список контактов]
```
Карточки больше нет. Контакт в программе.

### `[❌ Не улетела]` — сейчас one-step, нужен compound 2-stage

Текущий `not_flown_flow.py` — one-step (LLM text → done, без календаря). Та же проблема что Bug 1 (period cancel). Нужно конвертировать в compound 2-stage (LLM → календарь → save).

### Технические изменения

**1. Новый entry handler** — `flight_entry_picker.py`:
- Календарь → `reschedule_flight(new_date=chosen)` (сервис уже существует)
- Cancel → возврат на главную карточку
- FSM state: `FlightEntrySG.waiting_date`

**2. `card.py`** (строка 210-227):
- `flight_phase != "rescheduled"` → вызывать `enter_flight_entry_picker` вместо `enter_fly_ok_picker`
- `flight_phase == "rescheduled"` → суб-карточка (уже работает)

**3. `fly_ok_picker.py`** — остаётся для `[🟢 Улетела]` из суб-карточки. Без изменений.

**4. `not_flown_flow.py`** — конвертировать из one-step в compound 2-stage (LLM → calendar → save). Добавить `not_flown_date` в service + fold.

**5. Content filter** — зарегистрировать `FlightEntrySG.waiting_date` + `NotFlownSG.waiting_not_flown_date` с calendar rule.

**6. Fold** (`dif.py`):
- `NOT_FLOWN` (line 83): читать `not_flown_date` из payload, fallback на `ev.created_at.date()`
- `FLOWN`: carry `flight_full_ru`/`flight_full_uz` forward (same pattern as Bug 5)

### Files affected

| File | Change |
|---|---|
| `potential/.../handlers/track_d/flight_entry_picker.py` | **New**: calendar → `reschedule_flight(new_date)` |
| `potential/features/potential_pipeline/handlers/card.py` | Line 210: `enter_fly_ok_picker` → `enter_flight_entry_picker` |
| `potential/.../handlers/track_d/not_flown_flow.py` | Convert one-step → compound 2-stage (LLM → calendar) |
| `potential/.../handlers/track_d/states.py` | Add `FlightEntrySG.waiting_date`, `NotFlownSG.waiting_not_flown_date` |
| `potential/.../handlers/__init__.py` | Import + register new SGs + content filter calendar rules |
| `potential/services/dif_service.py` | `mark_not_flown()` accept `not_flown_date: date` param |
| `potential/services/protocols.py` | `NotFlownMarker` signature: add `not_flown_date: date` |
| `potential/services/track_state/dif.py` | `NOT_FLOWN`: read `not_flown_date` from payload; `FLOWN`: carry `flight_full_ru/uz` forward |
| `potential/.../handlers/track_d/fly_ok_picker.py` | **No change** — remains for `[🟢 Улетела]` from sub-card |
| Tests | Entry → `FLIGHT_RESCHEDULED`; Улетела → `FLOWN` + IN_PROGRAM; Перенести compound; Не улетела compound; re-assignment after not_flown |

---

## Bug 8: NOT_JOINED blocks card — should stay NORMAL (moved from S26)

### Проблема
`CardMode.NOT_JOINED` блокирует карточку после "Не попала в программу" — trainee видит только 2 кнопки (В обзвон, В архив). Но "не попала" это НЕ конец: девушке могут назначить новый цикл (коки, ДИФ, вылет) и попробовать снова.

### Как сейчас (сломано)

Trainee нажимает "Не попала в программу" → event `CONTACT_NOT_JOINED_PROGRAM` →
```
Каримова Саида
...

❌ ✈️ 12 мая
  «муж запретил в последний момент»

[↩️ В обзвон]  [🗑 В архив]       ← ЗАБЛОКИРОВАНО — только 2 кнопки
[✏️ Изменить]  [◀ К списку]
```
Trainee не может начать новый цикл — карточка заблокирована.

### Как должно быть (фикс)

После "Не попала" карточка остаётся NORMAL с **всеми 9 кнопками**:
```
Каримова Саида
...

❌ ✈️ 12 мая
  «муж запретил в последний момент»

[🌙 Месячные]  [🧪 Анализы]       ← ВСЕ кнопки доступны
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```
Trainee может назначить новый Вылет, новый ДИФ, и т.д.

### Card mode enum — до/после

**До:** `NORMAL, OTHER_ACTIVE, REJECTED, IN_PROGRAM, NOT_JOINED`
**После:** `NORMAL, OTHER_ACTIVE, REJECTED, IN_PROGRAM`

### Rendering
`contact_not_joined_program` рендерится как закрытая Track D flight line (тот же стиль что `NOT_FLOWN`):
```
❌ ✈️ 12 мая
  «муж запретил в последний момент»
```

### Files affected

| File | Change |
|---|---|
| `potential/models/enums.py` | Delete `CardMode.NOT_JOINED`, delete `FinalStatus.NOT_JOINED` |
| `potential/services/track_state/card_mode.py` | Remove `CONTACT_NOT_JOINED_PROGRAM` check from `compute_card_mode()` |
| `potential/services/track_state/finality.py` | Remove `CONTACT_NOT_JOINED_PROGRAM` and `CONTACT_REJECTED` from `_FINALIZATION_MAP` |
| `potential/services/track_state/dif.py` | Add `CONTACT_NOT_JOINED_PROGRAM` to `compute_track_d()` fold — sets `flight_phase = "not_flown"` with `flight_short_*/flight_full_*` from payload |
| `potential/.../render/main_card.py` | Remove `if mode == CardMode.NOT_JOINED` keyboard branch |
| `potential/.../handlers/card.py` | Remove NOT_JOINED guard logic if any |
| `potential/services/track_state/filter_predicates.py` | Remove NOT_JOINED references |
| Tests | Clean up all `CardMode.NOT_JOINED` / `FinalStatus.NOT_JOINED` references |
| `docs/potential/main-card.md` | Remove NOT_JOINED mode section |
| `docs/potential/final-flow.md` | Update: "Не попала" is no longer terminal |

### What stays unchanged
- `EventType.CONTACT_NOT_JOINED_PROGRAM` — event type stays (persisted in DB)
- `not_joined_flow.py` — LLM flow for reason stays unchanged
- `FinalSubAction.NOT_JOINED` — sub-card button stays unchanged
- Event payload structure unchanged
- Analytics queries on `contact_not_joined_program` events work as before

---

---

## Bug 9: Кнопка Анализы не краснеет при неполной анкете

### Бизнес-правило
Когда анкета **не заполнена** (хотя бы одно из полей `age`, `height`, `weight`, `children_count`, `cesarean_count` = NULL), кнопка `🧪 Анализы` должна быть **красной** (danger). Popup уже работает: `⚠️ Заполни анкету полностью`.
Когда trainee открывает WebApp (✏️ Изменить), заполняет все поля и сохраняет → карточка перерисовывается → кнопка становится **синей** (primary) и flow открывается.

### Сейчас (сломано)
```
Каримова Саида
29 лет 📍 Кашкадарьинская
📏 (нет роста/веса)

[🌙 Месячные]  [🧪 Анализы]    ← СИНЯЯ, хотя анкета не заполнена
```
Нажимает → popup `⚠️ Заполни анкету полностью`. Но цвет не предупреждал.

### Как должно быть
```
Каримова Саида
29 лет 📍 Кашкадарьинская
📏 (нет роста/веса)

[🌙 Месячные]  [🧪 Анализы]    ← КРАСНАЯ = анкета не полная
```
Trainee нажимает ✏️ Изменить → WebApp → заполняет → сохраняет → карточка перерисовывается:
```
Каримова Саида
29 лет 📍 Кашкадарьинская
📏 158/50 (ИМТ 20)
🩸 IV(+) 👶 1

[🌙 Месячные]  [🧪 Анализы]    ← СИНЯЯ = анкета заполнена ✅
```

### Files affected

| File | Change |
|---|---|
| `potential/.../render/main_card.py` | `build_main_card_keyboard`: проверить `_REQUIRED_FIELDS` на `contact`, если неполная → `style_b = "danger"` |
| Tests | Неполная анкета → danger; заполненная → normal style |

---

---

## Bug 10: Контакт после возврата в обзвон не показывается как 🆕 NEW

### Бизнес-правило
Контакт попадает в Потенциальные двумя способами:
1. **После звонка** — trainee ставит disposition `хочет в программу` или `думает` → `added_to_pipeline` event
2. **Кнопка "Добавить"** в webapp → `added_to_pipeline` event

**ПРАВИЛО: каждый раз когда контакт попадает в Потенциальные (любым путём), она должна показываться как 🆕 NEW в списке.** Даже если у неё есть старые действия от предыдущего цикла. Когда менеджер откроет карточку — он увидит историю. Но в списке она = 🆕.

### Сейчас (сломано)

Контакт вернулся в обзвон → попал к новому менеджеру → в списке:
```
🔘 Каримова Саида              ← IDLE, не NEW!
   ❌ 💉 14 мая  ❌ ✈️ 8 июня
```
`_new()` предикат проверяет: все треки EMPTY + нет ДИФ + нет Вылет. Но старые events есть → треки не EMPTY → не NEW.

### Как должно быть

Контакт вернулся в обзвон → новый `added_to_pipeline` event → в списке:
```
🆕 Каримова Саида              ← NEW! Свежий цикл.
```

Менеджер открывает карточку → видит историю:
```
Каримова Саида
29 лет 📍 Кашкадарьинская
...

❌ 💉 14 мая                    ← старое от предыдущего менеджера
  «боится уколов»

[🌙 Месячные]  [🧪 Анализы]    ← все 9 кнопок, начинай заново
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

Как только менеджер делает **первое действие** (назначает ДИФ, месячные, и т.д.) → контакт перестаёт быть 🆕 и переходит в соответствующую категорию.

### Фикс

Добавить `is_fresh_cycle: bool` в fold. Логика:
- `added_to_pipeline` event → `is_fresh_cycle = True`
- Любой action event (dif_rescheduled, period_started, action_scheduled, и т.д.) → `is_fresh_cycle = False`

Предикат `_new()` проверяет **только** `is_fresh_cycle`, не треки:
```python
def _new(*, is_fresh_cycle: bool, **_: object) -> bool:
    return is_fresh_cycle
```

### Files affected

| File | Change |
|---|---|
| `potential/services/track_state/` (new or existing fold) | Добавить `is_fresh_cycle` flag: `added_to_pipeline` → True, любой action → False |
| `potential/services/track_state/filter_predicates.py` | `_new()`: проверять `is_fresh_cycle` вместо проверки всех треков на EMPTY |
| `potential/models/` | Добавить `is_fresh_cycle: bool` в модель данных для fold результата |
| Tests | Fresh cycle после `added_to_pipeline` → NEW; после первого action → не NEW; после `contact_returned` + новый `added_to_pipeline` → снова NEW |

---

## Combined tests (all 10 bugs)
- **Bug 1**: compound flow (LLM → calendar → save), cancel at both stages, `cancel_date` in payload, fold reads `cancel_date`
- **Bug 2**: button text `❌ Отказ` / `❌ Rad etish`
- **Bug 3**: danger style at `extension_count >= 1`, popup toast, no flow entry
- **Bug 4**: WAITING_COKE + OTHER_ACTIVE → danger; WAITING_COKE alone → primary
- **Bug 5**: `full_ru` carries through WAITING_COKE and CLOSED_SUCCESS; accordion in all Track A closed lines
- **Bug 6**: DIF entry creates `DIF_RESCHEDULED`; sub-card Уколола creates `DIF_INJECTED`; re-assignment after close
- **Bug 7**: Flight entry creates `FLIGHT_RESCHEDULED`; Перенести compound flow; Не улетела compound flow; re-assignment after not_flown
- **Bug 8**: NOT_JOINED removed from CardMode; card stays NORMAL after "Не попала"; `CONTACT_NOT_JOINED_PROGRAM` folds as `flight_phase = "not_flown"`
- **Bug 9**: Анализы button danger when anketa incomplete; primary after WebApp save
- **Bug 10**: `is_fresh_cycle` flag: `added_to_pipeline` → NEW; first action → not NEW; return + re-add → NEW again
- Content filter: new states `PeriodCancelSG.waiting_cancel_date`, `DifEntrySG.waiting_date`, `FlightEntrySG.waiting_date`, `NotFlownSG.waiting_not_flown_date`

## Spec sync
Спеки должны быть настолько подробными, что даже ребёнок поймёт как работает каждая кнопка. Каждый flow — с полными экранами.
- `docs/potential/main-card.md` — Bug 2: кнопка `❌ Отказ` вместо `❌ Не начались`; Bug 3: лимит 1 продления коки + красная кнопка + popup; Bug 4: кнопка Коки красная при активном Другое; Bug 5: accordion сохраняется при закрытии Track A; Bug 8: NOT_JOINED удалён — карточка NORMAL после "Не попала"; Bug 9: кнопка Анализы красная при неполной анкете
- `docs/potential/dif-flow.md` — Bug 6: ДИФ entry → RESCHEDULED (не INJECTED); полный lifecycle entry → суб-карточка → Уколола/Перенести/Пропустила → закрытие → повторное назначение. Каждый flow с полными экранами.
- `docs/potential/flight-flow.md` — Bug 7: Вылет entry → RESCHEDULED (не FLOWN); полный lifecycle entry → суб-карточка → Улетела (финализация + список)/Перенести/Не улетела → закрытие → повторное назначение. Полные сценарии A (перенос → не улетела) и B (перенос → улетела). Каждый flow с полными экранами.
- `docs/potential/final-flow.md` — Bug 8: "Не попала" больше не блокирует карточку
- `docs/potential/list-filters.md` — Bug 10: 🆕 NEW = `is_fresh_cycle` (любой `added_to_pipeline` → NEW, первый action → не NEW)
