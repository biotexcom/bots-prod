# Phase S13 — Main Card Full-Text Rendering + Compound-Flow Nav Fix + Legacy Cleanup

**Status:** DESIGN (brainstorming output, 2026-05-01). Implementation plan to follow.

**Type:** UX-driven feature phase. Closes 4 distinct UAT findings from S12 work-cycle:
1. Trainee's full LLM-text invisible on main card and sub-cards (only date shows).
2. After compound-flow SAVE, trainee returns to sub-card instead of main card.
3. `[📅 Продлить]` forces text input even when trainee just wants to extend the date.
4. Legacy redundant payload keys (`reason_*`, `description_*`, `doctor_note_*`, `added_description_*`) double the event-write payload size with no readers using them anymore.

---

## 1. Goal

Trainee writes a 200-character treatment note, and **immediately sees the full text she just wrote on the main card** — without opening `[📜 История]` or drilling into a sub-card. After compound-flow SAVE, she lands on the main card with all updated context, not back on the editing sub-card. When she just wants to extend a date, she taps a single button and goes straight to the calendar. When LLM fails, she sees a clear error message scoped to the failure category instead of a stuck loading state.

---

## 2. Scope summary

| Sub-scope | What changes for trainee | Effort |
|---|---|---|
| **A. Full-text rendering on main card + sub-cards** | `«short»` (≤20 char) in track-line + `<blockquote expandable>` for `full_*` text. Both main card and 7 sub-cards with LLM text. | ~6h TDD |
| **B. Compound-flow SAVE → main card** | After successful SAVE in `treatment_prolong` / `verdict_treatment` / `track_c_other_end_date`: render main card. CANCEL stays on sub-card. | ~1.5h |
| **C. `[📅 Продлить]` 2-button picker** | After tap, show `[📅 Только дата]` / `[📝 Уточнить]` choice instead of forcing text input. Closes T10 from S12. | ~2h |
| **D. LLM error 3-category UX** | On LLM failure, render source surface with one of three error banners; remove FSM `waiting_manual` / `waiting_manual_confirm` states (4 → 2). | ~3h |
| **E. Unified text-input prompt** | Replace 9 per-operation prompts with single `Введите текст...` / `Matnni kiriting...`. | ~1h |
| **F. Legacy payload-key cleanup** | Remove 8 redundant `reason_*` / `description_*` / `doctor_note_*` / `added_description_*` keys from event writes; remove `@deprecated` aliases on `NormalizedResult`. | ~4h |

Total estimated effort: ~17.5h focused work (+ post-work cycle: lint / test-quality / audit / review-pr / commit / progress).

---

## 3. Visual design — main card

### 3.1 Track-line: `«short»` in quotes

Every active state with LLM-text shows `short_ru` (or `short_uz`) in `«»` quotes after the track emoji:

| Mode + state | Before S13 | After S13 |
|---|---|---|
| 🤒 Treatment active | `🤒 Лечится до 14.06` | `🤒 «Хламидиоз» · ещё 14 дней — до 14 июня` |
| 🔖 Track C active | `🔖 До 30.04` | `🔖 «Кредит закрыть» · до 30 апреля (8 дней)` |
| 🌙 Period cancelled (closed) | `🌙 Ждали месячные · «зашли...» отменили 18.04` | `🌙 Ждали месячные · «зашли»` / `отменили 18 апреля` |
| 💊 Coke stopped (closed) | `💊 Коки · «побочки...» перестала 20.04` | `💊 Коки · «побочки»` / `перестала на 5-й день, 20 апреля` |
| 🧪 Analyses no-show (closed) | `🧪 Анализы · «забыла...» не пришла 21.04` | `🧪 Анализы · «забыла»` / `не пришла 21 апреля` |
| 🤒 Treatment cancelled (closed) | `🤒 Лечение · «не пришла...» не лечилась 25.04` | `🤒 Лечение · «не пришла»` / `не лечилась 25 апреля` |
| 🔖 Track C cancelled (closed) | `🔖 Кредит · отменено 22.04` | `🔖 «Кредит закрыть» · отменено` / `22 апреля` |

