# Phase S28 — Track A: 11 bug fixes (месячные + коки rendering, counters, dates, LLM/calendar context, idle list)

## Summary table

| # | Bug | What's broken | Where to fix |
|---|---|---|---|
| 1 | «Начались» → no calendar | No way to pick actual period start date | handler: add calendar step, save `period_date` to event payload |
| 2 | «Перенести» reason missing on card | Reschedule reason text not shown under period line | fold: carry `full_ru`/`full_uz` in WAITING_PERIOD; render: emit accordion |
| 3 | Period LLM/calendar: no track line | Manager loses context — no period state shown on input screens | render: add period track line to flow screen builder (period flows) |
| 4 | «Коки» button green after «Начались» | Button looks completed, but coke not started yet | render: WAITING_COKE → `styled_button(..., style="primary")` |
| 5 | «Готово» date from button press | `closed_at` = `ev.created_at` instead of calendar date | handler: save calendar date as `payload.end_date`; fold: read it |
| 6 | «Готово» counter 0/21 | Counter wrong because `closed_at` wrong | consequence of #5 — no separate fix needed |
| 7 | «Продлить» date/counter unchanged | End date and denominator stay /21 after extension | fold: handle `ACTION_EXTENDED` for `coke_event_id`; render: use `extension_count` |
| 8 | «Продлить» reason missing on card | Extension reason text not shown under coke line | fold: carry `full_ru`/`full_uz` from latest extension; render: emit accordion |
| 9 | «Перестала» no counter | Manager can't see how many days girl took coke | render: add `{actual}/{total}` counter to CLOSED_NEGATIVE + STOPPED_COKE line |
| 10 | Coke LLM/calendar: no track line | Manager loses context — no coke state shown on input screens | render: add coke track line to flow screen builder (coke flows) |
| 11 | Idle list (💤): Track A missing data | No short reason, no counter, wrong date for Track A entries | `idle_line.py`: pass `short_ru`/`short_uz`, add counter for 💊 |

---

## 1. Calendar after "Начались" for actual period start date

### Problem
When a manager taps "🟢 Начались" on the period sub-card, the bot immediately returns to the main card without asking for the actual start date. The period may have started yesterday or several days ago, but the manager is pressing the button only now. There is no way to specify when the period actually started.

### Solution
After pressing "🟢 Начались" → open a calendar → manager picks the date when the period actually started → return to main card. Handler must save the selected date into `payload.period_date` of the `ACTION_COMPLETED` event. The fold already reads this field (line 156 in `period.py`).

### Flow (updated)

- **🟢 Начались** → calendar "Когда начались?":
```
«Когда начались?»
[календарь]
[◀ Отмена]
```
→ pick date → main card:
```
🟢 🌙 13 мая

[💊 Коки]
```

- **◀ Отмена** → return to period sub-card (where the manager came from), no changes.

---

## 2. "Перенести" reason not displayed on main card

### Problem
After "📅 Перенести" flow (text input → LLM → calendar → main card), the main card shows only the rescheduled date without the reason. The reason text collected via LLM is lost from the UI.

### Current (bug):
```
🟡 🌙 29 мая через 15 дн.

[🌙 Месячные]
```

### Expected:
```
🟡 🌙 29 мая через 15 дн.
┊ врач сказал подождать ┊

[🌙 Месячные]
```

### Solution
Main card render must display the `short` text from the reschedule event under the period date line. `PeriodTrackState` for `WAITING_PERIOD` must carry `full_ru`/`full_uz` from the latest `ACTION_EXTENDED` event. `build_track_a_lines` for `WAITING_PERIOD` must emit a `TrackLine` with `full_ru`/`full_uz`, same accordion pattern as "Не начались" / "Перестала".

---

## 3. Track state line on LLM input and calendar screens (period flows)

### Problem
When a manager enters the LLM text input or calendar screen from any period flow (Перенести, Не начались, Начались), the screen shows only the contact header (name, age, city, program). The current track state is missing — the manager loses context about what they're acting on.

### Current:
```
🧑‍⚕️ Зулфия — просрочка месячных
27 лет 📍 Самаркандская

🌸 Сурмама

«Введите текст...»
[◀ Отмена]
```

### Expected:
```
🧑‍⚕️ Зулфия — просрочка месячных
27 лет 📍 Самаркандская

🌸 Сурмама

🟡 🌙 14 мая

«Введите текст...»
[◀ Отмена]
```

