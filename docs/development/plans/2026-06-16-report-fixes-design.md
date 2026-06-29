# Design — Report fixes (assistant counts + Opus + file rendering + coverage)

**Date:** 2026-06-16
**Projects touched:** qa (assistant) + potential (report code)
**Status:** scoped (design approved by owner; Plan + Execute pending)
**Origin:** dev-test findings 2026-06-16 — (1) the in-bot assistant punts on aggregate
questions + fails manager-name lookup; (2) the Excel report has a 🔖 tofu glyph; (3)
~12 `detailed_rows` dispatch branches have no tests. Owner asked for ONE design.

Two independent PARTS in one phase. **Part A** (assistant) and **Part B** (report file)
touch different subsystems and can be implemented/sequenced independently, but ship
together. The golden-snapshot test is the shared safety net.

---

# PART A — Assistant: `potential_counts` tool + Opus + manager resolution

## A0. Why
1. **Aggregate questions punt + burn budget.** `report_potential mode=data` returns every
   girl's full chain (~15 000 tokens / ~85 girls). For a counting question the model
   drowns, **punts to the file**, and wastes the Agent-SDK budget. → NEW dedicated MCP
   tool **`potential_counts`** returns ONLY per-manager stage counts (~300 tokens), labels
   already in the manager's language. (Semantic/metrics-layer pattern: counting is
   deterministic in code; the model reads ready numbers — the proven way to make a chatbot
   answer analytics reliably.)