**Rules:**
- `short_*` is supplied by LLM (≤20 chars, semantically meaningful — never mid-word truncation).
- If `short_*` is empty (LLM failure path — never happens after S13 because that path returns error instead of saving) → render falls back to generic track name (`🤒 Лечение`).
- Date format: full Russian month name (`21 апреля`), relative time in parens for active states (`через 3 дня`, `ещё 14 дней`).
- HTML-escape `short_*` at embedding boundary (already done; XSS-safe).

### 3.2 Expandable `Подробнее... ▾`

After every track-line that has `full_*` text, emit `<blockquote expandable>{full_ru}</blockquote>` with the trigger label `Подробнее... ▾`. Native Telegram accordion — taps expand/collapse locally without `editMessage`.

```
> 🤒 «Хламидиоз»
> ещё 14 дней — до 14 июня
> Подробнее... ▾
```

Expanded:
```
> 🤒 «Хламидиоз»
> ещё 14 дней — до 14 июня
> Хламидиоз. Антибиотики азитромицин + доксициклин 14 дней. Контроль через 2 недели. Если PCR отрицательный — закрываем, если положительный — повторный курс.
```

**Wrapping rule:** No manual `\n` inside `full_*`. Telegram word-wrap handles the smallest screen (iPhone SE — 32 chars/line). Embed text as-is from `payload.full_ru`.

### 3.3 Mode 3 / Mode 4 / Mode 5 banners

**Mode 3 (`🔴 Не подходит`):**
```
> 🔴 Не подходит · «Бесплодие 2 ст.»
> 21 апреля
> Подробнее... ▾
```

**Mode 4 (`💉 В программе`):** No `«short»` / `Подробнее ▾` (no LLM text on `joined_program` — single-click event).
```
> 💉 В программе · с 25 апреля
```
Verified by code: `mark_joined_program` writes `status='in_program'`, list query filters `status IN ('hot','warm')` → contact disappears from trainee's list. Mode 4 card is virtually unreachable in normal flow (only via cross-contact history or admin).

**Mode 5 (`🏁 Не пошла в программу`):**
```
> 🏁 Не пошла в программу · «Передумала»
> 18 апреля
> Подробнее... ▾
```
Mode 5 contact stays in list (`status='hot'`) — trainee can return to obzvon via `[↩️ В обзвон]`.

### 3.4 Empty / fresh card

No change from existing S12 spec — italic placeholder lines:
```
> 🌙 <i>Цикл/Коки — не назначено</i>

> 🧪 <i>Анализы — не назначено</i>
```

---

## 4. Visual design — sub-cards

Same `«short»` + `Подробнее ▾` treatment for sub-cards with LLM text. **Uniform rule:** if state has `short_*`/`full_*` → show. If not → don't.

### 4.1 Sub-cards WITH new treatment

| Sub-card | Source event |
|---|---|
| 🤒 Лечение active | `action_scheduled` (verdict_treatment) or `action_extended` (prolong) |
| 🔖 Track C active | `save_waiting_other` |
| 🌙 Ждали месячные · отменили (closed) | `action_cancelled(period_cancelled)` |
| 💊 Коки · перестала (closed) | `action_cancelled(stopped_coke)` |
| 🧪 Анализы · не пришла (closed) | `action_cancelled(no_show)` |
| 🤒 Лечение · не лечилась (closed) | `action_cancelled(not_treated)` |
| 🔖 Track C · отменено (closed) | `action_cancelled(other)` |

### 4.2 Sub-cards UNCHANGED (no LLM text)

- 🌙 Ждём месячные active (date only)
- 💊 Коки active (`день N из 21`)
- 🧪 Анализы назначены (date only)
- 🧪 Анализы сданы, ждём результат (no text)
- 🧪 Пересдача (date only)
- ✅ Анализы всё ок closed (no text)
- ✅ Лечение вылечилась closed (no text)

