---
name: call-tabs
description: Use when the manager asks about switching between the call, Potential and helper tabs — when the tabs are blue, green or red, why they turn red on a card or while adding a contact (so an unfinished call or contact is never abandoned half-done), the popups when switching is blocked or the tab is already active, how they turn blue again, and why the tabs stay usable even when the whole call list is locked red.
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

`📞` is the call surface, `💎` is the Potential pipeline, `❓` is the helper.

## Colours

| Colour | Meaning |
|---|---|
| Green | The tab she is on right now |
| Blue | A tab she can switch to |
| Red | A tab that is locked right now |

## When the tabs turn red

The `💎` and `❓` tabs turn **red** while she has a contact card open OR while she is adding a contact. While they are red she cannot leave for those tabs — first she must return to the list.

- Tapping a red tab shows the "return to the list first" popup (§"All strings").
- Tapping the tab she is already on shows the "this tab is already active" popup (§"All strings").

**Why the tabs lock here.** An open card is unfinished business — a call may be in progress or a result may still be waiting for its status (a card always makes her pick a status before she can leave it, see `call-disposition`). If she could jump to another tab mid-card, that call would be left unsorted. Locking the tabs forces her to close the card cleanly first, so nothing is ever abandoned half-done. The same applies while adding a contact — the half-typed contact must be finished or cancelled first.

## When they turn blue again

`💎` and `❓` go blue again when she presses ◀️ Back to list (label in `call-calling`), cancels adding a contact, saves a new card in the Mini App, or runs `/start`.

## Two layers of protection

The colour is restored on every redraw, so the tabs always show the true state. On top of that there is a hard check: even if the colour somehow slipped, the bot still refuses to switch away from an open card.

## The tabs stay usable even when the call list is locked red

There is a separate lock that turns the **whole call list red** when the trainee's Potential pipeline is not in order (see `call-batch-list`). That lock colours the **call content** — the contact buttons, ➕ Add contact and 🔄 New list — **not the tabs**. The tab row stays usable on purpose: a locked trainee must be able to tap `💎` and go to the Potential pipeline to fix things. So a red call list with usable tabs is normal — switch to `💎`, give every woman a forward step, and switch back: the call list repaints to its true colour **the moment she opens the call tab again**, with no wait.

## A note on the helper tab

When the helper is temporarily unavailable, tapping `❓` shows the ⚠️ "Q&A unavailable" popup (§"All strings").

## All strings (RU / UZ)

**Popups**

| RU | UZ |
|---|---|
| `Сначала вернитесь на список` | `Avval ro'yxatga qayting` |
| `Эта вкладка уже активна` | `Bu tab allaqachon faol` |
| `⚠️ Q&A недоступен` | `⚠️ Q&A mavjud emas` |
