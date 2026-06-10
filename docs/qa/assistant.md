# Помощник (❓) — спутник по Потенциальным

> STRICT RULE: this is a non-technical description of the «Помощник» tab for a
> manager/owner. It describes WHAT the manager sees and does — no code.

## 1. Что это
The ❓ **Помощник** tab is an in-bot assistant that answers questions ONLY about
the Потенциальные feature (what a card means, what a button does, how a flow
works). It does not touch обзвон, the webapp, or deployment.

## 2. Как пользоваться
1. The manager opens the ❓ tab and types a question in plain language.
2. While the assistant is thinking, a single status message animates in TWO
   honest phases: first a short «starting up» phrase (⏳) while the assistant
   boots, then the rotating thinking phrases. In both phases the trailing dots
   walk (`.` → `..` → `...`) every ~1.5 seconds; the thinking phrase itself
   changes every ~6 seconds.
3. That status message is replaced by the answer (one formatted reply — no live
   word-by-word typing). The assistant remembers the WHOLE conversation of THIS
   visit — including what it looked up to answer earlier questions — so
   follow-ups keep full context. That memory is cleared when the manager leaves
   the ❓ tab and on `/start`.
4. If the assistant has a rare memory hiccup, it is invisible: the assistant
   may forget the visit's earlier turns but ALWAYS answers the current question.
5. On a failure a ⚠️ banner appears instead of the answer — just ask again; the
   next question types straight away (no buttons needed on this tab).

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
| Starting up (phase 1, walking dots) | `⏳ Запускаюсь` | `⏳ Ishga tushyapman` |
| Thinking status (phase 2) | a rotating phrase + walking dots | a rotating phrase + walking dots |
| Server busy | `⚠️ Сервер временно недоступен.` | `⚠️ Server vaqtincha ishlamayapti.` |
| Couldn't answer (retry) | `⚠️ Не получилось ответить. Задайте вопрос ещё раз.` | `⚠️ Javob berib bo'lmadi. Savolni qaytadan yuboring.` |
| No answer / didn't know | the assistant says it answers only about Потенциальные | `Men faqat Potensial haqida javob beraman.` |
