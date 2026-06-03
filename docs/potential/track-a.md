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
- 🌙 Period button: green if period WAITING, blue otherwise
- 💊 Coke button: green if coke ACTIVE, blue otherwise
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

**🟢 Started** — calendar only. Pick the actual start date → main card.

**📅 Reschedule** — compound 2-stage flow: free text → calendar (new expected date) → main card. Cancel → back to the period sub-card.

**❌ Decline** — compound 2-stage flow: free text (reason) → calendar (cancel date) → main card. Cancel → back to the period sub-card.

**◀ Back** — to the 🌙💊 submenu (NOT the main card).

### 2.5. After each action

**After Started:** main card, the period line becomes a closed 🟢 🌙 line (see §4). The 🌙 Period button turns blue (STARTED ≠ WAITING); pressing it opens the calendar for a new cycle.

**After Reschedule:** main card, the period line updates with the new date + accordion.

**After Decline:** main card, the period line becomes a closed ❌ 🌙 line + accordion. Pressing the 🌙 Period button opens the calendar for a new cycle.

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

**🟢 Done** — calendar only. Pick the end date → main card.

**📅 Extend** — free text input, no calendar: free text (reason) → main card. The counter denominator goes 21 → 42 — one extension only, never 63. After one extension the 📅 Extend button is styled red → popup telling the trainee it can be extended only once (exact text in the §8 strings table).

**Why coke can be extended only once:** the course is normally 21 days; a doctor may add one more pack (42 days) for a medical reason, but a third pack is not a normal case. Capping at one extension keeps the counter meaningful and signals that anything longer should be a doctor decision, not a routine reschedule.

**❌ Stopped** — compound 2-stage flow: free text (reason) → calendar (stop date) → main card. Cancel → back to the coke sub-card.

**◀ Back** — to the 🌙💊 submenu (NOT the main card).

### 3.5. After each action

**After Done:** main card, the coke line becomes a closed 🟢 💊 line with the final day count (see §4). The 💊 Coke button turns blue; pressing it opens the calendar for a new cycle.

**After Extend:** main card, the coke counter denominator grows (e.g. 5/21 → 5/42), with the extension reason in the accordion.

**After Stopped:** main card, the coke line becomes a closed ❌ 💊 line with the day count + accordion. Pressing the 💊 Coke button opens the calendar for a new cycle.

---

## 4. Track lines on main card

| State | RU | UZ |
|---|---|---|
| Period future | `🟡 🌙 25 мая через 5 дн.` | `🟡 🌙 25 may 5 k. keyin` |
| Period today | `🟡 🌙 сегодня` | `🟡 🌙 bugun` |
| Period overdue | `🟠 🌙 5 мая ⚠️ 2 дн. назад` | `🟠 🌙 5 may ⚠️ 2 k. oldin` |
| Period done | `🟢 🌙 13 мая` | `🟢 🌙 13 may` |
| Period cancelled | `❌ 🌙 13 мая` + accordion | `❌ 🌙 13 may` + accordion |
| Coke active | `🟡 💊 8 июн. 5/21` | `🟡 💊 8 iyn. 5/21` |
| Coke overdue | `🟠 💊 3 мая 21/21 ⚠️ 4 дн. назад` | `🟠 💊 3 may 21/21 ⚠️ 4 k. oldin` |
| Coke finished | `🟢 💊 2 июн. 19/21` | `🟢 💊 2 iyn. 19/21` |
| Coke stopped | `❌ 💊 20 мая 7/21` + accordion (or `7/42` if extended) | `❌ 💊 20 may 7/21` + accordion (or `7/42` if extended) |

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

| From | ◀ Back goes to |
|---|---|
| Period sub-card | 🌙💊 submenu |
| Coke sub-card | 🌙💊 submenu |
| 🌙💊 submenu | Main card |
| Any flow, ◀ Cancel | Source sub-card |
| LLM failure | Source sub-card + error banner |

---

## 8. Все строки (RU / UZ)

Complete verbatim reference of every on-screen string this skill can show. Emoji-only buttons (`🌙💊`) carry no language and need no pair. Placeholders (`{date}`, `{preview}`, `{original}`, `{normalized}`, `{count_word}`) are filled at render time.

### Buttons

