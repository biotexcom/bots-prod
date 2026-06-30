---
name: call-refresh
description: Use when the manager asks about the refresh button during a call — when it appears, what each tap does (too soon, still ringing, telephony error, result found, call lost), and why a stuck card recovers with one tap.
---

# The refresh button — 🔄 Refresh

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

## When it appears

The 🔄 Refresh button (label in §"All strings") exists **only** while a call is in progress — the card that shows the 📞 "call in progress" text (see `call-calling`). It is there in case the result does not arrive on its own (a network hiccup), so she can check by hand. It disappears the moment the result is in.

## What a tap does

| Situation | What she sees | What happens |
|---|---|---|
| Pressed too soon (within ~5 seconds of calling) | the 📞 "wait, the call is still going" popup (§"All strings") | Nothing yet — wait a moment |
| The call is still ringing | the 📞 "the call is still going" popup (§"All strings") | The card stays as is |
| The calling system did not answer | the ⚠️ "telephony-side error, try in a minute" popup (§"All strings") | Try again in a minute |
| A result is found (or was already recorded) | no popup | The card redraws with the result |
| The call got lost (nothing recorded at all) | no popup | The card returns to its before-call look so she can call again |

## The safety net

Sometimes the result is already recorded but the screen froze before it could redraw. In that case one tap on 🔄 immediately shows the result — she never has to do anything more than press the button once.

## All strings (RU / UZ)

**Button**

| RU | UZ |
|---|---|
| `🔄 Обновить` | `🔄 Yangilash` |

**Popups**

| RU | UZ |
|---|---|
| `📞 Подождите, звонок ещё идёт` | `📞 Kuting, qo'ng'iroq davom etmoqda` |
| `📞 Звонок ещё идёт` | `📞 Qo'ng'iroq hali davom etmoqda` |
| `⚠️ Ошибка на стороне телефонии, попробуйте через минуту` | `⚠️ Telefoniya xatosi, bir daqiqadan so'ng urinib ko'ring` |
