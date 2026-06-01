---
name: call-disposition
description: Use when the manager asks what the buttons after a call do and what happens to the woman next — wants the program, thinking, not interested, man, did not talk, no audio, no answer, busy, switched off, unavailable, blocked, number does not exist, wrong number — including when she comes back, when she goes to Потенциальные, and when she goes to the trash.
---

# After the call — the status buttons

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

After every finished call the trainee **must** pick a status. The `◀️ К списку` button is hidden until she does. After a call where the woman answered she sees 6 buttons; after a call that did not get through she sees 7.

## What each button does

| Button RU / UZ | What happens to the woman |
|---|---|
| `🟢 Хочет в программу` / `🟢 Dasturga xohlaydi` | Goes to Потенциальные as a "hot" candidate, stays assigned to this trainee |
| `💬 Интересно, думает` / `💬 Qiziqarli, o'ylayapti` | Goes to Потенциальные as a "warm" candidate, stays assigned to this trainee |
| `👎 Не интересно` / `👎 Qiziq emas` | Goes to the trash |
| `👨 Мужчина` / `👨 Erkak` | Goes to the trash |
| `🔁 Не поговорили` / `🔁 Gaplashmadik` | Comes back in about 1 day; 📞 stays |
| `🔇 Ничего не слышно` / `🔇 Hech narsa eshitilmaydi` | Comes back in about 1 day; 📞 stays |
| `🔔 Гудки, не берёт` / `🔔 Javob bermayapti` | Comes back in about 3 days; 📞 stays |
| `☎️ Занято` / `☎️ Band` | Comes back in about 3 days; 📞 stays |
| `📴 Абонент выключен` / `📴 Abonent o'chirilgan` | Comes back in about 3 days |
| `⏳ Абонент недоступен` / `⏳ Abonent mavjud emas` | Comes back in about 3 days |
| `🔒 Номер заблокирован` / `🔒 Raqam bloklangan` | Comes back in about 30 days |
| `🚫 Номер не существует` / `🚫 Raqam mavjud emas` | Goes to the trash |
| `❌ Неправильно набранный номер` / `❌ Noto'g'ri raqam` | Goes to the trash |

The first two ("Хочет в программу", "Интересно, думает") plus "Не поговорили", "Ничего не слышно", "Гудки, не берёт", "Занято" are the 6 shown after she answered. The "not reached" set adds the rest.

## When she keeps not answering

Even if the same woman gives "Гудки, не берёт", "Занято", "Абонент выключен" or "Абонент недоступен" many times in a row, she keeps coming back to the call list on the usual timer (about 3 days for these results). A run of missed calls does **not** take her out of the rotation for any longer — only "Хочет в программу" / "Интересно, думает" (she moves to Потенциальные) or "Номер не существует" / "Неправильно набранный номер" (she goes to the trash) remove her from the call queue.

## System errors — no status buttons

When the result is a system problem (`🛑 Деньги закончились, пополните баланс` or `⚠️ Все линии заняты, попробуйте позже`) there are no status buttons at all — only 📞 and `◀️ К списку`, because nothing happened to the woman (see `call-calling`).

## A woman added by hand

A woman the trainee added herself (with `➕`) is never given a status here — she goes straight into Потенциальные and is never placed in the call queue (see `call-add-contact`).

## If saving fails

For "Хочет в программу" / "Интересно, думает" the move is done in one safe step. If something goes wrong, she sees a popup with an OK button:

- `Что-то пошло не так, попробуйте позже. Менеджер уведомлён.`
- `Nimadir xato ketdi, keyinroq urinib ko'ring. Menejerga xabar berildi.`

Nothing is half-saved — she simply tries again.

## "Была в архиве" block

If the woman was in the archive before, the card carries `🗑 Ранее была в архиве` / `🗑 Avval arxivda bo‘lgan` (with a count, e.g. `🗑 Ранее была в архиве (2 раза)`), which expands to the date and reason (see `call-calling`).
