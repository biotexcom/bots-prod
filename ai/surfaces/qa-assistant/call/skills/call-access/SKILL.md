---
name: call-access
description: Use when the manager asks why the bot does not reply to her typed messages, why it says to use the buttons, when she may type versus tap, why a double-tap does nothing, or what she sees when her access is turned off — the use-the-buttons message, the send-as-text message, and the no-access and access-turned-off messages.
---

# Access and what you can send

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

The call surface works in a private chat with the bot. It is driven by **buttons** — she taps, she does not type. There is exactly one place where she types.

## When she may type and when she may not

- **Everywhere except adding a contact** — typing does nothing useful. If she sends any text, the bot answers with the 👆 "use the menu buttons" message (§"All strings"), then removes BOTH her message and that reply after a few seconds, leaving the screen clean. She should use the buttons instead.
- **While adding a contact** (after she pressed ➕ Add contact and the bot asks for a phone) — here only **text** is accepted. If she sends a photo, sticker, voice or anything that is not text, the bot answers with the ✍️ "send it as text, please" message (§"All strings"), and again both messages disappear after a few seconds while the phone prompt stays (see `call-add-contact`).

Commands like `/start` always go through — they are never blocked.

## Double-taps

If she taps the same button several times very fast, only the first tap counts — the extra taps are ignored, so nothing happens twice.

## When the bot does not let her in

- If she has **no access** at all, tapping or writing shows the "you have no access" message (§"All strings") once (then the bot stays silent so it does not spam her).
- If her access was **turned off**, she sees the "your access is turned off" message (§"All strings") once. After that the bot no longer responds until access is restored.

## A contact that is no longer there

If she taps a contact button (a numbered button, or a `📣` ad badge) for a woman who has already left the list (for example one she sent to the trash), the bot shows the small "contact deleted or not found" popup (string in `call-batch-list`). The woman simply disappears with the next list (see `call-batch-list`).

## All strings (RU / UZ)

**Messages**

| RU | UZ |
|---|---|
| `👆 Используйте кнопки меню` | `👆 Menyu tugmalaridan foydalaning` |
| `✍️ Отправь текстом, пожалуйста` | `✍️ Iltimos, matn yuboring` |
| `У вас нет доступа` | `Sizda ruxsat yo'q` |
| `Ваш доступ отключён` | `Sizning ruxsatingiz bekor qilingan` |
