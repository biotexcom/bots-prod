---
name: call-obzvon-guide
description: Use for the big picture of the call tab — what the daily calling job is, the cycle of phoning assigned women, the two on-screen messages (the pinned tab anchor and the working message), and what /start does. Start here when the question is general rather than about one specific button or screen.
---

# 📞 Calling — the guide

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

## What the calling job is

Calling is the trainee's daily job of phoning women who are assigned to her. The bot hands her a batch of up to 10 women. For each one she opens the card, presses the call button, listens to what happens, and picks a result. Depending on the result the woman moves on — into the Potential pipeline, back into the calling queue on a timer, or into the trash.

Only women who can actually be called are handed out: a woman must have at least one Uzbek number. The bot calls through Uzbek lines and cannot dial a foreign number, so a woman with only foreign numbers never appears in a batch. This does NOT move her into the Potential pipeline on its own — she is simply not called and not handed out; she reaches the Potential pipeline only when someone adds her by hand through the ➕ Add contact button (see `call-phones`, `call-add-contact`).

## Two messages on screen

The calling surface is always **two separate messages**:

- A pinned **anchor** message — the three-line menu with the tab row underneath it (menu lines RU / UZ in §"All strings"):

```
☰
📞 Calling
💎 Potential profiles
❓ Assistant

[📞]  [💎]  [❓]
```

The tabs live on the anchor (see `call-tabs`). The anchor stays put.

- A separate **working** message that shows either the call list or a contact card. It is edited in place — the same message changes its content as she moves around; a new message is not sent for each step.

## The daily cycle

Open the list → press a contact (a numbered button, or `📣` for a fresh ad lead) → the card opens → press 📞 → wait → read the result → pick a status → back to the list → next woman. When all 10 in the batch are done, 🔄 New list brings the next 10.

## What `/start` does

`/start` cleans up the screen: it removes the old messages and drops a fresh anchor plus a fresh copy of the **current** list at the bottom of the chat. It does **not** change who is in the list — the same women, in the same order, with the same colours, and even a woman who was called but has no outcome yet stays. If there is no list yet (a brand-new trainee, or after a full reset), `/start` brings the first one. The path is the same for a brand-new trainee and for a returning one. `/start` always returns her to a clean view (see `call-batch-list`).

## Where to read more

- `call-telephony` — how a call physically goes out, the softphone and line, and the line errors.
- `call-batch-list` — the call list, the numbered contact buttons (and the `📣` ad badge), the single 🔄 New list button, and `/start`.
- `call-calling` — the contact card across its screens and every call result.
- `call-refresh` — the refresh button during a call.
- `call-disposition` — the buttons after a call and what happens to each woman next.
- `call-add-contact` — adding a woman by hand with the plus button.
- `call-tabs` — switching tabs and the colour/lock rules.
- `call-phones` — the phone block on the card.
- `call-access` — why the bot tells her to use the buttons, when she may type, and what no-access looks like.

## All strings (RU / UZ)

**The anchor menu** (three lines under the `☰` symbol, which carries no language)

| RU | UZ |
|---|---|
| `📞 Обзвон` | `📞 Qo'ng'iroqlar` |
| `💎 Потенциальные анкеты` | `💎 Potensial anketalar` |
| `❓ Помощник` | `❓ Yordamchi` |
