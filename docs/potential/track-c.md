---
name: potential-track-c
description: Use for the 🔖 Другое waiting reason — the single free-form reason that blocks every other action while it is active, how it is written, changed, and closed, and why it is exclusive.
---

# Track C — 🔖 Other (Другое)

Track C is a free-form waiting reason: credit, breastfeeding, husband opposition, moving, etc. It is **exclusive** — while "Другое" is active, trainee cannot start other track actions.

---

## 1. Button on main card

`[🔖 Другое]` / `[🔖 Boshqa]` — always visible. Color depends on state:

| Condition | Color | What happens on click |
|---|---|---|
| No active actions | 🔵 blue | Entry flow (LLM + calendar) |
| Другое active | 🟢 green | Sub-card with action buttons |
| Any other track active (period, coke, analyses, treatment, DIF, flight) | 🔴 red | Popup: `⚠️ Сначала закрой активные действия` / `⚠️ Avval faol harakatlarni yop` |
| 1st doctor rejected (global stop) | 🔴 red | Popup: `⚠️ Врач отказал — действия заблокированы` / `⚠️ Shifokor rad etdi — harakatlar bloklangan` |
| Only ожидание Коки active (no others) | 🔵 blue | Entry flow — ожидание Коки does not block |

**Reverse exclusivity:** when Другое active, all other track buttons (`[🌙💊]`, `[🧪🥼🤒]`, `[💉 ДИФ]` / `[💉 DIF]`, `[✈️ Вылет]` / `[✈️ Parvoz]`) turn 🔴 red → popup: `⚠️ Сначала закрой «Другое»` / `⚠️ Avval «Boshqa»ni yop`.

**Why Другое is exclusive:** «Другое» means the girl is on hold for an outside reason — a loan to settle, breastfeeding, a husband's objection, a move. While that is true there is nothing medical to progress, so starting analyses or a flight would be meaningless. Making it block everything (and be blocked by everything) keeps "she is paused" and "she is progressing" from being true at the same time. The one exception is an already-awaited coke course, which may keep running underneath.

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
The cancel button (RU / UZ): `◀ Отмена` / `◀ Bekor qilish`. The prompt `«Введите текст…»` shows in the trainee's language (UZ: `«Matn kiriting…»`).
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
Picks when the reason ends → main card. Card enters Другое active mode.

Cancel on either stage → back to main card. No event written.

After closing (closed successfully or closed with negative outcome), pressing `[🔖 Другое]` starts a new entry flow. Old state is replaced.

---

## 3. Sub-card 🔖 (Другое active)

```
👩 Айгуль
28 лет  📍 Ташкентская

🎯 Сурмама

🔖 18 мая через 4 дн.
▶ expandable block: пьёт витамины

[🟢 Готово]     [📅 Перенести]
[◀ Назад]       [❌ Отменить]
```
Text buttons (RU / UZ): `🟢 Готово` / `🟢 Tayyor` · `📅 Перенести` / `📅 Ko'chirish` · `◀ Назад` / `◀ Orqaga` · `❌ Отменить` / `❌ Bekor qilish`.

All buttons blue. No status circles on sub-card. Accordion always present (task description from LLM).

**Overdue:**
```
🔖 10 мая ⚠️ 4 дн. назад
▶ expandable block: пьёт витамины
```

---

## 4. Actions

**`[🟢 Готово]` / `[🟢 Tayyor]`** — calendar only.
Pick completion date → main card.
Main card after: `🟢 🔖 16 мая` + accordion. Button becomes blue (CLOSED, can start new cycle).

**`[📅 Перенести]` / `[📅 Ko'chirish]`** — compound 2-stage.
LLM text (new reason) → calendar (new end date) → main card.
New text replaces old accordion.

**`[❌ Отменить]` / `[❌ Bekor qilish]`** — compound 2-stage.
LLM text (cancel reason) → calendar (cancel date) → main card.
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

Track C always has accordion (task description). On the main card, Track C line renders FIRST (before A, B, D) — see the main card.

---

---

## 7. Navigation

| From | Goes to |
|---|---|
| Sub-card `[◀ Назад]` | Main card |
| Any flow `[◀ Отмена]` | Sub-card (if Другое active) or main card (if entry flow) |
| LLM failure | Sub-card + error banner |

---

## 8. LLM error handling

If the text step fails, the flow returns to the sub-card with a bilingual error message (e.g. `⚠️ Сервер временно недоступен. Попробуйте через пару минут.` / `⚠️ Server vaqtincha ishlamayapti. Bir necha daqiqadan keyin urinib ko'ring.`). No event is written — the trainee re-enters. The full list of five possible messages and what each means is in the potential-llm-normalization skill.

---

## Все строки (RU / UZ)

Complete bilingual reference — every on-screen string this skill can show. UZ copied verbatim from code (`templates/track_c.py`, `templates/main_card.py`, `render/weekday.py`). Emoji-only fragments and sample data (names, cities, the illustrative date itself) carry no pair. Multi-line strings show `\n` as line breaks.

### Buttons