---

## 5. Compound-flow nav fix

After successful SAVE in any compound 2-stage flow, render **main card** instead of source sub-card. CANCEL stays on sub-card.

| Flow | Stage 2 SAVE → renders | Stage 2 CANCEL → renders |
|---|---|---|
| `treatment_prolong` (compound path with `[📝 Уточнить]`) | Main card | Sub-treatment |
| `verdict_treatment` | Main card (already correct, verify) | Sub-analyses-result |
| `track_c_other_end_date` (initial Track C save) | Main card | Main card (Track C entry exception per other-flow.md) |

**Rule:** SAVE → main card. CANCEL → return to flow source.

---

## 6. `[📅 Продлить]` 2-button picker (closes T10 from S12)

**Trigger:** trainee on sub-treatment card taps `[📅 Продлить]`.

**Intermediate screen:**
```
👩 Мухаббатхон А., 27

🤒 «Хламидиоз»
ещё 14 дней — до 14 июня
Подробнее... ▾

[📅 Только дата]   [📝 Уточнить]
[◀ Назад]
```

| Button | Path |
|---|---|
| `[📅 Только дата]` | DatePicker → save `action_extended` event with **same** `short_*`/`full_*` from previous treatment event (just extends the chain with new `end_date`). |
| `[📝 Уточнить]` | Text input → confirm → DatePicker → save `action_extended` with **new** `short_*`/`full_*` text. `compute_track_b` concatenates old + new via `\n+ ` separator (existing behavior). |
| `[◀ Назад]` | Return to sub-treatment card. |

**Bilingual:**
- RU: `📅 Только дата` / `📝 Уточнить` / `◀ Назад`
- UZ: `📅 Faqat sana` / `📝 Aniqlashtirish` / `◀ Orqaga`

**Why:** ~70% of treatment prolongations are "same protocol, just need 7 more days" — forcing text input creates noise events with content like "ничего не изменилось". Splitting the path keeps the event chain semantic.

---

## 7. Unified text-input flow

### 7.1 Generic flow (every text-input operation)

| Step | Bot action | User action |
|---|---|---|
| 1. Trigger | Trainee taps button requiring text | — |
| 2. Prompt | Edit main message to `Введите текст...` + `[✗ Отменить]` button | — |
| 3. Input | Show loading: `⏳ Обрабатываю...` | Trainee sends text message |
| 4. LLM call | Anthropic Claude Sonnet 4.6 returns `short_*` + `full_*` | — |
| 5. Confirm | Show: `«short»` + Подробнее ▾ + `[✅ Сохранить] [✏️ Редактировать] [✗ Отменить]` | — |
| 6. Action | SAVE → step 7 (compound) or step 8 (simple). EDIT → step 2. CANCEL → return to source. | Trainee taps button |
| 7. Calendar (compound only) | Show DatePicker + `[✗ Отменить]` | Trainee picks date |
| 8. Save event | Write `candidate_event` row + render destination | — |

### 7.2 Unified prompt text

**All 9 operations use the same prompt:**
- RU: `Введите текст...`
- UZ: `Matnni kiriting...`

No personalization (no `Опиши почему архивируем` / `Введи диагноз` / `Причина отказа`). Trainee tapped a specific button 1 second ago — context is obvious. Saves 18 translations (9 ops × 2 languages).

### 7.3 Operations using simple flow (steps 1-6, no calendar)

- `[❌ Отменили]` (period_cancel)
- `[❌ Перестала]` (coke_stop)
- `[❌ Не пришла]` (analyses_no_show)
- `[❌ Не лечилась]` (treatment_not_treated)
- `[🔴 Не подходит]` (verdict_rejected → Mode 3)
- `[❌ Отменить]` (track_c_cancel)
- `[🏁❌ Не попала в программу]` (mark_not_joined → Mode 5)
- `[🗑 В архив]` (archive)
- `[↩️ В обзвон]` (return_to_queue)

