---
name: potential-track-c
description: Use for the 🔖 Other waiting reason — the single free-form reason that blocks every other action while it is active, how it is written, changed, and closed, and why it is exclusive.
---

# Track C — 🔖 Other

> **!! STRICT RULE !!**
> This document describes ONLY what the trainee sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

Track C is a free-form waiting reason: credit, breastfeeding, husband opposition, moving, etc. It is **exclusive** — while "Other" is active, trainee cannot start other track actions.

---

## 1. Button on main card

`[🔖 Other]` — always visible (label in the §"All strings" buttons table). Color depends on state:

| Condition | Color | What happens on click |
|---|---|---|
| No active actions | 🔵 blue | Entry flow (LLM + calendar) |
| Other active | 🟢 green | Sub-card with action buttons |
| Any other track active (period, coke, analyses, treatment, DIF, flight) | 🔴 red | Popup: `⚠️ Сначала закрой активные действия` / `⚠️ Avval faol harakatlarni yop` |
| 1st doctor rejected (global stop) | 🔴 red | Popup: `⚠️ Врач отказал — действия заблокированы` / `⚠️ Shifokor rad etdi — harakatlar bloklangan` |
| Only coke wait active (no others) | 🔵 blue | Entry flow — the coke wait does not block |

**Reverse exclusivity:** when Other active, all other track buttons (`[🌙💊]`, `[🧪🥼🤒]`, `[💉 DIF]`, `[✈️ Flight]`) turn 🔴 red → the "close Other first" popup (§"All strings" popups table).

**Why Other is exclusive:** "Other" means the girl is on hold for an outside reason — a loan to settle, breastfeeding, a husband's objection, a move. While that is true there is nothing medical to progress, so starting analyses or a flight would be meaningless. Making it block everything (and be blocked by everything) keeps "she is paused" and "she is progressing" from being true at the same time. The one exception is an already-awaited coke course, which may keep running underneath.

---

## 2. Entry flow (compound: LLM text + calendar)

When Track C is EMPTY or CLOSED — pressing `[🔖 Other]` starts the entry flow.

**Stage 1 — text input:**
```
👩 Aygul
28 y.o.  📍 Tashkent region

🎯 Surrogate

«Describe what we're waiting for»
[◀ Cancel]
```
The cancel button label is in the §"All strings" buttons table. Each action shows its **own** bold prompt (see the per-action prompts table below), not a generic «Enter text…». Trainee types the reason → LLM tidies + streams it → confirmation card (`✅ / ✏️ / ◀`, shared — see the potential-llm-normalization skill) → calendar.

**Stage 2 — calendar (pick end date):**
```
👩 Aygul
28 y.o.  📍 Tashkent region

🎯 Surrogate

▶ expandable block: <reason>
«Until what date?»
📅 ...
[◀ Cancel]
```
The calendar carries its own bold question (here «Until what date?»). Picks when the reason ends → main card. Card enters Other active mode.

Cancel on either stage → back to main card. No event written.

After closing (closed successfully or closed with negative outcome), pressing `[🔖 Other]` starts a new entry flow. Old state is replaced.

---

## 3. Sub-card 🔖 (Other active)

```
👩 Aygul
28 y.o.  📍 Tashkent region

🎯 Surrogate

🔖 18 May · in 4 days
▶ expandable block: <reason>

[🟢 Done]     [📅 Reschedule]
[◀ Back]       [❌ Cancel]
```
All four button labels are in the §"All strings" buttons table.

All buttons blue. No status circles on sub-card. Accordion always present (task description from LLM).

**Overdue:**
```
🔖 10 May · ⚠️ 4 days ago
▶ expandable block: <reason>
```

---

## 4. Actions

**🟢 Done** — calendar only.
Pick completion date → main card.
Main card after: `🟢 🔖 16 May` + accordion. Button becomes blue (CLOSED, can start new cycle).

**📅 Reschedule** — compound 2-stage.
LLM text (new reason) → calendar (new end date) → main card.
New text replaces old accordion.

**❌ Cancel** — compound 2-stage.
LLM text (cancel reason) → calendar (cancel date) → main card.
Main card after: `❌ 🔖 12 May` + accordion with cancel reason.

**◀ Back** — back to main card.

---

## 5. Track lines on main card

| State | Format |
|---|---|
| Future | `🟡 🔖 18 May · in 4 days` + accordion |
| Today | `🟡 🔖 today` + accordion |
| Overdue | `🟠 🔖 10 May · ⚠️ 4 days ago` + accordion |
| Done | `🟢 🔖 16 May` + accordion |
| Cancelled | `❌ 🔖 12 May` + accordion |

