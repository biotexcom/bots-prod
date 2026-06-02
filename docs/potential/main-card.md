---
name: potential-main-card
description: Use for questions about the candidate card itself — the header (name, age, city, BMI, blood, caesarean, children, phones, program), the track lines with their colored circles, what each icon and date means, and the closed-track formats.
---

# The candidate card — main card

Главная карточка — корневой UI для работы с кандидаткой в потенциальных. Показывает контактные данные + состояние треков + действия.

Связанные документы:
- `docs/potential/llm-normalization.md` — text normalization flow (writing notes)
- `docs/potential/potential-list-ui.md` — список 

---

## 1. Структура главной карточки

```
<b>Имя Фамилия</b>
NN лет  📍 Город
📏 170/60 (ИМТ 21)
🩸 II(+)  ✂️ 2  👶 1

📞+998901234567⭐💬📱
   @username
   +998900000002💬

🎯 <b>Сурмама</b>

✅ 🌙 12 апр.
💊 3 мая 5/21
🧪 20 мая через 13 дн.
```

### 1.1 Шапка (auto-hiding, with visual separators)
- **Line 1:** `<b>👩 Имя</b>` (bold, HTML)
- **Line 2:** `NN лет  📍 Город` (2-space separator)
- **Line 3:** BMI with delta and zone icon
- **Line 4:** Blood type + cesarean + children
- **(blank line)**
- **Line 5+:** Phones with **clickable** markers via the shared block in `libs/templates/phone_block.py` (identical on the Обзвон card). The number row is `📞{number}{markers}` for the first phone (3-space-indented, no 📞, for the rest). Markers are concatenated with NO spaces, in this order: `⭐` (primary), `💬` (tap → WhatsApp chat `wa.me/<digits>`), `📱` (tap → Telegram chat: `t.me/<username>` when the phone has a username, else `t.me/+<digits>`). Markers are independent and combine (e.g. primary + Telegram + WhatsApp → `📞{number}⭐💬📱`). When the phone has a Telegram username, the clickable `@username` is shown on its OWN indented line directly below that number (the 📱 icon stays on the number row; both link to the same Telegram). The number itself is plain copyable text. Plain emoji are used inside the links (custom `<tg-emoji>` cannot nest in a link); the list-row badges still use custom emoji. Primary phone is sorted first; the `@username` line is rendered per-phone.
- **(blank line)**
- **Line N:** `🎯 <b>Программа</b>` — program type only, no coke counter.

Empty fields are hidden — e.g. no age/city → no line 2. Blank lines only appear between sections when both sections are present.

### 1.2 Тело — фиксированный порядок 

Track lines: 🔖 Другое FIRST, then A → B → D (not sorted by date). Each track substage renders as one line:

```
{status?} {icon} {date} {suffix?}
▶ expandable block: {full_text}
```

**Status circles on tracks (S25 Feature 9 + S51):** every track line starts with a colored circle. Four colors:
| Circle | Meaning | When |
|---|---|---|
| 🟡 | On time | First cycle, deadline not passed yet |
| 🟠 | Overdue, needs attention | First cycle, deadline already passed |
| 🟢 | Repeat cycle after success | Contact already completed this step before — previous cycle ended well (period started, coke finished, analyses retaken, treatment completed, DIF injected, flight departed) |
| ❌ | Repeat cycle after failure | Contact already completed this step before — previous cycle ended badly (period cancelled, coke stopped, not treated, DIF skipped, not flown, doctor rejected) |

**Where 🟢/❌ appear:** sub-cards only (when trainee opens a specific track). Main card and list view show 🟡/🟠 only.
**Logic:** when a contact enters a track for the second+ time, the circle shows the outcome of the PREVIOUS cycle. First-time tracks show deadline status (on time vs overdue).
| State | Format |
|---|---|
| Period future | `🟡 🌙 12 мая через 5 дн.` |
| Period today | `🟡 🌙 сегодня` |
| Period overdue | `🟠 🌙 5 мая ⚠️ 2 дн. назад` |
| Coke active | `🟡 💊 3 мая 5/21` |
| Coke overdue | `🟠 💊 3 мая 21/21 ⚠️ 4 дн. назад` |
| Analyses future | `🟡 🧪 20 мая через 13 дн.` |
| Doctor waiting | `🟠 🥼 15 мая 3 дн. назад` (no ⚠️) |
| Doctor 2 waiting | `🟠 🥼🥼 15 мая 3 дн. назад` (no ⚠️) |
| Treatment future | `🟡 🤒 12 мая через 5 дн.` |
| Other future | `🟡 🔖 30 мая через 23 дн.` |
| DIF future | `🟡 💉 14 мая через 7 дн.` |
| Flight future | `🟡 ✈️ 25 мая через 18 дн.` |

