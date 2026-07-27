---
name: potential-doctor-questions
description: Use when the manager asks how to ask the doctor about a girl before any analyses, whether she can ask about a girl who has not been sent to the lab yet, what the 🔵 🥼 "question to the doctor" line on the card means, why her question turned 🟢 green or 🔴 red, where the doctor's answer arrives, why the bot says a question is already asked, how to take a question back, why a girl can no longer be sent as a surrogate or a donor after the doctor answered, why a stopped card now shows only three buttons, what the popup "the doctor refused before the analyses" means, or whether she should ask the doctor about the donor programme herself.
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
🔵 🥼 20 Jul · question to the doctor
▸ Question: can we take her as a surrogate with hypertension?
```

The line is blue 🔵 while the doctor has not answered. It is passive — no reminders, no
pings. The full question sits in the expandable block under it.

The same line shows on her row in the list, so an open question is visible without
opening her card.

When the doctor answers, the line changes colour and gains his answer:

```
🟢 🥼 21 Jul · question to the doctor
▸ Question: … / Answer: yes, from March (chief doctor)

🔴 🥼 21 Jul · question to the doctor
▸ Question: … / Answer: no — hypertension (doctor)
```

Green 🟢 = he allowed it, red 🔴 = he refused. Who answered — doctor, chief doctor or
nurse — is written in the answer itself. The answer ALSO arrives in the manager's
message inbox for that girl, with the 💬 badge, so she does not have to watch the card.

An allow here is **provisional**: it means "by what we know today she fits". The real
verdict still comes after the analyses.

## One question at a time

While a question is open, a second one is refused — the answer is "a question is already
asked for this girl". The reason is simple: one doctor, one question, one answer; a
stack of parallel questions in his group is how answers get attached to the wrong one.

If the manager changed her mind before he answered, she can take the question back. The
reason is mandatory and travels to the doctor — he sees why he no longer needs to answer.
The line disappears from her card; the reason stays in her history.

Once he HAS answered, there is nothing to cancel: the ruling is recorded. The manager
simply does not act on it.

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
| The question line wording — to a doctor | вопрос врачу | shifokorga savol |
| The question line wording — to the lab | вопрос лаборатории | laboratoriyaga savol |
| The same line once it has been waiting (N = days) | вопрос врачу N дн. | shifokorga savol N kun |
| ...to the lab | вопрос лаборатории N дн. | laboratoriyaga savol N kun |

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
