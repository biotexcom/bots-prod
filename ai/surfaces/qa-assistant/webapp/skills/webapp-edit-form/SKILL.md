---
name: webapp-edit-form
description: Use when the manager asks about the contact form window (the Mini App) — its fields and their rules, the region / blood type / children / cesarean pickers, phones (adding, editing, the main-number star, Telegram and WhatsApp marks), the error messages, and the six screen states from loading to saved.
---

# The contact form — ✏️ Mini App

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

The form is a window that slides up inside Telegram. The manager opens it with the ✏️ button on the call card once a call has been answered (see `call-calling` for when ✏️ appears). The same window is also used to create a brand-new card — that mode is described in `webapp-add-contact`. The window speaks the manager's Telegram language (Russian or Uzbek).

---

## 1. The window at a glance

```
←   Edit                 Save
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
    2 of 5        Add phone

        [ Update ]
```

- The **back arrow** at the top closes the window (on the main screen) or returns one step (on an inner screen).
- The **save word** in the top-right corner stays pale and does nothing until something is changed.
- The **big button at the bottom** (the 🟦 "update" label, §"All strings") is hidden until something is changed. It and the save word do the same thing.
- If she changes nothing, there is simply nothing to press — the back arrow closes the window.

---

## 2. Personal data — four typing fields

Four rows where she types: name, age, height, weight. An empty field shows the pale "optional" hint (§"All strings"). The keyboard helps her: the three number fields open a digits-only keyboard.

While she types, wrong characters simply do not appear:
- **Name** — only letters and spaces; digits and symbols vanish as typed.
- **Age / height / weight** — only digits.

| Field | Rule |
|---|---|
| Name | 3–100 letters, Cyrillic OR Latin (never mixed), at most 3 words; saved with each word capitalised |
| Age | whole number 0–100 |
| Height | whole number 0–250 |
| Weight | whole number 0–200 |

In **edit** mode every field may be left empty.

**Why the name has these rules.** They keep names clean and uniform so cards stay readable and searchable: the 3-to-100 range blocks empty or absurdly long entries; one alphabet at a time blocks names accidentally typed in two keyboard layouts; at most 3 words keeps it to a name / surname / patronymic; auto-capitalising gives every card the same tidy look.

---

## 3. Details — four picker rows

Region, blood type, children and cesarean are not typed — each row has a `›` arrow and opens a full-screen list:

```
‹ Back        Region

   Tashkent            ✓
   Andijan region
   Bukhara region
   …
```

- The current choice carries a blue ✓.
- Tapping an option picks it and slides back to the form by itself.
- The Back word (or the back arrow, or an edge swipe) returns without changing anything.
- A picker can never be "wrong" — there is nothing to mistype.

The lists: **Region** — Tashkent city plus the 13 regions (full list in §"All strings"); **Blood type** — `I+` `I-` `II+` `II-` `III+` `III-` `IV+` `IV-` plus a "don't know" option (§"All strings"); **Children** — 0 to 10; **Cesarean** — 0 to 5.

---

## 4. Phones

Each saved number is one row: 📞 icon, the number written in its country's format, a gold ⭐ on the main number, a blue T mark if it has Telegram, a green W mark if it has WhatsApp, and a `›` arrow. Under the rows sit the counter (for example `2 of 5`, format in §"All strings") and the "add phone" link (§"All strings") — the link disappears once there are 5 numbers.

Tapping a row (or the add link) slides in the phone screen:

```
Cancel    Edit         Done

   PHONE NUMBER
   Country  🇺🇿 Uzbekistan (+998) ›
   Number   90 123-45-67

   MESSENGERS
   Telegram            ⬜️——🟢
   @  username
   WhatsApp            ⬜️——⚪️

   Make primary
   Delete phone
```

- **Country** — opens its own picker with the seven supported countries and their flags (list in §"All strings"). Changing the country re-formats the digits already typed.
- **Number** — digits only, without the country code; the field formats itself as she types (`901234567` becomes `90 123-45-67`). An empty field shows the "required" hint (§"All strings"). Leaving the field with the wrong number of digits for that country shows an error right away.
- **Telegram switch** — turning it on reveals the username field below: a fixed `@` plus the username (5–32 characters, Latin letters / digits / underscore). Turning the switch off hides the field but keeps what was typed.
- **WhatsApp switch** — just on or off.
- **Done** (top-right) checks the number and the username, then returns to the form. **Cancel** returns without changes.
- **Make primary / Delete phone** — two buttons shown only when editing an existing number, dimmed when not allowed:

