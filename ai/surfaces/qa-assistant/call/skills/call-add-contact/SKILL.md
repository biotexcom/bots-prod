---
name: call-add-contact
description: Use when the manager asks about adding a woman by hand from the call list — the plus button, typing a phone number (with or without +), which countries are allowed, the reject messages, what the bot answers about a number that is already in the base (free, already in your list, assigned to someone, on a call right now, already in the program, or one with a past), the ♻️ history block, how many numbers a card may hold, and what happens when she saves a number that already exists.
---

# Add a contact by hand — ➕ Add contact

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

The manager can add a woman by hand — typically a woman standing in front of her, or a number an acquaintance gave her. She types the phone, the bot tells her the woman's CURRENT situation, and unless the woman must be left alone, the manager creates the card.

**The philosophy in one line:** a number that already exists in the base is not a dead end. If nobody is actively working the woman, the manager gets her — the existing card is updated and moves to her, and nothing is ever duplicated.

---

## 1. Where it starts

The top row of the call list carries the blue ➕ Add contact button (label in §"All strings"):

```
[➕ Add contact]
```

Pressing it edits the working message into the phone prompt and adds a cancel row:

```
📱 Enter the phone number

[◀ Cancel]
```

At the same moment the 💎 and ❓ tabs on the anchor turn **red** — while she is adding a contact she cannot leave for another tab (see `call-tabs`). They turn blue again on cancel or after the card is saved.

---

## 2. Typing the number

The manager types a phone number straight into the chat. She may type it **with or without a leading `+`**, and spaces or dashes are fine — `+998901234567`, `998901234567`, `998 90-123-45-67` and even a bare local `901234567` all work (a bare local number is read as Uzbek). The bot recognises the country itself.

Only **eight countries** are supported: 🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬 🇬🇪. If the number cannot be used, the bot answers with the matching ⚠️ message; then BOTH her message and the error reply disappear after a few seconds, while the prompt stays in place, so she retries on a clean screen.

| What is wrong | Message |
|---|---|
| The number is not a real number | the ⚠️ "wrong number" message (§"All strings") |
| A real number, but its country is not supported | the ⚠️ "this country code is not supported" message listing the eight flags (§"All strings") |

It does not matter how the number was written down when it first entered the base — with a `+` or without. The bot compares numbers by their digits, so the same woman is always recognised as the same woman.

---

## 3. What the bot answers about the number — SIX results

The bot looks at the woman's situation RIGHT NOW, not at who touched her card last. That distinction is the whole point: a card can carry the name of a manager who called the woman months ago and has nothing to do with her today. The first matching line below wins.

| Situation | Message | Buttons |
|---|---|---|
| Somebody is on a call with her at this very moment | the 📞 "{name} is calling her right now" message (§"All strings") | `[◀ Cancel]` |
| She is active in the manager's OWN potential list | the ✅ "she is already in your list" message | `[◀ Cancel]` |
| She is active in ANOTHER manager's potential list | the ⚠️ "assigned to {name}" message | `[◀ Cancel]` |
| She is already in the program | the ✅ "she is already in the program" message | `[◀ Cancel]` |
| She has a past worth seeing | the ♻️ history block (section 4) | `[◀ Cancel]  [➕ Create contact]` |
| Anything else — including a number nobody has called yet, and a number sitting in some other manager's call list | the ✅ "number is free" message | `[◀ Cancel]  [➕ Create contact]` |

**Why "free" covers a number that is in somebody's call list.** The woman is standing in front of the manager; a line about another manager's queue only makes her hesitate and drop the woman. If nobody is actually working the woman, she is free to take — and the hand-over happens quietly when the card is saved.

**Why the three refusals exist.** A call in progress means somebody is literally talking to her — grabbing the card mid-call would confuse both sides. A woman active in someone's potential list is being worked, and moving her is a different job (the transfer, not the plus button). A woman already in the program must not be pulled back out of it.

---

## 4. The ♻️ history block

When the number has a past, the bot shows it instead of the "number is free" line, and the ➕ Create contact button is still there — the past is information, not a wall.

The block is one collapsed accordion: a ♻️ History header, and under it every entry oldest first, each starting with a **bold date**. Telegram shows the first lines and offers "more"; tapping it opens the rest.

```
♻️ History
▏19 June 2026 — 👎 Not interested
▏
▏28 July 2026 — 🗑 Archive: the patient has very pronounced
▏adenomyosis — by the ultrasound recording she cannot be
▏taken into the program.   ⌄ more
```

**Only two kinds of event appear:** a time somebody actually SPOKE to her and she said no (👎 Not interested, 👨 Man), and a time she was archived out of the potential pipeline — with the reason the manager wrote then, or the short 👴 age / ✂️ caesareans / 👶 no children note when she was archived by criteria.

**What deliberately never appears:** everything that says nothing about the woman herself — returns to the call queue, and every "did not reach her" outcome (no answer, busy, phone off, unavailable, blocked, does not exist, wrong number, did not talk, nothing audible). They would bury the screen in noise.

For an Uzbek-speaking manager the whole block is Uzbek — the header, the month name, the outcome label and the reason text switch together.

---

## 5. Creating the card in the Mini App

