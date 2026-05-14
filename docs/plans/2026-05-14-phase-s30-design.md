# Phase S30 — Period cancel: add calendar stage + rename button

## Problem
`period_cancel_flow.py` is a **one-step** flow: trainee text → LLM → immediate save. No calendar for date selection. The cancel date is taken from `ev.created_at.date()` (always "today"), so trainee cannot specify when the cancellation actually happened.
Compare with `coke_stop_flow.py` and `other_cancel_flow.py` which are both compound 2-stage flows (text → LLM → calendar → save).
Additionally, the button label `❌ Не начались` ("didn't start") is misleading — this is a **refusal** flow (trainee writes a reason), not a "period didn't arrive" action. Rename to `❌ Отказ` ("refusal").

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
🫄 Саида — лечение идёт
29 лет 📍 Кашкадарьинская
📏 158/50 (ИМТ 20)
🩸 IV(+) 👩‍👧 1 😞 3

📞 +998901110008⭐️🔮⚠

🪬 Сурмама

⏳ 🌙 14 мая

[🌙 Месячные] [🖊 Анализы]     ← trainee taps 🌙 Месячные
[💭 Другое]   [🪡 ДИФ]
[✈️ Вылет]    [✏️ Изменить]
[↩️ В обзвон] [🗑 В архив]
[◀ К списку]
```

**Screen 2 — Sub-period card** "Ждём месячные":
```
🫄 Саида — лечение идёт
29 лет 📍 Кашкадарьинская

🌙 14 мая

[🟢 Начались]  [📅 Перенести]
[◀ Назад]      [❌ Отказ]       ← trainee taps ❌ Отказ
```

**Screen 3 — Flow screen** (text input, stage 1):
```
🫄 Саида — лечение идёт
29 лет 📍 Кашкадарьинская

⏳ 🌙 14 мая

«Введите текст…»

[◀ Отмена]
```
Trainee types: "муж против" → LLM normalizes → result saved to FSM, NOT to DB.

**Screen 4 — Calendar** (stage 2, currently MISSING):
```
🫄 Саида — лечение идёт
29 лет 📍 Кашкадарьинская

⏳ 🌙 14 мая
  «муж запретил программу»

«Выбери дату»

[       calendar widget       ]
[◀ Отмена]
```
Trainee picks date → `cancel_waiting_period(cancel_date=chosen)` → renders main card.

**Screen 5 — Main card** (after save):
```
🫄 Саида — лечение идёт
...

❌ 🌙 12 мая              ← chosen date, NOT "today"
  «муж запретил программу»

[🌙 Месячные] [🖊 Анализы]
[💭 Другое]   [🪡 ДИФ]
[✈️ Вылет]    [✏️ Изменить]
[↩️ В обзвон] [🗑 В архив]
[◀ К списку]
```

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

## Spec sync
- `docs/potential/main-card.md` — update sub-period button label from `❌ Не начались` to `❌ Отказ`
