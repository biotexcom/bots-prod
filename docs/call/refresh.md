---
name: call-refresh
description: Use when the manager asks about the refresh button during a call — when it appears, what each tap does (too soon, still ringing, telephony error, result found, call lost), and why a stuck card recovers with one tap.
---

# The refresh button — 🔄 Обновить

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

## When it appears

`🔄 Обновить` / `🔄 Yangilash` exists **only** while a call is in progress — the card that shows `📞 Звонок идёт... Ожидайте ответа`. It is there in case the result does not arrive on its own (a network hiccup), so she can check by hand. It disappears the moment the result is in.

## What a tap does

| Situation | What she sees | What happens |
|---|---|---|
| Pressed too soon (within ~5 seconds of calling) | `📞 Подождите, звонок ещё идёт` / `📞 Kuting, qo'ng'iroq davom etmoqda` | Nothing yet — wait a moment |
| The call is still ringing | `📞 Звонок ещё идёт` / `📞 Qo'ng'iroq hali davom etmoqda` | The card stays as is |
| The calling system did not answer | `⚠️ Ошибка на стороне телефонии, попробуйте через минуту` / `⚠️ Telefoniya xatosi, bir daqiqadan so'ng urinib ko'ring` | Try again in a minute |
| A result is found (or was already recorded) | no popup | The card redraws with the result |
| The call got lost (nothing recorded at all) | no popup | The card returns to its before-call look so she can call again |

## The safety net

Sometimes the result is already recorded but the screen froze before it could redraw. In that case one tap on 🔄 immediately shows the result — she never has to do anything more than press the button once.
