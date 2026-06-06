---
name: call-batch-list
description: Use when the manager asks about the call list itself — the header count, the numbered contact buttons and their colours, what counts as processed, the new-list button, the empty list, the refresh button, and what /start rebuilds.
---

# The call list — Контакты для обзвона

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

## 1. The list screen

A header line plus up to 10 numbered buttons, 5 per row:

```
📋 Контакты для обзвона (3/10 обработано):

[➕ Добавить анкету]
[1] [2] [3] [4] [5]
[6] [7] [8] [9] [10]
```

`➕ Добавить анкету` always sits at the **top** of the buttons (see `call-add-contact`). In Uzbek the header reads `📋 Qo'ng'iroq uchun kontaktlar (3/10 qayta ishlangan):`.

Only women the bot can actually call appear here: a woman must have at least one Uzbek number to enter the list. A woman whose numbers are all foreign is never handed out for calling (the bot cannot dial a foreign number) — she stays in Потенциальные instead (see `call-phones`).

### Fresh advertising leads (Telegram ads) come first

A woman who just left a request through a Telegram advert is a **fresh ad lead**. She is shown with a small custom badge instead of a number, and she is placed at the **top** of the list — ahead of the ordinary numbered contacts — so the trainee calls her while the interest is hot:

```
📋 Контакты для обзвона (0/10 обработано):

[➕ Добавить анкету]
[📱] [2] [3] [4] [5]
[6] [7] [8] [9] [10]
```

(The `[📱]` here stands for the custom badge — it has no number.) If several fresh ad leads are present, the newest request is first. The badge stays until the woman is finished (an outcome of the talk is chosen for her); only then does she turn into an ordinary numbered contact. The rest of the slots are filled with the usual contacts after the ad leads.

## 2. Button colours

A button stays **blue** until the trainee chooses an outcome of the talk for that woman. Choosing the outcome is the only thing that colours the button:

| Colour | Meaning |
|---|---|
| Blue | No outcome chosen yet — covers not called, calling now, answered but no outcome picked, not reached but no outcome picked, and a temporary system error (no money, all lines busy) |
| Green | An outcome is chosen, she was reached (answered), and she was kept |
| Red | An outcome is chosen and either it sent her to the trash, or it marks that she was not reached |

So a woman who was **called but has no outcome chosen yet stays blue and stays in the list** — she never silently drops out. Which outcome means what is covered in `call-calling` and `call-disposition`.

## 3. Tapping a contact that already left

If she taps a numbered button for a woman who is no longer in the system (for example one she just sent to the trash, whose button still sits in the list until the next batch), the bot shows a popup `Контакт удалён или не найден` / `Kontakt o'chirilgan yoki topilmadi` and nothing opens. The woman is gone with the next `🔄 Новый список` (see `call-access`).

## 4. What "processed" means

A woman is counted as **processed** (and her button turns green or red) **only when an outcome of the talk has been chosen for her** — nothing else marks her done. A woman who was called but has no outcome yet is **not** processed: she stays blue and stays in the list until the outcome is chosen. The header count `3/10` counts the processed ones.

**Why ten at a time.** The list is handed out in batches of ten — a manageable portion to work through in one sitting, and it fits neatly on screen as two rows of five buttons. Only when all ten are processed does `🔄 Новый список` / `🔄 Yangi ro'yxat` appear to bring the next ten, so attention stays on finishing the current set before taking on more.

## 5. New list and the empty base

```
📋 Контакты для обзвона (10/10 обработано):

[➕ Добавить анкету]
[1] [2] [3] [4] [5]
[6] [7] [8] [9] [10]
[🔄 Новый список]
```

- `🔄 Новый список` / `🔄 Yangi ro'yxat` appears **only** when all 10 are processed — that is, an outcome is chosen for every woman (no blue buttons left). Pressing it loads the next 10.
- When the base is exhausted, pressing it shows the toast `✅ Нет контактов для обзвона. Все контакты обработаны!` / `✅ Qo'ng'iroq uchun kontaktlar yo'q. Barcha kontaktlar qayta ishlangan!`.
- `➕ Добавить анкету` / `➕ Anketa qo'shish` is blue and shown whenever adding is switched on (see `call-add-contact`).

## 6. Empty list

When there are no free women to call (the base is empty or all are assigned to others):

```
📋 Контакты для обзвона

Свободных контактов нет

[🔄 Обновить]
```

In Uzbek: `📋 Qo'ng'iroq uchun kontaktlar` / `Bo'sh kontaktlar yo'q` with `[🔄 Yangilash]`. Pressing `🔄 Обновить` tries to load again — if women appeared, the list redraws with buttons; if still none, the same empty screen returns.

## 7. What `/start` does, and `/start` vs `🔄 Обновить`

`/start` deletes the old messages and drops a fresh anchor plus a fresh copy of the **current** list at the bottom of the chat. It does **not** change who is in the list: the same women are there, in the same order, with the same colours — even a woman who was called but has no outcome yet stays. If there is no list at all yet (a brand-new trainee, or after a full reset), `/start` brings the first list. The path is the same for a new and a returning trainee.

`/start` always wins. It works in **any** situation — even if the screen is stuck, a card is open, or she is in the middle of adding a contact — and it is never blocked by the "use the buttons" rule (see `call-access`). It is the way out of any stuck state.

`🔄 Обновить` is lighter: it just reloads the **current** message in place (re-tries loading on the empty screen, or redraws the list). It does not delete old messages and does not move anything to the bottom of the chat.

What they share: both redraw the current list and neither changes who is in it; only `🔄 Новый список` brings a different set of women. The difference: `/start` redraws everything fresh at the bottom of the chat and always works; `🔄 Обновить` only refreshes what is already on screen.
