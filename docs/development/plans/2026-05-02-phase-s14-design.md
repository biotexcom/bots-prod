# Phase S14 — Design Spec: Card text + icon overhaul + remove per-card История

**Status:** Design (not yet implementation plan)
**Authoritative source:** this document; `.claude/rules/development-plan.md` references it.
**Author:** post-S13 review with the user (2026-05-02).
**Implementation plan:** `docs/plans/2026-05-02-phase-s14.md` (to be written after `/clear`).

## 0. Why this phase exists

After Phase S13 shipped main-card full-text rendering with `<blockquote expandable>`, two UX issues remained:

1. **Visual noise on closed states.** Every closed track-state line carried domain-specific icons (`🌙❌` / `💊❌` / `🧪❌` / `🤒❌` / `🔖❌`) plus the `⏳` modifier in Track A. The trainee asked: "do we really need the moon emoji on a CLOSED period that says «Ждали месячные» right next to it?". Answer: no. The verb-phrase already names the track; the emoji is redundant.

2. **Per-card История is unused noise.** The `[📜 История]` button on the main card opens a chronological dump of events, separator lines, truncated-at-3500-chars view. Trainee feedback: "очень неудобно смотреть, не использую". Removing it cleans up the keyboard and drops a whole sub-router.

A third issue surfaced during the review: **dates are inconsistent.** Track A closed states use `format_day_month()` (Russian genitive: "29 апреля"); Track B / C / Mode banners / sub-cards use `_fmt_date()` (numeric `DD.MM.YYYY`). Phase S14 unifies all 12 blockquote-bearing surfaces to a single date format.

## 1. Sub-scope A — Card text + icon overhaul

### 1.1 Icon mapping

| State category | Icon | Note |
|---|---|---|
| Closed positive (cycle / event finished successfully) | `✅` | unified across all tracks |
| Closed negative (cycle / event aborted) | `❌` | unified across all tracks |
| Active period waiting / coke active | `🌙` / `💊` | domain icons preserved — parallel cycles need distinguishing |
| Active analyses (appointed / waiting result) | `🧪` | |
| Active treatment (in time / overdue) | `🤒` | |
| Active "Other" track | `💭` | (Mode 2 banner) — same icon as the menu button |
| Doctor rejected (Track B closed_negative) | `❌` | **No mode banner** — rendered as Track B closed-negative line per §2 case B5. Mode 3 REJECTED banner DELETED in S14 (see §2.6). |
| Mode 4 IN_PROGRAM banner | `💉` | not in 12-cases scope (no blockquote, no `«short»`) |
| Mode 5 NOT_JOINED banner | `🏁` | whole-card state |

The `⏳` modifier in Track A closed templates (`⏳❌` / `⏳✅`) is dropped — it duplicated the word «ждали» / «ждали месячные» in the body.

### 1.2 Layout

**3-line layout** for every blockquote case (12 total — see §2):

```
{icon} {verb-phrase}                  ← line 1: WHAT (state-as-verb)
«{short}»                             ← line 2: short LLM summary, ≤25 chars
{date}                                ← line 3: relative + absolute (Variant C)
<blockquote expandable>{full}</blockquote>   ← line 4+: LLM full text accordion
```

**2-line layout** for active states without `«short»` (`waiting_period`, `coke_active`, `analyses_appointed_in_time/overdue`, `analyses_submitted_*`, retake variants, `closed_analyses_ok`, `closed_coke_finished`):

```
{icon} {verb-phrase}                  ← line 1
{date}                                ← line 2
```

**1-line layout** for Mode 4 IN_PROGRAM (kept as current `💉 В программе с {DD месяц}` — outside the 12 because no blockquote).

### 1.3 Date format (Variant C — relative + absolute in parentheses)

Single helper `format_relative_date(d, today) -> str` produces:

| Offset (days) | Russian | Uzbek |
|---|---|---|
| `0` | `сегодня (DD месяц)` | `bugun (DD oy)` |
| `+1..+N` | `через N дней (DD месяц)` | `N kundan keyin (DD oy)` |
| `-1..-N` | `N дней назад (DD месяц)` | `N kun avval (DD oy)` |
| Overdue (`-N` for active states with `expected_end`) | `просрочено N дней (срок DD месяц)` | `N kun kechikkan (muddat DD oy)` |

Rules:
- **No `«0»`** anywhere. Today → `сегодня`.
- **Year suffix** appended only when `d.year != business_today().year`: `29 апреля 2025` (prior year), `14 июня 2027` (future year). Same-year events stay short: `29 апреля`.
- **Russian plurals** via existing `_plural_ru(n, "день", "дня", "дней")`.
- **Uzbek month names** via existing `format_day_month()` UZ branch (S13).

### 1.4 Hint lines removed entirely

S11–S13 sub-cards used 5 emotional hint levels under the header:

```
💡 Осталось 38 дней              (≥3 days)
⏰ Осталось 2 дня                 (1-2 days)
⏰ Сегодня последний день         (today)
⚠️ Прошло 3 дня — уточни          (overdue, mild)
🔴 Прошло 8 дней — определись    (overdue, severe)
```

These duplicate the Variant C relative date in line 3. **Remove all hint lines, all 5 levels.** The hint-tables (`WAITING_HINTS_RU/UZ`, `COKE_HINTS_RU/UZ`, `ANALYSES_*_HINTS_RU/UZ`, `TREATMENT_HINTS_RU/UZ`) and `compute_hint()` become dead code. Drop them.

**Trade-off acknowledged:** the emotional escalation of `⚠️` / `🔴` was a strong "look here" signal. The user explicitly accepted this loss — they prioritise visual cleanliness and consistency over the emotional gradient.

### 1.5 `«short»` cap: 20 → 25 characters

Now that `«short»` lives on its own line on the card (no longer competing with date / status on the same line), there's horizontal budget for ~25 characters even on iPhone SE 1 (320pt width, ~32-36 Cyrillic chars per line, minus 2 for `«»`).

LLM system prompt updated:
- `short_ru` / `short_uz` cap: ≤25 chars (was ≤20)
- Worked examples adjusted — at least 4 of the 14 demonstrate the new cap with realistic medical phrasings:
  - `«Антибиотики 14 дней»` (21 chars)
  - `«Поликистоз и ИМТ 36»` (21 chars)
  - `«Не отвечает на звонки»` (22 chars)
  - `«Кредит до конца месяца»` (22 chars)

List-view (the only other surface that uses `«short»`) may wrap to 2 lines on iPhone SE 1 in the worst case (25-char short + emoji + relative date ≈ 36 chars). Acceptable per user.

### 1.6 `full_*` formatting — numbered list vs prose

When the doctor's note (or the trainee's interpretation of it) describes **2+ independent actions / decisions / consultations**, the LLM emits `full_*` as a numbered list — one item per line, sequential order, each item self-contained with its rationale and conditions. Cause-and-effect / "if X then Y" stays inside its parent item, never split.

When the source describes **a single thought / event / one treatment with stages**, the LLM emits plain prose without numbering.

