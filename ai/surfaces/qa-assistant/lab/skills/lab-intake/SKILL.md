---
name: lab-intake
description: Use when the lab operator (or the owner) asks about uploading analysis RESULT FORMS or an ultrasound VIDEO into a woman's topic — what the short reply under each file means, the Uploading / Checking stages, why a form is accepted / accepted-as-old / rejected (different name, too old, not in her list) / duplicate / not-a-result, why a video is filed into the SPECIFIC ultrasound slot for the region it shows (or asked to be resent when the region is unclear) or rejected as not-an-ultrasound, why a donor's pelvic ultrasound with no antral-follicle count is not counted and asked to be re-sent, how the registration questionnaire is uploaded as several pages, how an ultrasound conclusion and a blood group reach the manager, the progress bar with its N/M counter, when the card closes with "All collected", and what happens when the reader is busy and the file waits.
---

# Uploading analysis results (lab side)

> **!! STRICT RULE !!**
> This document describes ONLY what the lab operator sees in Telegram — the file replies, messages, emojis, progress lines.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

After a woman is marked **🟢 Came** on the board, the lab collects her results inside her **personal topic**. The operator simply drops each result form (a photo or a PDF) into that topic; the bot reads it, files it against her required list, and answers under the file. Everything here is in Uzbek; the lab never sees the medical values — only short status lines. (The board card, the «Came / Did not come» buttons and the personal-topic basics are in the separate **lab-general-board** spec.)

---

## 1. When a file is read — and when it is not

| Where the file is dropped | What happens |
|---|---|
| Her personal topic, AFTER she is marked 🟢 Came | The bot reads it and files it (this whole document) |
| Her personal topic, BEFORE 🟢 Came | A reply «🔴 She has not arrived yet» — mark her Came first, then upload |
| The board topic (the 🧪 Analyses card list) | Nothing — that topic holds only cards |

A **photo**, a **PDF**, or an ultrasound **video** is read. For a video the bot pulls it, builds a montage of a few frames, and checks whether it is an ultrasound. If it is, it files it into the **specific** ultrasound slot(s) for the region(s) the clip shows — pelvis, abdomen, kidneys + bladder, thyroid, breast (one clip may fill several) — exactly like a photo, never a generic "ultrasound". If the frames do not make the region clear, the bot does **not** guess: it asks for a clearer clip (or which region it is) and files nothing until that is clear, so a video is never put in the wrong slot. If it is not an ultrasound at all, it replies «⚠️ Not an ultrasound video» and files nothing. The operator does nothing extra — a video is dropped into the topic the same way as a photo.

---

## 2. The reply under each file — three stages

Every uploaded file gets ONE short reply that updates in place:

```
(1)  ⏳ Uploading…
(2)  🔎 Checking…
(3)  🟢 Accepted
     blood count, hormones
```

- **Uploading** — the bot is fetching the file.
- **Checking** — the bot is reading it.
- **Result** — a **fixed status line** (set by the bot) plus the operator's own one-line note of **what was seen** (e.g. «blood count, hormones»). The medical values are never shown here — they go to the manager elsewhere.

For an ultrasound **video** the first two stages read «Uploading video…» → «Checking ultrasound…», then the same result line (e.g. 🟢 Accepted, or ⚠️ Not an ultrasound video).

You do not press anything. One file in → one reply out.

---

## 3. What the status line can say

The status is the bot's verdict on that one file:

| Status (top line) | Meaning |
|---|---|
| 🟢 Accepted | A valid result for her list; filed (also an accepted ultrasound video) |
| ⚠️ No follicle count | A donor's pelvic ultrasound with no antral-follicle count — the slot stays open, ask the узист to add the count and re-send (see §8a) |
| ⚠️ Not an ultrasound video | A video that is not an ultrasound — nothing filed |
| 🟢 Accepted, older than a week | Only on cards filed before mid-July 2026 — new files never get this status (see §4) |
| 🔁 Duplicate | The same slot already holds a newer form; this one is kept for history, not counted |
| ⛔ Different name | The form's name is not hers — not filed |
| ⛔ Older than 2 weeks | Too old to count — kept for history only |
| ⛔ Not in the list | A real result, but this analysis is not in her required list |
| ⚠️ Not an analysis result | Not a result form (a receipt, a selfie, a random document) |
| ⚠️ Could not read | The photo was too blurry / cropped — send a clearer one |
| ⏳ Waiting to be processed | The reader is busy right now — the file waits and is filed automatically (see §7) |

---

## 4. Freshness — how old a form may be

The bot compares the form's own date with today. Since mid-July 2026 there is ONE cutoff — two weeks (the two weeks leave a margin for holidays):

| Age of the form | Result |
|---|---|
| Up to 2 weeks (14 days) | 🟢 Accepted |
| More than 2 weeks | ⛔ Older than 2 weeks (kept for history, not counted) |

The operator never has to compute this — it is automatic and always the same. The old middle band («Accepted, older than a week» for forms between a week and two months) is gone; that status still shows only on cards filed before the change.

---

## 5. Duplicates — newest wins