| RU | UZ |
|---|---|
| `🔖 Другое` | `🔖 Boshqa` |
| `🟢 Готово` | `🟢 Tayyor` |
| `📅 Перенести` | `📅 Ko'chirish` |
| `❌ Отменить` | `❌ Bekor qilish` |
| `◀ Назад` | `◀ Orqaga` |
| `◀ Отмена` | `◀ Bekor qilish` |
| `✅ Сохранить` | `✅ Saqlash` |
| `✏️ Исправить` | `✏️ To'g'irlash` |

### Popups (exclusivity / block)

| RU | UZ |
|---|---|
| `⚠️ Сначала закрой «Другое»` | `⚠️ Avval «Boshqa»ni yop` |
| `⚠️ Сначала закрой активные действия` | `⚠️ Avval faol harakatlarni yop` |
| `⚠️ Врач отказал — действия заблокированы` | `⚠️ Shifokor rad etdi — harakatlar bloklangan` |

### Messages / prompts (entry flow)

| RU | UZ |
|---|---|
| `💭 Другое`<br>`Опиши причину`<br>`(например: кредит, муж, грудное вскармливание)` | `💭 Boshqa`<br>`Sababini yozing`<br>`(masalan: kredit, er, emizish)` |
| `💭 Другое`<br>`Ты написала: {original}`<br>`Исправил: {normalized}`<br>`Так правильно?` | `💭 Boshqa`<br>`Yozdingiz: {original}`<br>`To'g'irladim: {normalized}`<br>`Shunday to'g'rimi?` |
| `💭 Другое`<br>`Напиши своими словами как правильно` | `💭 Boshqa`<br>`O'z so'zlaringiz bilan to'g'ri yozing` |
| `💭 Другое`<br>`Твой текст: "{original}"`<br>`⚠️ Не получилось обработать автоматически — проверь и подтверди.` | `💭 Boshqa`<br>`Matningiz: "{original}"`<br>`⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang.` |
| `💭 Другое: "{description}"`<br>`До какой даты ждём?` | `💭 Boshqa: "{description}"`<br>`Qaysi sanagacha kutamiz?` |

### Messages / prompts (cancel flow)

| RU | UZ |
|---|---|
| `❌ Отменить "Другое"`<br>`Напиши причину` | `❌ "Boshqa" ni bekor qilish`<br>`Sababini yozing` |
| `❌ Отменить "Другое"`<br>`Ты написала: {original}`<br>`Исправил: {normalized}`<br>`Так правильно?` | `❌ "Boshqa" ni bekor qilish`<br>`Yozdingiz: {original}`<br>`To'g'irladim: {normalized}`<br>`Shunday to'g'rimi?` |
| `❌ Отменить "Другое"`<br>`Напиши своими словами как правильно` | `❌ "Boshqa" ni bekor qilish`<br>`O'z so'zlaringiz bilan to'g'ri yozing` |
| `❌ Отменить "Другое"`<br>`Твой текст: "{original}"`<br>`⚠️ Не получилось обработать автоматически — проверь и подтверди.` | `❌ "Boshqa" ni bekor qilish`<br>`Matningiz: "{original}"`<br>`⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang.` |

### Sub-card header & reschedule titles

| RU | UZ |
|---|---|
| `💭 {description} до {end_iso}` | `💭 {description} {end_iso} gacha` |
| `💭 {description} до {end_iso} (перенесено {count_word})` | `💭 {description} {end_iso} gacha (ko'chirildi {count_word})` |
| `{n} раз/раза/раз` (RU plural) | `{n} marta` |
| `💭 Перенести "Другое"`<br>`Новая дата:` | `💭 "Boshqa" ni ko'chirish`<br>`Yangi sana:` |
| `🔖 Перенести другое: «{preview}»`<br>`Новая дата:` | `🔖 Boshqani ko'chirish: «{preview}»`<br>`Yangi sana:` |

### Card-line / date formats (from weekday.py)

The track line date suffix uses these forms (`{n}` = number of days):

| RU | UZ |
|---|---|
| `через {n} дн.` | `{n} k. keyin` |
| `⚠️ {n} дн. назад` | `⚠️ {n} k. oldin` |
| `{n} дн. назад` | `{n} k. oldin` |
| `{emoji} сегодня` | `{emoji} bugun` |

Month-short forms (`_MONTH_SHORT_UZ`, used in `{d.day} {month}`): `янв.`→`yan.`, `фев.`→`fev.`, `мар.`→`mar.`, `апр.`→`apr.`, `мая`→`may`, `июн.`→`iyn.`, `июл.`→`iyl.`, `авг.`→`avg.`, `сен.`→`sen.`, `окт.`→`okt.`, `ноя.`→`noy.`, `дек.`→`dek.`.

Example track line (sample date — not a fixed string): `🔖 18 мая через 4 дн.` / `🔖 18 may 4 k. keyin`; overdue `🔖 10 мая ⚠️ 4 дн. назад` / `🔖 10 may ⚠️ 4 k. oldin`; today `🔖 сегодня` / `🔖 bugun`.
