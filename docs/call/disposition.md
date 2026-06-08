---
name: call-disposition
description: Use when the manager asks what the buttons after a call do and what happens to the woman next — wants the program, thinking, not interested, man, did not talk, no audio, no answer, busy, switched off, unavailable, blocked, number does not exist, wrong number — including when she comes back, when she goes to Потенциальные, and when she goes to the trash. Also covers the WHY behind these rules: why a status is required, what "hot" and "warm" mean, why the call button stays for some results but not others, why the waiting times differ (1 / 3 / 30 days), why a hand-added woman skips the call list, and why the "была в архиве" history is shown.
---

# After the call — the status buttons

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

After every finished call the trainee **must** pick a status. The `◀️ К списку` / `◀️ Ro'yxatga` button is hidden until she does. After a call where the woman answered she sees 6 buttons; after a call that did not get through she sees 7.

**Why a status is required.** The status is how the bot learns what to do with the woman next — keep her in the call list, move her to Потенциальные, or send her to the trash. Until it is picked, the call is unsorted, so the bot hides the way out (`◀️ К списку` / `◀️ Ro'yxatga`) to make sure no call is ever left hanging without an outcome.

**Choosing the status is what marks her "done".** A woman only counts as finished — and her button on the list takes its colour — once a status is picked. The colour updates right away: green if she answered and was kept, red if the status sends her to the trash or marks her as not reached. A woman who was called but has no status yet stays **blue** and stays in the list, so she is never lost (see `call-batch-list`).

**Calling her again replaces her status.** Four statuses keep 📞 on the card (`🔁 Не поговорили` / `🔁 Gaplashmadik`, `🔇 Ничего не слышно` / `🔇 Hech narsa eshitilmaydi`, `🔔 Гудки, не берёт` / `🔔 Javob bermayapti`, `☎️ Занято` / `☎️ Band`). If the trainee taps 📞 and calls such a woman again, then once the new call finishes she sees the status buttons again — her previous status is dropped and she picks a fresh one based on the new call. Until she picks the new status the woman is "not done" again (**blue**, still in the list), exactly as after a first call. This is why a re-called woman is never stuck on an already-chosen status with no way to change it.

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

## The three roads after a call

Every finished call sends the woman down one of three paths:
- **Into Потенциальные** — the two "interested" results (`🟢 Хочет в программу` / `🟢 Dasturga xohlaydi`, `💬 Интересно, думает` / `💬 Qiziqarli, o'ylayapti`): a promising candidate, kept and still assigned to the trainee.
- **Back into the call list on a timer** — the "not reached" results (no answer, busy, switched off, unavailable, blocked, and the two "couldn't talk" ones): she was simply not reached, so the bot offers her again later.
- **Into the trash** — `👎 Не интересно` / `👎 Qiziq emas`, `👨 Мужчина` / `👨 Erkak`, `🚫 Номер не существует` / `🚫 Raqam mavjud emas`, `❌ Неправильно набранный номер` / `❌ Noto'g'ri raqam`: she is not a candidate at all, so she is removed completely.

How the trash differs from the archive: the **trash** is for someone who was never a fit — the wrong person, or a dead/wrong number. The **archive** is the history of someone who *was* a candidate in Потенциальные but did not work out; her record is kept and later shows up as the "была в архиве" block on a future card. A **timer return** is neither — it just means the call did not connect this time.

## What "hot" and "warm" mean

These are how ready a candidate is, once she moves to Потенциальные:
- **Hot** — `🟢 Хочет в программу` / `🟢 Dasturga xohlaydi`: she said yes, she wants in. The most promising lead, to be handled first.
- **Warm** — `💬 Интересно, думает` / `💬 Qiziqarli, o'ylayapti`: she is interested but still thinking. Worth following up, but less urgent than a hot one.

Both stay assigned to the same trainee who called her, so the person who built the contact keeps working it.

## Why the call button stays for some results but not others