### Expected (calendar):
```
🧑‍⚕️ Зулфия — просрочка месячных
27 лет 📍 Самаркандская

🌸 Сурмама

🟡 🌙 14 мая

«Выбери дату»
[календарь]
[◀ Отмена]
```

### Track state line variants by flow

All flows enter from WAITING_PERIOD state. Possible track state lines:
- `🟡 🌙 14 мая` — on time
- `🟡 🌙 сегодня` — expected today
- `🟠 🌙 10 мая просрочка 4 дн.` — overdue

| Flow | Screens | Possible lines |
|---|---|---|
| Перенести | text input (LLM) + calendar | `🟡 🌙 дата` or `🟠 🌙 дата просрочка N дн.` |
| Не начались | text input (LLM) | `🟡 🌙 дата` or `🟠 🌙 дата просрочка N дн.` |
| Начались | calendar | `🟡 🌙 дата` or `🟠 🌙 дата просрочка N дн.` |

### Solution
All period LLM input screens and period calendar screens must include the current track state line between the contact header and the prompt/calendar.

---

## 4. "Коки" button green instead of blue after "Начались"

### Problem
After pressing "🟢 Начались" on the period sub-card, the main card shows the `💊 Коки` button in green (as if the action is already completed). The button should be blue (primary) — coke has not been started yet, the manager only just confirmed the period started.

### Current (bug):
```
🟢 🌙 14 мая

[💊 Коки]  ← green (looks like action is done)
```

### Expected:
```
🟢 🌙 14 мая

[💊 Коки]  ← blue/primary
```

### Solution
WAITING_COKE state must render the `💊 Коки` button with `styled_button(..., style="primary")`.

---

## 5. Coke "Готово" close date taken from button press, not from calendar

### Problem
After "🟢 Готово" → calendar → manager picks end date (e.g. June 2), the fold uses `ev.created_at.date()` as `closed_at` (line 171 in `period.py`) instead of the date selected in the calendar. The selected date is either not saved into the `ACTION_COMPLETED` event payload or not read by the fold.

### Current (bug):
Manager picks June 2 in calendar, but card shows:
```
🟢 🌙 14 мая
🟢 💊 14 мая 0/21
```
`closed_at` = May 14 (button press date), not June 2 (calendar date).

### Expected:
```
🟢 🌙 14 мая
🟢 💊 2 июня 19/21
```
`closed_at` = June 2 (calendar date). Counter = actual days from `coke_start` to selected end date.

### Solution
1. Handler must save the calendar-selected date into `ACTION_COMPLETED` event payload as `payload.end_date`
2. Fold (line 171 in `period.py`) must read `end_date` from payload for `closed_at` instead of `ev.created_at.date()`, same pattern as `stop_date` in `STOPPED_COKE` (line 196-200)

---

## 6. Coke close counter shows 0/21 instead of actual days taken

### Problem
After "🟢 Готово", the counter shows `0/21` instead of the actual number of coke days taken. Root cause is the same as bug #5 — `closed_at` equals `coke_start` (both May 14), so `(closed_at - coke_start).days + 1 = 1`, but even that doesn't match the displayed `0/21`.

### Current (bug):
```
🟢 💊 14 мая 0/21
```

### Expected (if coke started May 14, ended June 2):
```
🟢 💊 2 июня 19/21
```
Counter = `(June 2 - May 14).days + 1 = 20` → `min(20, 21)` = `20/21`.

### Solution
Once bug #5 is fixed (correct `closed_at` from calendar), the counter formula `(closed_at - coke_start).days + 1` will produce the correct value. No separate fix needed — this bug is a consequence of bug #5.

---

## 7. "Продлить" — end date and counter not updated after extension

### Problem
After "📅 Продлить" flow (text → LLM → main card), the coke line on the main card still shows the old end date and old counter denominator `/21`. The extension should shift the end date forward by +21 days and increase the denominator.

### How extensions work in the database
Each extension creates a separate `ACTION_EXTENDED` event in `candidate_events` with `previous_event_id` pointing to the current coke event. The fold reads `new_expected_date` from the payload.

### Example: one extension

Before extending (coke started May 14, day 10):
```
🟡 💊 3 июня 10/21
```

After one "Продлить":
```
🟡 💊 24 июня 10/42
┊ врач назначил ещё одну пачку ┊
```
- End date: shifted +21 days (3 июня → 24 июня)
- Counter denominator: 21 → 42 (two packs)
- Counter numerator: stays at current day (10)

