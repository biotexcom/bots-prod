# Ad Intake — Public Lead Form (Telegram)

> **STRICT RULE — READ FIRST.** This document describes the COMPLETE behaviour
> of the public ad-intake bot exactly as a woman sees it in Telegram. It is for
> managers and the owner — people who only ever see the chat, not the program
> behind it. Every screen, button, message, validation and pop-up is listed,
> bilingual (Russian / Uzbek). The bot picks the language automatically from the
> phone's Telegram language: Uzbek phones see the Uzbek texts, everyone else
> sees Russian. If the chat ever differs from this document, this document is
> wrong and must be updated — the chat is the truth.

This bot is the public entry point for women who answer a Telegram
advertisement. A woman leaves a short application (name, age, phone); the
application becomes a lead that a trainee will later call. The bot never shows
anything technical — only friendly questions and confirmations.

---

## 1. Who sees this form

- **Ordinary women** (anyone who is NOT a manager or trainee) → see this form.
- **A manager or trainee** — even a switched-off one — **never** sees this form;
  their normal work bot opens for them instead. So if a manager opens the bot to
  "check it", she will NOT see the woman's form — that is correct.
- **Anonymous forwards** from a channel (a message with no real sender) are
  ignored.
- It works only in a **one-on-one private chat** with the bot.

---

## 2. The very first screen — «/start»

When a woman opens the bot or sends «/start», she ALWAYS sees the same welcome
message with one button under it. «/start» never refuses her and never says
"you already applied" — it always shows this welcome screen fresh. (Any earlier
welcome or question messages from the bot are quietly removed first, so the chat
does not pile up.)

```
Здравствуйте! 🌸 Спасибо, что заинтересовались нашей программой.
Анкета займёт 1 минуту — менеджер сам вам перезвонит. 📞

Кого мы приглашаем:
👶 Суррогатное материнство — женщины 18–38 лет:
   • есть хотя бы один свой здоровый ребёнок
   • сама здорова
   • не более одного кесарева сечения
💚 Донор — женщины до 31 года включительно

🔒 Все данные строго конфиденциальны. Никто, кроме менеджера, не увидит.

Чтобы начать заново — нажмите 👉 /start
Чтобы продолжить, нажмите кнопку ниже 👇

[ 📝 Оставить заявку ]
```

Uzbek version:

```
Assalomu alaykum! 🌸 Dasturimizga qiziqqaningiz uchun rahmat.
Anketa 1 daqiqa vaqt oladi — menejer o'zi sizga qo'ng'iroq qiladi. 📞

Biz kimni taklif qilamiz:
👶 Surrogat onalik — 18–38 yoshli ayollar:
   • kamida bitta sog'lom farzandi bor
   • o'zi sog'lom
   • bittadan ortiq kesar kesimi bo'lmagan
💚 Donor — 31 yoshgacha bo'lgan ayollar

🔒 Barcha ma'lumotlar maxfiy. Menejerdan boshqa hech kim ko'rmaydi.

Qaytadan boshlash uchun 👉 /start
Davom etish uchun quyidagi tugmani bosing 👇

[ 📝 Ariza qoldirish ]
```

Two phrases are shown in **bold** in the chat: "Кого мы приглашаем" / "Biz kimni
taklif qilamiz" and "Чтобы начать заново — нажмите" / "Qaytadan boshlash uchun".
The rest of the welcome, including the first line, is normal text.

---

## 3. Tapping «📝 Оставить заявку»

When she taps the button, the welcome message stays on screen but its button
disappears (so she cannot tap it twice). Then:

**If she has NOT applied in the last 24 hours** — the form begins (section 4).

**If she already applied within the last 24 hours** — the welcome text stays
(its button removed) and the bot sends a SEPARATE short notice below:

| RU | UZ |
|---|---|
| Вы уже оставили заявку 🙌 менеджер скоро свяжется с вами. | Siz allaqachon ariza qoldirgansiz 🙌 menejer tez orada bog'lanadi. |

She cannot send a second application until 24 hours have passed since her last
one. After 24 hours, tapping the button starts a fresh form normally.

---

## 4. The form — three questions

The form is three questions asked one after another. The same message updates to
the next question as she answers (her own answer disappears from the chat after
each step). Under every question there is one button:
«✖️ Отмена» / «✖️ Bekor qilish».

### 4.1 Name

| RU | UZ |
|---|---|
| **Как вас зовут? 😊 Напишите, пожалуйста, ваше имя.** | **Ismingiz nima? 😊 Iltimos, ismingizni yozing.** |

The whole line is shown in bold. The name must be letters only (Russian or
Latin, spaces, "-" and "'" allowed), 2–60 characters. Each word is shown with a
capital first letter (e.g. "гулнора" is saved and shown as "Гулнора"). If it is
wrong:

