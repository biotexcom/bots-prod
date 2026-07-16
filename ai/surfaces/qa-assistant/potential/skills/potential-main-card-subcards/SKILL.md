---
name: potential-main-card-subcards
description: Use for the sub-cards and flows opened from the candidate card — the slim sub-card header, the status circles on a sub-card, the typing-a-reason then picking-a-date flows, the waiting toast, the green completion buttons, and how the card always returns to the bottom of the chat.
---

# The candidate card — sub-cards and flows

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

For the card's text see **potential-main-card**; for its buttons see **potential-main-card-buttons**. The per-track sub-cards and their action buttons are described in potential-track-a / -b / -c / -d.

## 1. The slim sub-card header

Every sub-card (and every flow screen) shows a slim header — name, age + city, and the program line — but NOT the BMI, phones, or blood line of the main card:

```
<b>👩 Name</b>
NN y.o.  📍 Region

🎯 <b>Program</b>
```

**Why the sub-card header is slimmer:** inside a single action the manager only needs to know who she is working on; the full anketa block would just push the action buttons down. The program line stays because it changes what some actions mean (for example the donor path).

## 2. The status circle on a sub-card

A sub-card with a date shows a status circle before its track line. An **active** stage is always one of two states — there is no third or fourth:

| Circle | On a sub-card means |
|---|---|
| 🟡 | The deadline has **not** passed (on time / upcoming / today) |
| 🟠 | The deadline **has** passed (overdue) |

```
🟡 🌙 28 May · in 5 days          ← period waiting, on time
🟠 💊 8 May 21/21 ⚠️ 4 days ago    ← coke cycle, overdue
```

An active sub-card **never** shows 🟢 or ❌ — those circles only ever mean a *closed* line, which by definition is not an active stage. Even when this is a repeat round (the previous cycle ended well or badly), the new active stage still shows plain 🟡/🟠: the circle reflects only the **current** deadline, not the previous outcome. The donor verdict and the finale sub-cards have no date, so they show no circle at all.

**Why an active stage is only 🟡/🟠:** a stage that is still open has no closing reason yet, so colouring it green ("done") or ❌ ("failed") would be a lie — those belong to a finished line on the main card. Keeping an active sub-card strictly 🟡 (on time) or 🟠 (overdue) means the circle always answers one honest question: has this deadline passed or not.

## 3. Writing a reason, then picking a date (compound flows)

Many actions take two steps: first the manager types a short reason, the bot tidies it up (see potential-llm-normalization), then a calendar opens to pick the date. Examples: reschedule or cancel a period, stop a coke course, prescribe or cancel treatment, the 💭 (other-note) entry, reschedule a 💉 DIF or ✈️ flight, "did not fly". (Analyses actions run in the assistant dialog since Conveyor-1d.)

- Cancelling on **either** step returns to the source sub-card and writes nothing — a half-finished action never leaves a stray record on the card.
- A positive completion (a green button — Done / Started / Submitted / Injected / Flew, see the §9 strings tables) opens a calendar to pick the **actual** date, then saves.
- Extending a coke course is the one reason-only action — it saves straight after the text, no calendar.

**Why type-then-date and not date-then-type:** the reason is what the manager is thinking about at the moment she acts (a free-text note such as a delay or a side effect); capturing it first, while the bot tidies it, keeps the note attached to the right action before the mechanical date pick. Writing nothing on cancel means an abandoned action can never orphan a note on the card.

## 4. The waiting toast and the flow screen

When the manager sends her text, a short waiting toast (see §"Text-input flow" strings below) appears and is removed once the bot is done. The flow screen itself shows only the slim header and the prompt — no extra context block between them.

## 5. When the bot cannot tidy the text (error surface)

