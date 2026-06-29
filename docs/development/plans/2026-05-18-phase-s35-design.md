# Phase S35 — Period + Coke independence (design)

## Goal
Make Period (🌙) and Coke (💊) fully independent tracks — like Other (🔖) and DIF (💉).
Keep the 🌙💊 submenu. Remove the sequential dependency (period must start before coke).

## TL;DR — what to change (3 files, ~20 lines of actual code changes)

1. **`track_a_line.py`** — split `build_track_a_lines` (55-201) into two independent functions: `build_period_lines(period, today)` + `build_coke_lines(coke, today)`. Old function becomes thin wrapper. See §"Implementation approach" + §"Function disposition table" + §"Exact rendering spec".
2. **`flow_screen.py:66-71`** — replace `build_track_a_lines` / `build_coke_track_line` imports with `build_period_lines` / `build_coke_lines`. See §"flow_screen.py — FIX".
3. **`card.py:540,568`** — pass `card_fetcher` to `enter_period_picker` and `enter_coke_picker` in submenu handlers (fixes missing header on initial calendar screens). See §"card.py submenu handlers — FIX".

**Everything below is reference:** mockups proving correctness (23 main card states + 47 flow screens), bug analysis, rendering spec tables, flow documentation. One Plan session, one implementation session.

## What changes on the card — visual scope

Only ONE zone changes — the 🌙 and 💊 track lines in the card body. Everything else is untouched:

```
Каримова Саида                    ← UNCHANGED (header)
29 лет  📍 Ташкент                ← UNCHANGED
🍌 165/58 (ИМТ 21)               ← UNCHANGED
🩸 II(+)  👶 1                    ← UNCHANGED

🎯 Сурмама                        ← UNCHANGED (program line)

🟡 🔖 25 мая через 7 дн.           ← UNCHANGED (Track C line)
════════════════════════════════════
🟡 🌙 20 мая через 2 дн.          ← S35: now renders INDEPENDENTLY
🟡 💊 1 июн 7/21                   ← S35: now renders INDEPENDENTLY
════════════════════════════════════
🟢 🧪 15 мая                      ← UNCHANGED (Track B lines)
🟡 🤒 1 июн через 14 дн.          ← UNCHANGED

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │    ← UNCHANGED (button colors already independent since S31)
│ 🔖 Другое   │ 💉 ДИФ      │    ← UNCHANGED
│ ✈️ Вылет    │ ✏️ Изменить │    ← UNCHANGED
│ ↩️ В обзвон │ 🗑 В архив   │    ← UNCHANGED
│       ◀ К списку            │    ← UNCHANGED
└─────────────────────────────┘
```

**What does NOT change (already independent or unrelated):**
- Header (name, age, city, BMI, blood type, children)
- Program line (🎯 Сурмама / Сурмама + донор)
- Track C lines (🔖 Другое)
- Track B lines (🧪🥼🤒🥼🥼) — all stages
- Track D lines (💉 ДИФ, ✈️ Вылет)
- ALL button colors and layout — already independent since S31
- Submenu 🌙💊 — calls `build_all_track_lines` → auto-fixed by the renderer split
- Accordion mechanism — same `<blockquote expandable>` logic, each track just carries its own `full_ru/uz`
- Sub-period and sub-coke screens — rendered by separate independent renderers
- Handler change: ONLY `card.py` submenu (pass `card_fetcher` to initial calendars — see §5). No service changes, no DB changes

---

## Current behavior reference (BEFORE changes)

### Program line (header, independent of tracks)
The program line renders between the header and the track body.
4 variants based on `compute_effective_program(contact, events)`:
- `🎯 Сурмама` — `contact.program_type == "surrogate"`
- `🎯 Сурмама + донор` — `contact.program_type == "surrogate_donor"` and latest `ANALYSIS_DONOR_RESULT` verdict != "rejected"
- `🎯 Сурмама` — `contact.program_type == "surrogate_donor"` but latest `ANALYSIS_DONOR_RESULT` verdict == "rejected" → downgrade to "surrogate"
- *(line absent)* — `contact.program_type is None`, `_program_line()` returns None, no line rendered

### Date rendering rules (from `weekday.py`)
- `format_date_with_relative(emoji, target, today)`:
  - `delta == 0` → `{emoji} сегодня`
  - `delta > 0` → `{emoji} {day} {month_short} через {N} дн.`
  - `delta < 0` → `{emoji} {day} {month_short} ⚠️ {N} дн. назад`
- `format_day_month_short(d, today)` → `15 мая` (same year) or `15 мая 2027` (different year)
- `status_circle(expected, today)` → `🟡` if `expected >= today`, `🟠` if `expected < today`

### Coke counter rendering (from `build_coke_track_line`)
- `total = 21 * (1 + extension_count)` — base 21 days × extensions
- `end_day = coke_start + timedelta(days=total - 1)` — the date shown is END of course, not start
- `display_day = min(coke_day, total)` — capped at total
- `counter = "{display_day}/{total}"` — e.g. "18/21" or "42/42"
- circle = `status_circle(end_day, today)` — 🟡 or 🟠
- if `coke_day > total` → overdue suffix: `⚠️ {N} дн. назад`

### Expandable accordion (`<blockquote expandable>`) — WHEN it appears
Each TrackLine carries `full_ru`/`full_uz`. If non-empty, `_build_card_body` renders
`<blockquote expandable>{html_escaped_text}</blockquote>` immediately after the line.
Shown as `▼ ...` in Telegram (collapsed by default, expandable on tap).
`format_full_text_block()` picks language by `_lang_var`, falls back cross-lang if one is empty.

**Accordion appears in exactly two cases (identical for 🌙 and 💊):**
1. **Extension (reschedule/extend)** — `ACTION_EXTENDED` (period) / `COKE_EXTENDED` (coke) writes LLM-normalized reason into `full_ru`/`full_uz`.
2. **Cancellation (cancel/stop)** — `ACTION_CANCELLED` writes LLM-normalized reason into `full_ru`/`full_uz`.

**Accordion is ABSENT** in all other cases: fresh scheduled cycle (`ACTION_SCHEDULED` resets `full_ru=""`), successful completion without prior extension.

**Inheritance rule:** `ACTION_COMPLETED` (period_started / coke_course_finished) does NOT write `full_ru`/`full_uz` — it inherits whatever was there before. So:
- Cycle with extension → completed = accordion **persists** (shows the extension reason)
- Cycle without extension → completed = accordion **absent** (inherited empty string)

**Overwrite rule:** if there was an extension and then a cancellation, the cancellation **overwrites** the extension text. The card shows only the cancellation reason.

**Full matrix per state (Period 🌙):**
| PeriodKind | Had extension? | Accordion? | Source text |
|---|---|---|---|
| WAITING | no | ❌ | `ACTION_SCHEDULED` reset to "" |
| WAITING | yes | ✅ | `ACTION_EXTENDED` LLM reason |
| STARTED | no | ❌ | inherited "" from SCHEDULED |
| STARTED | yes | ✅ | inherited text from ACTION_EXTENDED |
| CANCELLED | — | ✅ always | `ACTION_CANCELLED` own LLM reason (overwrites any prior extension text) |

**Full matrix per state (Coke 💊):**
| CokeKind | Had extension? | Accordion? | Source text |
|---|---|---|---|
| ACTIVE | no | ❌ | `ACTION_SCHEDULED` reset to "" |
| ACTIVE | yes | ✅ | `COKE_EXTENDED` LLM reason |
| FINISHED | no | ❌ | inherited "" from SCHEDULED |
| FINISHED | yes | ✅ | inherited text from COKE_EXTENDED |
| STOPPED | — | ✅ always | `ACTION_CANCELLED` own LLM reason (overwrites any prior extension text) |

### Button color rules for 🌙💊 (from `_is_track_a_active`, `_action_btn_style`)
- GREEN (success) — `period.kind == WAITING` or `coke.kind == ACTIVE`
- BLUE (primary) — everything else (EMPTY, STARTED, FINISHED, STOPPED, CANCELLED)
- RED (danger) — doctor rejected, or OTHER active, or active_count >= 2 and this track not active

### active_count rules for Track A (from `count_active_actions`)
- period WAITING → +1
- coke ACTIVE → +1
- These count independently toward the global max-2 limit

---

## ALL main card states for Period × Coke

All examples use today=18 мая. Header is identical in all cards, shown in full.
Period line always renders BEFORE coke line (independent tracks, fixed order: 🌙 then 💊).

