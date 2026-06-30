---
name: call-phones
description: Use when the manager asks about the phone block on a card — the order of numbers, the star, the WhatsApp and Telegram icons, the @username line, why the number is plain copyable text, and why the star always ends up on an Uzbek number (the bot calls through Uzbek lines and cannot dial a foreign number; a woman with no Uzbek number cannot be called).
---

# The phone block on a card — phones

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

A woman's numbers are shown as one block at the top of the card — exactly the same block as on the Potential card. It looks like this:

```
📞+998901234567⭐💬📣
   @dilnoza
   +79161234567💬
```

## Order

- The first line starts with 📞 and the **main** number. The main number is always first.
- Any other numbers sit below, indented, **without** 📞.

## The icons after a number

Right after each number come its icons, with no spaces between them, always in this order:

| Icon | Meaning |
|---|---|
| ⭐ | the main number — the one the bot calls |
| 💬 | opens the WhatsApp chat with that number |
| 📣 / `@username` | opens the Telegram chat with that number |

- `⭐` marks the main number — the one the bot calls. Whenever the woman has an Uzbek number, the ⭐ always sits on an Uzbek one (the bot moves it there on save). If she has no Uzbek number at all, no ⭐ is shown.
- `💬` opens the WhatsApp chat with that number (clickable, via wa.me).
- `📣` opens the Telegram chat with that number (clickable, via t.me). It is the same icon the call list uses for a Telegram ad lead — one icon per channel, meaning both "reachable on Telegram" here and "came from a Telegram ad" on the list (`💬` is WhatsApp the same way).

If a number has a Telegram username, a clickable `@username` is shown on its own line just below the number. The 📣 icon stays on the number line; both 📣 and the `@username` open the same Telegram chat. If a number has neither WhatsApp nor Telegram, it simply has no icon.

## The number itself

The number is plain text shown with a leading `+`, so the manager can select and copy it, and Telegram automatically offers "Copy / Add". Only the main number is what the bot dials, and the bot only ever dials an Uzbek number.

## Why the star always ends up on an Uzbek number

The bot calls through Uzbek phone lines, and those lines can only ring Uzbek numbers — the bot physically cannot dial a foreign number. Any Uzbek number works: both mobile and city/regional (landline) numbers are dialable. Since the bot only ever dials the **main** number (the one marked with ⭐), the ⭐ must sit on an Uzbek `+998` number.

On the editing form the manager may mark **any** number as the main one — the form no longer blocks a foreign choice. On save the bot then fixes it for her: if the woman has any Uzbek number, the ⭐ ends up on an Uzbek one (her own Uzbek choice is kept if she marked one). A foreign number can still live on the card as a contact for WhatsApp or Telegram (💬 / 📣) — it just cannot be the one the bot calls.

If **all** her numbers are foreign, the woman is still kept as a contact, but she cannot be called: no ⭐ is shown, she never appears in the call list, and pressing 📞 on her card answers with a popup (see `call-calling`). She is not in the Potential pipeline automatically either — she only gets there if someone adds her by hand through the ➕ Add contact button (see `call-add-contact`).