### Example: two extensions

After second "Продлить":
```
🟡 💊 15 июля 10/63
┊ назначили третью пачку ┊
```
- End date: shifted another +21 days (24 июня → 15 июля)
- Counter denominator: 42 → 63 (three packs)

### Current (bug):
End date and counter `/21` do not change after extending. The LLM reason text is not displayed.

### Solution
1. Fold must update `coke_start` end date calculation to account for `extension_count`: `end_day = coke_start + timedelta(days=20 + 21 * extension_count)`
2. `build_coke_track_line` must use `_COKE_TOTAL * (1 + extension_count)` as denominator instead of hardcoded `21`
3. `extension_count` must be tracked and passed through `PeriodTrackState`

**Note:** The current fold handles `ACTION_EXTENDED` only for `waiting_chain_ids` (period reschedule, line 140). For coke extensions, the fold must also handle `ACTION_EXTENDED` when `prev == coke_event_id` — update `coke_start` end date and increment `extension_count` in COKE_ACTIVE state.

---

## 8. "Продлить" — reason text not shown on main card

### Problem
After "📅 Продлить" flow with LLM text input, the main card shows only the coke line without the reason underneath. The LLM-normalized reason (`short_ru`/`short_uz`, `full_ru`/`full_uz`) is saved into the `ACTION_EXTENDED` event but not rendered.

### Current (bug):
```
🟡 💊 24 июня 10/42
```

### Expected:
```
🟡 💊 24 июня 10/42
┊ врач назначил ещё одну пачку ┊
```

### Solution
`build_coke_track_line` (or the calling code in `build_track_a_lines`) must include `full_ru`/`full_uz` from the latest extension event in the `TrackLine`, same accordion pattern as "Не начались" / "Перестала".

---

## 9. "Перестала" — no counter showing actual days taken

### Problem
After "❌ Перестала" flow (text → LLM → calendar → main card), the coke line shows `❌ 💊 21 мая` without a counter. The manager cannot see how many days the girl actually took coke before stopping.

The fold already calculates `coke_total_days = (closed_at - coke_start).days + 1` (line 202 in `period.py`) and stores it in `PeriodTrackState.coke_total_days`, but the render (`track_a_line.py` line 104) does not display it.

### Current (bug):
```
❌ 💊 21 мая
┊ Отказывается участвовать — причины не уточнены. ┊
```

### Expected (coke started May 15, stopped May 21 = 7 days):
```
❌ 💊 21 мая 7/21
┊ Отказывается участвовать — причины не уточнены. ┊
```

Counter = actual days taken / total expected (21, or 42/63 if extended).

### Solution
`build_track_a_lines` for `CLOSED_NEGATIVE` + `STOPPED_COKE` must include `{actual_days}/{total}` counter after the date, same format as `CLOSED_SUCCESS`.

---

## 10. Track state line on LLM input and calendar screens (coke flows)

### Problem
When a manager enters the LLM text input or calendar screen from any coke flow (Готово, Продлить, Перестала), the screen shows only the contact header (name, age, city, program). The current coke track line is missing — the manager loses context about the coke course.

### Expected (Готово — calendar):
```
🧑‍⚕️ Зулфия — просрочка месячных
27 лет 📍 Самаркандская

🌸 Сурмама

🟡 💊 3 июня 10/21

«Выбери дату»
[календарь]
[◀ Отмена]
```

### Expected (Продлить — LLM text input):
```
🧑‍⚕️ Зулфия — просрочка месячных
27 лет 📍 Самаркандская

🌸 Сурмама

🟡 💊 3 июня 10/21

«Введите текст...»
[◀ Отмена]
```

### Expected (Перестала — LLM text input):
```
🧑‍⚕️ Зулфия — просрочка месячных
27 лет 📍 Самаркандская

🌸 Сурмама

🟡 💊 3 июня 10/21

«Введите текст...»
[◀ Отмена]
```

### Expected (Перестала — calendar after LLM):
```
🧑‍⚕️ Зулфия — просрочка месячных
27 лет 📍 Самаркандская

🌸 Сурмама

🟡 💊 3 июня 10/21

«Выбери дату»
[календарь]
[◀ Отмена]
```

### Coke track line variants

All coke flows enter from COKE_ACTIVE state. Possible lines:
- `🟡 💊 3 июня 10/21` — on time
- `🟠 💊 3 июня 21/21 просрочка 3 дн.` — overdue

