# Design — Coke auto-stop = green-on-DIF-only + list expandable bold

Two changes to the Потенциальные render/behaviour, found from a real card (contact 8376, Gulnoza):

- **Part A — coke auto-stop.** Today the КОК (coke) course is auto-stopped by THREE actions
  (DIF injection, flight, donor verdict) and every stop renders a red `❌` with no reason. Owner
  decision (2026-06-17): keep the auto-stop **ONLY on the DIF injection**, render it **🟢 (green)**
  with an **expandable reason** «Причина закрытия: был укол ДИФ», shown identically on
  the card, the list and the idle line. The flight + donor-verdict auto-stops are **removed entirely**.
  The manual coke-stop (trainee, via `coke_stop_flow`) is **unchanged** (stays `❌` with its typed
  reason).
- **Part B — cosmetic.** In the card the expandable accordion renders `**bold**` correctly; in the
  LIST active-stage row the same `**…**` shows as literal asterisks. Fix the list path to convert
  Markdown like the card.
- **Part C — analyses-reschedule button bugfix (already implemented 2026-06-19, bundled here).**
  Prod bug (Aynura, Мирзаева Фаридахон): after a 📅 Перенести reschedule of an analyses appointment,
  the 🟢 Сдала / ❌ Не пришла / 📅 Перенести buttons silently no-op. Root cause + fix in §11; folded
  into this phase so it ships in the same deploy.

Scope: Потенциальные only. One phase. Report surface is OUT of scope (see §7).

## 1. Owner-locked decisions (2026-06-17)

1. **Only the DIF injection auto-stops the КОК.** Flight (`flown`) and donor verdict
   (`record_donor_verdict`) must **NOT** auto-stop the coke anymore — **delete that logic completely**
   (not feature-flag it).
2. **DIF auto-stop renders 🟢 + expandable reason**, everywhere (card / list / idle / sub-card),
   reason text «Причина закрытия: был укол ДИФ» (RU; UZ drafted, reviewed at finalize).
3. **Manual coke-stop unchanged** — `coke_stop_flow` → `period_service.stop_coke` keeps `❌` and the
   trainee's own `full_ru/full_uz` reason in the accordion.
4. **Consequence accepted:** after #1, if the КОК is still ACTIVE at flight / donor verdict it will
   **keep running** until the DIF injection, a manual stop, or natural course finish. In the normal
   flow DIF precedes flight, so the coke is already stopped by then — only the rare "flight without a
   prior DIF" path leaves it active. Owner accepts this.
5. **Render-time green/reason (no DB backfill).** The green glyph + reason are produced at RENDER
   time, keyed on the closing event's `auto_trigger == "dif_injected"` — so OLD DIF-stop events
   (which have no reason text in payload) also render green-with-reason; no migration/backfill.
6. **Historical flown/donor stop events** (already in the DB from before this change) keep rendering
   as `❌` (they are not `dif_injected`) — acceptable, they are history; no backfill.

## 2. Current code map (verified 2026-06-17)

**Writers of `ACTION_CANCELLED` / `reason_code=stopped_coke`:**
- `potential/services/dif_service.py::mark_dif_injected` (~L189) — `auto_trigger="dif_injected"`,
  `stop_date=dif_date`. **KEEP.**
- `potential/services/dif_service.py::mark_flown` (~L237-244) — `auto_trigger="flown"`. **REMOVE.**
- `potential/services/analysis_service.py::record_donor_verdict` (~L651-660) — auto-stop of an active
  coke when the donor verdict is recorded; copies the coke's `full_ru/full_uz`; **no `auto_trigger`
  key**. **REMOVE.**
- `potential/services/period_service.py::stop_coke` (L207) ← handler `coke_stop_flow.py:221` —
  **MANUAL** trainee stop with a typed reason; no `auto_trigger`. **UNCHANGED.**

**Fold:** `potential/services/track_state/period.py::compute_coke` (L221-248) — on `stopped_coke`
builds `CokeState(kind=STOPPED, closed_reason_ru/uz=from payload full/short, closed_event_id=…)`.
It does **NOT** capture `auto_trigger`. `CokeState` lives in `potential/models/track_state.py`.