| Button | Active when | Dimmed when |
|---|---|---|
| Make primary | the number is not the main one | it is already the main one |
| Delete phone | not the main one AND other numbers exist | it is the main one OR it is the only number |

Delete first asks the "delete phone?" question (§"All strings") with OK / Cancel.

**The rules behind the star:**
- At most 5 numbers; the first number added becomes the main one by itself.
- The main number cannot be deleted (pass the star to another number first), and the last remaining number cannot be deleted.
- She may put the ⭐ on a number of **any** country — the form does not object. When she saves, the bot makes sure the star ends up on an Uzbek number whenever the woman has one, because calls only ever go to Uzbek numbers; if she already starred an Uzbek number, her choice is kept. A woman whose numbers are all foreign is saved fine — she simply cannot be called.

---

## 5. Error messages while filling

- **Leaving a field** with a bad value shows a red line under that group in the form `Field: message` (for example the name label plus the "minimum 3 characters" message — all texts in §"All strings"). Fixing the value clears the line.
- **Pressing save** checks everything: on the first problem the form scrolls to the guilty field, shows the message and gives a short vibration — nothing is sent.
- The phone screen checks its own fields the same way when leaving the number field or pressing Done.

---

## 6. The six screen states

| State | What she sees |
|---|---|
| Loading | grey shimmering placeholder blocks; nothing to tap |
| Loading failed | ⚠️ with the "could not load" message and a Retry button (§"All strings"); the back arrow closes the window |
| Ready | the form, filled with the card's current data |
| Saving | everything dims, the bottom button shows a spinner; pressing twice is impossible |
| Save failed | a dark toast at the bottom with the "could not save" message (§"All strings") for about 2 seconds; the form unlocks so she can fix and retry. If the save was rejected because of a phone problem, the toast shows that exact reason instead |
| Saved | a green ✓ circle with the "saved" word (§"All strings") for half a second, then the window closes by itself |

Two special cases close the window with a small alert instead: a stale session shows `Session expired` (always in English, both languages), and opening a card that is not hers or no longer exists shows the reason the bot sends.

---

## 7. After saving

The moment the window closes, the card in the chat redraws with the fresh data — the call card, and the Potential card too if it is open on the same woman.

---

## All strings (RU / UZ)

**Top bar and bottom button**

| RU | UZ |
|---|---|
| `Редактирование` | `Tahrirlash` |
| `Сохранить` | `Saqlash` |
| `Обновить` | `Yangilash` |

