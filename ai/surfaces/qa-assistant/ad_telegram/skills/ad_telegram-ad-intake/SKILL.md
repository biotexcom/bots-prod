---
name: ad_telegram-ad-intake
description: "Use when the manager asks about the public advertisement form — what a woman who answered the Telegram ad sees in the bot: the welcome screen, the three questions (name, age, phone), the validation rules, the check-and-confirm screen, corrections, cancelling, the 24-hour limit, every possible reply after sending, and how her application reaches a manager's call list."
---

# Ad Intake — Public Lead Form (Telegram)

> **!! STRICT RULE !!**
> This document describes ONLY what the woman sees in her Telegram chat with the bot — buttons, messages, emojis.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

This bot is the public entry point for women who answer a Telegram
advertisement. A woman leaves a short application (name, age, phone); the
application becomes a lead that a manager will later call. The bot never shows
anything technical — only friendly questions and confirmations. The bot picks
the language automatically from the phone's Telegram language: Uzbek phones see
the Uzbek texts, everyone else sees Russian. Every on-screen text below is
referenced in English; the exact wording lives in §"All strings".

---

## 1. Who sees this form

- **Ordinary women** (anyone who is NOT a manager or manager) → see this form.
- **A manager or manager** — even a switched-off one — **never** sees this form;
  their normal work bot opens for them instead. So if a manager opens the bot to
  "check it", she will NOT see the woman's form — that is correct.
- **Anonymous senders** (a message with no real person behind it, e.g. posted as
  a channel) are ignored.
- It works only in a **one-on-one private chat** with the bot.

---

## 2. The very first screen — /start

When a woman opens the bot or sends /start, she ALWAYS sees the same welcome
message with one button under it. /start never refuses her and never says
"you already applied" — it always shows this welcome screen fresh. (Any earlier
welcome or question messages from the bot are quietly removed first, so the chat
does not pile up.)

```
Hello! 🌸 Thank you for your interest in our program.
The form takes 1 minute — the manager will call you back herself. 📞

Who we invite:
👶 Surrogacy — women 18–38 years old:
   • has at least one healthy child of her own
   • healthy herself
   • no more than one cesarean section
💚 Donor — women up to 31 years old inclusive

🔒 All data is strictly confidential. No one but the manager will see it.

To start over — press 👉 /start
To continue, press the button below 👇

[ 📝 Leave an application ]
```

Two phrases are shown in **bold** in the chat: the "Who we invite" heading and
the "To start over — press" phrase. The rest of the welcome, including the
first line, is normal text. The full welcome text (RU / UZ) is in §"All
strings".

---

## 3. Tapping 📝 Leave an application

When she taps the button, the welcome message stays on screen but its button
disappears (so she cannot tap it twice). Then:

- **If she has NOT applied in the last 24 hours** — the form begins (section 4).
- **If she already applied within the last 24 hours** — the welcome text stays
  (its button removed) and the bot sends a SEPARATE short notice below it: the
  "you already left an application" message (§"All strings").

She cannot send a second application until 24 hours have passed since her last
one. After 24 hours, tapping the button starts a fresh form normally.

---

## 4. The form — three questions

The form is three questions asked one after another. The same message updates to
the next question as she answers (her own answer disappears from the chat after
each step). Under every question there is one button — ✖️ Cancel.

### 4.1 Name

The "what is your name" question (§"All strings") is shown fully in bold. The
name must be letters only (spaces, "-" and "'" are also allowed), 2–60
characters, with at least one letter. Each word is saved and shown with a
capital first letter (a name typed in lowercase becomes "Gulnora"). A wrong
name gets the "letters only, 2 to 60" error (§"All strings").

### 4.2 Age

