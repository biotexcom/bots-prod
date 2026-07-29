---
name: potential-doctor-questions
description: Use when the manager asks how to ask the doctor about a girl before any analyses, whether she can ask about a girl who has not been sent to the lab yet, what the 🔵 🥼 "question to the doctor" line on the card means, why her question turned 🟢 green or 🔴 red, where the doctor's answer arrives, why she can ask the doctor again while he is silent, why a decision does not arrive as a message, why a girl can no longer be sent as a surrogate or a donor after the doctor answered, why a stopped card now shows only three buttons, what the popup "the doctor refused before the analyses" means, or whether she should ask the doctor about the donor programme herself.
---

# Asking the doctor about a girl before any analyses

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis,
> popups. NO code, NO variable names, NO database columns, NO programming terms.

## Why this exists

Before this, the manager could only reach a doctor about a girl who had ALREADY passed
the lab and had a case with him. But most real questions come much earlier: *can she
enter at all with this diagnosis? she was in the programme two years ago — may she come
back? she was rejected for surrogacy, what about donor?* Sending her through the whole
lab workup only to hear "no" wastes weeks of her time and the clinic's money — and the
doctors themselves complained that managers do not pre-ask.

So the manager can now ask the doctor about ANY girl already in the candidates
pipeline, at any moment, with no lab step first. The doctor answers in his own
group in his own words; the bot records his ruling on her card and closes
whatever he closed.

## How to ask

The manager just writes her question in the girl's 🧪 dialog — "can we take her as a
surrogate with hypertension?", "she gave birth in March 2024, can she come back?" — and
confirms it on the ✅ screen like every other action. The assistant sends it; nothing
else is needed.

Three things must be right before it goes out, and the assistant will ask for whichever
is missing:

- **her exact surname and name.** They are checked against her card. If they differ, the
  CARD is fixed first through ✏️ — the doctor must be able to match the question to a
  real person, and a name he cannot place is a question he cannot answer.
- **the programme** — surrogacy, donor, or both. If nothing in her card or history says,
  the assistant asks once.
- **her age**, from the card. Missing → the assistant asks for the exact age.

For a REPEAT-entry question (she was in a programme before) two more facts are mandatory:
**when she gave birth** (month and year) and **whether it was a caesarean**. The doctor
cannot rule on a repeat entry without them, so the assistant will not send until it has
both. A pre-entry HEALTH question needs neither.

Photos of paper records the manager drops in the dialog travel with the question
automatically.

## What the manager sees afterwards

The girl's card gets one new line:

```
🔵 🥼 20 Jul · waiting for the conclusion
▸ Can we take her as a surrogate with hypertension?
```

The line is blue 🔵 while the doctor has not answered. It is passive — no reminders, no
pings. Her question itself sits in the expandable block under it, which is what makes
the blue line mean something: without it "waiting for the conclusion" says nothing about
what she is waiting for.

It is the doctor's OWN line. Whether she sent him her analyses or asked him a question,
the manager sees ONE blue line per doctor, worded the same way — never two.

When he answers, the line changes colour and his answer replaces the question:

```
🟢 🥼 21 Jul · (a green tick day)
▸ Fits the programme

  One kidney is not a contraindication, function is preserved.

🔴 🥼 21 Jul · (a red day)
▸ Does not fit the programme

  With one kidney it is not possible.
```

Green 🟢 = he allowed it, red 🔴 = he refused. The first line of the block names the
outcome, so the manager reads it without opening the block; his own words are below it.
The question is not repeated under its answer — she asked it, she remembers it, and a
second copy only makes the block longer.

**The decision does NOT arrive as a message.** It is not in the correspondence thread and
there is no 💬 badge and no "read" button for it. That is deliberate: a decision about
the girl belongs on her card, where it stays; a message would need acknowledging and then
scroll away. Everything that is NOT a decision — "she will be late", "please look at her
ultrasound" — still lives in the thread with its read button.

An allow here is **provisional**: it means "by what we know today she fits". The real
verdict still comes after the analyses.

## Ask again while he is silent

A question, once asked, is waited for — there is no taking it back. While he has not
answered, the manager may ask more: "and she had a miscarriage last year, does that
change it?" A follow-up does NOT open a second line — it joins the question already on
his line, inside the same expandable block, and his single answer closes them all.