| RU | UZ |
|---|---|
| Имя — только буквами, от 2 до 60 символов 🙏 | Ism — faqat harflar bilan, 2 dan 60 belgigacha 🙏 |

### 4.2 Age

| RU | UZ |
|---|---|
| **Сколько вам полных лет?** | **Necha yoshga to'ldingiz?** |

Shown in bold. She must type a number. If it is not a number:

| RU | UZ |
|---|---|
| Возраст напишите цифрами, например 27. | Yoshni raqam bilan yozing, masalan 27. |

Allowed age is **18 to 38 inclusive**. If the age is outside this range, the bot
politely declines and the form ends here (nothing is saved as a lead):

| RU | UZ |
|---|---|
| Спасибо, что обратились! 🌸 К сожалению, по условиям программы мы не можем вас принять. Желаем вам всего доброго 💛 | Murojaatingiz uchun rahmat! 🌸 Afsuski, dastur shartlariga ko'ra sizni qabul qila olmaymiz. Sizga ezgu tilaklar 💛 |

### 4.3 Phone

| RU | UZ |
|---|---|
| **📞 Ваш номер телефона**<br>Менеджер наберёт вас по мобильной связи (обычный звонок, не Telegram).<br>Например: 998 90 123 45 67 | **📞 Telefon raqamingiz**<br>Menejer sizga oddiy qo'ng'iroq qiladi (Telegram emas, mobil aloqa).<br>Masalan: 998 90 123 45 67 |

Only the first line («📞 Ваш номер телефона» / «📞 Telefon raqamingiz») is bold.
She types the number herself (there is no "share my contact" button). It must be
a valid Uzbek number — both mobile and city/regional (landline) numbers are
accepted; foreign numbers and junk are rejected. Because only an Uzbek number is
accepted, every ad lead can be called and lands straight in a trainee's call
list. If it is not valid (the on-screen hint mentions a mobile number as the
example, but any valid Uzbek number passes):

| RU | UZ |
|---|---|
| Нужен узбекский мобильный номер 🇺🇿<br>Например: 998 90 123 45 67 | O'zbek mobil raqami kerak 🇺🇿<br>Masalan: 998 90 123 45 67 |

### 4.4 If she sends the wrong KIND of message during a question

If, at any of the three questions, she sends a photo / video / voice / file
instead of typing text, the bot replies with a short hint and then removes BOTH
her message and the hint after 3 seconds, so the question stays clean and she can
simply type:

| RU | UZ |
|---|---|
| ✍️ Отправьте, пожалуйста, текстом | ✍️ Iltimos, matn ko'rinishida yuboring |

---

## 5. Check-and-confirm screen

After the phone is accepted, the bot shows everything she entered with two
buttons:

```
Проверьте, всё ли верно 👇

👤 Имя: Гулнора
🎂 Возраст: 27
📞 Телефон: +998901234567

[ ✅ Отправить ]
[ ✏️ Исправить ]
```

| RU | UZ |
|---|---|
| Проверьте, всё ли верно 👇 | Hammasi to'g'rimi, tekshiring 👇 |
| 👤 Имя: … 🎂 Возраст: … 📞 Телефон: … | 👤 Ism: … 🎂 Yosh: … 📞 Telefon: … |

The name and age are shown in bold; the phone is shown the way it can be copied.

If on this screen she sends any plain message instead of using the buttons, the
bot gently reminds her (the reminder and her message both disappear shortly
after):

| RU | UZ |
|---|---|
| 👆 Используйте кнопки меню | 👆 Menyu tugmalaridan foydalaning |

---

## 6. Correcting the data — «✏️ Исправить»

Tapping «✏️ Исправить» / «✏️ To'g'rilash» opens the correction menu:

```
Что исправить?

👤 Имя: Гулнора
🎂 Возраст: 27
📞 Телефон: +998901234567

[ ✏️ Имя ]   [ ✏️ Возраст ]
[ ✏️ Номер ]
[ ⬅️ Назад ]
```

| Button RU | Button UZ |
|---|---|
| ✏️ Имя | ✏️ Ism |
| ✏️ Возраст | ✏️ Yosh |
| ✏️ Номер | ✏️ Raqam |
| ⬅️ Назад | ⬅️ Orqaga |

| Menu title RU | Menu title UZ |
|---|---|
| Что исправить? | Nimani to'g'rilaymiz? |

- Tapping a field re-asks that single question (same texts and rules as
  section 4). After she re-enters it, she goes straight **back to the
  check-and-confirm screen** (section 5) with the new value.
- «⬅️ Назад» returns to the check-and-confirm screen without changing anything.
- **«✖️ Отмена» while re-typing one field** returns her to the
  check-and-confirm screen (NOT to the welcome) — her already-entered data is
  kept, nothing is lost.

---

## 7. «✖️ Отмена» during the main form

