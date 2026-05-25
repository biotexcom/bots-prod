# Transfer contact — 🔄 Передать

Transfer a contact from the current manager to another active manager.

---

## 1. Button on main card

`[🔄 Передать]` / `[🔄 Topshirish]` — always visible, blue, right of `[◀ К списку]`.

```
[◀ К списку]   [🔄 Передать]
```

Visible in all card modes including IN_PROGRAM.

## 2. Manager selection screen

Pressing `[🔄 Передать]` → edit_message. Card header and track lines stay the same. Buttons replaced with manager list:

```
👩 Дилноза Ахмедова
26 лет 📍 Андижанская
🎯 Сурмама
🟡 🥼 28 мая через 3 дн.

Передать кому? / Kimga topshirish?

[Мавлуда]      [Ислом]
[Нигора]       [Бахтиёр]
[◀ Назад]      [Зарина]
```

- Managers: all active trainee managers except the current one.
- Buttons: `pseudonym`, blue (`style="primary"`), 2 per row.
- Odd count: last manager button right of `[◀ Назад]`.
- Even count: `[◀ Назад]` alone in last row.
- No managers available: popup `Нет доступных менеджеров` / `Menejerlar yo'q`, no screen change.

## 3. Transfer action

Pressing a manager name:
1. Popup: `✅ Передана → Мавлуда` / `✅ Topshirildi → Мавлуда`
2. Contact disappears from current manager's list
3. Contact appears in target manager's list
4. Screen → edit → candidate list (contact gone)

No confirmation step. One tap = transfer complete.

## 4. Back

`[◀ Назад]` / `[◀ Orqaga]` → edit → main card (all track buttons). No DB changes.

## 5. Event

`candidate_events`: `event_type = "contact_reassigned"`, `payload = {"to_manager_id": N, "to_manager_name": "..."}`, `created_by = current manager telegram_id`.
