# Главная карточка кандидатки — Phase S20b applied

Главная карточка — корневой UI для работы с кандидаткой в потенциальных. Показывает контактные данные + состояние треков + действия.

Связанные документы:
- `docs/potential/llm-normalization.md` — что и как сжимает LLM
- `docs/potential/potential-list-ui.md` — список (Phase S11)

---

## 1. Структура главной карточки

```
<b>Имя Фамилия</b>
NN лет  📍 Город
📏 170/60 (ИМТ 21)
🩸 II(+)  ✂️ 2  👶 1

📞 +998... ⭐️📱
  └ @username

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
- **Line 5+:** Phones with markers (⭐ primary, 📱 telegram). Username indented below primary.
- **(blank line)**
- **Line N:** `🎯 <b>Программа</b>` — program type only, no coke counter.

Empty fields are hidden — e.g. no age/city → no line 2. Blank lines only appear between sections when both sections are present.

### 1.2 Тело — хронологический порядок

Track lines sorted by date (oldest first). Each track substage renders as one line:

```
{status?} {icon} {date} {suffix?}
<blockquote expandable>{full_text}</blockquote>
```

**Active tracks:** icon + date + relative days
| State | Format |
|---|---|
| Period future | `🌙 12 мая через 5 дн.` |
| Period today | `🌙 сегодня` |
| Period overdue | `🌙 5 мая ⚠️ 2 дн. назад` |
| Coke active | `💊 3 мая 5/21` |
| Coke overdue | `💊 3 мая 21/21 ⚠️ 4 дн. назад` |
| Analyses future | `🧪 20 мая через 13 дн.` |
| Doctor waiting | `🥼 15 мая 3 дн. назад` (no ⚠️) |
| Doctor 2 waiting | `🥼🥼 15 мая 3 дн. назад` (no ⚠️) |
| Treatment future | `🤒 12 мая через 5 дн.` |
| Other future | `🔖 30 мая через 23 дн.` |
| DIF future | `💉 14 мая через 7 дн.` |
| Flight future | `✈️ 25 мая через 18 дн.` |

**Closed tracks:** status icon + track icon + date only (no relative days)
| State | Format |
|---|---|
| Period success | `✅ 🌙 12 апр.` |
| Period cancelled | `❌ 🌙 12 апр.` |
| Coke success | `✅ 💊 15 апр. 21/21` |
| Coke stopped | `❌ 💊 15 апр.` |
| Analyses done | `✅ 🧪 20 апр.` |
| Analyses no-show | `❌ 🧪 20 апр.` |
| Treatment done | `✅ 🤒 10 мая` |
| Treatment failed | `❌ 🤒 10 мая` |
| Doctor ok | `✅ 🥼 25 апр.` |
| Doctor rejected | `🔴 🥼 25 апр.` |
| Doctor 2 ok | `✅ 🥼🥼 28 апр.` |
| Doctor 2 rejected | `🔴 🥼🥼 28 апр.` |
| Other done | `✅ 🔖 20 апр.` |
| Other cancelled | `❌ 🔖 20 апр.` |
| DIF done | `✅ 💉 1 мая` |
| DIF cancelled | `❌ 💉 1 мая` |
| Flight cancelled | `❌ ✈️ 25 мая` |

**No text labels** — icon communicates the track type.
**No «short»** — only `<blockquote expandable>` for full text.
**Multi-line tracks:** Track A shows ✅ 🌙 + 💊 when coke active. Track B shows ✅ 🧪 + 🤒/🥼 when multi-step.

### 1.3 Icon system

| Icon | Meaning |
|---|---|
| (no prefix) | Active / waiting |
| `⚠️` | Overdue (active track, needs action) |
| `✅` | Closed success |
| `❌` | Closed negative (cancelled / failed) |
| `🔴` | Doctor rejection ONLY |

### 1.4 Track B — Donor verdict (S15c1)

Active for `Contact.program_type = 'surrogate_donor'`. The first verdict
(`analysis_result.verdict='ok'`) routes the contact into a *waiting* state
for the donor doctor (2nd verdict) instead of CLOSED_SUCCESS.

**Effective program (header line):** `🎯 <b>Сурмама + донор</b>` while donor verdict is open;
donor rejection downgrades it to `🎯 <b>Сурмама</b>` without mutating `Contact.program_type`.

---

## 2. Кнопки

### 2.1 Standard keyboard (all modes)

```
[🌙 Месячные]  [🧪 Анализы*]
[🔖 Другое]    [💉 ДИФ / ✈️ Вылет]
[↩️ В обзвон]  [🗑 В архив]
[✏️ Изменить]  [◀ К списку]
```

*Track A button label dynamic: `🌙 Месячные` (default) / `💊 Коки` (when coke active).
*Track B button label dynamic per substage: `🧪 Анализы` / `🥼 1-й врач` / `🤒 Лечение` / `🥼🥼 2-й врач`.
*Track D button toggles: `💉 ДИФ` → `✈️ Вылет` after DIF injection.

### 2.1.0 Three-color button system (S20b)

| Style | Color | When |
|---|---|---|
| `primary` (blue) | Default | Track available, no blocking |
| `success` (green) | Active | Track is in an active/in-progress state |
| `danger` (red) | Blocked | Track action is blocked by rules below |

**Green buttons:** Track A (WAITING_PERIOD, COKE_ACTIVE), Track B (ANALYSIS_ACTIVE, TREATMENT_ACTIVE, WAITING_DONOR_VERDICT), Track C (OTHER_ACTIVE), Track D (DIF/flight rescheduled).
**Red buttons:** Doctor-rejected (all 4 track buttons), Track C active blocks A/B/D, Track A/B/D active blocks C, analyses coke gate (no coke or <6 days), DIF preconditions not met.

### 2.1.0a Button blocking rules (popup on click)

| Condition | Blocked buttons | Popup |
|---|---|---|
| Doctor rejected | All 4 tracks | `popup_track_blocked_rejected` |
| Track C (OTHER_ACTIVE) | A, B, D | `popup_track_blocked_by_other` |
| Track A/B active | C | `popup_other_blocked_by_active_tracks` |
| Track D active | C | `popup_other_blocked_by_active_tracks` |
| No coke started | B (Analyses) | `popup_analyses_no_coke` |
| Coke < 6 days | B (Analyses) | `popup_analyses_coke_too_early` |
| Treatment completed | Bypasses coke gate | — |
| DIF preconditions not met | D | `popup_coke_day_not_reached` |

**No drill mode** — all 4 track buttons always visible (removed in S20b).

### 2.1.1 S15b — Pre-analyses gate (validation + program choice)

When the trainee taps `[🧪 Анализы]` from the main card AND `track_b.kind ∈ {EMPTY, CLOSED_SUCCESS, CLOSED_NEGATIVE}`:
1. **Anketa validation.** All 5 fields MUST be non-NULL: `age`, `height`, `weight`, `children_count`, `cesarean_count`. If any is NULL → popup `⚠️ Заполни анкету полностью`.
2. **Age branching** (only when validation passes):
   - `age ≤ 31` AND `program_type IS NULL` → 2-button program-choice screen.
   - `age > 31` → set `program_type='surrogate'` once, proceed to picker.
   - `program_type` already set → straight to picker.

### 2.1.2 S17a — Archive/callback button color

`[↩️ В обзвон]` and `[🗑 В архив]` styled `danger` (red) when any track is active.

---

## 3. Саб-карты

### 3.1 Universal 3-line header (Rule 14)
```
<b>👩 Имя</b>
NN лет  📍 Город
🎯 Программа
```

Sub-cards show a slim header (no BMI, no phones, no blood). Program label NOT bold.

### 3.2 LLM failure surface
On LLM failure: source surface re-rendered with one of three category-scoped banners:
- 🔴 Transient error (retry after 1 min)
- 🚫 System error (try later)
- ⚠️ Content error (rephrase input)

---

## 4. Date format rules

- **Abbreviated months** (`апр.`, `мая`, `июн.`) — same as list view.
- **Relative suffix on active tracks:** `через N дн.` / `N дн. назад` / `сегодня`.
- **Doctor waiting:** relative suffix WITHOUT ⚠️ (informational, not overdue).
- **Closed tracks:** date only, no relative suffix.

---

## 5. Compound flows (S14 + S13)

All `[📅 Перенести]` / `[📅 Продлить]` buttons use compound LLM+DatePicker flow:
1. Stage 1: text input → LLM normalization → store in FSM (no DB write).
2. Stage 2: DatePicker for new date → transactional service write → main card render.
- CANCEL on either stage → source sub-card (no event written).
- Every CANCEL handler has `StateFilter` (drift-lock enforces).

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
| ✅ | Closed positive (any track) |
| ❌ | Closed negative (any track) |
| 🔴 | Doctor rejection ONLY |
| ⚠️ | Overdue (active track) |

---

## 7. Business rules

- **Билингвальность** — все строки через `_t(ru, uz)`.
- **parse_mode="HTML"** on every render that emits `<b>` or `<blockquote>`.
- **callback_data ≤ 64 bytes** — all CallbackData classes respect Telegram limit.
