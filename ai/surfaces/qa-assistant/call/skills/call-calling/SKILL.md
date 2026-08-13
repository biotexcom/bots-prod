---
name: call-calling
description: Use when the manager asks about the contact card and what each call result means — the card before a call, during a call, after the person answers, the result messages (got through, no answer, busy, call dropped, number does not exist, no money, all lines busy), the errors shown before a call, and when the call and edit buttons appear.
---

# The contact card and call results — calling

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

The contact card opens when she taps a contact button (a numbered button, or a `📣` fresh-ad badge) on the list. It changes its look depending on where the call is. Every button on the card is **blue**.

## 1. Before a call

A fully filled card looks like this:

```
📋 Contact card
📞+998901234567⭐💬📣
   @dilnoza
👤 Dilnora Karimova
🏙 Tashkent
🎂 Age: 27
📏 Height: 165 cm
⚖️ Weight: 60 kg
📊 ИМТ: 22.0
👶 Children: 2
🏥 Caesareans: 1
🩸 Blood type: II+
```

(The phone line has no spaces — 📞 sits right against the number and the icons run on directly after it: `📞+998…⭐💬📣`. See `call-phones`.)

The card body is the **same anketa block as the Potential main card**: the heading, then the phone block, then label-per-line details, each line shown **only if it is filled in**, always in this order — name, city, age, height, weight, BMI, children, caesareans, blood type. Every line format (RU / UZ) is tabled in `potential-main-card` ("anketa block labels", shared with this card). The only difference is the heading: this card opens with the "contact card" heading (§"All strings") instead of the Potential card's one.

A field that is empty is simply skipped — a brand-new lead may show only the heading, the phone and the name. The buttons are 📞 Call and ◀️ Back to list (labels in §"All strings").

## 2. During a call

The instant she presses 📞 a short 📞 "call started" popup appears at the top (§"All strings") — then the card switches to:

```
📞 Call in progress... Wait for the answer

[🔄 Refresh]
```

The "call in progress" text is in §"All strings". Only the 🔄 Refresh button is shown (label in `call-refresh`). The moment the woman picks up, an edit button appears next to it:

```
📞 Call in progress... Wait for the answer

[🔄 Refresh] [✏️ Edit]
```

✏️ Edit (label in §"All strings") opens the Mini App to edit her details.

The edit button shows up only once the woman has picked up. The point of editing is to correct or fill in her details from what she says on the line, so it only makes sense while the manager is actually talking to her — before an answer there is nothing to confirm, so the card stays minimal with just the call and back buttons.

When she saves her changes in the Mini App, the window closes and the card redraws on its own with the new details — she sees the result right away, without pressing anything.

## 3. After the call — results

When the call finishes the card shows the result. Each result has its own text, whether the 📞 button stays so she can call again, the button colour on the list, and whether she now counts as processed:

| Result RU | Result UZ | 📞 stays? | Colour | Counts as processed |
|---|---|---|---|---|
| `✅ Дозвонилась ({N} сек)` | `✅ Javob berdi ({N} sek)` | No | Green | Yes |
| `📞 Не дозвонилась` | `📞 Bog'lana olmadi` | Yes (after she picks a status) | Red | Yes |
| `❌ Номер не существует или не обслуживается` | `❌ Raqam mavjud emas yoki xizmat ko'rsatilmaydi` | No | Red | Yes |
| `🛑 Деньги закончились, пополните баланс` | `🛑 Pul tugadi, balansni to'ldiring` | Yes | **Blue** | **No** |
| `⚠️ Все линии заняты, попробуйте позже` | `⚠️ Barcha liniyalar band, keyinroq urinib ko'ring` | Yes | **Blue** | **No** |
| `⚠️ Неизвестная ошибка, попробуйте ещё раз` | `⚠️ Noma'lum xato, qaytadan urinib ko'ring` | Yes (after she picks a status) | Red | Yes |

**One text for every failed connection.** The line used to read differently depending on what the carrier reported — no pick-up, busy, call dropped — but those reports are not reliable enough to show a manager as fact, and a report the bot did not recognise used to surface as an unknown-error line even though nothing was broken. Now every call that simply did not connect shows the one "not reached" text, and the unknown-error text is left for a genuinely unrecognised outcome, which is rare.

The **Colour** and **Counts as processed** columns show the state **once she picks the matching status** for that result. Until an outcome is chosen the button stays **blue** and she is **not** counted as processed — even after the ✅ "got through" result. The two blue ones (no money / all lines busy) are temporary system problems with no status to pick — she is NOT counted as processed and can simply try again. For the others she must pick a status before she can leave the card (see `call-disposition`).

## 4. Errors shown before the call even starts

If the call cannot start at all, the card shows the cause immediately:

| Message | 📞 stays? | What it is |
|---|---|---|
| the 🛑 "your SIP number does not work" message (string in `call-telephony`) | Yes | Her line problem — see `call-telephony` |
| the 🛑 "line is not online" message (string in `call-telephony`) | Yes | Softphone not online — see `call-telephony` |
| the ⚠️ "problems with telephony, try in half an hour" message (string in `call-telephony`) | Yes | The calling system is down — see `call-telephony` |
| the ⚠️ "wrong number, call the next ones" message (§"All strings") | No | The number in the base is bad; only ◀️ Back to list is shown and the woman goes to the trash |

For the first three she can press 📞 again once the cause is fixed. For the **bad number** the bot acts on its own: it moves the woman to the trash and shows the short "wrong number — contact moved to the trash" notification (§"All strings"). Her outcome is set for her, so on the list her button turns **red** and she counts as done; only the back button remains on the card, and she leaves the list on the next 🔄 New list.

## 5. After she chooses a status

Once she picks a status (see `call-disposition`) the card shows two labelled sections:

```
📞+998901234567
👤 Mariya Ivanova

Call result:
📞 Not reached

Chosen status:
📵 Not reached

[◀️ Back to list]
```

The two section headers ("call result" / "chosen status") are in §"All strings"; the result texts are in §3 above and the status texts in `call-disposition`. After choosing a status the 📞 button comes back only for 🔁 Did not talk, 🔇 No audio and 📵 Not reached — for every other status only ◀️ Back to list stays. The ✏️ Edit button is shown when the woman answered, except for the statuses that send her to the trash.

**A repeated call reopens the status buttons.** When 📞 stayed after the previous result and the manager presses it to call the woman again, the card goes back through the calling view (§2) and, when the new result arrives, shows the status buttons once more — never the old "already chosen" view. This is why a re-called woman is never stuck without a way to set her outcome (see `call-disposition`).

## 6. The "was in archive" block

If the woman was in the archive before, the card carries a small 🗑 "was in archive earlier" line near the top — with a count when it happened more than once (formats in §"All strings").

It expands to show `{date} — {reason}` for the latest archiving (date as `25.05.2026`). The reason is, in order of what is available: the note written when she was archived, or a short reason label (§"All strings" — "does not fit the criteria", "doctor declined", "manager's decision"), or — when she was trashed from the call surface — the status that trashed her (texts in `call-disposition`) / the "dead number" label (§"All strings").

## 7. Popups

Every popup on the card is a small strip across the top of the screen that fades on its own after a few seconds — there is no OK button to press.

## 8. Pressing 📞 always rings the woman

The bot rings Uzbek numbers (see `call-phones`), and the star is always placed on an Uzbek number, so the number the bot dials is always Uzbek. A woman whose numbers are all foreign normally never reaches the call list. When the manager presses 📞 Call the bot always places the call to the starred number — there is no separate "only Uzbek numbers" popup. The telephony is the final judge of reachability: a wrong or unreachable number is handled like any other failed call (and can be sent to the trash).

## All strings (RU / UZ)

**Card heading and section headers**

| RU | UZ |
|---|---|
| `📋 Карточка контакта` | `📋 Kontakt kartasi` |
| `Результат звонка:` | `Qo'ng'iroq natijasi:` |
| `Выбранный статус:` | `Tanlangan holat:` |

**Buttons**

| RU | UZ |
|---|---|
| `📞 Позвонить` | `📞 Qo'ng'iroq qilish` |
| `◀️ К списку` | `◀️ Ro'yxatga` |
| `✏️ Изменить` | `✏️ O'zgartirish` |

**Popups and texts**

| RU | UZ |
|---|---|
| `📞 Звонок начат...` | `📞 Qo'ng'iroq boshlandi...` |
| `📞 Звонок идёт... Ожидайте ответа` | `📞 Qo'ng'iroq davom etmoqda... Javobni kuting` |
| `⚠️ Номер неверный, обзванивайте следующих` | `⚠️ Raqam noto'g'ri, keyingilarni qo'ng'iroq qiling` |
| `Неверный номер — контакт перемещён в корзину` | `Notoʻgʻri raqam — kontakt savatga koʻchirildi` |

**The "was in archive" block** (RU picks the count word: 1 → `раз` / 2–4 → `раза` / 5+ → `раз`)

| RU | UZ |
|---|---|
| `🗑 Ранее была в архиве` | `🗑 Avval arxivda bo‘lgan` |
| `🗑 Ранее была в архиве ({count} {раз/раза})` | `🗑 Avval arxivda bo‘lgan ({count} marta)` |
| `не подходит по критериям` | `mezonlarga mos kelmaydi` |
| `отказ врача` | `shifokor rad etdi` |
| `решение менеджера` | `menejer qarori` |
| `мёртвый номер` | `ishlamaydigan raqam` |
| `архив` | `arxiv` |