2. **Manager not found on script mismatch.** `manager=` is an exact match; DB has `Aynura`,
   owner typed `Айнура` → 0 → false "not found". → Fixed brain-only: the roster (every
   manager's exact pseudonym) is always in `potential_counts`; the model resolves
   `Айнура`→`Aynura` and passes the exact name. NO code change to the filter.
3. **Assistant → Opus 4.8** (owner decision). One-line config flip. The metrics tool still
   matters on Opus: more reliable AND cheaper (300 tokens, not 15 000).

## A1. The full flow
```
MANAGER: "how many girls are at the flight stage now, across all managers?"
   │
BOT ── spawns ──► Claude assistant (Opus 4.8)
   │   sees TOOL LIST:  report_potential (file / full data) ·
   │                    potential_counts (READY per-manager stage counts)  ◄── metrics
   │   routes "aggregate → potential_counts"  ──► in-process MCP call
   │        CODE potential_counts:
   │          1. ONE DB pull (reuse _pull)
   │          2. fold each girl → current stage (reuse _furthest_stage_rank + priority_group)
   │          3. COUNT manager × stage          ◄── count IN CODE
   │          4. label with human _t(ru/uz): flight → "✈️ Вылет"/"✈️ Uchish"  ◄── headers here
   │        → tiny JSON (~300 tokens):
   │          { "Aynura": {"now":{"✈️ Вылет":1,…}, "period":{…}}, "Kamola":{…} }
   │   Claude READS the number (does NOT count) → answers in the manager's language
MANAGER ◄── "Сейчас на вылете: Айнура — 1, Камола — 0. Всего 1 у 1 менеджера."
```
Labels become human words at **step 4 inside the tool** (`SummaryTemplates._t`), so the
model never sees a DB/code key.

## A2. New tool `potential_counts`
SEPARATE MCP tool (NOT a 3rd `mode` on `report_potential`) — the model picks by name; the
model already mis-picked a mode on dev. **Domain-scoped naming (MANDATORY):** name + first
words of the description bind it to **Потенциальные** (MCP2 will add `obzvon_counts`).
Registration = same pattern as `report_potential` (`register()` at provider import;
`roles=frozenset(ManagerRole)`). Input schema: `start`/`end` (reuse `validate_window`); NO
per-girl scope (always ALL managers — the roster is the point).

**Output** — per manager, two blocks, ALL keys human `_t(ru/uz)` labels:
```
{ "<pseudonym>": { "now": {🆕 / 🌙 / 💊 / 🧪 / 🤒 / 🥼 / 🥼🥼 / 💉 / ✈️ / 💤 : n},
                   "period": {existing funnel row: Зашло / stages / 🛫 улетели / Конв.} }, … }
```
- **`now`** (NEW) — each ACTIVE girl in EXACTLY ONE bucket, strict order:
  1. `priority_group == NEW`  → 🆕
  2. `priority_group == IDLE` → 💤
  3. else → furthest OPEN stage via `_furthest_stage_rank` (rank→stage map already in its
     comments `0=✈️…8=🔖`; Plan lifts it to an explicit `rank→FunnelColumn` table). rank 9
     can't occur here (those are NEW/IDLE).
  Exited girls (archived/returned/flown) EXCLUDED. Labels = existing `FunnelColumn` via
  `funnel_label` for stages+🆕, **plus ONE new 💤 standalone label**.
  ⚠️ **TRAP:** 💤 MUST be a standalone template string, **NOT a `FunnelColumn` member** —
  adding a member injects a 💤 column into the Excel funnel sheet (regression).
- **`period`** = existing per-manager funnel row (reuse `build_summary_tables` →
  `_summary_for_manager`), minus chains; drop the redundant `'Менеджер'` key.

**Roster completeness (fully fixes bug 2):** `potential_counts` lists EVERY active manager
(role + `is_active`), zero-filled when she has no girls → resolution never falsely fails;
"0 girls" is answerable. Funnel groups only managers-with-girls → Plan UNIONS the active
roster + zero-fills.

**Granularity = per manager only, NO grand-total row.** Code does the hard part (fold +
classify + count per manager); the MODEL sums across managers (a handful of numbers).
**Error handling** = same as `report_potential` (`ReportBuildError` + `is_error`, logged;
bugs propagate; no silent failure). **Typed result** — frozen dataclass / `TypedDict` +
slots, NOT `dict[str, Any]`; mypy strict.

## A3. Manager resolution — brain-only, NO code change
Roster visible in `potential_counts` → model maps `Айнура`→`Aynura`, passes exact name to
`data(manager=…)`. Brain rule: resolve against the roster FIRST; if no clear match ASK;
NEVER say "not found" without checking. `_apply_scope`/`data` UNCHANGED.

## A4. Assistant model → Opus 4.8
`qa/providers/qa_provider.py` → `model=MODEL_OPUS` (+import). Budget: Opus draws the same
$200/mo Agent-SDK pool at API rates, multiples of Sonnet/token; metrics tool offsets part
(tiny payloads). Owner accepted. RE-CHECK Usage "Agent SDK" after deploy.

## A5. Brain (`docs/qa/system/assistant-claude.md`) — thin
- Routing: aggregate/"how many at stage X"/"compare"/"across how many managers" →
  `potential_counts` (read numbers, don't recount chains, narrowest window; "now" → `now`,
  "for May" → `period`). One girl / "why" → `report_potential mode=data` scoped. File →
  `mode=file`.
- Manager resolution rule (A3). Labels already human → re-present; cross-check the report
  skill "All strings" if unsure.
- Detailed per-tool guidance lives in each tool's `description` (scales to MCP2), brain
  stays thin.

---

# PART B — Report FILE (Excel) fixes

## B1. 🔖 tofu glyph (dev-test 2026-06-16)
The «📊 Сбои» column **«🔖 Отменено»** (`FailureColumn.CANCELLED`) + the 🔖 funnel column
render as boxes in the owner's Excel — code writes correct bytes (`'🔖 Отменено'`, U+1F516),
the **🔖 glyph is absent from that Excel font** (other emoji render). Fix in
`potential/services/report/templates/summary.py`: replace 🔖 in BOTH labels with a glyph
that renders reliably + is sensible for "cancelled" (🔖 "bookmark" is also semantically
odd). Changes the .xlsx → **update the golden snapshot + the RU/UZ "All strings" table** in
the same task (drift-locked, not an inline hack).
NOTE: «Источник = —» for form/manually-added girls is NOT a bug (entry method shows in
«Заявка» = «Добавлена вручную») — leave as-is (owner decision).

## B2. `detailed_rows` dispatch test coverage
`potential/services/report/detailed_rows.py` is a ~20-branch dispatch over `EventType`; the
golden fixture exercises only ~9 of ~21 types, so ~12 branches that map event →
(icon,date,status) run in ZERO tests — a bug there ships a wrong cell silently. Add unit
tests (reuse `tests/potential/services/report/test_detailed_rows.py` + its conftest fixtures
`make_report_contact` / `_ev` — do NOT create new fixtures) for the uncovered branches:
- ACTION_SCHEDULED kinds `coke_course` / `doctor_1st` / `treatment` / `other`;
- COKE day-math (`_apply_coke_state`: `total=21×(1+ext)`, `taken=coke_total_days or coke_day`)
  + `_coke_open_status` 🟡/🟠 boundary (`coke_day>total`); COKE_EXTENDED subrow;
- ACTION_CANCELLED reasons `stopped_coke` (auto→🟢 / manual→❌) / `not_treated`(❌) /
  `treatment_completed`(🟢) / `other_cancelled`;
- ANALYSIS_RESULT (doctor-1 verdict-OK 🟢) + ANALYSIS_DONOR_RESULT-OK (doctor-2 🟢);
- DIF_INJECTED(🟢) / DIF_SKIPPED(❌) / DIF_RESCHEDULED; FLOWN(🟢) / NOT_FLOWN(❌) /
  FLIGHT_RESCHEDULED; ACTION_EXTENDED for treatment; CONTACT_REASSIGNED exit row; reentry tag.
- Verify `CONTACT_REJECTED` / `CONTACT_NOT_JOINED_PROGRAM` are intentionally unrendered (no
  `et==` branch) — if they SHOULD render a row → real bug, fix + file it.
Expected values come from `docs/qa/system/report.md` §«Report shape …» + events-catalog +
`ActionIcon` (copy labels VERBATIM; derive from SPEC, not from running the code). Golden
stays green (test-only). Optionally extend the golden fixture with a COKE + a DIF/flight girl.

## B3. (OPTIONAL — owner-skippable) cosmetic enum cleanup
Status glyphs (`"🟢"/"❌"/"🔴"/"🟡"/"🟠 N"`) in `detailed_rows.py` → an enum/constants;
exits/programs summary columns → `ExitColumn`/`ProgramColumn` enums like funnel/failures.
ZERO output change (golden byte-identical = proof). Do ONLY if explicitly told (owner leaned
to skip the sibling status-enum item).

---

# Shared

## Spec sync (mandatory, drift-locked)
- `docs/qa/report.md` (manager Skill) — assistant can answer "how many at stage X / now /
  per manager" instantly, in the manager's language; RU/UZ "All strings" updated (UZ VERBATIM
  from `_t`), STRICT-RULE banner.
