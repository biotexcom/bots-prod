---
name: lab-general-board
description: Use when the lab operator (or the owner) asks about the analyses board — the card that appears for every woman sent to the lab, its progress bar and counter, the day written in the state line, the "came" / "did not come" confirm, a cancelled visit, opening her personal topic, jumping back to her card, what happens on a no-show, why a rescheduled visit keeps the same card, why topics are never deleted any more, why the same conversation appears in two groups in two languages, and who is allowed to press the buttons.
---

# Analyses board (lab side)

> **!! STRICT RULE !!**
> This document describes ONLY what the lab operator sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

The lab has TWO private Telegram groups with topics — one in Uzbek, one in Russian — and they are the same room said twice. Everything written in one appears in the other, translated, under the same name, in the same place. The lab staff work in the Uzbek one; the managers and doctors read the Russian one. Nobody has to choose which group to write in, and nobody has to ask what was said in the other.

In each group one permanent main topic — 🧪 Analyses (label in §"All strings") — is the **board**: a card appears there for every woman the clinic sends for analyses, and it appears in BOTH groups, each in that group's language. The operator confirms whether she came, and every woman also gets her own personal topic — again in both groups. Her topic is where people talk about her; the main topic is where the cards live. All the buttons are blue, except the two green links that jump between her card and her topic.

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
- ❌ Yes, did not come → the card becomes the final **❌ Did not come** card. Her personal topic is left alone — its title takes the ❌ mark and everything written in it stays readable.
- Whichever way it ends, BOTH groups are repainted: the operator presses once, in his own language, and the Russian card changes at the same moment.

---

## 4. The 📂 Topic button — her personal topic

📂 Topic opens the woman's own topic inside the lab group. Her topic is created the **moment she is sent** — the 📂 Topic button is a live green jump-link straight away, so a tap opens her topic instantly (no waiting). Her passport photo is pinned at the top, on a card identical to the board one — same lines, same three folded groups — carrying one green link, 🗂 Card, which jumps BACK to her card on the board where the arrival buttons are. The two links are a pair: 📂 Topic goes down into her room, 🗂 Card comes back up. If the topic could not be created for some reason, the button falls back to a blue press-to-open — the first press creates it as before.

Nothing removes her topic any more (see §6). If somebody deletes it by hand, the next message about her **rebuilds it from scratch** — the same passport photo is re-posted — so nothing is ever lost. Pressing 📂 Topic twice quickly, or two operators pressing at the same time, still results in a single topic.

A file dropped into a personal topic is always read, whether or not she has been marked ✅ Came yet. There is no 🔴 refusal any more: a file that arrives early used to be rejected and lost, so now the bot takes it and asks the lab, in words, whether she has arrived. Files are filed into her checklist — the file replies and statuses have their own description outside this document.

---

## 5. No-show

When the operator confirms ❌ Yes, did not come:

- the card turns into the final ❌ Did not come card;
- her personal topic stays exactly where it is — nothing is deleted;
- the card keeps **no buttons at all** — a final card (no-show or cancelled) is never pressed again.

A no-show card is never revived. If the woman comes another day, the clinic sends her again and a fresh card appears. A ❌ Cancelled card (the clinic called the visit off) closes the same way: final, no bar, no buttons.

**A moved visit is the one exception.** When a manager moves her to another day, nothing closes and nothing new appears: the SAME card and the SAME topic stay, the state line shows the new day, and the ✅ Came / ❌ Did not come buttons come back. It is the same woman and the same round — only the day moved — so everything already written about her stays where the operator left it.

---

## 6. Topics are never deleted

Her personal topic stays for good. It used to be cleaned up automatically after a few quiet hours, and that was a mistake worth naming: the topic is not scratch paper, it IS the conversation — the questions, the answers, the forms. A room somebody may still need to read is not rubbish.

So nothing disappears on a timer any more. A closed round keeps its topic, with a mark in the title saying how it ended, and the operator can scroll back to it whenever the clinic asks what happened.

If somebody DELETES a topic by hand, it is not lost either: the next message about her rebuilds it from her passport, exactly as before.

---

## 7. Who can be in the rooms

Four kinds of people belong to a lab's pair of rooms: this lab's **operators**, the **managers** and the owner, the **doctors** and the **nurses**. Anyone on that list can write in either room and read everything; nobody else can do either.

- Somebody who is not on the list and presses a board button gets a small 🔴 "no access" popup (§"All strings") and nothing happens. A message they write is removed the same way.
- The main topic is a shared workplace, not a noticeboard: the operator, the managers and the doctors all talk there, and what is written in one group appears in the other, translated.
- The two arrival buttons are the **operator's press alone**. Everybody else sees them on the card and gets the 🔴 "only the laborant presses this" popup (§"All strings") — only the person standing in the laboratory knows whether she walked in.

Everyone joins by a link the bot approves: the link itself lets nobody in. When somebody follows it, the bot checks whether they belong to this lab's people and either lets them in — with their role written beside their name — or refuses. That is why the link can be passed around freely.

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
| Topic (green link on her card → her topic) | `📂 Топик` | `📂 Mavzu` |
| Card (green link in her topic → her card) | `🗂 Карточка` | `🗂 Kartochka` |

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

### Access hints (shared group guard)

| Meaning | RU | UZ |
|---|---|---|
| No access | `🔴 У вас нет доступа` | `🔴 Sizda ruxsat yo'q` |
| Only the laborant presses this | `🔴 Эту кнопку нажимает только лаборант` | `🔴 Bu tugmani faqat laborant bosadi` |
| Topic opened (toast after 📂) | `Топик открыт` | `Mavzu ochildi` |
| File unavailable (rebuild) | `⚠️ файл недоступен / fayl mavjud emas` | `⚠️ файл недоступен / fayl mavjud emas` |
