---
name: call-disposition
description: 'Use when the manager asks what the buttons after a call do and what happens to the woman next — wants the program, thinking, not interested, man, did not talk, no audio, not reached (the merged ringing / busy / switched off / unavailable button), blocked, number does not exist, wrong number — including when she comes back, when she goes to the Potential pipeline, and when she goes to the trash. Also covers the confirmation step (why tapping a status now asks Yes / No before it is applied, and the "to trash" confirm), why there are only four "not reached" buttons now, the WHY behind these rules: why a status is required, what "hot" and "warm" mean, why the call button stays for some results but not others, why the waiting times differ (1 / 3 / 30 days), why a hand-added woman skips the call list, and why the "was in archive" history is shown.'
---

# After the call — the status buttons

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

After every finished call the manager **must** pick a status. The ◀️ Back to list button (label in `call-calling`) is hidden until she does. Above the buttons the bot shows a bold line saying what happened — 📞 Not reached — choose a reason, or ✅ Got through (N sec). After a call where the woman answered she sees 6 buttons; after a call that did not get through she sees 4. The buttons sit one per row; every status label (RU / UZ) is in §"All strings".

- **After she answered (6):** 🟢 Wants the program, 💬 Interested thinking, 👎 Not interested, 👨 A man, 🔁 Did not talk, 🔇 No audio.
- **After she was not reached (4):** 📵 Not reached, 🔒 Number blocked, 🚫 Number does not exist, ❌ Wrongly dialled number.

**Why only 4 "not reached" buttons now.** The old list had separate buttons for ringing, busy, switched off and unavailable — but on the line the manager cannot really tell these apart (the carrier prompts blur together), and they all led to the same outcome anyway (the woman comes back on the same timer). So they are merged into one honest button, 📵 Not reached. Fewer, clearer choices, same result.

**Why a status is required.** The status is how the bot learns what to do with the woman next — keep her in the call list, move her to the Potential pipeline, or send her to the trash. Until it is picked, the call is unsorted, so the bot hides the way out (◀️ Back to list) to make sure no call is ever left hanging without an outcome.

## Every status now asks for confirmation

Tapping a status button no longer applies it straight away. Instead the bot shows a short question — the chosen status in quotes with a question mark, for example «📵 Not reached»? — with two blue buttons under it: ✅ Yes and ◀ No. For the three statuses that delete the woman (👎 Not interested, 👨 A man, 🚫 Number does not exist, ❌ Wrongly dialled number) the yes-button reads 🗑 Yes, to trash instead, so it is obvious the next tap removes her. Only after ✅ Yes is the status actually applied; ◀ No brings back the status buttons and nothing is changed.

**Why the confirmation.** A single mis-tap used to instantly send a live woman to the trash with no undo. Now every outcome — and especially the ones that delete her — takes a deliberate second tap, so an accidental touch costs nothing. The question survives the screen refreshing or the bot restarting: if the manager steps away mid-confirmation and comes back, the same question is still there.

**Choosing the status is what marks her "done".** A woman only counts as finished — and her button on the list takes its colour — once a status is picked. The colour updates right away: green if she answered and was kept, red if the status sends her to the trash or marks her as not reached. A woman who was called but has no status yet stays **blue** and stays in the list, so she is never lost (see `call-batch-list`).

**Calling her again replaces her status.** Three statuses keep 📞 on the card: 🔁 Did not talk, 🔇 No audio, 📵 Not reached. If the manager taps 📞 and calls such a woman again, then once the new call finishes she sees the status buttons again — her previous status is dropped and she picks a fresh one based on the new call. Until she picks the new status the woman is "not done" again (**blue**, still in the list), exactly as after a first call. This is why a re-called woman is never stuck on an already-chosen status with no way to change it.

## What each button does

| Button | What happens to the woman |
|---|---|
| 🟢 Wants the program | Goes to the Potential pipeline as a "hot" candidate, stays assigned to this manager |
| 💬 Interested, thinking | Goes to the Potential pipeline as a "warm" candidate, stays assigned to this manager |
| 👎 Not interested | Goes to the trash |
| 👨 A man | Goes to the trash |
| 🔁 Did not talk | Comes back in about 1 day; 📞 stays |
| 🔇 No audio | Comes back in about 1 day; 📞 stays |
| 📵 Not reached | Comes back in about 3 days; 📞 stays |
| 🔒 Number blocked | Comes back in about 30 days |
| 🚫 Number does not exist | Goes to the trash |
| ❌ Wrongly dialled number | Goes to the trash |

## The three roads after a call

Every finished call sends the woman down one of three paths:
- **Into the Potential pipeline** — the two "interested" statuses (🟢 Wants the program, 💬 Interested thinking): a promising candidate, kept and still assigned to the manager.
- **Back into the call list on a timer** — the "not reached" status (📵 Not reached) and 🔒 Number blocked, plus the two "couldn't talk" ones (did not talk, no audio): she was simply not reached, so the bot offers her again later.
- **Into the trash** — 👎 Not interested, 👨 A man, 🚫 Number does not exist, ❌ Wrongly dialled number: she is not a candidate at all, so she is removed completely.

