# Главная карточка кандидатки — Phase S14 applied

Главная карточка — корневой UI для работы с кандидаткой в потенциальных. Показывает контактные данные + состояние треков + действия.

Связанные документы:
- `docs/potential/llm-normalization.md` — что и как сжимает LLM
- `docs/potential/potential-list-ui.md` — список (Phase S11)

---

## 1. Структура главной карточки

```
<b>Имя Фамилия</b>
NN лет  📍 Город
BMI x.x {zone_icon} (±delta)
🩸 Группа · КС N · Дети M
📞 +998... ⭐💬
  └ @username
📞 +998...
[Программа: Суррогатная — коки 2/3]

{Track A line}
{Track A «short»}
<blockquote expandable>{Track A full}</blockquote>
{Track B line}
{Track B «short»}
<blockquote expandable>{Track B full}</blockquote>
{Track C line}
{Track C «short»}
<blockquote expandable>{Track C full}</blockquote>
```

### 1.1 Шапка (auto-hiding, 6 potential lines)
- **Line 1:** `<b>Имя Фамилия</b>` (bold, HTML)
- **Line 2:** `NN лет  📍 Город` (2-space separator)
- **Line 3:** BMI with delta and zone icon (`✅` normal / `⚠️` underweight-overweight / `🔴` obese)
- **Line 4:** Blood type + cesarean + children
- **Line 5+:** Phones with markers (⭐ primary, 💬 telegram). Username indented below primary.
- **Line N:** Program line with live coke counter (Phase S15 wires program type)

Empty fields are hidden — e.g. no age/city → no line 2.

### 1.2 Тело — A→B→C→D фиксированный порядок

Each track renders as a Y-format block:
```
{icon} <b>{action}</b> {date}
«{short}»
<blockquote expandable>{full_text}</blockquote>
```

- **Line 1:** icon encodes status (`🌙`/`💊` active, `✅`/`❌` closed for Track A; `🧪`/`🥼`/`🤒` for Track B; `🔖`/`✅`/`❌` for Track C). Action = track name, not verb. Date = bare `DD месяц` format (no relative phrasing on main card).
- **Line 2 (optional):** `«{short}»` — only when the closed/active event has LLM `short_*` (≤25 chars).
- **Line 3 (optional):** `<blockquote expandable>{full_*}</blockquote>` — Telegram native accordion for `full_*`.

Empty tracks render nothing (no placeholder lines). Order is always A→B→C→D regardless of which are active.

### 1.3 Иконки Track B (substage-dependent)

| Substage | Icon | Label |
|---|---|---|
| appointment | 🧪 | Анализы |
| doctor_1st_waiting | 🥼 | 1-й врач |
| doctor_1st (closed) | ✅/❌ | 1-й врач |
| treatment | 🤒 | Лечение |
| donor_2nd_waiting | 🥼🥼 | 2-й врач |
| doctor_2nd (closed, ok) | ✅ | 2-й врач |
| doctor_2nd (closed, rejected) | ❌ | 2-й врач |
| (none / TREATMENT_ACTIVE) | — | (по состоянию) |

### 1.4 Track B — Donor verdict (S15c1)

Active for `Contact.program_type = 'surrogate_donor'`. The first verdict
(`analysis_result.verdict='ok'`) routes the contact into a *waiting* state
for the donor doctor (2nd verdict) instead of CLOSED_SUCCESS. The second
verdict (`analysis_donor_result`) closes the cycle either as full success
or as an effective downgrade to surrogate-only.

| State (kind, substage, verdict) | Track-line | Source date | Blockquote |
|---|---|---|---|
| WAITING_DONOR_VERDICT, donor_2nd_waiting | `🥼🥼 <b>2-й врач</b> {DD месяц}` | `donor_verdict_at` | — |
| CLOSED_SUCCESS, doctor_2nd, ok | `✅ <b>2-й врач</b> {DD месяц}` | `closed_at` | — |
| CLOSED_SUCCESS, doctor_2nd, rejected | `❌ <b>2-й врач</b> {DD месяц}` + «`donor_short`» | `closed_at` | `donor_full_*` |

The donor-rejection case is the **13th** entry in the with-blockquote
catalogue (was 12 in S14). Single track-line per state.