**Closed tracks :** 🟢 replaces ✅, date only (no relative days)
| State | Format |
|---|---|
| Period success | `🟢 🌙 12 апр.` |
| Period cancelled | `❌ 🌙 12 апр.` |
| Coke success | `🟢 💊 15 апр. 14/21` |
| Coke stopped | `❌ 💊 15 апр. 16/21` |
| Analyses done | `🟢 🧪 20 апр.` |
| Analyses no-show | `❌ 🧪 20 апр.` |
| Treatment done | `🟢 🤒 10 мая` |
| Treatment failed | `❌ 🤒 10 мая` |
| Doctor ok | `🟢 🥼 25 апр.` |
| Doctor rejected | `🔴 🥼 25 апр.` |
| Doctor 2 ok | `🟢 🥼🥼 28 апр.` |
| Doctor 2 rejected | `🔴 🥼🥼 28 апр.` |
| Other done | `🟢 🔖 20 апр.` |
| Other cancelled | `❌ 🔖 20 апр.` |
| DIF done | `🟢 💉 1 мая` |
| DIF cancelled | `❌ 💉 1 мая` |
| Flight cancelled | `❌ ✈️ 25 мая` |

**Coke counter — always shown for closed coke:**
- `🟢 💊 15 апр. 21/21` — finished standard course (21 days)
- `🟢 💊 15 апр. 42/42` — finished after extension (42 days)
- `❌ 💊 5 мая 16/21` — stopped on day 16 of 21
- `❌ 💊 5 мая 0/21` — stopped before course started (0 days taken)
- `❌ 💊 5 мая 0/42` — stopped before start, had extension
Counter format: `{days taken}/{total course}`. Total course = 21 × number of courses (1 course = 21, with extension = 42).
**No text labels** — icon communicates the track type.
**Expandable text (▶):** if trainee entered text for this action (reason, note, extension note), it appears as an expandable block below the line.
**Formatting inside the ▶ block:** bold, *italic*, `button-name`/code styling, and `#`-headings (shown as bold, `#` marks removed) now render as real styled text inside the expandable block — managers no longer see raw `*`, `` ` ``, or `#` characters.
**Track A — 🌙 and 💊 shown independently:** period and coke are separate lines on the card. All combinations possible (both active, one active one closed, both closed, etc.).
**Track B — multi-step:** shows 🧪 + 🤒/🥼 when multiple stages active.
**Flow screen track context :** `track_context="period"` shows only 🌙 lines; `track_context="coke"` shows only 💊 lines (all CokeKind states, not just ACTIVE).
**Calendar header :** Initial period/coke picker screens receive `card_fetcher` and show the subcard header (name, city, program) instead of the fallback plain title.

### 1.3 Icon system 

| Icon | Meaning |
|---|---|
| `🟡` | Active / waiting, on time (deadline not passed). Main card + sub-cards |
| `🟠` | Active / waiting, overdue (deadline passed). Main card + sub-cards |
| `🟢` | On main card: closed success. On sub-card : repeat cycle after previous success |
| `❌` | On main card: closed negative. On sub-card : repeat cycle after previous failure |
| `🔴` | Doctor rejection ONLY (1st or 2nd doctor) |
| `⚠️` | Overdue suffix on active tracks (e.g. `⚠️ 3 дн. назад`) |

### 1.4 Track B — Donor verdict (S15c1)

Active for `Contact.program_type = 'surrogate_donor'`. The first verdict
(`analysis_result.verdict='ok'`) routes the contact into a *waiting* state
for the donor doctor (2nd verdict) instead of closed successfully.

**Effective program (header line):** `🎯 <b>Сурмама + донор</b>` while donor verdict is open;
donor rejection downgrades it to `🎯 <b>Сурмама</b>` without mutating `Contact.program_type`.

---

## 2. Кнопки

### 2.1 Standard keyboard — normal card with all 10 buttons 

```
[🌙💊]         [🧪🥼🤒]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]   [🔄 Передать]
```

**** Track A button is fixed `🌙💊` → opens Track A submenu (🌙 Месячные / 💊 Коки).
**** Track B button is fixed `🧪🥼🤒` → opens Track B submenu (🧪/🥼/🤒/🥼🥼 independent stages).
DIF and Flight are always separate buttons.
`[🔄 Передать]` / `[🔄 Topshirish]` — transfer contact to another manager. Always blue. See `transfer.md`.

### 2.1.0a Mode-based visibility 

