---
name: potential-terminal
description: Use when the manager asks how a candidate leaves the pipeline — Archive (🗑 В архив), Return to calling (↩️ В обзвон), and the flight finale (🟢 Улетела / ❌ Не улетела) — the preconfirm grids, reasons, confirmation cards, and what happens after.
---

# Terminal flows — 🗑 Archive + ↩️ Callback + 🏁 Final

Three flows that end the candidate's time in the pipeline. Each has its own button on the main card.

---

## 1. 🗑 Archive

Moves contact from active pipeline to archive (archive). Permanent — no undo from the bot.

### 1.1. Button on main card

`[🗑 В архив]` — always visible.
- Blue when all tracks closed/empty — archive available.
- Red when any track active → popup: `⚠️ Завершите активные действия` / `⚠️ Avval faol harakatlarni yakunlang`.
- **Doctor rejected (doctor rejected mode (all buttons red except archive)):** button is **blue** (expected action — manager should archive).

### 1.2. Preconfirm — 6-button grid

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

❌ 💊 14 мая 7/21
▶ expandable block: таблетки горькие

🗑 Архив

[📋 Готовая]    [✏️ Своя]
[👴 Возраст]    [✂️ Кесарево]
[◀ Назад]       [👶 Без детей]
```

Last negative event shown as track line (if exists). No `Выбери причину:` text.

**Button colors:**

| Button | Blue (actionable) | Red (popup) |
|---|---|---|
| `📋 Готовая` / `📋 Tayyor` | Negative event exists in history | `⚠️ Нет готовой причины в истории` |
| `✏️ Своя` / `✏️ O'zimning` | Always blue | — |
| `👴 Возраст` / `👴 Yosh` | age < 18 OR age > 38 | `⚠️ Возраст в норме` |
| `✂️ Кесарево` / `✂️ Kesarcha` | cesarean_count ≥ 2 | `⚠️ Меньше 2 кесаревых` |
| `👶 Без детей` / `👶 Bolalar yo'q` | children_count == 0 | `⚠️ Есть дети` |
| `◀ Назад` / `◀ Orqaga` | Always blue | — |

### 1.3. Archive reasons

**`[📋 Готовая]`** — uses the last negative event from history as the reason. Negative events:
- `dif_skipped`, `not_flown`, `contact_rejected`
- `analysis_result(verdict=rejected)`, `analysis_donor_result(verdict=rejected)`
- `ACTION_CANCELLED` with reason_code: `not_treated`, `stopped_coke`, `period_cancelled`, `no_show`, `other_cancelled`

**`[✏️ Своя]`** — LLM text input flow. Trainee types reason → LLM normalizes → confirmation card.

**Auto-criteria (`[👴] [✂️] [👶]`)** — fixed text, no LLM:

| Button | RU text | UZ text |
|---|---|---|
| `👴 Возраст` | `Возраст` | `Yosh` |
| `✂️ Кесарево` | `Кесарево` | `Kesarcha` |
| `👶 Без детей` | `Без детей` | `Bolalar yo'q` |

### 1.4. Confirmation card

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

❌ 💊 14 мая 7/21
▶ expandable block: таблетки горькие

🗑 Архивировать?

[✅ Да]    [❌ Нет]
```

Track line shown only for `[📋 Готовая]`. Auto-criteria and `[✏️ Своя]` show reason in accordion without track line.

- `[✅ Да]` → archive → **list screen** + popup `🗑 Перемещена в архив` / `🗑 Arxivga ko'chirildi`. List shows the same filter/search/page that was active before the card was opened. If the list is empty with those settings — full list, page 1.
- `[❌ Нет]` → back to preconfirm (6-button grid)

### 1.5. What happens after archive

Contact moves to archive. Disappears from the list permanently. History in event history preserved.

A contact can be sent to archive **more than once** — each archiving is a separate record, and previous ones are kept (for reason/date analytics). Nothing is overwritten. The «🗂 Ранее была в архиве (N раз)» note on the call card shows the true number of separate archivings, not just «once». / Kontaktni arxivga **bir necha marta** yuborish mumkin — har bir yuborish alohida yozuv, oldingilari saqlanadi (sabab/sana tahlili uchun). «🗂 Ранее была в архиве (N раз)» belgisi alohida arxivlashlar sonini ko'rsatadi.

### 1.6. Archive event

---

## 2. ↩️ Return to call queue

Contact returns to the call queue for re-contact in 30 days. Stays in `contacts` (not trashed).

### 2.1. Button on main card

