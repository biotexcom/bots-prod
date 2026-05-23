# Track C — 🔖 Other (Другое)

> **Audience.** The reader is a manager (trainee) who works in a Telegram bot. She presses buttons, sees cards, popups and lists. She does NOT know about code, databases, Redis or FSM. When the AI bot answers questions based on this document:
> - Explain through what trainee SEES: buttons, screens, icons, texts.
> - Technical details in this file are for answer accuracy — trainee should never see them.
> - **Answer language = question language.** The manager may write in Russian, Uzbek, Kazakh, Ukrainian or any other language. The AI bot responds in the same language as the question.

Track C is a free-form waiting reason: credit, breastfeeding, husband opposition, moving, etc. It is **exclusive** — while "Другое" is active, trainee cannot start other track actions.

---

## 1. Button on main card

`[🔖 Другое]` — always visible. Color depends on state:

| Condition | Color | What happens on click |
|---|---|---|
| No active actions | 🔵 blue | Entry flow (LLM + calendar) |
| OTHER_ACTIVE | 🟢 green | Sub-card with action buttons |
| Any other track active (period, coke, analyses, treatment, DIF, flight) | 🔴 red | Popup: `⚠️ Сначала закрой активные действия` / `⚠️ Avval faol harakatlarni yoping` |
| Only WAITING_COKE active (no others) | 🔵 blue | Entry flow — WAITING_COKE does not block |

**Reverse exclusivity:** when OTHER_ACTIVE, all other track buttons (`[🌙💊]`, `[🧪🥼🤒]`, `[💉 ДИФ]`, `[✈️ Вылет]`) turn 🔴 red → popup: `⚠️ Сначала закрой «Другое»` / `⚠️ Avval «Boshqa» ni yoping`.

---

## 2. Entry flow (compound: LLM text + calendar)

When Track C is EMPTY or CLOSED — pressing `[🔖 Другое]` starts the entry flow.

**Stage 1 — text input:**
```
👩 Айгуль
28 лет  📍 Ташкентская

🎯 Сурмама

«Введите текст…»
[◀ Отмена]
```
Trainee types the reason → LLM normalizes → confirmation → save.

**Stage 2 — calendar (pick end date):**
```
👩 Айгуль
28 лет  📍 Ташкентская

🎯 Сурмама

«Выбери дату»
📅 ...
[◀ Отмена]
```
Picks when the reason ends → event `action_scheduled(kind=other)` → main card. Card enters OTHER_ACTIVE mode.

Cancel on either stage → back to main card. No event written.

After closing (CLOSED_SUCCESS or CLOSED_NEGATIVE), pressing `[🔖 Другое]` starts a new entry flow. Old state is replaced.

---

## 3. Sub-card 🔖 (OTHER_ACTIVE)

```
👩 Айгуль
28 лет  📍 Ташкентская

🎯 Сурмама

🔖 18 мая через 4 дн.
<blockquote expandable>пьёт витамины</blockquote>

[🟢 Готово]     [📅 Перенести]
[◀ Назад]       [❌ Отменить]
```

All buttons blue. No status circles on sub-card. Accordion always present (task description from LLM).

**Overdue:**
```
🔖 10 мая ⚠️ 4 дн. назад
<blockquote expandable>пьёт витамины</blockquote>
```

---

## 4. Actions

**`[🟢 Готово]` / `[🟢 Tayyor]`** — calendar only.
Pick completion date → event `action_completed(reason_code=done)` → main card.
Main card after: `🟢 🔖 16 мая` + accordion. Button becomes blue (CLOSED, can start new cycle).

**`[📅 Перенести]` / `[📅 Ko'chirish]`** — compound 2-stage.
LLM text (new reason) → calendar (new end date) → event `action_extended` → main card.
New text replaces old accordion.

**`[❌ Отменить]` / `[❌ Bekor qilish]`** — compound 2-stage.
LLM text (cancel reason) → calendar (cancel date) → event `action_cancelled(reason_code=other_cancelled)` → main card.
Main card after: `❌ 🔖 12 мая` + accordion with cancel reason.

**`[◀ Назад]` / `[◀ Orqaga]`** — back to main card.

---

## 5. Track lines on main card

| State | Format |
|---|---|
| Future | `🟡 🔖 18 мая через 4 дн.` + accordion |
| Today | `🟡 🔖 сегодня` + accordion |
| Overdue | `🟠 🔖 10 мая ⚠️ 4 дн. назад` + accordion |
| Done | `🟢 🔖 16 мая` + accordion |
| Cancelled | `❌ 🔖 12 мая` + accordion |

Track C always has accordion (task description). On the main card, Track C line renders FIRST (before A, B, D) — see `main-card.md`.

---

## 6. Events

| Action | Event | Key payload |
|---|---|---|
| Create | `action_scheduled` | `kind=other, end_date, short_ru/uz, full_ru/uz` |
| Reschedule | `action_extended` | `new_end_date, short_ru/uz, full_ru/uz` |
| Done | `action_completed` | `reason_code=done, completion_date` |
| Cancel | `action_cancelled` | `reason_code=other_cancelled, cancel_date, short_ru/uz, full_ru/uz` |

---

## 7. Navigation

| From | Goes to |
|---|---|
| Sub-card `[◀ Назад]` | Main card |
| Any flow `[◀ Отмена]` | Sub-card (if OTHER_ACTIVE) or main card (if entry flow) |
| LLM failure | Sub-card + error banner |

---

## 8. LLM error handling

Same as other tracks:
- 🔴 Transient → `Попробуйте через минуту`
- 🚫 System → `Попробуйте позже`
- ⚠️ Content → `Перефразируйте текст`

No event written. Trainee can re-enter.
