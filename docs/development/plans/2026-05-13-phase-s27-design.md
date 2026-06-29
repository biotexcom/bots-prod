# Phase S27 — Filter UX fixes and card bug fixes

## Card actions reference

1. 🌙 Месячные
2. 💊 Коки
3. 🧪 Анализы
4. 🥼 1-й врач
5. 🤒 Лечение
6. 🥼🥼 2-й врач
7. 🔖 Другое
8. 💉 ДИФ
9. ✈️ Вылет

---

## 1. Remove "already selected" popup on filter pick

### Problem
When a trainee taps a filter that is already active (e.g., TRACK_A), the handler returns a popup "Этот фильтр уже выбран" and does nothing. But TRACK_A/B/D have sub-filters (coke/period, doctor/treatment/analyses, flight/dif). The trainee cannot reach sub-filters to switch between them (e.g., coke → period) without first switching away and back.

### Solution
Remove the `if active == chosen: popup + return` guard in `handle_pot_filter_pick`. Tapping an already-active filter always enters the filter menu — sub-filter row appears for TRACK_A/B/D, no-op refresh for NEW/IDLE/TRACK_C.

### Files affected

| File | Change |
|---|---|
| `potential/.../handlers/filter_menu.py` | Remove lines 108-111 (`if active == chosen` block). The handler falls through to render the filter keyboard with sub-filters. |
| `potential/.../templates/filter_menu.py` | Remove `popup_already_active()` if no longer used anywhere. |

---

## 2. "Изменить" button must always be blue (primary)

### Problem
The ✏️ Изменить (WebApp edit) button is created as a plain `InlineKeyboardButton` without `styled_button`, so it renders gray/default. All other card buttons use `styled_button` with color styles. "Изменить" should be blue (`primary`) to match the rest of the card.

### Solution
Wrap `_edit_button` result with `styled_button(..., style="primary")`.

### Files affected

| File | Change |
|---|---|
| `potential/.../render/main_card.py` | In `_edit_button()`: use `styled_button(text=..., style="primary")` with `web_app=WebAppInfo(...)`. |

---

## 3. Track A (Месячные/Коки) — bug fixes

### Fundamental rule: manager assigns EVERYTHING manually

No actions chain automatically. After completing any action — return to the main card. The manager decides what to do next.

```
Button → calendar → pick date → return to main card
Button → sub-card → pick option → return to main card
```

No automatic chains. Never.

### Track A cycle

Track A is a repeating cycle: месячные → коки → месячные → коки...

One button on the card, label changes by state:
- Waiting for period → `🌙 Месячные`
- Period started, coke not yet started → `💊 Коки`
- Coke active → `💊 Коки`
- Coke finished → `🌙 Месячные` (new cycle)

### Flow: Месячные

**Step 1 — first tap `🌙 Месячные` (track empty/closed):**
```
«Выбери дату»
[календарь]
[◀ Отмена]
```
→ pick date → main card:
```
🟡 🌙 сегодня

[🌙 Месячные]
```

**Step 2 — second tap `🌙 Месячные` (waiting for period):**
```
🌙 сегодня

[🟢 Начались]     [📅 Перенести]
[◀ Назад]          [❌ Не начались]
```

- **🟢 Начались** → main card:
```
🟢 🌙 13 мая

[💊 Коки]
```
Period line stays as closed. Button changes to `💊 Коки`.

- **📅 Перенести** → calendar with new date → main card with updated date.

- **❌ Не начались** → text input (LLM) → main card:
```
❌ 🌙 13 мая
┊ причина ┊

[🌙 Месячные]
```

- **◀ Назад** → main card, no changes.

### Flow: Коки

**Step 1 — first tap `💊 Коки` (coke not yet started):**
```
«Выбери дату»
[календарь]
[◀ Отмена]
```
→ pick date → main card:
```
🟢 🌙 13 мая
🟡 💊 3 июня 1/21

[💊 Коки]
```

**Step 2 — second tap `💊 Коки` (coke active):**
```
💊 3 июня 5/21

[🟢 Готово]        [📅 Продлить]
[◀ Назад]          [❌ Перестала]
```

- **🟢 Готово** → calendar with end date → main card:
```
🟢 🌙 13 мая
🟢 💊 30 мая 37/42

[🌙 Месячные]
```
Counter = actual days taken. Button → `🌙 Месячные`.

- **📅 Продлить** → text input reason (LLM) → main card:
```
🟢 🌙 13 мая
🟡 💊 3 июня 1/21
┊ врач назначил ещё одну пачку ┊

[💊 Коки]
```
Counter resets 1/21, end date +21 days. No calendar — date is automatic.

- **❌ Перестала** → text input reason (LLM) → calendar with stop date → main card:
```
🟢 🌙 13 мая
❌ 💊 20 мая
┊ причина ┊

[🌙 Месячные]
```

- **◀ Назад** → main card, no changes.

### LLM text input screen (universal for all text flows)

```
🧑‍⚕️ Гулбахор — после лечения
24 лет 📍 Сурхандарьинская

🌸 Сурмама

«Введите текст…»

[◀ Отмена]
```

Manager types text → LLM processes → toast "⏳ Подождите, обрабатываю..." → save → main card.

### Current bugs

1. After "Начались" bot auto-opens coke calendar — remove auto-chain, return to main card
2. Completed period line `🟢 🌙 {date}` disappears from card — must stay visible
3. Button does not change from `🌙 Месячные` to `💊 Коки` after "Начались"
4. Coke sub-card button shows "📅 Перенести" — must be "📅 Продлить"
5. "Продлить" is currently compound flow (text + calendar) — remove calendar, date is automatic +21 days

---

## Spec sync (MANDATORY final task)

Update business specs in `docs/potential/` so that a person unfamiliar with the codebase can read the specs and fully understand every flow. Specs must describe:
- The complete Track A cycle (месячные → коки → месячные) with every screen, button, and outcome
- The fundamental rule: manager assigns everything manually, no auto-chains
- Button label changes by state
- Every sub-card action with exact result on the main card
- All emojis, circle colors (`🟡` = on time, `🟠` = overdue, `🟢` = closed success, `❌` = closed negative)
