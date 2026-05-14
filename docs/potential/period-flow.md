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
| `WAITING_PERIOD` | Period expected, not yet started | `🟡 🌙 25 мая через 5 дн.` + optional accordion |
| `WAITING_COKE` | Period started, coke not yet scheduled | `🟢 🌙 13 мая` |
| `COKE_ACTIVE` | Coke course in progress | `🟢 🌙 13 мая` + `🟡 💊 3 июня 5/21` + optional accordion |
| `CLOSED_SUCCESS` | Coke finished normally | `🟢 🌙 13 мая` + `🟢 💊 2 июня 19/21` |
| `CLOSED_NEGATIVE` | Period cancelled or coke stopped | `❌ 🌙 13 мая` or `❌ 💊 20 мая 7/21` + accordion |

### Counter formula
- Counter format: `{actual_days}/{total}` where `total = 21 × (1 + extension_count)`
- `COKE_ACTIVE`: `display_day = min(coke_day, total)`
- `CLOSED_SUCCESS`: `actual_days = (closed_at - coke_start).days + 1`, capped at `total`
- `CLOSED_NEGATIVE` (stopped_coke): `coke_total_days / total`

### Button styling
- `WAITING_COKE`: `💊 Коки` button is **blue (primary)**, not green — coke not started yet
- `COKE_ACTIVE`: button follows normal `_action_btn_style` rules (green when active)

### Accordion (reason text)
- `WAITING_PERIOD` after reschedule: shows `full_ru`/`full_uz` from latest `ACTION_EXTENDED`
- `COKE_ACTIVE` after extension: shows `full_ru`/`full_uz` from latest `COKE_EXTENDED`
- `CLOSED_NEGATIVE`: shows `full_ru`/`full_uz` from the cancellation event

### Flow screen context
All period LLM input and calendar screens show the current period track line between the header and the prompt. All coke LLM input and calendar screens show the current coke track line.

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

#### 🟢 Начались — calendar picker for actual start date

Opens calendar for the manager to pick the actual period start date:

```
🧑‍⚕️ Гулбахор — после лечения
24 лет 📍 Сурхандарьинская

🌸 Сурмама

🟡 🌙 14 мая

«Выбери дату»
[календарь]
[◀ Отмена]
```

The current period track line is shown between the header and the calendar for context.

- Pick date → `ACTION_COMPLETED(reason_code=period_started, period_date=<selected>)` → main card:
  ```
  🟢 🌙 13 мая

  [💊 Коки]
  ```
- `◀ Отмена` → back to period sub-card (where the manager came from)

State becomes `WAITING_COKE`. Period line stays visible. Button changes to `💊 Коки` (styled blue/primary, not green).

**Calendar date restrictions:** NO restrictions. Manager can pick any date (past, today, future). Anomalous dates tracked via analytics, not blocked in UI.

#### 📅 Перенести

Text input (LLM) → calendar with new date → main card with updated expected date. Writes `ACTION_EXTENDED` event. Extension counter increments. The reason text is shown as an accordion under the period line on the main card:

```
🟡 🌙 29 мая через 15 дн.
┊ врач сказал подождать ┊

[🌙 Месячные]
```

LLM input and calendar screens show the current period track line for context.

#### ❌ Не начались

Text input (LLM) → main card. Writes `ACTION_CANCELLED(reason_code=period_cancelled)`:

```
❌ 🌙 13 мая
┊ причина ┊

[🌙 Месячные]
```

LLM input screen shows current period track line for context.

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

Calendar with end date → main card. Writes `ACTION_COMPLETED(reason_code=coke_course_finished, end_date=<selected>)`. The fold reads `end_date` from payload for `closed_at` (not `ev.created_at`):

```
🟢 🌙 13 мая
🟢 💊 2 июня 19/21

[🌙 Месячные]
```

Counter = `(closed_at - coke_start).days + 1`, capped at `total`. Total = `21 × (1 + extension_count)`. Button returns to `🌙 Месячные`. Calendar screen shows current coke track line for context.

**Calendar date restrictions:** NO restrictions.

#### 📅 Продлить

Text input (LLM, reason only) → main card. Writes `COKE_EXTENDED` event. Extension keeps original `coke_start`, increments `extension_count`. End date shifts +21 days per extension. Counter denominator increases: `/21` → `/42` → `/63`.

After one extension (day 10 of original course):
```
🟢 🌙 13 мая
🟡 💊 24 июня 10/42
┊ врач назначил ещё одну пачку ┊

[💊 Коки]
```

After two extensions:
```
🟢 🌙 13 мая
🟡 💊 15 июля 10/63
┊ назначили третью пачку ┊

[💊 Коки]
```

The reason text from each extension is shown as an accordion under the coke line. LLM input screen shows the current coke track line for context.

#### ❌ Перестала

Text input (LLM) → calendar with stop date → main card. Writes `ACTION_CANCELLED(reason_code=stopped_coke, stop_date=<selected>)`. Counter shows actual days taken / total:

```
🟢 🌙 13 мая
❌ 💊 20 мая 7/21
┊ причина ┊

[🌙 Месячные]
```

Counter = `coke_total_days / (21 × (1 + extension_count))`. LLM input and calendar screens show current coke track line for context.

**Calendar date restrictions:** NO restrictions.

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

## Calendar date restrictions

**NO restrictions on any Track A calendar.** Manager can pick any date (past, today, future). Applies to all calendars: Начались, Готово, Перестала, Перенести, period waiting picker. Anomalous dates are tracked via analytics, not blocked in UI.

## Idle list rendering

Track A entries in the idle list (`💤` section):
- Show short reason text (`closed_reason_ru`/`closed_reason_uz`) — same as Track B/C/D
- Coke entries show counter: `💤 ❌ 💊 20 мая 7/21`
- Period entries show date only: `💤 ❌ 🌙 12 апр.`
- Close date comes from the calendar-selected date in the event payload (`end_date` or `stop_date`), not `ev.created_at`

## Filter behavior

Track A contacts appear under the `TRACK_A` filter category. Sub-filters:
- **COKE** — includes `COKE_ACTIVE` and `WAITING_COKE`
- **PERIOD** — includes `WAITING_PERIOD`

Tapping an already-active filter re-enters the filter menu (shows sub-filter options), no popup.
