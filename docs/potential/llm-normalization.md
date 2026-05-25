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

The bot sends a clean version of what the manager wrote:

```
В анализах выявлен хламидиоз. Назначен доксициклин 100 мг 2 раза в день, курс 14 дней.

**Подтверждаешь?** / **Tasdiqlaysizmi?**
```

Rules:
- Every medical detail from the input is preserved — drug names, dosages, frequencies, durations, test names
- Grammar and spelling are corrected
- Format: numbered list for 3+ items, prose for 1-2 items
- Language: matches the manager's input language

### 2.4. Manager confirms or corrects

**To confirm** — type any of these words (or combinations):
- `да`, `подтверждаю`, `подходит`, `ок`, `ok`, `ha`, `yes`
- Combinations work too: `да подходит`, `ок да`, `yes ok`

**To correct** — type what to change:
- `убери дозировку` → bot rewrites the entire text without the dosage
- `добавь ещё фолиевую` → bot adds folic acid to the text
- The cycle repeats until the manager confirms

Important: while the bot is translating, no other messages can be sent — the bot shows `⏳ Подождите, идёт обработка` / `⏳ Kuting, qayta ishlanmoqda`.

### 2.5. After confirmation

The text is automatically translated and saved. Depending on the action:
- **Calendar actions (18):** a date picker appears below for scheduling
- **Archive / Return (2):** confirmation buttons `[✅ Да] / [✅ Ha]` and `[❌ Нет] / [❌ Yo'q]` appear
- **COC extend (1):** saves directly, card updates

All bot messages from the conversation are cleaned up after saving.

## 3. Treatment merge

When adding to an **existing treatment** (e.g. doctor prescribed another drug), the bot combines the new input with the existing treatment text into one coherent description. The confirmation line changes to:

`**Добавил к лечению. Подтверждаешь?**`

## 4. Cancel

`[◀ Отмена]` / `[◀ Bekor qilish]` at any point → returns to the card. Nothing is saved.

## 5. What appears on the card

After saving, the text appears on the card as an expandable block (tap to expand):

```
🤒 14 мая через 3 дн.
  ▸ Хламидиоз. Доксициклин 100 мг 2 р/д, 14 дней.
```

The short line shows the track icon and date. The expandable block shows the full normalized reason or treatment text.
