# Phase S17 — Design Spec (INITIAL): Финализация — ДИФ + Улетела

**Status:** Initial draft (UI layouts / texts / colors / business edge cases TBD in follow-up session)
**Authoritative source:** this document; `.claude/rules/development-plan.md` references it.
**Author:** session 2026-05-03.
**Implementation plan:** `docs/plans/2026-05-03-phase-s17.md` (to be written after design complete + `/clear`).
**Sequencing:** depends on S15 (program_type, 2nd doctor verdict) AND S14 (3-line layout, button colors, Variant C dates). Recommended order: **S16 → S14 → S15 → S17**.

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
| `dif_injected` | сурмама only | `{date: ISO date}` | sets state: DIF_DONE; enables Финал |
| `dif_skipped` | сурмама only | `{short_ru, short_uz, full_ru, full_uz, original_lang, normalized_by_llm}` | sets state: DIF_SKIPPED (open: status?) |
| `dif_rescheduled` | сурмама only | `{new_date, optional short_*/full_*}` | shifts DIF expected date |
| `flown` | both | `{date}` | sets status='in_program' (REPLACES `joined_program`) |
| `not_flown` | both | `{short_*/full_*}` | sets status='not_joined' (REPLACES `not_joined_program`) |
| `flight_rescheduled` | both | `{new_date, optional short_*/full_*}` | shifts flight expected date |

**Backward compatibility:** old `joined_program` / `not_joined_program` events stay in DB. Track-state fold treats them as semantically equivalent to `flown` / `not_flown`. Only NEW events use `flown` / `not_flown`.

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

## 6. Open business questions (need follow-up session)

1. **`[❌ Не уколола]` → status?** Финализуется ли контакт сразу как `not_joined`? Или остаётся в каком-то промежуточном state (например `dif_skipped` без финализации, ждём решения)?

2. **`[📅 Перенести]` ДИФ — что значит «новая дата»?** Это дата планируемого укола ДИФ? Или это дата напоминания «нужно уколоть ДИФ»? Сейчас в коде нет понятия «scheduled DIF date». Если добавляем — где хранится?

3. **17-й день коков НЕ наступил, а коки уже закрылись** (например `[❌ Прекратила]` → Track A CLOSED_NEGATIVE). Что с ДИФ? Кнопка навсегда красная? Доступна когда нет активного coke цикла? Или вообще скрывается?

4. **«Улетела» = `status='in_program'`** — подтверждено user'ом. Но нужно ли отдельное поле `flown_at` на `contacts`? Или дата вылета только в payload события?

5. **Track-line на main card для «ждёт ДИФ» и «ждёт улёта» состояний.** Аналогично S15 `WAITING_DONOR_VERDICT`. Тексты + 3-строка vs 2-строка vs скрытое отображение?

6. **Что показывает sub_final ПОСЛЕ Уколола?** Header с track-state «✅ ДИФ уколота — ждёт улёта»? Или просто title «🎉 Финал» без контекста?

7. **`flight_rescheduled` много раз подряд** — допустимо ли? Должна ли карточка показывать сколько раз перенесли (`(перенесено N раз)` like treatment)?

## 7. UI / card layouts (TBD — needs follow-up session)

Following questions to resolve in next session:

- sub_dif header layout (track-state on top, like other sub-cards: 3-line or 2-line?)
- sub_final header layout
- Main card track-line for «ждёт ДИФ» state (between `analysis_result(ok)` and `dif_injected`)
- Main card track-line for «ждёт улёта» state (between `dif_injected` and `flown`)
- Button color matrix for ДИФ + Финал (combinations of preconditions)
- Exact button text labels (`[✅ Уколола]` vs `[✅ Сделала укол]` etc — Russian phrasing review)
- Bilingual UZ branch wording for ДИФ + Улетела buttons (consult clinic / translator)

## 8. Pre-mortem (initial — extend during follow-up)

| ID | Risk | Mitigation |
|---|---|---|
| **PM-S17-1** | Existing `joined_program` / `not_joined_program` events in production DB break new fold logic | Treat them as semantic equivalents in `compute_track_b` / `compute_finality`. Do NOT migrate data. Test with realistic snapshot. |
| **PM-S17-2** | Manager taps `[💉 ДИФ]` but coke cycle was paused/restarted — `coke_day` semantics unclear | Define «coke_day» as days since latest `coke_started` event. If coke was prematurely closed, count from new active coke event. |
| **PM-S17-3** | `[❌ Не уколола]` and `[❌ Не улетела]` both deal with «фейл» — semantically different but UX-similar | Distinct event types (`dif_skipped` vs `not_flown`) — different DB rows for analytics. |
| **PM-S17-4** | Race: trainee taps `[✅ Уколола]` twice fast → 2 dif_injected events written | DB-level partial unique index `idx_unique_dif_per_contact` on `(contact_id, event_type='dif_injected')`. Existing CallbackAnswerMiddleware + ThrottleMiddleware help in 1s window. |
| **PM-S17-5** | Old test fixtures rely on `joined_program` event semantics — break after rename | Keep `joined_program` / `not_joined_program` write paths active during S17 transition. Tests can opt into new event names progressively. Add deprecation note. |

## 9. Workflow

**Phase 1 — design completion:**
1. This initial design-doc commits.
2. Follow-up session: walk through UI layouts (sub_dif + sub_final + main-card track-line for new wait states) per S14 standardization patterns.
3. Resolve 7 open business questions (§6).
4. Refine system prompts / popups / button text.
5. Update this design-doc with final decisions.

**Phase 2 — implementation:**
6. After complete design — `/clear`, write implementation plan via `superpowers:writing-plans`.
7. Plan goes to `docs/plans/2026-05-03-phase-s17.md`.
8. Execute in main context (no subagents per §3.1).
9. Post-work cycle per `development-plan.md §3.2`.

**Spec updates after implementation (per rule 1.1):**
- `docs/potential/main-card.md` — replace Mode 4/5 sections with ДИФ + Улетела flow
- `docs/potential/architecture.md` — new event types + state machine extension
- `docs/potential/llm-normalization.md` — `dif_skipped` + `not_flown` use existing flows (no new prompts needed)
- `CLAUDE.md` — append "S17 DONE" bullet
