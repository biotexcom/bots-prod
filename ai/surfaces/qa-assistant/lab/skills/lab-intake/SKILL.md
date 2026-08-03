---
name: lab-intake
description: Use when the lab operator (or the owner) asks about uploading analysis RESULT FORMS or an ultrasound VIDEO into a woman's topic — why a correctly filed form gets NO reply at all and the progress bar is the confirmation, when a file DOES get a reply and what each one means (different name, too old, not in her list, duplicate, not a result, could not read, another woman's file, too large for this mode), why a file can be uploaded BEFORE she is marked Came, why an ultrasound video always fills the one ultrasound-video item rather than a specific region, why a donor's pelvic ultrasound with no antral-follicle count is not counted and asked to be re-sent, how the registration questionnaire is uploaded as several pages, how an ultrasound conclusion and a blood group reach the manager, the progress bar with its N/M counter, when the card closes with "All collected", and what happens when a file cannot be read after several tries.
---

# Uploading analysis results (lab side)

> **!! STRICT RULE !!**
> This document describes ONLY what the lab operator sees in Telegram — the file replies, messages, emojis, progress lines.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

The lab collects a woman's results inside her **personal topic**. The operator simply drops each result form (a photo or a PDF) into that topic; the bot reads it and files it against her required list. **A file that lands correctly gets no reply — the progress bar on her card moving up is the confirmation.** A reply appears only when something is wrong with that file, so every message in the topic is worth reading. Everything here is in Uzbek; the lab never sees the medical values — only short status lines. (The board card, the «Came / Did not come» buttons and the personal-topic basics are in the separate **lab-general-board** spec.)

---

## 1. When a file is read — and when it is not

| Where the file is dropped | What happens |
|---|---|
| Her personal topic, at ANY time | The bot reads it and files it (this whole document) |
| The board topic (the 🧪 Analyses card list) | Nothing — that topic holds only cards |

**Arrival is no longer a gate.** A form can be uploaded before she is marked 🟢 Came and it is filed normally. This matches how the lab actually works — the papers are taken first and the button is pressed when there is a moment. Nothing is refused and nothing has to be re-sent afterwards.

A **photo**, a **PDF**, or an ultrasound **video** is read. A video that is an ultrasound recording always fills the woman's **one ultrasound-video item**, whatever region the clip shows — it is never filed into a region item, because the region items are filled by their own paper protocols. If the clip is not an ultrasound at all, the reply is «⚠️ Not an ultrasound video» and nothing is filed. The operator does nothing extra — a video is dropped into the topic the same way as a photo.

---

## 2. The reply under each file — only when something is wrong

A file that is accepted and filed produces **no message at all**. On a list of thirty-odd items a «done» line under every good photo was pure noise, and it buried the two or three replies that actually needed reading. The progress bar on her card is the confirmation that the file landed.

When a file is NOT filed, it gets exactly **one** reply, attached to the file itself:

```
⛔ Different name
analysis form · Karimova D. · blood count, hormones
```

- The **first line** is the bot's verdict — a fixed phrase, always one of the list in §3.
- The **second line** is what the bot saw on the paper: the kind of document, the name printed on it, the analyses named on it. It is there so the operator can tell at a glance WHICH file is being talked about, without opening it. The medical values are never shown — those go to the manager elsewhere.

One file in → at most one message out, and silence means it worked. You do not press anything.

---

## 3. What the status line can say

The status is the bot's verdict on that one file:

| Status (top line) | Meaning |
|---|---|
| *(no message)* | The form was valid and filed — the progress bar moved. This is the normal case |
| ⚠️ No follicle count | A donor's pelvic ultrasound with no antral-follicle count — the item stays open, ask the sonographer to add the count and re-send (see §8a) |
| ⚠️ Not an ultrasound video | A video that is not an ultrasound — nothing filed |
| 🔁 Duplicate | The same item already holds a newer form; this one is kept for history, not counted |
| ⛔ Different name | The name on the form is not hers — not filed |
| ⛔ Another woman's file | These exact bytes are already filed for a DIFFERENT woman; her name is shown in the line — not filed |
| ⛔ Older than 2 weeks | Too old to count — kept for history only |
| ⛔ Not in the list | A real result, but this analysis is not in her required list |
| ⚠️ Not an analysis result | Not a result form (a receipt, a selfie, a random document) |
| ⚠️ Could not read | The photo was too blurry / cropped — send a clearer one |
| ⚠️ Too large for this mode | The file is too big for the way this bot is currently connected — send a smaller one (a shorter clip, or a photo instead of a full video). Re-sending the same file will not help |
| ⚠️ Could not process — send again | Everything was retried and it still did not go through. This is the ONE message about a failure, and it means what it says: send the file again |

---

## 4. Freshness — how old a form may be

The bot compares the form's own date with today. There is ONE cutoff — two weeks (which leaves a margin for holidays):

| Age of the form | Result |
|---|---|
| Up to 2 weeks (14 days) | Filed — no message |
| More than 2 weeks | ⛔ Older than 2 weeks (kept for history, not counted) |

A form with no printed date at all is accepted — it just never displaces a dated one. The operator never has to compute any of this; it is automatic and always the same.

---

## 5. Duplicates — newest wins