If a slot is already filled and a **newer** form for the same analysis arrives, the newer one **replaces** the old (the old stays in history). If the new form is the **same date or older**, the reply is 🔁 Duplicate and nothing changes. So re-sending an older copy never overwrites a fresh result.

One form may also fill **several** slots at once (e.g. one ultrasound photo or video covering several specific ultrasound types) — each gets filed to its own specific slot.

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

## 7. When the reader is busy — the file waits, no action needed

If the reader cannot run at the moment (it is overloaded, or the monthly reading allowance is spent), the file is **not lost**: the reply shows **⏳ Waiting to be processed**, and the bot retries on its own — every minute or so for a short outage, less often if the allowance is spent. When it succeeds, the same reply turns into the real result. The operator does nothing and sees no error.

A heavy ultrasound **video** that cannot be processed right now (the reader is busy, or the frame extraction could not run for a moment) waits the same way — the reply shows **⏳ Waiting to be processed** and the bot retries on its own until it succeeds.

If, after many automatic tries, a file still cannot be read, the team is notified once behind the scenes — the operator is never spammed.

---

## 8. When the list is complete — «Collected»

When every slot in her required list is filled, the bot does a **final check** that each slot is closed by the *right* analysis (no mis-filing) and only then closes the card: the bar fills completely and the state line turns into ✅ All collected with the day collection finished (§"All strings"). It is not a bare count — it is a confirmed completion. After that, the lab's part for her is done. The lab is never told where the analyses go next or what is decided about her — that is handled outside the lab.

---

## 8a. Special forms — the donor ultrasound, the questionnaire, the ultrasound conclusion

A few forms behave a little differently, so the operator knows what to expect:

- **A donor's pelvic ultrasound** must state the **antral-follicle count** — that count is exactly what her donor list needs. If the form has it, the slot fills as usual; if the count is missing, the bot does **not** close the slot and replies **⚠️ No follicle count**. Ask the sonographer to write the count in and re-send the form. This guards against a pelvic ultrasound that looks complete but is missing the one number the donor programme requires.
- **The registration questionnaire** — the paper form filled at the registration desk — is one required item on her list. It is often **several photographed pages**; send them all. Each page is accepted (they are not treated as duplicates of each other), and the item counts as done once at least one page is in.
- **An ultrasound conclusion** (the sonographer's written verdict) and a **blood-group** form are read like any other form. The operator never sees the medical text or the group — as always, those go to the manager (a named ultrasound finding shows up on the manager's card, and a clearly-read blood group fills into her card automatically). The operator only sees the short status line.

---

## 9. Who can do this

Only the lab operator (and the owner) act in the group — the same access as the board. Managers who can see the group are read-only observers. Before a woman is marked 🟢 Came, dropping a file only gets the «🔴 She has not arrived yet» reply.

---

## All strings (RU / UZ)

Every on-screen word lives here once. Body sections above refer to them by emoji + English meaning.

### Stage placeholders

| Meaning | RU | UZ |
|---|---|---|
| Uploading | `⏳ Загружаю` | `⏳ Yuklanmoqda` |
| Checking the file | `🔎 Проверяю` | `🔎 Tekshiryapman` |
| Uploading video | `⏳ Загружаю видео` | `⏳ Video yuklanmoqda` |
| Checking ultrasound | `🔎 Проверяю УЗИ` | `🔎 UZI tekshirilmoqda` |

### Per-file status lines

| Meaning | RU | UZ |
|---|---|---|
| Accepted | `🟢 Принято` | `🟢 Qabul qilindi` |
| No follicle count | `⚠️ Нет подсчёта фолликулов` | `⚠️ Follikulalar soni yo'q — uzistdan qo'shishni so'rang` |
| Accepted, older than a week (old cards only) | `🟢 Принято, старше недели` | `🟢 Qabul qilindi, bir haftadan eski` |
| Different name (rejected) | `⛔ Другое имя` | `⛔ Boshqa ism` |
| Older than 2 weeks (rejected) | `⛔ Старше 2 недель` | `⛔ 2 haftadan eski` |
| Not in the list (rejected) | `⛔ Нет в списке` | `⛔ Ro'yxatda yo'q` |
| Duplicate | `🔁 Дубликат` | `🔁 Dublikat` |
| Not an analysis result | `⚠️ Не результат анализа` | `⚠️ Tahlil natijasi emas` |
| Not an ultrasound video | `⚠️ Это не видео УЗИ` | `⚠️ Bu UZI videosi emas` |
| Could not read | `⚠️ Не удалось прочитать` | `⚠️ O'qib bo'lmadi` |
| Waiting to be processed (queued) | `⏳ Ожидает обработки` | `⏳ Tanishishni kutmoqda` |

### Progress on the card (the sample numbers/day stand for the real ones)

| State | RU | UZ |
|---|---|---|
| Counter under the progress bar | `6 из 11` | `6 / 11` |
| All collected (the day collection finished) | `Всё собрано 30 июля` | `Hammasi yig'ildi 30 iyul` |

### Other messages

| Meaning | RU | UZ |
|---|---|---|
| She has not arrived yet | `🔴 Девушка ещё не пришла` | `🔴 Qiz hali kelmadi` |