Track C always has accordion (task description). On the main card, Track C line renders FIRST (before A, B, D) — see the main card.

---

---

## 7. Navigation

| From | Goes to |
|---|---|
| Sub-card `[◀ Back]` | Main card |
| Any flow `[◀ Cancel]` | Sub-card (if Other active) or main card (if entry flow) |
| LLM failure | Sub-card + error banner |

---

## 8. LLM error handling

If the text step fails, the flow returns to the sub-card with a bilingual error message (one of the three category banners: 🔴 transient / 🚫 system / ⚠️ content). No event is written — the trainee re-enters. The full list of possible messages and what each means is in the potential-llm-normalization skill.

---

## Все строки (RU / UZ)

Complete bilingual reference — every on-screen string this skill can show, UZ verbatim from the bot's strings. Emoji-only fragments and sample data (names, cities, the illustrative date itself) carry no pair. Multi-line strings show line breaks between the parts.

### Buttons

| RU | UZ |
|---|---|
| `🔖 Другое` | `🔖 Boshqa` |
| `🟢 Готово` | `🟢 Tayyor` |
| `📅 Перенести` | `📅 Ko'chirish` |
| `❌ Отменить` | `❌ Bekor qilish` |
| `◀ Назад` | `◀ Orqaga` |
| `◀ Отмена` | `◀ Bekor qilish` |
| `✏️ Исправить` | `✏️ Tuzatish` |

### Popups (exclusivity / block)

| RU | UZ |
|---|---|
| `⚠️ Сначала закрой «Другое»` | `⚠️ Avval «Boshqa»ni yop` |
| `⚠️ Сначала закрой активные действия` | `⚠️ Avval faol harakatlarni yop` |
| `⚠️ Врач отказал — действия заблокированы` | `⚠️ Shifokor rad etdi — harakatlar bloklangan` |

### Per-action prompts (text step + calendar title)

Each step shows its own bold `«…»` line. The confirm card itself (✅ Подтверждаю / ✏️ Исправить / ◀ Отмена + «Подтверждаешь?») is shared across all flows — see the potential-llm-normalization skill.

| Screen | RU | UZ |
|---|---|---|
| Entry — reason | `«Опишите, чего ждём»` | `«Nimani kutayotganimizni yozing»` |
| Entry — date | `«До какой даты ждём?»` | `«Qaysi sanagacha kutamiz?»` |
| 🟢 Done — date | `«Дата завершения»` | `«Tugatish sanasi»` |
| ❌ Cancel — reason | `«Укажите причину отмены»` | `«Bekor qilish sababini yozing»` |
| ❌ Cancel — date | `«Дата отмены»` | `«Bekor qilish sanasi»` |
| 📅 Reschedule — reason | `«Укажите причину переноса»` | `«Ko'chirish sababini yozing»` |
| 📅 Reschedule — date | `«До какой даты перенести?»` | `«Qaysi sanagacha ko'chiramiz?»` |

### Sub-card header & reschedule titles

| RU | UZ |
|---|---|
| `💭 {description} до {date}` | `💭 {description} {date} gacha` |
| `💭 {description} до {date} (перенесено {N})` | `💭 {description} {date} gacha (ko'chirildi {N})` |
| `{n} раз/раза/раз` (RU plural) | `{n} marta` |
| `💭 Перенести "Другое"`<br>`Новая дата:` | `💭 "Boshqa" ni ko'chirish`<br>`Yangi sana:` |
| `🔖 Перенести другое: «{preview}»`<br>`Новая дата:` | `🔖 Boshqani ko'chirish: «{preview}»`<br>`Yangi sana:` |

### Card-line / date formats

The track line date suffix uses these forms (`{n}` = number of days):

| RU | UZ |
|---|---|
| `через {n} дн.` | `{n} k. keyin` |
| `⚠️ {n} дн. назад` | `⚠️ {n} k. oldin` |
| `{n} дн. назад` | `{n} k. oldin` |
| `{emoji} сегодня` | `{emoji} bugun` |

Month-short forms (used in `{day} {month}`): `янв.`→`yan.`, `фев.`→`fev.`, `мар.`→`mar.`, `апр.`→`apr.`, `мая`→`may`, `июн.`→`iyn.`, `июл.`→`iyl.`, `авг.`→`avg.`, `сен.`→`sen.`, `окт.`→`okt.`, `ноя.`→`noy.`, `дек.`→`dek.`.

Example track line (sample date — not a fixed string): `🔖 18 мая через 4 дн.` / `🔖 18 may 4 k. keyin`; overdue `🔖 10 мая ⚠️ 4 дн. назад` / `🔖 10 may ⚠️ 4 k. oldin`; today `🔖 сегодня` / `🔖 bugun`.
