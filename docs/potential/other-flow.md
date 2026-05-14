# Track C — Другое (Other Actions)

Track C handles free-form waiting reasons (credit, husband, breastfeeding, etc.) — an alternative to Track A (Period/Coke) and Track B (Analyses/Treatment).

## Entry point

Button `[🔖 Другое]` on the main card.

### Exclusivity rules (S29)
- **Blocks Другое**: WAITING_PERIOD, COKE_ACTIVE, ANALYSIS_ACTIVE, TREATMENT_ACTIVE, WAITING_DONOR_VERDICT, DIF rescheduled, Flight rescheduled
- **Does NOT block Другое**: WAITING_COKE — transitional state, not an active action
- When blocked → popup `⚠️ Сначала закрой активные действия`

### Button styles
- **No active actions** → `[🔖 Другое]` is blue (primary)
- **Active actions present** → `[🔖 Другое]` is red (danger)
- **OTHER_ACTIVE** → `[🔖 Другое]` is green (success)
- **Only WAITING_COKE** → `[🔖 Другое]` is blue (primary)

## Creating "Другое" (entry flow)

Triggered from: Track C = EMPTY, CLOSED_SUCCESS, or CLOSED_NEGATIVE.

**Stage 1 — LLM text input (no track line — track is empty/closed):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🎯 Сурмама

«Введите текст…»
[◀ Отмена]
```
Trainee writes text → LLM normalizes →

**Stage 2 — Calendar (no track line — track is empty/closed):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🎯 Сурмама

«Выбери дату»
📅 ...
[◀ Отмена]
```
Selects date → `action_scheduled(kind=other)` event → main card with OTHER_ACTIVE.

After closing (CLOSED_SUCCESS or CLOSED_NEGATIVE), pressing [🔖 Другое] starts a new entry flow. The old closed state is replaced by the new OTHER_ACTIVE.

## Sub-card "Другое" (OTHER_ACTIVE)

When Track C is OTHER_ACTIVE, pressing [🔖 Другое] opens the sub-card:
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🔖 18 мая через 4 дн.
<blockquote expandable>пьёт витамины</blockquote>

[🟢 Готово]   [📅 Перенести]
[◀ Назад]     [❌ Отменить]
```

## Main card with OTHER_ACTIVE

```
🟡 🔖 18 мая через 4 дн.
<blockquote expandable>пьёт витамины</blockquote>
```

Track line variants:
- `🟡 🔖 18 мая через 4 дн.` — on time
- `🟡 🔖 сегодня` — today
- `🟠 🔖 10 мая ⚠️ 4 дн. назад` — overdue

## [📅 Перенести] — compound 2-stage flow

Reschedule the end date with a new reason text.

**Stage 1 — LLM text input (with track line + accordion):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🟡 🔖 18 мая через 4 дн.
<blockquote expandable>пьёт витамины</blockquote>

«Введите текст…»
[◀ Отмена]
```

**Stage 2 — Calendar (with track line + NEW accordion from LLM):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🟡 🔖 18 мая через 4 дн.
<blockquote expandable>ещё не закончила курс</blockquote>

«Выбери дату»
📅 ...
[◀ Отмена]
```

Selects date → `action_extended` event → main card. Accordion on main card shows the new reschedule reason. `extension_count` incremented.

## [🟢 Готово] — calendar only

Close the action as successful with a specific completion date.

**Calendar screen (with track line + current accordion):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🟡 🔖 18 мая через 4 дн.
<blockquote expandable>пьёт витамины</blockquote>

«Выбери дату»
📅 ...
[◀ Отмена]
```

Selects date → `action_completed(completion_date=<selected>)` event → main card. `closed_at` = selected date (not today). Accordion preserved from current state.

**Main card after close:**
```
🟢 🔖 16 мая
<blockquote expandable>пьёт витамины</blockquote>
```

## [❌ Отменить] — compound 2-stage flow (S29)

Cancel the action with a reason text and specific cancellation date.

**Stage 1 — LLM text input (with track line + accordion):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🟡 🔖 18 мая через 4 дн.
<blockquote expandable>пьёт витамины</blockquote>

«Введите текст…»
[◀ Отмена]
```

**Stage 2 — Calendar (with track line + NEW accordion from LLM):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🟡 🔖 18 мая через 4 дн.
<blockquote expandable>передумала, не хочет</blockquote>

«Выбери дату»
📅 ...
[◀ Отмена]
```

Selects date → `action_cancelled(cancel_date=<selected>)` event → main card. `closed_at` = selected date. Accordion shows cancel reason.

**Main card after cancel:**
```
❌ 🔖 12 мая
<blockquote expandable>передумала, не хочет</blockquote>
```

## Flow screen rules (S29)
- All flow screens (LLM + calendar) show track line with accordion when track is active
- On stage-2 calendar after LLM: the accordion shows the NEW text from LLM (not the old DB text)
- Cancel handlers: `[◀ Отмена]` returns to sub-card (set_state(None), preserve FSM data)
- Save handlers: `state.clear()` before business logic (idempotent retries)

## Events in DB

**action_scheduled (entry):**
```json
{"kind": "other", "short_ru": "...", "short_uz": "...", "full_ru": "...", "full_uz": "...", "end_date": "2026-05-18"}
```

**action_extended (reschedule):**
```json
{"previous_event_id": 10, "new_end_date": "2026-05-25", "short_ru": "...", "short_uz": "...", "full_ru": "...", "full_uz": "..."}
```

**action_completed (done):**
```json
{"previous_event_id": 10, "reason_code": "done", "completion_date": "2026-05-16"}
```

**action_cancelled (cancel):**
```json
{"previous_event_id": 10, "reason_code": "other_cancelled", "short_ru": "...", "short_uz": "...", "full_ru": "...", "full_uz": "...", "cancel_date": "2026-05-12"}
```
