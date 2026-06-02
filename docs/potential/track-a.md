---
name: potential-track-a
description: Use when the manager asks about the 🌙 period wait and the 💊 coke course — how each is started, the day counter, the on-time and overdue marks, finishing or cancelling, and why these two run on their own without chaining.
---

# Track A — 🌙 Period + 💊 Coke

Track A manages two independent sub-tracks: menstrual cycle waiting (🌙) and hormone course (💊 coke, 21 days). Trainee assigns everything manually — nothing chains automatically.

---

## 1. Submenu 🌙💊

Main card button `[🌙💊]` opens a submenu with two independent buttons:

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

🟡 🌙 25 мая через 5 дн.
🟡 💊 3 июня 5/21

[🌙 Месячные]   [💊 Коки]
[◀ Назад]
```
Text buttons (RU / UZ): `🌙 Месячные` / `🌙 Hayz` · `💊 Коки` / `💊 Koklar` · `◀ Назад` / `◀ Orqaga`.

Full header + ALL track lines (from all tracks, not just A). Only action buttons + `[◀ Назад]` — no `[✏️ Изменить]`, `[↩️ В обзвон]`, `[🗑 В архив]`.

**Submenu button colors:**
- `🌙 Месячные` / `🌙 Hayz`: green if period WAITING, blue otherwise
- `💊 Коки` / `💊 Koklar`: green if coke ACTIVE, blue otherwise
- **No red buttons inside submenu**

**Complete freedom:** trainee can press any button in any order. Coke without period, period without coke — both valid.

---

## 2. 🌙 Period — menstrual cycle waiting

### 2.1. Dispatch

| Period state | What happens |
|---|---|
| EMPTY | Calendar → pick expected date |
| WAITING | Sub-card with action buttons |
| STARTED | Calendar → new cycle |
| CANCELLED | Calendar → new cycle |

### 2.2. Entry calendar (first assignment / new cycle)

**First time (no prior period):**
```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

«Выбери дату»
📅 ...
[◀ Отмена]
```

**Re-entry after period started or cancelled (closed line visible):**
```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

🟢 🌙 13 мая

«Выбери дату»
📅 ...
[◀ Отмена]
```

Picks expected period date → main card.

### 2.3. Period sub-card (WAITING)

**Without accordion (first assignment):**
```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

🌙 25 мая через 5 дн.

[🟢 Начались]   [📅 Перенести]
[◀ Назад]       [❌ Отказ]
```

**With accordion (after reschedule):**
```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

🌙 1 июн. через 12 дн.
▶ expandable block: задержка, перенесли

[🟢 Начались]   [📅 Перенести]
[◀ Назад]       [❌ Отказ]
```
Text buttons (RU / UZ): `🟢 Начались` / `🟢 Boshlandi` · `📅 Перенести` / `📅 Ko'chirish` · `◀ Назад` / `◀ Orqaga` · `❌ Отказ` / `❌ Rad etish`.

**Overdue:**
```
🌙 18 мая ⚠️ 5 дн. назад
```

All buttons blue. Sub-cards do NOT show status circles (🟡/🟠).

### 2.4. Period actions

**`[🟢 Начались]` / `[🟢 Boshlandi]`** — calendar only.
Pick actual start date → main card.

**`[📅 Перенести]` / `[📅 Ko'chirish]`** — compound 2-stage flow.
LLM text → calendar (new expected date) → main card.
Cancel → back to period sub-card.

**`[❌ Отказ]` / `[❌ Rad etish]`** — compound 2-stage flow.
LLM text (reason) → calendar (cancel date) → main card.
Cancel → back to period sub-card.

**`[◀ Назад]` / `[◀ Orqaga]`** — back to submenu 🌙💊 (NOT main card).

### 2.5. After each action

**After `[🟢 Начались]`:** main card, period line `🟢 🌙 20 мая`. Button `[🌙 Месячные]` becomes blue (STARTED ≠ WAITING). Pressing opens calendar for new cycle.

**After `[📅 Перенести]`:** main card, period line updates with new date + accordion.

**After `[❌ Отказ]`:** main card, period line `❌ 🌙 20 мая` + accordion. Pressing `[🌙 Месячные]` opens calendar for new cycle.

---

## 3. 💊 Coke — hormone course (21 days)

### 3.1. Dispatch

