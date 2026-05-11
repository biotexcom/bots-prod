# Phase S21 — Sub-Card UX Polish

> **Status:** scoped — 6 items, split into 3 sub-phases (300K budget each).

## Sub-phase mapping

| Sub-phase | Sections | Scope |
|---|---|---|
| **S21a** — Sub-card render polish | §2, §3, §4 | Blue buttons, 2×2 layout, S20 track-line on all `render/sub_*.py` |
| **S21b** — Flow screen headers + LLM popup | §1, §5 | Unified header + context blockquote on all flow screens, typing indicator |
| **S21c** — Custom calendar renderer | §6 | Replace `aiogram-calendar` with `libs/telegram/calendar.py`, colored buttons |

No dependencies between sub-phases — execute in any order.

## Scope

UX improvements to sub-cards and flow screens (text input, date picker, confirmation). Applies to ALL flows: другое, анализы, лечение, врач, ДИФ, архив, обзвон, коки стоп, период отмена, рейс перенос, не попала.

---

## 1. Unified header + context blockquote on ALL flow screens

**Problem:** Text input and date picker flow screens show flow-specific text inline — inconsistent, cluttered. Trainee doesn't see contact info.

**Fix:** ALL flow screens show: 3-line header → context blockquote (expandable) → unified prompt.

**APPLIES TO ALL FLOWS. NO EXCEPTIONS.**

**Text input:**
```
👩 <b>Озода Шарипова</b>
31 год  📍 Кашкадарьинская
🎯 Сурмама

<blockquote expandable><b>Перестала пить: «не выходит на связь»</b></blockquote>

<b>«Введите текст…»</b>
```

**Date picker:**
```
👩 <b>Озода Шарипова</b>
31 год  📍 Кашкадарьинская
🎯 Сурмама

<blockquote expandable><b>Перестала пить: «не выходит на связь»</b></blockquote>

<b>«Выбери дату»</b>
```

**Rules:**
- Header = `build_subcard_header()` — 3-line slim format
- Context = flow-specific text in `<blockquote expandable><b>...</b></blockquote>`, bold, NO emoji icons — plain text only
- Prompt = unified `<b>«Введите текст…»</b>` or `<b>«Выбери дату»</b>`
- Old inline flow text (e.g. `❌ Перестала пить...`, `Когда прекратила?`) replaced by this structure

## 2. All sub-card and flow buttons are blue

**Problem:** Inconsistent button colors across sub-cards and flows.

**Fix:** ALL buttons on sub-cards and flow screens are blue (`primary`). No exceptions.

| Button | Where | Color |
|---|---|---|
| `✅ Готово` | sub-card | 🔵 |
| `📅 Перенести` | sub-card | 🔵 |
| `❌ Отменить` | sub-card | 🔵 |
| `◀ Назад` | sub-card | 🔵 |
| `◀ Отмена` | flow (text/date) | 🔵 |

## 3. All sub-cards — unified 2×2 button layout

**Problem:** Current sub-cards use 3 rows (2+1+1). Need unified 2×2 grid across all sub-cards.

### Track A — WAITING_PERIOD
```
[✅ Начались]    [📅 Перенести]
[◀ Назад]        [❌ Не начались]
```
`✅ Начались` → transition to coke. `❌ Не начались` → LLM flow (reason).

### Track A — COKE_ACTIVE
```
[✅ Готово]       [📅 Перенести]
[◀ Назад]        [❌ Перестала]
```
`✅ Готово` → course finished. `❌ Перестала` → unified LLM flow (reason). `📅 Перенести` → extend course.

Coke track-line states on sub-card:
- Active: `💊 24 мая 5/21`
- Last day: `💊 24 мая 21/21`
- Overdue: `💊 24 мая 21/21 ⚠️ 4 дн. назад`

Buttons same in all states — trainee decides.

### Track B — ANALYSIS_ACTIVE (appointment)
```
[✅ Пришла]      [📅 Перенести]
[◀ Назад]        [❌ Не пришла]
```

### Track B — DOCTOR_1ST_WAITING
```
[✅ Всё ок]       [🤒 Лечение]
[◀ Назад]         [🔴 Не подходит]
```

### Track B — TREATMENT_ACTIVE
```
[✅ Готово]       [📅 Перенести]
[◀ Назад]        [❌ Не лечилась]
```

### Track B — DONOR_2ND_WAITING
```
[✅ Подходит]     [❌ Не подходит]
[◀ Назад]
```
2nd doctor: 2×1+1 (no reschedule/treatment options).

### Track C — OTHER_ACTIVE
```
[✅ Готово]      [📅 Перенести]
[◀ Назад]       [❌ Отменить]
```

### Track D — DIF_SCHEDULED
```
[✅ Уколола]      [📅 Перенести]
[◀ Назад]        [❌ Отменить]
```

### Track D — FLIGHT_SCHEDULED
```
[✅ Улетела]      [📅 Перенести]
[◀ Назад]        [❌ Не улетела]
```

All buttons blue. All `❌` buttons → unified LLM flow (header + context blockquote + `«Введите текст…»`).

### Archive / Return-to-queue — preconfirm + confirmation screens

Preconfirm and confirmation screens follow the same unified header pattern (§1). All buttons blue except condition-based red on archive preconfirm (existing behavior — `📋 Готовая`, `👴 Возраст`, `✂️ Кесарево`, `👶 Без детей` red when condition not met).

