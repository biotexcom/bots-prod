---
name: potential-llm-normalization
description: Use when the manager asks how a reason note is written and tidied up — typing the free text, the cleaned-up version the bot shows, confirming, correcting, or cancelling it, the clarification question, and what the error messages mean.
---

# Text normalization — writing notes on the card

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

When a manager needs to record a reason (cancel, reschedule, treatment, archive, etc.), the bot asks for free text. The text is normalized into a clean, grammatically correct version, translated, and saved to the card.

---

## 1. Where it appears

Every action that requires a written reason uses this flow:

| Track | Actions |
|---|---|
| 🌙💊 Period / COC | Cancel period, reschedule period, stop COC, extend COC |
| 🧪🥼🤒 Analyses | Treatment verdict, doctor rejected, prolong treatment, cancel treatment, donor rejected (analyses dispatch/reschedule/close runs in the assistant dialog — Conveyor-1d) |
| 🔖 Other | Enter reason, cancel, reschedule |
| 💉✈️ DIF / Flight | Reschedule DIF, skip DIF, reschedule flight, cancel flight |
| 🗑↩️ Archive / Return | `[✏️ Custom]` — custom reason (label tabled in potential-terminal) |

Total: 20 actions.

## 2. Full flow

### 2.1. Manager writes text

After pressing an action button, the bot shows:

```
«Enter text…»

[◀ Cancel]
```
The `[◀ Cancel]` label and the «Enter text…» prompt are in the §"All strings" tables below.

Manager types a short note (diagnosis, reason, doctor's instructions, etc.).

### 2.2. Bot processes

While the bot is working, a single status message animates in TWO honest phases: first a short "starting up" phrase (⏳ — see the §"Status" table) while the model boots, then the rotating thinking phrases. In both phases the trailing dots walk (`.` → `..` → `...`) every ~1.5 seconds; the thinking phrase itself changes every ~6 seconds. That one status message is replaced by the answer when it is ready — there is no live word-by-word typing.

### 2.3. Bot shows normalized result

The bot sends a clean version of what the manager wrote, followed by a short question on its own line:

```
Chlamydia detected in the analyses. Doxycycline 100 mg twice a day prescribed, course of 14 days.

Confirm?

[✅ Confirm]
[◀ Cancel]
```
The two button labels and the "Confirm?" question are in the §"Confirm buttons" table below.

Rules:
- Every medical detail from the input is preserved — drug names, dosages, frequencies, durations, test names
- Grammar and spelling are corrected
- Format: numbered list for 3+ items, prose for 1-2 items
- Language: the result is shown in the manager's UI language (the language of the bot's buttons), not the language the manager typed in. Both languages are stored on the card, so the same note shows in Russian on a Russian UI and in Uzbek on an Uzbek UI without re-saving. Uzbek is always 100% Latin script.
- The confirm question ("Confirm?" — see the §"Confirm buttons" table) is only a prompt on screen. It is NOT part of the saved text and never appears in the card history or in the Uzbek copy — only the clean note is stored.
- The answer is always shown, even when the note contains special characters such as `<`, `>`, `&` — the manager never sees an empty screen.
- **Formatting shows.** When the bot marks something important, it appears as **bold** or *italic* text — the manager no longer sees raw `*` or `` ` `` symbols. A heading line (starting with `#`/`##`/`###`) is shown as a **bold heading** with the `#` marks removed.
- **Long notes are never cut.** A very long normalized note is delivered in full as several consecutive messages, each complete — the manager always sees the whole text, never a "…(trimmed)" ending.

### 2.4. Manager confirms, corrects, or cancels

**`[✅ Confirm]`** — confirm the text. Bot translates and saves (see §2.5).

**To correct — just write.** There is no correction button any more:
1. Manager types what to change (e.g. "remove the dosage", "add folic acid too").
2. The buttons of the previous message disappear the moment she writes, so there is no stale `[✅ Confirm]` left to press by accident.
3. Bot processes the correction → shows a new normalized version with `[✅ Confirm] [◀ Cancel]` again.
4. The cycle repeats until the manager confirms.

**Why there is no correction button.** It only re-opened what was never closed: writing was already the way to correct, and one extra tap between the manager and her own words bought nothing. The rule is now the same on EVERY screen of this conversation — she can always write.

**`[◀ Cancel]`** — cancel the entire flow and return to the card. Nothing is saved.