`Редактирование` / `Редактировать` → `Tahrirlash` — one Uzbek word covers both Russian forms (the form title and the phone screen's edit title).

**Section titles**

| RU | UZ |
|---|---|
| `Личные данные` | `Shaxsiy ma'lumotlar` |
| `Подробности` | `Batafsil` |
| `Телефоны` | `Telefonlar` |
| `Номер телефона` | `Telefon raqami` |
| `Мессенджеры` | `Messenjerlar` |

The Telegram / WhatsApp switch labels are the brand names themselves — identical in both languages.

**Field labels**

| RU | UZ |
|---|---|
| `Имя` | `Ism` |
| `Область` | `Viloyat` |
| `Возраст` | `Yosh` |
| `Рост` | `Bo'y` |
| `Вес` | `Vazn` |
| `Детей` | `Bolalar` |
| `Кесарево` | `Kesarevo` |
| `Группа крови` | `Qon guruhi` |
| `Страна` | `Davlat` |
| `Номер` | `Raqam` |

**Field hints (shown in empty fields)**

| RU | UZ |
|---|---|
| `необязательно` | `ixtiyoriy` |
| `обязательно` | `majburiy` |
| `имя_пользователя` | `foydalanuvchi_nomi` |

**Phone screen**

| RU | UZ |
|---|---|
| `Редактировать` | `Tahrirlash` |
| `Новый телефон` | `Yangi telefon` |
| `Отмена` | `Bekor` |
| `Готово` | `Tayyor` |
| `Назад` | `Orqaga` |
| `Сделать основным` | `Asosiy qilish` |
| `Удалить телефон` | `Telefonni o'chirish` |
| `Удалить телефон?` | `Telefonni o'chirishmi?` |
| `Добавить телефон` | `Telefon qo'shish` |

**Phone counter** (word order differs per language — e.g. with 2 numbers: `2 из 5` / `5 tadan 2 ta`):

| RU | UZ |
|---|---|
| `{N} из 5` | `5 tadan {N} ta` |

**Error messages — typing fields**

| RU | UZ |
|---|---|
| `Минимум 3 символа` | `Kamida 3 belgi` |
| `Максимум 100 символов` | `Ko'pi bilan 100 belgi` |
| `Только буквы` | `Faqat harflar` |
| `Не смешивайте алфавиты` | `Alifbolarni aralashtirmang` |
| `Максимум 3 слова` | `Ko'pi bilan 3 so'z` |
| `От 0 до 100` | `0 dan 100 gacha` |
| `От 0 до 250` | `0 dan 250 gacha` |
| `От 0 до 200` | `0 dan 200 gacha` |
| `Введите число` | `Raqam kiriting` |

**Error messages — phone screen**

| RU | UZ |
|---|---|
| `Введите номер` | `Raqamni kiriting` |
| `Только цифры` | `Faqat raqamlar` |
| `Неверная длина номера` | `Raqam uzunligi noto'g'ri` |
| `Только буквы, цифры и _` | `Faqat harflar, raqamlar va _` |
| `Минимум 5 символов` | `Kamida 5 belgi` |
| `Максимум 32 символа` | `Ko'pi bilan 32 belgi` |

**Error messages — save rejected because of phones** (shown in the toast)

| RU | UZ |
|---|---|
| `Не более 10 номеров` | `10 tadan ko'p bo'lmasin` |
| `Нужен ровно один основной номер` | `Aniq bitta asosiy raqam kerak` |
| `Неверный номер` | `Raqam noto'g'ri` |
| `Этот код страны не поддерживается` | `Bu davlat kodi qo'llab-quvvatlanmaydi` |

**Screen states**

| RU | UZ |
|---|---|
| `Не удалось загрузить, попробуйте ещё раз` | `Yuklab bo'lmadi, qayta urinib ko'ring` |
| `Повторить` | `Qayta urinish` |
| `Не удалось сохранить, попробуйте ещё раз` | `Saqlab bo'lmadi, qayta urinib ko'ring` |
| `Сохранено` | `Saqlandi` |

**Region picker options** (the Russian form is what the card stores; the Uzbek form is what an Uzbek-language manager sees)

| RU | UZ |
|---|---|
| `Ташкент` | `Toshkent` |
| `Андижанская` | `Andijon` |
| `Бухарская` | `Buxoro` |
| `Джизакская` | `Jizzax` |
| `Кашкадарьинская` | `Qashqadaryo` |
| `Навоийская` | `Navoiy` |
| `Наманганская` | `Namangan` |
| `Самаркандская` | `Samarqand` |
| `Сурхандарьинская` | `Surxondaryo` |
| `Сырдарьинская` | `Sirdaryo` |
| `Ташкентская` | `Toshkent v.` |
| `Ферганская` | `Farg'ona` |
| `Хорезмская` | `Xorazm` |
| `Каракалпакстан` | `Qoraqalpog'iston` |

**Blood type picker** — `I+` `I-` `II+` `II-` `III+` `III-` `IV+` `IV-` are identical in both languages; only the last option differs:

| RU | UZ |
|---|---|
| `Не знаю` | `Bilmayman` |

**Country picker options**

| RU | UZ |
|---|---|
| 🇺🇿 `Узбекистан` (+998) | `O'zbekiston` |
| 🇰🇿 `Казахстан` (+7) | `Qozog'iston` |
| 🇺🇦 `Украина` (+380) | `Ukraina` |
| 🇲🇩 `Молдова` (+373) | `Moldova` |
| 🇷🇺 `Россия` (+7) | `Rossiya` |
| 🇹🇷 `Турция` (+90) | `Turkiya` |
| 🇰🇬 `Кыргызстан` (+996) | `Qirg'iziston` |
