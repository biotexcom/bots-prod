# Phase S16 — Design Spec (INITIAL): Финализация — ДИФ + Улетела

**Status:** Initial draft (UI layouts / texts / colors / business edge cases TBD in follow-up session)
**Authoritative source:** this document; `.claude/rules/development-plan.md` references it.
**Author:** session 2026-05-03.
**Implementation plan:** `docs/plans/2026-05-03-phase-s16.md` (to be written after design complete + `/clear`).
**Sequencing:** depends on S15 (program_type, 2nd doctor verdict) AND S14 (3-line layout, button colors, Variant C dates). Recommended order: **S14 → S15 → S16 → S17 → S18**.

## 0. Why this phase exists

Current finalization workflow uses two coarse-grained buttons:
- `[💉 Попала в программу]` → event `joined_program` → status='in_program' (Mode 4 banner)
- `[🏁 Не пошла в программу]` → event `not_joined_program` → status='not_joined' (Mode 5 banner)

Reality has TWO real-world events between «doctor approved» and «started program»:
1. **ДИФ injection (Дифферелин)** — only for сурмама-only path. Happens ≥17th day of КОК cycle. Manager needs to track if injection was given, missed, or rescheduled.
2. **Flight to Kyiv (Украина) for IVF procedure** — happens after ДИФ (сурмама-only) OR after 2nd doctor's approval (сурмама + донор). Manager needs to track if girl flew, didn't fly, or rescheduled.

The new flow models both as separate state transitions with their own UI/events.

## 1. Triggers — when buttons become active

| Path | Button | Becomes 🔵 (clickable) when ALL true |
|---|---|---|
| Сурмама only | `[💉 ДИФ]` | 1-й врач verdict='ok' AND coke_day ≥ 17 |
| Сурмама only | `[🎉 Финал]` | dif_injected event exists (ДИФ uколота) |
| Сурмама + донор | `[🎉 Финал]` | 1-й врач verdict='ok' AND 2-й врач verdict='ok' AND coke_day ≥ 17 |

**Important:** [💉 ДИФ] and [🎉 Финал] DO NOT coexist on the same card. After Уколола → ДИФ button disappears, Финал button appears. Сурмама + донор path skips ДИФ entirely.

**Coke parallelism:** анализы + лечение + коки могут проходить ПАРАЛЛЕЛЬНО. The `coke_day ≥ 17` check looks at the LATEST active coke cycle's day count.

**Popup for 🔴 button** (static text, both ДИФ and Финал):
```
⚠️ Жди до 17-го дня коков
```

## 2. State machine

### Сурмама only path

```
analysis_result(verdict='ok') + coke_active in parallel
    ↓ (coke_day reaches 17)
[💉 ДИФ] becomes 🔵
    ↓ tap
sub_dif renders: 4 buttons
    ├── [✅ Уколола] → event `dif_injected(date)` → state: DIF_DONE
    │       ↓
    │   Main card: [💉 ДИФ] disappears, [🎉 Финал] appears 🔵
    │       ↓ tap
    │   sub_final renders: 4 buttons
    │       ├── [✅ Улетела] → event `flown(date)` → status='in_program' → finalized
    │       ├── [📅 Перенести] → 2-button choice (date-only / clarify)
    │       └── [❌ Не улетела] → LLM text input → event `not_flown(short_*, full_*)`
    │           → status='not_joined' → finalized
    ├── [📅 Перенести] → 2-button choice → event `dif_rescheduled(new_date)`
    └── [❌ Не уколола] → LLM text input → event `dif_skipped(short_*, full_*)`
        → state: DIF_SKIPPED → status=??? (open question)
```

### Сурмама + донор path (no ДИФ — donor doctor verdict replaces it)

```
analysis_result(verdict='ok') + analysis_donor_result(verdict='ok') + coke_active in parallel
    ↓ (coke_day reaches 17)
[🎉 Финал] becomes 🔵
    ↓ tap
sub_final renders: 4 buttons (SAME as сурмама only sub_final)
    ├── [✅ Улетела] → event `flown(date)` → status='in_program' → finalized
    ├── [📅 Перенести] → 2-button choice
    └── [❌ Не улетела] → LLM text input → event `not_flown` → status='not_joined' → finalized
```

