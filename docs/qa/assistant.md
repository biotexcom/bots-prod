# Помощник (❓) — спутник по Потенциальным

> STRICT RULE: this is a non-technical description of the «Помощник» tab for a
> manager/owner. It describes WHAT the manager sees and does — no code.

## 1. Что это
The ❓ **Помощник** tab is an in-bot assistant that answers questions ONLY about
the Потенциальные feature (what a card means, what a button does, how a flow
works). It does not touch обзвон, the webapp, or deployment.

## 2. Как пользоваться
1. The manager opens the ❓ tab and types a question in plain language.
2. While the assistant is thinking, a single status message shows a short
   rotating phrase that changes every ~1.5 seconds — temporary and plain.
3. That status message is replaced by the answer (one formatted reply — no live
   word-by-word typing). The assistant remembers the earlier questions and answers
   of THIS visit, so follow-ups keep context; that memory is cleared when the
   manager leaves the ❓ tab.

## 3. Как выглядит ответ
- **Formatting shows.** Important terms appear in **bold** or *italic*, and a
  referenced button name appears as a highlighted chip (e.g. the «синеватый»
  `[🟢 Улетела]`) — the manager never sees raw `*` or `` ` `` symbols.
- **Headings show as bold.** A section heading (a line the assistant starts with
  `#`/`##`/`###`) is shown as a **bold heading** with the `#` marks removed — the
  manager never sees raw `#` characters.
- **The full answer always arrives.** A long answer is delivered as several
  consecutive messages, each complete — nothing is cut off and the manager is
  never left without a reply.
- **Language follows the question** — RU question → RU answer, UZ question → UZ
  answer.

| | RU | UZ |
|---|---|---|
| Thinking status | a rotating phrase, changing ~every 1.5 s | a rotating phrase, changing ~every 1.5 s |
| Server busy | `⚠️ Сервер временно недоступен.` | `⚠️ Server vaqtincha ishlamayapti.` |
| Couldn't answer (retry) | `⚠️ Не получилось ответить. Задайте вопрос ещё раз.` | `⚠️ Javob berib bo'lmadi. Savolni qaytadan yuboring.` |
| No answer / didn't know | the assistant says it answers only about Потенциальные | `Men faqat Potensial haqida javob beraman.` |
