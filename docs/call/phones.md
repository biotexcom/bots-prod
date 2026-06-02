---
name: call-phones
description: Use when the manager asks about the phone block on a card — the order of numbers, the star, the WhatsApp and Telegram icons, the @username line, why the number is plain copyable text, and why only an Uzbek number can be the main one (the bot calls through Uzbek lines and cannot dial a foreign number).
---

# The phone block on a card — phones

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

A woman's numbers are shown as one block at the top of the card — exactly the same block as on the Потенциальные card. It looks like this:

```
📞+998901234567⭐💬📱
   @dilnoza
   +79161234567💬
```

## Order

- The first line starts with 📞 and the **main** number. The main number is always first.
- Any other numbers sit below, indented, **without** 📞.

## The icons after a number

Right after each number come its icons, with no spaces between them, always in this order:

| Icon | RU | UZ |
|---|---|---|
| ⭐ | основной номер (звонит бот) | asosiy raqam (bot qo'ng'iroq qiladi) |
| 💬 | открыть чат WhatsApp | WhatsApp chatini ochish |
| 📱 / @имя | открыть чат Telegram | Telegram chatini ochish |

- `⭐` marks the main number — the one the bot calls. Only an Uzbek number (starts with `+998`) can be the main one.
- `💬` opens the WhatsApp chat with that number (clickable, via wa.me).
- `📱` opens the Telegram chat with that number (clickable, via t.me).

If a number has a Telegram username, a clickable `@username` is shown on its own line just below the number. The 📱 icon stays on the number line; both 📱 and the `@username` open the same Telegram chat. If a number has neither WhatsApp nor Telegram, it simply has no icon.

## The number itself

The number is plain text shown with a leading `+`, so the manager can select and copy it, and Telegram automatically offers "Copy / Add". Only an Uzbek number can be the main one and only the main number is what the bot dials.

## Why only an Uzbek number can be the main one

The bot calls through Uzbek phone lines, and those lines can only ring Uzbek mobile numbers — the bot physically cannot dial a foreign number. Since the bot only ever dials the **main** number (the one marked with ⭐), the main one has to be an Uzbek `+998` number. A foreign number can still live on the card as a contact for WhatsApp or Telegram (💬 / 📱) — it just cannot be the one the bot calls.
