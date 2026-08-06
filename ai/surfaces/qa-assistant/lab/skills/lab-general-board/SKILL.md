---
name: lab-general-board
description: Use when the lab operator (or the owner) asks about the analyses board — the card that appears for every woman sent to the lab, its progress bar and counter, the day written in the state line, the "came" / "did not come" confirm, a cancelled visit, the checklist toggle, opening her personal topic, what happens on a no-show, the 12-hour topic cleanup, and who is allowed to press the buttons.
---

# Analyses board (lab side)

> **!! STRICT RULE !!**
> This document describes ONLY what the lab operator sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

The lab is a private Telegram group with topics. One permanent main topic — 🧪 Analyses (label in §"All strings") — is the **board**: a card appears there for every woman the clinic sends for analyses. The operator confirms whether she came, and opens a personal topic for her when needed. Nothing else lives in that main topic: any message a person writes there is deleted at once, with a short reminder to write in the woman's own topic instead. A manager's question always arrives in HER topic — and that topic exists only after she has been sent to the lab. Everything on the board is in Uzbek; the buttons are blue.

---

## 1. The board card — three zones, five states

Each card is a passport photo with a caption in three short zones, read top to bottom:

1. **Who** — the program glyph and her name in bold: 🤰 Surname I.
2. **How far along** — one state line with the day of the fact written inside it. Once she has arrived, a progress bar of her collected analyses sits above this line, with a counter such as 12 / 35 right under the bar.
3. **Whose** — the manager this woman belongs to.

The five states of the middle zone:

```
🤰 Surname I.
Waiting 25 July
Manager: Aziza
▸ Analyses
▸ Ultrasound
▸ Questionnaire
[📂 Topic]
[✅ Came]   [❌ Did not come]
```

```
🤰 Surname I.
🟩🟩🟩⬜⬜⬜⬜⬜  12 / 35
Came 27 July
Manager: Aziza
▸ Analyses
▸ Ultrasound
▸ Questionnaire
[📂 Topic]
```

```
🤰 Surname I.
🟩🟩🟩🟩🟩🟩🟩🟩  35 / 35
All collected 30 July
Manager: Aziza
▸ Analyses
▸ Ultrasound
▸ Questionnaire
[📂 Topic]
```

```
🤰 Surname I.
❌ Did not come 25 July
Manager: Aziza
```

```
🤰 Surname I.
❌ Cancelled 26 July
Manager: Aziza
```

- **Waiting.** She has been sent but has not arrived. Buttons: 📂 Topic, ✅ Came, ❌ Did not come.
- **Came.** She arrived; the analyses are being collected. The bar and its counter grow as slots fill. Button: 📂 Topic.
- **All collected.** Every analysis in her list is in — the bar is full. Button: 📂 Topic.
- **Did not come (final).** She never arrived. No bar, and **no buttons at all** — a final card is never pressed again. A later visit appears as a brand-new card.
- **Cancelled (final).** The clinic called the visit off. Same shape as a no-show card: no bar, no buttons.

**The day in the line is always the day of the FACT, never the day a button was pressed:** ⏳ Waiting shows the day she is expected, ✅ Came the day she actually came, ✅ All collected the day collection finished, ❌ Did not come the missed appointment day, ❌ Cancelled the day of the decision. The exact wording of every state line is in §"All strings".

---

## 2. The checklist — three groups inside the card

The analyses this woman's program requires are **part of the card itself**, as three folded groups under the manager line: Analyses, Ultrasound, Questionnaire. Tapping a group's title opens it; tapping again folds it. There is no button to press — the folding happens in Telegram, on the phone doing the tapping, so two operators can have different groups open on the same card at the same time and neither disturbs the other.

A group with nothing in it for this program is simply not shown. The titles carry no numbers: the count that matters is the progress bar and its counter above (see §1), and repeating "3 of 7 left" in every title only added noise.

There are three programs, with different checklists:

| Program | Checklist length |
|---|---|
| Surrogate | the full surrogate panel |
| Surrogate + donor | the surrogate panel plus the donor-only items |
| Donor | the short donor panel |

Inside an open group every analysis is a line with a **real checkbox** — ticked once that analysis is collected, empty while it is missing. Because the checklist travels with the card, a card that arrives while a group is folded still carries everything: nothing has to be fetched, and no press can lose it.

---

## 3. Came / Did not come — always a confirm

✅ Came and ❌ Did not come never act on the first press. Pressing one only swaps the button row in place (the caption and photo stay the same), and asks to confirm:

```
[✅ Yes, came]   [◀ No]
```

```
[❌ Yes, did not come]   [◀ No]
```

- ◀ No restores the original action row (📂 Topic + ✅ Came + ❌ Did not come). Nothing is saved.
- ✅ Yes, came → the card becomes the **Came** card (§1). If a personal topic was already open for her, its title updates to show she arrived.
- ❌ Yes, did not come → the card becomes the final **❌ Did not come** card. If a personal topic was open, it is **deleted immediately**.