## 3. New events (extend `EventType` enum)

| Event type | Path | Payload | Effect on contact |
|---|---|---|---|
| `dif_injected` | сурмама only | `{date: ISO date}` | sets state: DIF_DONE; enables Финал; auto-stops coke |
| `dif_skipped` | сурмама only | `{short_ru, short_uz, full_ru, full_uz, original_lang, normalized_by_llm}` | **status НЕ меняется** — контакт остаётся в воронке как 💤 (per session 2026-05-04 RESOLVED) |
| `dif_rescheduled` | сурмама only | `{new_date, optional short_*/full_*}` | shifts DIF expected date |
| `flown` | both | `{date}` | sets status='in_program' (REPLACES `joined_program`); auto-stops coke |
| `not_flown` | both | `{short_*/full_*}` | **status НЕ меняется** — контакт остаётся в воронке как 💤 (per session 2026-05-04 RESOLVED) |
| `flight_rescheduled` | both | `{new_date, optional short_*/full_*}` | shifts flight expected date |

**Финализация (выпадение из списка) — ТОЛЬКО 3 пути (RESOLVED session 2026-05-04):**

| Action | Status | Result |
|--------|--------|--------|
| `flown` (Улетела ✅) | `in_program` | выпадает из списка |
| `[↩️ В обзвон]` (manager) | `callback` | выпадает (возврат в call_bot) |
| `[🗑 В архив]` (manager) | `archived` | выпадает (move to contacts_trash) |

Все остальные негативные события (включая `dif_skipped`, `not_flown`, отказ врача, прекратила коки и т.д.) — **остаются в воронке как 💤** с маркером `❌ {icon} {date}` на последнем закрытом треке. Manager может re-engage (новый цикл анализов / коков / etc) или явно финализировать через `[↩️ В обзвон]` / `[🗑 В архив]`.

**`status='not_joined'` enum value НЕ используется** — можно убрать из enum'а после миграции (или оставить для legacy compat).

**Backward compatibility:** old `joined_program` / `not_joined_program` events stay in DB. Track-state fold treats them as semantically equivalent to `flown` / `not_flown`. Only NEW events use `flown` / `not_flown`. Старые `not_joined_program` events продолжают финализировать (для исторических контактов) — не миграция, а graceful read.

## 4. Reuse from S13 — Перенести 2-button choice

Both `[📅 Перенести]` in sub_dif AND `[📅 Перенести]` in sub_final reuse the EXACT pattern from `treatment_prolong_choice` (S13 sub-scope C):

```
Выбери как продлить:
[📅 Только дата]    [📝 Уточнить]
[◀ Назад]
```

- `[📅 Только дата]` → DatePicker only, no LLM call. Reuses last context (or empty).
- `[📝 Уточнить]` → LLM text input + DatePicker. Both stages.

Implementation: extend `treatment_prolong_choice.py` pattern OR factor out into a generic helper `reschedule_choice_router(state, save_handler)`. Decide during implementation.

## 4.7 Files to delete in S17 implementation

After S17 retires Mode 4 + Mode 5 banners, the following files become dead code and MUST be deleted in the same commit:

- `potential/features/potential_pipeline/handlers/finale/sub_finale.py` — old sub_finale (legacy `[💉 Попала в программу]` / `[🏁 Не пошла в программу]` buttons). Replaced by new `sub_dif.py` + `sub_final.py` (S17 §3.3).
- `potential/features/potential_pipeline/handlers/finale/joined_handler.py` — REWRITE per S17 (no longer renders Mode 4 banner; navigates to list directly after `[✅ Улетела]` event writes `flown` + `status='in_program'`).
- `potential/features/potential_pipeline/handlers/finale/not_joined_flow.py` — DELETE if entirely superseded by `[❌ Не улетела]` flow in `sub_final`. Note: existing `not_joined_program` events stay in DB (immutable), but no new writes via this flow.
- `potential/features/potential_pipeline/templates/finale_not_joined.py` — DELETE (templates obsolete).
- `potential/features/potential_pipeline/render/sub_finale.py` — DELETE (render obsolete).
- `potential/features/potential_pipeline/templates/main_card.py::mode_in_program_banner` and `mode_not_joined_banner` — DELETE (Mode 4/5 banners gone per S14 §7.6 + S17).

