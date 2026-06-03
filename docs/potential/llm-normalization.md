---
name: potential-llm-normalization
description: Use when the manager asks how a reason note is written and tidied up — typing the free text, the cleaned-up version the bot shows, confirming, correcting, or cancelling it, the clarification question, and what the error messages mean.
---

# Text normalization — writing notes on the card

When a manager needs to record a reason (cancel, reschedule, treatment, archive, etc.), the bot asks for free text. The text is normalized into a clean, grammatically correct version, translated, and saved to the card.

---

## 1. Where it appears

Every action that requires a written reason uses this flow:

| Track | Actions |
|---|---|
| 🌙💊 Period / COC | Cancel period, reschedule period, stop COC, extend COC |
| 🧪🥼🤒 Analyses | Treatment verdict, doctor rejected, prolong treatment, cancel treatment, reschedule analyses, cancel analyses, reschedule result, donor rejected |
| 🔖 Другое | Enter reason, cancel, reschedule |
| 💉✈️ DIF / Flight | Reschedule DIF, skip DIF, reschedule flight, cancel flight |
| 🗑↩️ Archive / Return | `[✏️ Своя]` / `[✏️ O'zimning]` — custom reason |

Total: 21 actions.

## 2. Full flow

### 2.1. Manager writes text

After pressing an action button, the bot shows:

```
«Введите текст…» / «Matn kiriting…»

[◀ Отмена] / [◀ Bekor qilish]
```

