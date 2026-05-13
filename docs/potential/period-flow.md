# Track A — Месячные / Коки

Track A is a repeating cycle: **месячные → коки → месячные → коки…**

## Fundamental rule

Manager assigns EVERYTHING manually. No actions chain automatically. After completing any action — return to the main card. The manager decides what to do next.

```
Button → calendar → pick date → return to main card
Button → sub-card → pick option → return to main card
```

## Button label on the main card

One button, label changes by state:
- `EMPTY` / `WAITING_PERIOD` / `CLOSED_SUCCESS` / `CLOSED_NEGATIVE` → `🌙 Месячные`
- `WAITING_COKE` / `COKE_ACTIVE` → `💊 Коки`

## Status circles on the main card

- 🟡 — on time (date not yet passed)
- 🟠 — overdue (date passed)
- 🟢 — closed successfully
- ❌ — closed negatively

## Track A states (TrackStateKind)

| State | Meaning | Card line |
|---|---|---|
| `EMPTY` | No Track A activity | (none) |
| `WAITING_PERIOD` | Period expected, not yet started | `🟡 🌙 25 мая через 5 дн.` |
| `WAITING_COKE` | Period started, coke not yet scheduled | `🟢 🌙 13 мая` |
| `COKE_ACTIVE` | Coke course in progress | `🟢 🌙 13 мая` + `🟡 💊 3 июня 5/21` |
| `CLOSED_SUCCESS` | Coke finished normally | `🟢 🌙 13 мая` + `🟢 💊 30 мая 21/21` |
| `CLOSED_NEGATIVE` | Period cancelled or coke stopped | `❌ 🌙 13 мая` or `❌ 💊 20 мая` |

---

## Flow: Месячные (period waiting)

### Step 1 — first tap `🌙 Месячные` (track empty/closed)

Dispatcher enters period waiting calendar:

```
🧑‍⚕️ Гулбахор — после лечения
24 лет 📍 Сурхандарьинская

🌸 Сурмама

«Выбери дату»
[календарь]
[◀ Отмена]
```

- Pick date → `ACTION_SCHEDULED(kind=period_waiting)` → main card with `WAITING_PERIOD`:
  ```
  🟡 🌙 25 мая через 5 дн.

  [🌙 Месячные]
  ```
- `◀ Отмена` → main card, no changes

### Step 2 — second tap `🌙 Месячные` (WAITING_PERIOD)

Dispatcher renders period sub-card:

```
🧑‍⚕️ Гулбахор — после лечения
24 лет 📍 Сурхандарьинская

🌙 сегодня

[🟢 Начались]     [📅 Перенести]
[◀ Назад]          [❌ Не начались]
```

#### 🟢 Начались — direct action (no calendar)

Writes `ACTION_COMPLETED(reason_code=period_started)` with `period_date`. Returns to main card:

```
🟢 🌙 13 мая

[💊 Коки]
```

State becomes `WAITING_COKE`. Period line stays visible. Button changes to `💊 Коки`.

#### 📅 Перенести

Text input (LLM) → calendar with new date → main card with updated expected date. Writes `ACTION_EXTENDED` event. Extension counter increments.

#### ❌ Не начались

Text input (LLM) → main card. Writes `ACTION_CANCELLED(reason_code=period_cancelled)`:

```
❌ 🌙 13 мая
┊ причина ┊

[🌙 Месячные]
```

#### ◀ Назад

Return to main card, no changes.

---

## Flow: Коки (coke course)

### Step 1 — first tap `💊 Коки` (WAITING_COKE)

Dispatcher enters coke start calendar:

```
🧑‍⚕️ Гулбахор — после лечения
24 лет 📍 Сурхандарьинская

🌸 Сурмама

«Выбери дату»
[календарь]
[◀ Отмена]
```

- Pick date → `ACTION_SCHEDULED(kind=coke_course)` → main card with `COKE_ACTIVE`:
  ```
  🟢 🌙 13 мая
  🟡 💊 3 июня 1/21

  [💊 Коки]
  ```
- `◀ Отмена` → main card (WAITING_COKE state preserved)

### Step 2 — second tap `💊 Коки` (COKE_ACTIVE)

Dispatcher renders coke sub-card:

```
🧑‍⚕️ Гулбахор — после лечения
24 лет 📍 Сурхандарьинская

💊 3 июня 5/21

[🟢 Готово]        [📅 Продлить]
[◀ Назад]          [❌ Перестала]
```

#### 🟢 Готово

Calendar with end date → main card. Writes `ACTION_COMPLETED(reason_code=coke_course_finished)`:

```
🟢 🌙 13 мая
🟢 💊 30 мая 21/21

[🌙 Месячные]
```

Counter shows actual days taken. Button returns to `🌙 Месячные`.

#### 📅 Продлить

Text input (LLM, reason only) → main card. Date is automatic (`business_today()`), no calendar. Writes `COKE_EXTENDED` event. Counter resets to 1/21, end date +21 days:

```
🟢 🌙 13 мая
🟡 💊 3 июня 1/21
┊ врач назначил ещё одну пачку ┊

[💊 Коки]
```

#### ❌ Перестала

Text input (LLM) → calendar with stop date → main card. Writes `ACTION_CANCELLED(reason_code=stopped_coke)`:

```
🟢 🌙 13 мая
❌ 💊 20 мая
┊ причина ┊

[🌙 Месячные]
```

#### ◀ Назад

Return to main card, no changes.

---

## Events in DB

All Track A events stored in `candidate_events`:

| Event | Type | Payload keys |
|---|---|---|
| Schedule period waiting | `action_scheduled` | `kind=period_waiting`, `expected_date` |
| Reschedule period | `action_extended` | `previous_event_id`, `new_expected_date` |
| Period started | `action_completed` | `previous_event_id`, `reason_code=period_started`, `period_date` |
| Cancel period | `action_cancelled` | `previous_event_id`, `reason_code=period_cancelled`, `short_ru/uz`, `full_ru/uz` |
| Start coke course | `action_scheduled` | `kind=coke_course`, `start_date` |
| Extend coke | `coke_extended` | `previous_event_id`, `start_date`, `short_ru/uz`, `full_ru/uz` |
| Finish coke | `action_completed` | `previous_event_id`, `reason_code=coke_course_finished`, `end_date` |
| Stop coke | `action_cancelled` | `previous_event_id`, `reason_code=stopped_coke`, `stop_date`, `short_ru/uz`, `full_ru/uz` |

## Filter behavior

Track A contacts appear under the `TRACK_A` filter category. Sub-filters:
- **COKE** — includes `COKE_ACTIVE` and `WAITING_COKE`
- **PERIOD** — includes `WAITING_PERIOD`

Tapping an already-active filter re-enters the filter menu (shows sub-filter options), no popup.
