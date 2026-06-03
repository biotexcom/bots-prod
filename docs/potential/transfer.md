---
name: potential-transfer
description: Use when the manager asks about 🔄 Передать — handing a candidate over to another active manager, who can receive her, the confirmation popup, and what she sees afterwards.
---

# Transfer contact — 🔄 Передать

Transfer a contact from the current manager to another active manager.

---

## 1. Button on main card

`[🔄 Передать]` / `[🔄 Topshirish]` — always visible, blue, right of `[◀ К списку]` / `[◀ Ro'yxatga qaytish]`.

```
[◀ К списку]   [🔄 Передать]
```

Visible in all card modes including «в программе».

## 2. Manager selection screen

Pressing `[🔄 Передать]` → the screen is edited in place. Card header and track lines stay the same. Buttons replaced with manager list:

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
Text button (RU / UZ): `◀ Назад` / `◀ Orqaga`. The manager names (Мавлуда, Ислом, …) are each manager's pseudonym — sample data, shown the same in both languages.

- Managers: all active trainee managers except the current one.
- Buttons: `pseudonym`, blue (`style="primary"`), 2 per row.
- Odd count: last manager button right of `[◀ Назад]`.
- Even count: `[◀ Назад]` alone in last row.
- No managers available: popup `Нет доступных менеджеров` / `Menejerlar yo'q`, no screen change. The same popup also appears if the card session has expired or the transfer otherwise cannot be completed — reopen the candidate from the list and try again.

## 3. Transfer action

Pressing a manager name:
1. Popup: `✅ Передана → Мавлуда` / `✅ Topshirildi → Мавлуда`
2. Contact disappears from current manager's list
3. Contact appears in target manager's list
4. Screen → edit → candidate list (contact gone)

The hand-off is recorded, so who passed her to whom stays traceable. No confirmation step — one tap = transfer complete.

**Why no confirmation step:** transferring is low-risk and fully reversible — the receiving manager can hand her back the same way, and nothing about the candidate's data or history changes. Adding a "are you sure?" would slow down a routine hand-off; the instant toast already confirms who received her.

**Why a candidate can be transferred at all:** sometimes a girl simply works better with a different manager — it is a normal hand-off, not a failure (see potential-pipeline-guide). Transfer lets the manager move her instead of holding a candidate she cannot progress.

## 4. Back

`[◀ Назад]` / `[◀ Orqaga]` → edit → main card (all track buttons). No data changes.

## Все строки (RU / UZ)

| RU | UZ |
|---|---|
| `🔄 Передать` | `🔄 Topshirish` |
| `◀ К списку` | `◀ Ro'yxatga qaytish` |
| `Передать кому?` | `Kimga topshirish?` |
| `◀ Назад` | `◀ Orqaga` |
| `Нет доступных менеджеров` | `Menejerlar yo'q` |
| `✅ Передана → {имя}` | `✅ Topshirildi → {имя}` |