If the bot fails to process the text, the source sub-card (or main card) is shown again with a short banner explaining what happened — a temporary error (try again in a minute), a system error (try later), or a content error (rephrase). Nothing is saved; the manager re-enters via the same button. The full behaviour is in potential-llm-normalization. If the bot asks a clarifying question and the manager presses the Cancel button, the question and her message are removed and the source screen comes back.

## 6. One action per click

Each button does exactly one thing. Finishing a period waiting does NOT also start the coke course — the manager starts coke separately. Marking analyses as taken does NOT open a result-date picker by itself. The bot never chains one action into another on the manager's behalf (the single exception — a doctor prescribing treatment — is in potential-track-b).

**Why one action per click:** the manager is in control of every step. Auto-chaining would make the bot guess the next move, which is wrong far more often than it is right in this pipeline — so each action is a separate, deliberate tap.

## 7. The card always returns to the bottom of the chat

After any action that involved **typing a reason or picking a date**, the card reappears as a NEW message at the very bottom of the chat. The old card and the clutter that piled up during the action (the waiting animation, the calendar, the "X pinned a message…" service lines) disappear. The manager never has to scroll up to find the card.

The card keeps everything it had — same text, same buttons, same colours; only its **position** moves to the bottom. The tab bar at the top stays reachable and is not re-pinned. Plain taps that only open a submenu or switch a sub-card (no waiting animation, no calendar) keep the card in place — no flicker. When an action ends on the **list** instead (archive, return to calling), the list is likewise brought fresh to the bottom.

**Why the card jumps to the bottom:** a calendar and the bot's service messages pile up above the card during an action, so leaving the card where it was would bury it mid-chat. Re-posting it at the bottom means the manager's next tap is always on a clean, current card without scrolling.

## 8. Editing her data mid-flow (the form)

The `[✏️ Edit]` button (label in the treatment sub-card table below) opens the candidate form (the Mini App). When she fills the missing fields and saves, the card **updates by itself** — for example the BMI and blood lines appear, and the 🧪🥼🤒 button turns from red to blue once the anketa is complete. If she is not currently looking at that card, nothing flickers; the update is skipped and she sees the fresh data next time she opens the card.

## 9. All strings (RU / UZ)

Every on-screen string a sub-card can show, taken verbatim from the rendering code. The body line of a dated sub-card is a status circle + an emoji + a date phrase (see the date forms at the end). Emoji-only marks and sample names/dates carry no language pair.

### Track-A submenu (🌙/💊)

| RU | UZ |
|---|---|
| `🌙 Месячные` | `🌙 Hayz` |
| `💊 Коки` | `💊 Koklar` |
| `◀ Назад` | `◀ Orqaga` |

### Period sub-card (🌙 waiting for period)

| RU | UZ |
|---|---|
| `🟢 Начались` | `🟢 Boshlandi` |
| `📅 Перенести` | `📅 Ko'chirish` |
| `❌ Отказ` | `❌ Rad etish` |
| `◀ Назад` | `◀ Orqaga` |

### Coke sub-card (💊 taking coke)

| RU | UZ |
|---|---|
| `🟢 Готово` | `🟢 Tayyor` |
| `📅 Продлить` | `📅 Uzaytirish` |
| `❌ Перестала` | `❌ To'xtatdi` |
| `◀ Назад` | `◀ Orqaga` |
| `⚠️ Продлить можно только 1 раз` (popup) | `⚠️ Faqat 1 marta uzaytirish mumkin` |

### Track-B submenu (🧪/🥼/🤒/🥼🥼)

With unread partner messages the 🧪 button carries a 💬 suffix (lab unread)
and the 🥼 1st-doctor button a `💬n` suffix (doctor unread) — details and the
inbox items in potential-track-b.

| RU | UZ |
|---|---|
| `🧪 Анализы` | `🧪 Tahlillar` |
| `🥼 1-й врач` | `🥼 1-shifokor` |
| `🤒 Лечение` | `🤒 Davolash` |
| `🥼🥼 2-й врач` | `🥼🥼 2-shifokor` |
| `◀ Назад` | `◀ Orqaga` |
| `⚠️ Лечение назначает только врач` (popup) | `⚠️ Davolashni faqat shifokor belgilaydi` |