The form needs at least a **name** and **one phone**:
- **Name** — 3 to 100 letters, Cyrillic OR Latin (not mixed), at most 3 words; saved with each word capitalised.
- **Phones** — 1 to **10** numbers, exactly one marked as the **main** one. The manager may mark any number main. On save the bot guarantees the ⭐ ends up on an Uzbek number whenever the woman has one — calls only ever go to an Uzbek number.
- A number from one of the eight countries that is not Uzbek can still be added as an extra contact number, and a woman whose numbers are **all** foreign is still saved into the Potential pipeline — she simply cannot be called and never appears in the call list.

**Why the name has these rules.** They keep names clean and uniform so cards stay readable and searchable. The 3-to-100 range blocks empty or absurdly long entries; one alphabet at a time blocks names accidentally typed in two keyboard layouts; at most 3 words keeps it to a name / surname / patronymic rather than a sentence; and auto-capitalising each word gives every card the same tidy look.

---

## 6. What saving does when the number already exists

The bot never creates a second card for a woman who is already in the base. When the number belongs to an existing card, that card is UPDATED and becomes the manager's: it moves into her potential list exactly as a brand-new card would, keeping everything already known about the woman.

- **Nothing is lost.** Numbers already on the card stay; the numbers the manager typed are added to them. The ⭐ goes where she put it. If the total would pass ten, the extra numbers are simply not added — no error, no message, the card keeps ten.
- **Fields she left empty stay as they were** — an empty field never erases what the card already knew.
- **The previous holder is told nothing.** The woman quietly leaves his call list and he gets one fresh card in her place, so his list stays the same length. He sees no message about it.
- **A number that was thrown away long ago gets a NEW card.** Old thrown-away cards are never resurrected; her history is still shown on the screen before she is created.

If the situation changed between the screen and the save — somebody started calling her, another manager took her, she entered the program — the save refuses with a short message in the form (§"All strings"), and nothing is written.

There is one case the bot cannot decide by itself: when the numbers the manager typed lead to **two different women**. Merging two people would destroy someone's data, so the form says the developer has been told, and nothing is saved.

---

## 7. After saving

The Mini App window closes, the 💎 and ❓ tabs turn blue again, and the working message redraws back to the call list. The woman is **not** in the current batch — she goes straight into the Potential pipeline and is never placed into the call queue.

---

## 8. Cancel and the one-message rule

◀ Cancel on any screen returns to the list with no changes. Everything happens by editing the one working message in place — the only extra message ever created is the manager's typed phone, and that one is deleted right after the check.

## All strings (RU / UZ)

**Buttons**

| RU | UZ |
|---|---|
| `➕ Добавить анкету` | `➕ Anketa qo'shish` |
| `◀ Отмена` | `◀ Bekor qilish` |
| `➕ Создать анкету` | `➕ Anketa yaratish` |

**Prompts and screen messages**

| RU | UZ |
|---|---|
| `📱 Введите номер телефона` | `📱 Telefon raqamini kiriting` |
| `⚠️ Неверный номер` | `⚠️ Noto'g'ri raqam` |
| `⚠️ Этот код страны не поддерживается.`<br>`Доступны: 🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬 🇬🇪` | `⚠️ Bu davlat kodi qo'llab-quvvatlanmaydi.`<br>`Mavjud: 🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬 🇬🇪` |
| `✅ Номер свободен` | `✅ Raqam bo'sh` |
| `✅ Она уже в твоём списке` | `✅ U allaqachon sizning ro'yxatingizda` |
| `⚠️ Закреплён за {имя}` | `⚠️ {имя} ga biriktirilgan` |
| `📞 Ей сейчас звонит {имя} — попробуй через пару минут` | `📞 Unga hozir {имя} qo'ng'iroq qilyapti — bir necha daqiqadan keyin urinib ko'ring` |
| `✅ Она уже в программе` | `✅ U allaqachon dasturda` |

**History block**

| RU | UZ |
|---|---|
| `♻️ История` | `♻️ Tarix` |
| `🗑 Архив` | `🗑 Arxiv` |
| `🗑 Архив: возраст` | `🗑 Arxiv: yosh` |
| `🗑 Архив: кесаревы` | `🗑 Arxiv: kesarcha` |
| `🗑 Архив: нет детей` | `🗑 Arxiv: bolalar yo'q` |
| `👎 Не интересно` | `👎 Qiziq emas` |
| `👨 Мужчина` | `👨 Erkak` |

**Messages in the form when saving is refused**

| RU | UZ |
|---|---|
| `⚠️ Номера ведут на две разные анкеты. Передал разработчику — он разберётся` | `⚠️ Raqamlar ikki xil anketaga olib boradi. Dasturchiga yubordim — u hal qiladi` |
| `⚠️ Закреплён за другим менеджером` | `⚠️ Boshqa menejerga biriktirilgan` |
| `📞 Ей сейчас звонят — попробуй через пару минут` | `📞 Unga hozir qo'ng'iroq qilishyapti — bir necha daqiqadan keyin urinib ko'ring` |
| `✅ Она уже в программе` | `✅ U allaqachon dasturda` |
| `Не более 10 номеров` | `10 tadan ko'p bo'lmasin` |
