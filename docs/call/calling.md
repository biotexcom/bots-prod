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
📋 Карточка контакта
📞+998901234567⭐💬📣
   @dilnoza
👤 Дилнора Каримова
🏙 Ташкент
🎂 Возраст: 27
📏 Рост: 165 см
⚖️ Вес: 60 кг
📊 ИМТ: 22.0
👶 Детей: 2
🏥 Кесарево: 1
🩸 Группа крови: II+

[📞 Позвонить]
[◀️ К списку]
```

(The phone line has no spaces — 📞 sits right against the number and the icons run on directly after it: `📞+998…⭐💬📣`. See `call-phones`.)

The lines, always in this order, each shown **only if it is filled in**:

| Line | RU | UZ |
|---|---|---|
| heading | `📋 Карточка контакта` | `📋 Kontakt kartasi` |
| phone block | (see `call-phones`) | — |
| name | `👤 {имя}` | `👤 {имя}` |
| city | `🏙 {город}` | `🏙 {shahar}` |
| age | `🎂 Возраст: {N}` | `🎂 Yosh: {N}` |
| height | `📏 Рост: {N} см` | `📏 Bo'y: {N} sm` |
| weight | `⚖️ Вес: {N} кг` | `⚖️ Vazn: {N} kg` |
| BMI | `📊 ИМТ: {NN}` (out of range: `… ⬆️ +{N} кг` / `… ⬇️ −{N} кг`) | `📊 ИМТ: {NN}` (`… ⬆️ +{N} kg` / `… ⬇️ −{N} kg`) |
| children | `👶 Детей: {N}` | `👶 Bolalar: {N}` |
| caesareans | `🏥 Кесарево: {N}` | `🏥 Kesarevo: {N}` |
| blood type | `🩸 Группа крови: {…}` | `🩸 Qon guruhi: {…}` |

A field that is empty is simply skipped — a brand-new lead may show only the heading, the phone and the name. The buttons are `[📞 Позвонить]` / `[📞 Qo'ng'iroq qilish]` and `[◀️ К списку]` / `[◀️ Ro'yxatga]`.

## 2. During a call

The instant she presses 📞 a short popup appears at the top — `📞 Звонок начат...` / `📞 Qo'ng'iroq boshlandi...` — then the card switches to:

```
📞 Звонок идёт... Ожидайте ответа

[🔄 Обновить]
```

(`📞 Qo'ng'iroq davom etmoqda... Javobni kuting`). Only the refresh button `[🔄 Обновить]` / `[🔄 Yangilash]` is shown (see `call-refresh`). The moment the woman picks up, an edit button appears next to it:

```
📞 Звонок идёт... Ожидайте ответа

[🔄 Обновить] [✏️ Изменить]
```

`✏️ Изменить` / `✏️ O'zgartirish` opens the Mini App to edit her details.

The edit button shows up only once the woman has picked up. The point of editing is to correct or fill in her details from what she says on the line, so it only makes sense while the trainee is actually talking to her — before an answer there is nothing to confirm, so the card stays minimal with just the call and back buttons.

When she saves her changes in the Mini App, the window closes and the card redraws on its own with the new details — she sees the result right away, without pressing anything.

## 3. After the call — results

When the call finishes the card shows the result. Each result has its own text, whether the 📞 button stays so she can call again, the button colour on the list, and whether she now counts as processed:

| Result RU | Result UZ | 📞 stays? | Colour | Counts as processed |
|---|---|---|---|---|
| `✅ Дозвонилась (42 сек)` | `✅ Javob berdi (42 sek)` | No | Green | Yes |
| `📵 Не берёт трубку или недоступен` | `📵 Telefon ko'tarmayapti yoki mavjud emas` | Yes (after she picks a status) | Red | Yes |
| `☎️ Занято` | `☎️ Band` | Yes (after she picks a status) | Red | Yes |
| `💔 Звонок оборвался` | `💔 Qo'ng'iroq uzildi` | No | Red | Yes |
| `❌ Номер не существует или не обслуживается` | `❌ Raqam mavjud emas yoki xizmat ko'rsatilmaydi` | No | Red | Yes |
| `🛑 Деньги закончились, пополните баланс` | `🛑 Pul tugadi, balansni to'ldiring` | Yes | **Blue** | **No** |
| `⚠️ Все линии заняты, попробуйте позже` | `⚠️ Barcha liniyalar band, keyinroq urinib ko'ring` | Yes | **Blue** | **No** |
| `⚠️ Неизвестная ошибка, попробуйте ещё раз` | `⚠️ Noma'lum xato, qaytadan urinib ko'ring` | Yes (after she picks a status) | Red | Yes |