- `docs/qa/system/report.md` (system) — `potential_counts` contract, `now`/`period`, reuse
  map (`_pull`, `build_summary_tables`, `_furthest_stage_rank`, `priority_group`), manager
  resolution, Opus, the 🔖 relabel, the detailed-rows coverage.
- Run `scripts/setup_qa_assistant.sh` after spec edits.

## Files affected
- A: `potential/mcp_tools.py` (or sibling) — register `potential_counts` + `_run`;
  `pipeline_report_service.py` — `compact_counts(start,end)` (period+now, no chains, union
  active managers + zero-fill, drop 'Менеджер', `to_thread`); `girl_sort.py` — add
  `rank→FunnelColumn` map (co-located + drift-lock; `_furthest_stage_rank`/sort UNCHANGED);
  active-manager roster reader (reuse if present); `qa/providers/qa_provider.py` → Opus;
  `docs/qa/system/assistant-claude.md` brain.
- B: `potential/services/report/templates/summary.py` (🔖 relabel); `detailed_rows.py`
  (B2 = tests only; B3 optional refactor); `summary_tables.py`/`enums.py` (B3 optional).
- `_apply_scope` / `data` / `report_potential` file behaviour — UNCHANGED.

## Tests
A: counts shape (no chains); `now` correctness per stage; exactly-one-bucket; zero-girl
manager in roster; UZ labels; `period` parity; drift-locks (tool registered, brain has the
rule, rank map covers 0–8); Opus wiring; payload-tiny budget.
B: the ~12 dispatch branches (B2); 🔖 relabel reflected in golden + a label assert (B1).
**Golden snapshot RU+UZ MUST stay green except the intentional 🔖 relabel** = proof nothing
else in the file changed.

## Non-regression guarantees
Only-additive for Part A (new tool/method/map/label/brain text); existing report code CALLED
not modified; golden green proves the file unchanged (Part A) / changed only by 🔖 (Part B1).
The 💤-not-a-FunnelColumn trap is guarded. Heavy reuse (`_pull`, summary, fold, templates,
registry, error pattern). Scale: `<domain>_counts` + per-tool descriptions → MCP2. Typed
result, one pull, fold-once, no N+1, `to_thread`.

## Edge cases (checked)
Girl at multiple open stages → counted once (furthest); 0-girl manager → in roster zero-
filled; all-exited manager → `now` all-zero; empty pipeline → `{}`; Uzbek → UZ labels; rank
9 impossible in `now`; 🔖 renders fine in Telegram (only Excel tofu — Part B1); cross-manager
total → model sums; infra failure → `ReportBuildError`+`is_error`, no hallucination.

## Out of scope
Обзвон tool (MCP2); any change to `report_potential` file/data behaviour beyond the B1 🔖
relabel; casefold/transliteration in code (resolution is brain-only).

## Honesty
Deterministic parts (counting, typing, non-regression, golden) are guaranteed by
tests/golden. The LLM-facing part (does it route to `potential_counts` + read the number) is
made RELIABLE by the metrics-layer + Opus + clear routing, but is probabilistic — PROVEN
only by a dev re-test after Execute (re-run the two failed questions:
"how many on flight across managers" + "Айнура how many on flight").

## Decisions log
- Metrics-layer (compute in code, model reads). ✔
- Counts = SEPARATE tool `potential_counts` (not a mode). ✔  Both `now` + `period`. ✔
- Routing distributed: tool description + thin brain + on-demand skill. ✔
- Opus this phase (budget accepted). ✔
- Manager resolution: roster + brain only, NO code change. ✔
- `now` = exactly one bucket; 💤 standalone label (NOT FunnelColumn); roster zero-filled. ✔
- Part B folded in per owner (one design): 🔖 relabel + detailed_rows coverage + optional enum. ✔
- **UPDATE 2026-06-16 (Plan step, owner):** B1 (🔖→📌 relabel) DROPPED — the squares were a TRANSIENT Excel first-open font-load glitch (owner re-opened the same .xlsx → no squares; bytes were always correct). No code fix for a client render-cache glitch. Phase = Part A + B2 + B3 (enums included per owner "сразу с енумами"); `summary.py`/golden/All-strings UNCHANGED, golden stays fully green.
- Source-for-form left as «вручную» (not a bug). ✔