**Why the manager confirms before anything is saved:** the bot rewrites the manager's wording (fixes grammar, expands a shorthand, translates), and a rewrite can occasionally change meaning. Showing the clean version with `[✅ Confirm]` first lets the manager catch that before it lands on the card — so the saved note is always one she approved, not a guess.

### 2.5. Clarification

Sometimes the bot asks a clarifying question instead of a clean note. It arrives as a plain sentence, the way a colleague would ask. Two reasons:

1. **The text is incomplete** — a reason too vague to stand on its own ("she got sick" — with what? until when?). The bot asks for the missing piece instead of inventing one.
2. **The action looks wrong against the girl's history** — the bot now reads the girl's full chronology and current state, so it can notice when the note contradicts what already happened. It names the specific fact and asks if the manager is sure:

```
The history says the period started on 2 June. Are you sure you want to reschedule the waiting — or did you mean a new cycle?

[◀ Cancel]
```

To answer, the manager simply WRITES — no button first. The bot remembers its question, so the answer is understood in its context, and the buttons of the previous message disappear as soon as she writes. `◀ Cancel` drops the whole note as everywhere else.

**The bot only advises — the manager always decides.** When the bot warns about a contradiction and the manager insists (she just writes, e.g., "yes I'm sure, that record was a mistake"), the bot accepts her version and produces the clean note without arguing further.

**THE one rule — she can always write.** On every screen of this conversation — the confirm card, a clarifying question, an error banner — typing is open, and what she writes IS the correction. The buttons of the message she is answering are removed, so there is never a stale ✅ to press by accident. The ONE exception is the moment the model is actually thinking: text sent then gets the "wait for the model's reply" notice.

### 2.6. Error

If the bot fails to process the text, it shows a bilingual error message. Nothing is saved. There are six possible messages (verbatim in the §"Error messages" table below); the buttons depend on the kind of failure:

- **Recoverable** (the generic "couldn't process" catch-all, server temporarily down, the model did not answer, request limit reached) → the banner carries `[◀ Cancel]` only. The way forward is simply to write again: everything already agreed in this note (earlier corrections, the clarifying exchange) survives the retry.
- **Fatal** ("daily limit reached", "access failure" — both say "tell the developer" and are reported to the developer automatically) → only `[◀ Cancel]` (retrying is pointless until it is fixed).

Every failure, recoverable or fatal, is reported to the developer automatically — the manager never needs to forward an error.

While the bot retries it may briefly show a "retrying, please wait" status; while it compacts a long context — a "compacting context, please wait" status. Both verbatim in the §"Status" table below.

### 2.7. Stray text — two distinct states

Typed text that arrives at the wrong moment is blocked instantly (no delay, no queuing), but the notice depends on **which** screen is showing:

- **While the model is typing** (the animated status, before the result appears) → the "wait for the model's reply" notice.
- **While the model is typing** is now the ONLY blocked moment. On the confirm card, a clarifying question and an error banner she may write freely — those screens no longer reject typed text.

Both notices (and every "wrong message type" reply across the bot) follow the user's language: a Russian user sees the Russian text, an Uzbek user the Uzbek text. The "wait for the model" and "please send text" replies are verbatim in the §"Spam-block / wrong-type replies" table below; the 👆 "use the menu buttons" pair lives in `call-access`.

### 2.8. After confirmation

The text is automatically translated and saved. Depending on the action:
- **Calendar actions (17):** a date picker appears as a new message below. The manager's text and Claude's response stay visible above the picker until a date is chosen. This includes 🔖 Other (where the reason is a brand-new entry) and the flight reschedule — there too the entered/normalized reason stays on screen above the calendar. Everything is cleaned up after the manager picks a date.
- **Archive / Return (2):** a confirmation message appears below:
  ```
  👩 Gulnora Older-31
  33 y.o.  📍 Tashkent

  ❮ Manager decided to exclude from the programme. ❯

  🗑 Archive?

  [✅ Yes]  [❌ No]
  ```
  The `[✅ Yes]` / `[❌ No]` labels are in the §"Confirm buttons" table below. The manager's text and Claude's response stay visible above. After `[✅ Yes]` or `[❌ No]` — all messages cleaned up, screen shows the list (or returns to the preconfirm screen on `[❌ No]`).
- **COC extend (1):** saves directly, card updates, messages cleaned up.

### 2.9. Buttons on an expired note

