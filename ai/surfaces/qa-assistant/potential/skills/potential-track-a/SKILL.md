---
name: potential-track-a
description: Use when the manager asks about the 🌙 period wait and the 💊 coke course — how each is started, the day counter, the on-time and overdue marks, finishing or cancelling, and why these two run on their own without chaining.
---

# Track A — 🌙 Period + 💊 Coke

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

Track A manages two independent sub-tracks: menstrual cycle waiting (🌙) and hormone course (💊 coke, 21 days). Manager assigns everything manually — nothing chains automatically.

---

## 1. Submenu 🌙💊

Main card button `[🌙💊]` opens a submenu with two independent buttons:

```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

🟡 🌙 25 May · in 5 days
🟡 💊 3 Jun · 5/21

[🌙 Period]   [💊 Coke]
[◀ Back]
```
Button labels — see the §8 strings table.

Full header + ALL track lines (from all tracks, not just A). Only action buttons + `[◀ Back]` — no `[✏️ Edit]`, `[↩️ Return to calling]`, `[🗑 Archive]`.

**Submenu button colors:**
- 🌙 Period button: green if period WAITING, blue otherwise
- 💊 Coke button: green if coke ACTIVE, blue otherwise
- **No red buttons inside submenu**

**Complete freedom:** manager can press any button in any order. Coke without period, period without coke — both valid.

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
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

«When should the period come?»
📅 ...
[◀ Cancel]
```

**Re-entry after period started or cancelled (closed line visible):**
```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

🟢 🌙 13 May

«When should the period come?»
📅 ...
[◀ Cancel]
```

Picks expected period date → main card. Every calendar carries its own bold question (see the per-action prompts table), not a generic «Pick a date».

### 2.3. Period sub-card (WAITING)

**Without accordion (first assignment):**
```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

🌙 25 May · in 5 days

[🟢 Started]   [📅 Reschedule]
[◀ Back]       [❌ Decline]
```

**With accordion (after reschedule):**
```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

🌙 1 Jun · in 12 days
▶ expandable block: <reschedule reason>

[🟢 Started]   [📅 Reschedule]
[◀ Back]       [❌ Decline]
```
Button labels — see the §8 strings table.

**Overdue:**
```
🌙 18 May · ⚠️ 5 days ago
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
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

«What day did she start?»
📅 ...
[◀ Cancel]
```

Picks coke start date → main card.

### 3.3. Coke sub-card (ACTIVE)

```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

💊 8 Jun · 5/21

