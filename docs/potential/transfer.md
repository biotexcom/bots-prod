---
name: potential-transfer
description: Use when the manager asks about 🔄 Transfer — handing a candidate over to another active manager, who can receive her, the confirmation popup, and what she sees afterwards.
---

# Transfer contact — 🔄 Transfer

> **!! STRICT RULE !!**
> This document describes ONLY what the trainee sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

Transfer a contact from the current manager to another active manager.

---

## 1. Button on main card

`[🔄 Transfer]` — always visible, blue, right of `[◀ Back to list]`.

```
[◀ Back to list]   [🔄 Transfer]
```

Visible in all card modes including the «in program» mode.

## 2. Manager selection screen

Pressing `[🔄 Transfer]` → the screen is edited in place. Card header and track lines stay the same. Buttons replaced with manager list:

```
👩 Dilnoza Akhmedova
26 y.o. 📍 Andijan region
🎯 Surrogate
🟡 🥼 28 May · in 3 days

Transfer to whom?

[Mavluda]      [Islom]
[Nigora]       [Bakhtiyor]
[◀ Back]       [Zarina]
```
The `[◀ Back]` label is in the §"All strings" table. The manager names (Mavluda, Islom, …) are each manager's pseudonym — sample data, shown the same in both languages.

- Managers: all active trainee managers except the current one.
- Buttons: pseudonym, blue, 2 per row.
- Odd count: last manager button right of `[◀ Back]`.
- Even count: `[◀ Back]` alone in last row.
- No managers available: when there is no OTHER active manager to receive her, a "no managers available" popup (see the §"All strings" table); no screen change.
- Could not complete: if the open card has gone stale, the chosen manager was just deactivated, or the hand-off otherwise fails to save, a "⚠️ couldn't complete — reopen the card" popup (see the §"All strings" table). The candidate is NOT moved; reopen her from the list and try again.

## 3. Transfer action

Pressing a manager name:
1. Popup: "transferred → {name}" (see the §"All strings" table)
2. Contact disappears from current manager's list
3. Contact appears in target manager's list
4. Screen → edit → candidate list (contact gone)

The hand-off is recorded, so who passed her to whom stays traceable. No confirmation step — one tap = transfer complete.

**Why no confirmation step:** transferring is low-risk and fully reversible — the receiving manager can hand her back the same way, and nothing about the candidate's data or history changes. Adding a "are you sure?" would slow down a routine hand-off; the instant toast already confirms who received her.

**Why a candidate can be transferred at all:** sometimes a girl simply works better with a different manager — it is a normal hand-off, not a failure (see potential-pipeline-guide). Transfer lets the manager move her instead of holding a candidate she cannot progress.

## 4. Back

`[◀ Back]` → edit → main card (all track buttons). No data changes.

## All strings (RU / UZ)

| RU | UZ |
|---|---|
| `🔄 Передать` | `🔄 Topshirish` |
| `◀ К списку` | `◀ Ro'yxatga qaytish` |
| `Передать кому?` | `Kimga topshirish?` |
| `◀ Назад` | `◀ Orqaga` |
| `Нет доступных менеджеров` | `Menejerlar yo'q` |
| `⚠️ Не получилось. Открой карточку заново и попробуй ещё раз` | `⚠️ Bo'lmadi. Kartani qaytadan oching va yana urinib ko'ring` |
| `✅ Передана → {имя}` | `✅ Topshirildi → {имя}` |