**Effective program (header line):** the `🎯 ...` line under the header
shows `🎯 <b>Сурмама + донор</b>` while the donor verdict is open or
approved; donor rejection downgrades it to `🎯 <b>Сурмама</b>` without
mutating `Contact.program_type` (set once, never updated).
The downgrade fold lives in `render/program_line.py::compute_effective_program`.

**Sub-card `sub_donor_verdict` (S15c1 emits, S15c2 wires):**

```
<b>👩 {имя}</b>
{age} лет  📍 {city}
🎯 Сурмама + донор

🥼🥼 <b>2-й врач</b> {DD месяц}

[✅ Подходит]    [❌ Не подходит]
[◀ Назад]
```

**S15c2 — Donor verdict button handlers:**
- `[✅ Подходит]` → DatePicker (`DonorVerdictOkSG.waiting_date`). Trainee picks date the 2nd doctor should respond by. SAVE: `record_donor_verdict(verdict='ok', donor_expected_at)`. Card re-renders as main card (Track B → CLOSED_SUCCESS).
- `[❌ Не подходит]` → LLM text-input (`DonorVerdictRejectedSG.waiting_input`). Trainee types rejection reason, LLM normalizes. SAVE: `record_donor_verdict(verdict='rejected', short/full_*)`. Card re-renders as main card (effective downgrade, program line → `🎯 Сурмама`).
- `[◀ Назад]` → re-renders main card (same `_re_render_main` pattern as other Track B back buttons).
- CANCEL from either flow re-renders `sub_donor_verdict`.
- LLM failure re-renders `sub_donor_verdict` with category-scoped error banner.
- Dispatcher: `[🧪 Анализы]` routes to `render_sub_donor_verdict` when `track_b.kind == WAITING_DONOR_VERDICT`.

---

## 2. Кнопки

### 2.1 Standard keyboard (all modes)

```
[🌙 Месячные]  [🧪 Анализы*]
[🔖 Другое]    [🎉 Финал]
[↩️ В обзвон]  [🗑 В архив]
[✏️ Изменить]  [◀ К списку]
```

*Track B button label dynamic per substage: `🧪 Анализы` / `🥼 1-й врач` / `🤒 Лечение`.

**Doctor-rejected cards:** same layout but track buttons (first 2 rows) styled `danger` (red). Clicking them shows popup.

### 2.1.1 S15b — Pre-analyses gate (validation + program choice)

When the trainee taps `[🧪 Анализы]` from the main card AND `track_b.kind ∈ {EMPTY, CLOSED_SUCCESS, CLOSED_NEGATIVE}`:

1. **Anketa validation.** All 5 fields MUST be non-NULL: `age`, `height`, `weight`, `children_count`, `cesarean_count`. If any is NULL the dispatcher answers the callback with the static popup `⚠️ Заполни анкету полностью` (UZ: `⚠️ Anketani to'liq to'ldir`) and returns. No state change. Trainee opens the WebApp form to complete the anketa.
2. **Age branching** (only when validation passes):
   - `age ≤ 31` (inclusive) AND `program_type IS NULL` → render the 2-button program-choice screen: `[👶 Сурмама] [🥚 Сурмама + донор] [◀ Назад]`. The pick writes `contacts.program_type` once via the `call_bot.set_program_type` SQL function; `[◀ Назад]` clears FSM and re-renders the main card.
   - `age > 31` (any age 32+) → set `program_type='surrogate'` once, then proceed straight to the analyses date picker.
   - `program_type` already set → skip choice screen, straight to picker.

`program_type` is set ONCE — DL-S15-2 enforces this at the SQL level via the `WHERE program_type IS NULL` clause inside the function. Subsequent retakes preserve the original choice; donor rejection (S15c) downgrades the *effective* program but never overwrites the stored value.

Validation does NOT re-run on retake — anketa is checked only on the FIRST tap of `[🧪 Анализы]`. Sub-treatment retake (`[🧪 Пересдача]`) goes straight into the picker.

### 2.1.2 S17a — Archive/callback button color

`[↩️ В обзвон]` and `[🗑 В архив]` buttons styled `danger` (red) when **any** track (A/B/C/D) is in an active state:
- Track A/B/C: `kind` ≠ `EMPTY` and `kind` ∉ `{CLOSED_SUCCESS, CLOSED_NEGATIVE}`
- Track D: `dif_phase == "rescheduled"` or `flight_phase == "rescheduled"`

