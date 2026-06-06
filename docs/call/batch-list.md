---
name: call-batch-list
description: Use when the manager asks about the call list itself — the header count, the contact buttons and their colours, the 📇 card icon, what counts as processed, the single 🔄 Новый список button and its three outcomes, the never-more-than-10 rule, the empty list, what /start redraws, and why the whole call list can turn red and lock until Потенциальные is in order.
---

# The call list — Контакты для обзвона

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

## 1. The list screen

A header line plus up to 10 contact buttons, 5 per row. Each ordinary contact is shown as a small card icon `📇` (there are no longer any 1-2-3 numbers):

```
📋 Контакты для обзвона (3/10 обработано):

[➕ Добавить анкету]
[📇] [📇] [📇] [📇] [📇]
[📇] [📇] [📇] [📇] [📇]
[🔄 Новый список]
```

`➕ Добавить анкету` always sits at the **top** of the buttons (see `call-add-contact`). In Uzbek the header reads `📋 Qo'ng'iroq uchun kontaktlar (3/10 qayta ishlangan):`.

Only women the bot can actually call appear here: a woman must have at least one Uzbek number to enter the list. A woman whose numbers are all foreign is never handed out for calling (the bot cannot dial a foreign number) — she stays in Потенциальные instead (see `call-phones`).

### Never more than ten

The list holds **at most 10** women — never more. Fresh advertising leads fill it first (see below); if there are fewer than 10 of them the rest is topped up from the ordinary base; if the base is also out of women the list is simply **shorter than 10**. It is never longer.

### Fresh advertising leads (Telegram ads) come first

A woman who just left a request through a Telegram advert is a **fresh ad lead**. She is shown with a small custom badge `📱` instead of the `📇` card icon, and she is placed at the **top** of the list — ahead of the ordinary contacts — so the trainee calls her while the interest is hot:

```
📋 Контакты для обзвона (0/10 обработано):

[➕ Добавить анкету]
[📱] [📇] [📇] [📇] [📇]
[📇] [📇] [📇] [📇] [📇]
[🔄 Новый список]
```

(The `[📱]` here stands for the custom badge.) If several fresh ad leads are present, the newest request is first. The badge stays until the woman is finished (an outcome of the talk is chosen for her); only then does she turn into an ordinary `📇` contact. The rest of the slots are filled with the usual contacts after the ad leads. A fresh ad lead that has already been called at least once is no longer "fresh" — she shows the ordinary `📇` icon.

## 2. Button colours

A button stays **blue** until the trainee chooses an outcome of the talk for that woman. Choosing the outcome is the only thing that colours the button:

| Colour | Meaning |
|---|---|
| Blue | No outcome chosen yet — covers not called, calling now, answered but no outcome picked, not reached but no outcome picked, and a temporary system error (no money, all lines busy) |
| Green | An outcome is chosen, she was reached (answered), and she was kept |
| Red | An outcome is chosen and either it sent her to the trash, or it marks that she was not reached |

So a woman who was **called but has no outcome chosen yet stays blue and stays in the list** — she never silently drops out. The `📇` (or `📱`) icon does not change with colour; only the colour changes. Which outcome means what is covered in `call-calling` and `call-disposition`.

## 3. Tapping a contact that already left

If she taps a button for a woman who is no longer in the system (for example one she just sent to the trash, whose button still sits in the list until the next batch), the bot shows a popup `Контакт удалён или не найден` / `Kontakt o'chirilgan yoki topilmadi` and nothing opens. The woman is gone with the next `🔄 Новый список` (see `call-access`).

## 4. What "processed" means

A woman is counted as **processed** (and her button turns green or red) **only when an outcome of the talk has been chosen for her** — nothing else marks her done. A woman who was called but has no outcome yet is **not** processed: she stays blue and stays in the list until the outcome is chosen. The header count `3/10` counts the processed ones.

**Why ten at a time.** The list is handed out in batches of ten — a manageable portion to work through in one sitting, and it fits neatly on screen as two rows of five buttons. The single `🔄 Новый список` button only brings the next ten once the current ten are all processed, so attention stays on finishing the current set before taking on more.

## 5. The single 🔄 Новый список button — three outcomes