**Render of a STOPPED coke:**
- Card: `render/track_a_line.py::build_coke_lines` (L89-102) → `❌ 💊 {date} {n/total}`, accordion
  source = `coke.full_ru/full_uz` (empty for DIF-auto-stop → no accordion).
- List active stage: a STOPPED coke is a CLOSED stage → shown via the idle line (below), not as the
  active "main" line.
- Idle/list: `render/idle_line.py` (L60-69) → STOPPED ⇒ `CLOSED_NEGATIVE` ⇒ status `❌` (L195),
  accordion = `closed_reason_ru or full_ru` (empty → none).

**Part B (bold) root cause:**
- Card + idle list expandable → `render/full_text_block.py::format_full_text_block` →
  `md_to_telegram_html` (converts `**bold**`→`<b>`). ✓
- LIST active-stage expandable → `templates/list.py::ListTemplates.row` (L147) uses
  `_html.escape(raw)` — escapes HTML but does **not** convert Markdown → `**` stays literal. ✗

## 3. Target behaviour

### 3.1 Part A1/A2 — remove flight + donor auto-stop
- `mark_flown`: delete the `ACTION_CANCELLED/stopped_coke` append; drop the now-unused
  `previous_coke_event_id` parameter and stop computing/passing it from the flight handler.
- `record_donor_verdict`: delete the `if card.coke.kind == CokeKind.ACTIVE: events.append(... stopped_coke ...)`
  block. The donor verdict event itself is unchanged.
- Result: only `mark_dif_injected` (auto) and `coke_stop_flow` (manual) ever emit `stopped_coke`.

### 3.2 Part A3 — DIF auto-stop = 🟢 + reason, everywhere
- **Fold:** add `closed_auto_trigger: str | None` to `CokeState`; `compute_coke` sets it from the
  stopped_coke event's `payload.get("auto_trigger")`.
- **Reason text:** a bilingual template `CokeTemplates.auto_stop_reason(trigger)` →
  `dif_injected` ⇒ `_t(ru="Причина закрытия: был укол ДИФ", uz="Yopilish sababi: DIF ukoli qilindi")`
  (UZ verbatim-reviewed at the finalize task). Other triggers → empty (none remain after A1/A2).
- **Card** (`build_coke_lines`, STOPPED branch): if `closed_auto_trigger == "dif_injected"` →
  glyph `🟢` and accordion text = `auto_stop_reason("dif_injected")`; else (manual) → `❌` + the
  event's own `full_ru/full_uz` (today's behaviour).
- **Idle/list** (`idle_line.py`, STOPPED branch): if `dif_injected` → classify `CLOSED_SUCCESS`
  (status `🟢`) + reason; else `CLOSED_NEGATIVE` (`❌`) + own reason. (Note: green here means the
  💤 idle line shows `✅`/`🟢`-family per the existing success branch — confirm glyph parity with the
  card during Execute so both read "🟢 done".)
- **Counter `n/total` stays** (e.g. `17/21`).
- The accordion is emitted via the SAME `format_full_text_block` path (Markdown-aware) so the reason
  renders consistently on every surface.

### 3.3 Part B — list active-stage expandable renders Markdown
- `templates/list.py:147`: replace `_html.escape(raw)` with `md_to_telegram_html(raw)` (escapes AND
  converts `**bold**`→`<b>`), matching the card + idle path. No other change.

## 4. Logging (per `.claude/rules/logging.md`)

- **No new event TYPES.** `stopped_coke` still flows from `dif_injected` (+ manual). The removed
  flight/donor stop simply stops emitting an extra `ACTION_CANCELLED` — the flight (`flown`) and
  donor-verdict business events themselves keep their existing `*_started`/`*_completed` logs
  unchanged.
- The service methods touched (`mark_flown`, `record_donor_verdict`) keep their current
  structured-log events; only the inner coke-stop append is removed — verify the methods still log
  start/commit (they do today). No silent path introduced.
- Render is pure (no I/O, no events) — behavioural capture for the manager pressing the DIF/flight
  buttons is already handled centrally by `BehaviourLogMiddleware`; nothing to add.
- **`docs/potential/system/logging-events.md` + `events-catalog.md`** updated: note `stopped_coke`
  is now emitted ONLY by `dif_injected` (auto) and the manual `coke_stop_flow`; flight + donor verdict
  no longer emit it.

## 5. Files affected

