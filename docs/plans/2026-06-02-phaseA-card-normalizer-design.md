# Phase A — Потенциальные: card + normalizer fixes — design (2026-06-02)

Self-contained design for ONE phase (split from the combined trainee-fixes draft).
**Scope:** Bug 3, 4, 5, 6, 7, 8, 9 — card-rendering / normalizer fixes in the potential
pipeline (Bug 9 also touches `call_bot`'s card). **NO DB migration, NO webapp.**
Phase B (phones / `has_uz_phone`) is a SEPARATE design:
`docs/plans/2026-06-02-phaseB-phone-dialability-design.md`.

Specs (manager + system, the `docs/<project>/<feature>.md` + `system/` pair) are
written/refreshed as the FINAL task of Execute.

Bugs in this phase:
- **Bug 3** — per-action prompt texts for ALL potential-pipeline flows. The `§39` rule
  that forbade per-flow prompts was ALREADY reversed by the owner (in
  `.claude/rules/handlers.md` + `templates.md`); the session must NOT touch
  `.claude/rules/*`, it only deletes the drift-lock test.
- **Bug 4** — delete the dead/unreachable `sub_analyses_result` screen.
- **Bug 5** — Track-B stage sub-cards render from their OWN per-stage fold, not `track_b`.
- **Bug 6** — `active_circle` helper: ongoing stage shows 🟡/🟠, never 🟢/❌.
- **Bug 7** — success popup on «↩️ В обзвон» / «🗑 В архив»: answer the callback BEFORE the repost.
- **Bug 8** — split a `waiting_normalizing` busy state from the confirm card (content-filter message).
- **Bug 9** — unify the contact anketa block in `libs/` (обзвон label-per-line style + standalone BMI line).

⚠️ **Bug 4 + Bug 5 both edit `submenu_handler.on_analyses_stage`** — do them as ONE
coordinated change (delete the dead `submitted_at→result` branch AND point the waiting
render at `card.analyses`), never as two conflicting passes.

---

## Bug 3 — per-action prompt texts (potential pipeline flows)

### Problem
Most pipeline flows show a GENERIC last line — `«Введите текст…»`
(`flow_prompt_text_input`) for the LLM step and `«Выбери дату»`
(`FlowPrompts.date_picker()`) for the calendar step. The header above is the
woman's card, NOT an instruction, so the trainee can't tell WHAT to type / which
date to pick. Each action needs its OWN prompt per step.

### Decision
Give every flow its own per-step text:
- Text step (LLM): imperative `«Укажите причину …»` / describe.
- Calendar step: a clear label or `«До какой даты …?»` question.
Compound flows (text → date) get BOTH steps' texts; date-only flows get only the
calendar text; reschedule flows get reason-text + new-date.

**Formatting (MANDATORY):** every per-action prompt line is **bold** — wrapped in
`<b>…</b>` with `parse_mode="HTML"`, exactly like the current generic
`FlowPrompts.text_input()` / `date_picker()` (which already return `<b>«…»</b>`).
The tables below quote the wording only; each ships wrapped in `<b>`.

### Conflicts with an existing rule — ALREADY reversed by the owner
`.claude/rules/handlers.md §39` previously MANDATED the unified prompt and FORBADE
per-flow prompts (drift-locked by `tests/.../test_unified_prompt_drift.py`). **The
owner has already reversed §39** (handlers.md §39 + the `templates.md` table row now
say per-action prompts are ALLOWED, `flow_prompt_text_input` = fallback). So the
SESSION must NOT touch `.claude/rules/*` — that part is done. The session's ONLY
remaining drift-lock task: **delete/replace `tests/.../test_unified_prompt_drift.py`**
(it still enforces the old unified rule and will fail once per-flow texts land).
Also: some flows already have custom texts (Track C entry) and some have DEAD
templates wired to the generic (e.g. `OtherCancelTemplates.prompt` exists but the
config passes `flow_prompt_text_input`) — wire the real templates.

Texts below are RU drafts; UZ added at the spec step. One table per track,
columns = the flow's steps (LLM text → calendar).

### Track C — «Другое» (CONFIRMED)
| Action | Step 1: LLM text | Step 2: calendar |
|---|---|---|
| 💭 Другое (entry) | «Опишите, чего ждём» | «До какой даты ждём?» |
| 🟢 Готово | — | «Дата завершения» |
| ❌ Отменить | «Укажите причину отмены» | «Дата отмены» |
| 📅 Перенести | «Укажите причину переноса» | «До какой даты перенести?» |

### Track A — Кок / месячные (CONFIRMED)
| Action | Step 1: LLM text | Step 2: calendar |
|---|---|---|
| 💊 Начала пить Кок (coke_start) | — | «В какой день начала?» |
| 🟢 Готово (coke_finish) | — | «Когда закончила Кок?» |
| 📅 Продлить (coke_extend) | «Укажите причину продления Кок» | «Когда продлили Кок?» |
| ❌ Перестала пить (coke_stop) | «Укажите причину, почему перестала пить Кок» | «Когда перестала пить Кок?» |
| ⏳ Ждём месячные (period_waiting) | — | «Когда должны прийти месячные?» |
| 🟢 Начались (period_started) | — | «Когда начались месячные?» |
| ❌ Отказ (period_cancel) | «Укажите причину отказа» | «Дата отказа» |
| 📅 Перенести (period_reschedule) | «Укажите причину переноса» | «На какую дату перенести?» |

Note: «перенести» wording differs by track intentionally — Track C waits UNTIL a
deadline («До какой даты перенести?»), Track A moves TO a new date («На какую
дату перенести?»).

### Track B1 — Анализы (CONFIRMED)
| Action | Step 1: LLM text | Step 2: calendar |
|---|---|---|
| 🧪 Назначить (analyses_picker) | — | «В какой день придёт на анализы?» |
| 🟢 Сдала (analyses_submit) | — | «Когда сдала анализы?» |
| ❌ Не пришла (analyses_cancel) | «Укажите причину, почему не пришла» | «Не пришла в какой день?» |
| 📅 Перенести анализы (analyses_reschedule) | «Укажите причину переноса анализов» | «На какую дату перенести?» |

Note: analyses = this ONE live screen. The RESULT sub-card (`sub_analyses_result`,
with 🟢 Готова / 🤒 Лечение / 📅 Перенести / 🔴 Не подходит) is DEAD/unreachable —
see «DEAD — sub_analyses_result» below. So NO «лечение» and NO «перенести
результат» under analyses.

### Track B2 — 1-й врач (CONFIRMED)
Verdict actions (🟢/🤒/🔴) are SHARED handlers (`VERDICT_OK/TREATMENT/REJECTED`).
The only LIVE screen using them is «🥼 1-й врач» (`sub_doctor_1st.py:76-81`); the
analyses-result screen that also referenced them is DEAD (see Bug 4). So this text
is the doctor screen's.
| Action | Step 1: LLM text | Step 2: calendar |
|---|---|---|
| 🥼 Назначить 1-го врача (doctor_1st_entry) | — | «Когда ждёшь ответ врача?» |
| 🟢 Подходит (verdict_ok) | — | «Когда врач одобрил?» |
| 🤒 Лечение (verdict_treatment) | first → «Опишите лечение» / treatment ACTIVE (sums) → «🔁 Что добавил врач к текущему лечению?» | «До какой даты лечение?» |
| 🔴 Не подходит (verdict_rejected) | «Укажите причину отказа» | «Дата отказа» |

Code-verified: `verdict_treatment_flow.py:86-88` branches on
`card.treatment.kind == ACTIVE` → supplement, else first.

### Track B2 — 2-й врач (CONFIRMED)
The 2nd-doctor stage screen IS the donor-verdict sub-card (`sub_donor_verdict`,
`submenu_handler.py:365-423`: ACTIVE → donor verdict; ENTRY → calendar). 3 actions:
| Action | Step 1: LLM text | Step 2: calendar |
|---|---|---|
| 🥼🥼 Назначить 2-го врача (doctor_2nd_entry) | — | «Когда ждёшь ответ 2-го врача?» |
| ✅ Подходит (donor_verdict_ok) | — | «Когда врач одобрил?» ⚠️ field `donor_expected_at` — confirm semantics |
| ❌ Не подходит (donor_verdict_rejected) | «Укажите причину отказа» | «Дата отказа» |

### Track B4 — Лечение (CONFIRMED)
Treatment screen (`sub_treatment.py:81-86`) has 3 buttons. `TREATMENT_RETAKE` and
`TREATMENT_RESCHEDULE` are DEAD enum entries — rendered nowhere. `btn_prolong()`
actually renders «✏️ Изменить» (function name is legacy; it overwrites treatment).
| Action | Step 1: LLM text | Step 2: calendar |
|---|---|---|
| 🟢 Готова (treatment_done) | — | «Когда закончила лечение?» |
| ✏️ Изменить (treatment_prolong) | «⛔️ Опишите изменённое лечение» (перезаписывает текущее) | «До какой даты лечение?» |
| ❌ Не лечилась (treatment_cancel) | «Почему не лечилась?» | «Когда бросила лечение?» |

⚠️ `treatment_cancel` calendar is a NEW step — the flow is currently text-only
(`TreatmentCancelSG` has no `waiting_date`, uses `create_text_input_llm_router`).
This bug ADDS a calendar stage to it (behaviour change, not just a text swap).
Implement by mirroring `analyses_cancel_flow.py:124-141`: stage1_confirm stores
`previous_event_id = treatment_event_id` + `full_ru/full_uz`, sets `waiting_date`,
calls `show_stage2_calendar(track_context="treatment", full_ru_override=…)`; a
stage-2 calendar handler calls `cancel_treatment_not_treated(..., cancel_date=…)`.
The card reuses the standard stage-2 layout: dynamic header (name/age/city +
program badge — which varies or may be absent + track-state line) + the entered
reason as a `<blockquote>` (`full_ru`) + the bold title «Когда бросила лечение?»
+ calendar + ◀ Отмена. Only the title line is new; the rest is the existing
`show_stage2_calendar` output.

### Track D — ДИФ (укол) `sub_dif` (CONFIRMED)
| Action | Step 1: LLM text | Step 2: calendar |
|---|---|---|
| 💉 Назначить ДИФ (dif_entry) | — | «Когда укол ДИФ?» |
| ✅ Уколола (dif_ok) | — | «Когда уколола?» |
| 📅 Перенести (dif_resc) | «Укажите причину переноса ДИФ» | «На какую дату перенести?» |
| ❌ Не уколола (dif_skip) | «Укажите причину, почему не укололи ДИФ» | «Когда не уколола?» |

### Track D — Перелёт (CONFIRMED)
| Action | Step 1: LLM text | Step 2: calendar |
|---|---|---|
| ✈️ Назначить вылет (flight_entry) | — | «Когда вылет?» |
| ✅ Улетела (fly_ok) | — | «Когда улетела?» |
| 📅 Перенести (flight_reschedule) | «Укажите причину переноса вылета» | «На какую дату перенести?» |
| ❌ Не улетела (not_flown) | «Укажите причину, почему не улетела» | «Когда не улетела?» |

### Прочие (вне треков) — CONFIRMED
| Action | Step 1: LLM text | Step 2: calendar |
|---|---|---|
| ↩️ Вернуть в обзвон — своя причина (return CUSTOM) | «Укажите причину возврата в обзвон» | — |
| 🗑 В архив — своя причина (archive) | «Укажите причину архива» | — |

### DEAD — `sub_analyses_result` screen (verified unreachable, NO text needed)
The analyses RESULT screen (🟢 Готова / 🤒 Лечение / 📅 Перенести / 🔴 Не подходит)
is **unreachable**:
- «Сдала» → `ANALYSIS_SUBMITTED` → `analyses.kind = CLOSED_SUCCESS`
  (`compute_analyses.py:74`).
- `submenu_handler.on_analyses_stage` checks `kind in _ENTRY_KINDS`
  (EMPTY/CLOSED_SUCCESS/CLOSED_NEGATIVE) FIRST → re-opens program-choice/retake.
  The `kind==ACTIVE and submitted_at` result-render branch (`:185-192`) never fires.
- ⇒ **`📅 Перенести результат` (`analyses_result_reschedule_flow`) is a dead orphan**
  — no prompt text; candidate for deletion (separate cleanup). The render
  `sub_analyses_result` + `SubAnalysesResultTemplates` are also dead.
- BUT verdict handlers `verdict_ok/treatment/rejected` are ALIVE — reused by the
  live «🥼 1-й врач» screen (`sub_doctor_1st.py:76-81`). Do NOT delete them.

So analyses = ONE live screen «ждём приёма» (Сдала / Перенести приёма / Не пришла /
◀ Назад). No «лечение» / «перенести результат» under analyses.

## Bug 4 — delete the dead `sub_analyses_result` screen (SAFE cleanup)
Remove the unreachable screen + its unique orphan flow. **Critical: the verdict
buttons share handlers/actions with the LIVE «🥼 1-й врач» screen — deleting those
breaks the doctor.** Strict delete/keep list:

**DELETE (dead, no other caller):**
- `render/sub_analyses_result.py` — whole file (`build_sub_analyses_result_text`,
  `build_sub_analyses_result_keyboard`, `fire_and_forget_sub_analyses_result_render`).
- `SubAnalysesResultTemplates` (in `analysis_templates.py`) — incl. `btn_verdict_ok`
  /`btn_verdict_treatment`/`btn_verdict_rejected`/`btn_result_reschedule`
  (these feed ONLY the dead keyboard; the doctor screen uses `SubDoctor1stTemplates`).
- `handlers/track_b/analyses_result_reschedule_flow.py` — whole file + its import &
  `parent.include_router(create_analyses_result_reschedule_router())`
  (`handlers/__init__.py:83-85, 314`).
- `TrackBSubAction.RESULT_RESCHEDULE` (`callbacks.py:221`) — unique to the dead flow.
- In `submenu_handler.on_analyses_stage`: drop the `if track_b.submitted_at is not
  None: fire_..._result_render` branch (`:185-192`); since `ACTIVE` always implies
  not-submitted, render `sub_analyses_waiting` unconditionally.
  **⚠️ COMBINE WITH BUG 5 — this is ONE edit, not two.** Bug 4 deletes the dead
  `submitted_at→result` branch here; Bug 5 rewrites the remaining waiting render to
  read `card.analyses` (not `track_b`). Both touch the SAME `on_analyses_stage` block
  → the plan MUST do them as a single coordinated change (delete the dead branch +
  point the waiting render at `card.analyses`), never as two separate passes that
  conflict.
- Remove `fire_and_forget_sub_analyses_result_render` from `_drain_all_renders`
  (mock_server/E2E drain list) and delete any tests targeting the result screen.

**KEEP — do NOT delete (shared with live doctor screen):**
- `verdict_ok.py`, `verdict_treatment_flow.py`, `verdict_rejected_flow.py` handlers.
- `TrackBSubAction.VERDICT_OK / VERDICT_TREATMENT / VERDICT_REJECTED` + their router
  registrations — fired from `sub_doctor_1st.py:76-81`.
- `TrackBSubAction.RESULT_BACK` — also used by the doctor sub-card (`sub_doctor_1st.py:80`).

After deletion: verify drift-lock/cancel-handler tests + `grep RESULT_RESCHEDULE`
returns nothing, and `🥼 1-й врач` still renders & its verdicts still work.

## Bug 5 — Track-B stage sub-cards render from the wrong fold (crash + empty screen)
NOT fixed by Bug 4 — these are on LIVE screens, a separate, systemic issue.

### Symptom
- **🧪 Анализы** — clicking it on some contacts (repro: dev contact 55) silently
  does nothing. Background render dies: `AssertionError` at
  `sub_analyses_waiting.py:50` (`assert state.appointment_date is not None`).
  Fire-and-forget render → no user-facing error (violates "no silent failure").
- **🥼🥼 2-й врач** — same root, softer symptom: when its fold diverges from
  `track_b`, `sub_donor_verdict.py:55-62` finds `state.donor_verdict_at is None`,
  logs `sub_donor_verdict_no_date`, and renders a **header-only / empty** sub-card
  (no date, degraded) instead of crashing.

### Root cause (verified by code + events)
`PotentialCardData` carries the OLD monolithic `track_b: AnalysisTrackState`
(`card_data.py:45`) AND the S32 per-stage folds layered on top:
`analyses`/`treatment`/`doctor_1st`/`doctor_2nd` (`card_data.py:47-50`, built by
`compute_analyses` / `compute_treatment` / `compute_doctor_*` in
`card_service.py:64-71`). The submenu DISPATCH was migrated to gate on the
per-stage folds, but the RENDERS were only **half-migrated**: «🥼 1-й врач» reads
its own fold (`sub_doctor_1st.py:48` `card.doctor_1st.scheduled_date`), the other
three still take `state=track_b`. When a stage is independently active while
`track_b`'s dominant state sits elsewhere, the two disagree → crash (🧪) or empty
screen (🥼🥼).

For contact 55: `analyses` = ACTIVE + appointment 17 июн (from a retake
`action_scheduled`), but `track_b.appointment_date = None` → the waiting render's
assert fails. Contributing data-corruption: an LLM clarification («Уточните:
сопли…») got saved as real `analysis_result`/`action_scheduled` events (events
930/931/935/936) instead of being shown to the manager with confirm/edit buttons.

### Full audit — the mismatch is Track-B-only (verified across every action)
| Action | Gate fold | Render reads | Verdict |
|---|---|---|---|
| 🧪 Анализы (waiting) | `card.analyses` | **`track_b`** (`assert appointment_date`) | **CRASH** |
| 🥼🥼 2-й врач | `card.doctor_2nd` | **`track_b`** (`donor_verdict_at`) | **empty screen** |
| 🤒 Лечение | `card.treatment` | **`track_b`** (`assert treatment_end_date`) | latent — does not diverge today (treatment is always the dominant `track_b` state once active), but reads the wrong fold |
| 🥼 1-й врач | `card.doctor_1st` | `card.doctor_1st` | **OK — the reference pattern** |
| 🩸 Месячные / 🥤 Кок | `card.period` / `card.coke` | same fold (`state=period`/`coke`, `track_a/dispatcher.py:88-127`) | OK |
| 🔘 Другое | `card.track_c` | same fold (`state=track_c`, `track_c/dispatcher.py:86-96`) | OK |
| ✈️ Диф / Перелёт | `card.track_d` | `card.track_d` (`sub_dif.py:50`) | OK |
| 📦 Архив (вылет) | — | flow, not a stage sub-card | OK |
| 📞 Обзвон (call_bot) | — | single fold, no per-stage split | OK |

**Why only Track B:** only Track B was split into independent per-stage folds on
top of the surviving monolithic fold. Track A/C/D each have ONE fold used for both
gate and render → nothing to diverge. Так что фича трогает ровно **3 экрана Track B**.

### Invariant to record (manager domain rule)
**Лечение стартует ТОЛЬКО от 1-го врача** (вердикт «нужно лечение» → лечение
становится активным и главным этапом). Поэтому 🤒 сегодня и не расходится — но
экран всё равно переводим на свой счётчик ради единообразия и защиты от регрессий.

### Fixes
1. **Every stage sub-card renders from its OWN per-stage fold** — the uniform rule,
   matching «🥼 1-й врач». Migrate the three lagging renders off `track_b`:
   - `sub_analyses_waiting` → `card.analyses` (appointment_date; retake colour from
     `card.analyses.is_retake`; full_ru/uz from `card.analyses`).
   - `sub_treatment` → `card.treatment`.
   - `sub_donor_verdict` → `card.doctor_2nd`.
   Drop the `state: AnalysisTrackState` (track_b) parameter from these renders; pass
   `card` and read the per-stage fold, exactly like `sub_doctor_1st`/`sub_dif`.
2. **Drift-lock test** — assert NO stage sub-card render consumes `track_b`
   (source-grep on the render modules), so this can never silently regress again.
3. **Replace each `assert` with a graceful None-safe fallback** — never crash a
   render on missing data; render a safe placeholder (like `sub_doctor_1st`'s
   `body = "🥼"`) so no silent fire-and-forget death.

---

## Bug 6 — wrong circle colour on stage sub-cards (active shows 🟢/❌ instead of 🟡/🟠)
A separate bugfix. Noticed on analyses; track-wide.

### Intended scheme
- 🟡 — action ongoing, due today or later (`expected >= today`).
- 🟠 — action ongoing, **overdue / просрочка** (`expected < today`).
- 🟢 — action finished OK.  ❌ — action finished negatively.

### Root cause (verified by code)
`status_circle(expected, today, prev_close)` (`track_line.py:30-35`) short-circuits:
if `prev_close is not None` it returns 🟢/❌ **by reason and ignores the date** — only
correct for genuinely CLOSED lines. But every ACTIVE stage sub-card passes the
**carried-forward** `prev_close_reason`:
`sub_analyses_waiting:51`, `sub_period:47`, `sub_other:52`, `sub_treatment:52`,
`sub_dif:52`, `sub_final_new:52`.
When a stage had a prior cycle, its outcome is carried into the new active state
(analyses retake → `prev_close_reason="retake"` at `analysis.py:181`, and "retake"
∈ `_SUCCESS_REASONS` `track_line.py:19-27`; a new `period_waiting` after a started
cycle → `period.py:332`; reschedules; etc.). So an ONGOING action renders 🟢
(success-carryover) or ❌ (negative-carryover), masking the real 🟡/🟠 — **and the
overdue 🟠 is lost too**. Intermittent ("бывает"): a first cycle has
`prev_close_reason=None` → colour is correct.

### Why the list is right but the sub-card is wrong
LIST lines colour ACTIVE states by date only — `status_circle(date, today)` WITHOUT
`prev_close` (`track_b_analyses_line.py:24`, `track_a_line.py:113`, coke active
`track_a_line.py:65`) → 🟡/🟠. The sub-cards pass `prev_close` → 🟢. Visible
inconsistency between the same contact's list row and its opened sub-card.

### Exact fix sites (6 calls — verified, track-wide)
Each active sub-card passes a carried `prev_close` whose value (confirmed in the
folds) forces the wrong colour. Drop the third argument → `status_circle(date, now)`.

| File:line | Current call | Carried value on ACTIVE → wrong colour |
|---|---|---|
| `sub_analyses_waiting.py:51` | `status_circle(state.appointment_date, now, state.prev_close_reason)` | `"retake"` → 🟢 (`analysis.py:181`) |
| `sub_period.py:47` | `status_circle(state.expected, now, state.prev_close_reason)` | `"period_started"` → 🟢 / `"period_cancelled"` → ❌ (`period.py:358/378`) |
| `sub_other.py:52` | `status_circle(state.end_date, now, state.prev_close_reason)` | `"done"` → 🟢 / `"other_cancelled"` → ❌ (`other.py:130/158`) |
| `sub_treatment.py:52` | `status_circle(state.treatment_end_date, now, state.prev_close_reason)` | `"treatment_completed"` → 🟢 / else → ❌ |
| `sub_dif.py:52` | `status_circle(d.dif_date, now, d.dif_prev_close)` | `"injected"` → 🟢 / `"skipped"` → ❌ (`dif.py:59/65`) |
| `sub_final_new.py:52` | `status_circle(d.flight_date, now, d.flight_prev_close)` | `"flown"` → 🟢 / `"not_flown"` → ❌ (`dif.py:97/103`) |

### Fix — ONE reusable helper for all 6 (single source of truth)
Sub-cards are shown ONLY for ACTIVE stages → colour the circle **by date alone**.
Extract a single intent-revealing helper next to `status_circle` (in `track_line.py`)
that has NO `prev_close` parameter — so a closing reason can never reach an active
circle by construction:

```python
def active_circle(due: date, today: date) -> str:
    """Circle for an ACTIVE stage: 🟡 upcoming / 🟠 overdue. Never 🟢/❌."""
    return "🟡" if due >= today else "🟠"
```

(This is exactly the `prev_close=None` branch of `status_circle` today, just named
and reused.) Point ALL 6 active sub-cards at it:
`sub_analyses_waiting:51`, `sub_period:47`, `sub_other:52`, `sub_treatment:52`,
`sub_dif:52`, `sub_final_new:52` → `active_circle(<date>, now)`.

Why a helper, not "drop the 3rd arg in 6 places":
- Single source of truth + intent-revealing name (`active_circle` = "this is the
  active stage").
- **Cannot regress** — the signature has no `prev_close`, so no one can pass a
  closing reason into an active circle again.
- Do NOT change `status_circle` itself — it sees only a date + reason and cannot
  tell active from closed; closed LIST lines legitimately pass `prev_close`
  (past date → 🟢/❌) and must keep working. The render knows the screen is active,
  so it picks `active_circle`.

Verified by running the current function: `status_circle(future, today, "retake")`
→ 🟢 (wrong); `active_circle(future, today)` → 🟡, `active_circle(past, today)` → 🟠.

### Drift-lock test
Assert the active sub-card renders call `active_circle` (never `status_circle`),
source-grep over the 6 render modules — so the fix can't silently regress.

### Test
For an ACTIVE state with a non-None carried `prev_close_reason` AND an
upcoming/overdue date, assert the sub-card circle is 🟡/🟠 (not 🟢/❌). Cover at
least retake-analyses (upcoming → 🟡, overdue → 🟠) + a post-success period.

### Relation to Bug 5
Same sub-card renders. Once Bug 5 moves them onto their per-stage folds, this colour
fix lands in the same functions — plan them together but they are independent fixes.

---

## Bug 7 — success popup never shows on «↩️ В обзвон» / «🗑 В архив» (templates exist)
A separate bugfix. Verified by code + contrast with working popups.

### Symptom
After confirming `[✅ Да]` on return-to-обзвон or archive, the contact IS
returned/archived and the list repaints, but the confirmation popup
(«↩️ Вернули в обзвон» / «🗑 В архиве») never appears — even though the templates
exist and are assigned.

### Root cause (verified by contrast)
Both success handlers set the popup via the DEFERRED callback answer
(`@flags.callback_answer(pre=False)` → `callback_answer.text = …`), which fires
only AFTER the handler returns:
- `return_flow._return_and_render:805` → `MainCardTemplates.popup_returned_to_queue()`
- `archive_flow._archive_and_render:924` → `MainCardTemplates.popup_archived()`

But during the handler BOTH paths **destroy the callback's source message**:
`on_confirm_yes` deletes the `confirmation_msg` bearing `[✅ Да]`
(`return_flow:544-547`, `archive_flow:651-654`), then `repost_list_fresh` / `repost`
**deletes the old card message and SENDS a new list message** (`repost.py:51-56`).
When the deferred answer finally fires, the originating message is gone → Telegram
drops the toast.

Contrast (why other popups work):
- `popup_dif_injected` (`dif_ok_picker.py:103`), `popup_flown` (`fly_ok_picker.py`),
  transfer `success` (`transfer_flow.py:152`) render via **edit-in-place**
  (`fire_and_forget_card_render(msg_id=…)` / `render_list(msg_id=…)`) → the message
  persists → their deferred toast shows.
- All block popups (`popup_no_ready_reason`, `popup_blocked_by_rejected`, …) set
  `.text` and `return` immediately, no repost → show.
- Even the error path here (`popup_save_failed_retry`, `return_flow:786` /
  `archive_flow:890`) `return`s BEFORE the repost → that toast works.
⇒ The ONLY two popups that fail are the two that repost (delete source) BEFORE the
deferred answer. Exactly matches the report (both archive AND return).

### Fix
The popup must fire on the **`[✅ Да]` press** (`on_confirm_yes` — the YES button on
the return / archive confirmation card). Answer that callback **explicitly, before the
destructive delete/repost**, not via the deferred `pre=False` mechanism. Restructure
each `on_confirm_yes`:
1. Do the write first (`return_to_queue` / archive).
2. `await cb.answer(<success text>, show_alert=True)` — while the source message
   (the card bearing `[✅ Да]`) still exists. `show_alert=True` (a terminal action
   deserves a modal the manager dismisses; cannot be missed during the list repaint).
3. THEN delete the confirmation/CLI messages and `repost` the list.
4. **Remove `@flags.callback_answer(pre=False)` from these two `on_confirm_yes`
   handlers** and drop the trailing `callback_answer.text = popup_…()`. Otherwise the
   middleware fires a SECOND (empty) `answerCallbackQuery` after the handler — harmless
   (Telegram ignores the duplicate) but unclean. Explicit `cb.answer` in step 2 is now
   the single answer for the `[✅ Да]` press.
The write-failure path already answers before returning — keep it, but likewise prefer
an explicit early `cb.answer`.

### General rule + test
**Any handler that reposts (deletes its own callback's source message) MUST answer
the callback BEFORE the repost — never rely on the deferred `pre=False` answer.**
Test: on confirm-yes for return + archive, assert `answerCallbackQuery` is called
with the success text (mock-server records it) and that it happens before the
source-message delete. Add to the repost handlers a small checklist note.

---

## Bug 8 — confirm screen wrongly shows «Дождитесь ответа модели» (should be «use buttons»)
A separate bugfix. Verified by code. Solution = option B (split the state).

### Symptom
On the LLM confirm card (`✅ Подтверждаю` / `✏️ Исправить` / `◀ Отмена`) the draft is
already shown and the model is idle. If the manager types text instead of pressing a
button, the bot replies «❗Дождитесь ответа модели». It should behave like every other
button-only screen: «👆 Используйте кнопки меню» + the standard 3s auto-delete of BOTH
the stray text and the reply (content-filter transient-reply rule).

### Root cause (verified)
One FSM state `waiting_llm_review` covers TWO phases:
- **Phase A — streaming:** set at `text_input_cli.py:139-140` BEFORE
  `fire_and_forget_stream` (`:149`); the model streams into a **buttonless**
  `send_message_draft` bubble (`libs/services/claude_streaming.py` — no `reply_markup`).
- **Phase B — confirm card:** rendered at `text_input_cli.py:243` in the SAME state
  (state never changes); the `✅/✏️/◀` buttons appear only here.
The content rule for `waiting_llm_review` (`handlers/__init__.py:241-249`) is a block
rule with `translation_in_progress` — correct for Phase A, wrong for Phase B. One
static rule can't tell the phases apart, so the busy message leaks onto the confirm card.

### Fix — option B: split the state (minimal churn)
Add a dedicated BUSY state for the streaming window and KEEP `waiting_llm_review` as the
CONFIRM-card state. Because the streaming draft is buttonless, the 21 confirm/edit/cancel
handlers (which all filter `waiting_llm_review`) never fire during streaming → they stay
UNCHANGED.

Naming convention (drives the `.replace()` state machine in `text_input_cli.py`):
`waiting_input` → (type) → **`waiting_normalizing`** (NEW; model streaming) →
`waiting_llm_review` (confirm card; model idle).

1. **States** — add `waiting_normalizing = State()` to EVERY text-input SG (the 21 in
   `_TEXT_INPUT_GROUPS`, `handlers/__init__.py:202-225`). Keep `waiting_input` +
   `waiting_llm_review`.

2. **`libs/flows/text_input_cli.py` transitions:**
   - `:139-140` — set busy BEFORE streaming: `replace("waiting_input", "waiting_normalizing")`.
   - `:175-176` guard — check `"waiting_normalizing"` (was `"waiting_llm_review"`).
   - Success branch, AFTER the confirm card is rendered (~`:243`) — busy → card:
     `current.replace("waiting_normalizing", "waiting_llm_review")` + `set_state`.
   - First-normalization error branch (`:179-209`) — also set the CARD state
     `waiting_llm_review` (model stopped → its rule shows «use buttons» and the Cancel
     button on the error card works).
   - Clarification branch (`:254-256`) — `replace("waiting_normalizing", "waiting_input")`
     (was `"waiting_llm_review"`).
   - Leave `handle_confirm_callback`'s post-confirm Uzbek-translation path (which uses
     `NormalizerLockSG.waiting_translation`, incl. its error block ~`:331-365`) UNCHANGED.

3. **Content rules — `handlers/__init__.py::_register_text_states`:**
   - Register `waiting_normalizing` → block rule (`allowed=frozenset()`) with
     `ContentFilterTemplates.translation_in_progress` («Дождитесь ответа модели») — model busy.
   - CHANGE the `waiting_llm_review` rule's message from `translation_in_progress` →
     `ContentFilterTemplates.use_menu_buttons` («👆 Используйте кнопки меню»). Still
     `allowed=frozenset()` (block all) — only the message changes.
   - Keep `NormalizerLockSG.waiting_translation` → `translation_in_progress` (post-confirm
     translation busy window) unchanged.

4. **Handlers — NONE change.** Confirm/edit/cancel stay on `waiting_llm_review`; none may
   filter `waiting_normalizing` (verify by grep — the streaming draft is buttonless).

### Drift-lock test (`tests/libs/middleware/test_content_filter_drift.py`)
- Include `waiting_normalizing` in the StatesGroup walk; update the source-grep count and
  the "every waiting state registered" assertion to cover all THREE states.
- Keep `test_waiting_llm_review_states_block_all_content` (card still blocks all; message
  is now `use_menu_buttons`); add the twin assertion that `waiting_normalizing` blocks all
  with `translation_in_progress`.

### Behaviour after fix
- Streaming (model printing): stray text → «❗Дождитесь ответа модели» (correct).
- Confirm card (model idle): stray text → «👆 Используйте кнопки меню» + both messages
  auto-delete after 3s — exactly like other button screens.
- Clarification (❓) path unchanged (already returns to `waiting_input`).

### Verify assumption (call it out in the plan)
`stream_to_draft` uses `send_message_draft` with NO `reply_markup` → no buttons during
streaming → confirm/edit/cancel never fire in `waiting_normalizing`. If a future change
adds a cancel button to the streaming draft, cancel handlers must also accept
`waiting_normalizing`.

---

## Bug 9 — unify the contact ANKETA block in `libs/` (Обзвон + Потенциальные)
Same data (name/city/age/height/weight/children/cesarean/blood), TWO drifted renderers.

### Current state (the duplication)
- **Обзвон** — `call_bot/features/trainee/templates/contact_card.py::contact_card`
  (`:31-71`): title «📋 Карточка контакта», phone block on top, label-per-line
  (`🎂 Возраст: 23`, `📏 Рост: 165 см`, `⚖️ Вес: 45 кг`, `👶 Детей`, `🏥 Кесарево`,
  `🩸 Группа крови`), each field shown when `is not None` (0 IS shown). NO BMI.
- **Потенциальные** — `potential/.../render/header.py::build_main_card_header` +
  `render/bmi.py`: compact — `👩 {name}` bold, `23 лет 📍 город` combined,
  `📏 165/45 (ИМТ 16.5 ❗⬆️4кг)` inline, blood/cesarean/children in ONE line and
  ONLY if `>0`, phone block AFTER the anketa. Computes BMI.

### Decision — ONE shared block, обзвон label-per-line style
Extract `libs/templates/anketa_block.py` with `format_anketa_block(...)`, used by BOTH
cards. Canonical layout (label-per-line):
```
{title}
{phone block}            ← libs/templates/phone_block.py — ALREADY shared, unchanged; ON TOP for both
👤 {name}
🏙 {city}
🎂 Возраст: {age}
📏 Рост: {height} см
⚖️ Вес: {weight} кг
📊 ИМТ: {bmi} {⬆️ +N кг | ⬇️ −N кг | <nothing if normal>}
👶 Детей: {children}
🏥 Кесарево: {cesarean}
🩸 Группа крови: {blood}
```
Rules:
- **Title:** обзвон → «📋 Карточка контакта»; потенциальные → «📋 Анкета» (param).
- **Phone block ON TOP** (under the title) for BOTH. Потенциальные moves it up (was
  after the anketa). The phone block itself is untouched (icons/links 📞⭐💬📱 @username).
- **Render a line ONLY when its field is present (`is not None`).** `0` is a value →
  shown (`👶 Детей: 0`); a missing/None field → the line is omitted entirely. (If nothing
  is filled, nothing is drawn — per owner: "не указано → не рисовать".)
- **BMI line — in BOTH cards**, only when BOTH height & weight are present. Format
  `📊 ИМТ: {bmi:.1f}` + suffix: `bmi < 18` → `⬆️ +{gain} кг`; `bmi > 33` →
  `⬇️ −{lose} кг`; normal → no suffix. **NO «!».** Thresholds 18/33 and the
  gain/lose delta (round to nearest kg, distance to the threshold weight) come from the
  current `bmi.py`. If height OR weight missing → NO BMI line at all.
- **Name** plain `👤 {name}` (drop the potential bold-`👩` style).
- **Age + city** = TWO separate lines (drop the combined `23 лет 📍 город`); icons
  `🏙` city, `🎂 Возраст:` age — exactly as обзвон today.
- All labels bilingual via `_t` (reuse обзвон's existing `Возраст/Рост/Вес/Детей/`
  `Кесарево/Группа крови/см/кг`); move those strings into the libs block.

### Scope — MAIN card only
This unifies the MAIN-card anketa. Потенциальные **sub-card** headers
(`build_subcard_header` — compact name+age/city+program) are a different, smaller header
and stay AS-IS. After the shared anketa block, потенциальные still appends its own
`🎯 program` line + track-state lines + buttons (unchanged).

### Files
- NEW `libs/templates/anketa_block.py` — `format_anketa_block(*, title, contact-fields…, phones)`.
  Internally: `format_phone_block(phones)` on top + `format_bmi_line(height, weight)`.
- MOVE `potential/.../render/bmi.py` → `libs/templates/` as `format_bmi_line`; change to
  a standalone line + `⬆️/⬇️` without «!».
- `call_bot/.../templates/contact_card.py::contact_card` → delegate to
  `format_anketa_block(title="📋 Карточка контакта", …)` (adds the BMI line).
- `potential/.../render/header.py::build_main_card_header` → delegate to
  `format_anketa_block(title="📋 Анкета", …)`, then append `🎯 program`; the caller still
  appends track lines. Drop the compact age/city/BMI/blood-line helpers it replaces.

### Tests
- UZ-branch test for the shared block.
- Drift-lock: BOTH cards call `format_anketa_block` (no project-local anketa renderer left).
- BMI: `<18` → `⬆️+N`, `>33` → `⬇️−N`, normal → none, missing height/weight → no line.
- Field presence: `None` → line omitted; `0` → line shown.

### Phase
Phase A (card rendering). Touches BOTH `call_bot` and `potential` — it's a shared-libs
refactor, no DB/webapp.


---

## Specs to sync — manager + system PAIR (FINAL task of Execute)
Per CLAUDE.md §SPEC SYNC every touched feature owns a PAIR: `docs/potential/<f>.md`
(manager, clean RU/UZ) + `docs/potential/system/<f>.md` (technical). Refresh ALL of:

| Bug | Manager spec(s) | System twin(s) | Delta |
|---|---|---|---|
| Bug 3 | `track-a.md`, `track-b.md`, `track-c.md`, `track-d.md`, `terminal.md` | matching `system/` | per-action prompt texts per step (tables above); replace the generic «Введите текст…» |
| Bug 4 | `track-b.md` | `system/track-b.md` | remove ALL mention of the analyses RESULT screen (🟢 Готова/🤒 Лечение/📅 Перенести результат) — it never existed for the manager; analyses = one «ждём приёма» screen |
| Bug 5 | — (no manager-visible change: crash/empty-screen gone) | `system/track-b.md`, `system/main-card-subcards.md` | each stage sub-card renders from its own per-stage fold, not `track_b` |
| Bug 6 | `track-a.md`, `track-b.md`, `track-c.md`, `track-d.md`, `main-card-subcards.md` | matching `system/` | circle legend on ACTIVE stages: 🟡 ждём / 🟠 просрочка / 🟢 завершено / ❌ отказ |
| Bug 7 | `terminal.md` | `system/terminal.md` | the confirm popup «↩️ Вернули в обзвон» / «🗑 В архиве» actually shows on `[✅ Да]` |
| Bug 8 | `llm-normalization.md` | `system/llm-normalization.md` | manager-facing stray-TEXT behaviour: while the model is typing → «❗Дождитесь ответа модели»; on the confirm card (✅ Подтвердить / ✏️ Исправить / ◀ Отмена) → «👆 Используйте кнопки меню» + the stray message auto-deletes. The three BUTTONS always work regardless (this rule fires only on typed text, never on a button press) |
| Bug 9 | `potential/main-card.md` **and** `call/calling.md` | `potential/system/main-card.md` + `call/system/calling.md` | unified anketa block (label-per-line, phones on top, title «Анкета»/«Карточка контакта»), standalone BMI line `📊 ИМТ: X ⬆️/⬇️ N кг` on BOTH cards; field omitted when its value is None, shown when 0 |

⚠️ Bug 9 spans BOTH projects — sync `docs/call/calling.md` (обзвон card) AND
`docs/potential/main-card.md` (potential card) + both `system/` twins.