| Mode | Visible buttons |
|---|---|
| NORMAL | All 10 buttons (5 track + edit + return + archive + back + transfer) |
| in the program (all tracks removed) | `[✏️ Изменить]` `[◀ К списку]` `[🔄 Передать]` |

**** `NOT_JOINED` mode removed. After "Не попала в программу" the card stays NORMAL with all 10 buttons — trainee can start a new cycle.

### 2.1.0b Three-color button system 

| Style | Color | When |
|---|---|---|
| `primary` (blue) | Default | Track available, no blocking |
| `success` (green) | Active | Track is in an active/in-progress state |
| `danger` (red) | Blocked | Track action is blocked by rules below |

**Green buttons:** Track A (period waiting, coke active), Track B (analyses active, treatment active, waiting for 2nd doctor), Track C (Другое active), DIF (rescheduled), Flight (rescheduled).

### 2.1.0c Color rules (S32 — replaces max-2 rule)

No limit on parallel actions. Priority checks (top-down, first match):

| # | Condition | 🌙💊 | 🧪🥼🤒 | 🔖 Другое | 💉 ДИФ | ✈️ Вылет |
|---|---|---|---|---|---|---|
| 1 | doctor_rejected (🥼 1st reject) | danger | danger | danger | danger | danger |
| 2 | 🔖 Другое active | danger | danger | success | danger | danger |
| 3 | Anketa incomplete (8 fields) | primary | danger | primary | primary | primary |
| 4 | Own action active | success | success | — | success | success |
| 5 | Any action active (not Другое) | primary | primary | danger | primary | primary |
| 6 | Otherwise | primary | primary | primary | primary | primary |

`🧪🥼🤒` "own active" = any of the 4 stages (analyses/doctor_1st/treatment/doctor_2nd) is ACTIVE.
Anketa: 8 required fields (name, age, city, phone, height, weight, cesarean, children). Blood type NOT required.
Archive button: СИНЯЯ when doctor_rejected (archive expected), else danger if any active.

**S30 rules:**
- **Коки + Другое active:** `💊 Коки` button is `danger` (red), not `primary`. Without Другое: `primary` (blue).
- **Coke extend limit:** `📅 Продлить` button styled `danger` after 1 extension. Popup: `⚠️ Продлить можно только 1 раз`. Max 1 extension.
- **Track A accordion carry-forward:** `full_ru`/`full_uz` survives PERIOD_STARTED → WAITING_COKE and COKE_COURSE_FINISHED → closed successfully transitions.
- **Period cancel button renamed:** `❌ Не начались` → `❌ Отказ` / `❌ Rad etish`.

### 2.1.0d Button blocking popups 

| Condition | Popup |
|---|---|
| Doctor rejected | `popup_doctor_rejected` |
| Track C active, action clicked | `popup_close_other_first` |
| Any action active, Другое clicked | `popup_close_actions_for_other` |
| 🧪🥼🤒 clicked + anketa incomplete | `⚠️ Заполните: <missing fields>` |

**No max-2 rule** — trainee has full freedom (S32 design §Бизнес-контекст).

### 2.1.0e Track B submenu 🧪🥼🤒 

Clicking `🧪🥼🤒` on main card → validates anketa (8 fields) → shows submenu:

```
[🧪 Анализы]   [🥼 1-й врач]
[🤒 Лечение]   [🥼🥼 2-й врач]
[◀ Назад]
```

**** кнопки `✏️ Изменить`, `↩️ В обзвон`, `🗑 В архив` УБРАНЫ из подменю. Только кнопки действий + `◀ Назад`.

**Submenu button colors:** own active state + exceptions.
- ACTIVE → green (success)
- NOT ACTIVE → blue (primary)
- 🤒 Treatment NOT ACTIVE → red (danger) — can only be started by doctor
- 🥼🥼 Doctor 2nd NOT ACTIVE + age > 31 → red (danger) — donor blocked by age

All 4 stages are independent. Trainee can activate any stage in any order. No limits on parallel actions.

Each stage button dispatches by its own state:
| Stage | EMPTY → | ACTIVE → | CLOSED → |
|---|---|---|---|
| 🧪 Анализы | calendar (appointment date) | sub-card: Пришла/Перенести/Не пришла | calendar (re-entry) |
| 🥼 1-й врач | calendar (appointment date) | sub-card: Готова/Лечение/Не подходит/Перенести | calendar (re-entry) |
| 🤒 Лечение | LLM+calendar (treatment text + end date) | sub-card: Готова/Продлить/Не лечится | LLM+calendar (re-entry) |
| 🥼🥼 2-й врач | calendar (appointment date) | sub-card: Готова/Не подходит/Перенести | calendar (re-entry) |