### Screen 1 — EMPTY + EMPTY (nothing active)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 BLUE (active_count=0)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │  ← all BLUE
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
No track A lines in body. Both period and coke are EMPTY.

### Screen 2 — WAITING + EMPTY (on time, expected=20 мая)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟡 🌙 20 мая через 2 дн.

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 GREEN (period WAITING → active_count=1)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │  ← rest BLUE
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
🟡 because expected(20) >= today(18). `format_date_with_relative('🌙', 20 мая, 18 мая)` → `🌙 20 мая через 2 дн.`
No accordion — no extension (fresh SCHEDULED cycle).

### Screen 2a — WAITING + EMPTY (today, expected=18 мая)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟡 🌙 сегодня

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 GREEN
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
🟡 because expected(18) >= today(18). delta==0 → `🌙 сегодня`.
No accordion — no extension.

### Screen 2b — WAITING + EMPTY (overdue, expected=15 мая)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟠 🌙 15 мая ⚠️ 3 дн. назад

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 GREEN
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
🟠 because expected(15) < today(18). delta=-3 → `⚠️ 3 дн. назад`.
No accordion — no extension.

### Screen 2c — WAITING + EMPTY (with extension + accordion, expected=25 мая)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟡 🌙 25 мая через 7 дн.
▼ Перенесли на неделю, врач рекомендовал

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 GREEN
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
`▼ ...` = `<blockquote expandable>{full_ru}</blockquote>` from ACTION_EXTENDED payload.
extension_count is invisible on the card — only affects the expected date shift.
The accordion text is the LLM-normalized reason for the extension.

### Screen 3 — WAITING + FINISHED (period expected=20 мая, coke 21/21, closed=10 мая)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟡 🌙 20 мая через 2 дн.
🟢 💊 10 мая 21/21

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 GREEN (period WAITING → active_count=1)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
Period WAITING → active_count=1 → GREEN. Coke FINISHED does not count toward active_count.
🟡 = expected(20) >= today(18), on time. 🟢 💊 = coke course finished successfully, 21/21.
`coke_start=20 апр`, `closed_at=10 мая`, actual_days=(10−20)+1=21, counter="21/21".
Coke from a previous or current cycle — visible thanks to S35 independence (before S35, starting a new period_waiting reset coke state in the coupled `compute_track_a`).
No accordions — happy path for both tracks, no extensions.
**Accordion variants:** if period has ACTION_EXTENDED → accordion on 🌙 line.
If coke had COKE_EXTENDED before finishing → accordion on 💊 line (inherited extension text persists through FINISHED).

### Screen 4 — WAITING + STOPPED (period expected=20 мая, coke 16/21, stopped=5 мая)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟡 🌙 20 мая через 2 дн.
❌ 💊 5 мая 16/21
▼ Курс остановлен, побочные эффекты

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 GREEN (period WAITING → active_count=1)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
Period WAITING → active_count=1 → GREEN. STOPPED = cancellation → accordion **always present** on 💊 line.
❌ 💊 = coke course stopped (closed negative). 16/21 = stopped on day 16 of 21.
`coke_start=20 апр`, `closed_at=5 мая`, coke_total_days=16, total=21.
If coke had COKE_EXTENDED before stopping → the stop text **overwrites** the extension text (overwrite rule).
**Accordion variant:** if period also has ACTION_EXTENDED → accordion on 🌙 line too (both lines with accordions).

### Screen 5 — STARTED + EMPTY (period_date=10 мая)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟢 🌙 10 мая

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 BLUE (active_count=0)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
Period STARTED does not count toward active_count. Coke EMPTY → no 💊 line (coke was never scheduled).
🟢 🌙 = period started successfully on 10 мая. active_count=0 → BLUE.
No accordion — happy path, no extension before period_started.
**Accordion variant:** if period had ACTION_EXTENDED before period_started → accordion on 🌙 line (inherited extension text persists through STARTED).

### Screen 6 — STARTED + ACTIVE (period_date=10 мая, coke 7/21, end=1 июн)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 7/21

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 GREEN (coke ACTIVE → active_count=1)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
period STARTED does NOT count toward active_count. coke ACTIVE → +1 → GREEN.
🟢 🌙 = period started successfully. 🟡 💊 = end_day(1 июн) >= today(18 мая), on time.
`build_coke_track_line`: total=21, end_day=12 мая+20d=1 июн, coke_day=(18−12)+1=7, counter="7/21".
No accordions — neither had extension nor cancellation. Happy path for both.
**Accordion variants:** if period had extension before starting → accordion on 🌙 line.
If coke has COKE_EXTENDED → accordion on 💊 line + total becomes 42 (max one extension, blocked by `extension_count >= 1` guard in `coke_extend_flow.py`) — see Screen 6a.

### Screen 6a — STARTED + ACTIVE with coke extension (period_date=10 мая, coke 7/42, end=22 июн)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 22 июн 7/42
▼ Продлили курс, врач рекомендовал

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 GREEN (coke ACTIVE → active_count=1)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
Coke with COKE_EXTENDED: extension_count=1, total=21×2=**42**, end_day=12 мая+41d=22 июн.
`coke_start=12 мая`, coke_day=(18−12)+1=7, display_day=min(7,42)=7, counter="**7/42**".
🟡 = end_day(22 июн) >= today(18 мая), on time. End date shifted from 1 июн → 22 июн.
COKE_EXTENDED writes LLM-normalized reason into `full_ru`/`full_uz` → accordion on 💊 line.
🟢 🌙 = period started, no extension → no accordion on 🌙 line.

### Screen 7 — STARTED + FINISHED (period_date=25 апр, coke 21/21, closed=17 мая)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟢 🌙 25 апр
🟢 💊 17 мая 21/21

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 BLUE (active_count=0)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
Both completed successfully. active_count=0 (STARTED doesn't count, FINISHED doesn't count) → BLUE.
🟢 🌙 = period started. 🟢 💊 = coke course finished.
`coke_start=27 апр`, `closed_at=17 мая`, actual_days=(17−27)+1=21, counter="21/21".
No accordions — happy path without extensions for either track.
**Accordion variant:** if coke had COKE_EXTENDED before coke_course_finished → accordion on 💊 line (inherited extension text persists through FINISHED).