Cross-reference: S14 §7.6 «Sub_finale parked» note is superseded by this §4.7 — sub_finale is no longer parked, it's deleted.

## 5. Mode 4 + Mode 5 retired

S17 supersedes the «Mode 4 deletion» decision from S14:
- S14 deleted Mode 4 IN_PROGRAM banner (`💉 В программе с ...`)
- S17 also deletes Mode 5 NOT_JOINED banner from main card surface
- Both replaced by sub_dif → sub_final flow

The `[🎉 Финал]` button on main card (which currently opens sub_finale with `[💉 Попала]` / `[🏁 Не пошла]`) gets entirely new semantics:
- Сурмама only + DIF not injected yet → Финал NOT shown, ДИФ shown instead
- Сурмама only + DIF injected → Финал → sub_final
- Сурмама + донор → Финал → sub_final

The current `[🎉 Финал]` slot in main card keyboard becomes a toggle:
- `[💉 ДИФ]` (сурмама only, before injection)
- `[🎉 Финал]` (after injection OR сур+донор path)

## 6. Resolved decisions (post-design-session 2026-05-03)

### 6.1 4-category model (replaces Mode 2 banner exclusivity)

After S17, the main card supports up to **4 parallel category track-lines**:

| Category | Tracks |
|----------|--------|
| **A** Period / Coke | Track A (existing) |
| **B** Analyses / Treatment | Track B (existing) + S15 WAITING_DONOR_VERDICT |
| **C** Other (Другое) | Track C (existing — but **Mode 2 banner DELETED** — Track C now displays parallel with A/B/D, no longer hides them) |
| **D** ДИФ / Финал | NEW — replaces Mode 4/5 |

All 4 may show simultaneously on a card (e.g. closed period + active treatment + scheduled flight).

### 6.2 Track C blocking — strict assignment rule

`[🔖 Другое]` button color logic:

| Condition | Color | On tap |
|-----------|-------|--------|
| Track A active OR Track B active | 🔴 | popup `⚠️ Сначала закрой текущие действия` |
| Track D ever touched (any tap in sub_dif or sub_final) | 🔴 **forever** | popup `⚠️ Уже на этапе ДИФ/Финал` |
| All A/B closed AND Track D never touched AND no active Track C | 🔵 | open `[🔖 Другое]` flow |
| Track C currently active | 🟢 | open sub_other |

**Display vs assignment:** Track C track-lines (active + closed-with-blockquote) stay visible alongside A/B/D regardless of button color.

### 6.3 Track D button transitions

`[🎉 Финал]` slot in keyboard contains:

| Path | Before any DIF/Финал event | After `dif_injected` event |
|------|----------------------------|----------------------------|
| Сурмама only | `[💉 ДИФ]` | `[🎉 Финал]` (replaces ДИФ slot) |
| Сурмама + донор | `[🎉 Финал]` | (no transition — same button throughout) |

`[💉 ДИФ]` and `[🎉 Финал]` NEVER coexist on the same card.

### 6.4 Auto-close coke (in same transaction as the action event)

| Action | Auto-write `coke_stopped` event | Side effect |
|--------|-------------------------------|-------------|
| `[✅ Уколола ДИФ]` (sur only) | `coke_stopped(reason='dif_injected', date=today)` | — |
| `[✅ Улетела]` (sur+donor) | `coke_stopped(reason='flown', date=today)` | + sets `status='in_program'` |
| `[✅ Улетела]` (sur only) | not needed (coke already stopped on Уколола) | + sets `status='in_program'` |
| `[❌ Не уколола]` / `[❌ Не улетела]` / `[📅 Перенести]` | NOT auto-stop | — |

When auto-stop happens, sub_coke is no longer accessible (coke is closed).

### 6.5 Manager-close coke flow (`[❌ Прекратила]` in sub_coke)

