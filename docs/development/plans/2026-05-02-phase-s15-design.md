# Phase S15 — Design Spec: Two-doctor verdict for surrogate+donor program

**Status:** Design (not yet implementation plan)
**Authoritative source:** this document; `.claude/rules/development-plan.md` references it.
**Author:** session 2026-05-02.
**Implementation plan:** `docs/plans/2026-05-02-phase-s15.md` (to be written after `/clear`).
**Depends on:** Phase S14 (icon unification + 3-line layout + relative dates) must land first.

## 0. Why this phase exists

Business needs a 2-tier doctor's verdict for girls who opt into «суррогатное материнство + донор». Today the analyses flow has a single doctor's verdict (ok / treatment / rejected). For donor-bound girls a SECOND doctor (donor specialist) needs to sign off on the donor side specifically. If donor doctor refuses, the girl falls back to the сурмама-only path (1st doctor's approval still stands).

The trainee chooses the program at the time she sends the girl to analyses — and only if the girl is ≤ 31 years old (donor program isn't open to older candidates). Five anketa fields (age / height / weight / children count / cesarean count) must be filled before the trainee can even start the analyses flow.

## 0.5 Sub-phase split (S15a / S15b / S15c1 / S15c2 / S15c3)

**Decided 2026-05-05.** Phase S15 is split into five strictly sequential sub-phases to fit the per-phase context budget mandated by `CLAUDE.md` §"Phase rules" / `.claude/rules/development-plan.md` §"Phase context budget": **200K total session cap = ≈ 50K rules+CLAUDE.md baseline + ≈ 150K phase-work budget** (skill reads + design + plan + code reads + tests). Sub-scope A → S15a, sub-scope B → S15b, sub-scope C is too dense for one phase under the 150K work budget and is itself split into render (S15c1), handlers (S15c2), and E2E + spec sync (S15c3). Per-phase estimates below report `work` (must be ≤ 150K) and `total` (must be ≤ 200K).

### S15a — Schema + storage + state-machine fold (≈ §2 of this design)
Implements the data-layer foundation. No UI changes; existing analyses flow continues to work unchanged for `program_type IS NULL` contacts.

- Migration: `contacts.program_type text` + partial index (`§2.1`).
- Models: `ProgramType` StrEnum, `EventType.ANALYSIS_DONOR_RESULT`, `TrackStateKind.WAITING_DONOR_VERDICT`, `AnalysisTrackState` donor fields, `Contact.program_type` (`§2.2`, `§4.2`).
- Service: `AnalysisService.record_donor_verdict` + `DonorVerdictRecorder` Protocol + provider (`§4.4`).
- Fold: `compute_track_b` new branches — WAITING_DONOR_VERDICT detection, donor-rejection 2-state (`§2.3`, `§2.4`, `§4.3`).
- Drift-locks: **DL-S15-1** (donor event has `previous_event_id` → analysis_result(verdict='ok')), **DL-S15-2** (`program_type` set once, never updated) — `§5`.
- Tests: `tests/potential/services/track_state/test_analysis_donor.py` (≥ 12 hypothesis cases), repo invariants for DL-S15-1/2, service tests.

**Estimated context:** rules 50K + design 6K + plan 15K + skills (postgres-patterns, python-design-patterns, python-performance, python-layered-architecture, python-idioms, structured-logging, python-testing-strategies) ≈ 25K + code reads ≈ 30K + new tests ≈ 10K = **≈ 140K total** (≈ 90K work). ✅

**Done condition:** all S15a tests pass. Existing analyses E2E scenarios remain green (no regression for surrogate-only contacts).

### S15b — Pre-analyses validation + program choice screen (≈ §1 of this design)
Implements the front-door: validation + 2-button program-choice screen. After S15b lands, donor program can be CHOSEN but the verdict UX still falls through to existing analyses flow (which doesn't yet render the donor sub-card — that comes in S15c1+).

- `track_b/dispatcher.py::handle_analyses_entry` — 5-fields validation (`§1.1`), age check (`§1.3`), routing to picker OR program_choice screen.
- NEW `track_b/program_choice.py` — FSM state + 2-button screen (`§1.4`).
- Templates: `btn_validation_popup`, program-choice title + buttons (`§4.7`).
- Callbacks: `ProgramChoice` (prefix `prog`, action `surrogate` / `surrogate_donor` / `back`) (`§4.8`).
- `program_type` write — set-once enforcement (DL-S15-2 already enforced at service in S15a; S15b just calls `set_program_type` from the program-choice handler).
- Tests: `tests/potential/features/.../test_program_choice.py` — validation matrix, age branching, choice persistence.

**Estimated context:** rules 50K + design 6K + plan 15K + skills (handlers, telegram-features, python-testing-strategies, python-idioms, structured-logging) ≈ 20K + code reads ≈ 25K + new tests ≈ 8K = **≈ 125K total** (≈ 75K work). ✅

**Done condition:** validation + program-choice tests green. `surrogate_donor` contacts reach the `analysis_result(verdict='ok')` event but the card still shows the OLD `closed_analyses_ok` state (S15c1 upgrades it).

### S15c1 — Render layer + templates (≈ §3.1, §3.2, §3.4, §3.5 of this design)
Pure presentation. After S15c1 lands, `surrogate_donor` contacts post-`analysis_result(verdict='ok')` show the new program line + WAITING_DONOR_VERDICT track-line on the main card; sub-card opens but verdict buttons are dead (S15c2 wires them).

- NEW `render/program_line.py` — pure helper `format_program_line(contact, events) -> str` computing effective program per §2.4.
- NEW `render/sub_donor_verdict.py` — sub-card render (3-line header + 2 verdict buttons + back).
- Modified `render/track_b_line.py` — WAITING_DONOR_VERDICT 3-line branch + donor-rejection 2-state branch (`§3.2`, `§3.5`, `§4.5(2)` Y-format).
- Modified `render/main_card.py` — program-line emit under header + `closed_analyses_ok` modified per `§3.4` (drop relative date on final state).
- Templates: `waiting_donor_verdict_line`, `donor_rejected_line`, program-line strings, donor sub-card button labels; modified `closed_analyses_ok`.
- Drift-lock: **DL-S15-3** (donor verdict buttons render only when `state.kind == WAITING_DONOR_VERDICT`).
- Tests: `tests/potential/features/.../render/test_program_line.py`, extended `test_track_b_line.py`.

**Estimated context:** rules 50K + design 6K + S14 §7.6 ref 5K + plan 12K + skills (templates [via project rules], telegram-features for HTML/parse_mode, python-idioms, python-testing-strategies, structured-logging) ≈ 18K + code reads ≈ 25K (existing render files + S14 reference renders + templates) + new code+tests ≈ 12K = **≈ 128K total** (≈ 78K work). ✅

**Done condition:** render unit tests + DL-S15-3 green. Visual inspection of WAITING_DONOR_VERDICT card matches §4.6 layout.

### S15c2 — Donor verdict handlers (≈ §3.3 + §4.5(1) of this design)
Wires the two verdict buttons rendered by S15c1 to actual flows.

- NEW `handlers/track_b/donor_verdict_ok.py` — compound 2-stage flow per `§4.5(1)`: `[✅ Подходит]` → DatePicker (`«Выбери дату»`) → SAVE writes `analysis_donor_result(verdict='ok', donor_expected_at)`. Reuses the compound DatePicker pattern from `treatment_cancel_flow.py` / `coke_extend_flow.py`.
- NEW `handlers/track_b/donor_verdict_rejected_flow.py` — LLM text-input flow parallel to existing `verdict_rejected_flow.py`; SAVE writes `analysis_donor_result(verdict='rejected', short/full_*)`.
- Modified `handlers/track_b/dispatcher.py` — route to `sub_donor_verdict` render when `state.kind == WAITING_DONOR_VERDICT`; route verdict callbacks to the new flows.
- Callbacks: `TrackBSub.DONOR_OK` / `DONOR_REJECTED` (or new `DonorVerdict` callback if cleaner).
- Content filter: register `<state, ContentRule>` for the LLM rejection flow's `waiting_input` state.
- Drift-lock: **DL-S15-4** (validation popup content — refine for donor flow).
- Tests: `tests/potential/features/.../handlers/track_b/test_donor_verdict.py` — handler-level tests for both ok (DatePicker SAVE) and rejected (LLM SAVE) branches; CANCEL preserves FSM data per `handlers.md §33`.

**Estimated context:** rules 50K + design 6K + S14 §7.6 ref 5K + plan 15K + skills (handlers, telegram-features, error-handling-patterns, async-python-patterns, python-testing-strategies, python-idioms, structured-logging) ≈ 25K + code reads ≈ 35K (`verdict_rejected_flow.py` LLM ref + `treatment_cancel_flow.py` compound DP ref + dispatcher + DI + content_filter setup) + new code+tests ≈ 12K = **≈ 148K total** (≈ 98K work). ✅ tight

**Done condition:** handler tests green; manual end-to-end click-through works (donor ok writes event with `donor_expected_at`; donor rejected writes event with normalized text).

### S15c3 — E2E scenarios + business spec sync (final task)
Locks the full flow with two E2E scenarios and updates business specs to match implementation. Last task per `development-plan.md` §"Spec sync".

- NEW `tests/potential/scenarios/test_surrogate_donor_full_cycle.py` — full happy path: validation → choice → 1st ✅ → DatePicker → 2nd ✅ → CLOSED_SUCCESS.
- NEW `tests/potential/scenarios/test_surrogate_donor_treatment_then_donor.py` — treatment loop: 1st treatment → retake → 1st ✅ → 2nd ❌ → CLOSED_SUCCESS (effective downgrade per §2.4).
- Spec sync: `docs/potential/main-card.md` (program line + WAITING_DONOR_VERDICT case + 13th blockquote case), `docs/potential/llm-normalization.md` (donor rejection LLM payload), `docs/potential/potential-list-ui.md` (filter classification of WAITING_DONOR_VERDICT per PM-S15-2).

**Estimated context:** rules 50K + design 6K + plan 8K + skills (mock-telegram-server, python-testing-strategies, test-quality, structured-logging) ≈ 12K + code reads ≈ 15K (1-2 reference E2E scenarios for pattern) + new E2E + spec edits ≈ 25K = **≈ 116K total** (≈ 66K work). ✅

**Done condition:** both E2E scenarios pass; all 3 spec docs reflect implementation; backlog row deleted (per `development-plan.md` §"Phase completion").

### Sequencing
**S15a → S15b → S15c1 → S15c2 → S15c3** strictly sequential. No parallelism:
- S15b's program-choice handler writes `program_type`, which requires the column from S15a's migration.
- S15c1 renders WAITING_DONOR_VERDICT, which requires the fold branch from S15a; the `surrogate_donor` choice path from S15b is what actually drives contacts into that state during testing.
- S15c2 wires the verdict buttons that S15c1 rendered.
- S15c3 validates end-to-end with two real scenarios and updates business specs.

S16 / S17 / S18 sequence unchanged — they pick up after S15c3 lands.

## 1. Sub-scope A — Pre-analyses validation + program choice screen

### 1.1 Five required fields

Required fields on `contacts` (all must be non-NULL) before `[🧪 Анализы]` works:
- `age`
- `height`
- `weight`
- `children_count`
- `cesarean_count`

Blood type (`blood_type`) is **NOT** required (already exists with «Не знаю» fallback option).

### 1.2 Button validation state

`[🧪 Анализы]` button rendered with `styled_button(style=...)`:

| Validation | Style | Color | On tap |
|---|---|---|---|
| All 5 fields filled | `"primary"` | blue | proceed to age check (§1.3) |
| Any field missing | `"danger"` | red | popup `⚠️ Заполни анкету полностью` |

**Static popup text** — no dynamic substitution (decision 2026-05-02). Per S14 §2.7 rule: red buttons emit fixed strings, not dynamic «which fields are missing» lists. Trainee opens the WebApp form to see missing fields directly.

**Validation does NOT re-run on retake** (decision 2026-05-02): when trainee taps `[🧪 Пересдача]` from sub_treatment, anketa is NOT re-validated. If fields were emptied between first analyses and retake (admin edit) the retake proceeds anyway — defensive validation is rejected to keep the retake fast. Anketa fields are validated only on the FIRST `[🧪 Анализы]` tap.

### 1.3 Age check at tap time

Age is read from `contacts.age` at the moment of the `[🧪 Анализы]` tap (NOT at picker date or analysis_appointed event time):

| Age | Behavior | Program assignment |
|---|---|---|
| ≤ 31 (inclusive) | Show 2-button program choice screen (§1.4) | Set on user's choice |
| > 31 | Skip choice screen → straight to date picker | Implicitly `surrogate` |

If `age` is null at tap time — already blocked by §1.1 validation, so unreachable here.

### 1.4 Program choice screen

Inserted as new FSM state between `[🧪 Анализы]` callback and the date picker (only when `age ≤ 31`):

```
👩 Маша Иванова, 28 · Ташкент

Выбери программу:

[👶 Сурмама]    [🥚 Сурмама + донор]
[◀ Назад]
```

- `[👶 Сурмама]` → `program_type = 'surrogate'` → date picker (existing flow).
- `[🥚 Сурмама + донор]` → `program_type = 'surrogate_donor'` → date picker (existing flow).
- `[◀ Назад]` → return to main card.

Bilingual: UZ branch uses `🥚 Surrogat ona + donor` etc. Exact UZ wording finalized during implementation per `_t(ru, uz)` review.

### 1.5 program_type — set once, immutable

`program_type` is set on the FIRST analyses click that resolves to a program. It is NEVER modified after that:
- Subsequent retakes preserve the original program_type.
- Donor rejection (2nd verdict = rejected) does NOT change `program_type` — only the **effective** displayed program changes (computed from events).
- Implementation safeguard: only allow `program_type` UPDATE if current value is NULL.

This is a deliberate analytics decision (per user 2026-05-02): "храним выбор девушки, не теряем историю".

## 2. Sub-scope B — Storage + verdict logic

### 2.1 Schema changes

```sql
-- Migration: db/migrations/potential/00X_program_type_and_donor_event.sql

ALTER TABLE call_bot.contacts
  ADD COLUMN program_type text  -- 'surrogate' | 'surrogate_donor'
  CHECK (program_type IS NULL OR program_type IN ('surrogate', 'surrogate_donor'));

CREATE INDEX idx_contacts_program_type ON call_bot.contacts (program_type)
  WHERE program_type IS NOT NULL;  -- partial index for analytics
```

Stored as `text` (not Postgres ENUM) per project convention (§Database rule: «Enum values stored in Russian / as text strings»). `ProgramType` Python enum maps to these strings.

### 2.2 New event type

`EventType.ANALYSIS_DONOR_RESULT` added to `potential/models/enums.py`. Payload identical shape to existing `analysis_result`:

```python
{
    "verdict": "ok" | "rejected",  # 2 values only — no "treatment"
    "short_ru": str,
    "short_uz": str,
    "full_ru": str,
    "full_uz": str,
    "original_lang": "ru" | "uz",
    "normalized_by_llm": bool,
    "previous_event_id": int,  # references the analysis_result event that approved 1st verdict
}
```

### 2.3 Verdict state machine

```
Trainee taps [🧪 Анализы]
    ↓ (validation §1.1 + age check §1.3)
    program_type set on contacts (if not yet)
    ↓
analyses_appointed → ANALYSIS_ACTIVE (waiting for visit)
    ↓
analysis_submitted → ANALYSIS_ACTIVE (waiting for result)
    ↓
analysis_result(verdict=?)
    ├── verdict=rejected → CLOSED_NEGATIVE (full reject) — DONE
    ├── verdict=treatment → TREATMENT_ACTIVE (existing flow)
    │       ↓ trainee taps [Пересдача] eventually
    │       analyses_appointed (retake) → ... → analysis_result again
    │       (loop until ok or rejected)
    └── verdict=ok
        ├── program_type=surrogate → CLOSED_SUCCESS — DONE
        └── program_type=surrogate_donor → WAITING_DONOR_VERDICT (NEW)
                ↓
                analysis_donor_result(verdict=?)
                ├── verdict=ok → CLOSED_SUCCESS (full path) — DONE
                └── verdict=rejected → CLOSED_SUCCESS (effective downgrade) — DONE
```

**Treatment + donor path is naturally handled** — `analysis_donor_result` can only fire AFTER an `analysis_result(verdict=ok)`. During treatment no positive analysis_result exists, so donor sub-card isn't reachable. After retake produces a positive verdict, donor sub-card becomes available.

### 2.4 Effective program (computed from events, not stored)

```python
def effective_program(program_type: str | None, events: list[CandidateEvent]) -> str | None:
    if program_type != "surrogate_donor":
        return program_type  # NULL or "surrogate"
    # Look for latest analysis_donor_result; if rejected, downgrade
    for ev in reversed(events):
        if ev.event_type == EventType.ANALYSIS_DONOR_RESULT:
            return "surrogate" if ev.payload.get("verdict") == "rejected" else "surrogate_donor"
    return "surrogate_donor"  # waiting / not yet decided
```

Rendered on the card via §3.1 program line.

### 2.5 Analytics queries (preserved)

```sql
-- Сколько изначально выбрали "+ донор"
SELECT COUNT(*) FROM contacts WHERE program_type = 'surrogate_donor';

-- Воронка: 1-й ✅, 2-й ❌ (downgrade)
SELECT COUNT(DISTINCT ce1.contact_id)
FROM candidate_events ce1
JOIN candidate_events ce2 ON ce2.contact_id = ce1.contact_id
WHERE ce1.event_type = 'analysis_result' AND ce1.payload->>'verdict' = 'ok'
  AND ce2.event_type = 'analysis_donor_result' AND ce2.payload->>'verdict' = 'rejected';

-- Конверсия 2-го врача
SELECT payload->>'verdict' AS verdict, COUNT(*) AS n
FROM candidate_events
WHERE event_type = 'analysis_donor_result'
GROUP BY 1;
```

All append-only — no UPDATE on events, contact's `program_type` only set once.

## 3. Sub-scope C — Card UX + new cases

### 3.1 Program line under contact name

New visual element under the standard `👩 {name}, {age} · {city}` header. Shown on every card that has `program_type` set. Computes effective program per §2.4.

```
👩 Маша Иванова, 28 · Ташкент
🎯 Сурмама + донор
```

or after donor rejection:

```
👩 Маша Иванова, 28 · Ташкент
🎯 Сурмама                    ← effective downgrade
```

`🎯` is a fixed icon for the program-line (different from track icons). Bilingual via `_t`:
- RU: `🎯 Сурмама + донор` / `🎯 Сурмама`
- UZ: `🎯 Surrogat ona + donor` / `🎯 Surrogat ona` (final wording during implementation)

### 3.2 New track-state: WAITING_DONOR_VERDICT

3-line layout WITHOUT `«short»` and WITHOUT blockquote. New exception to the S14 §1.8 «2-line rule for active without short» (the 3rd line carries the timer per Variant C).

Main-card track-line:

```
🧪 1-й врач одобрил
ждёт 2-го врача (донор)
2 дня назад (5 мая)
```

Sub-card header: identical 3 lines (same template), plus 2 verdict buttons + back:

```
👩 Маша Иванова, 28 · Ташкент
🎯 Сурмама + донор

🧪 1-й врач одобрил
ждёт 2-го врача (донор)
2 дня назад (5 мая)

[✅ Подходит]    [❌ Не подходит]
[◀ Назад]
```

Timer is computed from the date of the underlying `analysis_result` event (where 1st doctor approved). Variant C format identical to other timed states (`N дней назад (DD месяц)` per S14 §1.3).

When stale (≥ 5 days?) the same single template is shown — urgency lives in the day-count number (consistent with S14 §1.8 «submitted-waiting collapse» pattern).

### 3.3 Donor verdict buttons + flow

`[✅ Подходит]`:
- No LLM text input.
- Writes `analysis_donor_result(verdict='ok', short_*=null, full_*=null)`. Or with empty strings — payload shape preserved.
- State transitions to CLOSED_SUCCESS (full path).
- Card re-renders: program line stays `🎯 Сурмама + донор`, Track B becomes `✅ Анализы — всё ок` (§3.5 final state).

`[❌ Не подходит]`:
- Triggers existing LLM text input flow (parallel to `verdict_rejected` flow).
- Trainee writes the doctor's reason → LLM normalizes to short/full → save.
- Writes `analysis_donor_result(verdict='rejected', short_ru, short_uz, full_ru, full_uz, original_lang, normalized_by_llm)`.
- State transitions to CLOSED_SUCCESS (effective downgrade per §2.4).
- Card re-renders: program line becomes `🎯 Сурмама`, Track B becomes 2-state per §3.6.

### 3.4 Modification of S14 §1.8 case 15 (`closed_analyses_ok`)

Final states have no urgency, so drop the relative date.

S14 spec was:
```
✅ Анализы — всё ок
сдала 15 дней назад (22 апреля)
```

S15 modification:
```
✅ Анализы — всё ок
сдала 22 апреля
```

(Year suffix only if year ≠ current per S14 §1.3.)

This applies uniformly:
- сурмама only path 1st ✅ → CLOSED_SUCCESS
- сурмама + донор path 1st ✅ + 2nd ✅ → CLOSED_SUCCESS
- сурмама + донор path 1st ✅ + 2nd ❌ → CLOSED_SUCCESS (line 1+2 — same; line 3+4+5 added per §3.6)

### 3.5 New «with-blockquote» case — donor rejection (extends S14 12-cases catalog to 13)

When `analysis_donor_result.verdict='rejected'`, Track B section on main card shows TWO state-blocks back-to-back:

```
✅ Анализы — всё ок
сдала 22 апреля

❌ Донор не подошёл
«<short от 2-го врача>»
<blockquote expandable>полная причина от 2-го врача</blockquote>
```

This is **the 13th case** in the «with-blockquote» catalog (was 12 in S14 §2). Format is the same 3-line + blockquote pattern: icon + verb-phrase / `«short»` / no date (the rejection itself is the message, urgency irrelevant) + accordion.

Note no date on the donor-rejection block — final state has no timer (consistent with §3.4).

### 3.6 Sub-card after final donor verdict

When trainee opens sub-card after CLOSED_SUCCESS (any verdict path):
- For now: sub-card shows the same content as main card Track B section (no buttons — flow is closed).
- Implementation may simply route `[🧪 Анализы]` taps on a CLOSED card to a "no active analyses" popup or redirect to retake flow. Detail finalized during implementation.

### 3.7 Catalog summary after S15

| Catalog | Before S15 | After S15 |
|---|---|---|
| With blockquote (S14 §2) | 12 cases | **13 cases** (+ donor rejection) |
| Without blockquote — 2-line (S14 §1.8) | 15 cases | **15 cases** (case 15 modified per §3.4 — relative date dropped) |
| Without blockquote — 3-line exception | 0 | **1 case** (WAITING_DONOR_VERDICT — new exception) |

## 4. Files affected

### 4.1 Database

| File | Change |
|---|---|
| `db/migrations/potential/00X_program_type_and_donor_event.sql` | NEW: ADD `contacts.program_type text` + partial index `idx_contacts_program_type`. |

### 4.2 Models / enums

| File | Change |
|---|---|
| `potential/models/enums.py` | Add `EventType.ANALYSIS_DONOR_RESULT`, add `TrackStateKind.WAITING_DONOR_VERDICT`, add `ProgramType` StrEnum (`surrogate` / `surrogate_donor`). |
| `potential/models/track_state.py::AnalysisTrackState` | Add `donor_verdict_at: datetime | None` (when 1st approved — drives timer), `donor_verdict_status: Literal['waiting','approved','rejected'] | None`, `donor_short_ru/uz`, `donor_full_ru/uz` for the rejection-block render. |
| `call_bot/models/contact.py::Contact` | Add `program_type: ProgramType | None`. |

### 4.3 Track-state fold

| File | Change |
|---|---|
| `potential/services/track_state/analysis.py::compute_track_b` | Add new branch for `WAITING_DONOR_VERDICT` (when last `analysis_result.verdict='ok'` AND `program_type='surrogate_donor'` AND no later `analysis_donor_result`). Add donor-rejection block fields (carrying short/full from `analysis_donor_result.payload`). |

### 4.4 Services

| File | Change |
|---|---|
| `potential/services/analysis_service.py` | New method `record_donor_verdict(contact_id, telegram_id, verdict, short_*, full_*, previous_event_id)`. |
| `potential/services/protocols.py` | New Protocol `DonorVerdictRecorder`. |
| `potential/providers/analysis_service.py` | Register `DonorVerdictRecorder` in the AnyOf. |

### 4.5 Handlers

| File | Change |
|---|---|
| `potential/features/potential_pipeline/handlers/track_b/program_choice.py` | NEW: 2-button program-choice screen (FSM state between [🧪 Анализы] callback and date picker). |
| `potential/features/potential_pipeline/handlers/track_b/dispatcher.py` | Modify `handle_analyses_entry` — validation §1.1, age check §1.3, route to program_choice OR straight to picker. Route to donor sub-card when state == WAITING_DONOR_VERDICT. |
| `potential/features/potential_pipeline/handlers/track_b/donor_verdict_ok.py` | NEW: single-event handler for `[✅ Подходит]`. |
| `potential/features/potential_pipeline/handlers/track_b/donor_verdict_rejected_flow.py` | NEW: LLM text-input flow for `[❌ Не подходит]` (parallels existing `verdict_rejected_flow.py`). |

### 4.6 Render

| File | Change |
|---|---|
| `potential/features/potential_pipeline/render/track_b_line.py` | Add WAITING_DONOR_VERDICT branch + 2-state CLOSED_SUCCESS-with-donor-rejection branch (§3.5). |
| `potential/features/potential_pipeline/render/sub_donor_verdict.py` | NEW: sub-card render for WAITING_DONOR_VERDICT with 2 buttons + back. |
| `potential/features/potential_pipeline/render/main_card.py` | Add program-line emit under header. Add 2-state Track B emit when donor rejected. Modify `closed_analyses_ok` per §3.4. |
| `potential/features/potential_pipeline/render/program_line.py` | NEW pure helper `format_program_line(contact, events) -> str`. Computes effective program. |

### 4.7 Templates

| File | Change |
|---|---|
| `potential/features/potential_pipeline/templates/main_card.py` | Add `program_line_surrogate()`, `program_line_surrogate_donor()`, `btn_validation_popup(missing_fields)`. |
| `potential/features/potential_pipeline/templates/analysis_templates.py` | Add `waiting_donor_verdict_line` (3-line), `donor_rejected_line` (3-line for §3.5), donor sub-card buttons (`btn_donor_ok`, `btn_donor_rejected`, `btn_back`), program-choice screen title + buttons. Modify `closed_analyses_ok` per §3.4. |

### 4.8 Callbacks

| File | Change |
|---|---|
| `potential/features/potential_pipeline/callbacks.py` | New CallbackData: `ProgramChoice` (prefix `prog`) with action `surrogate` / `surrogate_donor` / `back`. New `TrackBSubAction.DONOR_OK` / `DONOR_REJECTED` (re-uses existing `TrackBSub` callback class). |
| `.claude/rules/handlers.md §11` | Register new prefix `prog`. |

### 4.9 Tests (estimate)

| File | Change |
|---|---|
| `tests/potential/services/track_state/test_analysis_donor.py` | NEW: ≥ 12 hypothesis-style cases for compute_track_b WAITING_DONOR_VERDICT state machine. |
| `tests/potential/features/potential_pipeline/handlers/track_b/test_program_choice.py` | NEW: validation + age-check + program selection. |
| `tests/potential/features/potential_pipeline/handlers/track_b/test_donor_verdict.py` | NEW: ✅ / ❌ flows. |
| `tests/potential/features/potential_pipeline/render/test_program_line.py` | NEW: format_program_line for all states. |
| `tests/potential/features/potential_pipeline/render/test_track_b_line.py` | EXTEND: WAITING_DONOR_VERDICT case + donor-rejection 2-state case. |
| `tests/potential/scenarios/test_surrogate_donor_full_cycle.py` | NEW E2E: full flow (validation → choice → analyses → 1st ✅ → 2nd ❌ → CLOSED_SUCCESS downgrade). |
| `tests/potential/scenarios/test_surrogate_donor_treatment_then_donor.py` | NEW E2E: 1st treatment → retake → 1st ✅ → 2nd ✅ → full success. |

## 4.5 Y-FORMAT FINAL — supersedes WAITING_DONOR_VERDICT auto-state + Variant C dates

**Decided 2026-05-03.** Two updates from S14 §7.5 Y-FORMAT FINAL apply to S15:

### (1) WAITING_DONOR_VERDICT auto-state REMOVED → DatePicker after [✅ Подходит]

Previous S15 §3.2 had `WAITING_DONOR_VERDICT` auto-state created on `analysis_result(verdict='ok')` for `program_type='surrogate_donor'`. Manager just clicked once and waited indefinitely.

**New flow:**
1. `[✅ Подходит]` 1-й врач (sur+donor path) → DatePicker (`«Выбери дату»` per S13 §E)
2. Manager picks date when 2-й врач должен ответить
3. SAVE → state with explicit date

**Track-line under Y-format:**
```
🧪 2-й врач / 12 мая
```

(no «ждёт» prefix — manager-picked date carries semantic)

**State machine** stays the same — just the entry to WAITING_DONOR_VERDICT requires DatePicker now.

**Implementation:** add DatePicker stage between `[✅ Подходит]` button (in sub_analyses_result for sur+donor path) and `analysis_result(verdict='ok')` event write. The picked date is stored on the event payload as `donor_expected_at` (NEW field) OR as a separate field on the contact / state.

### (2) Donor rejection block under Y-format

S15 §3.5 had:
```
✅ Анализы — всё ок
сдала 22 апреля

❌ Донор не подошёл
«<short от 2-го врача>»
<blockquote expandable>полная причина от 2-го врача</blockquote>
```

**Under Y-format:**
```
✅ Анализы / 22 апреля

❌ Донор / «short» / 5 мая
<blockquote>полная причина</blockquote>
```

Two track-lines under Track B. First positive analyses, then donor-rejection block.

### (3) Other Y-format applications

All track-line examples in S15 §3 reformatted per S14 §7.5 universal pattern `{icon} {action} / {date}`. Sub-card layouts mirror main-card track-lines per S14 §2.5 sub-card rule.

## 4.6 FINAL CARD LAYOUT v2 — see S14 §7.6

**Decided 2026-05-03 (session 2).** All S15 card layouts, button colors, and popup texts now follow the comprehensive specification in `docs/plans/2026-05-02-phase-s14-design.md` §7.6 (FINAL CARD LAYOUT v2). That section is the AUTHORITATIVE source.

S15-specific rules preserved:
- WAITING_DONOR_VERDICT auto-state REMOVED — `[✅ Подходит]` 1-й врач (sur+donor only) now opens DatePicker per S13 §E (`«Выбери дату»`). Track-line: `🧪 <b>2-й врач</b> {date}`.
- Donor-rejection track-line under universal format: `❌ <b>Донор</b> {date}` + «short» + blockquote.
- Program line in header: `🎯 <b>Сурмама + донор</b> {coke_counter if active}`.

## 5. Drift-locks (preserved structural contracts)

| ID | Contract | How |
|---|---|---|
| **DL-S15-1** | `analysis_donor_result` event always has `previous_event_id` referencing an `analysis_result` event with `verdict='ok'` | repository invariant test + service-level enforcement |
| **DL-S15-2** | `program_type` field is set ONCE — never updated | service-level enforcement (UPDATE only allowed when current value IS NULL); test asserts behavior |
| **DL-S15-3** | Donor verdict buttons rendered ONLY when `state.kind == WAITING_DONOR_VERDICT` | render-layer drift test |
| **DL-S15-4** | Validation popup lists ONLY actually-missing fields (not fixed string) | popup template gets `missing_fields: list[str]` argument; test asserts content |

## 6. Pre-mortem (PM-S15)

| ID | Risk | Mitigation |
|---|---|---|
| **PM-S15-1** | Trainee changes mind after picking "+ донор" — wants to switch to сурмама only | Not allowed by design (§1.5). If business needs this in v2, add a new "remove donor" button under sub-card. |
| **PM-S15-2** | Donor doctor takes weeks to respond — contact stuck in WAITING_DONOR_VERDICT | The relative date on track-line ages: `2 дня` → `15 дней` → `30 дней`. Trainee sees urgency. List filter (S7) classifies WAITING_DONOR_VERDICT under «idle / no action assigned» so manager sees it in the right bucket. |
| **PM-S15-3** | Contact is exactly age 32 on tap day — no donor option per `≤ 31 inclusive` rule. | Documented behavior. If business needs «≤ 32», change one constant. |
| **PM-S15-4** | Race: trainee taps `[✅ Подходит]` twice fast | Existing CallbackAnswerMiddleware + ThrottleMiddleware handle this (current pattern across the codebase). DB-level: partial unique index `idx_unique_donor_result_per_analysis` on `(contact_id, analysis_result_event_id)` could be added during implementation if double-write becomes a real risk. |
| **PM-S15-5** | `program_type` migrated to `text` not Postgres ENUM — typo in code writes invalid value | CHECK constraint enforces. Python `ProgramType` StrEnum prevents typos at write site. |
| **PM-S15-6** | Hypothesis tests for compute_track_b might miss the WAITING_DONOR_VERDICT branch | Add explicit parametrized cases for: 1st ok + no donor event yet (waiting), 1st ok + donor ok (closed), 1st ok + donor rejected (closed downgrade), 1st treatment + donor event impossible (architectural — donor only after positive 1st). |
| **PM-S15-7** | Validation popup shows for >31 girls too (false positive for fields that don't matter for them) | Validation rule applies regardless of age — fields are anketa minimum. >31 just skips the program-choice step, not the validation. |

## 7. Out of scope (deferred)

- **«Снять донор» button** on sub-card after choice — not requested. PM-S15-1 documented as v2.
- **Donor doctor verdict «Лечение»** — by design only «ok»/«rejected». If donor needs additional treatment, that's a separate flow not modeled in S15.
- **Re-attempt donor verdict after rejection** — once donor rejected, the contact is locked into effective `surrogate`. If the manager wants to retry donor evaluation in the future, that's a v2 feature (would need a new event type or explicit override).
- **Mobile app / WebApp parity** — Mini App (`webapp/`) doesn't have program_type display today; out of scope.
- **Analytics dashboard UI** — analytics queries documented (§2.5), but no UI for them in S15. SQL/admin only.
- **Mode 4 popup-vs-silent question (§S14 §1.8)** — also affects сурмама + донор completion path. Resolved as part of S14 implementation; S15 inherits whatever S14 picks.

## 8. Workflow to implementation

1. This design-doc commits.
2. **S14 implementation must land first** (S15 builds on top of S14's icon unification + 3-line layout + relative-date helper).
3. After S14 DONE, `/clear` for new session.
4. New session: write the implementation plan via `superpowers:writing-plans` per `development-plan.md §3.1` + skill review (`§2.1` / `§2.2`).
5. Implementation plan goes to `docs/plans/2026-05-02-phase-s15.md`.
6. Execute in main context (no subagents per §3.1).
7. Post-work cycle per §3.2.
8. Spec updates per `development-plan.md §1.1`:
   - `docs/potential/main-card.md`
   - `docs/potential/architecture.md`
   - `docs/potential/llm-normalization.md`
   - `CLAUDE.md` per-phase done bullet
   - `PROGRESS.md` entry
   - `.claude/rules/development-plan.md` — move S15 from PENDING to DONE