If a slot is already filled and a **newer** form for the same analysis arrives, the newer one **replaces** the old (the old stays in history). If the new form is the **same date or older**, the reply is 🔁 Duplicate and nothing changes. So re-sending an older copy never overwrites a fresh result.

One form may also fill **several** items at once when it prints several analyses (a single sheet with a blood count and hormones on it) — each named analysis is filed to its own item.

---

## 6. The progress bar (her card in the topic + the board card)

While results are coming in, the card shows a progress bar with a counter under it, above the state line:

```
🤰 Surname I.
🟩🟩🟩⬜⬜⬜⬜⬜  6 / 11     ← some slots filled, more to go
Came 27 July
Manager: Aziza
```

The bar always has eight cells; the counter under it carries the exact numbers, straight from her required list — `N` filled out of `M` total. The same card appears on the board and pinned in her topic, so the board shows progress at a glance without opening the topic.

---

## 7. When something goes wrong behind the scenes — the file waits, silently

If the file cannot be processed at the moment (the reading service is busy or briefly unavailable, a download stalls), the file is **not lost** and the operator is **not told**: the bot retries on its own — every minute or so for a short outage, less often for a longer one. When it succeeds, the file is filed as normal. A retry that is going to succeed is not news, so it stays quiet.

The operator hears about it in exactly one case: when all the automatic tries are used up and the file still did not go through. Then a single «⚠️ Could not process — send again» appears under it, and that is the instruction — send the file again. The team is notified once behind the scenes at the same time.

This is why a missing reply is not something to worry about: either the file was filed (the bar moved), or it is still being retried and will speak up only if it truly fails.

---

## 8. When the list is complete — «Collected»

When every item in her required list is filled, the bot closes the card by itself: the bar fills completely and the state line turns into ✅ All collected with the day collection finished (§"All strings"). Nothing has to be pressed or confirmed. After that, the lab's part for her is done. The lab is never told where the analyses go next or what is decided about her — that is handled outside the lab.

---

## 8a. Special forms — the donor ultrasound, the questionnaire, the ultrasound conclusion

A few forms behave a little differently, so the operator knows what to expect:

- **A donor's pelvic ultrasound** must state the **antral-follicle count** — that count is exactly what her donor list needs. If the form has it, the slot fills as usual; if the count is missing, the bot does **not** close the slot and replies **⚠️ No follicle count**. Ask the sonographer to write the count in and re-send the form. This guards against a pelvic ultrasound that looks complete but is missing the one number the donor programme requires.
- **The registration questionnaire** — the paper form filled at the registration desk — is one required item on her list. It is often **several photographed pages**; send them all. Each page is accepted (they are not treated as duplicates of each other), and the item counts as done once at least one page is in.
- **An ultrasound conclusion** (the sonographer's written verdict) and a **blood-group** form are read like any other form. The operator never sees the medical text or the group — as always, those go to the manager (a named ultrasound finding shows up on the manager's card, and a clearly-read blood group fills into her card automatically). The operator only sees the short status line.

---

## 9. Who can do this

Only the lab operator (and the owner) act in the group — the same access as the board. Managers who can see the group are read-only observers. There is no timing restriction: a file may be dropped into her topic before or after she is marked 🟢 Came.

---

## All strings (RU / UZ)

Every on-screen word lives here once. Body sections above refer to them by emoji + English meaning.

### Per-file status lines

Shown only when a file was NOT filed — an accepted file produces no message.

| Meaning | RU | UZ |
|---|---|---|
| No follicle count | `⚠️ Нет подсчёта фолликулов` | `⚠️ Follikulalar soni yo'q — uzistdan qo'shishni so'rang` |
| Different name (rejected) | `⛔ Другое имя` | `⛔ Boshqa ism` |
| Another woman's file (rejected; her name follows) | `⛔ Файл другой девушки` | `⛔ Boshqa qizning fayli` |
| Older than 2 weeks (rejected) | `⛔ Старше 2 недель` | `⛔ 2 haftadan eski` |
| Not in the list (rejected) | `⛔ Нет в списке` | `⛔ Ro'yxatda yo'q` |
| Duplicate | `🔁 Дубликат` | `🔁 Dublikat` |
| Not an analysis result | `⚠️ Не результат анализа` | `⚠️ Tahlil natijasi emas` |
| Not an ultrasound video | `⚠️ Это не видео УЗИ` | `⚠️ Bu UZI videosi emas` |
| Could not read | `⚠️ Не удалось прочитать` | `⚠️ O'qib bo'lmadi` |

### One-off notices

| Meaning | RU | UZ |
|---|---|---|
| Too large for this mode | `⚠️ Файл слишком большой для этого режима — пришлите файл поменьше` | `⚠️ Fayl bu rejim uchun juda katta — kichikroq fayl yuboring` |
| Could not process — send again | `⚠️ Не удалось обработать — пришлите этот файл ещё раз` | `⚠️ Yuklab bo'lmadi — shu faylni qayta yuboring` |

### Progress on the card (the sample numbers/day stand for the real ones)

| State | RU | UZ |
|---|---|---|
| Counter under the progress bar | `6 из 11` | `6 / 11` |
| All collected (the day collection finished) | `Всё собрано 30 июля` | `Hammasi yig'ildi 30 iyul` |
