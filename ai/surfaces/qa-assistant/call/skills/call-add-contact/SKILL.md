---
name: call-add-contact
description: Use when the manager asks about adding a new woman by hand from the call list — the plus button, typing a phone number (with or without +), the supported-country check, the two reject messages, the three ownership results (already yours, taken by another, free), and creating her card.
---

# Add a contact by hand — ➕ Add contact

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

The manager can add a woman by hand — for example a number she got from an acquaintance rather than from the import. She first types the phone, the bot checks who (if anyone) already owns it, and only a free number leads to a creation form.

---

## 1. Where it starts

The top row of the call list carries the blue ➕ Add contact button (label in §"All strings"):

```
[➕ Add contact]
```

It is shown whenever adding is switched on. Pressing it edits the working message into the phone prompt and adds a cancel row:

```
📱 Enter the phone number

[◀ Cancel]
```

At the same moment the 💎 and ❓ tabs on the anchor turn **red** — while she is adding a contact she cannot leave for another tab (see `call-tabs`). They turn blue again on cancel or after the card is saved.

---

## 2. Typing the number

The manager types a phone number straight into the chat. She may type it **with or without a leading `+`**, and spaces or dashes are fine — `+998901234567`, `998901234567`, `998 90-123-45-67` and even a bare local `901234567` all work (a bare local number is read as Uzbek). The bot recognises the country itself from the number.

Only **seven countries** are supported: 🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬. If the number cannot be used, the bot answers with the matching ⚠️ message; then BOTH her message and the error reply disappear after a few seconds, while the prompt stays in place, so she retries on a clean screen.

| What is wrong | Message |
|---|---|
| The number is not a real number | the ⚠️ "wrong number" message (§"All strings") |
| A real number, but its country is not supported | the ⚠️ "this country code is not supported" message listing the seven flags (§"All strings") |

When the number is good, her typed message is removed and the bot moves on to the ownership check. The bot also splits the number into its **country** and its **local part**, so the creation form later opens with the country already chosen and the local digits already filled in.

---

## 3. Whose number is it — THREE results

The bot looks up whether the number already belongs to a woman in the system. There are three possible answers:

| Result | Message | Buttons |
|---|---|---|
| Free | the ✅ "number is free" message (§"All strings") | `[◀ Cancel]  [➕ Create contact]` |
| Already in her own list | the ✅ "she is already in your list" message (§"All strings") | `[◀ Cancel]` |
| Taken by another manager | the ⚠️ "assigned to {name}" message (§"All strings") | `[◀ Cancel]` |

For the two "taken" results she can only press ◀ Cancel and go back; to try a different number she cancels and presses ➕ Add contact again.

For a free number the second button appears:

```
✅ Number is free

[◀ Cancel]  [➕ Create contact]
```

Both blue, in one row. ➕ Create contact opens the Mini App with the phone already filled in.

---

## 4. Creating the card in the Mini App

The form needs at least a **name** and **one phone**:
- **Name** — 3 to 100 letters, Cyrillic OR Latin (not mixed), at most 3 words; it is saved with each word capitalised.
- **Phones** — 1 to 5 numbers, exactly one marked as the **main** one. The manager may mark **any** number main (the form no longer blocks a foreign one). On save the bot guarantees the ⭐ ends up on an Uzbek number whenever the woman has one — calls only ever go to an Uzbek number, so the ⭐ is moved there for her (her own Uzbek choice is respected if she already marked one).
- A number from one of the seven countries that is not Uzbek can still be added as an extra contact number, and a woman whose numbers are **all** foreign is still saved into the Potential pipeline — she simply cannot be called and never appears in the call list.

**Why the name has these rules.** They keep names clean and uniform so cards stay readable and searchable. The 3-to-100 range blocks empty or absurdly long entries; one alphabet at a time (Cyrillic OR Latin, not mixed) blocks names accidentally typed in two keyboard layouts; at most 3 words keeps it to a name / surname / patronymic rather than a sentence; and auto-capitalising each word gives every card the same tidy look.

---

## 5. After saving

The Mini App window closes, the 💎 and ❓ tabs turn blue again, and the working message redraws back to the call list. The new woman is **not** in the current batch — she appears at the next 🔄 New list and goes straight into the Potential pipeline (she is never placed back into the call queue).

---

## 6. Cancel and the one-message rule

◀ Cancel on any screen returns to the list with no changes. Everything happens by editing the one working message in place — the only extra message ever created is the manager's typed phone, and that one is deleted right after the check.

## All strings (RU / UZ)

**Buttons**

| RU | UZ |
|---|---|
| `➕ Добавить анкету` | `➕ Anketa qo'shish` |
| `◀ Отмена` | `◀ Bekor qilish` |
| `➕ Создать анкету` | `➕ Anketa yaratish` |

**Prompts and messages**

| RU | UZ |
|---|---|
| `📱 Введите номер телефона` | `📱 Telefon raqamini kiriting` |
| `⚠️ Неверный номер` | `⚠️ Noto'g'ri raqam` |
| `⚠️ Этот код страны не поддерживается.`<br>`Доступны: 🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬` | `⚠️ Bu davlat kodi qo'llab-quvvatlanmaydi.`<br>`Mavjud: 🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬` |
| `✅ Номер свободен` | `✅ Raqam bo'sh` |
| `✅ Она уже в твоём списке` | `✅ U allaqachon sizning ro'yxatingizda` |
| `⚠️ Закреплён за {имя}` | `⚠️ {имя} ga biriktirilgan` |
