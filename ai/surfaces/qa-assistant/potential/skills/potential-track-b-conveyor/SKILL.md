---
name: potential-track-b-conveyor
description: Use when the manager asks why a girl was "sent to the doctor" automatically, what the blue 🥼 "waiting for the conclusion" line on the card means, why she cannot be closed while waiting for the doctor, how the collected analyses reach the doctor without a manual step, what happens when the doctor gives his verdict, why the 🥼 line turned green 🟢 or red 🔴 by itself, or where the doctor's treatment plan is.
---

# Track B — the automatic conveyor to the doctor (blue 🥼 waiting line)

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis,
> popups. NO code, NO variable names, NO database columns, NO programming terms.

## What the manager sees

When a girl's analyses are **fully collected** at the lab, the bot AUTOMATICALLY sends
her whole set — all her results and her questionnaire — to the right doctor. The
manager does NOTHING: there is no "send to doctor" button, it just happens.

Her card then shows a blue 🥼 line:
```
🔵 🥼 28 May · waiting for the conclusion
```
Once a day has passed it counts the days: `🔵 🥼 28 May · waiting for the conclusion 2 days`.
For a **surrogate + donor** girl this first line is the first doctor 🥼; the donor part is
the second doctor and shows the double `🔵 🥼🥼 …` line. The line stays blue until the
doctor gives his verdict, then it turns green 🟢 (fits) or red 🔴 (does not).

**The why:** the manager sees at a glance that the girl already reached the doctor and is
now waiting on him — nothing is forgotten, and no manual step can be missed.

## Closing is blocked while waiting

While the blue 🥼 line is showing, the manager **cannot close** her analyses stage — the
attempt is refused with a message: «waiting for the 1st (or 2nd) doctor's conclusion — you
can close her only after his verdict».

**The why:** closing her now would erase a girl who is actively in front of the doctor. The
answer waits for his real decision instead of throwing her away early.

## When the doctor decides — the line closes itself

The doctor gives his verdict inside his own group; the manager is not in that conversation
and does not have to ask for anything. The moment he confirms it, the card updates on its
own: the blue 🥼 line loses the waiting text and becomes a plain closed line with the date —
```
🟢 🥼 12 June
```
🟢 green means the doctor accepted her — either she fits as she is, or she fits and he
prescribed treatment alongside, or he wants her treated first and re-checked. 🔴 red means
he refused her. Nothing else appears on the line for now: no plan text, no reason text.
The waiting is simply over, and the analyses stage can be closed again.

**The why:** the manager's job is to know WHERE the girl stands, not to relay medicine. One
glance at the colour says whether she is still in the program. The doctor's own words —
his reason and his treatment plan — are recorded in full on his side and come to the card
in a later step of the pipeline; nothing is lost in the meantime.

If the doctor changes his mind later, his newest verdict wins and the line simply repaints
itself — the manager never has to reconcile two answers.

## All strings (RU / UZ)

### Card-line tails
| RU | UZ |
|---|---|
| `ждём заключение` | `xulosani kutyapmiz` |
| `ждём заключение N дн.` | `xulosani kutyapmiz N kun` |

### Close refusal
| RU | UZ |
|---|---|
| `⛔ Ждём заключение 1-го врача — закрыть можно после его вердикта.` | `1-shifokor xulosasini kutyapmiz — yopish undan keyin mumkin.` |
| `⛔ Ждём заключение 2-го врача — закрыть можно после его вердикта.` | `2-shifokor xulosasini kutyapmiz — yopish undan keyin mumkin.` |