**Why it works this way.** Refusing the follow-up did not stop her asking — it pushed her
into ordinary correspondence, where his reply landed in the thread as a message, and the
card kept no trace of the decision. One line that grows is honest; a refusal that
redirects her elsewhere is not.

## What a refusal closes

The doctor's "no" is not just a note — it closes that programme for her, exactly as a
real rejection would:

| What he refused | What the manager sees |
|---|---|
| Donor | The 🥼🥼 second-doctor button turns red; donor sends are refused with the usual "the doctor refused — she cannot be a donor" popup |
| Surrogacy, donor still open by age | The 💉 DIF button turns red; her 🧪 analyses stay ALIVE — a donor workup is still possible |
| Both programmes | FULL STOP — the card keeps only three buttons |

After a surrogacy refusal the assistant will POINT OUT that the donor road may still be
open by age — but it will not ask the doctor by itself. That is deliberate: only the
manager decides which programme a girl is offered, and an automatic second question would
put words in her mouth.

## The stopped card

A girl the doctor stopped keeps her WHOLE keyboard. Every action that is no longer
possible turns red, and pressing one pops a short note saying why — nothing
disappears from the screen. Three things stay live: ✏️ Edit · 🗑 To archive ·
◀ To the list.

**Why buttons are never taken away.** A card that loses its buttons leaves the
manager guessing what happened to them — she cannot tell a stopped girl from a
half-loaded screen. Keeping the grid and colouring it red says the same thing out
loud: this action existed, it is closed now, and here is the reason.

What the note says depends on WHY the door is shut, not on which button was pressed:

- the doctor refused BEFORE the analyses → "the doctor refused before the analyses — she
  can only go to the archive";
- the doctor refused after them, and he recorded his reasoning → the note quotes HIS
  OWN words, so the manager reads the actual reason rather than a generic sentence;
- refused with nothing recorded → "work with this girl is finished — the action is
  not available";
- she is over 40 → "the girl is over 40, she cannot be a surrogate".

## All strings (RU / UZ)

**Card line**

| Meaning | RU | UZ |
|---|---|---|
| The blue doctor line, on the day it was sent or asked | ждём заключение | xulosani kutyapmiz |
| The same line once it has been waiting (N = days) | ждём заключение N дн. | xulosani kutyapmiz N kun |

**The first line of the expandable block, once he answered**

| Meaning | RU | UZ |
|---|---|---|
| He allowed her into the programme | Подходит в программу | Dasturga to'g'ri keladi |
| He refused her | Не подходит в программу | Dasturga to'g'ri kelmaydi |

**Popups**

| Meaning | RU | UZ |
|---|---|---|
| Refused before the analyses (full stop) | 🔴 Врач отказал до анализов — девушку можно только в архив | 🔴 Shifokor tahlillargacha rad etdi — qizni faqat arxivga |
| Surrogacy closed before the analyses (DIF red) | 🔴 Врач отказал в программе сурмама — ДИФ закрыт | 🔴 Shifokor surmama dasturini rad etdi — DIF yopiq |
| Refused after the analyses (the shipped stop) | 🔴 Врач отказал — девушку можно только в архив | 🔴 Shifokor rad etdi — qizni faqat arxivga |
| A door shut by the doctor, quoting his own words | ⚠️ Врач отказал: {его слова} | ⚠️ Shifokor rad etdi: {uning so'zlari} |
| A door shut with no words recorded | ⚠️ Работа с девушкой завершена — действие недоступно | ⚠️ Qiz bilan ish yakunlangan — amal mavjud emas |
| A door shut by age | ⚠️ Девушка старше 40, не может быть сурмамой | ⚠️ Qiz 40 yoshdan katta, surmama bo'la olmaydi |

**Buttons on a stopped card**

| Meaning | RU | UZ |
|---|---|---|
| Edit the questionnaire | ✏️ Изменить | ✏️ O'zgartirish |
| To the archive | 🗑 В архив | 🗑 Arxivga |
| Back to the list | ◀ К списку | ◀ Ro'yxatga qaytish |
