# Add contact — ➕ Добавить анкету

Phone number check before opening the webapp form.

---

## 1. Button on batch list

`[➕ Добавить анкету]` / `[➕ Anketa qo'shish]` — blue, top of batch list. Replaces the previous direct webapp button.

## 2. Phone input

Pressing `[➕ Добавить анкету]` → edit main message:

```
📱 Введите номер телефона / 📱 Telefon raqamini kiriting

[◀ Отмена]
```

Manager types a phone number in the chat.

### 2.1. Phone validation

Before checking ownership, the bot validates the format. If invalid — bot replies with ⚠️ error. Both messages (manager's input + error reply) disappear after 3 seconds. The main message with prompt stays — manager can try again.

| What's wrong | Message RU | Message UZ |
|---|---|---|
| No `+` at start | `⚠️ Номер должен начинаться с +` | `⚠️ Raqam + bilan boshlanishi kerak` |
| Non-digits after `+` | `⚠️ После + только цифры` | `⚠️ + dan keyin faqat raqamlar` |
| Too short or too long (not 10-15 digits) | `⚠️ Номер от 10 до 15 цифр` | `⚠️ Raqam 10 dan 15 gacha raqam` |
| Number doesn't exist for the country | `⚠️ Номер не существует для этой страны` | `⚠️ Bu mamlakat uchun raqam mavjud emas` |

Valid format example: `+998901234567`. Invalid: `998901234567` (no +), `+998 90 123` (spaces), `+998` (too short).

If the number passes validation — the manager's message is deleted and the bot proceeds to ownership check (§3).

## 3. Phone check

The bot checks if the phone number is already assigned to any contact in the system.

### 3.1. Phone taken

```
⚠️ Закреплён за Мавлудой / ⚠️ Мавлуда ga biriktirilgan

[◀ Отмена]
```

Manager must press `[◀ Отмена]` to return to batch list. To try another number: cancel → press `[➕ Добавить анкету]` again.

### 3.2. Phone free

```
✅ Номер свободен / ✅ Raqam bo'sh

[◀ Отмена]  [➕ Создать анкету]
```

Both buttons blue, one row. `[➕ Создать анкету]` opens webapp with `?phone=998...` — phone field pre-filled.

## 4. After webapp

On save the webapp window closes. The bot then returns the обзвон surface to normal: the main message edits back to the batch list (when the trainee has an active batch), and the 💎 / ❓ tabs turn back blue — the trainee can open потенциальные / Q&A again. The new contact is saved, but it does not appear in this batch list — it is added outside the trainee's current call batch.

If the batch is already empty, the «номер свободен» screen stays until the trainee presses `[◀ Отмена]` or `/start`; the tabs still return to blue.

## 5. Cancel

`[◀ Отмена]` on any screen → edit → batch list. No changes.

## 6. All on one message

Everything happens by editing the main message in place. No new messages created (except manager's phone input which is immediately deleted).