**«✏️ Своя» причина — LLM flow:**
```
👩 <b>Озода Шарипова</b>
31 год  📍 Кашкадарьинская
🎯 Сурмама

<blockquote expandable><b>Возврат в обзвон</b></blockquote>

<b>«Введите текст…»</b>

[◀ Отмена]
```

**Подтверждение (после LLM или готовой причины):**
```
👩 <b>Озода Шарипова</b>
31 год  📍 Кашкадарьинская
🎯 Сурмама

<blockquote expandable><b>не выходит на связь уже месяц</b></blockquote>

↩️ Вернуть в обзвон?

[✅ Да]   [❌ Нет]
```

`[✅ Да]` → действие, контакт уходит → список. `[❌ Нет]` → назад к preconfirm. Оба синие.

## 4. Sub-card track-line = S20 format

**Problem:** Sub-card track lines still use old format with text labels and `до DD.MM.YYYY`.

**Fix:** Same format as main card (S20 §2) — icon + date + relative days, no text labels:
```
🔖 15 мая через 8 дн.
<blockquote expandable>уехала на свадьбу в деревню</blockquote>
```

**APPLIES TO ALL sub-cards** — Track A (period/coke), Track B (analyses/doctor/treatment), Track C (other), Track D (DIF/flight).

## 5. LLM processing popup

**Problem:** After trainee sends text, LLM takes 1-3 seconds — no feedback that something is happening.

**Fix:** Show toast popup immediately after receiving trainee's text, before LLM call:
- RU: `⏳ Обрабатываю...`
- UZ: `⏳ Qayta ishlanmoqda...`

Popup auto-disappears (Telegram toast behavior). Applies to ALL flows with LLM normalization (9+ flows). Simplest: `await bot.send_chat_action(chat_id, "typing")` before LLM call — shows "typing..." bubble, disappears when bot sends result.

## 6. Custom calendar renderer with colored buttons

**Problem:** `aiogram-calendar` doesn't support `style` parameter on buttons. All buttons are default gray.

**Fix:** Replace `aiogram-calendar` entirely with custom `libs/telegram/calendar.py`. Own `CalendarCallback` + `CalendarAct` (same callback_data wire format as `SimpleCalendarCallback`). Remove `aiogram-calendar` from `pyproject.toml`. Colored buttons, Unicode arrow icons.

**Arrow icons:**
- Year navigation: `◀◀` `▶▶`
- Month navigation: `◀` `▶`

**Color rules:**

| Element | Color | When |
|---|---|---|
| Today's date `[7]` | 🟢 green | Only on current month view |
| Today's weekday `[Вс]` | 🟢 green | Only on current month view |
| Year `[2026]` | 🟢 green | Always (any month) |
| Month `[мая]` | 🟢 green | Always (any month) |
| Day numbers (1-31) | 🔵 blue | Always |
| Arrows `◀◀` `▶▶` `◀` `▶` | 🔵 blue | Always |
| `◀ Отмена` | 🔵 blue | Always |
| Other weekday headers (Пн Вт...) | no color | Inactive/callback_data=ignore |
| Empty cells | no color | Inactive/callback_data=ignore |

**Browsing behavior:** Leaf to June → `[2026]` green, `[июня]` green, all dates blue (no green date, no green weekday). Back to May → `[7]` green, `[Вс]` green again.

**Bilingual:** Weekday/month names via `_lang_var` — RU: `Пн Вт Ср...`, UZ: `Du Se Cho...`. No system locale dependency.

---

## Files affected (preliminary)

```
libs/telegram/calendar.py                  — NEW: custom calendar renderer with styled buttons
libs/templates/flows.py                    — update prompts: header + context blockquote + unified prompt
libs/flows/text_input_llm.py              — render header + context before prompt, chat_action typing
libs/flows/date_picker.py                 — render header + context before prompt, use new calendar
potential/features/potential_pipeline/
  render/sub_other.py                      — new 2×2 button layout, S20 track-line format
  render/sub_period.py                     — S20 track-line format, blue buttons
  render/sub_coke.py                       — S20 track-line format, blue buttons
  render/sub_analyses.py                   — S20 track-line format, blue buttons
  render/sub_treatment.py                  — S20 track-line format, blue buttons
  render/sub_donor_verdict.py              — S20 track-line format, blue buttons
  render/sub_dif.py                        — S20 track-line format, blue buttons
  render/sub_flight.py                     — S20 track-line format, blue buttons
```

---

## Pre-mortem

| ID | Risk | Mitigation |
|---|---|---|
| PM-S21-1 | Header + blockquote + prompt + calendar on small phones | 3-line header + 1 blockquote + 1 prompt + calendar ≈ 15 lines — within Telegram limits |
| PM-S21-2 | Changing ALL sub-card formats simultaneously is risky | Same S20 format — sub-cards follow same pattern |
| PM-S21-3 | All-blue buttons lose visual urgency of cancel/delete | Simplicity wins — trainee reads button text, not color |
| PM-S21-4 | Custom calendar diverges from aiogram-calendar behavior | Same callback protocol, same layout — just colors added. Tests verify parity |
| PM-S21-5 | Context blockquote empty for flows without prior context (e.g. first "Другое" entry) | Blockquote hidden when no context — only header + prompt shown |
| PM-S21-6 | Removing inline flow text (e.g. "Когда прекратила?") loses specificity | Context in blockquote preserves info; unified prompt is clear enough |