If she taps «✖️ Отмена» while answering name / age / phone (before reaching the
confirm screen), the form is dropped: the question message is removed and the
welcome message gets its «📝 Оставить заявку» button back, so she can start over
at any time. She can begin → cancel → begin → cancel as many times as she likes;
the button always comes back.

---

## 8. Sending the application — «✅ Отправить»

When she taps «✅ Отправить» / «✅ Yuborish», the bot decides what to do based on
whether this phone number is already known.

### 8.1 She is brand-new (or her phone is not in the system)
A fresh application is created and assigned to a trainee. She sees:

| RU | UZ |
|---|---|
| Спасибо, {имя}! 🌸 Ваша заявка принята ✅<br>С вами свяжется наш менеджер **{менеджер}** в рабочее время:<br>🕐 Пн–Пт, 13:00–20:00 (Ташкент). Хорошего дня! ☀️ | Rahmat, {ism}! 🌸 Arizangiz qabul qilindi ✅<br>Menejerimiz **{menejer}** ish vaqtida siz bilan bog'lanadi:<br>🕐 Du–Ju, 13:00–20:00 (Toshkent). Kuningiz xayrli o'tsin! ☀️ |

If for some reason no manager can be assigned at that moment, the same message is
shown WITHOUT the manager's name:

| RU | UZ |
|---|---|
| Спасибо, {имя}! 🌸 Ваша заявка принята ✅<br>С вами свяжется наш менеджер в рабочее время:<br>🕐 Пн–Пт, 13:00–20:00 (Ташкент). Хорошего дня! ☀️ | Rahmat, {ism}! 🌸 Arizangiz qabul qilindi ✅<br>Menejerimiz ish vaqtida siz bilan bog'lanadi:<br>🕐 Du–Ju, 13:00–20:00 (Toshkent). Kuningiz xayrli o'tsin! ☀️ |

### 8.2 Her number is already on the calling list
If her number is already waiting to be called (not yet finished), no duplicate is
created — her existing record is refreshed and moved back to the **top** of the
trainee's calling list as a fresh lead. She sees the same "application accepted"
message as 8.1.

### 8.3 A manager is already working with her
If a manager is already actively handling her (she has moved past calling into
the selection stage), no new application is created and she sees:

| RU | UZ |
|---|---|
| Вы уже у нас 🙌 С вами работает менеджер **{менеджер}**. Она скоро свяжется с вами. | Siz allaqachon bizdasiz 🙌 Siz bilan menejer **{menejer}** ishlayapti. U tez orada bog'lanadi. |

### 8.4 She was in the archive before
If her number was previously archived (declined / closed), a brand-new
application is created (the old archived record stays closed) and she sees the
"application accepted" message from 8.1.

### 8.5 If sending fails
If something goes wrong while saving, she is told plainly and the «✅ Отправить»
button stays so she can try again:

| RU | UZ |
|---|---|
| Что-то пошло не так, попробуйте позже. Менеджер уведомлён 🙏 | Nimadir xato ketdi, keyinroq urinib ko'ring. Menejer xabardor qilindi 🙏 |

---

## 9. After the form is finished

Once the form is finished — whether the application was accepted (8.1–8.4) OR she
was declined by age (4.2) — if she keeps writing anything in the chat (text,
photo, video, anything), the bot answers once with a short hint and then removes
BOTH her message and the hint after 3 seconds, keeping the chat clean:

| RU | UZ |
|---|---|
| Анкета уже отправлена ⏳ Дождитесь ответа менеджера.<br>Повторно отправить можно через 24 часа — нажмите /start | Ariza allaqachon yuborilgan ⏳ Menejer javobini kuting.<br>Qayta yuborish 24 soatdan keyin — /start bosing |

She can start over at any time by sending «/start» (section 2). The 24-hour
limit only applies after an application was actually **accepted** (8.1–8.4):
then «📝 Оставить заявку» shows the "you already applied" notice (section 3) for
24 hours. A woman who was **declined by age** is NOT held for 24 hours — she may
start a fresh form again immediately via «/start» (for example if she mistyped
her age), even though, until she does, the hint above still appears if she keeps
writing.

If she leaves the chat in the middle of the form and comes back much later (after
a long time), the bot simply shows the welcome screen again so she can start
cleanly.

---

## 10. How a lead reaches a trainee for calling

A new (or refreshed) application is handed to a trainee automatically. The system
prefers trainees who are marked as "receives advertising leads"; among them it
picks the one who has waited longest for a new advertising lead. If none are
marked, it picks among all active trainees the same way.

---

## 11. How a fresh ad lead looks in the trainee's calling list

> This section describes what the **trainee** sees once the woman becomes a lead.
> Bilingual (Russian / Uzbek), shown in the trainee's language.

### 11.1 At the top of the list with a Telegram icon