Becomes **compound flow** (LLM + date) instead of LLM-only:

- Stage 1: LLM text input (`«Введите текст…»` per S13 §E unified prompt)
- Stage 2: DatePicker (`«Выбери дату»` per S13 §E)
- SAVE: writes `coke_stopped(date, short_*, full_*)`

`[✅ Допила курс]` stays as-is (just DatePicker, no LLM — день закрытия точно известен).

### 6.6 Negative actions don't finalize

`[❌ Не уколола]` and `[❌ Не улетела]` ONLY record events with LLM reason. They do NOT change `contacts.status`. Contact stays active. Manager finalizes via existing main-card buttons (`[↩️ В обзвон]` or `[🗑 В архив]`).

The `[💉 ДИФ]` (or `[🎉 Финал]`) button stays in keyboard after a negative action — manager can retry.

Per S14 §2.7 button color rule, button stays 🔵 (clickable) — there's no «retry-only» state.

### 6.7 Track D track-line formats (4 patterns)

ДО первого действия в категории D — track-line отсутствует.

| State (after event) | Format | Example |
|---|---|---|
| `dif_rescheduled` / `flight_rescheduled` без LLM | 2-line | `💉 ДИФ запланирован`<br>`до 15 мая (через 8 дней)` |
| `dif_rescheduled` / `flight_rescheduled` с LLM | 3-line + blockquote (S14 §2 pattern) | `💉 ДИФ запланирован`<br>`«ждём анализы крови»`<br>`до 15 мая (через 8 дней)`<br>`<blockquote>врач попросил пересдать кровь до укола, не успели до завтра</blockquote>` |
| `dif_skipped` / `not_flown` (всегда с LLM) | 3-line + blockquote | `❌ Не уколола ДИФ`<br>`«передумала»`<br>`2 дня назад (5 мая)`<br>`<blockquote>передумала после разговора с врачом — боится побочных эффектов</blockquote>` |
| `dif_injected` (positive) | 2-line (closed positive per S14) | `✅ ДИФ уколота`<br>`2 дня назад (5 мая)` |
| `flown` (positive) | контакт пропадает из списка (`status='in_program'`); карточка не доступна | — |

Icon rule per S14 §1.1:
- `💉` / `✈️` for forward-looking active states (запланирован)
- `❌` / `✅` for closed states (no domain icon prefix)

### 6.8 Sub_dif and sub_final layouts

Both sub-cards: minimal header (icon + name) + 4 buttons. Per user rule «sub-card text = main card text», but for Track D the sub-card shows just the action label (no track-line context):

**sub_dif** (sur only):
```
👩 Маша Иванова, 28 · Ташкент
🎯 Сурмама

💉 ДИФ

[✅ Уколола]
[📅 Перенести]
[❌ Не уколола]
[◀ Назад]
```

**sub_final** (both paths):
```
👩 Маша Иванова, 28 · Ташкент
🎯 Сурмама + донор

🎉 Финал

[✅ Улетела]
[📅 Перенести]
[❌ Не улетела]
[◀ Назад]
```

Если перед открытием был `dif_rescheduled` или `flight_rescheduled` — main card track-line show date, и sub-card повторяет track-line (per rule «sub-card text = main card text» — see S14 §2.5 sub-card layout rule). For non-trivial states the rule applies — for clean «open sub-card» entry (no events yet) just show action title.

### 6.9 Перенести — 2-button choice (reuse S13 treatment_prolong_choice)

After tapping `[📅 Перенести]` in sub_dif or sub_final → reuse exact pattern from S13:

```
[📅 Только дата]    [📝 Уточнить]
[◀ Назад]
```

- `[📅 Только дата]` → DatePicker only, no LLM. Writes `*_rescheduled(new_date)`. Track-line becomes 2-line variant.
- `[📝 Уточнить]` → compound flow (LLM text → DatePicker). Writes `*_rescheduled(new_date, short_*, full_*)`. Track-line becomes 3-line + blockquote variant.

### 6.10 Triggers — final summary