Clicking a red button shows popup `⚠️ Завершите активные действия` (no navigation).

When all tracks are empty/closed → buttons are default (blue), clicking enters the archive/callback preconfirm flow.

### 2.2 Drill-down mode

Tapping `[⚡ Действия]` swaps keyboard only (text unchanged):
```
[🌙 Месячные]  [🧪 Анализы*]
[🔖 Другое]    [🎉 Финал]
[◀ Назад]
```

Doctor-rejected cards do not open drill (popup instead).

### 2.3 Removed buttons
- `[📜 История]` — per-card history feature deleted (S14). Contacts finalize and disappear from pipeline.
- Mode-specific keyboards (Mode 2/3/4/5) — retired. All cards use the same 8-button layout.
- `[⚡ Действия]` replaced by inline track buttons on the standard keyboard.

---

## 3. Саб-карты

### 3.1 Universal 3-line header (Rule 14)
```
Имя Фамилия
NN лет  📍 Город
[Программа: Суррогатная — коки 2/3]
```

Sub-cards show a slim header (no BMI, no phones, no blood). Name NOT bold (non-primary surface).

### 3.2 Sub-card structure
```
{header}

{track-specific body with «short» + blockquote}
{error_banner if LLM failed}

[action buttons...]
[◀ Назад]
```

### 3.3 LLM failure surface
On LLM failure: source surface (sub-card or main card) re-rendered with one of three category-scoped banners:
- 🔴 Transient error (retry after 1 min)
- 🚫 System error (try later)
- ⚠️ Content error (rephrase input)

No event written on failure. Trainee re-enters the same flow.

---

## 4. Date format rules (main card)

- **Bare `DD месяц`** — absolute dates only (`28 апреля`, `15 мая`).
- **No relative dates** on main card (`через`, `назад`, `просрочено`, `задержка` — all FORBIDDEN). Relative dates are list-view only (S11/S18).
- Full month names (never abbreviated).

---

## 5. Compound flows (S14 + S13)

All `[📅 Перенести]` / `[📅 Продлить]` buttons use compound LLM+DatePicker flow:
1. Stage 1: text input → LLM normalization → store in FSM (no DB write).
2. Stage 2: DatePicker for new date → transactional service write → main card render.
- CANCEL on either stage → source sub-card (no event written).
- Every CANCEL handler has `StateFilter` (DL-S14-6 drift-lock enforces).

---

## 6. Mode detection

`compute_card_mode` returns `CardMode.NORMAL` for all cards. Doctor-rejected is detected from track-state (`track_b.kind == CLOSED_NEGATIVE` + `substage == "doctor_1st"`), not from mode enum.

---

## 7. What's NOT on main card anymore

- Mode banners (Mode 2 "Track C active" / Mode 3 "Rejected" / Mode 4 "In program" / Mode 5 "Not joined")
- Per-card `[📜 История]` button + history sub-card
- Hint lines / hint tables on sub-cards
- Empty-state italic placeholders (`🌙 Цикл/Коки — не назначено`)
- Relative-date phrasing
- `[📅 Продлить]` 2-button chooser (all compound now)
- Track C exclusivity (A/B/C can all be active simultaneously)

---

## 8. Эмодзи-палитра

| Emoji | Track/Surface |
|---|---|
| 🌙 | Track A active (waiting period) |
| 💊 | Track A active (coke cycle) |
| ✅ | Closed positive (any track) |
| ❌ | Closed negative (any track) |
| 🧪 | Track B (appointment substage) |
| 🥼 | Track B (doctor_1st_waiting substage) |
| 🤒 | Track B (treatment substage) |
| 🔖 | Track C (Другое) |

---

## 9. Business rules (unchanged)

- **Финал доступен** при `compute_finale_preconditions` (коки допиты + анализы ок).
- **Билингвальность** — все строки через `_t(ru, uz)`.
- **parse_mode="HTML"** on every render that emits `<b>` or `<blockquote>`.
- **callback_data ≤ 64 bytes** — all CallbackData classes respect Telegram limit.
