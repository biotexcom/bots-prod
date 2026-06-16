# Design — report detailed-rows coverage hardening (+ optional enum cleanup)

**Date:** 2026-06-16
**Project:** potential
**Status:** scoped (design only — Plan + Execute pending)
**Origin:** deferred follow-ups from the `report-polish` post-work PR-review
(pr-test-analyzer Important findings #1/#2; type-design suggestions #6/#8c) + a
dev-test display bug found 2026-06-16 (Part C below).

---

## Part C — fix the 🔖 emoji that renders as tofu in Excel (dev-test 2026-06-16)

The «📊 Сбои» (failures) table header column **«🔖 Отменено»** (`FailureColumn.CANCELLED`)
and the **🔖** funnel column show as boxes/«иероглифы» in the owner's Excel viewer. The
code writes the CORRECT bytes (`'🔖 Отменено'`, U+1F516 + Cyrillic — verified), so this
is NOT data corruption — the **🔖 (U+1F516) glyph is absent from that Excel font** while
the other report emoji (🌙💊🧪🤒🥼💉✈️🆕) render. Fix: in
`potential/services/report/templates/summary.py` replace 🔖 in BOTH labels (the
`FailureColumn.CANCELLED` failure label AND the matching funnel column) with a glyph that
renders reliably in Excel and is sensible for "cancelled" (pick during Execute; 🔖
"bookmark" is also semantically odd for «Отменено»). This changes the .xlsx output →
**update the golden snapshot + the RU/UZ "All strings" table** in the same task; it is a
drift-locked spec change, NOT an inline hack.

NOTE (owner decision 2026-06-16): the «Источник = —» for form/manually-added girls is NOT
a bug to fix — the entry method already shows in the «Заявка» column («Добавлена
вручную»). Leave as-is.

---

## 0. TL;DR for the executing session

Two INDEPENDENT pieces. They can ship separately. Do **Part A first** (real value);
**Part B is OPTIONAL and the owner already leaned toward skipping it** — do Part B
ONLY if explicitly told to.

- **Part A (DO THIS):** the report's per-girl row builder
  `potential/services/report/detailed_rows.py` is a ~20-branch dispatch over
  `EventType`. The golden snapshot test exercises only ~9 of the ~21 event types,
  so **~12 branches that map an event → (icon, date, status) run in ZERO tests**.
  A bug there (wrong icon / wrong date-key / wrong status emoji / wrong COKE day
  math) ships a wrong Excel cell silently. Part A = add focused unit tests, one per
  uncovered branch, asserting the exact `RowOut` cells. **No production code change
  expected** — this is test-only hardening. If a test reveals a real bug, fix the
  bug in the same task and note it.
- **Part B (OPTIONAL, owner-skippable):** cosmetic refactor of golden-locked
  builder code — replace stringly-typed status emoji with an enum, and make the
  `exits`/`programs` summary columns enum-keyed like `funnel`/`failures`. **Zero
  output change** (golden stays byte-identical). Pure tidiness. Owner already chose
  to skip the sibling status-enum item (#6) as "churns golden-locked builder code".

---

## 1. Background — how the report is built (read this first)

The report is an `.xlsx`. `PipelineReportService` (potential) pulls each pipeline
girl + her `candidate_events`, folds them, and builds:
- summary sheets (`report/summary_tables.py`), and
- one detailed sheet per manager where **each girl's history is a sequence of rows**
  built by `report/detailed_rows.py::build_detail_rows(contact, events, *, now, folded)`.

`build_detail_rows` (line 115) walks the events chronologically. The core is a big
`if/elif et == EventType.X:` dispatch (lines 176–498). Each branch either **opens a
stage block** (a scheduled action) or **closes one** (`_close(...)` → sets the
`closed` date + `status` emoji). After the walk, `_apply_coke_state` (line 500) and
`_apply_open_status` (line 514) stamp live status on still-open stages, then
`_flatten` (line 554) emits `RowOut` rows.

`RowOut` (frozen, `kw_only`) has 14 string fields, in column order:
`name, source, entry, added, program, action, created, start, day, due, moved,
closed, status, full_text`.

### The golden snapshot (the safety net AND the gap)

`tests/potential/services/report/test_report_golden.py` builds the `.xlsx` from a
**fixed 7-girl fixture** and freezes the exact cell content (RU + UZ). It protects
the COVERED paths from drift. But the fixture only uses these event types (counts):
`ADDED_TO_PIPELINE ×7, ACTION_SCHEDULED ×5 (period_waiting / analysis / doctor_2nd),
ACTION_COMPLETED ×1, ANALYSIS_SUBMITTED ×1, ANALYSIS_DONOR_RESULT ×1 (rejected),
CONTACT_ARCHIVED ×1, CONTACT_JOINED_PROGRAM ×1`.

Everything else in the dispatch is **never executed by any test** → the gap below.

---

## 2. Part A — coverage matrix (the precise to-do)

`EventType` has 21 members. Branch coverage in `detailed_rows.py`:

| Event / branch | detailed_rows ref | Covered today? | By |
|---|---|---|---|
| `ADDED_TO_PIPELINE` (entry / 🆕) | walk | ✅ | golden + unit |
| `ACTION_SCHEDULED` kind `period_waiting` | 176→ | ✅ | golden + `test_closed_period_row_is_green` |
| `ACTION_SCHEDULED` kind `analysis` | ~198 | ✅ | golden + `test_overdue_open_analyses…` |
| `ACTION_SCHEDULED` kind `doctor_2nd` (scheduled) | ~239 | ✅ | golden |
| `ACTION_SCHEDULED` kind **`coke_course`** | ~188 | ❌ | — |
| `ACTION_SCHEDULED` kind **`doctor_1st`** | ~209 | ❌ | — |
| `ACTION_SCHEDULED` kind **`treatment`** | ~222 | ❌ | — |
| `ACTION_SCHEDULED` kind **`other`** | ~249 | ❌ | — |
| `ACTION_EXTENDED` (reschedule subrow) period/analyses | 261 | ✅ | `test_reschedule_subrow…` |
| `ACTION_EXTENDED` for **treatment** | 261 | ❌ | — |
| **`COKE_EXTENDED`** subrow | 278 | ❌ | — |
| **`DIF_RESCHEDULED`** | 288 | ❌ | — |
| **`FLIGHT_RESCHEDULED`** | 310 | ❌ | — |
| `ACTION_COMPLETED` (period_started 🟢) | 332 | ✅ | golden |
| `ACTION_CANCELLED` reason `period_cancelled` | 353 | ✅ | `test_returned_girl…` |
| `ACTION_CANCELLED` reason **`stopped_coke`** (auto→🟢 vs manual→❌) | 362 | ❌ | — |
| `ACTION_CANCELLED` reason **`not_treated`** (❌) | 377 | ❌ | — |
| `ACTION_CANCELLED` reason **`treatment_completed`** (🟢) | 379 | ❌ | — |
| `ACTION_CANCELLED` reason **`other_cancelled`** | 385 | ❌ | — |
| **`ANALYSIS_RESULT`** (doctor_1st verdict ok 🟢) | 400 | ❌ | — |
| `ANALYSIS_DONOR_RESULT` **rejected** (🔴 `donor_full_*`) | 416 | ✅ | `test_donor_reject…` + golden |
| `ANALYSIS_DONOR_RESULT` **ok** (doctor_2nd verdict 🟢) | 416 | ❌ | — |
| **`DIF_INJECTED`** (🟢) | 432 | ❌ | — |
| **`DIF_SKIPPED`** (❌) | 438 | ❌ | — |
| **`FLOWN`** (🟢 flight close) | 445 | ❌ | — |
| **`NOT_FLOWN`** (❌) | 447 | ❌ | — |
| `CONTACT_ARCHIVED` (🗑 exit row) | 455 | ✅ | golden |
| `CONTACT_RETURNED_TO_QUEUE` (↩️ exit) | 465 | ✅ | `test_returned_girl…` |
| **`CONTACT_REASSIGNED`** (🔄 exit row, target name) | 475 | ❌ (detailed row; summary count IS covered) | — |
| **COKE day math** `_apply_coke_state` (`taken/total`, `total=21×(1+ext)`) | 500 | ❌ | — |
| **COKE open status** `_coke_open_status` (🟡 vs 🟠 at `coke_day > total`) | 543 | ❌ | — |
| **reentry tag** (`previous_queue_return_event_id` → ↪ marker) | grep it | ❌ | — |

**Also verify (could be a real bug, not just a coverage gap):**
`CONTACT_REJECTED` and `CONTACT_NOT_JOINED_PROGRAM` are valid `EventType` members
but appear in NO `et ==` branch in `detailed_rows.py`. Confirm against
`docs/qa/system/report.md` + `docs/potential/system/events-catalog.md` whether they
are intentionally ignored by the row builder (they may be summary-only or
card-only). If they SHOULD render a row and don't → that's a real bug; file it and
fix. If intentional → add a one-line comment in the dispatch saying so + a test
asserting they produce no spurious row.

### COKE math to pin precisely (`_apply_coke_state`, line 500)
```
total = 21 * (1 + extension_count)      # _COKE_BASE_DAYS = 21
taken = coke_total_days or coke_day     # NB: `or` — coke_total_days wins if truthy
main.day = f"{taken}/{total}"           # e.g. "14/21", "30/42" after one extension
```
`_coke_open_status` (line 543): 🟡 while `coke_day <= total`, 🟠 once `coke_day > total`.
Test the boundary (`coke_day == total` → 🟡; `coke_day == total+1` → 🟠), the
`coke_total_days or coke_day` fallback (set one, then the other), and `extension_count`
≥ 1 (so a wrong `(1+ext)` vs `ext` multiplier dies).

---

## 3. Part A — test pattern (use the EXISTING harness; do NOT invent a new one)

Add tests to the EXISTING file `tests/potential/services/report/test_detailed_rows.py`
(do NOT create a parallel file). Reuse the EXISTING fixtures in
`tests/potential/services/report/conftest.py`:
- `make_report_contact(*, id, name, program_type, status, manager_name, ...)` — builds
  a real `ReportContactRow`.
- the module-local `_ev(eid, etype, payload, day)` helper — builds a real
  `CandidateEvent` (real fold, NO mocks).

Call shape (folded is optional — omit it so the function re-folds from events, like
the existing tests):
```python
rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
# then assert exact cells, e.g.:
assert rows[0].action == "💊 ..."      # ActionIcon + word — copy VERBATIM from code
assert rows[-1].status == "🟢"          # or "❌" / "🔴" / "🟡" / f"🟠 N д"
assert rows[0].day == "14/21"           # COKE
assert rows[0].closed == "10.06"        # date renders, never "?"
```

**Where the CORRECT expected values come from (do not guess):**
1. `docs/qa/system/report.md` §«Report shape — column → event source» — the
   column-by-column source of truth (status mapping: success→🟢, negative→❌,
   doctor reject→🔴; `stopped_coke` + `auto_trigger`→🟢; the date-key priority scan).
2. `docs/potential/system/events-catalog.md` — the per-event payload-key catalog
   (which key holds the date for each event: `start_date · scheduled_date ·
   expected_date · donor_expected_at · skip_date · not_flown_date · joined_date ·
   result_date · cancel_date · stop_date · completion_date …`).
3. The `ActionIcon` enum + `action_label()` — copy icon+word VERBATIM (the report
   matches the screens 1:1; a hand-typed label that differs is a test bug).

**Discipline (so a bug isn't cemented as "correct"):** for each branch, derive the
expected cell from the SPEC, not from running the code and pasting whatever it
prints. If spec and code disagree, STOP and report — that's the bug the gap was
hiding.

### Suggested grouping (≈12–15 tests, parametrize where natural)
1. `test_coke_open_row_day_count_and_status` (day math + 🟡/🟠 boundary + extension).
2. `test_coke_stop_auto_is_green_manual_is_fail` (`stopped_coke` auto vs manual).
3. `test_coke_extended_subrow`.
4. `test_treatment_scheduled_and_supplement_label` + `test_treatment_extended_subrow`.
5. `test_treatment_not_treated_is_fail` / `test_treatment_completed_is_green`.
6. `test_doctor_1st_verdict_ok_is_green` (ANALYSIS_RESULT) + `test_doctor_2nd_verdict_ok_is_green` (ANALYSIS_DONOR_RESULT ok).
7. `test_dif_injected_is_green` / `test_dif_skipped_is_fail` / `test_dif_rescheduled_subrow`.
8. `test_flown_is_green` / `test_not_flown_is_fail` / `test_flight_rescheduled_subrow`.
9. `test_other_scheduled` / `test_other_cancelled`.
10. `test_reassigned_exit_row_shows_target`.
11. `test_reentry_tag_rendered` (previous_queue_return_event_id).
12. `test_rejected_and_not_joined_produce_no_spurious_row` (or a real-bug fix if they should render).

### After Part A — close the loop
- Run `pytest tests/potential/services/report/ -q` — golden MUST stay green
  (test-only change ⇒ no output drift).
- Consider extending the golden fixture with 1–2 girls that exercise a COKE course
  and a DIF/flight cycle, so future drift on those branches is also frozen. Keep the
  unit tests too (they assert specific cells; the golden only freezes bytes).
- Update `docs/qa/system/report.md` §«Tests» to mention the new dispatch coverage.

---

## 4. Part B — OPTIONAL cosmetic refactor (owner-skippable; do ONLY if told)

Pure tidiness; ZERO user-visible change; golden stays byte-identical (it's the proof).

1. **Status glyphs → enum.** Replace the ~15 scattered string literals
   (`status="🟢"/"❌"/"🔴"`, and the `🟡`/`🟠 N д` open-status builder) in
   `detailed_rows.py` with a `StatusGlyph` enum (or module constants) — ONE source
   per glyph. `RowOut.status` stays `str` at the spreadsheet boundary; convert at
   emit. (This is the type-design #6 item the owner leaned toward skipping.)
2. **`exits`/`programs` summary columns → enum-keyed.** In `summary_tables.py` the
   `funnel`/`failures` tables already use `FunnelColumn`/`FailureColumn` enums; the
   `exits` (`ex[0..3]`) and `programs` (`prog[0..3]`) tables still use bare index
   arithmetic with the meaning living in a comment. Add `ExitColumn`/`ProgramColumn`
   enums + label maps in `report/enums.py` + `templates/summary.py`, mirroring the
   funnel/failure pattern.

**Acceptance:** golden RU+UZ byte-identical, mypy strict clean, full suite green.
If the golden changes even one byte → the refactor altered behaviour → revert and
rethink (it must be a pure rename/lookup).

---

## 5. Out of scope / explicitly NOT in this phase
- Any change to what the report shows (this is hardening + tidiness only).
- The other deferred review items already handled in report-polish post-work
  (bound CALL_END render, build_and_send guard, deterministic tool apology, Table
  invariant, RowOut kw_only, ToolSignals non-optional) — DONE, do not redo.
- `mode=data` / `clarify` tool tests — already added in report-polish; do not duplicate.

## 6. Gotchas (so the new session doesn't trip)
- **Reuse the existing test file + conftest fixtures** — do NOT create a new test
  module or a second `_ev`/`make_report_contact`. Duplicated fixtures are a rejected
  change (DRY).
- The dispatch branches on **two levels**: `EventType` (the `et ==` chain) AND, for
  `ACTION_SCHEDULED`/`ACTION_CANCELLED`, the **payload `kind`/`reason_code`** string.
  Cover the kind/reason, not just the event type.
- Icons/labels are bilingual via `_t` and read `_lang_var`; assert in the default
  (ru) lang unless a test sets `_lang_var`. Status emoji are language-neutral.
- `build_detail_rows` is locked by `test_rowout_field_count_matches_column_count`
  (RowOut field count == COLUMN_COUNT) — don't change RowOut's shape here.
- A girl who LEFT (archived/returned/reassigned) must NOT get the 💤 idle flag —
  there's existing logic for this; don't regress it when adding exit-row tests.
