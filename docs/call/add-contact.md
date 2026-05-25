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

Manager types a phone number. The manager's message is deleted.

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

Webapp closes → main message edits back to batch list. New contact appears in the list.

## 5. Cancel

`[◀ Отмена]` on any screen → edit → batch list. No changes.

## 6. All on one message

Everything happens via edit_message on the main message. No new messages created (except manager's phone input which is immediately deleted).