`📞` comes back for `🔁 Не поговорили` / `🔁 Gaplashmadik`, `🔇 Ничего не слышно` / `🔇 Hech narsa eshitilmaydi`, `🔔 Гудки, не берёт` / `🔔 Javob bermayapti` and `☎️ Занято` / `☎️ Band` because in all of these the woman is simply by her phone right now and just didn't connect — an immediate second try often works. For `📴 Абонент выключен` / `📴 Abonent o'chirilgan`, `⏳ Абонент недоступен` / `⏳ Abonent mavjud emas` and `🔒 Номер заблокирован` / `🔒 Raqam bloklangan` the phone itself is off, out of range or blocked, so trying again this second is pointless; the bot drops `📞` and instead brings her back automatically on her timer.

## Why the waiting times differ (about 1 / 3 / 30 days)

The harder the reason looks, the longer the pause before she returns to the list:
- **About 1 day** — `🔁 Не поговорили` / `🔁 Gaplashmadik`, `🔇 Ничего не слышно` / `🔇 Hech narsa eshitilmaydi`: just a small glitch on the line, so the bot offers her again as soon as the next day.
- **About 3 days** — `🔔 Гудки, не берёт` / `🔔 Javob bermayapti`, `☎️ Занято` / `☎️ Band`, `📴 Абонент выключен` / `📴 Abonent o'chirilgan`, `⏳ Абонент недоступен` / `⏳ Abonent mavjud emas`: she was unreachable for an ordinary reason, so the bot gives it a few days before trying again.
- **About 30 days** — `🔒 Номер заблокирован` / `🔒 Raqam bloklangan`: the number is closed off, so there is no point pestering it often — it waits a long time.

## When she keeps not answering

Even if the same woman gives "Гудки, не берёт", "Занято", "Абонент выключен" or "Абонент недоступен" many times in a row, she keeps coming back to the call list on the usual timer (about 3 days for these results). A run of missed calls does **not** take her out of the rotation for any longer — only "Хочет в программу" / "Интересно, думает" (she moves to Потенциальные) or "Номер не существует" / "Неправильно набранный номер" (she goes to the trash) remove her from the call queue.

## System errors — no status buttons

When the result is a system problem (`🛑 Деньги закончились, пополните баланс` / `🛑 Pul tugadi, balansni to'ldiring` or `⚠️ Все линии заняты, попробуйте позже` / `⚠️ Barcha liniyalar band, keyinroq urinib ko'ring`) there are no status buttons at all — only 📞 and `◀️ К списку` / `◀️ Ro'yxatga`, because nothing happened to the woman (see `call-calling`).

## A woman added by hand

A woman the trainee added herself (with `➕`) is never given a status here — she goes straight into Потенциальные and is never placed in the call queue (see `call-add-contact`).

**Why she skips the call list.** The call list is the "cold" base that came from the import — people nobody has spoken to yet. When a trainee adds a woman by hand, she is already a known, interested contact (for example someone recommended to her), not a cold number. So there is no reason to queue her for a first cold call — she enters Потенциальные straight away as a candidate the trainee is already working.

## If saving fails

For "Хочет в программу" / "Интересно, думает" the move is done in one safe step. If something goes wrong, she sees a popup with an OK button:

- `Что-то пошло не так, попробуйте позже. Менеджер уведомлён.`
- `Nimadir xato ketdi, keyinroq urinib ko'ring. Menejerga xabar berildi.`

Nothing is half-saved — she simply tries again.

## "Была в архиве" block

If the woman was in the archive before, the card carries `🗑 Ранее была в архиве` / `🗑 Avval arxivda bo‘lgan` (with a count, e.g. `🗑 Ранее была в архиве (2 раза)`), which expands to the date and reason (see `call-calling`).

**Why it is shown.** It is her history — this woman has already been through the calling before and was set aside (she did not fit, declined, or was the wrong profile). Seeing this, with the date and the reason, lets the trainee know the contact is not new, recall what happened last time, and avoid blindly repeating the same pitch.
