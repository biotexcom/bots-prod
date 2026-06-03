---
name: call-add-contact
description: Use when the manager asks about adding a new woman by hand from the call list — the plus button, typing a phone number (with or without +), the supported-country check, the two reject messages, the three ownership results (already yours, taken by another, free), and creating her card.
---

# Add a contact by hand — ➕ Добавить анкету

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

The trainee can add a woman by hand — for example a number she got from an acquaintance rather than from the import. She first types the phone, the bot checks who (if anyone) already owns it, and only a free number leads to a creation form.

---

## 1. Where it starts

The last row of the call list carries a blue button:

```
[➕ Добавить анкету]   /   [➕ Anketa qo'shish]
```

It is shown whenever adding is switched on. Pressing it edits the working message into the phone prompt and adds a cancel row:

```
📱 Введите номер телефона   /   📱 Telefon raqamini kiriting

[◀ Отмена]
```

At the same moment the 💎 and ❓ tabs on the anchor turn **red** — while she is adding a contact she cannot leave for another tab (see `call-tabs`). They turn blue again on cancel or after the card is saved.

---

## 2. Typing the number

The trainee types a phone number straight into the chat. She may type it **with or without a leading `+`**, and spaces or dashes are fine — `+998901234567`, `998901234567`, `998 90-123-45-67` and even a bare local `901234567` all work (a bare local number is read as Uzbek). The bot recognises the country itself from the number.

Only **seven countries** are supported: 🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬. If the number cannot be used, the bot answers with the matching ⚠️ message; then BOTH her message and the error reply disappear after a few seconds, while the prompt stays in place, so she retries on a clean screen.

| What is wrong | RU | UZ |
|---|---|---|
| The number is not a real number | `⚠️ Неверный номер` | `⚠️ Noto'g'ri raqam` |
| A real number, but its country is not supported | `⚠️ Этот код страны не поддерживается. Доступны: 🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬` | `⚠️ Bu davlat kodi qo'llab-quvvatlanmaydi. Mavjud: 🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬` |

When the number is good, her typed message is removed and the bot moves on to the ownership check. The bot also splits the number into its **country** and its **local part**, so the creation form later opens with the country already chosen and the local digits already filled in.

---

## 3. Whose number is it — THREE results

The bot looks up whether the number already belongs to a woman in the system. There are three possible answers:

| Result | Message RU | Message UZ | Buttons |
|---|---|---|---|
| Free | `✅ Номер свободен` | `✅ Raqam bo'sh` | `[◀ Отмена]  [➕ Создать анкету]` |
| Already in her own list | `✅ Она уже в твоём списке` | `✅ U allaqachon sizning ro'yxatingizda` | `[◀ Отмена]` |
| Taken by another trainee | `⚠️ Закреплён за {имя}` | `⚠️ {имя} ga biriktirilgan` | `[◀ Отмена]` |

For the two "taken" results she can only press `[◀ Отмена]` and go back; to try a different number she cancels and presses `[➕ Добавить анкету]` again.

For a free number the second button appears:

```
✅ Номер свободен   /   ✅ Raqam bo'sh

[◀ Отмена]  [➕ Создать анкету]
```
Text buttons (RU / UZ): `◀ Отмена` / `◀ Bekor qilish` · `➕ Создать анкету` / `➕ Anketa yaratish`.

Both blue, in one row. `[➕ Создать анкету]` opens the Mini App with the phone already filled in.

---

## 4. Creating the card in the Mini App

The form needs at least a **name** and **one phone**:
- **Name** — 3 to 100 letters, Cyrillic OR Latin (not mixed), at most 3 words; it is saved with each word capitalised.
- **Phones** — 1 to 5 numbers, exactly one marked as the **main** one. The manager may mark **any** number main (the form no longer blocks a foreign one). On save the bot guarantees the ⭐ ends up on an Uzbek number whenever the woman has one — calls only ever go to an Uzbek number, so the ⭐ is moved there for her (her own Uzbek choice is respected if she already marked one).
- A number from one of the seven countries that is not Uzbek can still be added as an extra contact number, and a woman whose numbers are **all** foreign is still saved into Потенциальные — she simply cannot be called and never appears in the call list.

**Why the name has these rules.** They keep names clean and uniform so cards stay readable and searchable. The 3-to-100 range blocks empty or absurdly long entries; one alphabet at a time (Cyrillic OR Latin, not mixed) blocks names accidentally typed in two keyboard layouts; at most 3 words keeps it to a name / surname / patronymic rather than a sentence; and auto-capitalising each word gives every card the same tidy look.

---

## 5. After saving

The Mini App window closes, the 💎 and ❓ tabs turn blue again, and the working message redraws back to the call list. The new woman is **not** in the current batch — she appears at the next `🔄 Новый список` and goes straight into Потенциальные (she is never placed back into the call queue).

---

## 6. Cancel and the one-message rule

`[◀ Отмена]` on any screen returns to the list with no changes. Everything happens by editing the one working message in place — the only extra message ever created is the trainee's typed phone, and that one is deleted right after the check.