| RU | UZ |
|---|---|
| `🌙 Месячные` | `🌙 Hayz` |
| `💊 Коки` | `💊 Koklar` |
| `🌙💊` | `🌙💊` |
| `🟢 Начались` | `🟢 Boshlandi` |
| `📅 Перенести` | `📅 Ko'chirish` |
| `❌ Отказ` | `❌ Rad etish` |
| `🟢 Готово` | `🟢 Tayyor` |
| `📅 Продлить` | `📅 Uzaytirish` |
| `❌ Перестала` | `❌ To'xtatdi` |
| `✅ Сохранить` | `✅ Saqlash` |
| `✏️ Исправить` | `✏️ To'g'irlash` |
| `◀ Назад` | `◀ Orqaga` |
| `◀ Отмена` | `◀ Bekor qilish` |

### Popups

| RU | UZ |
|---|---|
| `⚠️ Продлить можно только 1 раз` | `⚠️ Faqat 1 marta uzaytirish mumkin` |

### Prompts and headers

| RU | UZ |
|---|---|
| `⏳ Ждём месячные до {date}` | `⏳ Oylik kutilmoqda {date} gacha` |
| `⏳ Ждём месячные до {date} (перенесено {count_word})` | `⏳ Oylik kutilmoqda {date} gacha (ko'chirildi {count_word})` |
| `⏳ Ждём месячные` / `Когда должны прийти?` | `⏳ Oylik kutilmoqda` / `Qachon kelishi kerak?` |
| `⏳ Перенести "ждём месячные"` / `Новая дата:` | `⏳ "Oylik kutilmoqda" ni ko'chirish` / `Yangi sana:` |
| `⏳ Перенести: «{preview}»` / `Новая дата:` | `⏳ Ko'chirish: «{preview}»` / `Yangi sana:` |
| `💊 Пьёт коки с {date}` | `💊 Kokini ichmoqda {date} dan` |
| `💊 Начала пить коки` / `В какой день начала?` | `💊 Kokini ichishni boshladi` / `Qaysi kunda boshladi?` |
| `📅 Продлить коки: «{preview}»` / `Новая дата начала:` | `📅 Kokini uzaytirish: «{preview}»` / `Yangi boshlanish sanasi:` |
| `❌ Отменить "ждём месячные"` / `Напиши причину` | `❌ "Oylik kutilmoqda" ni bekor qilish` / `Sababini yozing` |
| `❌ Отменить "ждём месячные"` / `Ты написала: {original}` / `Исправил: {normalized}` / `Так правильно?` | `❌ "Oylik kutilmoqda" ni bekor qilish` / `Yozdingiz: {original}` / `To'g'irladim: {normalized}` / `Shunday to'g'rimi?` |
| `❌ Отменить "ждём месячные"` / `Твой текст: "{original}"` / `⚠️ Не получилось обработать автоматически — проверь и подтверди.` | `❌ "Oylik kutilmoqda" ni bekor qilish` / `Matningiz: "{original}"` / `⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang.` |
| `❌ Перестала пить коки` / `Напиши причину` | `❌ Kokini ichishni to'xtatdi` / `Sababini yozing` |
| `❌ Перестала пить коки` / `Ты написала: {original}` / `Исправил: {normalized}` / `Так правильно?` | `❌ Kokini ichishni to'xtatdi` / `Yozdingiz: {original}` / `To'g'irladim: {normalized}` / `Shunday to'g'rimi?` |
| `❌ Перестала пить коки` / `Твой текст: "{original}"` / `⚠️ Не получилось обработать автоматически — проверь и подтверди.` | `❌ Kokini ichishni to'xtatdi` / `Matningiz: "{original}"` / `⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang.` |
| `❌ Перестала пить: «{preview}»` / `Когда прекратила?` | `❌ Ichishni to'xtatdi: «{preview}»` / `Qachon to'xtatdi?` |

### Card-line date formats

These come from `weekday.py`; the `🌙` / `💊` icon and the `{day}/{total}` coke counter are added by the line builder.

| RU | UZ |
|---|---|
| `сегодня` | `bugun` |
| `через {n} дн.` | `{n} k. keyin` |
| `⚠️ {n} дн. назад` | `⚠️ {n} k. oldin` |
| `{n} дн. назад` (no warn) | `{n} k. oldin` |

Month short forms (day + month): `янв.` → `yan.` · `фев.` → `fev.` · `мар.` → `mar.` · `апр.` → `apr.` · `мая` → `may` · `июн.` → `iyn.` · `июл.` → `iyl.` · `авг.` → `avg.` · `сен.` → `sen.` · `окт.` → `okt.` · `ноя.` → `noy.` · `дек.` → `dek.` (e.g. `25 мая` → `25 may`, `8 июн.` → `8 iyn.`; the year is appended only when it differs from the current year).