| Path | Change |
|---|---|
| `potential/services/dif_service.py` | `mark_flown`: remove coke auto-stop append + unused `previous_coke_event_id` plumbing. `mark_dif_injected`: unchanged (keeps stop). |
| `potential/services/analysis_service.py` | `record_donor_verdict`: remove the coke auto-stop block. |
| flight handler (caller of `mark_flown`) | stop computing/passing `previous_coke_event_id`. |
| `potential/models/track_state.py` | `CokeState`: add `closed_auto_trigger: str | None`. |
| `potential/services/track_state/period.py` | `compute_coke`: capture `auto_trigger` into `CokeState`. |
| `potential/features/potential_pipeline/render/track_a_line.py` | STOPPED branch: 🟢 + reason when `dif_injected`, else ❌ + own text. |
| `potential/features/potential_pipeline/render/idle_line.py` | STOPPED branch: success/🟢 + reason when `dif_injected`. |
| `potential/features/potential_pipeline/templates/` (coke templates) | new `auto_stop_reason(trigger)` `_t(ru,uz)`. |
| `potential/features/potential_pipeline/templates/list.py` (L147) | `md_to_telegram_html` instead of `_html.escape` (Part B). |
| `tests/potential/...` | fold + render + list-bold + UZ branch + removal tests (see §8). |
| `potential/services/track_state/compute_analyses.py` | **Part C (done):** `ACTION_EXTENDED` branch carries `appointment_event_id=ev.id` (was dropped → None). |
| `tests/potential/services/track_state/test_compute_analyses.py` | **Part C (done):** `test_reschedule_keeps_appointment_event_id_live`. |
| `docs/potential/{track-a,track-d,track-b,list}.md` + `system/*` + `system/events-catalog.md` + `system/logging-events.md` | spec sync (§9). |

## 6. Edge cases