The "how old are you" question (§"All strings") is shown in bold. She must type
a number; anything else gets the "write the age in digits" error (§"All
strings").

Allowed age is **18 to 38 inclusive**. If the age is outside this range, the
bot politely declines with the "we cannot accept you" message (§"All strings")
and the form ends here — nothing is saved as a lead.

### 4.3 Phone

The phone question (§"All strings") — only its first line ("your phone number")
is bold; below it the bot explains the manager will call by ordinary mobile
connection (not Telegram) and shows the example `998 90 123 45 67`. She types
the number herself (there is no "share my contact" button). It must be a valid
Uzbek number — both mobile and city/regional (landline) numbers are accepted;
foreign numbers and junk are rejected. Because only an Uzbek number is
accepted, every ad lead can be called and lands straight in a manager's call
list. A wrong number gets the "need an Uzbek mobile number" error (§"All
strings") — the error wording mentions a mobile number as the example, but any
valid Uzbek number passes.

### 4.4 If she sends the wrong KIND of message

If, at any of the three questions, she sends a photo / video / voice / file
instead of typing text, the bot replies with the ✍️ "please send it as text"
hint (§"All strings") and then removes BOTH her message and the hint after 3
seconds, so the question stays clean and she can simply type. A wrong VALUE
(bad name / age / phone) behaves the same way: the error reply and her message
both vanish after 3 seconds while the question itself stays on screen.

---

## 5. Check-and-confirm screen

After the phone is accepted, the bot shows everything she entered with two
buttons:

```
Check that everything is correct 👇

👤 Name: Gulnora
🎂 Age: 27
📞 Phone: +998901234567

[ ✅ Send ]
[ ✏️ Correct ]
```

The header and the three field lines (RU / UZ) are in §"All strings". The name
and age are shown in bold; the phone is shown the way it can be copied with one
tap.

If on this screen she sends any plain message instead of using the buttons, the
bot gently reminds her with the 👆 "use the menu buttons" line (text pair in
`call-access` — the same reminder the whole bot uses); the reminder and her
message both disappear shortly after.

---

## 6. Correcting the data — ✏️ Correct

Tapping ✏️ Correct opens the correction menu:

```
What should we correct?

👤 Name: Gulnora
🎂 Age: 27
📞 Phone: +998901234567

[ ✏️ Name ]   [ ✏️ Age ]
[ ✏️ Phone ]
[ ⬅️ Back ]
```

The menu title and the button labels are in §"All strings".

- Tapping a field re-asks that single question (same texts and rules as
  section 4). After she re-enters it, she goes straight **back to the
  check-and-confirm screen** (section 5) with the new value.
- ⬅️ Back returns to the check-and-confirm screen without changing anything.
- **✖️ Cancel while re-typing one field** returns her to the check-and-confirm
  screen (NOT to the welcome) — her already-entered data is kept, nothing is
  lost.

---

## 7. ✖️ Cancel during the main form

If she taps ✖️ Cancel while answering name / age / phone (before reaching the
confirm screen), the form is dropped: the question message is removed and the
welcome message gets its 📝 Leave-an-application button back, so she can start
over at any time. She can begin → cancel → begin → cancel as many times as she
likes; the button always comes back.

---

## 8. Sending the application — ✅ Send

When she taps ✅ Send, the bot decides what to do based on whether this phone
number is already known.

### 8.1 She is brand-new (or her phone is not in the system)
A fresh application is created and handed to a manager. She sees the "thank
you, application accepted" message with the manager's name in bold (§"All
strings"). If no manager can take her right now (section 10), the same message
is shown WITHOUT the manager's name (§"All strings") — the application is still
accepted and waits for the next free manager.

### 8.2 Her number is already on the calling list
If her number is already waiting to be called (not yet finished), no duplicate
is created — her existing record is refreshed and rises back to the **top** of
a manager's calling list as a fresh lead. She sees the same "application
accepted" message as 8.1.

### 8.3 A manager is already working with her
If a manager is already actively handling her (she has moved past calling into
the selection stage), no new application is created and she sees the "you are
already with us" message naming that manager (§"All strings").

### 8.4 She was in the archive before
If her number was previously archived (declined / closed), a brand-new
application is created (the old archived record stays closed) and she sees the
"application accepted" message from 8.1.

### 8.5 If sending fails
If something goes wrong while saving, she sees the "the application did not
send — press ✅ Send again" message (§"All strings") and the ✅ Send button
stays so she can try again.

---

## 9. After the form is finished

Once the form is finished — whether the application was accepted (8.1–8.4) OR
she was declined by age (4.2) — if she keeps writing anything in the chat
(text, photo, video, anything), the bot answers once with the "form already
sent, wait for the manager" hint (§"All strings") and then removes BOTH her
message and the hint after 3 seconds, keeping the chat clean.

She can start over at any time by sending /start (section 2). The 24-hour limit
only applies after an application was actually **accepted** (8.1–8.4): then
📝 Leave an application shows the "you already applied" notice (section 3) for
24 hours. A woman who was **declined by age** is NOT held for 24 hours — she
may start a fresh form again immediately via /start (for example if she
mistyped her age), even though, until she does, the hint above still appears if
she keeps writing.

If she leaves the chat in the middle of the form and comes back much later
(after about a day), the bot simply shows the welcome screen again so she can
start cleanly.

---

## 10. How the application reaches a manager

A new (or refreshed) application is handed to a manager automatically, in
turns. ONLY managers marked as "receives advertising leads" take part; among
them the system picks the one who has waited longest for a new advertising
lead. How full her current call list is does not matter — the lead is pinned
to her right away and shows up at the top of her NEXT list. Other managers
never receive advertising leads. Only when no advertising manager is switched
on at all is the application accepted and left **waiting**: the first
advertising manager to build a new list picks it up.

What the manager then sees is described in the calling-side documents: the
fresh ad lead appears at the **top** of the call list with a megaphone badge
`📣` instead of a position number (see `call-batch-list`), and if the woman was
archived before, her card carries the small 🗑 "was in archive earlier" note
(see `call-calling`).

---

## All strings (RU / UZ)

Placeholders: `{name}` — the woman's name, `{age}` — her age, `{phone}` — her
phone, `{manager}` — the manager's name. Bold parts are marked `<b>…</b>`,
line breaks `<br>`, copyable text `<code>…</code>` — exactly as shown in the
chat.

**The welcome message**

| RU | UZ |
|---|---|
| `Здравствуйте! 🌸 Спасибо, что заинтересовались нашей программой.<br>Анкета займёт 1 минуту — менеджер сам вам перезвонит. 📞<br><br><b>Кого мы приглашаем:</b><br>👶 Суррогатное материнство — женщины 18–38 лет:<br>   • есть хотя бы один свой здоровый ребёнок<br>   • сама здорова<br>   • не более одного кесарева сечения<br>💚 Донор — женщины до 31 года включительно<br><br>🔒 Все данные строго конфиденциальны. Никто, кроме менеджера, не увидит.<br><br><b>Чтобы начать заново — нажмите</b> 👉 /start<br>Чтобы продолжить, нажмите кнопку ниже 👇` | `Assalomu alaykum! 🌸 Dasturimizga qiziqqaningiz uchun rahmat.<br>Anketa 1 daqiqa vaqt oladi — menejer o'zi sizga qo'ng'iroq qiladi. 📞<br><br><b>Biz kimni taklif qilamiz:</b><br>👶 Surrogat onalik — 18–38 yoshli ayollar:<br>   • kamida bitta sog'lom farzandi bor<br>   • o'zi sog'lom<br>   • bittadan ortiq kesar kesimi bo'lmagan<br>💚 Donor — 31 yoshgacha bo'lgan ayollar<br><br>🔒 Barcha ma'lumotlar maxfiy. Menejerdan boshqa hech kim ko'rmaydi.<br><br><b>Qaytadan boshlash uchun</b> 👉 /start<br>Davom etish uchun quyidagi tugmani bosing 👇` |

**The three questions**

| RU | UZ |
|---|---|
| `<b>Как вас зовут? 😊 Напишите, пожалуйста, ваше имя.</b>` | `<b>Ismingiz nima? 😊 Iltimos, ismingizni yozing.</b>` |
| `<b>Сколько вам полных лет?</b>` | `<b>Necha yoshga to'ldingiz?</b>` |
| `<b>📞 Ваш номер телефона</b><br>Менеджер наберёт вас по мобильной связи (обычный звонок, не Telegram).<br>Например: <code>998 90 123 45 67</code>` | `<b>📞 Telefon raqamingiz</b><br>Menejer sizga oddiy qo'ng'iroq qiladi (Telegram emas, mobil aloqa).<br>Masalan: <code>998 90 123 45 67</code>` |

**Validation errors and the age decline**

| RU | UZ |
|---|---|
| `Имя — только буквами, от 2 до 60 символов 🙏` | `Ism — faqat harflar bilan, 2 dan 60 belgigacha 🙏` |
| `Возраст напишите цифрами, например 27.` | `Yoshni raqam bilan yozing, masalan 27.` |
| `Нужен узбекский мобильный номер 🇺🇿<br>Например: 998 90 123 45 67` | `O'zbek mobil raqami kerak 🇺🇿<br>Masalan: 998 90 123 45 67` |
| `Спасибо, что обратились! 🌸 К сожалению, по условиям программы мы не можем вас принять. Желаем вам всего доброго 💛` | `Murojaatingiz uchun rahmat! 🌸 Afsuski, dastur shartlariga ko'ra sizni qabul qila olmaymiz. Sizga ezgu tilaklar 💛` |
| `✍️ Отправьте, пожалуйста, текстом` | `✍️ Iltimos, matn ko'rinishida yuboring` |

**Check-and-confirm and the correction menu**

| RU | UZ |
|---|---|
| `Проверьте, всё ли верно 👇<br><br>👤 Имя: <b>{name}</b><br>🎂 Возраст: <b>{age}</b><br>📞 Телефон: <code>{phone}</code>` | `Hammasi to'g'rimi, tekshiring 👇<br><br>👤 Ism: <b>{name}</b><br>🎂 Yosh: <b>{age}</b><br>📞 Telefon: <code>{phone}</code>` |
| `Что исправить?<br><br>👤 Имя: <b>{name}</b><br>🎂 Возраст: <b>{age}</b><br>📞 Телефон: <code>{phone}</code>` | `Nimani to'g'rilaymiz?<br><br>👤 Ism: <b>{name}</b><br>🎂 Yosh: <b>{age}</b><br>📞 Telefon: <code>{phone}</code>` |

**Replies after ✅ Send and the post-form hint**

| RU | UZ |
|---|---|
| `Спасибо, {name}! 🌸 Ваша заявка принята ✅<br>С вами свяжется наш менеджер <b>{manager}</b> в рабочее время:<br>🕐 Пн–Пт, 13:00–20:00 (Ташкент). Хорошего дня! ☀️` | `Rahmat, {name}! 🌸 Arizangiz qabul qilindi ✅<br>Menejerimiz <b>{manager}</b> ish vaqtida siz bilan bog'lanadi:<br>🕐 Du–Ju, 13:00–20:00 (Toshkent). Kuningiz xayrli o'tsin! ☀️` |
| `Спасибо, {name}! 🌸 Ваша заявка принята ✅<br>С вами свяжется наш менеджер в рабочее время:<br>🕐 Пн–Пт, 13:00–20:00 (Ташкент). Хорошего дня! ☀️` | `Rahmat, {name}! 🌸 Arizangiz qabul qilindi ✅<br>Menejerimiz ish vaqtida siz bilan bog'lanadi:<br>🕐 Du–Ju, 13:00–20:00 (Toshkent). Kuningiz xayrli o'tsin! ☀️` |
| `Вы уже у нас 🙌 С вами работает менеджер <b>{manager}</b>. Она скоро свяжется с вами.` | `Siz allaqachon bizdasiz 🙌 Siz bilan menejer <b>{manager}</b> ishlayapti. U tez orada bog'lanadi.` |
| `Вы уже оставили заявку 🙌 менеджер скоро свяжется с вами.` | `Siz allaqachon ariza qoldirgansiz 🙌 menejer tez orada bog'lanadi.` |
| `Заявка не отправилась 😔<br>Нажмите «✅ Отправить» ещё раз.` | `Ariza yuborilmadi 😔<br>«✅ Yuborish» tugmasini yana bir marta bosing.` |
| `Анкета уже отправлена ⏳ Дождитесь ответа менеджера.<br>Повторно отправить можно через 24 часа — нажмите /start` | `Ariza allaqachon yuborilgan ⏳ Menejer javobini kuting.<br>Qayta yuborish 24 soatdan keyin — /start bosing` |

**Buttons**

| RU | UZ |
|---|---|
| `📝 Оставить заявку` | `📝 Ariza qoldirish` |
| `✖️ Отмена` | `✖️ Bekor qilish` |
| `✅ Отправить` | `✅ Yuborish` |
| `✏️ Исправить` | `✏️ To'g'rilash` |
| `✏️ Имя` | `✏️ Ism` |
| `✏️ Возраст` | `✏️ Yosh` |
| `✏️ Номер` | `✏️ Raqam` |
| `⬅️ Назад` | `⬅️ Orqaga` |