`[↩️ В обзвон]` — always visible.
- Blue when all tracks closed/empty.
- Red when any track active → popup: `⚠️ Завершите активные действия`.
- **Doctor rejected (doctor rejected mode (all buttons red except archive)):** button is **red** (blocked) → popup: `⚠️ Нельзя вернуть — врач запретил, только в архив` / `⚠️ Qaytarib bo'lmaydi — shifokor taqiqlagan, faqat arxivga`.

### 2.2. Preconfirm — 3-button grid

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

❌ 💊 14 мая 7/21
▶ expandable block: таблетки горькие

↩️ В обзвон

[📋 Готовая]    [✏️ Своя]
[◀ Назад]
```

Same negative events as archive. Same `[📋 Готовая]` and `[✏️ Своя]` behavior. No auto-criteria buttons (only archive has those).

### 2.3. Confirmation card

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

↩️ Вернуть в обзвон?

▶ expandable block: таблетки горькие

[✅ Да]    [❌ Нет]
```

- `[✅ Да]` → return → **list screen** + popup `↩️ Возвращена в обзвон` / `↩️ Qo'ng'iroqqa qaytarildi`. List shows the same filter/search/page that was active before the card was opened. If the list is empty with those settings — full list, page 1.
- `[❌ Нет]` → back to preconfirm

### 2.4. What happens after return

Contact stays in `contacts`. assigned trainee cleared. `available_from` set to today + 30 days. Contact disappears from trainee's list. After 30 days appears in the call queue for any trainee.

If re-called and trainee presses `🟢` or `💬` again → contact re-enters the pipeline as 🆕 NEW. Old history preserved.

### 2.5. Return event

---

## 3. 🏁 Final — the flight (✈️ Вылет) decides enrollment

There is **no separate "🏁 Финал" screen**. The flight step on the card IS the
enrollment finale. The full flight flow (the `[✈️ Вылет]` button, its sub-card, the
calendar) is described in the DIF/flight spec; this section only covers the two
end-of-pipeline outcomes.

- `🟢 Улетела` → the candidate is enrolled in the program.
- `❌ Не улетела` → she did not fly; the card stays active and a new attempt is possible.

### 3.1. Enrolled — `[🟢 Улетела]`

On the ✈️ Вылет sub-card the trainee presses `[🟢 Улетела]` → calendar → picks the flight
date → popup `✈️ Улетела на программу` / `✈️ Dasturga uchib ketdi`. The screen switches to
the **list** (same filter/search/page that was active before the card was opened; if empty
with those settings — full list, page 1). The candidate disappears from the list — she is
now in the program.

If her card is opened later (for example after being returned to the queue and re-entering
the pipeline), the in-program card shows only three buttons:

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

💉 В программе с 25 октября

[✏️ Изменить]
[◀ К списку]   [🔄 Передать]
```

All track buttons are gone — only `[✏️ Изменить]` (WebApp), `[◀ К списку]`, and
`[🔄 Передать]` remain.

### 3.2. Not enrolled — `[❌ Не улетела]`

On the ✈️ Вылет sub-card the trainee presses `[❌ Не улетела]` → types the reason → it is
auto-corrected → confirm/edit → calendar → picks the date. The card stays in the list with
all buttons; the trainee can start a new cycle. The card shows `❌ ✈️ 25 мая` with an
expandable block holding the reason.

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

❌ ✈️ 12 мая
▶ expandable block: муж запретил в последний момент

[🌙💊]         [🧪🥼🤒]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

### 3.3. Final events

**Enrolled (`🟢 Улетела`):** the candidate's status becomes "in the program" and her card
leaves the list.

**Did not fly (`❌ Не улетела`):** the card stays active — this is NOT a terminal state, the
trainee can continue with a new cycle.

---

## 4. Back navigation summary

| From | `[◀ Назад]` / `[❌ Нет]` goes to |
|---|---|
| Archive preconfirm | Main card |
| Archive confirmation | Archive preconfirm |
| Archive text input `[◀ Отмена]` | Archive preconfirm |
| Callback preconfirm | Main card |
| Callback confirmation | Callback preconfirm |
| Callback text input `[◀ Отмена]` | Callback preconfirm |
| LLM failure (any flow) | Main card + error banner |

---

## 5. Doctor rejected — special rules

When 1st doctor rejected the candidate (`contact_rejected`), the card enters doctor rejected mode (all buttons red except archive). This affects terminal buttons:

| Button | Color | Behavior |
|---|---|---|
| `[🗑 В архив]` | 🔵 blue | Works normally — archive is expected |
| `[↩️ В обзвон]` | 🔴 red | Blocked. Popup: `⚠️ Нельзя вернуть — врач запретил, только в архив` |
| All track buttons | 🔴 red | Blocked |

Check order: doctor_rejected → any track active → default colors.