Submenu shows full header + ALL track lines from ALL tracks (same as main card).

### 2.1.0f BMI formatting 

Thresholds: 18 / 33. Normal range shows integer: `📏 165/58 (ИМТ 21)`.
Below 18: `📏 165/47 (ИМТ 17.3 ❗⬆️2кг)`. Above 33: `📏 165/100 (ИМТ 36.7 ❗⬇️10кг)`.

### 2.1.1 S15b — Pre-analyses gate (validation + program choice)

When the trainee taps `[🧪 Анализы]` from the main card AND `track_b.kind ∈ {EMPTY, closed successfully, closed with negative outcome}`:
1. **Anketa validation.** All 5 fields MUST be non-NULL: `age`, `height`, `weight`, `children_count`, `cesarean_count`. If any is NULL → popup `⚠️ Заполни анкету полностью`. **** Button `🧪 Анализы` also styled `danger` (red) when anketa incomplete — visual warning before popup.
2. **Age branching** (only when validation passes):
   - `age IS NOT NULL` → program-choice screen (regardless of age or program_type).
   - `age > 31` → donor button `[🥚 Сурмама + донор]` styled red; pressing it → popup block.
   - `age IS NULL` → should not reach here (caught by anketa gate).

### 2.1.2 S17a — Archive/callback button color

`[↩️ В обзвон]` and `[🗑 В архив]` styled `danger` (red) when any track is active.

**S42 doctor-rejection override:** when the 1st doctor rejected the candidate:
- `[↩️ В обзвон]` = `danger` (blocked, shows `popup_doctor_rejected`)
- `[🗑 В архив]` = `primary` (blue, actionable — manager expected to archive)
- Check order: `_is_doctor_rejected` → `is_any_track_active` → default.
- `return_to_queue` handler: doctor-rejected guard BEFORE `is_any_track_active`.

---

## 3. Саб-карты

### 3.1 Universal sub-card header 
```
<b>👩 Имя</b>
NN лет  📍 Город

🎯 <b>Программа</b>
```

Sub-cards show a slim header (no BMI, no phones, no blood). Program label is **bold** and separated by a blank line from demographics .

### 3.2 LLM failure surface
On LLM failure: source surface re-rendered with one of three category-scoped banners:
- 🔴 Transient error (retry after 1 min)
- 🚫 System error (try later)
- ⚠️ Content error (rephrase input)

### 3.2a LLM clarification cancel
On ❓ clarification question from the AI: pressing `[◀ Отмена]` deletes the clarification message and the trainee's text message, then re-renders the source surface (preconfirm screen for archive/return, sub-card for all other flows).

### 3.3 Sub-card status circles 

Every sub-card with a date shows a status circle before the track line. The circle tells the trainee at a glance whether this is a first attempt or a retry, and if retry — whether the previous attempt succeeded or failed.

**Sub-cards WITH circles (8 total):**
| Sub-card | Icon | What the circle is based on |
|---|---|---|
| 🌙 Месячные (period waiting) | 🌙 | Previous period: started → 🟢, cancelled → ❌ |
| 💊 Коки (coke active) | 💊 | Previous coke: finished → 🟢, stopped → ❌ |
| 🧪 Анализы (analyses waiting) | 🧪 | Retake flag: is_retake=true → 🟢 |
| 🥼 1-й врач (doctor 1st) | 🥼 | Previous doctor visit (if rescheduled after close) |
| 🤒 Лечение (treatment active) | 🤒 | Previous treatment: completed → 🟢, not treated → ❌ |
| 🔖 Другое (other active) | 🔖 | Previous other: done → 🟢, cancelled → ❌ |
| 💉 ДИФ (dif rescheduled) | 💉 | Previous DIF: injected → 🟢, skipped → ❌ |
| ✈️ Вылет (flight rescheduled) | ✈️ | Previous flight: flown → 🟢, not flown → ❌ |

**Sub-cards WITHOUT circles:** analyses result (🧪 after submit), donor verdict (🥼🥼), finale (🏁) — these have no date to display.

**Examples of what the trainee sees on a sub-card:**
```
🟡 🌙 28 мая через 5 дн.          ← first period, on time
🟠 💊 8 мая 21/21 ⚠️ 4 дн. назад  ← first coke cycle, overdue
🟢 🌙 10 июн. через 18 дн.        ← second period after first one started successfully
🟢 💉 14 июн. через 22 дн.        ← second DIF after first was injected
❌ 🔖 30 мая через 7 дн.           ← second Другое after first was cancelled
❌ 🤒 15 июн. через 23 дн.        ← second treatment after first was not treated
```