The **Colour** and **Counts as processed** columns show the state **once she picks the matching status** for that result. Until an outcome is chosen the button stays **blue** and she is **not** counted as processed — even after she got through (`✅ Дозвонилась`). The two blue ones (no money / all lines busy) are temporary system problems with no status to pick — she is NOT counted as processed and can simply try again. For the others she must pick a status before she can leave the card (see `call-disposition`).

## 4. Errors shown before the call even starts

If the call cannot start at all, the card shows the cause immediately:

| Message RU | Message UZ | 📞 stays? | What it is |
|---|---|---|---|
| `🛑 Ваш SIP номер не работает` | `🛑 Sizning SIP raqamingiz ishlamayapti` | Yes | Her line problem — see `call-telephony` |
| `🛑 Линия не в сети — проверьте, что в софтфоне выбрана ваша линия и стоит статус «В сети»` | `🛑 Liniya tarmoqda yo'q — softfonda o'z liniyangiz tanlangani va «Tarmoqda» holati turganini tekshiring` | Yes | Softphone not online — see `call-telephony` |
| `⚠️ Проблемы с телефонией, попробуйте через полчаса` | `⚠️ Telefoniya muammosi, yarim soatdan keyin urinib ko'ring` | Yes | The calling system is down — see `call-telephony` |
| `⚠️ Номер неверный, обзванивайте следующих` | `⚠️ Raqam noto'g'ri, keyingilarni qo'ng'iroq qiling` | No | The number in the base is bad; only `[◀️ К списку]` is shown and the woman goes to the trash |

For the first three she can press 📞 again once the cause is fixed. For the **bad number** the bot acts on its own: it moves the woman to the trash and shows a short notification `Неверный номер — контакт перемещён в корзину` / `Notoʻgʻri raqam — kontakt savatga koʻchirildi`. Her outcome is set for her, so on the list her button turns **red** and she counts as done; only the back button remains on the card, and she leaves the list on the next `🔄 Новый список`.

## 5. After she chooses a status

Once she picks a status (see `call-disposition`) the card shows two labelled sections:

```
📞+998901234567
👤 Мария Иванова

Результат звонка:
📵 Не берёт трубку или недоступен

Выбранный статус:
⏳ Абонент недоступен

[◀️ К списку]
```

(This mock-up is shown in Russian only as an illustration; the Uzbek versions of every result and status line are in `call-disposition`.)

The headers are `Результат звонка:` / `Qo'ng'iroq natijasi:` and `Выбранный статус:` / `Tanlangan holat:`. After choosing a status the 📞 button comes back only for "Не поговорили", "Ничего не слышно", "Гудки, не берёт" and "Занято" — for every other status only `[◀️ К списку]` stays. The `✏️ Изменить` button is shown when the woman answered, except for the statuses that send her to the trash.

**A repeated call reopens the status buttons.** When 📞 stayed after the previous result and the trainee presses it to call the woman again, the card goes back through the calling view (§2) and, when the new result arrives, shows the status buttons once more — never the old "already chosen" view. This is why a re-called woman is never stuck without a way to set her outcome (see `call-disposition`).

## 6. "Была в архиве" block

If the woman was in the archive before, the card carries a small line near the top:

- `🗑 Ранее была в архиве` / `🗑 Avval arxivda bo‘lgan`
- with a count: `🗑 Ранее была в архиве (2 раза)` / `🗑 Avval arxivda bo‘lgan (2 marta)`

It expands to show the date and reason of the earlier archiving.

## 7. Popups

Every popup on the card is a small strip across the top of the screen that fades on its own after a few seconds — there is no OK button to press.

## 8. Pressing 📞 always rings the woman

The bot rings Uzbek numbers (see `call-phones`), and the star is always placed on an Uzbek number, so the number the bot dials is always Uzbek. A woman whose numbers are all foreign normally never reaches the call list. When the trainee presses `[📞 Позвонить]` the bot always places the call to the starred number — there is no separate "only Uzbek numbers" popup. The telephony is the final judge of reachability: a wrong or unreachable number is handled like any other failed call (and can be sent to the trash).