### Screen 7a — STARTED + FINISHED early (period_date=25 апр, coke 17/21, closed=11 мая)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟢 🌙 25 апр
🟢 💊 11 мая 17/21

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 BLUE (active_count=0)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
Coke finished early — before the full 21-day course. Still 🟢 (successful completion).
`coke_start=25 апр`, `closed_at=11 мая`, actual_days=(11−25)+1=**17**, total=21, counter="**17/21**".
From code: `counter = f"{min(actual_days, total)}/{total}"` → "17/21". The first number shows how many days the course actually ran, not capped by display_day (that's only for ACTIVE). `min()` prevents showing more than total if there's a data inconsistency.
🟢 💊 = coke_course_finished event, regardless of whether 21 days were completed.
No accordion — happy path, no extension.

### Screen 8 — STARTED + STOPPED (period_date=25 апр, coke 16/21, stopped=12 мая)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟢 🌙 25 апр
❌ 💊 12 мая 16/21
▼ Курс остановлен, побочные эффекты

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 BLUE (active_count=0)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
STOPPED = cancellation → accordion **always present** (ACTION_CANCELLED writes its own LLM text).
❌ 💊 = coke course stopped (closed negative). 16/21 = stopped on day 16 of 21.
`coke_start=27 апр`, `closed_at=12 мая`, coke_total_days=16, total=21.
🟢 🌙 = period started OK, no accordion (no extension before period_started).
**Accordion variant:** if period had extension before starting → accordion on 🌙 line too (both lines have accordions).
If coke had COKE_EXTENDED before stopping → the stop text **overwrites** the extension text (overwrite rule).

### Screen 9 — CANCELLED + EMPTY (cancelled=16 мая)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

❌ 🌙 16 мая
▼ Месячные отменены, девушка заболела

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 BLUE (active_count=0)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
CANCELLED = cancellation → accordion **always present** (ACTION_CANCELLED writes its own LLM text).
❌ 🌙 = period cancelled (closed negative). Coke EMPTY → no 💊 line (coke was never scheduled).
If period had extension before cancellation → the cancel text **overwrites** the extension text (overwrite rule).

### Screen 10 — CANCELLED + FINISHED (cancelled=16 мая, coke 21/21, closed=17 мая)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

❌ 🌙 16 мая
▼ Месячные отменены, девушка заболела
🟢 💊 17 мая 21/21

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 BLUE (active_count=0)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
Period CANCELLED → accordion always on 🌙 line. Coke FINISHED happy path → no accordion on 💊 line.
Order: period line first (❌ 🌙 + accordion), then coke line (🟢 💊). Fixed order: 🌙 before 💊.
`coke_start=27 апр`, `closed_at=17 мая`, actual_days=21, counter="21/21".
**Accordion variant:** if coke had COKE_EXTENDED before finishing → accordion on 💊 line too (both lines have accordions).

### Screen 11 — CANCELLED + STOPPED (cancelled=16 мая, coke 16/21, stopped=12 мая)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

❌ 🌙 16 мая
▼ Месячные отменены, девушка заболела
❌ 💊 12 мая 16/21
▼ Курс остановлен, побочные эффекты

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 BLUE (active_count=0)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
Both cancelled/stopped → both have accordions **always** (both are ACTION_CANCELLED events writing their own LLM text).
❌ 🌙 = period cancelled. ❌ 💊 = coke stopped. Two negative-closed lines, two accordions.
`coke_start=27 апр`, `closed_at=12 мая`, coke_total_days=16, total=21, counter="16/21".
active_count=0 (neither WAITING nor ACTIVE) → BLUE.
No sub-variants possible without accordion — CANCELLED and STOPPED always have LLM text.
If either had a prior extension → the cancel/stop text **overwrites** the extension text (overwrite rule).

### Screen 12 — EMPTY + ACTIVE (no period, coke 7/21, end=1 июн) ★ NEW S35

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟡 💊 1 июн 7/21

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 GREEN (coke ACTIVE → active_count=1)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
★ **NEW S35** — coke started independently, no period ever scheduled. Period EMPTY → no 🌙 line.
`coke_start=12 мая`, total=21, end_day=1 июн, coke_day=7, counter="7/21".
🟡 = end_day(1 июн) >= today(18 мая), on time. Coke ACTIVE → active_count=1 → GREEN.
No accordion — happy path, no extension.
**Accordion variant:** if coke has COKE_EXTENDED → accordion on 💊 line + total becomes 42 (max one extension, blocked by `extension_count >= 1` guard in `coke_extend_flow.py`).

### Screen 13 — EMPTY + FINISHED (no period, coke 21/21, closed=10 мая) ★ NEW S35

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟢 💊 10 мая 21/21

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 BLUE (active_count=0)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
★ **NEW S35** — coke finished without period ever being scheduled. Period EMPTY → no 🌙 line.
`coke_start=20 апр`, `closed_at=10 мая`, actual_days=21, counter="21/21".
No overdue possible — FINISHED is a terminal state. active_count=0 → BLUE.
No accordion — happy path, no extension before finishing.
**Accordion variant:** if coke had COKE_EXTENDED before coke_course_finished → accordion on 💊 line (inherited extension text persists through FINISHED).

### Screen 14 — EMPTY + STOPPED (no period, coke 16/21, stopped=5 мая) ★ NEW S35

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

❌ 💊 5 мая 16/21
▼ Курс остановлен, побочные эффекты

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 BLUE (active_count=0)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
★ **NEW S35** — coke stopped without period ever being scheduled. Period EMPTY → no 🌙 line.
STOPPED = cancellation → accordion **always present** (ACTION_CANCELLED writes its own LLM text).
`coke_start=20 апр`, `closed_at=5 мая`, coke_total_days=16, total=21, counter="16/21".
No overdue possible — STOPPED is a terminal state. active_count=0 → BLUE.
If coke had COKE_EXTENDED before stopping → the stop text **overwrites** the extension text (overwrite rule).

### Screen 15 — WAITING + ACTIVE (period expected=20 мая, coke 7/21, end=1 июн) ★ NEW S35

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟡 🌙 20 мая через 2 дн.
🟡 💊 1 июн 7/21

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 GREEN (WAITING+ACTIVE → active_count=2)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
★ **NEW S35** — both tracks active simultaneously! Period WAITING +1 and coke ACTIVE +1 → active_count=**2** → GREEN.
`_is_track_a_active` = true (both conditions met). Button stays GREEN regardless of active_count value.
🟡 🌙 = expected(20) >= today(18), on time. 🟡 💊 = end_day(1 июн) >= today(18 мая), on time.
`coke_start=12 мая`, total=21, end_day=1 июн, coke_day=7, counter="7/21".
No accordions — happy path for both, no extensions.
**Accordion variants:** period with ACTION_EXTENDED → accordion on 🌙. Coke with COKE_EXTENDED → accordion on 💊.

### Screen 15a — WAITING + ACTIVE (both overdue: period expected=10 мая, coke end=10 мая) ★ NEW S35

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟠 🌙 10 мая ⚠️ 8 дн. назад
🟠 💊 10 мая 21/21 ⚠️ 8 дн. назад

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 GREEN (still active — overdue doesn't change button color)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
Both overdue simultaneously — worst case scenario.
🟠 🌙: expected(10) < today(18) → delta=-8 → `⚠️ 8 дн. назад`. `format_date_with_relative('🌙', 10 мая, 18 мая)`.
🟠 💊: `coke_start=20 апр`, total=21, end_day=10 мая, coke_day=(18−20апр)+1=29, display_day=min(29,21)=21, counter="21/21". coke_day(29) > total(21) → overdue=8 → `⚠️ 8 дн. назад`. `status_circle(10 мая, 18 мая)` = 🟠.
Button still GREEN — `_is_track_a_active` checks state kind (WAITING/ACTIVE), not overdue status. active_count=2.

### Screen 16 — CANCELLED + ACTIVE (cancelled=16 мая, coke 7/21, end=1 июн) ★ NEW S35

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

❌ 🌙 16 мая
▼ Месячные отменены, девушка заболела
🟡 💊 1 июн 7/21

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 GREEN (coke ACTIVE → active_count=1)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
★ **NEW S35** — period was WAITING, then cancelled, but coke continues independently.
CANCELLED → accordion **always** on 🌙 line. Coke ACTIVE, on time → no accordion on 💊 line.
`_is_track_a_active`: period WAITING? No (CANCELLED). coke ACTIVE? Yes → true → GREEN.
active_count: CANCELLED doesn't count (+0), ACTIVE +1 → 1.
`coke_start=12 мая`, total=21, end_day=1 июн, coke_day=7, counter="7/21".
**Accordion variant:** coke with COKE_EXTENDED → accordion on 💊 too (both lines with accordions).

### Screen 16a — CANCELLED + ACTIVE (coke overdue: end=15 мая) ★ NEW S35

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

❌ 🌙 16 мая
▼ Месячные отменены, девушка заболела
🟠 💊 15 мая 21/21 ⚠️ 3 дн. назад

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │  ← 🌙💊 GREEN (coke ACTIVE → still active even if overdue)
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
Coke overdue: `coke_start=25 апр`, total=21, end_day=15 мая, coke_day=(18−25апр)+1=24, display_day=min(24,21)=21, counter="21/21". coke_day(24) > total(21) → overdue=3 → `⚠️ 3 дн. назад`. `status_circle(15 мая, 18 мая)` = 🟠.
Period CANCELLED → accordion always. Coke overdue but no accordion (no extension — overdue is not an accordion trigger).
Button still GREEN — overdue doesn't change button color, `_is_track_a_active` checks state kind only.

---

## Current bugs in `build_track_a_lines` (S35 fixes all of them)

`build_track_a_lines` (`track_a_line.py:55-201`) uses a cascading if/return chain where period and coke are interleaved. This causes 6 out of 16 combinations to render incorrectly:

### Control flow trace — every Period × Coke combination

| # | Period | Coke | Hits line | Renders NOW | Correct? |
|---|---|---|---|---|---|
| 1 | EMPTY | EMPTY | 62 (both EMPTY) | `[]` | ✅ |
| 2 | EMPTY | ACTIVE | 92 (`coke ACTIVE`, `period_date=None`) | 💊 only | ✅ period EMPTY → nothing to show |
| 3 | EMPTY | FINISHED | 108 (`coke FINISHED`) | 🟢💊 only | ✅ |
| 4 | EMPTY | STOPPED | 135 (`coke STOPPED`) | ❌💊 only | ✅ |
| 5 | WAITING | EMPTY | 65 (WAITING early return) | 🌙 only | ✅ |
| 6 | **WAITING** | **ACTIVE** | **65 (WAITING early return)** | **🌙 only** | **❌ coke ACTIVE hidden** |
| 7 | **WAITING** | **FINISHED** | **65 (WAITING early return)** | **🌙 only** | **❌ coke FINISHED hidden** |
| 8 | **WAITING** | **STOPPED** | **65 (WAITING early return)** | **🌙 only** | **❌ coke STOPPED hidden** |
| 9 | STARTED | EMPTY | 78 (STARTED + EMPTY) | 🟢🌙 | ✅ |
| 10 | STARTED | ACTIVE | 92 (`period_date` set → 🟢🌙) | 🟢🌙 + 💊 | ✅ |
| 11 | STARTED | FINISHED | 108 (`period_date` set → 🟢🌙) | 🟢🌙 + 🟢💊 | ✅ |
| 12 | STARTED | STOPPED | 135 (`period_date` set → 🟢🌙) | 🟢🌙 + ❌💊 | ✅ |
| 13 | CANCELLED | EMPTY | 161 (CANCELLED block) | ❌🌙 | ✅ |
| 14 | **CANCELLED** | **ACTIVE** | **92 (`period_date=None` for CANCELLED)** | **💊 only** | **❌ ❌🌙 line MISSING** |
| 15 | **CANCELLED** | **FINISHED** | **108 (`period_date=None`)** | **🟢💊 only** | **❌ ❌🌙 line MISSING** |
| 16 | **CANCELLED** | **STOPPED** | **135 (`period_date=None`)** | **❌💊 only** | **❌ ❌🌙 line MISSING** |

### Bug root causes

**Bug A — WAITING early return (lines 65-76):** when `period.kind == WAITING`, the function returns immediately with only the 🌙 line. Coke state is never checked. Affects combinations 6, 7, 8.

**Bug B — CANCELLED line unreachable (lines 161-199):** the CANCELLED block is at the BOTTOM of the if-chain. Coke ACTIVE/FINISHED/STOPPED checks fire FIRST (lines 92/108/135) and return before reaching line 161. Those checks only add a period line via `period.period_date`, which is always `None` for CANCELLED (period never reached STARTED). Result: coke line renders, but ❌🌙 line is missing. Affects combinations 14, 15, 16.

**Dead code:** lines 170-198 inside the CANCELLED block handle coke FINISHED and STOPPED, but this code is NEVER reached — those coke states return at lines 133/159 before reaching line 161.

### Why these bugs exist

Before S26, `compute_track_a` was the only fold — period and coke were coupled. `ACTION_SCHEDULED(period_waiting)` would reset coke state, making WAITING+ACTIVE and CANCELLED+ACTIVE impossible. The renderer matched this coupling.

S26 introduced independent `compute_period` + `compute_coke`. Production code (`card_service.py:65-66`) switched to the independent folds. But the renderer was never updated — it still assumes the old coupling constraints.

### Bug fix mapping — what each bug should render after S35

| # | Combination | Renders NOW (broken) | Should render after S35 | Reference screen |
|---|---|---|---|---|
| 6 | WAITING + ACTIVE | 🌙 only | 🌙 + 💊 | Screen 15 |
| 7 | WAITING + FINISHED | 🌙 only | 🌙 + 🟢💊 | Screen 3 |
| 8 | WAITING + STOPPED | 🌙 only | 🌙 + ❌💊 | Screen 4 |
| 14 | CANCELLED + ACTIVE | 💊 only | ❌🌙 + 💊 | Screen 16 |
| 15 | CANCELLED + FINISHED | 🟢💊 only | ❌🌙 + 🟢💊 | Screen 10 |
| 16 | CANCELLED + STOPPED | ❌💊 only | ❌🌙 + ❌💊 | Screen 11 |

### Silent bug in dead code: `coke_closed = period.closed_at` (line 171)

The dead CANCELLED block (lines 170-198) uses `period.closed_at` as the coke closed date:
```python
coke_closed = period.closed_at  # BUG: uses period's cancellation date for coke!
```
In the old coupled model this was intentional (cancelling period auto-cancelled coke at the same time, so dates matched). In the new independent model, coke has its OWN `closed_at`. The new `build_coke_lines` MUST use `coke.closed_at`, never `period.closed_at`.

---

## Implementation approach — EXTRACT, don't rewrite

**CRITICAL for the implementing session:** the new `build_period_lines` and `build_coke_lines` functions are NOT new rendering logic. They are EXTRACTIONS of existing code from `build_track_a_lines`. Every rendering formula, every `format_*` call, every guard check — copy from the existing code. Do not invent new rendering.

Source mapping:
- `build_period_lines` WAITING case → extract from lines 65-76
- `build_period_lines` STARTED case → extract from `_period_success_line` helper (lines 21-29)
- `build_period_lines` CANCELLED case → extract from lines 161-169
- `build_coke_lines` ACTIVE case → delegate to existing `build_coke_track_line` (lines 32-52)
- `build_coke_lines` FINISHED case → extract from lines 108-133
- `build_coke_lines` STOPPED case → extract from lines 135-159

### Function disposition table — every function in `track_a_line.py`

| Function | Lines | Fate after S35 | Details |
|---|---|---|---|
| `_period_success_line` | 21-29 | **KEEP AS-IS** | Called by `build_period_lines` STARTED case. No changes to the helper itself. |
| `build_coke_track_line` | 32-52 | **KEEP AS-IS** | Called by `build_coke_lines` ACTIVE case. No changes to the function itself. `flow_screen.py` stops importing it (uses `build_coke_lines` instead). |
| `build_track_a_lines` | 55-201 | **DELETE body → thin wrapper** | Remove 146 lines of coupled if/return chain. Replace with: `return build_period_lines(period, today) + build_coke_lines(coke, today)`. Keep the function name + signature for `track_line.py:43` backward compat. |
| `build_track_a_line` (singular) | 204+ | **REMOVE** | Dead code — not imported by any production file (verified by grep). |
| NEW `build_period_lines` | — | **ADD** | `(period: PeriodState, today: date) -> list[TrackLine]`. Handles 4 PeriodKind values independently. See rendering spec table. Exported — `flow_screen.py` imports it. |
| NEW `build_coke_lines` | — | **ADD** | `(coke: CokeState, today: date) -> list[TrackLine]`. Handles 4 CokeKind values independently. See rendering spec table. Exported — `flow_screen.py` imports it. |

---

## Exact rendering spec — per function, per state

### `build_period_lines(period: PeriodState, today: date) -> list[TrackLine]`

| PeriodKind | Guard | Returns [] if | Icon | Text format | Accordion |
|---|---|---|---|---|---|
| EMPTY | — | always | — | — | — |
| WAITING | `expected is not None` | expected is None | `status_circle(expected, today)` → 🟡/🟠 | `f"{circle} {format_date_with_relative('🌙', expected, today)}"` — note: 🌙 is INSIDE format_date_with_relative as the emoji param | `period.full_ru`, `period.full_uz` |
| STARTED | `period_date is not None` | period_date is None | 🟢 | `f"🟢 🌙 {format_day_month_short(period_date, today=today)}"` — note: 🌙 is OUTSIDE the format function | `period.full_ru`, `period.full_uz` |
| CANCELLED | `closed_at is not None` | closed_at is None | ❌ | `f"❌ 🌙 {format_day_month_short(closed_at, today=today)}"` | `period.full_ru`, `period.full_uz` |

`sort_date` for TrackLine: WAITING → `expected`, STARTED → `period_date`, CANCELLED → `closed_at`.

### `build_coke_lines(coke: CokeState, today: date) -> list[TrackLine]`

| CokeKind | Guard | Returns [] if | Icon | Date | Counter formula | Overdue suffix | Accordion |
|---|---|---|---|---|---|---|---|
| EMPTY | — | always | — | — | — | — | — |
| ACTIVE | `coke_start is not None` | coke_start is None | `status_circle(end_day, today)` → 🟡/🟠 | `format_day_month_short(end_day, today)` | `{display_day}/{total}` | if `coke_day > total`: `format_relative_suffix(-(coke_day - total))` → `⚠️ N дн. назад` | `coke.full_ru/uz` |
| FINISHED | `closed_at is not None` | closed_at is None | 🟢 | `format_day_month_short(closed_at, today)` | `{min(actual_days, total)}/{total}` | — (terminal state) | `coke.full_ru/uz` |
| STOPPED | `closed_at is not None` | closed_at is None | ❌ | `format_day_month_short(closed_at, today)` | `{coke_total_days}/{total}` if `coke_total_days > 0` else "" | — (terminal state) | `coke.full_ru/uz` |

### Counter calculation differences — THREE different formulas (do NOT unify)

**ACTIVE counter** (from `build_coke_track_line`):
```
total = 21 * (1 + extension_count)
end_day = coke_start + timedelta(days=total - 1)
display_day = min(coke_day, total)        ← uses coke_day from state (live counter)
counter = f"{display_day}/{total}"
```

**FINISHED counter** (from lines 119-124):
```
total = 21 * (1 + extension_count)
actual_days = (closed_at - coke_start).days + 1    ← COMPUTED from date difference
counter = f"{min(actual_days, total)}/{total}"      ← always shown
```
Fallback: if `coke_start is None` → `actual_days = total`.

**STOPPED counter** (from lines 146-149):
```
total = 21 * (1 + extension_count)
counter_str = f" {coke_total_days}/{total}"         ← uses coke_total_days from state (snapshot at stop time)
```
Fallback: if `coke_total_days == 0` → counter_str = "" (counter HIDDEN).
Note: STOPPED counter has a LEADING SPACE in `f" {coke_total_days}/{total}"` — text is `❌ 💊 {date}{counter_str}` with no space before counter_str.

### `build_coke_track_line` disposition

`build_coke_track_line(coke, today) -> TrackLine | None` stays as-is in `track_a_line.py`. It becomes an internal helper called by `build_coke_lines` for the ACTIVE case. `flow_screen.py` stops importing it (switches to `build_coke_lines`). No other file imports it.

### `build_track_a_line` (singular, line 204) — dead code

`build_track_a_line(period, coke) -> str` is NOT imported by any production file (verified by grep). Can be removed or updated to call the wrapper. Low priority — remove during cleanup if it bothers you.

---

## Files affected — complete map

### 1. `potential/features/potential_pipeline/render/track_a_line.py` — **REWRITE** (main change)

**Current state:** `build_track_a_lines(period, coke, today)` — single function with coupled if/return chain (55-201). `build_coke_track_line(coke, today)` — standalone helper for ACTIVE coke only (32-52). `_period_success_line` — helper for STARTED period (21-29).

**What to do:**
Split into two fully independent functions:

```
build_period_lines(period: PeriodState, today: date) -> list[TrackLine]
```
Handles ALL PeriodKind values independently:
- EMPTY → `[]`
- WAITING → `[🟡/🟠 🌙 {date} {relative}]` with accordion from `period.full_ru/uz`
- STARTED → `[🟢 🌙 {period_date}]` with accordion from `period.full_ru/uz`
- CANCELLED → `[❌ 🌙 {closed_at}]` with accordion from `period.full_ru/uz`

```
build_coke_lines(coke: CokeState, today: date) -> list[TrackLine]
```
Handles ALL CokeKind values independently:
- EMPTY → `[]`
- ACTIVE → `[🟡/🟠 💊 {end_day} {counter}]` — reuse existing `build_coke_track_line` logic. Accordion from `coke.full_ru/uz`
- FINISHED → `[🟢 💊 {closed_at} {actual/total}]` with accordion from `coke.full_ru/uz`
- STOPPED → `[❌ 💊 {closed_at} {total_days/total}]` with accordion from `coke.full_ru/uz`

Keep backward-compatible wrapper:
```
build_track_a_lines(period, coke, today) -> list[TrackLine]
    return build_period_lines(period, today) + build_coke_lines(coke, today)
```

`build_track_a_line` (line 204) — update to call new wrapper.

### 2. `potential/features/potential_pipeline/render/track_line.py:43` — **NO CHANGE**

Current: `lines.extend(build_track_a_lines(card.period, card.coke, today))`
After refactoring `build_track_a_lines` into a thin wrapper, this line stays the same. The wrapper calls `build_period_lines + build_coke_lines` internally, preserving the fixed order: 🌙 before 💊.

### 3. `potential/features/potential_pipeline/render/flow_screen.py:66-71` — **FIX**

Current (line 66-71):
```python
if track_context == "period":
    lines = build_track_a_lines(card.period, card.coke, today)  # shows BOTH
elif track_context == "coke":
    coke_line = build_coke_track_line(card.coke, today)          # only ACTIVE!
```

After:
```python
if track_context == "period":
    lines = build_period_lines(card.period, today)    # only 🌙
elif track_context == "coke":
    lines = build_coke_lines(card.coke, today)        # ALL coke states
```

`build_coke_track_line` import removed. `build_track_a_lines` import replaced with `build_period_lines, build_coke_lines`.

**Behavior change (intentional improvement):** currently `track_context == "coke"` calls `build_coke_track_line` which only handles ACTIVE coke. If coke is FINISHED or STOPPED, the flow screen shows NO coke context line (empty). After S35, `build_coke_lines` handles ALL CokeKind values, so flow screens for coke flows will correctly show context for FINISHED/STOPPED coke too. This is an improvement, not a regression.

### 4. Files that do NOT change

| File | Why no change |
|---|---|
| `render/track_line.py` | Calls `build_track_a_lines` wrapper → auto-fixed |
| `render/main_card.py` | `_build_card_body` calls `build_all_track_lines` → auto-fixed. Button colors (`_is_track_a_active`, `count_active_actions`, `_action_btn_style`) already independent since S31 |
| `render/sub_track_a_menu.py` | **ZERO changes.** Full explanation below. |

#### Why `sub_track_a_menu.py` needs ZERO changes

The submenu (🌙💊) has TWO parts: body text and buttons. BOTH auto-fix without touching this file.

**Body text** — `build_sub_track_a_menu_text` (line 40) calls `build_all_track_lines(card, today)` at line 49. This wrapper lives in `track_line.py:43` and calls `build_track_a_lines(card.period, card.coke, today)`. After S35, the wrapper calls `build_period_lines` + `build_coke_lines` instead. The submenu body renders the SAME track lines as the main card — they share the wrapper. So when the wrapper is fixed, the submenu body is fixed automatically.

**Button styles** — `_period_btn_style` (line 63) checks ONLY `card.period.kind == PeriodKind.WAITING` → GREEN if yes, BLUE otherwise. `_coke_btn_style` (line 69) checks ONLY `card.coke.kind == CokeKind.ACTIVE` → GREEN if yes, BLUE otherwise. These are ALREADY independent — they don't cross-reference each other. No S35 change needed.

**Navigation (Назад button)** — unstyled, just a callback. No change.

**Call chain proving auto-fix:**
```
sub_track_a_menu.py:49  build_all_track_lines(card, today)
  → track_line.py:43      build_track_a_lines(card.period, card.coke, today)
    → track_a_line.py        [S35 replaces with build_period_lines + build_coke_lines]
```
The submenu NEVER imports `build_track_a_lines` directly — it only goes through the wrapper. So the submenu inherits the fix for free.
| `render/header.py` | Header rendering unrelated to track lines |
| `services/track_state/period.py` | `compute_period`, `compute_coke` already independent since S26 |
| `services/card_service.py:65-66` | Already calls `compute_period` + `compute_coke` separately |
| `services/list_service.py:230-231` | Same — independent calls |
| `services/filter_counts_service.py:72-73` | Same — independent calls |
| `models/card_data.py` | `PotentialCardData` already stores `period: PeriodState` + `coke: CokeState` separately |
| `models/track_state.py` | `PeriodState`, `CokeState` dataclasses already independent |
| All handlers (except submenu — see §5 below) | No handler changes — they don't call renderers directly |
| No migrations | No DB schema changes |

### 5. `card.py` submenu handlers — **FIX** (missing header on initial calendar screens)

**Bug from previous phase:** submenu handlers for 🌙 Месячные and 💊 Коки call `enter_period_picker` / `enter_coke_picker` WITHOUT `card_fetcher`. This causes the initial calendar screen to show a plain title ("💊 Начала пить коки / В какой день начала?" or "⏳ Ждём месячные / Когда должны прийти?") without the subcard header (name, city, program). All OTHER calendar screens (reschedule, cancel, started) DO show the header because their handlers fetch the card themselves.

**Current code** — `card.py:540`:
```python
await enter_period_picker(callback, state, contact_id)  # no card_fetcher!
```
**Current code** — `card.py:568`:
```python
await enter_coke_picker(callback, state, contact_id)  # no card_fetcher!
```

**Fix** — pass `card_fetcher` to both calls:
```python
await enter_period_picker(callback, state, contact_id, card_fetcher=card_fetcher)
```
```python
await enter_coke_picker(callback, state, contact_id, card_fetcher=card_fetcher)
```

**After fix, calendar screens show:**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

«Выбери дату»

[calendar]
◀ Отмена
```

Instead of the current plain title. The `card_fetcher` is already available in the handler — it's injected as `FromDishka[CardFetcher]` and used earlier in the same function to fetch the card for state checks.

**Note:** with `card_fetcher`, the picker text becomes `header + "«Выбери дату»"` (generic `FlowPrompts.date_picker()`). The picker-specific titles ("💊 Начала пить коки" / "⏳ Ждём месячные") are the `else` fallback and will no longer be shown. This matches all other flow screens in the codebase.

#### Coke flow — complete mockup (coke INDEPENDENT of period)

Coke operates independently of period. These mockups show coke-only — period may be in ANY state (EMPTY, WAITING, STARTED, CANCELLED). The submenu handler (`card.py:543-569`) checks ONLY `card.coke.kind`, never `card.period`.

##### Start coke → extend → subcard (screens 1-8)

**Экран 1 — Главная карточка (coke=EMPTY)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊        │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
No 🌙 or 💊 lines (both EMPTY). 🌙💊 button BLUE. Менеджер нажимает 🌙💊 →

**Экран 2 — Подменю 🌙💊**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│ 🌙 Месячные  │  💊 Коки    │
│        ◀ Назад              │
└────────────────────────────┘
```
Both buttons BLUE. Менеджер нажимает 💊 Коки →

**Экран 3 — Календарь коков (with header — S35 FIX)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

«Выбери дату»

       << Май 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
               1   2   3   4
  5   6   7   8   9  10  11
 12  13  14  15  16  17 [18]
 19  20  21  22  23  24  25
 26  27  28  29  30  31

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Subcard header (`build_subcard_header` — name, city, program; no BMI, blood, phones). **S35 FIX:** currently shows "💊 Начала пить коки / В какой день начала?" without header. Fix: pass `card_fetcher` in `card.py:568`. Менеджер выбирает 12 мая →

**Экран 4 — Главная карточка (coke=ACTIVE, day 7/21)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟡 💊 1 июн. 7/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
💊 line: `🟡 💊 1 июн. 7/21` — end_day = 12 мая + 20 = 1 июня, coke_day=7 of total=21. 🌙💊 button GREEN (coke=ACTIVE).

Менеджер нажимает 🌙💊 → подменю → 💊 Коки →

**Экран 5 — Подкарточка коков (coke=ACTIVE, 7/21, extension_count=0)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 💊 1 июн. 7/21

┌──────────────┬──────────────┐
│  🟢 Готово   │ 📅 Продлить  │
│  ◀ Назад     │ ❌ Перестала │
└──────────────┴──────────────┘
```
📅 Продлить — BLUE (extension_count=0 < 1). Менеджер нажимает 📅 Продлить →

**Экран 6 — Ввод причины продления (text only, NO calendar stage)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 💊 1 июн. 7/21

«Введите текст…»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Менеджер пишет: "Врач назначил второй курс" → LLM → **immediate SAVE** (date = business_today(), no calendar stage) →

**Экран 7 — Главная карточка (coke=ACTIVE, 7/42, extension_count=1)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟡 💊 22 июн. 7/42
<blockquote expandable>Врач назначил второй курс коков</blockquote>
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
Counter: 7/42 (21 × 2). End_day shifted to 22 июня. Accordion with extension reason.

**Экран 8 — Подкарточка коков (coke=ACTIVE, 7/42, extension_count=1)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 💊 22 июн. 7/42
<blockquote expandable>Врач назначил второй курс коков</blockquote>

┌──────────────┬──────────────┐
│  🟢 Готово   │ 📅 Продлить 🔴│
│  ◀ Назад     │ ❌ Перестала │
└──────────────┴──────────────┘
```
📅 Продлить now RED (extension_count=1 ≥ 1). If pressed → popup: "⚠️ Продлить можно только 1 раз". Flow does NOT start. Max ONE extension (21→42).

##### ❌ Перестала AFTER extension (screens 9-12)

Continues from Экран 8. Менеджер нажимает ❌ Перестала →

**Экран 9 — Ввод причины (compound flow, stage 1)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 💊 22 июн. 7/42
<blockquote expandable>Врач назначил второй курс коков</blockquote>

«Введите текст…»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Track context = coke → shows current 💊 line with accordion from extension. Менеджер пишет: "Побочные эффекты, тошнота" → LLM →

**Экран 10 — Календарь «Когда перестала?» (stage 2)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 💊 22 июн. 7/42
<blockquote expandable>Побочные эффекты, тошнота от коков</blockquote>

«Выбери дату»

       << Май 2026 >>
 ...

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Accordion updated with NEW reason (full_ru_override from LLM stage 1). Менеджер выбирает 18 мая →

**Экран 11 — Главная карточка (coke=STOPPED, 7/42)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

❌ 💊 18 мая 7/42
<blockquote expandable>Побочные эффекты, тошнота от коков</blockquote>
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊        │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
coke=STOPPED → `❌ 💊 18 мая 7/42`. Counter: `coke_total_days=7` of `total=42`. 🌙💊 button BLUE (coke not active).

##### ❌ Перестала WITHOUT extension (screens 5b-8b)

Same flow but starting from Экран 5 (extension_count=0). Менеджер нажимает ❌ Перестала →

**Экран 6b — Ввод причины (stage 1)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 💊 1 июн. 7/21

«Введите текст…»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
No accordion (coke not yet extended, full_ru empty). Менеджер пишет: "Не нравится вкус" → LLM →

**Экран 7b — Календарь «Когда перестала?» (stage 2)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 💊 1 июн. 7/21
<blockquote expandable>Не нравится вкус коков, отказалась принимать</blockquote>

«Выбери дату»

       << Май 2026 >>
 ...

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Менеджер выбирает 16 мая →

**Экран 8b — Главная карточка (coke=STOPPED, 5/21)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

❌ 💊 16 мая 5/21
<blockquote expandable>Не нравится вкус коков, отказалась принимать</blockquote>
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊        │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
coke=STOPPED → `❌ 💊 16 мая 5/21`. Counter: `coke_total_days=5` of `total=21`.

##### 🟢 Готово AFTER extension (screens 13-15)

Continues from Экран 8 (coke=ACTIVE, 42/42, extension_count=1). Менеджер нажимает 🟢 Готово →

**Экран 13 — Календарь «Когда закончила?»**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟠 💊 22 июн. 42/42
<blockquote expandable>Врач назначил второй курс коков</blockquote>

«Выбери дату»

       << Июн 2026 >>
 ...

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Track context = coke → header + 💊 line with accordion from extension. Header already works on production (handler calls `build_flow_screen_text` directly). Менеджер выбирает 22 июня →

**Экран 14 — Главная карточка (coke=FINISHED, 42/42)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 💊 22 июн. 42/42
<blockquote expandable>Врач назначил второй курс коков</blockquote>
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊        │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
**CRITICAL:** accordion from extension (`coke.full_ru/uz`) CARRIES FORWARD to FINISHED state. The `finish_coke` service does NOT clear `full_ru/uz` — it preserves the text from the last coke event (extension). The FINISHED line renders `coke.full_ru/uz` from `CokeState`, which retains the extension reason. This is intentional: the manager sees WHY the coke was extended even after it finishes.

Counter: `min(actual_days, 42)/42`. `actual_days = (closed_at - coke_start).days + 1`.

##### 🟢 Готово WITHOUT extension (screens 5c-7c)

Starting from Экран 5 (coke=ACTIVE, 21/21, extension_count=0). Менеджер нажимает 🟢 Готово →

**Экран 6c — Календарь «Когда закончила?»**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟠 💊 1 июн. 21/21

«Выбери дату»

       << Июн 2026 >>
 ...

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
No accordion (no extension, `coke.full_ru` empty). Менеджер выбирает 1 июня →

**Экран 7c — Главная карточка (coke=FINISHED, 21/21)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 💊 1 июн. 21/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊        │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
No accordion (no extension happened). Counter: `min(21, 21)/21 = 21/21`.

##### 🟢 Готово early — finished before day 21 (screens 5d-7d)

Starting from Экран 5 (coke=ACTIVE, 17/21, extension_count=0). Менеджер нажимает 🟢 Готово → календарь → выбирает 28 мая →

**Экран 7d — Главная карточка (coke=FINISHED, 17/21)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 💊 28 мая 17/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊        │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
Counter: `min(17, 21)/21 = 17/21`. Date = `closed_at` (28 мая), NOT `end_day`.

##### CANCEL navigation for all coke flows

◀ Отмена on ANY stage → returns to **coke subcard** (Экран 5 or 8), NOT to main card. Code: `fire_and_forget_sub_coke_render` in every `stage1_cancel` and `stage2_cancel`.

##### Accordion inheritance rule (CRITICAL)

`coke.full_ru/uz` is set by the LAST event that writes text — `COKE_EXTENDED` or `STOPPED_COKE`. The `finish_coke` service does NOT write new text and does NOT clear existing text. Therefore:
- **FINISHED after extension** → accordion shows extension reason (inherited from `COKE_EXTENDED` event)
- **FINISHED without extension** → no accordion (full_ru empty, never set)
- **STOPPED after extension** → accordion shows stop reason (overwritten by `STOPPED_COKE` event)
- **STOPPED without extension** → accordion shows stop reason (set by `STOPPED_COKE` event)

##### Re-entry from FINISHED (screens 15-17)

Manager finished coke (screen 7c). Later wants to start a new course. coke=FINISHED ≠ ACTIVE → submenu → 💊 Коки → `enter_coke_picker` (else-branch).

**Экран 15 — Главная карточка (coke=FINISHED)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 💊 1 июн. 21/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊        │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
🌙💊 BLUE. Менеджер → 🌙💊 → подменю → 💊 Коки →

**Экран 16 — Календарь (same enter_coke_picker as Screen 3)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

«Выбери дату»

       << Июн 2026 >>
 ...

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Менеджер выбирает 5 июня →

**Экран 17 — Главная карточка (coke=ACTIVE, new course, 1/21)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟡 💊 25 июн. 1/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
New ACTIVE: `🟡 💊 25 июн. 1/21` — **no accordion** (new course, extension_count=0, full_ru reset). Previous FINISHED overwritten.

##### Re-entry from STOPPED (screens 18-20)

Manager stopped coke (screen 8b). Later wants to start a new course. coke=STOPPED ≠ ACTIVE → submenu → 💊 Коки → `enter_coke_picker` (else-branch).

**Экран 18 — Главная карточка (coke=STOPPED)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

❌ 💊 16 мая 5/21
<blockquote expandable>Не нравится вкус коков, отказалась принимать</blockquote>
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊        │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
🌙💊 BLUE. `❌ 💊 16 мая 5/21` with accordion from stop. Менеджер → 🌙💊 → подменю → 💊 Коки →

**Экран 19 — Календарь (same enter_coke_picker as Screen 3)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

«Выбери дату»

       << Июн 2026 >>
 ...

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Менеджер выбирает 10 июня →

**Экран 20 — Главная карточка (coke=ACTIVE, new course after stop, 1/21)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟡 💊 30 июн. 1/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
New ACTIVE: `🟡 💊 30 июн. 1/21` — **no accordion** (new course, extension_count=0, full_ru reset). Previous STOPPED overwritten.

##### Existing behavior note

All coke flows (start, extend, stop, finish, re-entry) already work on production EXCEPT the missing header on the initial calendar (Экран 3). S35 fixes ONLY that header bug. All other screens are unchanged.

#### Period flow — complete mockup (period INDEPENDENT of coke)

Period operates independently of coke. These mockups show period-only. Coke may be in ANY state. The submenu handler (`card.py:514-541`) checks ONLY `card.period.kind`, never `card.coke`.

##### Schedule period with coke already FINISHED (screens P1-P5)

Shows that period can start AFTER coke is already done — coke was first, period is independent.

**Экран P1 — Главная карточка (period=EMPTY, coke=FINISHED)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 💊 1 июн. 21/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊        │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
Coke already FINISHED (`🟢 💊 1 июн. 21/21`), period EMPTY — no 🌙 line. 🌙💊 BLUE. Менеджер нажимает 🌙💊 →

**Экран P2 — Подменю 🌙💊**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 💊 1 июн. 21/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│ 🌙 Месячные  │  💊 Коки    │
│        ◀ Назад              │
└────────────────────────────┘
```
Both buttons BLUE (period≠WAITING, coke≠ACTIVE). Менеджер нажимает 🌙 Месячные →

**Экран P3 — Календарь (with header — S35 FIX)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

«Выбери дату»

       << Май 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
               1   2   3   4
  5   6   7   8   9  10  11
 12  13  14  15  16  17 [18]
 19  20  21  22  23  24  25
 26  27  28  29  30  31

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
**S35 FIX:** currently shows "⏳ Ждём месячные / Когда должны прийти?" without header. Fix: pass `card_fetcher` in `card.py:540`. Менеджер выбирает 20 мая →

**Экран P4 — Главная карточка (period=WAITING, coke=FINISHED)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟡 🌙 20 мая через 2 дн.
🟢 💊 1 июн. 21/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
🌙 line appeared: `🟡 🌙 20 мая через 2 дн.`. 💊 line still shows FINISHED. 🌙💊 GREEN (period=WAITING). **This proves independence: period started AFTER coke already finished.**

Менеджер нажимает 🌙💊 → подменю → 🌙 Месячные →

**Экран P5 — Подкарточка period (WAITING)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🌙 20 мая через 2 дн.

┌──────────────┬──────────────┐
│ 🟢 Начались  │ 📅 Перенести │
│ ◀ Назад      │ ❌ Отказ     │
└──────────────┴──────────────┘
```

##### 📅 Перенести + второй перенос (screens P6-P13)

Continues from P5. Менеджер нажимает 📅 Перенести →

**Экран P6 — Ввод причины (compound flow, stage 1)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 🌙 20 мая через 2 дн.

«Введите текст…»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Track context = period → 🌙 line. No accordion (first scheduling, full_ru empty). Менеджер пишет: "Задержка, придут позже" → LLM →

**Экран P7 — Календарь новой даты (stage 2)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 🌙 20 мая через 2 дн.
<blockquote expandable>Задержка, месячные придут позже</blockquote>

«Выбери дату»

       << Май 2026 >>
 ...

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Accordion with reason (full_ru_override from LLM). Менеджер выбирает 25 мая →

**Экран P8 — Главная карточка (period=WAITING, expected=25 мая, extension_count=1)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟡 🌙 25 мая через 7 дн.
<blockquote expandable>Задержка, месячные придут позже</blockquote>
🟢 💊 1 июн. 21/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
Date updated, accordion with reschedule reason.

Менеджер → 🌙💊 → подменю → 🌙 Месячные →

**Экран P9 — Подкарточка period (after reschedule)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🌙 25 мая через 7 дн.
<blockquote expandable>Задержка, месячные придут позже</blockquote>

┌──────────────┬──────────────┐
│ 🟢 Начались  │ 📅 Перенести │
│ ◀ Назад      │ ❌ Отказ     │
└──────────────┴──────────────┘
```
Менеджер нажимает 📅 Перенести (second time) →

**Экран P10 — Ввод причины (stage 1, second reschedule)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 🌙 25 мая через 7 дн.
<blockquote expandable>Задержка, месячные придут позже</blockquote>

«Введите текст…»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Track context shows accordion from first reschedule. Менеджер пишет: "Ещё задержка, врач сказал подождать" → LLM →

**Экран P11 — Календарь (stage 2, second reschedule)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 🌙 25 мая через 7 дн.
<blockquote expandable>Ещё задержка, врач рекомендовал подождать</blockquote>

«Выбери дату»

       << Июн 2026 >>
 ...

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Accordion updated with new reason. Менеджер выбирает 1 июня →

**Экран P12 — Главная карточка (period=WAITING, expected=1 июн, extension_count=2)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟡 🌙 1 июн. через 14 дн.
<blockquote expandable>Ещё задержка, врач рекомендовал подождать</blockquote>
🟢 💊 1 июн. 21/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
Accordion updated. Date updated. extension_count=2 not visible.

**Экран P13 — Подкарточка (for next actions)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🌙 1 июн. через 14 дн.
<blockquote expandable>Ещё задержка, врач рекомендовал подождать</blockquote>

┌──────────────┬──────────────┐
│ 🟢 Начались  │ 📅 Перенести │
│ ◀ Назад      │ ❌ Отказ     │
└──────────────┴──────────────┘
```

**No limit on period reschedules** (unlike coke where extension is max 1 time). Manager can reschedule unlimited times.

CANCEL on both stages → returns to **period subcard**, NOT main card.

##### Перенос → ❌ Отказ (screens P14-P16)

Continues from P9 (after reschedule, expected=25 мая). Менеджер нажимает ❌ Отказ →

**Экран P14 — Ввод причины отказа (compound flow, stage 1)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 🌙 25 мая через 7 дн.
<blockquote expandable>Задержка, месячные придут позже</blockquote>

«Введите текст…»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Track context shows accordion from reschedule. Менеджер пишет: "Передумала" → LLM →

**Экран P15 — Календарь даты отказа (stage 2)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 🌙 25 мая через 7 дн.
<blockquote expandable>Передумала, не хочет участвовать в программе</blockquote>

«Выбери дату»

       << Май 2026 >>
 ...

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Accordion updated with cancel reason (full_ru_override from LLM). Менеджер выбирает 18 мая →

**Экран P16 — Главная карточка (period=CANCELLED)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

❌ 🌙 18 мая
<blockquote expandable>Передумала, не хочет участвовать в программе</blockquote>
🟢 💊 1 июн. 21/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊        │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
period=CANCELLED → `❌ 🌙 18 мая`. Accordion = cancel reason (overwrites reschedule accordion). 🌙💊 BLUE.

##### ❌ Отказ WITHOUT reschedule (screens P14b-P16b)

Starting from P5 (first scheduling, expected=20 мая, no reschedule). Менеджер нажимает ❌ Отказ →

**Экран P14b — Ввод причины (stage 1)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 🌙 20 мая через 2 дн.

«Введите текст…»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
No accordion (no reschedule happened). Менеджер пишет: "Не хочет ждать" → LLM →

**Экран P15b — Календарь даты отказа (stage 2)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 🌙 20 мая через 2 дн.
<blockquote expandable>Не хочет ждать месячные</blockquote>

«Выбери дату»

       << Май 2026 >>
 ...

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Менеджер выбирает 18 мая →

**Экран P16b — Главная карточка (period=CANCELLED)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

❌ 🌙 18 мая
<blockquote expandable>Не хочет ждать месячные</blockquote>
🟢 💊 1 июн. 21/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊        │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
Accordion = cancel reason (not from reschedule).

##### Перенос → 🟢 Начались (screens P18-P19)

From P9 (after reschedule, expected=25 мая). Менеджер нажимает 🟢 Начались →

**Экран P18 — Календарь «Когда начались?»**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 🌙 25 мая через 7 дн.
<blockquote expandable>Задержка, месячные придут позже</blockquote>

«Выбери дату»

       << Май 2026 >>
 ...

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Header + track context already works on production (handler calls `build_flow_screen_text` directly). Менеджер выбирает 10 мая →

**Экран P19 — Главная карточка (period=STARTED, after reschedule)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
<blockquote expandable>Задержка, месячные придут позже</blockquote>
🟢 💊 1 июн. 21/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊        │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
**Accordion from reschedule CARRIES FORWARD to STARTED.** `period_started` does NOT write or clear `full_ru` — inherits from last reschedule.

##### 🟢 Начались WITHOUT reschedule (screens P20-P21)

From P5 (first scheduling, expected=20 мая, no reschedule). Менеджер нажимает 🟢 Начались →

**Экран P20 — Календарь «Когда начались?»**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 🌙 20 мая через 2 дн.

«Выбери дату»

       << Май 2026 >>
 ...

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
No accordion (no reschedule, full_ru empty). Менеджер выбирает 10 мая →

**Экран P21 — Главная карточка (period=STARTED, no reschedule)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟢 💊 1 июн. 21/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊        │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
`🟢 🌙 10 мая` — **NO accordion** (full_ru empty, no reschedule happened). Compare with P19 where accordion is present.

##### Re-entry from STARTED (screens P22-P24)

Manager already marked 🟢 Начались (P21). Later wants to re-plan. period=STARTED ≠ WAITING → submenu → 🌙 Месячные → `enter_period_picker` (else-branch).

**Экран P22 — Главная карточка (period=STARTED)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟢 💊 1 июн. 21/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊        │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
🌙💊 BLUE (period=STARTED ≠ WAITING). Менеджер → 🌙💊 → подменю → 🌙 Месячные →

**Экран P23 — Календарь (same enter_period_picker as P3)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

«Выбери дату»

       << Июн 2026 >>
 ...

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Same `enter_period_picker` as P3. Менеджер выбирает 15 июня →

**Экран P24 — Главная карточка (period=WAITING, new cycle)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟡 🌙 15 июн. через 28 дн.
🟢 💊 1 июн. 21/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
New WAITING: `🟡 🌙 15 июн. через 28 дн.` — **no accordion** (new scheduling, full_ru reset). Previous STARTED overwritten by new event.

##### Re-entry from CANCELLED (screens P25-P27)

Manager cancelled period (P16). Later wants to re-plan. period=CANCELLED ≠ WAITING → submenu → 🌙 Месячные → `enter_period_picker` (else-branch).

**Экран P25 — Главная карточка (period=CANCELLED)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

❌ 🌙 18 мая
<blockquote expandable>Передумала, не хочет участвовать в программе</blockquote>
🟢 💊 1 июн. 21/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊        │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
🌙💊 BLUE. `❌ 🌙 18 мая` with accordion from cancel. Менеджер → 🌙💊 → подменю → 🌙 Месячные →

**Экран P26 — Календарь (same enter_period_picker as P3)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

«Выбери дату»

       << Июн 2026 >>
 ...

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Менеджер выбирает 20 июня →

**Экран P27 — Главная карточка (period=WAITING, new cycle after cancel)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟡 🌙 20 июн. через 33 дн.
🟢 💊 1 июн. 21/21
🟢 🧪 15 мая
🟡 🤒 1 июн. через 14 дн.

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
│ 🔖 Другое   │  💉 ДИФ     │
│ ✈️ Вылет    │ ✏️ Изменить │
│ ↩️ В обзвон │  🗑 В архив  │
│       ◀ К списку           │
└────────────────────────────┘
```
New WAITING — **no accordion** (new scheduling, CANCELLED overwritten). Previous cancel accordion gone.

##### CANCEL navigation for all period flows

◀ Отмена on ANY stage → returns to **period subcard** (P5/P9/P13), NOT main card.

##### Accordion inheritance rule for period

`period.full_ru/uz` is set by the LAST event that writes text — `ACTION_EXTENDED` (reschedule) or `PERIOD_CANCELLED`. `PERIOD_STARTED` does NOT write new text and does NOT clear existing text. Therefore:
- **STARTED after reschedule** → accordion shows reschedule reason (inherited)
- **STARTED without reschedule** → no accordion (full_ru empty)
- **CANCELLED after reschedule** → accordion shows cancel reason (overwritten by cancel event)
- **CANCELLED without reschedule** → accordion shows cancel reason

##### Existing behavior note

All period flows (schedule, reschedule, cancel, started) already work on production EXCEPT the missing header on the initial calendar (P3). S35 fixes ONLY that header bug. All other screens are unchanged.

### 6. Tests — **REWRITE**

`tests/potential/features/potential_pipeline/render/test_track_a_card_line.py`:
- All existing tests call `build_track_a_lines` — rewrite to test `build_period_lines` and `build_coke_lines` independently
- Add tests for all 6 previously-broken combinations (Screens 6-8: WAITING+coke, Screens 14-16: CANCELLED+coke)
- Add tests for NEW S35 combinations (Screens 12-16a: EMPTY+coke, WAITING+ACTIVE, CANCELLED+ACTIVE)
- Keep wrapper test: `build_track_a_lines` returns `period_lines + coke_lines`

`tests/potential/services/track_state/test_period.py` — **DO NOT TOUCH** (tests old `compute_track_a` fold — backward compat, not part of S35)

### 7. `compute_track_a` cleanup — OUT OF SCOPE

`compute_track_a` (`period.py:74-293`) is the old coupled fold. Still exported via `__init__.py`, still tested in `test_period.py` and `test_track_a_full_cycle.py`. NOT used in any production service (all switched to `compute_period`+`compute_coke` in S26). Removing it is a separate cleanup phase — S35 only fixes the renderer.
