---
name: call-telephony
description: Use when the manager asks how a call physically goes out, what a softphone or line is, why she must be online to call, or what the line errors mean — your SIP number does not work, the line is not online, problems with telephony — and how to fix them.
---

# How a call goes out — telephony

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

## How a call physically happens

Each trainee has her **own phone line** inside the calling system, with her own login and password. Calls go out through a **softphone** — the small dialer that runs in the browser. Before she can call she must:

1. Open the softphone.
2. Sign in to **her own** line.
3. Set the status to online — the softphone names this status with the word quoted inside the 🛑 "line is not online" message below.

If the softphone is closed or her status is not online, nothing dials. When everything is ready, pressing 📞 on a card rings from **her** line to the woman's number, and she hears the ringing in her headset.

## Line errors and how to fix them

These appear on the card the moment she presses 📞, when the call cannot even start:

| Message RU | Message UZ | What it means / what to do |
|---|---|---|
| `🛑 Ваш SIP номер не работает` | `🛑 Sizning SIP raqamingiz ishlamayapti` | Her line is missing or was not found. She cannot fix this herself — tell the person who sets up the lines. |
| `🛑 Линия не в сети — проверьте, что в софтфоне выбрана ваша линия и стоит статус «В сети»` | `🛑 Liniya tarmoqda yo'q — softfonda o'z liniyangiz tanlangani va «Tarmoqda» holati turganini tekshiring` | The softphone is not online. Open it, pick her own line, and set the online status. |
| `⚠️ Проблемы с телефонией, попробуйте через полчаса` | `⚠️ Telefoniya muammosi, yarim soatdan keyin urinib ko'ring` | The whole calling system is down. Nothing she can do — wait about half an hour and try again. |

For all three the call button stays, so she can retry once the cause is fixed.

## "The call got lost"

If her status is not online, or the softphone is not properly signed in, a call can ring and then quietly vanish. The fix is the same — re-check that the softphone is online with her line selected. If the card looks stuck, one tap on 🔄 Refresh recovers it (see `call-refresh`).

## What she hears on the line — a cheat-sheet

She classifies many calls by ear, from the operator voice prompt. Use this to map the sound to the meaning, then `call-disposition` tells her which button to press:

| What she hears | What it means |
|---|---|
| Long rings then silence | Nobody picks up |
| Short rings / "the subscriber is busy" | The line is busy |
| "the subscriber's device is switched off or out of range" | Phone is off OR no signal |
| "the subscriber is temporarily unavailable" | Bad reception, roaming |
| "the dialled number does not exist" | The number is not in the network |
| "the number was dialled incorrectly" | Format error — sometimes roaming |
| "the subscriber is not registered in the network" | The SIM is not in use |
| "service is suspended" | No money / blocked |
| "the subscriber is temporarily blocked" | Large negative balance |

Note: the texts shown **after** a finished call (got through, busy, no answer, and so on) live in `call-calling`.