Manager types a short note (diagnosis, reason, doctor's instructions, etc.).

### 2.2. Bot processes

While the bot is working, an animated status appears: rotating phrases with dots (`.` `..` `...`).

### 2.3. Bot shows normalized result

The bot sends a clean version of what the manager wrote, followed by a short question on its own line:

```
В анализах выявлен хламидиоз. Назначен доксициклин 100 мг 2 раза в день, курс 14 дней.

Подтверждаешь?

[✅ Подтверждаю] [✏️ Исправить]
[◀ Отмена]
```
Buttons (RU / UZ): `✅ Подтверждаю` / `✅ Tasdiqlayman` · `✏️ Исправить` / `✏️ Tuzatish` · `◀ Отмена` / `◀ Bekor qilish`. The confirm question shows as `Подтверждаешь?` / `Tasdiqlaysizmi?`.

В узбекской версии вопрос — `Tasdiqlaysizmi?`.

Rules:
- Every medical detail from the input is preserved — drug names, dosages, frequencies, durations, test names
- Grammar and spelling are corrected
- Format: numbered list for 3+ items, prose for 1-2 items
- Language: matches the manager's input language
- The question `Подтверждаешь?` / `Tasdiqlaysizmi?` is only a prompt on screen. It is NOT part of the saved text and never appears in the card history or in the Uzbek copy — only the clean note is stored.
- The answer is always shown, even when the note contains special characters such as `<`, `>`, `&` — the manager never sees an empty screen.
- **Formatting shows.** When the bot marks something important, it appears as **bold** or *italic* text — the manager no longer sees raw `*` or `` ` `` symbols. A heading line (starting with `#`/`##`/`###`) is shown as a **bold heading** with the `#` marks removed.
- **Long notes are never cut.** A very long normalized note is delivered in full as several consecutive messages, each complete — the manager always sees the whole text, never a "…(trimmed)" ending.

### 2.4. Manager confirms, corrects, or cancels

**`[✅ Подтверждаю]`** — confirm the text. Bot translates and saves (see §2.5).

**`[✏️ Исправить]`** — request a correction:
1. Buttons disappear. The normalized text stays visible as plain text (no buttons).
2. Manager types what to change (e.g. `убери дозировку`, `добавь ещё фолиевую`).
3. Bot processes the correction → shows a new normalized version with `[✅ Подтверждаю] [✏️ Исправить] [◀ Отмена]` again.
4. The cycle repeats until the manager confirms.

**`[◀ Отмена]`** — cancel the entire flow and return to the card. Nothing is saved.

**Why the manager confirms before anything is saved:** the bot rewrites the manager's wording (fixes grammar, expands a shorthand, translates), and a rewrite can occasionally change meaning. Showing the clean version with `[✅ Подтверждаю]` / `[✏️ Исправить]` first lets the manager catch that before it lands on the card — so the saved note is always one she approved, not a guess.

### 2.5. Clarification

Sometimes the bot doesn't understand the input and asks a clarifying question (starts with ❓):

```
❓ Уточните: доксициклин сколько дней?

[◀ Отмена]
```

Only `[◀ Отмена]` is shown (no `[✅]` or `[✏️]`). Manager answers with text → bot processes → shows the normalized result with all three buttons.

### 2.6. Error

If the bot fails to process the text, it returns to the card with a bilingual error message and only `[◀ Отмена]` / `[◀ Bekor qilish]`. Nothing is saved — the manager can cancel and re-enter. There are five possible messages. The first three are temporary (just retry); the last two say "tell the developer" and are also reported automatically:
- Server temporarily down / unknown failure — `⚠️ Сервер временно недоступен. Попробуйте через пару минут.` / `⚠️ Server vaqtincha ishlamayapti. Bir necha daqiqadan keyin urinib ko'ring.`
- The model did not answer (timeout) — `⚠️ Claude не ответил. Попробуйте ещё раз.` / `⚠️ Claude javob bermadi. Qaytadan urinib ko'ring.`
- Request limit reached — `⚠️ Лимит запросов исчерпан. Попробуйте позже.` / `⚠️ So'rovlar limiti tugadi. Keyinroq urinib ko'ring.`
- Daily limit reached — `⚠️ Дневной лимит исчерпан. Сообщите разработчику.` / `⚠️ Kunlik limit tugadi. Dasturchiga xabar bering.`
- Access failure — `⚠️ Сбой доступа. Сообщите разработчику.` / `⚠️ Kirishda xatolik. Dasturchiga xabar bering.`

While the bot retries it may briefly show `⏳ Повторная попытка (…), подождите...` / `⏳ Qayta urinish (…), kuting...`; while it compacts a long context — `🔄 Контекст сжимается, подождите...` / `🔄 Kontekst siqilmoqda, kuting...`.

### 2.7. Spam blocking

While the bot is processing (streaming or translating), any text messages from the manager are blocked instantly with `❗Дождитесь ответа модели` / `❗Model javobini kuting`. The bot responds immediately — no delay, no queuing. The reply (and every "wrong message type" reply across the bot — e.g. `✍️ Отправь текстом, пожалуйста` / `✍️ Iltimos, matn yuboring`, `👆 Используйте кнопки меню` / `👆 Menyu tugmalaridan foydalaning`) follows the user's language: a Russian user sees the Russian text, an Uzbek user the Uzbek text.

### 2.8. After confirmation

The text is automatically translated and saved. Depending on the action:
- **Calendar actions (18):** a date picker appears as a new message below. The manager's text and Claude's response stay visible above the picker until a date is chosen. This includes «🔖 Другое» (where the reason is a brand-new entry) and the flight reschedule — there too the entered/normalized reason stays on screen above the calendar. Everything is cleaned up after the manager picks a date.
- **Archive / Return (2):** a confirmation message appears below:
  ```
  👩 Гулнора Старше-31
  33 лет  📍 Ташкент

  ❮ Менеджер принял решение исключить из программы. ❯

  🗑 Архивировать?

  [✅ Да]  [❌ Нет]
  ```
  The manager's text and Claude's response stay visible above. After `[✅ Да]` or `[❌ Нет]` — all messages cleaned up, screen shows the list (or returns to the preconfirm screen on `[❌ Нет]`).
- **COC extend (1):** saves directly, card updates, messages cleaned up.

## 3. Treatment merge

When adding to an **existing treatment** (e.g. doctor prescribed another drug), the bot combines the new input with the existing treatment text into one coherent description. The same `[✅ Подтверждаю] [✏️ Исправить] [◀ Отмена]` buttons appear.

> Записи о решениях врача по лечению обрабатываются усиленной моделью: выше точность, ответ может приходить чуть дольше. / Shifokorning davolash bo'yicha qarorlari kuchaytirilgan model bilan qayta ishlanadi: aniqligi yuqori, javob biroz uzoqroq kelishi mumkin.

## 4. Cancel

`[◀ Отмена]` / `[◀ Bekor qilish]` at any point → returns to the card. Nothing is saved.

## 5. What appears on the card

After saving, the text appears on the card as an expandable block (tap to expand):

```
🤒 14 мая через 3 дн.
  ▸ Хламидиоз. Доксициклин 100 мг 2 р/д, 14 дней.
```

The short line shows the track icon and date. The expandable block shows the full normalized reason or treatment text.

## Все строки (RU / UZ)

Complete reference of every on-screen string this flow can show. Uzbek is verbatim from the rendering code. The error and status messages are stored across two lines in code (a `\n` after the first sentence) — shown here with that break as ` / ` between sentences.

**Prompt**

| RU | UZ |
|---|---|
| `«Введите текст…»` | `«Matn kiriting…»` |

**Confirm buttons**

| RU | UZ |
|---|---|
| `✅ Подтверждаю` | `✅ Tasdiqlayman` |
| `✏️ Исправить` | `✏️ Tuzatish` |
| `◀ Отмена` | `◀ Bekor qilish` |
| `Подтверждаешь?` | `Tasdiqlaysizmi?` |

**Error messages**

| RU | UZ |
|---|---|
| `⚠️ Сервер временно недоступен. Попробуйте через пару минут.` | `⚠️ Server vaqtincha ishlamayapti. Bir necha daqiqadan keyin urinib ko'ring.` |
| `⚠️ Claude не ответил. Попробуйте ещё раз.` | `⚠️ Claude javob bermadi. Qaytadan urinib ko'ring.` |
| `⚠️ Лимит запросов исчерпан. Попробуйте позже.` | `⚠️ So'rovlar limiti tugadi. Keyinroq urinib ko'ring.` |
| `⚠️ Дневной лимит исчерпан. Сообщите разработчику.` | `⚠️ Kunlik limit tugadi. Dasturchiga xabar bering.` |
| `⚠️ Сбой доступа. Сообщите разработчику.` | `⚠️ Kirishda xatolik. Dasturchiga xabar bering.` |

**Status**

| RU | UZ |
|---|---|
| `⏳ Повторная попытка (…), подождите...` | `⏳ Qayta urinish (…), kuting...` |
| `🔄 Контекст сжимается, подождите...` | `🔄 Kontekst siqilmoqda, kuting...` |

**Spam-block / wrong-type replies**

| RU | UZ |
|---|---|
| `❗Дождитесь ответа модели` | `❗Model javobini kuting` |
| `✍️ Отправь текстом, пожалуйста` | `✍️ Iltimos, matn yuboring` |
| `👆 Используйте кнопки меню` | `👆 Menyu tugmalaridan foydalaning` |
