---
name: lab-general-board
description: Use when the lab operator (or the owner) asks about the analyses board — the card that appears for every woman sent to the lab, the "came" / "did not come" confirm, the checklist toggle, opening her personal topic, what happens on a no-show, the 12-hour topic cleanup, and who is allowed to press the buttons.
---

# Analyses board (lab side)

> **!! STRICT RULE !!**
> This document describes ONLY what the lab operator sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

The lab is a private Telegram group with topics. One permanent main topic — 🧪 Analyses (label in §"All strings") — is the **board**: a card appears there for every woman the clinic sends for analyses. The operator confirms whether she came, and opens a personal topic for her when needed. Nothing else lives in that main topic: any message a person writes there is deleted at once, with a short reminder to write in the woman's own topic instead. A manager's question always arrives in HER topic — and that topic exists only after she has been sent to the lab. Everything on the board is in Uzbek; the buttons are blue.

---

## 1. The board card — three states

Each card is a passport photo with a one-line caption and a row of buttons. The caption uses the program glyph 🤰, the round date, and a short status. The three states:

```
🤰 · 📅 12 June · ⏳ Waiting
[📋 List]
[✅ Came]   [❌ Did not come]
```

```
🤰 · ✅ Came · ⏳ waiting for results · 12 June
[📋 List]   [📂 Topic]
```

```
🤰 · ❌ Did not come · 12 June
[📂 Topic]
```

- **State 1 — Waiting.** She has been sent but has not arrived yet. Three buttons: 📋 List, ✅ Came, ❌ Did not come.
- **State 2 — Came, waiting for results.** She arrived; the lab is collecting her analyses. Two buttons: 📋 List and 📂 Topic.
- **State 3 — Did not come (final).** She never arrived. The 📂 Topic button stays ONLY if a personal topic had already been opened for her (so her earlier history can be reopened); otherwise the card has no buttons. This card is final — a later visit appears as a brand-new card.

The button labels (📋 List, ✅ Came, …) and the caption words (⏳ Waiting, ✅ Came · ⏳ waiting for results, ❌ Did not come) are listed in §"All strings".

---

## 2. The 📋 List button — the program checklist

📋 List shows the analyses this woman's program requires, as a plain checklist under the caption. Pressing it swaps the label to 📋 Hide and reveals the list; pressing 📋 Hide removes it again. Nothing is saved — it is just a view toggle, the same on the board card and inside her topic.

There are three programs, with different checklists:

| Program | Checklist length |
|---|---|
| Surrogate | the full surrogate panel |
| Surrogate + donor | the surrogate panel plus the donor-only items |
| Donor | the short donor panel |

In this version every checklist item is shown plain (no green ticks yet — marking collected analyses comes later). Each item is a square ⬜ followed by the analysis name.

---

## 3. Came / Did not come — always a confirm

✅ Came and ❌ Did not come never act on the first press. Pressing one only swaps the button row in place (the caption and photo stay the same), and asks to confirm:

```
[✅ Yes, came]   [◀ No]
```

```
[❌ Yes, did not come]   [◀ No]
```

- ◀ No restores the original action row (📋 List + ✅ Came + ❌ Did not come). Nothing is saved.
- ✅ Yes, came → the card becomes **State 2** (Came, waiting for results). If a personal topic was already open for her, its title updates to show she arrived.
- ❌ Yes, did not come → the card becomes **State 3** (final). If a personal topic was open, it is **deleted immediately**.

During the confirm there is no 📋 List button.

---

## 4. The 📂 Topic button — her personal topic

📂 Topic opens the woman's own topic inside the lab group. Her topic is created the **moment she is sent** — the 📂 Topic button is a live green jump-link straight away, so a tap opens her topic instantly (no waiting). Her passport photo is pinned at the top, with the same caption as the board card and its own 📋 List button; that pinned card opens with its checklist **collapsed** (press 📋 List to reveal it). If the topic could not be created for some reason, the button falls back to a blue press-to-open — the first press creates it as before.

If the topic was cleaned up earlier (see §6) and the operator presses 📂 Topic again, the bot **rebuilds it from scratch** — the same passport photo is re-posted — so nothing is ever lost. Pressing 📂 Topic twice quickly, or two operators pressing at the same time, still results in a single topic.

If a file is dropped into a personal topic **before** the woman has been marked as ✅ Came, the bot replies with the 🔴 "she has not arrived yet" message (§"All strings"). Reading and checking real documents is part of a later version; for now the board only tracks came / did not come and keeps the topic.

---

## 5. No-show

When the operator confirms ❌ Yes, did not come:

- the card turns into the final ❌ Did not come card;
- if a personal topic existed, it is deleted right away;
- the 📂 Topic button remains only when a topic had been opened, so her earlier history can still be rebuilt and viewed.

A no-show card is never revived. If the woman comes another day, the clinic sends her again and a fresh card appears.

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
| List (show) | `📋 Список` | `📋 Ro'yxat` |
| Hide (the list) | `📋 Скрыть` | `📋 Yashirish` |
| Came | `✅ Пришла` | `✅ Keldi` |
| Did not come | `❌ Не пришла` | `❌ Kelmadi` |
| Yes, came | `✅ Да, пришла` | `✅ Ha, keldi` |
| Yes, did not come | `❌ Да, не пришла` | `❌ Ha, kelmadi` |
| No (back out of confirm) | `◀ Нет` | `◀ Yo'q` |
| Topic | `📂 Топик` | `📂 Mavzu` |
| Open topic (jump button) | `📂 Открыть топик →` | `📂 Mavzuni ochish →` |

### Captions and messages

| Meaning | RU | UZ |
|---|---|---|
| Board topic name | `🧪 Анализы` | `🧪 Tahlillar` |
| Waiting (state 1 tail) | `⏳ Ждём` | `⏳ Kutyapmiz` |
| Came, waiting for results (state 2) | `✅ Пришла · ⏳ ждём результаты` | `✅ Keldi · ⏳ natijani kutyapmiz` |
| Did not come (state 3) | `❌ Не пришла` | `❌ Kelmadi` |
| She has not arrived yet | `🔴 Девушка ещё не пришла` | `🔴 Qiz hali kelmadi` |
| Jump-message text | `📂 Топик готов` | `📂 Mavzu tayyor` |

### Access hints (shared group guard)

| Meaning | RU | UZ |
|---|---|---|
| No access | `🔴 У вас нет доступа` | `🔴 Sizda ruxsat yo'q` |
| Use the buttons | `Пользуйтесь кнопками 👇` | `Tugmalardan foydalaning 👇` |
| File unavailable (rebuild) | `⚠️ файл недоступен / fayl mavjud emas` | `⚠️ файл недоступен / fayl mavjud emas` |
