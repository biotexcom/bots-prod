---
name: call-tabs
description: Use when the manager asks about switching between the call, Потенциальные and helper tabs — when the tabs are blue, green or red, why they turn red on a card or while adding a contact, the popups when switching is blocked or the tab is already active, and how they turn blue again.
---

# Switching tabs — 📞 💎 ❓

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

The anchor message carries a row of three tabs:

```
[📞]  [💎]  [❓]
```

`📞` is the call surface, `💎` is Потенциальные, `❓` is the helper.

## Colours

| Colour | Meaning |
|---|---|
| Green | The tab she is on right now |
| Blue | A tab she can switch to |
| Red | A tab that is locked right now |

## When the tabs turn red

The `💎` and `❓` tabs turn **red** while she has a contact card open OR while she is adding a contact. While they are red she cannot leave for those tabs — first she must return to the list.

- Tapping a red tab shows: `Сначала вернитесь на список` / `Avval ro'yxatga qayting`.
- Tapping the tab she is already on shows: `Эта вкладка уже активна` / `Bu tab allaqachon faol`.

## When they turn blue again

`💎` and `❓` go blue again when she presses `◀️ К списку`, cancels adding a contact, saves a new card in the Mini App, or runs `/start`.

## Two layers of protection

The colour is restored on every redraw, so the tabs always show the true state. On top of that there is a hard check: even if the colour somehow slipped, the bot still refuses to switch away from an open card.

## A note on the helper tab

When the helper is temporarily unavailable, tapping `❓` shows the popup `⚠️ Q&A недоступен` / `⚠️ Q&A mavjud emas`.
