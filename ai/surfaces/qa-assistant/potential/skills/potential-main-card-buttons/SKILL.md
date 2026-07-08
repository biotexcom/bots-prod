---
name: potential-main-card-buttons
description: Use when the manager asks about the buttons on the candidate card — the ten-button keyboard, which buttons are blue, green or red and why, the popups that block an action, the 🌙💊 and 🧪🥼🤒 submenus, the BMI marks, and the buttons shown once she is in the program.
---

# The candidate card — buttons

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

For the card's text and lines see **potential-main-card**; for the sub-cards and flows see **potential-main-card-subcards**.

## 1. The standard keyboard (10 buttons)

```
[🌙💊]              [🧪🥼🤒]
[🔖 Other]          [💉 DIF]
[✈️ Flight]         [✏️ Edit]
[↩️ Return to calling]  [🗑 Archive]
[◀ Back to list]    [🔄 Transfer]
```
All text-button labels are in the §"All strings" tables below; `🌙💊` and `🧪🥼🤒` are emoji-only.

- `[🌙💊]` opens the Track A submenu (🌙 Period / 💊 Coke) — see §6.
- `[🧪🥼🤒]` opens the Track B submenu (🧪 / 🥼 / 🤒 / 🥼🥼) — see §5.
- `[🔖 Other]`, `[💉 DIF]`, `[✈️ Flight]` are the other action buttons.
- `[✏️ Edit]` opens the candidate form (the Mini App) to edit her data.
- `[↩️ Return to calling]`, `[🗑 Archive]` — leaving the pipeline (see potential-terminal).
- `[◀ Back to list]` — back to the list. `[🔄 Transfer]` — hand her to another manager (see potential-transfer), always blue, shown in every mode.

## 2. In-program card (only 3 buttons)

Once she is in the program (she flew), the card drops all action buttons and shows only:

```
[✏️ Edit]
[◀ Back to list]   [🔄 Transfer]
```
The three button labels are in the §"All strings" tables below.

**Why the in-program card is stripped down:** once she has flown she is enrolled — there are no more pipeline steps to assign, so the action buttons would do nothing. Only edit, back, and transfer stay useful. (If she is later returned to the queue and re-enters, her card becomes the full keyboard again.)

## 3. Button colours — the three-colour system

Every action button is blue, green or red:

| Colour | Meaning |
|---|---|
| 🔵 blue | Available, nothing blocking |
| 🟢 green | This action is currently active / in progress |
| 🔴 red | This action is blocked right now (a popup explains why) |

The colour is decided by these rules, checked top to bottom — the first that applies wins:

| # | Situation | 🌙💊 | 🧪🥼🤒 | 🔖 Other | 💉 DIF | ✈️ Flight |
|---|---|---|---|---|---|---|
| 1 | 1st doctor rejected her | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 |
| 2 | 🔖 Other is active | 🔴 | 🔴 | 🟢 | 🔴 | 🔴 |
| 3 | The anketa is incomplete | 🔵 | 🔴 | 🔵 | 🔵 | 🔵 |
| 4 | This very action is active | 🟢 | 🟢 | — | 🟢 | 🟢 |
| 5 | Some other action is active (not Other) | 🔵 | 🔵 | 🔴 | 🔵 | 🔵 |
| 6 | Otherwise | 🔵 | 🔵 | 🔵 | 🔵 | 🔵 |

**Green** means: Track A — a period is awaited or a coke course is active; Track B — any of its four stages is active; 🔖 Other — Other is active; 💉 / ✈️ — that step is scheduled.

**Why no limit on parallel actions:** real cases overlap — a girl can take her coke course, wait for a doctor, and have a flight booked at the same time. The bot does not cap how many run at once; the colours just tell the manager which are live. The two hard blocks are the exceptions: a 1st-doctor rejection stops everything (rule 1), and 🔖 Other is exclusive (rule 2).

### 3.1. The 🔖 Other exclusivity

Other is a "waiting reason" that blocks the rest. While it is active, every other action button is red. While any other action is active, the Other button is red. (Only an awaited coke course does not block starting Other.) See potential-track-c.

### 3.2. Archive and Return colours

`[↩️ Return to calling]` and `[🗑 Archive]` are red while any action is active (finish or close actions first). After a 1st-doctor rejection the split is deliberate: `[↩️ Return to calling]` stays red (blocked), but `[🗑 Archive]` turns blue — archive is the expected next move. See potential-terminal.

## 4. Blocking popups

All popup texts (RU / UZ) are in the §"All strings" popups table; here each popup is named by its meaning.