**Why this rule shape:**
- [JMIR 2025 — Prompt Engineering for Clinicians](https://www.jmir.org/2025/1/e72644): clinical notes prefer "pithy" bulleted/numbered lists for scannability; verbose prose hurts workflow.
- [Naloseed — Conditional Logic in Prompts](https://www.naloseed.com/blog/conditional-logic-prompt-engineering): numbered lists for INDEPENDENT items only; conditional clauses belong inside their parent item.

**Multi-action example** (4 items):

INPUT (doctor's note):
> ТТГ повышен — эутирокс на 60 дней. Контроль через 2 месяца. + Необходима консультация терапевта — есть проблемы с внутренними органами. Если терапевт проведёт лечение и разрешит беременность, пересдаст анализы и они будут в норме — тогда можно продолжить.

OUTPUT `full_ru`:
```
1. Эутирокс 60 дней, контроль ТТГ через 2 месяца
2. Консультация терапевта — проблемы с внутренними органами
3. Пройти лечение и получить разрешение терапевта на беременность
4. Пересдать анализы — если в норме, продолжить
```

> Notice: "если в норме — продолжить" stays attached to item 4 (NOT a separate item 5), and "пройти лечение И получить разрешение" stay merged in item 3 (cause-and-effect, single workflow step).

**Single-thought example** (prose, no numbering):

INPUT:
> Свадьба младшей сестры в Самарканде, вернётся через неделю.

OUTPUT `full_ru`:
```
Свадьба младшей сестры в Самарканде, вернётся через неделю.
```

**Single treatment with stages example** (prose, NOT a list):

INPUT:
> Хламидиоз. Доксициклин 100 мг 2 раза в день 14 дней, потом контроль через 2 недели после окончания курса.

OUTPUT `full_ru`:
```
Хламидиоз. Доксициклин 100 мг 2 раза в день, 14 дней. Контроль через 2 недели после окончания курса.
```

> Single treatment with two stages (drug course + control after) — kept as prose because it's one connected medical action, not two independent decisions.

**System prompt rule additions** (rule 3 in §1 of `_SYSTEM_PROMPT_FULL`):

```
3. "full_*" formatting depends on content structure:

   a) If the source describes 2+ INDEPENDENT actions / decisions /
      requirements / consultations, format as a numbered list:

          1. {first action with its full rationale and conditions}
          2. {second action with its full rationale and conditions}
          ...

      Each item is self-contained with its WHY (reason / condition /
      context). Do NOT split a cause-and-effect or condition into
      separate items: "treatment + if doctor allows + then continue"
      is a SINGLE item ("Pass treatment and get doctor's permission"),
      not three. Items reflect SEPARATE workflow actions, not sentence
      boundaries.

   b) If the source is a SINGLE thought / event / fact / one treatment
      with stages — write plain prose, NO numbering.

   c) Items are in SEQUENTIAL ORDER (do first → do later → do last). Do
      NOT add markers like "параллельно", "фаза 1", "сейчас", "потом" —
      just numbered order.

   d) Preserve every meaningful detail from the doctor's note. Trim
      only filler (greetings, weather, off-topic small-talk).
```

Plus 6 worked examples (3 multi-action, 3 prose) prepended to the existing 13. After change the prompt will have **18 worked examples** (~3500 tokens — still cache-eligible, well above 2048 floor).

**Probe-validated 2026-05-02:** `scripts/probe_full_text_format_v2.py` ran 13 cases with the new prompt against `claude-sonnet-4-5`. Results: 13/13 succeeded. All multi-action cases produced numbered lists with correct semantic ordering. All prose cases stayed prose. Borderline cases (2 of 6 multi-action: `M-2 много инфекций`, `M-5 кесарево + УЗИ`) collapsed to prose because the model judged them as one connected medical situation — acceptable judgement, not a quality issue. Cyrillic-in-Uzbek leak: 0 / 13. `short_*` over 25 chars: 0 / 13. The probe script stays in `scripts/` as a regression check for any future prompt changes.

### 1.7 D5 NOT_JOINED — no `Причина:` prefix

Current:
```
🏁 Не попала в программу
Причина: "передумала"
Дата: 02.05.2026
```

New (unified with the 11 other cases):
```
🏁 Не пошла в программу
«передумала»
5 дней назад (2 мая)
<blockquote expandable>...</blockquote>
```

`«short»` self-explains; the explicit `Причина:` label is dropped. The verb-phrase is rephrased: «Не попала в программу» → «Не пошла в программу» (active voice, matches D3 wording style: «Не подходит»).

### 1.8 Active states catalog (15 cases — 2-line layout, no `«short»`)

These are the track-line states that DON'T carry LLM-derived `«short»` text — they are pure status display (DatePicker-only entries, counters, empty placeholders, closed-positive verdicts). For these we use a 2-line layout (1 line for empty states with no time data). Variant C date format applied where applicable; the same rule "relative phrase first, absolute in parentheses" used in the 12 blockquote cases.

All examples assume `today = 7 мая 2026`.

#### Track A (period + coke) — 7 cases

```
🌙 Цикл / Коки — не назначено                   (1) empty

🌙 Ждём месячные                                (2) waiting in time
через 5 дней (12 мая)

🌙 Задержка месячных                            (3) overdue (clinical word "задержка")
6 дней (ждали к 1 мая)

💊 Пьёт коки                                    (4) coke active days 1-20
5 / 21 день

💊 Последний день курса                         (5) coke active day 21
21 / 21 день

💊 Курс закончен — подтверди                    (6) coke overdue (course over but no closure)
закончился 2 дня назад (5 мая)

✅ Коки допили                                  (7) closed positive (success)
14 апреля – 5 мая (21 день)
```

#### Track B (analyses + treatment) — 8 cases

```
🧪 Анализы — не назначено                       (8) empty

🧪 Придёт на анализы                            (9) appointment in time
через 3 дня (10 мая)

🧪 Не пришла на анализы?                        (10) appointment overdue
просрочено 2 дня (срок 5 мая)

🧪 Пересдача анализов                           (11) retake appointment in time
через 3 дня (10 мая)

🧪 Не пришла на пересдачу?                      (12) retake appointment overdue
просрочено 2 дня (срок 5 мая)

🧪 Ждём результат анализов                      (13) submitted, waiting result (any age)
сдала 2 дня назад (5 мая)

🧪 Ждём результат пересдачи                     (14) retake submitted, waiting (any age)
сдала 2 дня назад (5 мая)

✅ Анализы — всё ок                             (15) closed positive (verdict ok)
сдала 15 дней назад (22 апреля)
```

#### Notes on standardization

- **Variant C order** "relative (absolute)" applied uniformly. Special exceptions: counter `N / 21 день` (no date), date range `DD месяц – DD месяц (N день)` (specific to closed coke duration), period delay `(ждали к DD месяц)` (clinical idiom — "ждали к" reads better than "срок").
- **Submitted-waiting collapsed**: previously 4 separate templates (`analyses_submitted_wait_result`, `analyses_submitted_overdue`, `retake_submitted_wait_result`, `retake_submitted_overdue` with 2 in-time + 2 overdue variants). After S14 → 2 templates (`analyses` + `retake`); urgency communicated through the day-count number on line 2 only. Saves 2 string slots.
- **Period overdue** uses clinical word "Задержка месячных" instead of generic "просрочено" — medically correct phrasing.
- **Coke last day (21/21)** has its own first-line phrase «Последний день курса» — call-to-action signal for the trainee.
- **Coke overdue** verb-phrase «Курс закончен — подтверди» preserves the call-to-action ("подтверди") inline; date on line 2 in Variant C.
- **Empty states** stay 1-line (`🌙 Цикл / Коки — не назначено` / `🧪 Анализы — не назначено`) — no second piece of info.

#### Mode 4 IN_PROGRAM — DELETED (decided 2026-05-02)

Previously case (16) would be `💉 В программе с 2 мая` (1-line banner). After S14 the banner is **removed entirely** — the `mode_in_program_banner` template, the Mode 4 branch in `_build_mode_body`, and (likely) the `CardMode.IN_PROGRAM` enum value. Reason: after `joined_program` writes its event, the contact's status flips to `in_program`, the list filter `WHERE status IN ('hot','warm')` excludes it, and (S14 sub-scope B) the `[📜 История]` button is gone — so there is no UI path to ever view the banner.

Open behavioural detail (parked, decide during implementation): after the trainee taps `[✅ Попала в программу]`, where do we land?
- (a) immediately back to the list with a popup `✅ Записано`
- (b) back to the list silently (no popup)

The action service (`FinaleService.mark_joined_program`) and the event log are NOT removed — only the rendering path. The DB record still proves the action happened.

## 2. The 12 blockquote cases — final form

All examples assume `today = 7 мая 2026`.

```
A1.  ❌ Коки                                           ← closed_coke_stopped
     «побочки»
     8 дней назад (29 апреля)
     <blockquote expandable>Тошнота и головная боль с 3-го дня курса.</blockquote>

A2.  ❌ Месячные                                       ← closed_period_cancelled
     «передумала»
     19 дней назад (18 апреля)
     <blockquote expandable>Сама позвонила, сказала что передумала после разговора с мамой.</blockquote>

B1.  🤒 Лечение                                        ← treatment_in_time
     «Хламидиоз»
     через 38 дней (14 июня)
     <blockquote expandable>Антибиотики азитромицин + доксициклин 14 дней. Контроль через 2 недели.</blockquote>

B2.  🤒 Лечение                                        ← treatment_overdue
     «Хламидиоз»
     просрочено 3 дня (срок 4 мая)
     <blockquote expandable>Антибиотики азитромицин + доксициклин 14 дней.</blockquote>

B3.  ❌ Не пришла на анализы                           ← closed_analyses_no_show
     «не отвечает»
     15 дней назад (22 апреля)
     <blockquote expandable>Уже неделю не отвечает на звонки и сообщения.</blockquote>

B4.  ❌ Не лечилась                                    ← closed_treatment_failed
     «отказалась»
     5 дней назад (2 мая)
     <blockquote expandable>Сказала что побочки слишком тяжёлые, отказалась продолжать.</blockquote>

B5.  ❌ Не подошла врачу                               ← rejected_by_doctor (Track B CLOSED_NEGATIVE)
     «Бесплодие 2 ст.»
     16 дней назад (21 апреля)
     <blockquote expandable>Поликистоз яичников и ИМТ 36, гормональный фон не позволяет.</blockquote>

C1.  💭 Другое                                         ← mode_other_active_banner (in time / overdue)
     «Кредит закрыть»
     через 24 дня (31 мая)
     <blockquote expandable>Закрыть автокредит до конца месяца, потом сразу к нам.</blockquote>

D3.  [DELETED in S14 — Mode 3 REJECTED banner removed.]
     Doctor-rejected contacts now render as a normal card; the rejection
     surfaces as Track B case B5 above. Other track-lines (Period / Coke /
     Other) remain visible. Track-action buttons go 🔴 with «⚠️ Контакт
     получил отказ врача» popup; `[↩️ В обзвон]` + `[🗑 В архив]` stay 🔵.

D5.  🏁 Не пошла в программу                           ← mode_not_joined_banner (Mode 5)
     «передумала»
     5 дней назад (2 мая)
     <blockquote expandable>Решила что хочет ещё подумать, попросила перезвонить через месяц.</blockquote>

E1.  🤒 Лечение                                        ← sub_treatment header
     «Хламидиоз»
     через 38 дней (14 июня)
     <blockquote expandable>Антибиотики азитромицин + доксициклин 14 дней.</blockquote>

E2.  💭 Другое                                         ← sub_other header
     «Кредит закрыть»
     через 24 дня (31 мая)
     <blockquote expandable>Закрыть автокредит до конца месяца, потом сразу к нам.</blockquote>
```

Notes:
- **B5 is the SOLE rendering for doctor rejection** after S14. Mode 3 REJECTED banner (D3) is deleted entirely (§2.6). The `❌ Не подошла врачу` line lives in Track B catalog; other tracks (Period / Coke / Other) keep rendering their state-lines on the same card.
- **B2 overdue** uses `просрочено N дней (срок DD месяц)` — preserves both the magnitude of overdue and the original target date.
- **C1** has two sub-variants in code (in time / overdue) — both share the same template; only the date string differs.
- **E1 / E2** are sub-cards (full sub-card body has `👩 {contact.name}` header above + buttons below; only the track-line section is shown here).

## 2.5 Sub-card layouts — final form for all 6 sub-cards

**Rule (sub-card structure):** sub-card mirrors main-card layout but contains ONLY the relevant track-line (no other tracks, no Mode banners). Excludes anketa fields entirely (phone / blood type / height / weight / cesarean count). The standard `👩 {name}, {age} · {city}` header + program line `🎯` (if `program_type` set per S15) appear on every sub-card.

Examples assume `today = 7 мая 2026`.

### sub_period (Track A — period waiting)

```
👩 Маша Иванова, 28 · Ташкент
🎯 Сурмама                      ← only if program_type set

🌙 Ждём месячные
через 5 дней (12 мая)

[✅ Начались]
[📅 Перенести]
[❌ Не начались]
[◀ Назад]
```

If overdue (period delayed), header switches to `🌙 Задержка месячных / 6 дней (ждали к 1 мая)` (active-states case 3).

### sub_coke (Track A — coke active)

```
👩 Маша Иванова, 28 · Ташкент
🎯 Сурмама

💊 Пьёт коки
5 / 21 день

[✅ Допила]
[❌ Прекратила]
[◀ Назад]
```

Day-21 variant: header `💊 Последний день курса / 21 / 21 день`.
Day-22+ overdue: header `💊 Курс закончен — подтверди / закончился 2 дня назад (5 мая)`.

### sub_analyses_waiting (Track B — analyses appointment)

```
👩 Маша Иванова, 28 · Ташкент
🎯 Сурмама

🧪 Придёт на анализы
через 3 дня (10 мая)

[✅ Сдала]
[📅 Перенести]
[❌ Не пришла]
[◀ Назад]
```

Overdue variant: header `🧪 Не пришла на анализы? / просрочено 2 дня (срок 5 мая)`. Same buttons.
Retake variant: header `🧪 Пересдача анализов / через 3 дня (10 мая)`. Same buttons.

### sub_analyses_result (Track B — submitted, waiting verdict)

```
👩 Маша Иванова, 28 · Ташкент
🎯 Сурмама

🧪 Ждём результат анализов
сдала 2 дня назад (5 мая)

[✅ Подходит]
[💊 Лечение]
[❌ Не подходит]
[◀ Назад]
```

`[✅ Подходит]` → if `program_type=surrogate_donor` → state moves to `WAITING_DONOR_VERDICT` (S15); else → `CLOSED_SUCCESS`.
`[💊 Лечение]` → existing compound flow (text + end_date).
`[❌ Не подходит]` → existing LLM text input flow (verdict_rejected).

### sub_treatment (Track B — treatment active) — case E1

```
👩 Маша Иванова, 28 · Ташкент
🎯 Сурмама

🤒 Лечение
«Хламидиоз»
до 14 июня (через 38 дней)
<blockquote expandable>Антибиотики азитромицин + доксициклин 14 дней. Контроль через 2 недели.</blockquote>

[🧪 Пересдача]
[📅 Продлить]
[❌ Не лечилась]
[◀ Назад]
```

Overdue variant: 3rd line `до 14 июня — просрочено`.
`[📅 Продлить]` → 2-button choice screen from S13 (`[📅 Только дата]` / `[📝 Уточнить]`).

### sub_other (Track C — other active) — case E2

```
👩 Маша Иванова, 28 · Ташкент
🎯 Сурмама

💭 Другое
«Кредит закрыть»
до 31 мая (через 24 дня)
<blockquote expandable>Закрыть автокредит до конца месяца, потом сразу к нам.</blockquote>

[✅ Готово]
[📅 Перенести]
[❌ Отменить]
[◀ Назад]
```

Overdue variant: 3rd line `до 31 мая — просрочено`.

### sub_finale — PARKED (out of S14 scope)

The `[🎉 Финал]` sub-card stays as today (`[💉 Попала в программу]` + `[🏁 Не пошла в программу]` + `[◀ Назад]`) plus the program-line addition. **User wants to redesign this surface separately later** — no other changes in S14.

### sub_donor_verdict (S15 — see Phase S15 design-doc §3.2-3.3)

Not part of S14 — added by S15.

## 2.6 Main-card keyboard layouts (after История removal)

### NORMAL mode (active workflow — track-state work in progress)

```
[🌙 Месячные]      [🧪 Анализы]
[🔖 Другое]        [🎉 Финал]
[🗑 В архив]       [↩️ В обзвон]
[✏️ Изменить]      [◀ К списку]
```

8 buttons in 4 rows × 2 columns. `[↩️ В обзвон]` (was `[↩️ Возврат в обзвон]` — shortened per user 2026-05-02) is reachable from any state, not just NOT_JOINED.

### Mode 3 REJECTED — DELETED in S14 (no banner, no separate keyboard)

The dedicated REJECTED card-mode + banner are removed. Doctor-rejected contacts now render as a **normal card** with the full 8-button keyboard. The rejection surfaces in Track B as case B5 (`❌ Не подошла врачу «short» / DD месяц` + blockquote — see §2 catalog).

**Button colour rules for the rejected normal card:**
- `[🌙 Месячные]` / `[🧪 Анализы]` / `[🔖 Другое]` / `[🎉 Финал]` → 🔴, popup: `⚠️ Контакт получил отказ врача — продолжать действия нельзя`.
- `[↩️ В обзвон]` / `[🗑 В архив]` → 🔵 — manager finalises via the standard preconfirm flows (S18). These two are explicitly NOT subject to the «🔴 if any track active» rule when the only «activity» is a closed_negative state.
- `[✏️ Изменить]` / `[◀ К списку]` → 🔵 (always).

**Why deleted:** the banner duplicates Track B's B5 line. With the unified Y-format from §7.5, B5 carries the same icon (`❌`), short, date, and blockquote as the banner did. Manager sees rejection in context with other tracks (period state, coke history) instead of a stripped-down red screen.

**Files affected:** delete `MainCardTemplates.mode_rejected_banner` + the Mode 3 branch in `_build_mode_body` + likely drop `CardMode.REJECTED` enum value (if no other consumer remains).

### Mode 5 NOT_JOINED

```
[🗑 В архив]       [↩️ В обзвон]
[✏️ Изменить]      [◀ К списку]
```

Identical to Mode 3 layout.

### Mode 4 IN_PROGRAM — DELETED in S14 (no banner, no keyboard)

After `[💉 Попала в программу]` the bot navigates straight to the list. No card view for this state.

### OTHER_ACTIVE (Mode 2 — Track C banner)

Inherits the existing post-S12 drill-down keyboard (4-track buttons + back). Out of scope — not changed in S14.

## 2.7 Button color states (Bot API 9.4 `style=` per styled_button)

**Three states, no greys:**
- 🔵 `style="primary"` — clickable (default).
- 🔴 `style="danger"` — disabled, tap shows popup explaining WHY.
- 🟢 `style="success"` — action currently in progress (active state).

**Mutual-exclusion rule:** Track C cannot coexist with Track A or Track B active. The buttons reflect this:

| Card state | `[🌙 Месячные]` | `[🧪 Анализы]` | `[🔖 Другое]` | `[🎉 Финал]` |
|---|---|---|---|---|
| Nothing active, anketa filled | 🔵 | 🔵 | 🔵 | 🔴 (no preconditions) |
| Nothing active, anketa NOT filled | 🔵 | 🔴 (popup: fill anketa) | 🔵 | 🔴 |
| Track A active (waiting / coke) | 🟢 | 🔵 | 🔴 (popup: close current first) | 🔴 |
| Track B active (analyses / treatment) | 🔵 | 🟢 | 🔴 (popup: close current first) | 🔴 |
| Track A + Track B parallel | 🟢 | 🟢 | 🔴 (popup: close current first) | 🔴 |
| Track C active (Mode 2) | 🔴 (popup: close Other) | 🔴 (popup: close Other) | 🟢 | 🔴 |
| All closed (CLOSED_SUCCESS) | 🔵 | 🔵 | 🔵 | 🔵 (preconditions met) |

**Always 🔵 (always clickable):** `[✏️ Изменить]`, `[◀ К списку]`, `[◀ Назад]`.

**Conditional (per S18):** `[🗑 В архив]` and `[↩️ В обзвон]` are 🔵 when all tracks closed/empty, 🔴 when any track active (popup `⚠️ Завершите активные действия`). See `docs/plans/2026-05-03-phase-s18-design.md` for details. **S18 supersedes** the original «always 🔵» rule for these two buttons.

### Static popup texts for 🔴 buttons

| Button | Trigger | Popup text (RU) |
|---|---|---|
| `[🧪 Анализы]` | anketa not filled | `⚠️ Заполни анкету полностью` |
| `[🔖 Другое]` | Track A or B active | `⚠️ Сначала закрой текущие действия` |
| `[🌙 Месячные]` | Track C active | `⚠️ Сначала закрой "Другое"` |
| `[🧪 Анализы]` | Track C active | `⚠️ Сначала закрой "Другое"` |
| `[🎉 Финал]` | preconditions not met | `⚠️ Сначала пройди все этапы` |

UZ branch added during implementation per `_t(ru, uz)`. **No dynamic substitution** — static strings (decision 2026-05-02: "не хочу динамические попаппы").

Same color/popup rules apply to sub-card buttons where they exist (e.g. `[✅ Подходит]` on sub_analyses_result is 🔵 always; `[🎉 Финал]` button doesn't appear on sub-cards).

## 2.8 Navigation back-stack — dynamic, not hardcoded

**Rule:** every `[◀ Назад]` button on a sub-card returns to the **PREVIOUS surface the user came from** (main card OR another sub-card depending on entry path). Every `[◀ Отмена]` button on a DatePicker / LLM-input flow returns to the **surface where the flow started** (sub-card or main card).

Currently CANCEL handlers hardcode their target (e.g. `period_cancel_flow` CANCEL → always renders sub_period). After S14 this becomes dynamic — implementations push the entry surface onto FSM data when entering, and pop it on cancel/back.

**Implementation outline** (full details in S14 implementation plan):
- Each flow ENTRY handler stores `back_to_surface: Literal['main', 'sub_period', 'sub_coke', ...]` in FSM data.
- `[◀ Отмена]` / `[◀ Назад]` handler reads `back_to_surface` and routes accordingly.
- For nested sub-cards (sub-card → sub-card transitions, e.g. `[🧪 Пересдача]` from sub_treatment → sub_analyses_picker), push the chain onto `back_stack: list[str]` in FSM data.

This is a behavioural change touching every flow's CANCEL handler. Affected files: every `*_flow.py` / `*_picker.py` under `potential/features/potential_pipeline/handlers/`.

## 3. Sub-scope B — Remove per-card `[📜 История]`

### 3.1 Decision: Option A — accept invisibility

After a contact is finalized (`joined_program` / `not_joined_program` / `archived`):
- `contacts.status` flips to `in_program` / archive (`contacts_trash`).
- The list filter (`WHERE status IN ('hot','warm')`) excludes the contact.
- Today the only path back to its card is `[📜 История]` (which lists ALL events including past contacts via `HistoryService`).
- After S14 there is **no** UI path back. The contact effectively disappears from the bot.

User explicitly accepted this: "в базе данных остается этого достаточно". `candidate_events` + `contacts` / `contacts_trash` rows are preserved (audit-safe). If retrieval is needed, SQL/admin tools.

### 3.2 Files to delete

Whole-file deletes:
- `potential/features/potential_pipeline/handlers/history.py`
- `potential/features/potential_pipeline/services/history_service.py`
- `potential/features/potential_pipeline/services/history_view.py` (only consumer was the keyboard's red-state predicate)
- `potential/services/history_suggestion.py` — verify no other consumer; if `callback/return_flow.py::_build_step0_keyboard` still depends on it for the preconfirm suggestion, KEEP it but rename if scope unclear.
- `potential/providers/history_service.py`
- `tests/potential/features/potential_pipeline/handlers/test_history_handler.py`

Edits:
- `potential/features/potential_pipeline/render/main_card.py::build_main_card_keyboard` — remove `_history_btn` calls in REJECTED + NOT_JOINED + IN_PROGRAM keyboards; renumber rows.
- `potential/features/potential_pipeline/render/main_card.py` — remove `_history_btn` definition + `is_history_visible` import.
- `potential/features/potential_pipeline/templates/main_card.py` — drop `btn_history`, `popup_history_empty`, `popup_session_expired` (history-specific).
- `potential/features/potential_pipeline/handlers/__init__.py::register_all` — remove `parent.include_router(create_history_router())`.
- `potential/models/enums.py::CardAction` — drop `HISTORY` enum value.
- `tests/potential/features/potential_pipeline/render/test_main_card.py` — drop history-related assertions; bump expected button counts (REJECTED: 4 → 3 buttons, NOT_JOINED: 4 → 3, IN_PROGRAM: 3 → 2).
- `tests/potential/scenarios/*` — any scenario that asserts on the `[📜 История]` button needs updating.

### 3.3 Verify dependency tree before deletion

The implementation plan must explicitly grep for:
- `HistoryFetcher` Protocol consumers (should be 0 outside the deleted files)
- `is_history_visible` consumers
- `CardAction.HISTORY` consumers
- `MainCardTemplates.btn_history` / `popup_history_empty` / `popup_session_expired` consumers
- `HistoryService` consumers

If any of these have unexpected consumers, the plan must address them in the same commit (no orphaned imports / dead protocols).

## 4. Files affected — full inventory

### 4.1 Templates (sub-scope A)

| File | Functions to rewrite |
|---|---|
| `potential/features/potential_pipeline/templates/period_templates.py` | `closed_stopped` / `closed_period_cancelled` (3-line) per §2; `closed_success` → `coke_done_success` (2-line per §1.8 case 7). Active states (1-6 in §1.8): `empty`, `waiting_in_time`, `waiting_overdue` (verb «Задержка месячных»), `coke_active` (1-20 with counter), `coke_last_day` (NEW for day 21), `coke_overdue` (with «подтверди»). Drop `WAITING_HINTS_*` and `COKE_HINTS_*` tables. |
| `potential/features/potential_pipeline/templates/analysis_templates.py` | 3-line cases (B1/B2/B3/B4/B5 per §2). 2-line cases (8-15 per §1.8): `empty`, `appointment_in_time`, `appointment_overdue` (with `?`), `retake_appointment_in_time`, `retake_appointment_overdue`, `submitted_waiting`, `retake_submitted_waiting`, `closed_analyses_ok`. **Submitted-waiting collapsed**: 4 templates → 2 (drop in-time vs overdue distinction; urgency lives only in the day-count). Drop `ANALYSES_*_HINTS_*` and `TREATMENT_HINTS_*` tables. |
| `potential/features/potential_pipeline/templates/track_c.py` | `mode_other_active_banner` (3-line per §2 case C1, in-time + overdue branches). |
| `potential/features/potential_pipeline/templates/main_card.py` | `mode_not_joined_banner` (3-line per §2 case D5). **Delete `mode_rejected_banner` entirely** (§2.6 Mode 3 removed) + **delete `mode_in_program_banner` entirely** (§1.8 — Mode 4 removed). Add new popup `popup_track_blocked_rejected` for the 🔴 track-action buttons on a doctor-rejected card. |

### 4.2 Render layer

| File | Change |
|---|---|
| `potential/features/potential_pipeline/render/relative_date.py` | NEW: `format_relative_date(d, today, *, prefix_active=False) -> str` returning Variant C string. Reuses `format_day_month()` (S13) + `_plural_ru/uz`. |
| `potential/features/potential_pipeline/render/track_a_line.py` | `build_track_a_line(state, today)` — pass `today` (was implicit before); return new 2-line / 3-line strings. |
| `potential/features/potential_pipeline/render/track_b_line.py` | Same — accept `today`; rewrite 14 state branches. |
| `potential/features/potential_pipeline/render/sub_treatment.py` | Drop `compute_hint` call. Use 3-line layout. Pass `today` (was already passed). |
| `potential/features/potential_pipeline/render/sub_other.py` | Same — drop hint, 3-line layout. |
| `potential/features/potential_pipeline/render/sub_period.py` | 2-line layout. Drop hint. |
| `potential/features/potential_pipeline/render/sub_coke.py` | 2-line layout. Drop hint. |
| `potential/features/potential_pipeline/render/sub_analyses_waiting.py` | 2-line layout. Drop hint. |
| `potential/features/potential_pipeline/render/sub_analyses_result.py` | 2-line layout. Drop hint. |
| `potential/features/potential_pipeline/render/main_card.py::_build_mode_body` | Rewrite Mode 5 banner emit — 3-line layout with `format_relative_date`. **Delete the Mode 3 REJECTED branch** (§2.6 — banner removed; rejection now flows through Track B B5). **Delete the Mode 4 IN_PROGRAM branch** (§1.8). |
| `potential/features/potential_pipeline/render/main_card.py::build_main_card_keyboard` | When a doctor-rejected closed_negative track-state is present, render the standard 8-button keyboard with track-action buttons (`🌙/🧪/🔖/🎉`) styled `danger` (popup `⚠️ Контакт получил отказ врача`). `[↩️ В обзвон]` + `[🗑 В архив]` stay 🔵. |
| `potential/features/potential_pipeline/handlers/finale/joined_handler.py` | After `mark_joined_program` succeeds, instead of re-rendering the card with Mode 4 banner, navigate to list (with optional `✅ Записано` popup — final UX TBD per §1.8 open question). |
| `potential/models/enums.py::CardMode` | Likely drop `IN_PROGRAM` AND `REJECTED` enum values if no consumer remains after Mode 3 + Mode 4 banner deletion. Verify during implementation. |
| `potential/common/hints.py` | DELETE (`compute_hint`, `HintRule`, `HintTable`) — no consumers after sub-card edits. |

### 4.3 LLM normalizer

| File | Change |
|---|---|
| `potential/services/llm_normalizer.py` | System prompt: bump `short_*` cap 20 → 25 (rule 2). Replace rule 3 with the new `full_*` numbered-list-vs-prose contract (per §1.6). Prepend 6 new worked examples (3 multi-action + 3 prose) before the existing 13. Update `_SHORT_MAX` constant to 25. |
| `potential/models/llm.py::NormalizedResult` | If a Pydantic `Field(max_length=20)` constraint exists on `short_ru/short_uz`, bump to 25. |
| `scripts/probe_full_text_format_v2.py` | Already in repo (committed in design phase). Keep as regression-check tool — re-run when prompt is touched. |

### 4.4 Sub-scope B — История removal

See §3.2.

### 4.5 Tests

| File | Change |
|---|---|
| `tests/potential/features/potential_pipeline/render/test_track_a_line.py` | Rewrite all assertions to new templates. Add `format_relative_date` cases. |
| `tests/potential/features/potential_pipeline/render/test_track_b_line.py` | Same. |
| `tests/potential/features/potential_pipeline/render/test_sub_treatment_render.py` | Drop hint assertions; assert 3-line header. |
| `tests/potential/features/potential_pipeline/render/test_sub_other_render.py` | Same. |
| `tests/potential/features/potential_pipeline/render/test_sub_period_render.py` | Drop hint assertions; assert 2-line. |
| `tests/potential/features/potential_pipeline/render/test_sub_coke_render.py` | Same. |
| `tests/potential/features/potential_pipeline/render/test_sub_analyses_*.py` | Same. |
| `tests/potential/features/potential_pipeline/render/test_main_card.py` | Mode 5 banner assertions → 3-line. Drop history button assertions. **Delete Mode 3 REJECTED banner tests** + add new test asserting that a doctor-rejected card renders the full 8-button keyboard with track buttons styled `danger` and archive/return styled `primary`. |
| `tests/potential/features/potential_pipeline/render/test_relative_date.py` | NEW: parametrized tests for every offset bucket × RU + UZ + year-boundary. |
| `tests/potential/features/potential_pipeline/templates/test_*_templates_bilingual.py` | Update RU + UZ string assertions to new shapes. |
| `tests/potential/services/test_llm_normalizer.py` | Update prompt-content assertions; verify ≤25 cap. |

Estimated test churn: ~80-100 assertions touched across ~15 test files. No new test files except `test_relative_date.py`.

## 5. Drift-locks

| ID | Contract | How |
|---|---|---|
| **DL-S14-1** | No file imports `HistoryService` after deletion | source-grep test |
| **DL-S14-2** | `HistoryFetcher` Protocol does not exist | source-grep |
| **DL-S14-3** | `compute_hint` / `HintRule` / `HintTable` not used | source-grep |
| **DL-S14-4** | No template emits `🌙❌` / `💊❌` / `🧪❌` / `🤒❌` / `🔖❌` / `⏳` literal | source-grep on template files |
| **DL-S14-5** | Every blockquote-bearing template uses 3-line layout | regex match `\\n«[^»]+»\\n` in template return strings |

## 6. Pre-mortem

| ID | Risk | Mitigation |
|---|---|---|
| **PM-S14-1** | LLM produces `short_*` >25 chars after the prompt change (model drift). | Pydantic `Field(max_length=25)` raises ValidationError → caught by S13 LLM-error path → trainee re-enters. Existing 14-example prompt + new 4 worked examples should keep cap. |
| **PM-S14-2** | Removal of hint lines hides true emergencies (overdue treatment with no `⚠️` cue). | Variant C date (`просрочено N дней (срок DD месяц)`) is verbose enough to read as urgent. User accepted the trade-off explicitly. |
| **PM-S14-3** | `format_relative_date` returns wrong string at year boundary (e.g. event on 31 December 2025, today 1 January 2026). | Year suffix logic compares `d.year != today.year` — always shows `31 декабря 2025` in this case. Test: parametrized year-boundary case. |
| **PM-S14-4** | Sub-card consumers (S13 sub-scope D LLM-error banner re-render) may still call removed hint helpers. | grep before delete; the implementation plan checks every sub-card render-site. |
| **PM-S14-5** | List-view (`build_track_a_list_line` / `_b_list_line`) still uses old hint shape via shared template imports. | List uses RELATIVE-DATE format (S11) which is separate; not affected. But verify list-view test still passes. |
| **PM-S14-6** | After `[📜 История]` removal, scenarios in `tests/potential/scenarios/` that build keyboards expecting the button count fail. | Bump button-count assertions in the same commit; grep for `inline_keyboard` length checks in scenario tests. |
| **PM-S14-7** | `CardAction.HISTORY` enum removal breaks an in-flight FSM state mid-deploy. | Enum is per-callback (not persisted); no FSM data carries `CardAction`. Safe. |
| **PM-S14-8** | `history_suggestion.py` (used by `callback/return_flow.py` for preconfirm step-0) confused with `HistoryService` and accidentally deleted. | Implementation plan calls out the distinction explicitly; `history_suggestion.py` is part of the Return-flow, NOT part of the per-card История feature. |

## 7. Out of scope (deferred)

- **Mode 4 IN_PROGRAM banner — DELETED entirely** (decided 2026-05-02; see §1.8). After `[✅ Попала в программу]` the bot navigates to the list directly. The post-action UX detail (popup `✅ Записано` vs silent) is parked as the §1.8 open question, decided during implementation.
- **Track C closed-state display on main card** — Track C `CLOSED_SUCCESS` / `CLOSED_NEGATIVE` are not rendered on main card today (only the active mode 2 banner). No change in S14. If needed later, separate phase.
- **List-view date format** — list lines (`track_a_list_line.py` / `track_b_list_line.py` / `track_c_list_line.py`) keep their relative-date format from S11. Different surface, different constraints.
- **Migration of historic events** — `short_*` LLM outputs from S12-S13 are stored at ≤20 chars in `candidate_events.payload`. After S14 the cap rises to 25 but historic data isn't backfilled. Acceptable: old events display fine (≤20 < 25), new events use new cap.
- **Archive UI** — Option B / C (extend `finals` filter / separate `📚 Архив` tab) explicitly rejected. Trainee can rely on DB if needed.

## 7.5 Y-FORMAT FINAL — supersedes all prior date / waiting state rules

**Decided 2026-05-03.** All previous rules from §1.3 (Variant C dates), §1.4 (hint removal), §1.6 (full_* numbered list), §1.8 (15-case catalog), §2 (12 blockquote cases) are simplified under one universal pattern.

### Universal track-line format

Every state on every card surface:

```
{icon} {action} / {date}
```

For states with LLM context (was «3-line + blockquote» in §2):

```
{icon} {action}
«{short}»
{date}
<blockquote expandable>{full_*}</blockquote>
```

### Date format — bare date, no relative parts

- Active future date: just `15 мая` (no «через N дней», no «до» prefix unless natural)
- Past date (closed event): `15 мая` (no «N дней назад», no «просрочено»)
- Same year: `15 мая` (just day-month)
- Different year: `15 мая 2025` (year suffix only when year ≠ business_today().year)
- Current day (offset 0): `сегодня` (special word — only exception, optional)

Year suffix rule from §1.3 is preserved. Russian month names in genitive (`format_day_month` from S13 reused).

### Counter coks in header (S17 introduces; applied retroactively)

Coke active counter `5/21 день` lives in the program-line area:

```
👩 Маша Иванова, 28 · Ташкент
🎯 Сурмама · 5/21 день
```

If no `program_type` set: counter alone with `🎯` icon: `🎯 5/21 день`.

If no active coke: counter omitted; just `🎯 Сурмама` (or nothing if no program).

Track-line for coke shows ONLY the end date: `💊 Коки / 25 мая`. Counter NOT duplicated on track-line.

### 4-category model — Mode 2 banner deleted

Track C (Другое) no longer hides Track A/B (the old Mode 2 banner). All 4 category track-lines display in parallel:

- A: Period / Coke
- B: Analyses / Treatment / Donor verdict (S15)
- C: Other (parallel display, no banner)
- D: ДИФ / Финал (S17)

Track C button assignment rules (per S17 §6.2): `[🔖 Другое]` 🔴 when A/B active OR D ever touched.

### No more auto-extensions — DatePicker explicit dates

S14 removes auto-state-transitions for waiting:

- `[✅ Сдала]` (analyses) → DatePicker «Выбери дату» → state with manager-picked result-expected date
- `[✅ Подходит]` 1-й врач (donor only, S15) → DatePicker → state with manager-picked 2nd-doctor date

Track-lines under Y-format:

- `🧪 Результат / 12 мая` (waiting for analyses result)
- `🧪 2-й врач / 12 мая` (waiting for donor verdict)

No «ждём» prefix needed — manager-picked date carries «when expected» semantic.

DatePicker prompt is universal `«Выбери дату»` (`FlowPrompts.date_picker()` per S13 §E). No contextual variants.

### Updated track-line catalog (supersedes §1.8 + §2)

All examples assume `today = 7 мая 2026`.

#### Track A (period + coke)

| State | Y-format track-line |
|-------|---------------------|
| period waiting / overdue | `🌙 Месячные / 12 мая` (или 1 мая если overdue) |
| coke active 1-21 | `💊 Коки / 25 мая` (counter в шапке) |
| coke overdue 22+ | `💊 Коки / 25 мая` (та же — manager сравнивает с today) |
| period cancelled (closed) | `❌ Месячные / «short» / 18 апреля` + blockquote |
| coke stopped (closed) | `❌ Коки / «short» / 5 мая` + blockquote |
| coke finished (closed) | `✅ Коки / 25 мая` |

#### Track B (analyses + treatment)

| State | Y-format track-line |
|-------|---------------------|
| analyses appointed (in time / overdue) | `🧪 Анализы / 10 мая` |
| analyses retake | `🧪 Анализы (пересдача) / 10 мая` |
| waiting result (after Сдала + DatePicker) | `🧪 Результат / 12 мая` |
| waiting retake result | `🧪 Результат (пересдача) / 12 мая` |
| treatment in progress | `🤒 Лечение / «short» / 14 июня` + blockquote |
| analyses ok (closed) | `✅ Анализы / 22 апреля` |
| not pришла на анализы (closed) | `❌ Анализы / «short» / 22 апреля` + blockquote |
| treatment failed (closed) | `❌ Лечение / «short» / 2 мая` + blockquote |
| rejected by doctor (Track B closed_negative — Mode 3 banner DELETED in S14) | `❌ Не подошла врачу / «short» / 21 апреля` + blockquote — see §2 case B5 |

#### Track B donor (S15)

| State | Y-format |
|-------|----------|
| waiting 2nd doctor (after [✅ Подходит] 1-й + DatePicker) | `🧪 2-й врач / 12 мая` |
| donor approved (closed positive) | `✅ Донор / 5 мая` |
| donor rejected (closed negative) | `❌ Донор / «short» / 5 мая` + blockquote |

#### Track C (other)

| State | Y-format |
|-------|----------|
| active | `💭 Другое / «short» / 31 мая` + blockquote |
| closed positive | `✅ Другое / 31 мая` |
| closed negative | `❌ Другое / «short» / 31 мая» + blockquote |

#### Track D (ДИФ / Финал — S17)

| State | Y-format |
|-------|----------|
| DIF planned (rescheduled) без LLM | `💉 ДИФ / 15 мая` |
| DIF planned с LLM | `💉 ДИФ / «short» / 15 мая` + blockquote |
| DIF done | `✅ ДИФ / 5 мая` |
| DIF skipped | `❌ ДИФ / «short» / 5 мая» + blockquote |
| Flight planned без LLM | `✈️ Улёт / 15 мая` |
| Flight planned с LLM | `✈️ Улёт / «short» / 15 мая» + blockquote |
| Flight done | контакт пропадает (`status='in_program'`) |
| Flight skipped | `❌ Улёт / «short» / 5 мая» + blockquote |

#### Mode banner Mode 5 (NOT_JOINED) — DELETED in S17

Replaced by `❌ Улёт` track-line with «short» + blockquote. No Mode 5 banner.

#### Mode 4 IN_PROGRAM — DELETED (since S14 §1.8 + S17)

After `[✅ Улетела]` contact disappears from list (status='in_program'); no banner ever rendered.

### Empty states (no event in category)

| State | Format |
|-------|--------|
| Track A empty | not displayed |
| Track B empty | not displayed |
| Track C empty | not displayed |
| Track D empty | not displayed |

Old empty-state placeholders (`🌙 Цикл/Коки — не назначено` / `🧪 Анализы — не назначено`) DELETED. If category has no event — no track-line at all.

## 7.6 FINAL CARD LAYOUT v2 — comprehensive (supersedes §7.5)

**Decided 2026-05-03 (session 2).** This section is the AUTHORITATIVE specification for both S14, S15, S17 implementation. Earlier sections kept for historical context only.

### Header (main card)

```
<b>👩 Маша Иванова</b>
28 лет  📍 Ташкент
📏 165/60 (ИМТ 22)                 ← если ИМТ < 18.5 или > 24.9 добавить +/-N кг
🩸 III(+)  ✂️ 2  👶 1                ← кесарева, дети
📞+998 90 123-45-67⭐💬📱           ← primary phone with markers
   @masha_ivanova                  ← Telegram username if set
   +998 91 234-56-78💬             ← additional phones
🎯 <b>Сурмама</b> 18/21 день       ← program + coke counter
```

**Header rules:**
- `<b>👩 имя</b>` — только имя bold
- Возраст + город — `28 лет  📍 Ташкент` (без `·`, через 2 пробела)
- ИМТ — расчёт по формуле, при отклонении показать `+5 кг` (нужно набрать) или `-10 кг` (нужно сбросить); в норме (18.5-24.9) — без delta
- Группа крови — `🩸 III(+)` без слова «группа»
- Кесарева — `✂️ N` (только число)
- Дети — `👶 N` (только число)
- Phone format: `📞{phone}{⭐ if primary}{💬 if WhatsApp}{📱 if Telegram}` без пробелов между
- Telegram username — отдельной строкой `   @username` (3 пробела indent)
- Дополнительные phones — `   +phone{markers}` (3 пробела indent)
- Анкета — `normal`, не bold
- Auto-hide пустых — если поля null/empty не показываем строку

### Header (sub-card)

```
<b>👩 Маша Иванова</b>
28 лет  📍 Ташкент
🎯 Сурмама 18/21 день              ← Сурмама normal (НЕ bold на sub-card)
```

**Sub-card header rules:**
- Только имя bold (даже program не bold)
- БЕЗ анкеты (📏 🩸 ✂️ 👶)
- БЕЗ телефонов
- Программа без bold, counter включён

### Track-line — универсальный формат

```
{icon} <b>{action}</b> {date}    ← всегда строка 1; на main bold, на sub normal
«{short}»                        ← строка 2 если есть LLM-генерированный short
<blockquote expandable>{full_*}</blockquote>  ← если есть LLM-генерированный full
```

**Без «short»** (2-line state, например коки активные):
```
💊 <b>Коки</b> 25 мая
```

**С «short»** (3-line + blockquote):
```
🔖 <b>Другое</b> 31 мая
«Кредит закрыть»
<blockquote expandable>Закрыть автокредит до конца месяца, потом сразу к нам.</blockquote>
```

**Дата** — словесный формат `DD месяц` (например `25 мая`, `14 июня`). Год добавляется только если год ≠ business_today().year (`14 июня 2025`).

### 4-category model — display

Card показывает до 4 параллельных категорий:
- **A** Период / Коки
- **B** Анализы / Лечение / Ожидание 2-го врача (S15)
- **C** Другое
- **D** ДИФ / Финал (S17)

**Show only CURRENT state** — track-line одна на category, замещает закрытые (если есть active follow-up). Закрытые показываются только если нет active поверх.

### Button transitions

| Slot | Возможные кнопки в зависимости от Track state |
|------|----------------------------------------------|
| 1.1 | `[🌙 Месячные]` ↔ `[💊 Коки]` (после `[✅ Начались]` period — переход на коки; после закрытия коков — обратно на месячные) |
| 1.2 | `[🧪 Анализы]` (всегда) |
| 2.1 | `[🔖 Другое]` (всегда) |
| 2.2 | `[💉 ДИФ]` ↔ `[🎉 Финал]` (sur only, после `[✅ Уколола]`) ИЛИ `[🎉 Финал]` (sur+donor — без ДИФ) |
| 3.1, 3.2 | `[🗑 В архив]` `[↩️ В обзвон]` (всегда) |
| 4.1, 4.2 | `[✏️ Изменить]` `[◀ К списку]` (всегда) |

### Button color matrix — universal rule

**🟢 always wins:** если category currently ACTIVE → 🟢, manager управляет existing state.
**🔵:** category closed/empty AND можно начать новый цикл.
**🔴:** category closed/empty AND нельзя начать (mutual exclusion).

| Track state | Track A button | Track B button | Track C button | Track D button |
|-------------|----------------|----------------|----------------|----------------|
| Empty / nothing started | 🔵 | 🔵 (или 🔴 если анкета не заполнена) | 🔵 | 🔴 (preconditions) |
| Track A active | 🟢 | 🔵 | 🔴 | 🔴 |
| Track B active | 🔵 | 🟢 | 🔴 | 🔴 |
| Track A+B active | 🟢 | 🟢 | 🔴 | 🔴 |
| Track C active | 🔴 | 🔴 | 🟢 | 🔴 |
| ДИФ available (verdict ✅ + coke ≥17, NEVER_TOUCHED D) | как обычно | как обычно | как обычно | 🔵 |
| ДИФ RESCHEDULED | 🟢 если active иначе 🔴 | 🟢 если active иначе 🔴 | 🔴 | 🔵 (можно edit) |
| ДИФ INJECTED | 🟢 если active иначе 🔴 | 🟢 если active иначе 🔴 | 🔴 | 🔵 [🎉 Финал] |
| ДИФ SKIPPED ([❌ Не уколола] = RESET) | 🔵/🟢 как обычно | 🔵/🟢 как обычно | 🔵 (RESET) | 🔵 (retry) |
| Финал RESCHEDULED | 🟢 если active иначе 🔴 | 🟢 если active иначе 🔴 | 🔴 | 🔵 |
| Финал NOT_FLOWN ([❌ Не улетела] = RESET) | 🔵/🟢 | 🔵/🟢 | 🔵 (RESET) | 🔵 (retry) |
| Флон ([✅ Улетела]) | контакт пропадает (status='in_program'); карточка не доступна |

**RESET principle:** `[❌ Не уколола]` и `[❌ Не улетела]` сбрасывают D-блокировку — все категории возвращаются к нормальной логике (как до ДИФ).

### Popup texts — professional

| Trigger | Popup |
|---------|-------|
| `[🧪 Анализы]` анкета не заполнена | `⚠️ Заполните анкету полностью` |
| `[🔖 Другое]` Track A или B активен | `⚠️ Завершите активные действия` |
| `[🌙/💊]` или `[🧪 Анализы]` Track C активен | `⚠️ Завершите задачу из категории «Другое»` |
| `[💉 ДИФ]` / `[🎉 Финал]` условия не выполнены | `⚠️ Доступно с 17-го дня курса коков` |
| `[🌙/💊/🧪/🔖]` после ДИФ INJECTED | `⚠️ Контакт находится на финальной стадии` |
| `[🌙/💊/🧪/🔖]` после ДИФ RESCHEDULED | `⚠️ Дождитесь даты Дифферелина` |
| `[🌙/💊/🧪/🔖]` после Финал RESCHEDULED | `⚠️ Дождитесь даты вылета` |
| `[🎉 Финал]` preconditions не выполнены | `⚠️ Завершите предыдущие этапы` |

### Universal prompts (S13 §E unchanged)

- LLM text input: `«Введите текст…»` (`FlowPrompts.text_input()`)
- DatePicker: `«Выбери дату»` (`FlowPrompts.date_picker()`)

### Auto-extensions REMOVED — all dates explicit

- `[✅ Сдала]` (analyses) → DatePicker «когда ждём результат» → state `🧪 Результат N мая`
- `[✅ Подходит]` 1-й врач (sur+donor) → DatePicker «когда ждём 2-го» → state `🧪 2-й врач N мая`
- `[✅ Начались]` (period) → DatePicker «дата прихода месячных» → state «период закрыт» → button transitions to `[💊 Коки]`

Никаких WAITING_* auto-states. Везде manager picks date.

### Auto-close coke (S17 — preserved)

- `[✅ Уколола ДИФ]` (sur only) → auto-write `coke_stopped(reason='dif_injected')`
- `[✅ Улетела]` (sur+donor path) → auto-write `coke_stopped(reason='flown')` + status='in_program'
- Other actions: coke continues, manager closes manually via sub_coke

### Manager-close coke (`[❌ Прекратила]`)

Compound flow:
1. Stage 1: LLM text input `«Введите текст…»`
2. Stage 2: DatePicker `«Выбери дату»`
3. SAVE: `coke_stopped(date, short_*, full_*)`

`[✅ Допила курс]` остаётся: только DatePicker (без LLM).

### Mode 4 + Mode 5 fully retired

- Mode 4 IN_PROGRAM banner — DELETED (S14)
- Mode 5 NOT_JOINED banner — DELETED (replaced by `❌ Улёт` track-line per S17)
- Mode 2 OTHER_ACTIVE banner exclusivity — DELETED (Track C parallel display)

### ИМТ display

```python
height_m = height / 100
bmi = weight / (height_m ** 2)
NORMAL_MIN = 18.5
NORMAL_MAX = 24.9

if bmi < NORMAL_MIN:
    target = NORMAL_MIN * (height_m ** 2)
    delta = target - weight
    text = f"📏 {height}/{weight} (ИМТ {bmi:.1f} +{delta:.0f} кг)"
elif bmi > NORMAL_MAX:
    target = NORMAL_MAX * (height_m ** 2)
    delta = weight - target
    text = f"📏 {height}/{weight} (ИМТ {bmi:.1f} -{delta:.0f} кг)"
else:
    text = f"📏 {height}/{weight} (ИМТ {bmi:.0f})"
```

(Note: confirm normal range with clinic during implementation.)

## 7.7 DECISIONS — Session 2026-05-03 part 2 (FINAL — supersedes all prior)

Decided in this session. Authoritative for both S14 and S17 implementation.

### Rule 1 — Action в track-line = название ТРЕКА, не глагол

| ❌ Wrong | ✅ Right |
|---------|---------|
| `❌ <b>Не подошла врачу</b> 22 апреля` | `❌ <b>Анализы</b> 22 апреля` + «ТТГ повышен» + blockquote |
| `❌ <b>Не уколола ДИФ</b> 22 мая` | `❌ <b>ДИФ</b> 22 мая` + «испугалась побочек» + blockquote |
| `❌ <b>Не улетела</b> 25 мая` | `❌ <b>Финал</b> 25 мая` + «страх перед операцией» + blockquote |
| `❌ <b>Месячные отменены</b> 18 мая` | `❌ <b>Месячные</b> 18 мая` + «short» + blockquote |
| `✅ <b>Анализы</b> сдала 12 мая` | `✅ <b>Анализы</b> 12 мая` |
| `🌙 <b>Месячные</b> начались 5 мая` | hidden (replaced by `[💊 Коки]` follow-up) |
| `✅ <b>Донор-врач</b> подтвердил 18 мая` | `✅ <b>Анализы</b> 18 мая` (одна Track B строка) |
| `💊 <b>Коки</b> 21 день готова ✅` | `✅ <b>Коки</b> 22 мая` (closed positive — date when manager closed) |

**Принцип:** action = название категории/трека. Глаголы (начались / сдала / подтвердил / готова) запрещены — состояние выражается через ИКОНКУ + «short» + дату.

### Rule 2 — Иконка отражает СТАТУС, не действие

| Status | Иконка | Когда использовать |
|--------|--------|--------------------|
| Active или Rescheduled (живое, ещё произойдёт) | домен (🌙/💊/🧪/🤒/🔖/💉/🎉) | `🎉 Финал 8 июня` — перенесли вылет на 8 июня |
| Closed positive (action успешно сделан) | `✅` | `✅ ДИФ 28 мая` — уколола |
| Closed negative (action НЕ сделан / отказ — terminal, RESET для D) | `❌` | `❌ ДИФ 22 мая` + «испугалась побочек» |

**Перенос ≠ отмена.** Перенос = живой (новая дата). Отмена/Не сделала = мёртвый (❌).

### Rule 3 — Counter коков в header persists

Header counter `🎯 <b>Сурмама</b> N/21` показывает ПОСЛЕДНИЙ цикл коков (не только активный):

| Ситуация | Counter |
|----------|---------|
| Никогда не пила | нет — `🎯 <b>Сурмама</b>` |
| Пьёт сейчас (день 19) | `🎯 <b>Сурмама</b> 19/21` |
| Допила полностью | `🎯 <b>Сурмама</b> 21/21` (остаётся) |
| Прекратила на 17 день | `🎯 <b>Сурмама</b> 17/21` (остаётся) |
| Начала НОВЫЙ цикл — день 5 | `🎯 <b>Сурмама</b> 5/21` (резет) |

**Принцип:** counter = ПОСЛЕДНИЙ цикл коков. Старый счёт стирается при старте нового цикла.

**Format simplified (session 2026-05-04 part 7):** убрано слово «день» — `19/21` без подписи. Применяется на main-card И sub-card / flow header (Rule 14). Слово очевидно из контекста (счётчик у программы = коки).

Track-line при этом тоже обновляется: на месте старого `❌ Коки 17 мая` появится новый `💊 Коки {новая_end_дата}` (правило «show only CURRENT state»).

(**Заменяет ранее в §7.6:** "If no active coke: counter omitted; just `🎯 Сурмама`".)

### Rule 4 — Track-line коков

| State | Track-line |
|-------|-----------|
| Active 1-21 день | `💊 <b>Коки</b> {end_date}` (когда 21-й день) |
| Closed positive (допила) | `✅ <b>Коки</b> {stop_date}` (manager picked) |
| Closed negative (прекратила) | `❌ <b>Коки</b> {stop_date}` + «short» + blockquote |

Counter (1/21 ... 21/21) только в header.

### Rule 5 — Кнопка `[📅 Продлить]` в sub_coke (NEW)

Новая 5-я кнопка для случая когда доктор назначил ВТОРУЮ ПАЧКУ коков.

**Layout sub_coke (5 кнопок):**
```
[✅ Готова]      [❌ Прекратила]    ← закрытие (positive / negative)
[📅 Перенести]   [📅 Продлить]      ← даты (modify)
[◀ Назад]
```

**Доступна:** только когда коки АКТИВНЫ (любой день 1-21).

**Flow:** тап → DatePicker «когда закончится новая пачка» → SAVE → новый цикл коков, counter резет на `1/21 день`, track-line обновляется на `💊 Коки {new_end}`. Old end_date + статистика сохраняются в event-history (новый event `coke_extended`).

### Rule 6 — Универсальный layout sub-card

```
[✅ Positive]    [❌ Negative]      ← закрытие
[📅 Перенести]   [📅 Продлить]      ← даты (если применимо)
[◀ Назад]                            ← всегда последняя
```

Применимость по sub-cards:

| Sub-card | Перенести | Продлить | Layout |
|----------|-----------|----------|--------|
| `sub_coke` | ✅ | ✅ (новая пачка) | 2+2+1 |
| `sub_treatment` | ✅ | ✅ (S13 уже есть) | 2+2+1 |
| `sub_other` | ✅ | ❌ | 2+1+1 |
| `sub_period` | ✅ (другая дата ожидания) | ❌ | 2+1+1 |
| `sub_analyses_waiting` | ✅ (другая дата явки) | ❌ | 2+1+1 |
| `sub_analyses_result` | ✅ | ❌ | 2+1+1 + 3-й verdict в отдельной паре |
| `sub_dif` (S17) | ✅ | ❌ | 2+1+1 |
| `sub_final` (S17) | ✅ | ❌ | 2+1+1 |
| `sub_donor_verdict` (S15) | ❌ | ❌ | 2+1 (только positive/negative + Назад) |

**sub_analyses_result компактный layout (3 verdicta):**
```
[✅ Подходит]    [❌ Не подошла]
[🤒 Лечение]     [📅 Перенести]
[◀ Назад]
```

### Rule 7 — Header rules (уточнение к §7.6)

- Возраст + город — `28 лет  📍 Ташкент` (БЕЗ `·`, через **2 пробела**) — *это уже было в §7.6, фиксируем явно*
- ИМТ ВСЕГДА показываем — `📏 165/45 (ИМТ 16.5 +5 кг)` — формула в §7.6 ИМТ display
- Phones ОБЯЗАТЕЛЬНО на main-card header, ОТСУТСТВУЮТ на sub-card — *уже в §7.6*
- Программа на main BOLD `🎯 <b>Сурмама</b>`, на sub normal `🎯 Сурмама` — *уже в §7.6*

### Rule 8 — Track B 2 даты (без промежуточной "получила результаты")

Подтверждено: НЕ добавляем кнопку `[✅ Получила результаты лаб]`. Стадии остаются 2-датные:
1. `[✅ Сдала]` → DatePicker «когда ждём результат» → state `🧪 Результат N мая`
2. (sur+donor only) `[✅ Подходит]` 1-й врач → DatePicker «когда 2-й врач» → state `🧪 2-й врач N мая`

Никаких промежуточных «лаб → врач» этапов.

### Rule 9 — Track C = обычный трек (Mode 2 OTHER_ACTIVE удалён)

Track C («Другое») больше НЕ захватывает всю карточку как баннер. Показывается как обычная track-line рядом с A, B, D.

**Удаляется:**
- `MainCardTemplates.mode_other_active_banner`
- `_build_mode_body` ветка для `OTHER_ACTIVE`
- `CardMode.OTHER_ACTIVE` enum value (вероятно)

**Track C становится track-line** (формат идентичен A/B/D — Rule 1, 2, §7.5):

| State | Track-line |
|-------|-----------|
| Active | `🔖 <b>Другое</b> {end_date}` + «short» + blockquote |
| Closed positive (manager closed manually) | `✅ <b>Другое</b> {date}` + «short» + blockquote |
| Closed negative (cancelled) | `❌ <b>Другое</b> {date}` + «short» + blockquote |
| Empty | (нет track-line) |

**Параллелизм:** Track C может работать одновременно с A и B (никакой эксклюзивности). Manager одновременно видит коки + анализы + командировку.

**Кнопка `[🔖 Другое]`** в стандартном 8-button layout — без специального поведения.

### Rule 10 — Track B иконка/название меняется по стадии (NEW session 2026-05-04)

Track B перестаёт быть однозначно «Анализы». На карточке (кнопка + track-line) и в списке иконка + название меняются по стадии:

| Стадия | Track-line | Кнопка |
|--------|------------|--------|
| Empty (не назначена) | — | `[🧪 Анализы]` |
| Appointment scheduled (придёт сдавать) | `🧪 Анализы 12 мая` | `[🧪 Анализы]` |
| Sdala, ждём результат + вердикт врача | `🥼 1-й врач 18 мая` | `[🥼 1-й врач]` |
| Verdict treatment — в лечении | `🤒 Лечение 30 мая` | `[🤒 Лечение]` |
| Sur+donor: 1-й OK, ждём 2-го (S15) | `🥼🥼 2-й врач 22 мая` | `[🥼🥼 2-й врач]` |
| Closed positive (1-й OK, sur only) | `✅ 1-й врач 18 мая` | `[🧪 Анализы]` (для нового цикла) |
| Closed positive (2-й OK, sur+donor) | `✅ 2-й врач 22 мая` | `[🧪 Анализы]` (для нового цикла) |
| Closed negative (отказ 1-го) | `❌ 1-й врач 18 мая` | `[🧪 Анализы]` 🔴 popup `⚠️ Контакт получил отказ врача` |
| Closed negative (отказ 2-го донор-врача) | `❌ 2-й врач 22 мая` | `[🧪 Анализы]` 🔴 popup `⚠️ Контакт получил отказ донор-врача` |

**Принцип:** иконка отражает стадию воркфлоу, не категорию.

- 🧪 «Анализы» — пациентка ещё не была в клинике, manager ждёт визита.
- 🥼 «1-й врач» — пациентка сдала, manager ждёт вердикт первого врача.
- 🤒 «Лечение» — verdict_treatment, в активном лечении.
- 🥼🥼 «2-й врач» (sur+donor only) — после 1-го OK ждём решение донор-врача.

**Closed states** возвращаются к icon `❌` или `✅` + название стадии где произошло закрытие (так точнее для истории — manager видит «отказ был на 1-м враче» или «отказ донор-врача»).

**Новый цикл** (повторное открытие Track B после closed positive — например для повторных анализов через год) — кнопка `[🧪 Анализы]` со стадии 0 (новый appointment date picker).

### Затрагиваемые файлы (для S14 implementation):
- `potential/services/track_state/analysis.py::compute_track_b` — `TrackStateKind` расширить или сохранить + добавить substage-discriminator
- `potential/features/potential_pipeline/render/track_b_line.py` — branch по substage
- `potential/features/potential_pipeline/render/main_card.py::build_main_card_keyboard` — динамическая label/icon кнопки Track B
- `potential/features/potential_pipeline/templates/analysis_templates.py` — новые `🥼 1-й врач` / `🥼🥼 2-й врач` строки + popup_track_blocked_rejected variants
- `tests/potential/.../test_track_b_*.py` — параметризация по substage
- S15 + S17 design-doc'и — donor verdict track-line использует `🥼🥼` вместо `🧪`

### Rule 11 — `[📅 Перенести]` везде = LLM compound flow (NEW session 2026-05-04)

Все `[📅 Перенести]` действия унифицированы: LLM text input + DatePicker (compound flow).

**Затрагиваемые места (7):**
- sub_period — `[📅 Перенести]` на ожидание месячных
- sub_analyses_waiting — `[📅 Перенести]` на дату прихода в клинику
- sub_analyses_result — `[📅 Перенести]` на ожидание результата
- sub_treatment — `[📅 Перенести]` на конец лечения
- sub_other — `[📅 Перенести]` на конец Track C
- sub_dif (S17) — `[📅 Перенести]` на дату ДИФ
- sub_final (S17) — `[📅 Перенести]` на дату вылета
- sub_donor_verdict (S15) — `[📅 Перенести]` на ожидание 2-го врача

**Pattern:** один путь — manager пишет причину переноса + новую дату. Никаких 2-button choice'ов.

**Rationale:**
- В 90% случаев у manager есть свежий контекст (только что говорила с пациенткой)
- Полный audit trail для статистики
- Один UX везде = меньше mental load

**Event-write:** новый event с `event_type: action_extended` + новый `short_*` / `full_*` от LLM + `new_date`.

### Rule 12 — `[📅 Продлить]` везде = LLM compound flow (NEW session 2026-05-04)

Унифицировано аналогично Rule 11. Отменяет S13 sub-scope C (2-button choice `[📅 Только дата]` / `[📝 Уточнить]`).

**Затрагиваемые места (2):**
- sub_coke — `[📅 Продлить]` (новая пачка коков)
- sub_treatment — `[📅 Продлить]` (доктор продлил лечение)

**Why супердыдает S13 §C:** в session 2026-05-04 решили что Продлить тоже всегда требует LLM текста — пациентка обычно даёт контекст («доктор сказал ещё 5 дней эутирокса» / «контроль через месяц»). 2-button choice оказался over-engineering.

**Action для S14 implementation:** удалить `TreatmentProlongChoice` callback (prefix `tpc`) + `TreatmentProlongChoiceSG` 2 states + 2-button screen. Заменить прямым входом в compound flow.

### Rule 13 — Иконка переноса/продления в track-line НЕ добавляется (NEW session 2026-05-04)

Track-line показывает **current state** (текущая дата). Тот факт что дата была перенесена — НЕ отображается дополнительной иконкой (`↻` / `🔄`).

**Где manager видит контекст переноса:**
- На карточке: «short» рядом с track-line + blockquote с full text дают полный контекст. Если «short» = «перенесла на день» — это и есть индикатор.
- В списке: только current state. История невидима — manager открывает карточку для деталей.

**Rationale:** иконка `↻` загрязнит layout, не несёт количественной информации (1 vs 5 переносов), и «short» уже даёт смысл.

**Статистика по переносам** считается из `candidate_events` SQL'ом (count events с `action_extended` per contact / per category / per period).

### Rule 14 — Универсальный 3-строчный header на ВСЕХ sub-card surfaces (NEW session 2026-05-04)

Все sub-card / flow surfaces (text input / DatePicker / preconfirm / confirmation / 2-button choice если они есть) показывают **универсальный 3-строчный header**:

```
👩 {Имя Фамилия}                    ← строка 1: имя
{age} лет  📍 {city}                ← строка 2: возраст + город (двойной пробел перед 📍)
🎯 {Программа}[ N/21 день]          ← строка 3: программа + coke counter если активен/был
```

**Строка 3 — варианты:**

| Состояние | Render |
|-----------|--------|
| `program=surrogate`, коков не было | `🎯 Сурмама` |
| `program=surrogate`, активные коки day N | `🎯 Сурмама {N}/21 день` |
| `program=surrogate`, последний закрытый цикл | `🎯 Сурмама {N}/21 день` (persists per Rule 4) |
| `program=surrogate_donor`, без коков | `🎯 Сурмама + донор` |
| `program=surrogate_donor`, активные коки | `🎯 Сурмама + донор {N}/21 день` |
| `program` не задан (до выбора в Track B entry) | header 2-строчный (без строки 3) |

**Применяется на (все sub-card / flow surfaces):**
- `sub_period`, `sub_coke`, `sub_treatment`, `sub_other`
- `sub_analyses_waiting`, `sub_analyses_result`
- `sub_donor_verdict` (S15)
- `sub_dif`, `sub_final` (S17)
- LLM text input prompt (`«Введите текст…»`)
- DatePicker (`«Выбери дату»`)
- Preconfirm screens (архив, обзвон, ДИФ перенос choice — S18)
- Confirmation Yes/No screens

**Под header'ом** идёт специфический контент:
- Track-state header sub-card'и (`🌙 Ждём месячные / через 5 дней (12 мая)`)
- Промпт ввода текста / выбора даты
- Preconfirm choice кнопки
- Confirmation question + Yes/No

**Различие main-card vs sub-card / flow:**
- **Main-card** = 3-line header + блок физ. данных (📏 / 🩸 / ✂️ / 👶 / 📞) + track-lines + 8-button keyboard
- **Sub-card / flow** = ТОЛЬКО 3-line header (БЕЗ физ. данных, БЕЗ телефона) + специфический контент + кнопки

**Why:** manager в sub-card / flow знает контекст (только что нажала на main-card). Полный блок физ. данных — лишнее на маленьком экране, action-area становится короткой. Имя+возраст+город+программа достаточно чтобы не перепутать контактов.

**Replaces** существующий 2-строчный header в S14 design §6 (`👩 Маша Иванова, 28 · Ташкент / 🎯 Сурмама`) — теперь 3 строки с двойным пробелом перед 📍 и опциональным coke counter в строке 3.

**Текущие sub-card examples в design §6 нужно обновить** — все примеры (sub_period, sub_coke, sub_treatment, sub_other, sub_analyses_*) должны показывать 3-строчный header.

### Rule 15 — Финализация только 3 путями (NEW session 2026-05-04)

Контакт **выпадает из списка** ТОЛЬКО при:

| Действие | Статус | Result |
|----------|--------|--------|
| `[✅ Улетела]` (Финал success → event `flown`) | `in_program` | выпадает |
| `[↩️ В обзвон]` (manager) | `callback` | выпадает (возврат в call_bot) |
| `[🗑 В архив]` (manager) | `archived` | выпадает (move to contacts_trash) |

**Все остальные негативные события — остаются в воронке как 💤:**

| Событие | Track-line | Список |
|---------|------------|--------|
| Отказ 1-го врача | B `❌ 🥼` | 💤 если все треки закрыты, иначе active group |
| Отказ донор-врача | B `❌ 🥼🥼` | 💤 / active group |
| Лечение провалено | B `❌ 🤒` | 💤 / active group |
| Не пришла на анализы | B `❌ 🥼` | 💤 / active group |
| Прекратила коки | A `❌ 💊` | 💤 / active group |
| Отменили период | A `❌ 🌙` | 💤 / active group |
| Отменила «Другое» | C `❌ 🔖` | 💤 / active group |
| **Не уколола ДИФ** (S17 RESOLVED) | D `❌ 💉` | 💤 / active group |
| **Не улетела** (S17 RESOLVED) | D `❌ 🎉` | 💤 / active group |

**Эффект на code:**
- `dif_skipped` event — status НЕ меняется. Раньше open question — теперь RESOLVED.
- `not_flown` event — status НЕ меняется. Раньше план был `status='not_joined'` — теперь отменяется.
- `status='not_joined'` enum value практически не используется — можно убрать из enum после S17 (или оставить для legacy compat с историческими контактами что финализированы старым `not_joined_program` event'ом).

**Why:** дать manager шанс re-engage (новый цикл коков / анализов / etc) после неудачи. Финализация = manager-driven решение, не automatic side-effect отказа.

### Rule 16 — Track-line порядок на карточке: фиксированный A → B → C → D (NEW session 2026-05-04)

На главной карточке (main-card) когда у контакта несколько активных треков параллельно, порядок track-lines всегда **фиксированный A → B → C → D**, независимо от того какой трек определил группу контакта в списке.

**Пример (Юлдуз: Коки A + ДИФ D):**

```
👩 Юлдуз Ахмедова
28 лет  📍 Ташкент
📏 165/55 (ИМТ 20.2)
🩸 III(+)  ✂️ 2  👶 1
📞+998 90 123-45-67⭐💬📱
🎯 Сурмама 19/21

💊 Коки 25 мая                   ← Track A первый
💉 ДИФ 28 мая                    ← Track D второй

[кнопки...]
```

**Asymmetry vs list** (S19 §3.7): в списке порядок ↳ строк по приоритету (главный трек первым), а на карточке всегда A → B → C → D.

**Why difference:**
- **Card** = detail view; manager уже открыла контакт; предсказуемый порядок (всегда коки сверху, лечение под ними, др. ниже, финал в конце) помогает быстро найти нужное
- **List** = триаж surface; manager сканирует, главный трек на виду объясняет «почему контакт здесь»

### Mode banners — ВСЕ УДАЛЕНЫ (итог §7.7)

После Rule 1 + Rule 9 + S14 решений:

| Mode | Status |
|------|--------|
| Mode 2 OTHER_ACTIVE | DELETED (Rule 9) |
| Mode 3 REJECTED | DELETED (Rule 1) |
| Mode 4 IN_PROGRAM | DELETED (S14 §7.6) |
| Mode 5 NOT_JOINED | DELETED (S14, заменён `❌ Финал` track-line через S17) |

**Карточка ВСЕГДА Normal mode — единая структура: header + track-lines (A/B/C/D) + 8-button keyboard.** `compute_card_mode` упрощается до constant `Normal` (или удаляется полностью).

## 8. Workflow to implementation

1. This design-doc commits.
2. `/clear` for a new session.
3. New session: `superpowers:writing-plans` → `docs/plans/2026-05-02-phase-s14.md` per `development-plan.md §3.1` + `§2.1` / `§2.2` skill review (read all 12 skills, check plan against each).
4. Implementation in main context (no subagents per §3.1).
5. Post-work cycle per §3.2: `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` (subagents) → `/commit` → `/progress`.
6. Spec updates per `development-plan.md §1.1`:
   - `docs/potential/main-card.md`
   - `docs/potential/architecture.md §17 / §20`
   - `docs/potential/llm-normalization.md`
   - any `docs/potential/list-history.md` references (if file exists)
   - `CLAUDE.md` per-phase done bullet
   - `PROGRESS.md` entry
   - `.claude/rules/development-plan.md` — move S14 from PENDING to DONE