A message with `[✅ Confirm] [◀ Cancel]` (or an error banner / a clarifying question with its buttons) can outlive its dialog — the manager pressed /start mid-note, paused for days, or the bot restarted. Pressing ANY button on such an expired note gives one uniform outcome: the buttons disappear from that message and the bot sends the session-expired notice (verbatim in the §"Notices" table below). Nothing is saved and nothing is lost — the note was never confirmed. The manager re-opens the card and starts the action again. Other old messages may still show buttons; each tap gets the same notice. One exception: if ANOTHER note is currently in progress, pressing an old message's `[◀ Cancel]` or `[✅ Confirm]` acts on the CURRENT note (cancels or confirms it) — the buttons do not carry which note they belong to, so finish or cancel the current note first before touching old messages.

## 3. Treatment merge

When adding to an **existing treatment** (e.g. doctor prescribed another drug), the bot combines the new input with the existing treatment text into one coherent description. The same `[✅ Confirm] [◀ Cancel]` buttons appear.

> All notes are processed by a high-accuracy model, so an answer may take a little longer than a one-word reply. Across several written corrections of the same note, the model remembers the WHOLE conversation about it — every earlier correction and any clarifying exchange — and keeps tidying the same current text, never losing earlier medical details. That memory is cleared when the note is confirmed (`✅`), cancelled (`◀`), or a brand-new note is started.

## 4. Cancel

`[◀ Cancel]` at any point → returns to the card. Nothing is saved.

## 5. What appears on the card

After saving, the text appears on the card as an expandable block (tap to expand):

```
🤒 14 May · in 3 days
  ▸ <normalized text>
```

The short line shows the track icon and date. The expandable block shows the full normalized reason or treatment text.

## All strings (RU / UZ)

Complete reference of every on-screen string this flow can show. Uzbek is verbatim from the rendering code. The error and status messages are stored across two lines in code (a line break after the first sentence) — shown here as one line, with that break joined by a space.

**Prompt**

| RU | UZ |
|---|---|
| `«Введите текст…»` | `«Matn kiriting…»` |

**Confirm buttons**

| RU | UZ |
|---|---|
| `✅ Подтверждаю` | `✅ Tasdiqlayman` |
| `◀ Отмена` | `◀ Bekor qilish` |
| `Подтверждаешь?` | `Tasdiqlaysizmi?` |
| `✅ Да` | `✅ Ha` |
| `❌ Нет` | `❌ Yo'q` |

**Error messages**

| RU | UZ |
|---|---|
| `⚠️ Не получилось обработать. Попробуйте ещё раз или нажмите «Отмена».` | `⚠️ Qayta ishlab bo'lmadi. Qaytadan urinib ko'ring yoki «Bekor qilish» tugmasini bosing.` |
| `⚠️ Сервер временно недоступен. Попробуйте через пару минут.` | `⚠️ Server vaqtincha ishlamayapti. Bir necha daqiqadan keyin urinib ko'ring.` |
| `⚠️ Claude не ответил. Попробуйте ещё раз.` | `⚠️ Claude javob bermadi. Qaytadan urinib ko'ring.` |
| `⚠️ Лимит запросов исчерпан. Попробуйте позже.` | `⚠️ So'rovlar limiti tugadi. Keyinroq urinib ko'ring.` |
| `⚠️ Дневной лимит исчерпан. Сообщите разработчику.` | `⚠️ Kunlik limit tugadi. Dasturchiga xabar bering.` |
| `⚠️ Технические неполадки. Сообщите разработчику.` | `⚠️ Texnik nosozlik. Dasturchiga xabar bering.` |

**Status**

| RU | UZ |
|---|---|
| `⏳ Запускаюсь` | `⏳ Ishga tushyapman` |
| `⏳ Повторная попытка (…), подождите...` | `⏳ Qayta urinish (…), kuting...` |
| `🔄 Контекст сжимается, подождите...` | `🔄 Kontekst siqilmoqda, kuting...` |

**Notices**

| RU | UZ |
|---|---|
| `⚠️ Сессия истекла, начни заново` | `⚠️ Sessiya tugadi, qaytadan boshla` |

**Spam-block / wrong-type replies**

| RU | UZ |
|---|---|
| `❗Дождитесь ответа модели` | `❗Model javobini kuting` |
| `✍️ Отправь текстом, пожалуйста` | `✍️ Iltimos, matn yuboring` |

The 👆 "use the menu buttons" reply (shown on buttons-only screens) is shared bot-wide — its RU/UZ pair lives in `call-access`.