| When | Popup |
|---|---|
| Tap a red button after a 1st-doctor rejection | "doctor rejected — actions blocked" |
| Tap an action while 🔖 Other is active | "close Other first" |
| Tap 🔖 Other while another action is active | "close active actions first" |
| Tap ↩️ Return to calling / 🗑 Archive while an action is active | "finish active actions" |
| Tap 🧪🥼🤒 while the anketa is incomplete | "fill in: {field list}" |
| Tap any dispatch button when her PASSPORT age is over 40 | the "over 40 — programs go up to 40, check with ✏️ or archive" 🔴 popup (the whole card is in this age-stop state: ↩️ Return to calling is red, 🗑 Archive is the one blue exit) |
| Tap 💉 DIF on a donor / «surrogate + donor» program | the DIF-by-program popup: donor → "donors are not given DIF"; surrogate+donor → "DIF is given later in Kyiv". An already-scheduled DIF stays reachable so it can be cancelled/completed |
| Tap 🥼🥼 2nd doctor when donor is closed | age > 31 → "older than 31, cannot be a donor"; the 2nd doctor rejected her → "the doctor declined — she cannot be a donor" |

If instead only her ANKETA says over 40 (no passport yet), the card is NOT blocked — it shows a ⚠️ warning line ("by the form she is N — confirm the age with a passport") and stays fully usable (a passport photo confirms or corrects the age). All exact RU/UZ popup texts are in the §"All strings" popups table.

Rare technical popups also exist — if the card session expired, the card was not found, or a save failed, the bot asks the manager to reopen the candidate from the list and try again.

## 5. The 🧪🥼🤒 submenu + anketa gate

Tapping `[🧪🥼🤒]` first checks the anketa is complete (8 fields: name, age, city, phone, height, weight, caesareans, children — blood type is NOT required). If anything is missing → the fill-in popup, and the button itself is red as an early warning. When complete, the submenu opens:

```
[🧪 Analyses]   [🥼 Doctor 1st]
[🤒 Treatment]  [🥼🥼 Doctor 2nd]
[◀ Back]
```
All five button labels are in the §"All strings" tables below.

Only the four stage buttons + `[◀ Back]` — the `✏️ Edit`, `↩️ Return to calling`, `🗑 Archive` buttons are NOT repeated in the submenu. Submenu colours: an active stage is green; 🤒 Treatment is red when not active (it can only be started by the doctor); 🥼🥼 is red when not active and she is over 31 (donor not possible by age). The submenu shows the full header and all track lines, like the main card. The stages and their sub-cards are described in potential-track-b.

**Why the medical track is gated on a complete anketa:** the doctor needs her full data to judge suitability, and the program choice that follows depends on her age — so the bot blocks the whole medical track until the anketa is complete (see potential-track-b).

## 6. The 🌙💊 submenu

Tapping `[🌙💊]` opens:

```
[🌙 Period]   [💊 Coke]
[◀ Back]
```
All three button labels are in the §"All strings" tables below.

`🌙 Period` is green while a period is awaited, blue otherwise; `💊 Coke` is green while a coke course is active, blue otherwise. No red buttons inside this submenu. Only the two action buttons + `[◀ Back]`. The period and coke flows are in potential-track-a.

## 7. BMI marks

The card's own BMI line (one decimal, no `!` mark) appends an arrow with kilograms when weight is out of the healthy range (BMI **18–33**); the kilograms shown are roughly what it takes to reach the nearest edge of that range. The kilogram unit follows the language (the unit pair is tabled in potential-main-card):
- Normal → `📊 ИМТ: 21.3` (one decimal, nothing appended).
- Under range → `📊 ИМТ: 17.3 ⬆️ +2 kg` — needs to **gain** ~2 kg.
- Over range → `📊 ИМТ: 36.7 ⬇️ −10 kg` — needs to **lose** ~10 kg.

**Why show the kilograms to change:** the manager is not a doctor, so a bare BMI number means little. The `⬆️`/`⬇️` arrow with the kilograms tells her directly whether weight is a concern and roughly how far off it is.

## 8. After an action — toasts and cleanup

- After archiving → the "moved to archive" toast. After returning to calling → the "returned to calling" toast (both in the §"All strings" tables).
- The `[◀ Back]` / cancel button is always the **leftmost** in its row.
- The 🌙💊 and 🧪🥼🤒 submenus contain ONLY action buttons + `[◀ Back]`; edit / return / archive live only on the main card.

## All strings (RU / UZ)

Complete reference of every on-screen string this card and its two submenus can show, taken verbatim from the rendering code. (`🌙💊` and `🧪🥼🤒` are emoji-only and need no pair.)

