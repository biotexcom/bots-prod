# Phase S26 — Popup confirmations, warm return, LLM prompt improvements

> **NOTE:** Bug 3 (NOT_JOINED) and fly popup moved to Phase S30 (Bugs 7, 8).

## 1. Popup confirmations on card→list transitions (archive + return only)

### Problem
2 actions transition trainee from card view to the list without feedback (archive, return).

### Solution
Add `callback_answer.text` popup toasts on the success path of archive and return. Unified icon style: action emoji + short past-tense result.

### Popup texts

| Template method | ru | uz |
|---|---|---|
| `popup_archived` | `🗑 Перемещена в архив` | `🗑 Arxivga ko'chirildi` |
| `popup_returned_to_queue` | `↩️ Возвращена в обзвон` | `↩️ Qo'ng'iroqqa qaytarildi` |

### Files affected

| File | Change |
|---|---|
| `potential/.../templates/main_card.py` | Add `popup_archived()`, `popup_returned_to_queue()`. |
| `potential/.../handlers/archive/archive_flow.py` | Add `callback_answer.text = MainCardTemplates.popup_archived()` on success path in `_archive_and_render`. |
| `potential/.../handlers/callback/return_flow.py` | Add `callback_answer.text = MainCardTemplates.popup_returned_to_queue()` on success path in `_return_and_render`. |
| `docs/potential/main-card.md` | Add popup section. |

### Behavior
- Popup fires via `callback_answer.text` (Telegram callback answer toast, auto-dismisses ~3s).
- Only on **success path** — error paths already show `popup_save_failed_retry()`.
- `CallbackAlreadyReturned` in return_flow also shows popup (idempotent — the return already happened).

---

## 2. Return-to-queue always `warm`

### Problem
`ReturnToQueueService._resolve_status_from_last_added()` resolves `hot`/`warm` from the original disposition. A contact that went through the pipeline and didn't make it is not "hot" anymore.

### Solution
Always set `status = 'warm'` on return-to-queue. Remove `_resolve_status_from_last_added()` and `_DISPOSITION_TO_STATUS` mapping.

### Files affected

| File | Change |
|---|---|
| `potential/services/callback_service.py` | Replace `_resolve_status_from_last_added(events, ...)` call with hardcoded `"warm"`. Delete `_resolve_status_from_last_added()` function and `_DISPOSITION_TO_STATUS` dict. Remove `events` fetch that was only needed for status resolution. |

---

> **NOTE:** Bug 3 (Remove NOT_JOINED as blocking card mode) moved to Phase S30 as Bug 8.

---

## 4. LLM prompt: preserve all details + increase short_* to 35 chars

### Problem
1. The model sometimes drops medical details (drug names, dosages, doctor instructions) from `full_*` fields.
2. `short_*` at ≤25 chars is too tight — trainee can't distinguish contacts in the list. 35 chars fits one line on 99% of mobile screens (with `«»` wrapper = 37 visual chars).

### Solution
Strengthen rules 1 and 3 for "never drop" contract. Increase `short_*` limit from 25 to 35. Update all 19 worked examples to use the extra space for more informative summaries.

### Rule changes in `_SYSTEM_PROMPT_FULL`

**Rule 1 — add "never drop":**
```
1. Never ADD information that is not in the source text. Never DROP
   medical details from the source text. If something is unclear,
   write a faithful neutral interpretation; never invent diagnoses,
   names, dosages, or dates.
```

**Rule 2 — change limit 25 → 35:**
```
2. "short_*" must be ≤ 35 characters total ...
```

**Rule 3 — add sub-rule 3e (after 3d):**
```
  e) NEVER drop, paraphrase away, or merge distinct medical details.
     Drug names, dosages, frequencies, durations, test names,
     organ names, diagnoses, and doctor instructions MUST appear
     verbatim in "full_*". You may fix grammar, spelling, and
     punctuation; you may reorder for clarity; you MUST NOT
     delete any medical fact the trainee wrote. If unsure whether
     a detail is meaningful, keep it.
```

### Updated `short_ru` examples (all 19)

| # | Was (≤25) | Now (≤35) |
|---|---|---|
| A | `ТТГ + терапевт` | `эутирокс, терапевт, пересдача` (30) |
| B | `3 препарата на месяц` | `утрожестан, фолиевая, витамин D` (32) |
| C | `2 врача + гормоны` | `гинеколог, эндокринолог, гормоны` (34) |
| D | `свадьба сестры` | `свадьба сестры в Самарканде` (28) |
| E | `хламидиоз` | `хламидиоз, доксициклин 14 дней` (32) |
| F | `забыла паспорт` | `забыла паспорт, переоформит` (29) |
| 1 | `муж против` | `муж против программы` (21) |
| 2 | `побочки` | `тошнота и головокружение` (25) |
| 3 | `ребёнок болеет` | `ребёнок болеет, не с кем оставить` (34) |
| 4 | `хламидиоз` | `хламидиоз, доксициклин 14 дней` (32) |
| 5 | `поликистоз, ИМТ 36` | `поликистоз яичников, ИМТ 36` (29) |
| 6 | `+ витамин Д` | `пьёт витамин D, ещё месяц` (27) |
| 7 | `плохо переносила` | `бросила, таблетки горькие` (27) |
| 8 | `уехала к родне` | `уехала к родителям, Самарканд` (30) |
| 9 | `вернулась` | `вернулась, причина была работа` (31) |
| 10 | `муж без работы` | `муж потерял работу, переезжают` (31) |
| 11 | `не отвечает` | `не отвечает месяц, телефон выкл.` (33) |
| 12 | `сама написала` | `сама написала, готова снова` (29) |
| 13 | `плохо` | `плохо` (5) — edge case, no change |
| 14 | `муж против` | `муж против, не переносит лекарства` (35) |

All `short_uz` examples must also be updated to ≤35 chars with matching content.

### Files affected

| File | Change |
|---|---|
| `potential/services/llm_normalizer.py` | Update rules 1, 2, 3e in `_SYSTEM_PROMPT_FULL`. Update all 19 `short_ru`/`short_uz` examples. Update `_SYSTEM_PROMPT_SHORT` limit. Update `_SHORT_MAX = 35`. |
| `potential/models/llm.py` | `Field(max_length=25)` → `Field(max_length=35)` on `short_ru`/`short_uz` |
| `docs/potential/llm-normalization.md` | Document new 35-char limit and "never drop" rule |

### Validation
Run `scripts/probe_full_text_format_v2.py` before and after to verify no regression.

---

## Tests
- Popup: verify `callback_answer.text` is set on happy-path in archive, return, fly_ok
- Warm: verify return-to-queue always sets `status = 'warm'`
- NOT_JOINED: verify card mode is NORMAL after `contact_not_joined_program` event
- NOT_JOINED: verify `❌ ✈️ {date}` renders in Track D lines
- NOT_JOINED: verify all 9 buttons visible after "Не попала"
- NOT_JOINED: verify trainee can start new tracks after "Не попала"
- LLM prompt: run probe script, verify medical details preserved in `full_*`
- LLM prompt: verify `short_*` ≤35 chars in all examples and Pydantic model

## Spec sync
- `docs/potential/main-card.md` — popup section, remove NOT_JOINED mode, update mode table
- `docs/potential/final-flow.md` — "Не попала" no longer terminal
- `docs/potential/llm-normalization.md` — document 35-char limit and "never drop medical details" rule