### 7.4 Operations using compound flow (steps 1-8)

- `[🤒 Лечить]` (verdict_treatment → action_scheduled)
- `[📝 Уточнить]` after `[📅 Продлить]` (treatment_prolong with text)
- `[🔖 Другое]` initial entry (track_c_save with end_date)

---

## 8. LLM error 3-category UX

### 8.1 Categories

| Category | Triggers | Banner | Where logged |
|---|---|---|---|
| 🔴 **Временный сбой** | 429 minute-rate / 500 / 529 / `APIConnectionError` / `APITimeoutError` (after 3 stamina retries) | `🔴 Сервис временно перегружен, попробуй через минуту` | error-topic (WARN) |
| 🚫 **Системная ошибка** | 401 / 403 / 404 / 429 daily-rate | `🚫 Ошибка системы, обратись к администратору` | error-topic (CRITICAL — needs human) |
| ⚠️ **Проблема с текстом** | `stop_reason="refusal"` / 413 RequestTooLarge / Pydantic ValidationError | `⚠️ Не удалось обработать текст, переформулируй` | error-topic (INFO — user-input issue) |

### 8.2 Bilingual

- RU / UZ for all 3 banners.
- 🔴: `Xizmat vaqtincha ortiqcha yuklangan, bir daqiqadan keyin urinib ko'ring`
- 🚫: `Tizim xatosi — administratorga murojaat qiling`
- ⚠️: `Matnni qayta ishlash imkoni bo'lmadi, qayta yozing`

### 8.3 Behavior

When LLM fails at step 4 of the text-input flow:
1. Bot does NOT save the event (no fake `short_*`, no broken state).
2. Bot logs the error → `TelegramErrorHandler` auto-forwards to error-topic.
3. Bot returns trainee to **flow source surface** (sub-card or main card — depends on where the flow started) with the error banner appended **below** the regular content.
4. Any next button click → standard rerender without error banner.
5. Trainee's text is NOT persisted as draft — she re-enters via the same flow when LLM is back up.

### 8.4 FSM simplification

Current `text_input_llm.py` has 4 states:
- `waiting_input`
- `waiting_confirm`
- `waiting_manual` (LLM-fallback prompt)
- `waiting_manual_confirm` (LLM-fallback confirmation)

After S13: `waiting_manual` and `waiting_manual_confirm` are removed. On LLM failure, transition directly to error-banner render and `state.set_state(None)`. Simpler FSM, less code, no degraded UX path.

---

## 9. Legacy payload-key cleanup (sub-scope F)

Currently every LLM-bearing event payload contains 8 fields:
```json
{
  "short_ru": "...",       // S12 — kept
  "short_uz": "...",       // S12 — kept
  "full_ru": "...",        // S12 — kept
  "full_uz": "...",        // S12 — kept

  "reason_ru": "...",      // legacy — REMOVED
  "reason_uz": "...",      // legacy — REMOVED
  "description_ru": "...", // legacy — REMOVED
  "description_uz": "...", // legacy — REMOVED
  "doctor_note_ru": "...", // legacy — REMOVED (where applicable)
  "doctor_note_uz": "...", // legacy — REMOVED (where applicable)
  "added_description_ru": "...", // legacy — REMOVED (where applicable)
  "added_description_uz": "..."  // legacy — REMOVED (where applicable)
}
```

**Justification:** User confirmed no pre-S12 events exist in production DB. The legacy keys were kept as a fallback chain (PM-S12-3) for graceful read of old events; with no old events, the chain is dead code.