### Main keyboard (10 buttons)

| RU | UZ |
|---|---|
| `🔖 Другое` | `🔖 Boshqa` |
| `💉 ДИФ` | `💉 DIF` |
| `✈️ Вылет` | `✈️ Parvoz` |
| `✏️ Изменить` | `✏️ O'zgartirish` |
| `↩️ В обзвон` | `↩️ Qo'ng'iroqlar ro'yxatiga` |
| `🗑 В архив` | `🗑 Arxivga` |
| `◀ К списку` | `◀ Ro'yxatga qaytish` |
| `🔄 Передать` | `🔄 Topshirish` |

### In-program keyboard (3 buttons)

| RU | UZ |
|---|---|
| `✏️ Изменить` | `✏️ O'zgartirish` |
| `◀ К списку` | `◀ Ro'yxatga qaytish` |
| `🔄 Передать` | `🔄 Topshirish` |

### 🌙💊 submenu

| RU | UZ |
|---|---|
| `🌙 Месячные` | `🌙 Hayz` |
| `💊 Коки` | `💊 Koklar` |
| `◀ Назад` | `◀ Orqaga` |

### 🧪🥼🤒 submenu

| RU | UZ |
|---|---|
| `🧪 Анализы` | `🧪 Tahlillar` |
| `🥼 1-й врач` | `🥼 1-shifokor` |
| `🤒 Лечение` | `🤒 Davolash` |
| `🥼🥼 2-й врач` | `🥼🥼 2-shifokor` |
| `◀ Назад` | `◀ Orqaga` |

### Popups

| RU | UZ |
|---|---|
| `⚠️ Карточка не найдена — список обновлён` | `⚠️ Karta topilmadi — ro'yxat yangilangan` |
| `⚠️ Заполни анкету полностью` | `⚠️ Anketani to'liq to'ldir` |
| `⚠️ Заполните: <список полей>` | `⚠️ To'ldiring: <ro'yxat>` |
| `⚠️ Сохранение не удалось, повтори` | `⚠️ Saqlash bo'lmadi, qayta urin` |
| `⚠️ Завершите активные действия` | `⚠️ Faol harakatlarni yakunlang` |
| `⚠️ Сначала закрой «Другое»` | `⚠️ Avval «Boshqa»ni yop` |
| `⚠️ Сначала закрой активные действия` | `⚠️ Avval faol harakatlarni yop` |
| `⚠️ Врач отказал — действия заблокированы` | `⚠️ Shifokor rad etdi — harakatlar bloklangan` |
| `⚠️ Сессия истекла, начни заново` | `⚠️ Sessiya tugadi, qaytadan boshla` |
| `⚠️ Лечение назначает только врач` | `⚠️ Davolashni faqat shifokor belgilaydi` |
| `🔴 По паспорту ей N — программы доступны до 40. Проверьте данные кнопкой ✏️ или отправьте в архив.` | `🔴 Pasport bo'yicha u N yoshda — dasturlar 40 yoshgacha. Ma'lumotlarni ✏️ orqali tekshiring yoki arxivga yuboring.` |
| `⚠️ По анкете ей N — подтвердите возраст паспортом` | `⚠️ Anketa bo'yicha u N yoshda — yoshini pasport bilan tasdiqlang` |
| `⚠️ Донорам ДИФ не колют — программа «донор»` | `⚠️ Donorlarga DIF qilinmaydi — dastur «donor»` |
| `⚠️ ДИФ при «сурмама и донор» колют позже в Киеве — здесь не назначаем` | `⚠️ «Surma'ma + donor» dasturida DIF keyinroq Kiyevda qilinadi — bu yerda belgilamaymiz` |
| `⚠️ Врач отказал — не может быть донором` | `⚠️ Shifokor rad etdi — donor bo'la olmaydi` |

The field-name fillers used inside `⚠️ Заполните: …` / `⚠️ To'ldiring: …`:

| RU | UZ |
|---|---|
| `телефон` | `telefon` |
| `имя` | `ism` |
| `возраст` | `yosh` |
| `область` | `viloyat` |
| `рост` | `bo'y` |
| `вес` | `vazn` |
| `кесарево` | `kesarevo` |
| `дети` | `bolalar` |

Toasts after a terminal action:

| RU | UZ |
|---|---|
| `✈️ Улетела на программу` | `✈️ Dasturga uchib ketdi` |
| `🗑 Перемещена в архив` | `🗑 Arxivga ko'chirildi` |
| `↩️ Возвращена в обзвон` | `↩️ Qo'ng'iroqqa qaytarildi` |