| Button | Becomes 🔵 |
|--------|-----------|
| `[💉 ДИФ]` (sur only) | `analysis_result(verdict='ok')` AND `coke_day ≥ 17` |
| `[🎉 Финал]` (sur+donor) | `analysis_result(verdict='ok')` AND `analysis_donor_result(verdict='ok')` AND `coke_day ≥ 17` |
| `[🎉 Финал]` (sur only after `dif_injected`) | always 🔵 (replaces ДИФ slot once `dif_injected` event exists) |

Static popup for 🔴 ДИФ / Финал button: `⚠️ Жди до 17-го дня коков`.

### 6.11 Texts — universal (S13 §E)

- LLM text input prompt: `«Введите текст…»` (`FlowPrompts.text_input()`)
- DatePicker prompt: `«Выбери дату»` (`FlowPrompts.date_picker()`)

No new prompt strings introduced by S17.

## 6.12 Y-FORMAT FINAL — universal date / track-line simplification

**Decided 2026-05-03.** All §6.7 Track D track-line formats simplify under S14 §7.5 Y-FORMAT FINAL universal pattern:

```
{icon} {action} / {date}
```

For states with LLM context: 3-line + blockquote.

### Final Track D track-line catalog

| State | Y-format |
|-------|----------|
| DIF planned via `[📅 Перенести]` без LLM | `💉 ДИФ / 15 мая` |
| DIF planned via `[📅 Перенести]` с LLM | `💉 ДИФ / «short» / 15 мая` + blockquote |
| DIF done via `[✅ Уколола]` | `✅ ДИФ / 5 мая` |
| DIF skipped via `[❌ Не уколола]` | `❌ ДИФ / «short» / 5 мая` + blockquote |
| Flight planned via `[📅 Перенести]` без LLM | `✈️ Улёт / 15 мая` |
| Flight planned via `[📅 Перенести]` с LLM | `✈️ Улёт / «short» / 15 мая` + blockquote |
| Flight done via `[✅ Улетела]` | контакт пропадает (status='in_program'); карточка не доступна |
| Flight skipped via `[❌ Не улетела]` | `❌ Улёт / «short» / 5 мая` + blockquote |

### Coke counter в шапке (introduces in S17, propagated to S14)

```
👩 Маша Иванова, 28 · Ташкент
🎯 Сурмама · 5/21 день         ← coke counter inline with program line
```

If no `program_type` set: `🎯 5/21 день` (just counter). Track-line `💊 Коки / 25 мая` shows ONLY end date (counter not duplicated).

### 4-category model — Mode 2 banner DELETED, Mode 5 DELETED

All 4 category track-lines display in parallel (no Mode 2 banner exclusivity from S14 OLD design). Mode 4 IN_PROGRAM and Mode 5 NOT_JOINED both deleted (S14 + S17 supersede). After `[✅ Улетела]` contact disappears from list directly.

### Texts — all from S13 §E unified prompt

- DatePicker: `«Выбери дату»` (`FlowPrompts.date_picker()`)
- LLM input: `«Введите текст…»` (`FlowPrompts.text_input()`)

No new prompt strings introduced. Перенести 2-button choice (`[📅 Только дата]` / `[📝 Уточнить]`) labels reused from S13 treatment_prolong_choice.

### Sub-card layouts — minimal per S14 §2.5 rule

Sub-card text mirrors main-card track-line per S14 §2.5 sub-card layout rule («sub-card text = main card text»). For sub_dif and sub_final the entry-point shows just action title; after rescheduling the track-line format applies.

## 6.13 FINAL CARD LAYOUT v2 — see S14 §7.6

**Decided 2026-05-03 (session 2).** All S17 card layouts, button colors, popup texts, and Track D state machine now follow the comprehensive specification in `docs/plans/2026-05-02-phase-s14-design.md` §7.6 (FINAL CARD LAYOUT v2). That section is the AUTHORITATIVE source.