- A woman who just came from the advertisement appears at the **very top** of her
  trainee's calling list, above all ordinary contacts.
- On her button there is a small **Telegram icon** instead of a number, so the
  trainee instantly sees this is a fresh advertising lead.
- This happens the first time the list opens (on «Старт» or the «Новые 10» button)
  — there is no live insert into an already-open list.
- If there are several fresh ad leads, there are several such buttons at the top,
  each opens on tap as usual.

```
[📱]  2   3   4   5
 6    7   8   9   10
```
(the first button is a fresh ad lead with the Telegram icon; the rest are normal
numbers)

### 11.2 After the first call — an ordinary number

- As soon as the trainee makes the **first real call** (any real result — picked
  up or not; the technical failures "no money" / "all lines busy" do NOT count as
  a call), the woman becomes an **ordinary numbered** contact.
- The icon **never** comes back — even if she later returns to the queue for a
  repeat call.
- If the SAME woman applies again from the advertisement while she is still at the
  calling stage, she rises **back to the top with the icon** once more.

### 11.3 "Previously archived" note on her card

- If her phone matches one or more **previously archived** records, a small note
  appears at the bottom of her calling card. The reason line is a **tappable
  expandable quote** — collapsed by default, tap to read the full reason:

```
🗑 Ранее была в архиве (3 раза)
▎ 21.05.2026 — камни в почках   ⌄
```

- The header shows the total number of archived records: the count appears only
  when there is more than one, with correct Russian grammar — "(2 раза)", "(3
  раза)", "(5 раз)" — and Uzbek "(N marta)".
- Below it is **one** expandable quote line for the **most recent** archive: the
  date and the reason. Older archives are not shown.
- The reason inside the quote is the exact reason that was recorded when she was
  archived. It is chosen as follows:
  - If she was archived **from the selection stage** ("Потенциальные"), the
    recorded reason text is shown — in her language when available:
    - archived by an automatic criterion → "Возраст", "Кесарево" or "Без детей";
    - archived as "Готовая" because a negative event happened (e.g. a doctor's
      refusal) → the text of that event;
    - archived with the manager's own written reason → that exact text (e.g.
      "камни в почках").
  - If she was archived **from the calling stage**, the reason is the trainee's
    short label: "Не интересно", "Номер не существует", "Неправильно набранный
    номер", "Мужчина", or "мёртвый номер".
  - Only in the rare case the recorded reason has no text (or cannot be
    recognised) does it show simply "архив" (Uzbek "arxiv"). It is never empty
    and never an error.
- The bot **never** skips such a woman automatically — the trainee reads the note
  and decides whether to call her or archive her again.

### 11.4 Bilingual texts

| Surface | Russian | Uzbek |
|---|---|---|
| Button mark | (icon only) | (icon only) |
| Archive header (once) | 🗑 Ранее была в архиве | 🗑 Avval arxivda bo‘lgan |
| Archive header (N times) | 🗑 Ранее была в архиве (N раз/раза) | 🗑 Avval arxivda bo‘lgan (N marta) |
| Reason — criterion: age | Возраст | Yosh |
| Reason — criterion: cesarean | Кесарево | Kesarcha |
| Reason — criterion: no children | Без детей | Bolalar yo‘q |
| Reason — negative event / manager | (the text recorded at archiving) | (the text recorded at archiving) |
| Reason — calling: not interested | 👎 Не интересно | 👎 Qiziq emas |
| Reason — calling: number doesn't exist | 🚫 Номер не существует | 🚫 Raqam mavjud emas |
| Reason — calling: wrong number | ❌ Неправильно набранный номер | ❌ Noto‘g‘ri raqam |
| Reason — calling: man | 👨 Мужчина | 👨 Erkak |
| Reason — calling: dead number | мёртвый номер | ishlamaydigan raqam |
| Reason fallback (rare, no text) | архив | arxiv |

---

## 12. Full list of button labels

| Action | RU | UZ |
|---|---|---|
| Start the application | 📝 Оставить заявку | 📝 Ariza qoldirish |
| Cancel | ✖️ Отмена | ✖️ Bekor qilish |
| Send | ✅ Отправить | ✅ Yuborish |
| Correct | ✏️ Исправить | ✏️ To'g'rilash |
| Correct name | ✏️ Имя | ✏️ Ism |
| Correct age | ✏️ Возраст | ✏️ Yosh |
| Correct phone | ✏️ Номер | ✏️ Raqam |
| Back | ⬅️ Назад | ⬅️ Orqaga |

---

## 13. Privacy and language

- All data she enters is confidential; only her assigned manager sees it.
- The language (Russian or Uzbek) is chosen automatically from her Telegram
  language and applies to every message and button above.
- Working hours quoted to the woman: Mon–Fri, 13:00–20:00 (Tashkent time).