| Coke state | What happens |
|---|---|
| EMPTY | Calendar → pick start date |
| ACTIVE | Sub-card with action buttons |
| FINISHED | Calendar → new cycle |
| STOPPED | Calendar → new cycle |

### 3.2. Entry calendar (first assignment / new cycle)

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

«Выбери дату»
📅 ...
[◀ Отмена]
```

Picks coke start date → main card.

### 3.3. Coke sub-card (ACTIVE)

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

💊 8 июн. 5/21

[🟢 Готово]     [📅 Продлить]
[◀ Назад]       [❌ Перестала]
```
Text buttons (RU / UZ): `🟢 Готово` / `🟢 Tayyor` · `📅 Продлить` / `📅 Uzaytirish` · `◀ Назад` / `◀ Orqaga` · `❌ Перестала` / `❌ To'xtatdi`.

Counter format: `{day}/{total}` where total = 21 × (1 + extensions).

**With extension text:**
```
💊 8 июн. 5/42
▶ expandable block: продлили из-за пропуска
```

**Overdue (day > total):**
```
💊 3 мая 21/21 ⚠️ 4 дн. назад
```

All buttons blue. Sub-cards do NOT show status circles.

### 3.4. Coke actions

**`[🟢 Готово]` / `[🟢 Tayyor]`** — calendar only.
Pick end date → main card.

**`[📅 Продлить]` / `[📅 Uzaytirish]`** — LLM text input (no calendar).
LLM text (reason) → main card. Counter denominator increases: 21 → 42 → 63.
Max 1 extension. After 1 extension, button `[📅 Продлить]` is styled `danger` (red) → popup: `⚠️ Продлить можно только 1 раз` / `⚠️ Faqat 1 marta uzaytirish mumkin`.

**Why coke can be extended only once:** the course is normally 21 days; a doctor may add one more pack (42 days) for a medical reason, but a third pack is not a normal case. Capping at one extension keeps the counter meaningful and signals that anything longer should be a doctor decision, not a routine reschedule.

**`[❌ Перестала]` / `[❌ To'xtatdi]`** — compound 2-stage flow.
LLM text (reason) → calendar (stop date) → main card.
Cancel → back to coke sub-card.

**`[◀ Назад]` / `[◀ Orqaga]`** — back to submenu 🌙💊 (NOT main card).

### 3.5. After each action

**After `[🟢 Готово]`:** main card, coke line `🟢 💊 2 июня 19/21`. Button `[💊 Коки]` becomes blue. Pressing opens calendar for new cycle.

**After `[📅 Продлить]`:** main card, coke counter increases (5/21 → 5/42), accordion with extension reason.

**After `[❌ Перестала]`:** main card, coke line `❌ 💊 20 мая 7/21` + accordion (or `7/42` if extended). Pressing `[💊 Коки]` opens calendar for new cycle.

---

## 4. Track lines on main card

| State | Format |
|---|---|
| Period future | `🟡 🌙 25 мая через 5 дн.` |
| Period today | `🟡 🌙 сегодня` |
| Period overdue | `🟠 🌙 5 мая ⚠️ 2 дн. назад` |
| Period done | `🟢 🌙 13 мая` |
| Period cancelled | `❌ 🌙 13 мая` + accordion |
| Coke active | `🟡 💊 8 июн. 5/21` |
| Coke overdue | `🟠 💊 3 мая 21/21 ⚠️ 4 дн. назад` |
| Coke finished | `🟢 💊 2 июня 19/21` |
| Coke stopped | `❌ 💊 20 мая 7/21` + accordion (or `7/42` if extended) |

Both lines render independently. Period action never erases coke line and vice versa. When both have closed states, both lines are visible.

---

## 5. Independence

Period and coke are fully independent:
- Period WAITING + Coke ACTIVE → both visible, both actionable
- Period STARTED + Coke EMPTY → period done, coke not started yet
- Period CANCELLED + Coke FINISHED → both closed, both lines shown
- Any combination of 4 × 4 states is valid

---

---

## 7. Navigation summary

| From | `[◀ Назад]` goes to |
|---|---|
| Period sub-card | Submenu 🌙💊 |
| Coke sub-card | Submenu 🌙💊 |
| Submenu 🌙💊 | Main card |
| Any flow `[◀ Отмена]` | Source sub-card |
| LLM failure | Source sub-card + error banner |