S17-specific rules preserved:
- ДИФ / Финал button transitions: `[💉 ДИФ]` ↔ `[🎉 Финал]` (sur only after `[✅ Уколола]`); always `[🎉 Финал]` for sur+donor.
- Track D states: NEVER_TOUCHED / RESCHEDULED / INJECTED / SKIPPED / FLOWN / NOT_FLOWN.
- `[❌ Не уколола]` and `[❌ Не улетела]` are RESETS — clear D-blocks, all categories return to normal logic.
- Auto-close coke triggers: `[✅ Уколола ДИФ]` (sur only), `[✅ Улетела]` (sur+donor).
- Manager-close coke (`[❌ Прекратила]`) becomes compound flow LLM + DatePicker.
- Negative actions ([❌ Не уколола] / [❌ Не улетела]) do NOT finalize contact.

Track D track-line formats follow universal pattern from S14 §7.6:
- `💉 <b>ДИФ</b> {date}` + optional «short» + optional blockquote
- `✈️ <b>Улёт</b> {date}` + optional «short» + optional blockquote
- `❌ <b>ДИФ</b> {date}` + «short» + blockquote (skipped)
- `❌ <b>Улёт</b> {date}` + «short» + blockquote (not_flown)
- `✅ <b>ДИФ</b> {date}` (injected)
- After Улетела — контакт пропадает, нет track-line

## 7. Remaining open question

1. **17-й день коков НЕ наступил, а коки уже закрылись** (например `[❌ Прекратила]` → Track A CLOSED_NEGATIVE). Что с `[💉 ДИФ]` button? Кнопка навсегда красная (не достичь 17 уже невозможно)? Или скрывается?

   *Tentative answer:* кнопка остаётся 🔴 forever (consistent с правилом «condition not met = red»). Но visually это плохой UX — manager видит вечно красную кнопку без шанса нажать. Альтернатива — скрыть кнопку из keyboard когда coke closed before 17. Решить во время implementation после консультации с user.

## 8. Pre-mortem (initial — extend during follow-up)

| ID | Risk | Mitigation |
|---|---|---|
| **PM-S16-1** | Existing `joined_program` / `not_joined_program` events in production DB break new fold logic | Treat them as semantic equivalents in `compute_track_b` / `compute_finality`. Do NOT migrate data. Test with realistic snapshot. |
| **PM-S16-2** | Manager taps `[💉 ДИФ]` but coke cycle was paused/restarted — `coke_day` semantics unclear | Define «coke_day» as days since latest `coke_started` event. If coke was prematurely closed, count from new active coke event. |
| **PM-S16-3** | `[❌ Не уколола]` and `[❌ Не улетела]` both deal with «фейл» — semantically different but UX-similar | Distinct event types (`dif_skipped` vs `not_flown`) — different DB rows for analytics. |
| **PM-S16-4** | Race: trainee taps `[✅ Уколола]` twice fast → 2 dif_injected events written | DB-level partial unique index `idx_unique_dif_per_contact` on `(contact_id, event_type='dif_injected')`. Existing CallbackAnswerMiddleware + ThrottleMiddleware help in 1s window. |
| **PM-S16-5** | Old test fixtures rely on `joined_program` event semantics — break after rename | Keep `joined_program` / `not_joined_program` write paths active during S17 transition. Tests can opt into new event names progressively. Add deprecation note. |

## 9. Workflow

**Phase 1 — design completion:**
1. This initial design-doc commits.
2. Follow-up session: walk through UI layouts (sub_dif + sub_final + main-card track-line for new wait states) per S14 standardization patterns.
3. Resolve 7 open business questions (§6).
4. Refine system prompts / popups / button text.
5. Update this design-doc with final decisions.

**Phase 2 — implementation:**
6. After complete design — `/clear`, write implementation plan via `superpowers:writing-plans`.
7. Plan goes to `docs/plans/2026-05-03-phase-s16.md`.
8. Execute in main context (no subagents per §3.1).
9. Post-work cycle per `development-plan.md §3.2`.

**Spec updates after implementation (per rule 1.1):**
- `docs/potential/main-card.md` — replace Mode 4/5 sections with ДИФ + Улетела flow
- `docs/potential/architecture.md` — new event types + state machine extension
- `docs/potential/llm-normalization.md` — `dif_skipped` + `not_flown` use existing flows (no new prompts needed)
- `CLAUDE.md` — append "S17 DONE" bullet