There is **one** button at the bottom of the list, always shown, blue: `🔄 Новый список` / `🔄 Yangi ro'yxat`. What it does depends on the state of the list:

```
📋 Контакты для обзвона (10/10 обработано):

[➕ Добавить анкету]
[📇] [📇] [📇] [📇] [📇]
[📇] [📇] [📇] [📇] [📇]
[🔄 Новый список]
```

1. **Some women still have no outcome** — pressing it shows the toast `⚠️ Сначала обработай все контакты` / `⚠️ Avval barcha kontaktlarni qayta ishlang` and nothing changes. Finish the current ten first.
2. **All ten are processed** — pressing it clears the finished ten and loads the next ten.
3. **The list is empty** (no women were available) — pressing it tries to load women; if some appeared the list redraws with their buttons; if the base is still exhausted it shows the toast `✅ Нет контактов для обзвона. Все контакты обработаны!` / `✅ Qo'ng'iroq uchun kontaktlar yo'q. Barcha kontaktlar qayta ishlangan!`.

`➕ Добавить анкету` / `➕ Anketa qo'shish` is blue and shown whenever adding is switched on (see `call-add-contact`).

## 6. Empty list

When there are no free women to call (the base is empty or all are assigned to others) the screen shows the placeholder text with the same single button:

```
✅ Нет контактов для обзвона. Все контакты обработаны!

[🔄 Новый список]
```

In Uzbek: `✅ Qo'ng'iroq uchun kontaktlar yo'q. Barcha kontaktlar qayta ishlangan!` with `[🔄 Yangi ro'yxat]`. Pressing the button tries to load again — if women appeared, the list redraws with buttons; if still none, the same placeholder returns.

## 7. What `/start` does

`/start` deletes the old messages and drops a fresh anchor plus a fresh copy of the **current** list at the bottom of the chat. It does **not** change who is in the list: the same women are there, in the same order, with the same colours — even a woman who was called but has no outcome yet stays. If there is no list at all yet (a brand-new trainee, or after a full reset), `/start` brings the first list. The path is the same for a new and a returning trainee.

`/start` always wins. It works in **any** situation — even if the screen is stuck, a card is open, or she is in the middle of adding a contact — and it is never blocked by the "use the buttons" rule (see `call-access`). It is the way out of any stuck state. Only `🔄 Новый список` brings a different set of women; `/start` only redraws the same list fresh at the bottom of the chat.

## 8. When the whole call list turns red — fix Потенциальные first

The call list is a **discipline gate**. Calling is allowed only when every woman in the trainee's Потенциальные is moving forward — each one must have an open action with a date of **today or later**. If even **one** of her Потенциальные women is left without a forward step, her **entire call list is locked**:

```
📋 Контакты для обзвона (3/10 обработано):

[➕ Добавить анкету]   ← red
[📇] [📇] [📇] [📇] [📇]   ← all red
[📇] [📇] [📇] [📇] [📇]   ← all red
[🔄 Новый список]   ← red
```

Every button on the list turns **red**, and **any** tap — a contact, `➕ Добавить анкету`, or `🔄 Новый список` — shows the toast `🔒 Сначала назначь действия в Потенциальных` / `🔒 Avval Potensiallarda harakatlarni tayinlang` and **nothing opens**: no card, no call, no new list, no add-contact. The `📇` / `📱` icons stay the same; only the colour goes red.

The **tabs at the top stay usable** — that is on purpose. The trainee switches to the Потенциальные tab, gives every woman there an open future-dated action, then comes back to Обзвон. As soon as her Потенциальные is in order the call list unlocks on its own and the colours return to normal.

A woman in Потенциальные counts as **not moving** in any of three cases: she has no open action at all; her open action's date is already in the **past** (an action due **today** is still fine — the day is not over); or she has just returned to Потенциальные and **no action has been assigned in this new round** yet. Any one of these locks the whole call list until it is fixed.

A trainee with **no** women in Потенциальные is never locked — there is nothing to keep moving, so calling stays open.

The lock is also re-checked once every night: if a woman's action date slips into the past at midnight, the call list turns red by itself the next time the trainee looks at it, even without any tap.
