---
name: call-batch-list
description: Use when the manager asks about the call list itself — the header count, the contact buttons and their colours, the position numbers and the 📣 ad badge, what counts as processed, the single 🔄 New list button and its three outcomes, the never-more-than-10 rule, the empty list, what /start redraws, and why the whole call list can turn red and lock until the Potential pipeline is in order.
---

# The call list — 📋 Contacts to call

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

## 1. The list screen

A header line plus up to 10 contact buttons, 5 per row. Each ordinary contact is shown with its **position number** in the list (1, 2, 3 …):

```
📋 Contacts to call (3/10 processed):

[➕ Add contact]
[1] [2] [3] [4] [5]
[6] [7] [8] [9] [10]
[🔄 New list]
```

The header format is in §"All strings". ➕ Add contact always sits at the **top** of the buttons (label in `call-add-contact`).

Only women the bot can actually call appear here: a woman must have at least one Uzbek number to enter the list. A woman whose numbers are all foreign is never handed out for calling (the bot cannot dial a foreign number), and being left out of the call list does not put her into the Potential pipeline — she only reaches the Potential pipeline when someone adds her by hand through the ➕ Add contact button (see `call-phones`, `call-add-contact`).

### Never more than ten

The list holds **at most 10** women — never more. Fresh advertising leads fill it first (see below); if there are fewer than 10 of them the rest is topped up from the ordinary base; if the base is also out of women the list is simply **shorter than 10**. It is never longer.

### Fresh advertising leads (Telegram ads) come first

A woman who just left a request through a Telegram advert is a **fresh ad lead**. She is shown with a megaphone badge `📣` instead of a position number, and she is placed at the **top** of the list — ahead of the ordinary contacts — so the trainee calls her while the interest is hot. The ad leads take the first slots; the ordinary contacts that follow are numbered continuing **after** them (one ad lead ⇒ the base starts at 2):

```
📋 Contacts to call (0/10 processed):

[➕ Add contact]
[📣] [2] [3] [4] [5]
[6] [7] [8] [9] [10]
[🔄 New list]
```

If several fresh ad leads are present, the newest request is first. The `📣` badge **stays for the whole current list** — even after the woman is finished (an outcome is chosen for her) — and only gives way to a position number when the next 🔄 New list rebuilds the list. So a fresh ad lead that has already been called at least once stays `📣` until that rebuild, after which she becomes an ordinary numbered contact.

## 2. Button colours

A button stays **blue** until the trainee chooses an outcome of the talk for that woman. Choosing the outcome is the only thing that colours the button:

| Colour | Meaning |
|---|---|
| Blue | No outcome chosen yet — covers not called, calling now, answered but no outcome picked, not reached but no outcome picked, and a temporary system error (no money, all lines busy) |
| Green | An outcome is chosen, she was reached (answered), and she was kept |
| Red | An outcome is chosen and either it sent her to the trash, or it marks that she was not reached |

So a woman who was **called but has no outcome chosen yet stays blue and stays in the list** — she never silently drops out. The position number (or the `📣` ad badge) does not change with colour; only the colour changes. Which outcome means what is covered in `call-calling` and `call-disposition`.

**The 🔄 New list button colour follows the same logic.** It is **red** while the current list still has at least one woman without an outcome (a reminder that pressing it is blocked — see §5), and **blue** once every woman in the list is processed. An empty list shows a blue button (there is nothing to finish). The whole-list lock (§8) overrides both — when the list is locked every button, including 🔄 New list, is red.

## 3. Tapping a contact that already left

If she taps a button for a woman who is no longer in the system (for example one she just sent to the trash, whose button still sits in the list until the next batch), the bot shows the "contact deleted or not found" popup (§"All strings") and nothing opens. The woman is gone with the next 🔄 New list (see `call-access`).

## 4. What "processed" means

A woman is counted as **processed** (and her button turns green or red) **only when an outcome of the talk has been chosen for her** — nothing else marks her done. A woman who was called but has no outcome yet is **not** processed: she stays blue and stays in the list until the outcome is chosen. The header count `3/10` counts the processed ones.

**Why ten at a time.** The list is handed out in batches of ten — a manageable portion to work through in one sitting, and it fits neatly on screen as two rows of five buttons. The single 🔄 New list button only brings the next ten once the current ten are all processed, so attention stays on finishing the current set before taking on more.

## 5. The single 🔄 New list button — three outcomes

There is **one** button at the bottom of the list, always shown — 🔄 New list (label in §"All strings"). It is **red** while any woman in the list still lacks an outcome and **blue** once all are processed (§2). What it does depends on the state of the list:

```
📋 Contacts to call (10/10 processed):

[➕ Add contact]
[1] [2] [3] [4] [5]
[6] [7] [8] [9] [10]
[🔄 New list]
```