### Analyses-waiting sub-card (🧪 will come for analyses)

| RU | UZ |
|---|---|
| `📅 Перенести` | `📅 Ko'chirish` |
| `❌ Не пришла` | `❌ Kelmadi` |
| `◀ Назад` | `◀ Orqaga` |

### Doctor-1st sub-card (🥼 1st doctor)

| RU | UZ |
|---|---|
| `🟢 Подходит` | `🟢 Mos keladi` |
| `🤒 Лечение` | `🤒 Davolash` |
| `🔴 Не подходит` | `🔴 Mos emas` |
| `◀ Назад` | `◀ Orqaga` |

### Donor verdict sub-card (🥼🥼 2nd doctor)

| RU | UZ |
|---|---|
| `🥼🥼 <b>2-й врач</b> {дата}` (body) | `🥼🥼 <b>2-shifokor</b> {дата}` |
| `🟢 Подходит` | `🟢 Mos keladi` |
| `❌ Не подходит` | `❌ Mos emas` |
| `📅 Перенести` | `📅 Ko'chirish` |
| `◀ Назад` | `◀ Orqaga` |

### Treatment sub-card (🤒 being treated)

| RU | UZ |
|---|---|
| `🟢 Готова` | `🟢 Tayyor` |
| `✏️ Изменить` | `✏️ O'zgartirish` |
| `❌ Не лечится` | `❌ Davolanmayapti` |
| `◀ Назад` | `◀ Orqaga` |

### Other-note sub-card (💭)

| RU | UZ |
|---|---|
| `🟢 Готово` | `🟢 Tayyor` |
| `📅 Перенести` | `📅 Ko'chirish` |
| `❌ Отменить` | `❌ Bekor qilish` |
| `◀ Назад` | `◀ Orqaga` |

### DIF sub-card (💉)

| RU | UZ |
|---|---|
| `💉 ДИФ` (body) | `💉 DIF` |
| `🟢 Уколола` | `🟢 Yuborildi` |
| `❌ Отменить` | `❌ Bekor qilish` |
| `📅 Перенести` | `📅 Ko'chirish` |
| `◀ Назад` | `◀ Orqaga` |

### Flight sub-card (✈️ departure)

| RU | UZ |
|---|---|
| `✈️ Вылет` (body) | `✈️ Parvoz` |
| `🟢 Улетела` | `🟢 Uchib ketdi` |
| `❌ Не улетела` | `❌ Uchib ketmadi` |
| `📅 Перенести` | `📅 Ko'chirish` |
| `◀ Назад` | `◀ Orqaga` |

### Text-input flow (shared)

| RU | UZ |
|---|---|
| `⏳ Подождите, обрабатываю...` | `⏳ Kuting, qayta ishlanmoqda...` |
| `◀ Отмена` | `◀ Bekor qilish` |

### Date phrases in the body line (shared)

The dated body line reads `{emoji} {date} {relative}`; the date is the candidate's actual date and carries no language pair, but the relative-day phrase does:

| RU | UZ |
|---|---|
| `{emoji} сегодня` | `{emoji} bugun` |
| `через {N} дн.` | `{N} k. keyin` |
| `⚠️ {N} дн. назад` | `⚠️ {N} k. oldin` |
| `{N} дн. назад` | `{N} k. oldin` |

Short month names used inside the date (RU / UZ): `янв.`/`yan.` · `фев.`/`fev.` · `мар.`/`mar.` · `апр.`/`apr.` · `мая`/`may` · `июн.`/`iyn.` · `июл.`/`iyl.` · `авг.`/`avg.` · `сен.`/`sen.` · `окт.`/`okt.` · `ноя.`/`noy.` · `дек.`/`dek.`