[🟢 Done]     [📅 Extend]
[◀ Back]       [❌ Stopped]
```
Button labels — see the §8 strings table.

Counter format: `{day}/{total}` where total = 21 × (1 + extensions).

**With extension text:**
```
💊 8 Jun · 5/42
▶ expandable block: <extension reason>
```

**Overdue (day > total):**
```
💊 3 May · 21/21 · ⚠️ 4 days ago
```

All buttons blue. Sub-cards do NOT show status circles.

### 3.4. Coke actions

**🟢 Done** — calendar only. Pick the end date → main card.

**📅 Extend** — free text input, no calendar: free text (reason) → main card. The counter denominator goes 21 → 42 — one extension only, never 63. After one extension the 📅 Extend button is styled red → popup telling the manager it can be extended only once (exact text in the §8 strings table).

**Why coke can be extended only once:** the course is normally 21 days; a doctor may add one more pack (42 days) for a medical reason, but a third pack is not a normal case. Capping at one extension keeps the counter meaningful and signals that anything longer should be a doctor decision, not a routine reschedule.

**❌ Stopped** — compound 2-stage flow: free text (reason) → calendar (stop date) → main card. Cancel → back to the coke sub-card.

**◀ Back** — to the 🌙💊 submenu (NOT the main card).

### 3.5. After each action

**After Done:** main card, the coke line becomes a closed 🟢 💊 line with the final day count (see §4). The 💊 Coke button turns blue; pressing it opens the calendar for a new cycle.

**After Extend:** main card, the coke counter denominator grows (e.g. 5/21 → 5/42), with the extension reason in the accordion.

**After Stopped (manual):** main card, the coke line becomes a closed ❌ 💊 line with the day count + accordion holding the manager's own reason. Pressing the 💊 Coke button opens the calendar for a new cycle.

**Auto-stop on a DIF injection:** a running coke course is also stopped automatically the moment a 💉 DIF injection is recorded on Track D (see the track-d skill). That auto-stop is the ONLY automatic coke stop. It renders differently from a manual stop: the coke line shows **🟢** (not ❌) with an expandable «Coke auto-stop reason» (the synthesized line in §8, not a manager-typed reason), because reaching a DIF injection is a successful outcome. A 🛫 Flew event does NOT stop the coke — the course keeps running until a DIF injection, a manual ❌ Stopped, or a natural finish.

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
| Coke stopped manually | `❌ 💊 20 мая 7/21` + accordion (or `7/42` if extended) | `❌ 💊 20 may 7/21` + accordion (or `7/42` if extended) |
| Coke stopped by DIF injection | `🟢 💊 20 мая 10/21` + accordion («Coke auto-stop reason», §8) | `🟢 💊 20 may 10/21` + accordion («Coke auto-stop reason», §8) |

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

## 8. All strings (RU / UZ)

Complete verbatim reference of every on-screen string this skill can show. Emoji-only buttons (`🌙💊`) carry no language and need no pair. Placeholders (`{date}`, `{preview}`, `{original}`, `{normalized}`, `{N}`) are filled at render time.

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
| `✏️ Исправить` | `✏️ Tuzatish` |
| `◀ Назад` | `◀ Orqaga` |
| `◀ Отмена` | `◀ Bekor qilish` |

### Popups

| RU | UZ |
|---|---|
| `⚠️ Продлить можно только 1 раз` | `⚠️ Faqat 1 marta uzaytirish mumkin` |

### Per-action prompts (text step + calendar title)

Each step shows its own bold `«…»` line. The confirm card (✅ Подтверждаю / ✏️ Исправить / ◀ Отмена + «Подтверждаешь?») is shared — see the potential-llm-normalization skill.

| Screen | RU | UZ |
|---|---|---|
| 🌙 Waiting — date | `«Когда должны прийти месячные?»` | `«Oylik qachon kelishi kerak?»` |
| 🟢 Started — date | `«Когда начались месячные?»` | `«Oylik qachon boshlandi?»` |
| 📅 Reschedule — reason | `«Укажите причину переноса»` | `«Ko'chirish sababini yozing»` |
| 📅 Reschedule — date | `«На какую дату перенести?»` | `«Qaysi sanaga ko'chiramiz?»` |
| ❌ Decline — reason | `«Укажите причину отказа»` | `«Rad etish sababini yozing»` |
| ❌ Decline — date | `«Дата отказа»` | `«Rad etish sanasi»` |
| 💊 Coke start — date | `«В какой день начала?»` | `«Qaysi kuni boshladi?»` |
| 🟢 Coke done — date | `«Когда закончила Кок?»` | `«Kokni qachon tugatdi?»` |
| 📅 Coke extend — reason (text-only, no calendar) | `«Укажите причину продления Кок»` | `«Kokni uzaytirish sababini yozing»` |
| ❌ Coke stopped — reason | `«Укажите причину, почему перестала пить Кок»` | `«Kokni ichishni nega to'xtatganini yozing»` |
| ❌ Coke stopped — date | `«Когда перестала пить Кок?»` | `«Kokni qachon to'xtatdi?»` |

### Sub-card headers (live)

| RU | UZ |
|---|---|
| `⏳ Ждём месячные до {date}` | `⏳ Oylik kutilmoqda {date} gacha` |
| `⏳ Ждём месячные до {date} (перенесено {N})` | `⏳ Oylik kutilmoqda {date} gacha (ko'chirildi {N})` |
| `💊 Пьёт коки с {date}` | `💊 Kokini ichmoqda {date} dan` |

### Card-line accordion (synthesized)

Shown in the expandable under a coke line that was auto-stopped by a DIF injection (§3.5 / §4). It is generated at render time — the manager never types it — so it is the same for every such stop.

| RU | UZ |
|---|---|
| `Причина закрытия: был укол ДИФ` | `Yopilish sababi: DIF ukoli qilindi` |

### Card-line date formats

The `🌙` / `💊` icon and the `{day}/{total}` coke counter are added automatically around these date forms.

| RU | UZ |
|---|---|
| `сегодня` | `bugun` |
| `через {n} дн.` | `{n} k. keyin` |
| `⚠️ {n} дн. назад` | `⚠️ {n} k. oldin` |
| `{n} дн. назад` (no warn) | `{n} k. oldin` |

Month short forms (day + month): `янв.` → `yan.` · `фев.` → `fev.` · `мар.` → `mar.` · `апр.` → `apr.` · `мая` → `may` · `июн.` → `iyn.` · `июл.` → `iyl.` · `авг.` → `avg.` · `сен.` → `sen.` · `окт.` → `okt.` · `ноя.` → `noy.` · `дек.` → `dek.` (e.g. `25 мая` → `25 may`, `8 июн.` → `8 iyn.`; the year is appended only when it differs from the current year).
