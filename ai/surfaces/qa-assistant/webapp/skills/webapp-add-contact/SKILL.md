---
name: webapp-add-contact
description: Use when the manager asks about creating a brand-new card through the form window (the Mini App) — how it opens with the phone already filled in, what is required (a name and at least one phone), and how saving differs from editing an existing card.
---

# Creating a card in the form — Mini App create mode

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

The same form window that edits a card can also create one from scratch. The manager reaches it from the call list: ➕ Add contact → she types the number → the bot confirms the number is free → the ➕ Create contact button opens this window (that whole bot-side flow lives in `call-add-contact`).

---

## 1. How it opens

The window opens with **one phone already filled in**: the country is pre-selected and the local digits are in place (the bot recognised them from what she typed), and that number is already marked as the main one with the ⭐. Everything else — name, age, the pickers — starts empty.

```
←   Add card             Add
    PERSONAL DATA
    👤 Name        optional
    🎂 Age         optional
    📏 Height      optional
    ⚖️ Weight      optional

    DETAILS
    🏙 Region              ›
    🩸 Blood type          ›
    👶 Children            ›
    🏥 Cesarean            ›

    PHONES
    📞 +998 90 123-45-67 ⭐ ›
    1 of 5        Add phone
```

Everything about the fields, pickers, phones, error lines and screen states works exactly as in `webapp-edit-form`. Below are only the differences.

---

## 2. What is different from editing

| | Editing a card | Creating a card |
|---|---|---|
| Title at the top | the "editing" title | the "add card" title (§"All strings") |
| Save word top-right | the "save" word | the "add" word (§"All strings") |
| Big bottom button | the "update" label | the "add card" label (§"All strings") |
| Name | may be empty | **required** — saving without it shows the "enter the name" message (§"All strings") |
| Phones | already there from the card | **at least one required** — saving with none shows the "add at least one number" message (§"All strings") |

As in edit mode, the save word and the bottom button stay hidden/pale until she changes something, and a successful save shows the green ✓ for half a second before the window closes.

---

## 3. After saving

The new card is created as hers. The window closes and she lands back in the bot — what happens to the list and where the new woman appears is described in `call-add-contact` (in short: she goes straight into the Potential pipeline and is not added to the current call batch).

---

## All strings (RU / UZ)

**Create-mode labels**

| RU | UZ |
|---|---|
| `Добавить анкету` | `Anketa qo'shish` |
| `Добавить` | `Qo'shish` |

`Добавить анкету` / `Anketa qo'shish` is both the window title and the big bottom button in create mode.

**Create-mode error messages**

| RU | UZ |
|---|---|
| `Введите имя` | `Ismni kiriting` |
| `Добавьте хотя бы один номер` | `Kamida bitta raqam qo'shing` |

All other on-screen strings (field labels, hints, pickers, phone screen, states) are shared with editing — see `webapp-edit-form` §"All strings".