---

## 4. The 📂 Topic button — her personal topic

📂 Topic opens the woman's own topic inside the lab group. Her topic is created the **moment she is sent** — the 📂 Topic button is a live green jump-link straight away, so a tap opens her topic instantly (no waiting). Her passport photo is pinned at the top, on a card identical to the board one — same lines, same three folded groups — and with **no buttons at all**: she is already inside her topic, so there is nowhere left to jump. If the topic could not be created for some reason, the button falls back to a blue press-to-open — the first press creates it as before.

If the topic was cleaned up earlier (see §6) and the operator presses 📂 Topic again, the bot **rebuilds it from scratch** — the same passport photo is re-posted — so nothing is ever lost. Pressing 📂 Topic twice quickly, or two operators pressing at the same time, still results in a single topic.

If a file is dropped into a personal topic **before** the woman has been marked as ✅ Came, the bot replies with the 🔴 "she has not arrived yet" message (§"All strings"). Once she has arrived, files dropped into her topic are read and filed into her checklist — the file replies and statuses have their own description outside this document.

---

## 5. No-show

When the operator confirms ❌ Yes, did not come:

- the card turns into the final ❌ Did not come card;
- if a personal topic existed, it is deleted right away;
- the card keeps **no buttons at all** — a final card (no-show or cancelled) is never pressed again.

A no-show card is never revived. If the woman comes another day, the clinic sends her again and a fresh card appears. A ❌ Cancelled card (the clinic called the visit off) closes the same way: final, no bar, no buttons.

---

## 6. Automatic topic cleanup (12 hours)

Personal topics are temporary. A topic that has had no activity for **12 hours** is deleted automatically to keep the group tidy. Because the board always rebuilds a topic from the passport on demand, a deleted topic is never a problem — the next 📂 Topic press brings it back exactly as before. A no-show topic is deleted at once (see §5), not after 12 hours.

The operator does not need to do anything for cleanup — it runs on its own.

---

## 7. Who can use the board

Only the **lab operator** for this lab (and the owner) can press buttons or send anything in the group. Everyone else is read-only:

- A non-operator who presses a board button gets a small 🔴 "no access" popup (§"All strings") and nothing happens.
- The board topic is for bot cards only: any text typed there is deleted, with a short hint that disappears by itself — for the operator the 👇 "use the buttons" hint, for an outsider the 🔴 "no access" hint.

All active managers are added to the group as silent observers; they can read but never type or press.

---

## All strings (RU / UZ)

Every on-screen word lives here once. Body sections above refer to them by emoji + English meaning.

### Buttons

| Meaning | RU | UZ |
|---|---|---|
| Came | `✅ Пришла` | `✅ Keldi` |
| Did not come | `❌ Не пришла` | `❌ Kelmadi` |
| Yes, came | `✅ Да, пришла` | `✅ Ha, keldi` |
| Yes, did not come | `❌ Да, не пришла` | `❌ Ha, kelmadi` |
| No (back out of confirm) | `◀ Нет` | `◀ Yo'q` |
| Topic | `📂 Топик` | `📂 Mavzu` |

### Checklist group titles

| Meaning | RU | UZ |
|---|---|---|
| Analyses | `Анализы` | `Tahlillar` |
| Ultrasound | `УЗИ` | `UZI` |
| Questionnaire | `Анкета` | `Anketa` |

### State lines (the sample day stands for the real day of the fact)

| Meaning | RU | UZ |
|---|---|---|
| Waiting (the expected day) | `Ждём 25 июля` | `25 iyul kutyapmiz` |
| Came (the day she came) | `Пришла 27 июля` | `27 iyul keldi` |
| All collected (the day collection finished) | `Всё собрано 30 июля` | `Hammasi yig'ildi 30 iyul` |
| Did not come (the missed day) | `❌ Не пришла 25 июля` | `❌ Kelmadi 25 iyul` |
| Cancelled (the decision day) | `❌ Отменено 26 июля` | `❌ Bekor qilindi 26 iyul` |
| Counter under the progress bar | `12 из 35` | `12 / 35` |

### Other messages

| Meaning | RU | UZ |
|---|---|---|
| Board topic name | `🧪 Анализы` | `🧪 Tahlillar` |
| She has not arrived yet | `🔴 Девушка ещё не пришла` | `🔴 Qiz hali kelmadi` |

### Access hints (shared group guard)

| Meaning | RU | UZ |
|---|---|---|
| No access | `🔴 У вас нет доступа` | `🔴 Sizda ruxsat yo'q` |
| Use the buttons | `Пользуйтесь кнопками 👇` | `Tugmalardan foydalaning 👇` |
| File unavailable (rebuild) | `⚠️ файл недоступен / fayl mavjud emas` | `⚠️ файл недоступен / fayl mavjud emas` |