**Removal scope:**
- 6 service files: drop legacy keys from event-write payload dicts.
- `NormalizedResult.reason_ru` / `reason_uz` `@deprecated` properties — DELETED.
- `from warnings import deprecated` import — DELETED.
- 12 handler files: rename `reason_*` parameters to `short_*`+`full_*`; consume `ctx.short_*` / `ctx.full_*` from FSM data.
- `SaveContext.reason_ru` / `reason_uz` fields in `libs/flows/text_input_llm.py` — DELETED.
- ~30 reader sites: read only `payload["short_ru"]` / `payload["full_ru"]` (no fallback chain — old events don't exist).

**Drift-locks:**
- `tests/potential/services/test_drift_locks_s13.py`: source-grep all 6 service files for `"reason_ru"` / `"reason_uz"` / `"description_ru"` / `"description_uz"` / `"doctor_note_ru"` / `"doctor_note_uz"` / `"added_description_ru"` / `"added_description_uz"` ⇒ assert 0 matches.
- Same source-grep against `handlers/**/*.py` ⇒ assert 0 matches.
- `tests/potential/models/test_llm.py`: `assert hasattr(NormalizedResult, "reason_ru") is False`.

---

## 10. What does NOT change

- Business logic of tracks (A / B / C, exclusivity, finalization rules) — `docs/potential/architecture.md` unchanged.
- Append-only `candidate_events` schema — no migration.
- Webapp `[✏️ Изменить]` form — out of scope.
- `[📜 История]` sub-card structure — unchanged.
- `compute_track_a` / `compute_track_b` / `compute_track_c` / `compute_card_mode` / `compute_finale_preconditions` logic — unchanged.
- Bilingual `_lang_var` mechanism — unchanged.
- S12 emoji palette (🌙 💊 🧪 🤒 🔖 🎉 💉 🔴 🏁) — unchanged.
- `[📅 Перенести]` (date-only reschedule) on 4 sub-cards — unchanged (already date-only, no text input).
- LLM provider (Anthropic Claude Sonnet 4.6) — unchanged, S12 work shipped already.
- `RedisPotentialSession` / `opened_contact_id` field (S10) — unchanged.

---

## 11. Bot ↔ trainee message architecture (no change)

For reference: bot uses **one main message** identified by `main_msg_id`, edited via `editMessageText` for every UI transition. Trainee's text-input messages remain in chat (not auto-deleted) — out-of-scope for S13. Possible future cleanup item.

---

## 12. Persistent rules (added to `.claude/rules/templates.md` / `handlers.md` after merge)

1. **Unified text-input prompt:** every LLM text-input flow uses `Введите текст...` / `Matnni kiriting...`. No per-operation personalization.
2. **Compound flow nav:** stage 2 SAVE renders main card. Stage 2 CANCEL renders the source sub-card (or main card for Track C entry exception).
3. **Track-state line format:** `{emoji} «{short_ru}» · {state info}` for any state with LLM text. Generic fallback `{emoji} {track name}` when `short_*` empty.
4. **Expandable block:** `<blockquote expandable>{full_*}</blockquote>` after track-line whenever `full_*` non-empty. No manual `\n` inside `full_*`.
5. **LLM error categories:** 3-category UX (`🔴 временный` / `🚫 системный` / `⚠️ переформулируй`); FSM `waiting_manual` / `waiting_manual_confirm` removed.

---

## 13. Open questions / scope-creep candidates (NOT in S13)

- Auto-delete trainee's text-input messages after SAVE — visual cleanup, but adds complexity. Out of scope.
- `[📅 Перенести]` symmetric 2-button picker (date-only / clarify) — same UX rationale as `[📅 Продлить]`, but 4 sub-cards × 2-button refactor = bigger surface. Out of scope; consider for S14.
- Mode 4 / Mode 5 ribbon-style layout (Salesforce Path / Close.io style) — discussed in original S12 ambition, deferred to S14.
- "Дней без касания" badge (Pipedrive-style days-in-stage) — original S13 ambition (CRM-style); deferred.
- `🎯 СЕГОДНЯ` banner — original S13 ambition; deferred.

---

## 14. Implementation plan reference

Implementation plan to be written separately as TDD step-by-step plan via `superpowers:writing-plans`. This document is the **design spec** — what trainee sees and why. The plan is the **how** — TDD steps, file changes, drift-locks, post-work cycle.
