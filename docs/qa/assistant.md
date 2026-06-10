---
name: qa-assistant
description: Use when the manager asks about the ❓ assistant tab — what it can answer (the Calling and Potential features), how to ask a question, the thinking animation, conversation memory, the error banners, and what happens on leaving the tab.
---

# The assistant — ❓ tab

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

## 1. What it is

The ❓ tab is an in-bot assistant that answers questions about the two bot features — the Calling list and the Potential pipeline (what a card means, what a button does, how a flow works). It answers NOTHING else: asked about the Mini App form, deployment, or any outside topic, it politely replies — in the manager's language — that it only answers about the Calling and Potential features (the phrase is fixed by the assistant's instructions; it is not a button). If it does not know something, it says so; if the question is ambiguous, it asks to clarify instead of guessing.

Opening the ❓ tab shows a welcome message that introduces the Potential pipeline and suggests example questions (verbatim text in §"All strings"; Calling questions are answered too, even though the welcome highlights Potential). The manager just types under it:

```
❓ Assistant

Potential candidates — we walk the girls from first contact
to the flight: period → COCs → analyses → doctor → DIF → flight.

If you are here for the first time — ask:
"How do I work with potential candidates correctly?"

Or ask:
• What does a button or status mean?
• How do I assign treatment / analyses?
• What to do when something is overdue?
• When to send to the calling list or the archive?

Type your question 👇
```

## 2. How to ask

1. Type a question in plain language — there are no buttons on this tab.
2. While the assistant is thinking, a single status message animates in TWO honest phases: first a short ⏳ "starting up" phrase while the assistant boots, then one of ~30 playful "thinking" phrases (searching the documentation, reading the specs, almost ready, …). In both phases the trailing dots walk (`.` → `..` → `...`) about every 1.5 seconds; the thinking phrase itself changes about every 6 seconds. Occasionally the status briefly shows a ⏳ "retrying" or 🔄 "context is compacting" line — nothing to do, the answer still arrives by itself. The ⏳ "starting up" phrase and the retry/compacting lines are shared with text normalization — see potential-llm-normalization §"All strings".
3. The status message is then replaced by the answer — one formatted reply, no live word-by-word typing.
4. The assistant remembers the WHOLE conversation of THIS visit — including what it looked up to answer earlier questions — so follow-ups keep full context. The memory is cleared when the manager leaves the ❓ tab and on `/start`.
5. A rare memory hiccup is invisible: the assistant may forget the visit's earlier turns, but it ALWAYS answers the current question.

## 3. What the answer looks like

- **Formatting shows.** Important terms appear in **bold** or *italic*, and a referenced button name appears as a highlighted chip (e.g. `[🟢 Flown]`) — the manager never sees raw `*` or `` ` `` symbols.
- **Headings show as bold.** A section heading is shown as a **bold heading** with the `#` marks removed — the manager never sees raw `#` characters.
- **The full answer always arrives.** A long answer is delivered as several consecutive messages, each complete — nothing is cut off and the manager is never left without a reply.
- **Language follows the question** — a Russian question gets a Russian answer, an Uzbek question gets an Uzbek answer.

## 4. While it is thinking

- Any message sent while the assistant is still thinking gets the ❗ "wait for the model's reply" notice; both the message and the notice disappear after a few seconds, and the pending answer still arrives.
- A photo, sticker, video or voice message instead of text gets the ✍️ "send it as text" notice — also auto-removed after a few seconds.

Both notices are shared strings — see potential-llm-normalization §"All strings".

## 5. If something goes wrong

On a failure a ⚠️ banner appears instead of the answer. Every banner means the same next step: just ask again — the next question types straight away (for the limit banners, after a pause).

| What happened | Banner the manager sees |
|---|---|
| The answering server is busy or overloaded | the ⚠️ "server temporarily unavailable" banner |
| The assistant hung and never answered | the ⚠️ "Claude did not answer, try again" banner |
| Too many requests right now | the ⚠️ "request limit reached, try later" banner |
| The day's allowance is used up | the ⚠️ "daily limit reached, tell the developer" banner |
| Access failure | the ⚠️ "access failure, tell the developer" banner |
| Any other failure, or an empty answer | the assistant's own ⚠️ "could not answer — ask again" banner (§"All strings") |

The five shared ⚠️ banners are owned by potential-llm-normalization §"All strings" — the assistant tab shows the same texts.

## 6. Leaving the tab

Pressing 📞 or 💎 deletes the whole question-and-answer conversation from the chat and clears the assistant's memory of the visit. The next visit to ❓ starts fresh with the welcome message.

## All strings (RU / UZ)

Only the strings OWNED by this tab are listed here. The ⏳ "starting up" phrase, the ⏳ retry / 🔄 compacting status lines, the five shared ⚠️ error banners and the ❗/✍️ notices live in potential-llm-normalization §"All strings" — the assistant tab shows the same texts. The rotating "thinking" phrases are decorative and not listed.

**Welcome message** (shown on opening the ❓ tab; `<br>` = line break, `<b>…</b>` shows as bold)

| RU | UZ |
|---|---|
| `❓ <b>Помощник</b><br><br><b>Потенциальные анкеты</b> — ведём девушек от первого контакта до вылета: месячные → КОКи → анализы → врач → ДИФ → перелёт.<br><br>Если вы здесь впервые — спросите:<br>«Как правильно работать с потенциальными анкетами?»<br><br>Или спрашивайте:<br>• Что значит кнопка или статус?<br>• Как назначить лечение / анализы?<br>• Что делать если просрочено?<br>• Когда отправлять в обзвон или архив?<br><br>Напишите вопрос 👇` | `❓ <b>Yordamchi</b><br><br><b>Potensial anketalar</b> — qizlarni birinchi kontaktdan uchishgacha olib boramiz: hayz → KOK → tahlillar → shifokor → DIF → parvoz.<br><br>Agar siz bu yerda birinchi marta bo'lsangiz — so'rang:<br>«Potensial anketalar bilan qanday ishlash kerak?»<br><br>Yoki savol bering:<br>• Tugma yoki holat nimani anglatadi?<br>• Davolanish / tahlillarni qanday belgilash?<br>• Muddati o'tgan bo'lsa nima qilish kerak?<br>• Qachon obzvonga yoki arxivga jo'natish kerak?<br><br>Savolingizni yozing 👇` |

**Banner**

| RU | UZ |
|---|---|
| `⚠️ Не получилось ответить. Задайте вопрос ещё раз.` | `⚠️ Javob berib bo'lmadi. Savolni qaytadan yuboring.` |