How the trash differs from the archive: the **trash** is for someone who was never a fit — the wrong person, or a dead/wrong number. The **archive** is the history of someone who *was* a candidate in the Potential pipeline but did not work out; her record is kept and later shows up as the "was in archive" block on a future card. A **timer return** is neither — it just means the call did not connect this time.

## What "hot" and "warm" mean

These are how ready a candidate is, once she moves to the Potential pipeline:
- **Hot** — 🟢 Wants the program: she said yes, she wants in. The most promising lead, to be handled first.
- **Warm** — 💬 Interested, thinking: she is interested but still thinking. Worth following up, but less urgent than a hot one.

Both stay assigned to the same manager who called her, so the person who built the contact keeps working it.

## Why the call button stays for some results but not others

📞 comes back for 🔁 Did not talk, 🔇 No audio and 📵 Not reached because in all of these the woman is simply by her phone right now and just didn't connect — an immediate second try often works. For 🔒 Number blocked the number is blocked, so trying again this second is pointless; the bot drops 📞 and instead brings her back automatically on her timer.

## Why the waiting times differ (about 1 / 3 / 30 days)

The harder the reason looks, the longer the pause before she returns to the list:
- **About 1 day** — 🔁 Did not talk, 🔇 No audio: just a small glitch on the line, so the bot offers her again as soon as the next day.
- **About 3 days** — 📵 Not reached: she was unreachable for an ordinary reason (no pick-up, busy, switched off — all one button now), so the bot gives it a few days before trying again.
- **About 30 days** — 🔒 Number blocked: the number is closed off, so there is no point pestering it often — it waits a long time.

## When she keeps not answering

Even if the same woman comes up as 📵 Not reached many times in a row, she keeps coming back to the call list on the usual timer (about 3 days). A run of missed calls does **not** take her out of the rotation for any longer — only the two "interested" statuses (she moves to the Potential pipeline) or the dead-number/trash statuses (she goes to the trash) remove her from the call queue.

## System errors — no status buttons

When the result is a system problem (the 🛑 "out of money" or ⚠️ "all lines busy" results — texts in `call-calling`) there are no status buttons at all — only 📞 and ◀️ Back to list, because nothing happened to the woman (see `call-calling`).

## A woman added by hand

A woman the manager added herself (with ➕) is never given a status here — she goes straight into the Potential pipeline and is never placed in the call queue (see `call-add-contact`).

**Why she skips the call list.** The call list is the "cold" base that came from the import — people nobody has spoken to yet. When a manager adds a woman by hand, she is already a known, interested contact (for example someone recommended to her), not a cold number. So there is no reason to queue her for a first cold call — she enters the Potential pipeline straight away as a candidate the manager is already working.

## If saving fails

For the two "interested" statuses the move is done in one safe step. If something goes wrong, she sees the "something went wrong, try later" popup with an OK button (§"All strings"). Nothing is half-saved — she simply tries again.

## The "was in archive" block

If the woman was in the archive before, the card carries the 🗑 "was in archive earlier" line (with a count when more than once), which expands to the date and reason (formats in `call-calling`).

**Why it is shown.** It is her history — this woman has already been through the calling before and was set aside (she did not fit, declined, or was the wrong profile). Seeing this, with the date and the reason, lets the manager know the contact is not new, recall what happened last time, and avoid blindly repeating the same pitch.

## All strings (RU / UZ)

**Status buttons**

| RU | UZ |
|---|---|
| `🟢 Хочет в программу` | `🟢 Dasturga xohlaydi` |
| `💬 Интересно, думает` | `💬 Qiziqarli, o'ylayapti` |
| `👎 Не интересно` | `👎 Qiziq emas` |
| `👨 Мужчина` | `👨 Erkak` |
| `🔁 Не поговорили` | `🔁 Gaplashmadik` |
| `🔇 Ничего не слышно` | `🔇 Hech narsa eshitilmaydi` |
| `📵 Не дозвонилась` | `📵 Bog'lana olmadi` |
| `🔒 Номер заблокирован` | `🔒 Raqam bloklangan` |
| `🚫 Номер не существует` | `🚫 Raqam mavjud emas` |
| `❌ Неправильно набранный номер` | `❌ Noto'g'ri raqam` |

**Confirm buttons**

| RU | UZ |
|---|---|
| `✅ Да` | `✅ Ha` |
| `🗑 Да, в корзину` | `🗑 Ha, savatga` |
| `◀ Нет` | `◀ Yo'q` |

**State headers (above the buttons)**

| RU | UZ |
|---|---|
| `📞 Не дозвонилась — выберите причину` | `📞 Bog'lana olmadi — sababni tanlang` |
| `✅ Дозвонилась ({sec} сек)` | `✅ Javob berdi ({sek} sek)` |

The confirmation question repeats the chosen status label between `«…»` followed by `?` — for example `«📵 Не дозвонилась»?` / `«📵 Bog'lana olmadi»?`.

**Popups**

| RU | UZ |
|---|---|
| `Что-то пошло не так, попробуйте позже. Менеджер уведомлён.` | `Nimadir xato ketdi, keyinroq urinib ko'ring. Menejerga xabar berildi.` |