---

## 4. Date format rules

- **Abbreviated months** (`апр.`, `мая`, `июн.`) — same as list view.
- **Relative suffix on active tracks:** `через N дн.` / `N дн. назад` / `сегодня`.
- **Doctor waiting:** relative suffix WITHOUT ⚠️ (informational, not overdue).
- **Closed tracks:** date only, no relative suffix.

---

## 5. Compound flows (S14 + S13)

All `[📅 Перенести]` / `[📅 Продлить]` buttons use compound LLM+DatePicker flow:
1. Stage 1: text input → LLM normalization → stored temporarily (not saved yet).
2. Stage 2: DatePicker for new date → transactional service write → main card render.
- CANCEL on either stage → source sub-card (no event written).
- Every CANCEL handler has `StateFilter` (**S30 additions:**
- `[❌ Отказ]` (period cancel) → compound 2-stage (LLM → calendar for cancel_date).
- `[❌ Не улетела]` (not_flown) → compound 2-stage (LLM → calendar for not_flown_date).
- `[💉 ДИФ]` entry (no DIF assigned) → direct calendar → `DIF_RESCHEDULED` (not `DIF_INJECTED`).
- `[✈️ Вылет]` entry (no flight assigned) → direct calendar → `FLIGHT_RESCHEDULED` (not `FLOWN`).

---

## 6. Эмодзи-палитра

| Emoji | Track/Surface |
|---|---|
| 🌙 | Track A (waiting period) |
| 💊 | Track A (coke cycle) |
| 🧪 | Track B (appointment substage) |
| 🥼 | Track B (doctor waiting) |
| 🥼🥼 | Track B (2nd doctor, donor path) |
| 🤒 | Track B (treatment) |
| 🔖 | Track C (Другое) |
| 💉 | Track D (DIF injection) |
| ✈️ | Track D (flight / final) |
| 🟡 | Active, on time (main card only) |
| 🟠 | Active, overdue (main card only) |
| 🟢 | Closed positive (main card + sub-card buttons) |
| ❌ | Closed negative (any track) |
| 🔴 | Doctor rejection ONLY |
| ⚠️ | Overdue suffix (active track) |

---

## 7. Business rules

- **Билингвальность** — все строки через `_t(ru, uz)`.
- **parse_mode="HTML"** on every render that emits `<b>` or `<blockquote>`.
- **callback_data ≤ 64 bytes** — all CallbackData classes respect Telegram limit.

---

## 8. Calendar navigation 

- `start_calendar()` accepts `extra_rows` — consumer appends a cancel row; navigation preserves it.
- `_update_calendar()` detects trailing non-calendar rows from the current keyboard and re-appends them.
- Navigation edit is **fire-and-forget** — handler returns immediately, edit completes asynchronously via strong-ref task set + `add_done_callback`. Trainee sees: click → spinner gone (CallbackAnswerMiddleware) → keyboard updated (~200ms later).
- `drain_pending_calendar_edits()` added to `_drain_all_renders()` for test cleanup.

---

## 9. Cancel labels 

All flows use `◀ Отмена` / `◀ Bekor qilish`. Two methods for drift-lock separation:
- **Text-input flows:** `FlowPrompts.flow_cancel_label()` → `◀ Отмена`.
- **Calendar pickers:** `FlowPrompts.calendar_cancel_label()` → `◀ Отмена`.
py`: scans all handler files for `btn_cancel_label=` and `cancel_label=`.

---

## 10. Compound flow entry_thread_id (S23b §14, updated S23c §13)

DIF and Flight reschedule flows now use `create_text_input_llm_router` which sets `entry_thread_id` in its library-level `_on_entry` handler. No manual `entry_thread_id` in flow files.
py` (verifies flows use the library router).

---

## 11. Coke Готово → calendar picker 

When trainee presses `[🟢 Готово]` on coke — a calendar opens to pick the actual end date.

---

## 12. Back/cancel button position 

Back/cancel button is always the **leftmost** button in its keyboard row. Archive preconfirm: `[◀ Назад] [👶 Без детей]` (cancel left, action right).

---

## 13. Sub-card blockquotes 

All sub-cards with LLM-derived events show `full_ru`/`full_uz` in `▶ expandable block: ` via `format_full_text_block()`. Now applies to: sub_period, sub_coke, sub_analyses_waiting, sub_donor_verdict (in addition to the already-covered sub_treatment, sub_other, sub_dif, sub_final_new).

---

## 14. Archive/return blockquotes 

Archive confirmation card (`ArchiveFlowTemplates.confirm_card`) and return confirmation card (`CallbackFlowTemplates.confirm_card_text`) show the reason in `▶ expandable block: ` with HTML-escaping. No `Причина:` or `Перезвонят после:` text labels — dates shown directly with 📅 prefix.

---

## 15. DIF/Flight reschedule — compound 2-stage 

DIF and Flight reschedule flows converted from 3-stage (choice → LLM/date → date) to compound 2-stage (LLM text input → calendar). The "📅 Только дата / 📝 Уточнить" choice screen is removed. `DifRescheduleSG.waiting_choice` and `FlightRescheduleSG.waiting_choice` states deleted. Flows now use `create_text_input_llm_router` + consumer handlers matching the `treatment_reschedule_flow` pattern.

---

## 16. DIF/Flight no-date → calendar dispatch 

DIF and Flight buttons on the main card dispatch to calendar picker (`enter_dif_ok_picker` / `enter_fly_ok_picker`) when no date is assigned (`dif_phase != "rescheduled"` / `flight_phase != "rescheduled"`). Sub-card is shown only when a date exists.

---

## 17. Fire-and-forget dispatcher renders 

Track A/B/C dispatchers use `fire_and_forget_sub_*_render()` instead of `await render_sub_*()`. Handler returns immediately; render completes asynchronously via strong-ref task set. Improves UI responsiveness for sub-card navigation.

---


---

## 19. All buttons primary-styled 

Every clickable button uses `styled_button(..., style=...)`. No unstyled `InlineKeyboardButton` for action buttons — `_btn()` and `_styled_track_btn()` always pass `style="primary"` minimum.

---

## 20. WebApp button always visible 

`webapp_url=settings.call.webapp_url` passed to every `fire_and_forget_card_render` call. py`.

---

## 21. Flow screen layout 

Flow screens (text input + calendar) show header + prompt only. No `▶ expandable block: ` context between header and prompt. `context_ru`/`context_uz` params removed from `build_flow_screen_text` and `make_flow_screen_builder`. py`.

---

## 22. LLM processing toast 

When trainee sends text to an LLM flow, a toast message `⏳ Подождите, обрабатываю...` / `⏳ Kuting, qayta ishlanmoqda...` is sent and auto-deleted after LLM completes.

---

## 23. Sub-card completion buttons 

Completion action buttons use 🟢 instead of ✅: `🟢 Готово`, `🟢 Начались`, `🟢 Пришла`, `🟢 Уколола`, `🟢 Улетела`, `🟢 Подходит`, `🟢 Всё ок`, `🟢 Попала в программу`.

---

## 24. Date picker on positive actions 

`verdict_ok` and `other_complete` open a calendar picker instead of saving immediately. Trainee picks the date, then the event is saved with that date.

---

## 25. Tab buttons + pinned anchor

Tab buttons show icon only (no text): `📞` `💎` `❓`. Full names are in the anchor message body above the buttons:
```
☰
📞 Обзвон
💎 Потенциальные анкеты
❓ Помощник

[📞] [💎] [❓]
```
Anchor message body is bilingual (`_t(ru, uz)`).

The anchor message is pinned (`pin_chat_message(disable_notification=True)`) so tab buttons remain visible when the trainee scrolls up. Pin failure is suppressed silently (bot may lack pin permission in some chats).

---

## 26. One-action-per-click 

`coke_start_picker` only completes period waiting (trainee starts coke separately). `analyses_submit` saves arrival directly without opening a result-date picker.

---

## 26. : Track A split + submenu

### 26.1 Accordion isolation (Bug 1)
`PeriodTrackState` stores accordion text in separate fields per subtrack:
- `period_full_ru` / `period_full_uz` — text for the 🌙 period line
- `coke_full_ru` / `coke_full_uz` — text for the 💊 coke line
Text from one subtrack never appears on the other's line.

### 26.2 🌙💊 submenu (Bug 2, S26 applied)
Main card has a single `🌙💊` button (replaces the switching `🌙 Месячные` / `💊 Коки` button). Pressing it opens a submenu with two independent buttons:
- `🌙 Месячные` — green when period_kind == WAITING, blue otherwise
- `💊 Коки` — green when coke_kind == ACTIVE, blue otherwise
- `◀ Назад` — возврат на main card
**** кнопки `✏️ Изменить`, `↩️ В обзвон`, `🗑 В архив` убраны из подменю. Только кнопки действий + `◀ Назад`.

### 26.3 Independent kinds
`PeriodTrackState.period_kind: PeriodKind` (EMPTY / WAITING / STARTED / CANCELLED) and `.coke_kind: CokeKind` (EMPTY / ACTIVE / FINISHED / STOPPED) are independent. Any combination is valid.

### 26.4 active_count
`count_active_actions` counts period (WAITING) and coke (ACTIVE) separately. Both active → active_count=2 → all non-Track-A buttons red.

### 26.5 Unique indexes dropped (Bug 3)
`idx_unique_dif_injected` and `idx_unique_flown` removed. Repeated DIF_INJECTED and FLOWN events per contact are allowed.

---

## 27. : Popups + UX improvements

### 27.1 Success popup-toasts
После успешного действия — popup-toast ~3 секунды:
| Действие | Popup |
|---|---|
| Архивация (`🗑 В архив → ✅ Да`) | `🗑 Перемещена в архив` / `🗑 Arxivga ko'chirildi` |
| Возврат в обзвон (`↩️ В обзвон → ✅ Да`) | `↩️ Возвращена в обзвон` / `↩️ Qo'ng'iroqqa qaytarildi` |

### 27.2 Submenu cleanup
Подменю `🌙💊` и `🧪🥼🤒` содержат ТОЛЬКО кнопки действий + `◀ Назад`. Кнопки `✏️ Изменить`, `↩️ В обзвон`, `🗑 В архив` доступны только на главной карточке.

### 27.3 Preconfirm UX
- Текст `Выбери причину:` / `Sababni tanlang:` УБРАН из обоих flow (возврат и архив)
- Перед prompt показывается последний негативный event как одна track line (если есть)
- Полный список негативных event types — см. `callback-flow.md` и `archive-flow.md`

### 27.4 Confirmation UX
- Причина в `▶ expandable block: ` (accordion, значок ▶) вместо кавычек `"причина"`
- Track line neg event показывается на confirmation только для `📋 Готовая`

### 27.5 Sub-filter `🥼🥼` DONOR
Новый подфильтр `🥼🥼` (2-й врач) в категории TRACK_B. Итого 4 подфильтра: `🥼` doctor, `🤒` treatment, `🧪` analyses, `🥼🥼` donor.

### 27.7 PeriodTrackState → PeriodState + CokeState (архитектурный split)

**Проблема (до S26):** `PeriodTrackState` — один state machine с двумя перемешанными подсистемами (`period_kind` и `coke_kind`). В the bot calculates существовали cross-зависимости: начало коков принудительно ставило `period_kind=STARTED`, новый период обнулял `coke_event_id`. Это противоречит реальной бизнес-логике — месячные и коки это два **независимых** процесса.

**Решение :** два полностью независимых frozen dataclass:

```
PeriodState (период/месячные):
  kind: PeriodKind (EMPTY → WAITING → STARTED | CANCELLED)
  expected, overdue_days, extension_count, waiting_event_id
  period_date, closed_at, closed_reason_*, full_*

CokeState (коки/препараты):
  kind: CokeKind (EMPTY → ACTIVE → FINISHED | STOPPED)
  coke_start, coke_day, coke_event_id, extension_count
  closed_at, coke_total_days, closed_reason_*, full_*
```

Функции the bot calculates и the bot calculates обрабатывают ТОЛЬКО свои event types. Никаких cross-зависимостей.

**Что использует эти state:**
- `PotentialCardData` — `period: PeriodState` + `coke: CokeState` (заменили `track_a: PeriodTrackState`)
- `CandidateRow` — то же поле для списка
- Renderers (`track_a_line.py`) — рисуют строки месячных и коков
- Handlers (`handlers/track_a/`) — period pickers, coke pickers
- Filter predicates — `SubFilterKind.PERIOD` проверяет `row.period.kind`, `SubFilterKind.COKE` проверяет `row.coke.kind`
- Priority/Sort — определяют позицию в списке

### 27.8 Негативные events — полный список

Track line на preconfirm/confirmation показывает ПОСЛЕДНИЙ негативный event. Формат: `{status} {icon} {date} {detail}\n▶ expandable block: {full_text}`.

| Event | Icon | Status | Detail |
|---|---|---|---|
| `ACTION_CANCELLED(stopped_coke)` | 💊 | ❌ | `{coke_day}/{coke_total_days}` |
| `ACTION_CANCELLED(period_cancelled)` | 🌙 | ❌ | — |
| `ACTION_CANCELLED(no_show)` | 🧪 | ❌ | — |
| `ACTION_CANCELLED(not_treated)` | 🤒 | ❌ | — |
| `ACTION_CANCELLED(other_cancelled)` | 🔖 | ❌ | — |
| `DIF_SKIPPED` | 💉 | ❌ | — |
| `NOT_FLOWN` | ✈️ | ❌ | — |
| `ANALYSIS_RESULT(rejected)` | 🧪 | 🔴 | — |
| `ANALYSIS_DONOR_RESULT(rejected)` | 🧪 | 🔴 | — |
| `CONTACT_REJECTED` | 🥼 | 🔴 | — |

Renderer: `potential/features/potential_pipeline/render/neg_event_line.py::render_neg_event_line(ev, lang=)`.

---

## 28. WebApp form save → automatic card re-render (S61)

Trainee sees `🧪🥼🤒` button in **red** — anketa is incomplete (missing height, weight, cesarean, etc., per §2.1.0c row 3). She taps `✏️ Изменить` → WebApp form opens (Mini App inside Telegram). She fills in the missing fields and taps Save. Previously the potential card did NOT update — the button stayed red until manual re-open. Now the card re-renders automatically.

### Before save (anketa incomplete)
```
<b>👩 Мария</b>
28 лет  📍 Ташкент

📞 +998901234567 ⭐️

🎯 <b>Сурмама</b>

[🌙💊]          [🧪🥼🤒]  ← RED (anketa incomplete)
[🔖 Другое]     [💉 ДИФ]
[✈️ Вылет]      [✏️ Изменить]
[↩️ В обзвон]   [🗑 В архив]
[◀ К списку]    [🔄 Передать]
```

Height, weight, cesarean, children are missing → no BMI line, no 🩸/✂️/👶 line in the header. `🧪🥼🤒` is red per §2.1.0c row 3.

### After save (automatic, no action from trainee)
```
<b>👩 Мария</b>
28 лет  📍 Ташкент
📏 168/55 (ИМТ 19)
🩸 II(+)  ✂️ 1  👶 2

📞 +998901234567 ⭐️

🎯 <b>Сурмама</b>

[🌙💊]          [🧪🥼🤒]  ← BLUE (anketa complete)
[🔖 Другое]     [💉 ДИФ]
[✈️ Вылет]      [✏️ Изменить]
[↩️ В обзвон]   [🗑 В архив]
[◀ К списку]    [🔄 Передать]
```

Header updated — BMI line and 🩸/✂️/👶 line appeared. `🧪🥼🤒` turned blue (anketa complete, §2.1.0c row 3 no longer applies).

### Flow

```
1. Trainee is on a potential card, sees 🧪🥼🤒 in red
2. Taps [✏️ Изменить]
3. WebApp form opens (Mini App inside Telegram)
4. Fills in height, weight, children, cesarean (and/or other fields)
5. Taps "Save" in the WebApp
6. Card in the chat updates automatically — no re-open needed
```

### Re-render conditions

| Condition | Result |
|---|---|
| Form saved + this contact's card is currently open | Card re-renders with updated data |
| Form saved + card is NOT open (trainee is on list or elsewhere) | No re-render (skipped) |
| Form saved + a DIFFERENT contact's card is open | No re-render (skipped) |
| Re-render fails (network, timeout) | Silently skipped, form save still succeeds |

Re-render is best-effort: if it fails, the trainee still sees the updated data on next card open.

### What changes on the card

| Element | Before save | After save |
|---|---|---|
| BMI line (`📏 170/55 (ИМТ 19)`) | Hidden (no height/weight) | Shown |
| Blood/cesarean/children line (`🩸/✂️/👶`) | Hidden | Shown |
| `🧪🥼🤒` button color | Red (anketa incomplete) | Blue (anketa complete) |
| Tapping `🧪🥼🤒` | Popup `⚠️ Заполните: рост, вес, ...` | Opens Track B submenu (§2.1.0e) |

---

## 29. Card always at the bottom of the chat

After the trainee finishes any action that involves **typing a reason or picking a date**
(for example: продлить/перенести/отменить коки, лечение, анализы, вердикт, ДИФ, вылет),
the card **reappears as a NEW message at the very bottom of the chat** — the old card and the
service messages that piled up during the action (the "подбираю слова" waiting animation,
the calendar, the "X закрепил(а) …" lines) disappear. The trainee never has to scroll up to
find the card again.

The card keeps everything it had — the same texts, the same buttons, the same colors. Only
its **position** changes: it moves to the bottom. The tab bar at the top (`📞 Обзвон`,
`💎 Потенциальные`, `❓ Помощник`) stays reachable and is NOT re-pinned (no growing stream of
"закрепил(а)" service messages).

Plain taps that only **open a sub-menu or switch a sub-card** (and do not produce any waiting
animation or calendar) keep the card in place — no flicker.

When a flow ends on the **list** instead of the card (`🗑 В архив`, `↩️ В обзвон`), the list
is likewise brought to the bottom as a fresh message so it never ends up buried under leftover
messages.
