---
name: call-calling
description: Use when the manager asks about the contact card and what each call result means — the card before a call, during a call, after the person answers, the result messages (got through, no answer, busy, call dropped, number does not exist, no money, all lines busy), the errors shown before a call, and when the call and edit buttons appear.
---

# The contact card and call results — calling

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

The contact card opens when she taps a numbered button on the list. It changes its look depending on where the call is.

## 1. Before a call

```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

[📞 Позвонить]
[◀️ К списку]
```

The heading is `📋 Карточка контакта` / `📋 Kontakt kartasi`, then the phone block (see `call-phones`), then the woman's details — name, city, age, height, weight, number of children, number of caesareans, blood type — each shown only if it is filled in. The buttons are `[📞 Позвонить]` / `[📞 Qo'ng'iroq qilish]` and `[◀️ К списку]` / `[◀️ Ro'yxatga]`.

## 2. During a call

The instant she presses 📞 a short popup appears at the top — `📞 Звонок начат...` / `📞 Qo'ng'iroq boshlandi...` — then the card switches to:

```
📞 Звонок идёт... Ожидайте ответа

[🔄 Обновить]
```

(`📞 Qo'ng'iroq davom etmoqda... Javobni kuting`). Only the refresh button is shown (see `call-refresh`). The moment the woman picks up, an edit button appears next to it:

```
📞 Звонок идёт... Ожидайте ответа

[🔄 Обновить] [✏️ Изменить]
```

`✏️ Изменить` / `✏️ O'zgartirish` opens the Mini App to edit her details.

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

The two blue ones (no money / all lines busy) are temporary system problems — she is NOT counted as processed and can simply try again. For the others she must pick a status before she can leave the card (see `call-disposition`).

## 4. Errors shown before the call even starts

If the call cannot start at all, the card shows the cause immediately:

| Message RU | 📞 stays? | What it is |
|---|---|---|
| `🛑 Ваш SIP номер не работает` | Yes | Her line problem — see `call-telephony` |
| `🛑 Линия не в сети — проверьте, что в софтфоне выбрана ваша линия и стоит статус «В сети»` | Yes | Softphone not online — see `call-telephony` |
| `⚠️ Проблемы с телефонией, попробуйте через полчаса` | Yes | The calling system is down — see `call-telephony` |
| `⚠️ Номер неверный, обзванивайте следующих` | No | The number in the base is bad; only `[◀️ К списку]` is shown and the woman goes to the trash |

For the first three she can press 📞 again once the cause is fixed. For the bad number she cannot — only the back button remains.

## 5. After she chooses a status

Once she picks a status (see `call-disposition`) the card shows two labelled sections:

```
📞 +998901234567
👤 Мария Иванова

Результат звонка:
📵 Не берёт трубку или недоступен

Выбранный статус:
⏳ Абонент недоступен

[◀️ К списку]
```

The headers are `Результат звонка:` / `Qo'ng'iroq natijasi:` and `Выбранный статус:` / `Tanlangan holat:`. After choosing a status the 📞 button comes back only for "Не поговорили", "Ничего не слышно", "Гудки, не берёт" and "Занято" — for every other status only `[◀️ К списку]` stays. The `✏️ Изменить` button is shown when the woman answered, except for the statuses that send her to the trash.

## 6. "Была в архиве" block

If the woman was in the archive before, the card carries a small line near the top:

- `🗑 Ранее была в архиве` / `🗑 Avval arxivda bo‘lgan`
- with a count: `🗑 Ранее была в архиве (2 раза)` / `🗑 Avval arxivda bo‘lgan (2 marta)`

It expands to show the date and reason of the earlier archiving.

## 7. Popups

Every popup on the card is a small strip across the top of the screen that fades on its own after a few seconds — there is no OK button to press.