1. **Old DIF-stop events (empty payload reason)** — render 🟢 + the fixed reason (render-time map),
   no backfill (this is exactly contact 8376's event 674).
2. **Historical flight/donor stop events** — stay `❌` (not `dif_injected`); history, not touched.
3. **Manual stop** — unchanged: `❌` + the trainee's typed `full_ru/full_uz`.
4. **Coke still active at flight/donor after the change** — stays ACTIVE (owner-accepted, §1.4); no
   stop event written; the active coke line keeps counting until DIF / manual / finish.
5. **DIF injected with no active coke** — no stop event (today's guard `previous_coke_event_id is not
   None` / `kind==ACTIVE`); nothing to render.
6. **UZ surface** — reason renders from the `uz` side of the `_t` pair; list + card both Markdown-aware.

### 8.1 Part C tests (done)
- `test_reschedule_keeps_appointment_event_id_live` — schedule → `ACTION_EXTENDED` keeps the stage
  ACTIVE **and** `appointment_event_id is not None`, and feeding that id back as the next event's
  `previous_event_id` closes the stage cleanly (proves the chain still accepts it).
- The two pre-existing reschedule tests (`test_reschedule_overwrites_full_text`,
  `test_double_reschedule_overwrites_previous`) asserted only text/date — the gap that let the bug
  ship. The new test closes it.

## 7. Out of scope
- **Report** (`services/report/summary_tables.py` L101, `detailed_rows.py` L363 reference
  `stopped_coke`) — not changed in this phase. It will simply receive fewer `stopped_coke` events
  going forward (only DIF + manual). Flagged for a later decision on whether the report's
  "stopped_coke = negative" classification should mirror the new green-on-DIF semantics.

## 8. Tests
- **Fold:** `compute_coke` captures `closed_auto_trigger` from a `dif_injected` stop; `None` for manual.
- **Card render:** DIF-stop → `🟢 💊 {date} {n/total}` + `<blockquote expandable>` with the reason;
  manual stop → `❌ 💊 …` + the typed reason.
- **Idle/list render:** DIF-stop → success/🟢 + reason; manual → ❌.
- **Part B:** a list active-stage expandable containing `**x**` renders `<b>x</b>` (not literal `**`).
- **Removal:** `mark_flown` and `record_donor_verdict` no longer append `stopped_coke` (assert event
  list); an active coke survives a flight / donor verdict.
- **UZ branch:** reason renders the `uz` side under `_lang_var="uz"`.
- Existing coke/list/idle render tests updated to the new glyph.

## 9. Drafted spec changes (finalized as Execute's FINAL task — per spec-sync rule)

**Manager specs (`docs/potential/`):**
- **`track-a.md`** — coke-stop section: a КОК stopped **by a DIF injection** shows **🟢** with an
  expandable «Причина закрытия: был укол ДИФ»; a КОК stopped **manually** shows **❌**
  with the trainee's reason. (RU/UZ strings table gets the new reason pair.)
- **`track-d.md`** — DIF: injecting ДИФ stops the running КОК (now shown green, with the reason).
  Flight: **no longer stops the КОК**.
- **`track-b.md`** — donor verdict: **no longer stops the КОК**.
- **`list.md`** — the КОК-stopped line mirrors the card (🟢 for DIF, ❌ for manual) AND the expandable
  reason renders **bold** like the card (Part B).

**System specs (`docs/potential/system/`):**
- **`system/track-a.md`** — `CokeState.closed_auto_trigger`; render rule (🟢 iff `dif_injected`);
  reason produced render-time from `auto_stop_reason`.
- **`system/track-d.md`** — `mark_flown` no longer writes `stopped_coke`; `mark_dif_injected` still does.
- **`system/track-b.md`** — `record_donor_verdict` no longer writes `stopped_coke`.
- **`system/list.md`** — list expandable uses `md_to_telegram_html` (Markdown-aware), parity with card.
- **`system/events-catalog.md`** + **`system/logging-events.md`** — `stopped_coke` emitters reduced to
  `dif_injected` (auto) + manual `coke_stop_flow`.

Spec-style rules apply (English prose + RU/UZ strings table; the new reason pair sourced verbatim
from the `_t(...)` in code at finalize). No new drift-lock surface beyond the existing potential locks.

## 10. Phasing
Single phase (this design → Plan → Execute → Post-work). No migration. No new dependency.
```/clear``` between steps per the dev cycle. Part C is already coded + tested; the Plan must still
fold it into the TDD task list so Post-work (`/lint` → `/test-quality` → `/audit` → review → commit)
covers it, and it ships in the same master→main deploy as Parts A + B.

## 11. Part C — analyses-reschedule button bugfix (implemented 2026-06-19)

**Symptom.** On prod, manager Aynura reported the 🟢 Сдала button does nothing for Мирзаева
Фаридахон, whose card showed a reschedule note («Не с кем было оставить ребёнка – придёт сдать
анализы на следующий день»).

**Root cause.** The analyses stage tracks a "live appointment anchor" — `AnalysesState.appointment_event_id`
— pointing at the current schedule event. Each action handler (`analyses_submit.py:92`,
`analyses_cancel_flow.py:124`, `analyses_reschedule_flow.py:211`) reads it as the
`previous_event_id` to close/extend; if it is `None` the handler logs
`*_no_active_appointment` and returns silently → the button appears dead.

`compute_analyses` (`potential/services/track_state/period.py`'s sibling
`track_state/compute_analyses.py`) rebuilt the state on `ACTION_EXTENDED` (the reschedule) but
omitted `appointment_event_id`, so it fell back to the model default `None`. The stage stayed
`ACTIVE` (buttons kept rendering), but every button's anchor read `None`. So the bug hit **all
three** analyses action buttons, not just Сдала, and **only after a reschedule**.

The two doctor folds (`compute_doctor_1st/2nd`) already carry the anchor across `ACTION_EXTENDED`
(`scheduled_event_id=ev.id`) — only the analyses fold forgot.

**Fix.** `compute_analyses` `ACTION_EXTENDED` branch now sets `appointment_event_id=ev.id` (same
"advance the anchor to the newest event" convention as the doctor folds; `EventChain` keeps every
chain id in its set, so the new id is a valid `previous_event_id`). One-line change + a regression
test. No DB change, no backfill — state is recomputed from events on every render, so the fix
applies to every already-rescheduled girl the moment it deploys.

**Spec impact.** None manager-facing — this restores already-documented behaviour (the buttons were
always meant to work in the ACTIVE stage). Optional: `system/track-b.md` may note the analyses
appointment anchor survives a reschedule, mirroring the doctor folds' documented convention; the
Plan decides whether that one-line system note is worth adding.
