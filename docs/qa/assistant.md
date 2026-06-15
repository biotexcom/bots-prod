---
name: qa-assistant
description: Use when the manager asks about the ❓ assistant tab — what it can answer (Calling, Potential, Ads, the Form), how to ask a question, the thinking animation, conversation memory, the error banners, the report button, and what happens on leaving the tab. The report flow itself is in qa-report.
---

# The assistant — ❓ tab

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

## 1. What it is

The ❓ tab is an in-bot assistant that answers questions about the manager-facing bot features — 📞 **Calling**, 💎 **Potential**, 📣 **Ads** (Telegram + WhatsApp leads) and 📋 **the Form** (a girl's anketa) — what a card means, what a button does, how a flow works. It also builds the Potential analytics report (see qa-report). It answers NOTHING outside those topics: asked about the code, deployment, or any outside topic, it politely replies — in the manager's language — that it only answers about Calling, Potential, Ads and the Form (the phrase is fixed by the assistant's instructions; it is not a button). If it does not know something, it says so; if the question is ambiguous, it asks to clarify instead of guessing.

Opening the ❓ tab shows a welcome message that lists the four topic categories and one inline button below it — `📊 Potential report` (the report flow is in qa-report). The manager types a question under it:

```
❓ Assistant

I'll help you understand the bot and build a report. I answer on:

📞 Calling — how the calling goes, statuses, buttons
💎 Potential — guiding the girls through the stages
📣 Ads — leads from Telegram and WhatsApp
📋 Form — the girl's form

Type your question in your own words — for example,
"how does the calling work?" or "what does this icon mean?".

[ 📊 Potential report ]
```

## 2. How to ask

1. Type a question in plain language. The only button on the resting screen is `📊 Potential report` (its flow is in qa-report); everything else is conversational.
2. While the assistant is thinking, a single status message animates in TWO honest phases: first a short ⏳ "starting up" phrase while the assistant boots, then one of ~30 playful "thinking" phrases (searching the documentation, reading the specs, almost ready, …). In both phases the trailing dots walk (`.` → `..` → `...`) about every 1.5 seconds; the thinking phrase itself changes about every 6 seconds. Occasionally the status briefly shows a ⏳ "retrying" or 🔄 "context is compacting" line — nothing to do, the answer still arrives by itself. The ⏳ "starting up" phrase and the retry/compacting lines are shared with text normalization — see potential-llm-normalization §"All strings".
3. The status message is then replaced by the answer — one formatted reply, no live word-by-word typing.
4. The assistant remembers the WHOLE conversation of THIS visit — including what it looked up to answer earlier questions — so follow-ups keep full context. The memory is cleared when the manager leaves the ❓ tab and on `/start`.
5. A rare memory hiccup is invisible: the assistant may forget the visit's earlier turns, but it ALWAYS answers the current question.

**Why a single animated status message and not silence:** an answer can take a few seconds, so the assistant shows one status message that visibly moves (walking dots, changing phrase) instead of a frozen screen. The two honest phases — "starting up" then "thinking" — tell the manager truthfully where it is, and the message is edited in place so the chat never fills with "please wait" lines.

**Why the conversation is remembered within a visit:** follow-up questions ("and what about the overdue ones?") only make sense if the assistant recalls what was just asked. It keeps the whole visit's context — including which skills it opened — so the manager can ask naturally instead of repeating themselves; the memory is wiped on leaving the tab so the next visit starts clean.

## 3. What the answer looks like

- **Formatting shows.** Important terms appear in **bold** or *italic*, and a referenced button name appears as a highlighted chip (e.g. `[🟢 Flown]`) — the manager never sees raw `*` or `` ` `` symbols.
- **Headings show as bold.** A section heading is shown as a **bold heading** with the `#` marks removed — the manager never sees raw `#` characters.
- **The full answer always arrives.** A long answer is delivered as several consecutive messages, each complete — nothing is cut off and the manager is never left without a reply.
- **Language follows the question** — a Russian question gets a Russian answer, an Uzbek question gets an Uzbek answer.

**Why a long answer is split into several messages instead of being cut:** Telegram limits how long one message can be, so rather than truncate a detailed answer with "…", the bot sends it as several complete messages in a row. The manager gets the whole answer; nothing important is lost at a length limit.

## 4. While it is thinking

- Any message sent while the assistant is still thinking gets the ❗ "wait for the model's reply" notice; both the message and the notice disappear after a few seconds, and the pending answer still arrives.
- A photo, sticker, video or voice message instead of text gets the ✍️ "send it as text" notice — also auto-removed after a few seconds.

Both notices are shared strings — see potential-llm-normalization §"All strings".

**Why a "wait" notice and not just dropping the early message:** if the manager fires a second question while the first is still being answered, the bot has to keep working on the first one — but it must not look broken. The ❗ notice says "wait for the reply", then both that notice and the extra message clean themselves up, and the original answer still arrives.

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

**Why the conversation is deleted on leaving:** the ❓ tab is for a focused help session, not a permanent chat log. Wiping the question-and-answer messages keeps the chat clean and means a later visit is not coloured by a stale half-finished conversation — every visit opens fresh from the welcome.

## All strings (RU / UZ)

Only the strings OWNED by this tab are listed here. The ⏳ "starting up" phrase, the ⏳ retry / 🔄 compacting status lines, the five shared ⚠️ error banners and the ❗/✍️ notices live in potential-llm-normalization §"All strings" — the assistant tab shows the same texts. The rotating "thinking" phrases are decorative and not listed.

**Welcome message** (shown on opening the ❓ tab; `<br>` = line break, `<b>…</b>` shows as bold)

| RU | UZ |
|---|---|
| `❓ <b>Помощник</b><br><br>Помогу разобраться в боте и соберу отчёт. Отвечу по темам:<br><br>📞 <b>Звонки</b> — как идёт обзвон, статусы, кнопки<br>💎 <b>Потенциальные</b> — ведение девушек по этапам<br>📣 <b>Реклама</b> — заявки из Telegram и WhatsApp<br>📋 <b>Анкета</b> — форма девушки<br><br>Напишите вопрос своими словами — например, «как работает обзвон?» или «что значит этот значок?».` | `❓ <b>Yordamchi</b><br><br>Botni tushunishga yordam beraman va hisobot yig'aman. Mavzular bo'yicha javob beraman:<br><br>📞 <b>Qo'ng'iroqlar</b> — obzvon qanday ketmoqda, holatlar, tugmalar<br>💎 <b>Potensial</b> — qizlarni bosqichma-bosqich yuritish<br>📣 <b>Reklama</b> — Telegram va WhatsApp'dan arizalar<br>📋 <b>Anketa</b> — qizning shakli<br><br>Savolingizni o'z so'zlaringiz bilan yozing — masalan, «obzvon qanday ishlaydi?» yoki «bu belgi nimani anglatadi?».` |

**Banner**

| RU | UZ |
|---|---|
| `⚠️ Не получилось ответить. Задайте вопрос ещё раз.` | `⚠️ Javob berib bo'lmadi. Savolni qaytadan yuboring.` |