| Flow | Screens | Possible lines |
|---|---|---|
| Готово | calendar | `🟡 💊 дата день/21` or `🟠 💊 дата день/21 просрочка N дн.` |
| Продлить | LLM text input | `🟡 💊 дата день/42+` or `🟠 💊 дата день/42+ просрочка N дн.` |
| Перестала | LLM text input + calendar | `🟡 💊 дата день/21` or `🟠 💊 дата день/21 просрочка N дн.` |

### Solution
All coke LLM input screens and coke calendar screens must include the current coke track line between the contact header and the prompt/calendar.

---

## 11. Idle list (💤) — Track A missing short reason, counter, and wrong date

### Problem
In the idle list (💤 section), Track A entries (`❌ 💊` coke stopped, `❌ 🌙` period cancelled) have three issues:
1. **No short reason text** — the LLM-normalized reason is not displayed, even though Track B/C/D show it
2. **No counter for coke** — closed coke entries don't show actual days taken (e.g. `7/21`)
3. **Wrong date for coke** — `closed_at` comes from `ev.created_at.date()` instead of the calendar-selected stop date (same root cause as bug #5)

Root cause in code: `idle_line.py` line 24 passes empty strings `""` for `short_ru`/`short_uz` for Track A, unlike Track B/C/D. Counter and date issues inherited from the card render bugs (#5, #9).

### Current (bug):
```
8. Зулфия — просрочка месячных
↳ 💤 ❌ 💊 21 мая

9. Муниса — отмена месячных
↳ 💤 ❌ 🌙 1 мая
```

### Expected:
```
8. Зулфия — просрочка месячных
↳ 💤 ❌ 💊 21 мая 7/21
«Отказывается участвовать — причины не уточнены.»

9. Муниса — отмена месячных
↳ 💤 ❌ 🌙 1 мая
«Не отвечала на звонки.»
```

### Solution
1. Pass `row.track_a.short_ru` / `row.track_a.short_uz` instead of `""` in `idle_line.py` line 24
2. Add `coke_total_days` counter to the line when icon is `💊` (format: `{actual}/{total}`)
3. Date fix comes from bug #5 — once `closed_at` uses calendar date, the list will display correctly too

---

## Spec sync (MANDATORY final task)

Read ALL existing spec files in `docs/potential/` and update them so a person unfamiliar with the codebase can fully understand every Track A flow. The specs must be the single source of truth for business logic — future sessions will read these specs before writing code.

### What to document

**Complete Track A cycle (месячные → коки → месячные):**
- Every button, every screen, every outcome for each state
- Exact flow diagrams: what happens on each tap, in what order
- Button label and color rules by state (which button, what color, when)

**"Начались" flow (updated in this phase):**
- Calendar appears after pressing "Начались"
- Manager picks actual period start date
- Calendar date restrictions (if any)
- What gets saved, what appears on card

**Main card rendering rules for every Track A state:**
- Which lines appear (period line, coke line, or both)
- Date shown on each line and where it comes from
- Counter format: `{actual_days}/{total}` — when shown, how calculated
- `total` = 21 × (1 + extension_count)
- Reason text (`short`/`full`) — which states show it, accordion pattern
- Circle colors: 🟡 = on time, 🟠 = overdue, 🟢 = closed success, ❌ = closed negative

**Extension ("Продлить") rules:**
- End date shifts +21 days per extension
- Counter denominator increases: /21 → /42 → /63
- Reason text from each extension is shown under coke line

**LLM input and calendar screen rules:**
- All period flows show current period track line
- All coke flows show current coke track line
- Line appears between contact header and prompt/calendar
- All possible line variants listed per flow

**Idle list (💤) rendering:**
- Track A entries show short reason text (same as Track B/C/D)
- Coke entries show counter `{actual}/{total}`
- Date = calendar-selected close date, not event creation date

**Calendar date restrictions (for all Track A calendars):**
- NO restrictions on any calendar. Manager can pick any date (past, today, future)
- Applies to all Track A calendars: Начались, Готово, Перестала, Перенести
- Reason: anomalous dates are tracked via analytics, not blocked in UI

### Files to update
Find all files in `docs/potential/` that mention Track A, месячные, коки, period, or coke. Update every one. If no suitable file exists, create one. After updating, verify that the specs cover 100% of Track A business logic with no gaps.