1. **Some women still have no outcome** — pressing it shows the ⚠️ "process all contacts first" toast (§"All strings") and nothing changes. Finish the current ten first.
2. **All ten are processed** — pressing it clears the finished ten and loads the next ten.
3. **The list is empty** (no women were available) — pressing it tries to load women; if some appeared the list redraws with their buttons; if the base is still exhausted it shows the ✅ "no contacts to call" text (§"All strings") as a toast.

➕ Add contact is blue and shown whenever adding is switched on (see `call-add-contact`).

## 6. Empty list

When there are no free women to call (the base is empty or all are assigned to others) the screen shows the placeholder text with the same single button:

```
✅ No contacts to call. All contacts processed!

[🔄 New list]
```

The placeholder string is in §"All strings". Pressing the button tries to load again — if women appeared, the list redraws with buttons; if still none, the same placeholder returns.

## 7. What `/start` does

`/start` deletes the old messages and drops a fresh anchor plus a fresh copy of the **current** list at the bottom of the chat. It does **not** change who is in the list: the same women are there, in the same order, with the same colours — even a woman who was called but has no outcome yet stays. If there is no list at all yet (a brand-new trainee, or after a full reset), `/start` brings the first list. The path is the same for a new and a returning trainee.

`/start` always wins. It works in **any** situation — even if the screen is stuck, a card is open, or she is in the middle of adding a contact — and it is never blocked by the "use the buttons" rule (see `call-access`). It is the way out of any stuck state. Only 🔄 New list brings a different set of women; `/start` only redraws the same list fresh at the bottom of the chat.

## 8. When the whole call list turns red — fix the Potential pipeline first

The call list is a **discipline gate**. Calling is allowed only when every woman in the trainee's Potential pipeline is moving forward — each one must have an open action with a date of **today or later**. If even **one** of her Potential women is left without a forward step, her **entire call list is locked**:

```
📋 Contacts to call (3/10 processed):

[➕ Add contact]   ← red
[1] [2] [3] [4] [5]   ← all red
[6] [7] [8] [9] [10]   ← all red
[🔄 New list]   ← red
```

Every button on the list turns **red**, and **any** tap — a contact, ➕ Add contact, or 🔄 New list — shows the ⚠️ "there are girls without a task in Potential" toast (§"All strings") and **nothing opens**: no card, no call, no new list, no add-contact. The position numbers / `📣` badge stay the same; only the colour goes red.

The **tabs at the top stay usable** — that is on purpose. The trainee switches to the 💎 Potential tab, gives every woman there an open future-dated action, then comes back to Calling. As soon as her Potential pipeline is in order the call list unlocks **on the same switch** — the colours repaint to normal the moment she opens the call tab again, with no wait.

A woman in the Potential pipeline counts as **not moving** in any of three cases: she has no open action at all; her open action's date is already in the **past** (an action due **today** is still fine — the day is not over); or she has just returned to the pipeline and **no action has been assigned in this new round** yet. Any one of these locks the whole call list until it is fixed — **but only from the next day**: a problem that arose **today** (a woman just added, just returned, or whose last action was closed today) does **not** lock calling on that same day. She gets a grace until the next morning, so the trainee is not nagged about work she only just received; if the problem is still there tomorrow, the call list turns red. (An action whose date is already in the past locks immediately — that problem is by definition from yesterday or earlier.)

A trainee with **no** women in the Potential pipeline is never locked — there is nothing to keep moving, so calling stays open.

The lock is also re-checked once every night, just after midnight: if a woman's action date slips into the past, or a same-day grace runs out, the call list turns red by itself the next time the trainee looks at it, even without any tap.

## All strings (RU / UZ)

**Header and placeholder**

| RU | UZ |
|---|---|
| `📋 Контакты для обзвона ({N}/{M} обработано):` | `📋 Qo'ng'iroq uchun kontaktlar ({N}/{M} qayta ishlangan):` |
| `✅ Нет контактов для обзвона. Все контакты обработаны!` | `✅ Qo'ng'iroq uchun kontaktlar yo'q. Barcha kontaktlar qayta ishlangan!` |

**Buttons**

| RU | UZ |
|---|---|
| `🔄 Новый список` | `🔄 Yangi ro'yxat` |

**Popups**

| RU | UZ |
|---|---|
| `⚠️ Сначала обработай все контакты` | `⚠️ Avval barcha kontaktlarni qayta ishlang` |
| `⚠️ В Потенциальных есть девушки без задачи. Назначь действие — и обзвон разблокируется` | `⚠️ Potensiallarda vazifasiz qizlar bor. Harakat tayinlang — qo'ng'iroq ochiladi` |
| `Контакт удалён или не найден` | `Kontakt o'chirilgan yoki topilmadi` |
