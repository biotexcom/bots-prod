# Design — `potential_counts` metrics tool + Opus assistant (qa)

**Date:** 2026-06-16
**Project:** qa (assistant MCP tools platform — sits beside MCP1 / report-polish)
**Status:** scoped (design approved in brainstorming; Plan + Execute pending)
**Origin:** dev-test finding 2026-06-16 — the in-bot assistant could not answer an
aggregate analytics question ("how many girls are at the flight stage now, across
how many managers") and the manager-name lookup failed on a script/spelling mismatch.

---

## 0. TL;DR

Two real bugs surfaced on dev. Fix both with the **semantic / metrics-layer** pattern
(computation in code, the model only reads ready numbers — the industry-standard way
to make a chatbot answer analytics reliably) plus a small lookup fix:

1. **Aggregate questions punt + burn budget.** `report_potential mode=data` returns
   every girl's full per-step chain (~15 000 tokens for ~85 girls). For a counting
   question the model has to wade through all chains to extract a few numbers; it gets
   overwhelmed, **punts to the file**, and spends the Agent-SDK budget on nothing.
   → Add a NEW dedicated MCP tool **`potential_counts`** that returns ONLY per-manager
   stage counts (~300 tokens), labels already in the manager's language.
2. **Manager not found on spelling/script mismatch.** The `manager=` scope filter is an
   exact string match; the DB stores `Aynura` (Latin), the owner typed `Айнура`
   (Cyrillic) → 0 rows → false "manager not found".
   → Fixed with NO code change to the filter: the roster (every manager's exact
   pseudonym) is always visible in `potential_counts`, so the model resolves
   `Айнура`→`Aynura` against it and passes the EXACT stored name to `data`. A brain
   rule enforces "resolve against the roster first; never say 'not found' without
   checking it". (casefold is NOT used — it would not even fix the cross-script case.)
3. **Assistant model → Opus 4.8** (owner decision). Independent one-line config flip.
   The metrics tool still matters on Opus: it makes answers both more reliable AND
   cheaper (read 300 tokens, not 15 000).

This is the metrics-layer pattern: a dedicated metrics endpoint the LLM selects by
name; counting is deterministic in code; the model reads and narrates. (Reported to
lift LLM analytics reliability substantially vs. dumping rows into context.)

---

## 1. The full flow (what the model sees and does)

```
MANAGER (Telegram):  "how many girls are at the flight stage now, across all managers?"
   │
   ▼
BOT handler ── spawns ──► Claude assistant process (Opus 4.8)
   │                              │
   │  Claude sees the TOOL LIST (name + description):
   │     • report_potential  — build the .xlsx file OR return full per-girl data
   │     • potential_counts     — READY per-manager stage counts (no girl chains)   ◄── metrics
   │                              │
   │  Claude routes: "aggregate/counting question → potential_counts"
   │                              │  in-process MCP call (no network)
   │                              ▼
   │   ┌──────────────────────────────────────────────────────────────┐
   │   │  CODE: potential_counts                                          │
   │   │   1. ONE DB pull (contacts + events) — reuses _pull           │
   │   │   2. fold each girl → her current stage (reuse                │
   │   │      girl_sort._furthest_stage_rank + priority_group)         │
   │   │   3. COUNT: manager × stage = N            ◄── COUNT IN CODE   │
   │   │   4. label with HUMAN _t(ru/uz):                              │
   │   │        flight → "✈️ Вылет"(ru) / "✈️ Uchish"(uz)              │  ◄── headers added here
   │   └──────────────────────────────────────────────────────────────┘
   │                              │  tiny JSON (~300 tokens)
   │                              ▼
   │   { "Aynura": {"now": {"✈️ Вылет": 1, "🤒 Лечение": 2, …},
   │                 "period": {"🛫 улетели": 0, "Конв.": "0%", …}},
   │     "Kamola": { … } }
   │                              │
   │  Claude READS the number (does NOT count) → answers in the manager's language
   ▼                              ▼
MANAGER ◄── "Сейчас на вылете: Айнура — 1, Камола — 0. Всего 1 девушка у 1 менеджера."
```

**Where raw table data becomes human words:** step 4, INSIDE the tool code, via
`SummaryTemplates._t(ru, uz)` (already exists). The model never sees a DB column name
or a code key — it receives `"✈️ Вылет"` already. The assistant brain's existing rules
(answer in the manager's language; never use technical terms; take on-screen labels
from the skill's "All strings (RU/UZ)" table) then govern the wording.

---

## 2. New tool — `potential_counts`

A SEPARATE MCP tool (NOT a third `mode` on `report_potential`). Rationale: the model
picks a tool by name + description; three distinct tools ("build file" / "full data" /
"ready counts") is a far clearer selection signal than one tool with three modes — and
the model already mis-picked the mode on dev. This is the clean metrics-layer shape.

**Domain-scoped naming (MANDATORY).** The tool name AND the first words of its
description must bind it to **Потенциальные**, because MCP2 will add Обзвон data and the
model must never pull the wrong domain. Convention: `<domain>_counts`.
- Потенциальные: `report_potential` (file/data) + `potential_counts` (this tool).
- Обзвон (MCP2, later): `report_obzvon` + `obzvon_counts`.
Description opens with: «Потенциальные pipeline — ready per-manager stage counts …».
The brain routing rule likewise says "for **Потенциальные** counting questions → …".

**Registration:** same pattern as `report_potential` (a `register()` call discovered at
provider import; `roles = frozenset(ManagerRole)` — identical for all roles, like the
report). Plan decides file placement (same `potential/mcp_tools.py` module or a sibling
`potential/mcp_counts.py`).

**Input schema (small):**
- `start`, `end` — ISO dates (for the `period` block; same window semantics as the
  report). `validate_window` guards them (reuse).
- No per-girl scope filters — `potential_counts` ALWAYS returns ALL managers (the roster is
  the point; the model filters/reads what it needs). Keeps it tiny and roster-complete.

**Output shape** — per manager, two metric blocks, ALL keys human `_t(ru/uz)` labels:
```
{ "<manager pseudonym>": {
      "now":    { "🆕 …": n, "🌙 …": n, "💊 …": n, "🧪 …": n, "🤒 …": n,
                  "🥼 …": n, "🥼🥼 …": n, "💉 …": n, "✈️ …": n, "💤 …": n },
      "period": { the existing funnel row: Зашло / stage columns / 🛫 улетели / Конв. } },
  … }
```
- **`now`** (NEW computation) = how many girls are CURRENTLY at each stage. **Each
  active girl is counted in EXACTLY ONE bucket** (no double-count), chosen in this strict
  order:
  1. `folded.priority_group == NEW`  → **🆕** bucket (entry only, no stage started).
  2. `folded.priority_group == IDLE` → **💤** bucket (all stages closed, nothing open).
  3. else → her **furthest OPEN stage** via `girl_sort._furthest_stage_rank(folded)` —
     the rank→stage map already exists in that function's comments
     (`0=✈️,1=💉,2=🥼🥼,3=🥼,4=🤒,5=🧪,6=💊,7=🌙,8=🔖`); the Plan lifts it into an
     explicit `rank → FunnelColumn` table (rank 9 "nothing reached" cannot occur here —
     it is NEW/IDLE, handled above).
  **Exited girls (archived / returned / flown) are EXCLUDED** from `now` — they are no
  longer at a stage.
  **Bucket labels = the EXISTING funnel labels** (`FunnelColumn` via
  `SummaryTemplates.funnel_label`) for every stage + 🆕, plus ONE new 💤-idle label — so
  `now` reuses the SAME bilingual `_t` vocabulary as `period`; nothing new invented
  except the 💤 label (added to the RU/UZ "All strings" table). NB: `_furthest_stage_rank`
  today returns only an int; the Plan adds the thin `rank → FunnelColumn` mapping beside
  it WITHOUT changing the sort behaviour.
- **`period`** = the existing per-manager funnel row (REUSE
  `summary_tables.build_summary_tables` → `_summary_for_manager`), minus chains. Drop the
  redundant `'Менеджер'` key (the manager is already the outer JSON key). NB: `period`
  carries the funnel's 🔖 label — if `report-coverage-hardening` Part C swaps 🔖, this
  block's label changes too (coordinate; Telegram renders 🔖 fine, only Excel did not).

**Roster completeness (so bug 2 is FULLY fixed).** `potential_counts` lists EVERY
**active** manager (role + `is_active`), **zero-filled** when she has no girls in the
window. This guarantees the name-resolution roster is COMPLETE: the owner can ask about a
manager who currently has 0 pipeline girls and get «0 / никого», never a false «not
found». The funnel groups only managers-with-girls, so the Plan UNIONS the active-manager
roster and zero-fills the rest.

**Granularity = per manager only. NO pre-computed grand-total row.** The code does the
part the model is UNRELIABLE at — folding every girl, classifying her stage, counting
per manager (this is what drowned the model on raw chains). Cross-manager aggregation
("how many on flight in total", "across how many managers", "compare managers") is the
part the model is RELIABLE at — summing/scanning a handful of small per-manager numbers
(e.g. 1+0+2) — so the MODEL does it. Do NOT hardcode totals/«Всего»: it adds code to
maintain for a sum the model handles trivially. This is the code↔model boundary for the
whole metrics layer: code pre-computes per-record classification+counts; the model
combines the ready numbers.

**Empty result** is valid (no managers / no girls → `{}`), not an error — the model
says "nobody is at that stage / in that period" in the manager's language.

**Error handling:** same as `report_potential` — infra failures wrapped in
`ReportBuildError`, logged (`logger.exception`) + `is_error` returned; bugs propagate.
Reuse the existing tool error pattern (no silent failure).

---

## 3. Manager-name resolution (bug 2) — brain-only, NO code change

- `potential_counts` always lists EVERY manager by their exact pseudonym (the roster is
  inherent to its output). The model resolves the owner's spoken name — any
  spelling/script, `Айнура`↔`Aynura` — against that roster and passes the EXACT stored
  pseudonym to `data(manager=…)`. LLMs handle Айнура↔Aynura well.
- **Brain rule (§5) enforces:** to answer about a specific manager, resolve the name
  against the roster FIRST (the roster is in `potential_counts`; get it if you don't have
  it). Pass the exact pseudonym. If no clear match, ASK which manager. NEVER reply
  "manager not found" without checking the roster.
- **No code change** to `_apply_scope` / the exact-match filter — resolution is the
  model's job, and casefold would not fix the cross-script case anyway. `data` is
  therefore truly untouched by this phase.

---

## 4. Assistant model → Opus 4.8

`qa/providers/qa_provider.py` constructs `ClaudeProcessManager(...)` with no `model=`,
so it defaults to `MODEL_SONNET`. Change to `model=MODEL_OPUS`. One line + import.
- **Budget note (CLAUDE.md §Claude budget):** Opus draws from the SAME separate
  $200/mo Agent-SDK pool at API rates, and costs multiples of Sonnet per token. The
  metrics tool offsets part of it (tiny payloads), but per-answer cost still rises.
  Owner has accepted this. MUST re-check the Usage "Agent SDK" line after deploy.

---

## 5. Brain (assistant) changes — thin, in `docs/qa/system/assistant-claude.md`

The "how to handle this data" rules live in the EXISTING brain spec (→ generated to
`qa-assistant/CLAUDE.md`), NOT a new file. Add, in the report section:
- **Routing (thin):**
  - Counting / aggregate / "how many at stage X" / "compare managers" / "across how
    many managers" → call **`potential_counts`**; READ the numbers, do NOT recount from
    chains; pick the narrowest window; "now" questions use the `now` block, "for May"
    questions use the `period` block.
  - One specific girl / "why cancelled" / her chain → `report_potential` `mode=data`
    with the narrowest scope (`name`/`manager`).
  - File / "send me the report" → `report_potential` `mode=file`.
- **Manager resolution:** the counts list every manager by name; match the manager the
  owner means to that roster even if spelled/scripted differently (Айнура↔Aynura); if no
  clear match, ASK which manager — never answer "not found" without checking the roster.
- **Labels:** the counts' keys are ALREADY in the manager's language — re-present them;
  if unsure of a label's exact wording, cross-check the report skill's "All strings".
- Detailed per-mode guidance + the precise "when to use which tool" wording ALSO lives
  in each tool's own `description` (so it scales to MCP2 Обзвон without bloating the
  brain) — the brain only carries the thin routing above.

---

## 6. Spec sync (mandatory — drift-locked)

- `docs/qa/report.md` (MANAGER spec / the assistant's report Skill) — describe, for a
  non-technical reader, that the assistant can answer "how many at stage X / now / per
  manager" instantly, in their language; add any new on-screen wording to its
  `## All strings (RU / UZ)` table (UZ taken VERBATIM from the rendering `_t`).
- `docs/qa/system/report.md` (SYSTEM spec) — document the `potential_counts` tool: its
  contract, the `now` vs `period` blocks, the reuse map (`_pull`, `build_summary_tables`,
  `_furthest_stage_rank`, `priority_group`), the brain routing + manager-resolution
  rule, the Opus switch.
- English-skills + RU/UZ-table rules apply (CLAUDE.md). Run the `setup_qa_assistant.sh`
  generator after spec edits so the assistant's Skills refresh.

---

## 7. Tests

- **Tool shape:** `potential_counts` returns counts-only (NO girl chains), `now` + `period`
  per manager; payload is small (assert no chain/`girls` key; optionally assert size
  bound vs the data dump).
- **`now` snapshot correctness:** parametrize — a girl folded to each stage
  (period/coke/analyses/treatment/doctor1/doctor2/dif/flight/fresh/idle) lands in the
  right bucket; an exited girl (archived/returned/flown) is NOT in `now`.
- **Exactly-one-bucket:** a girl with MULTIPLE open stages is counted ONCE, in her
  furthest; NEW→🆕 and IDLE→💤 take precedence over the stage rank. Sum of a manager's
  `now` buckets == her count of non-exited girls.
- **Zero-girl manager:** an active manager with no girls in the window still appears in
  the output (zero-filled) — the roster is complete for name-resolution.
- **Bilingual labels:** with `_lang_var="uz"`, the `now`/`period` keys are the UZ forms
  (the model never sees a technical key in either language).
- **`period` parity:** the `period` block equals the existing funnel row for the same
  window (reuse, not re-derive).
- **Manager resolution (brain, no code):** an E2E assistant test where the owner asks
  about a manager by a different spelling/script resolves via the roster (no false "not
  found"). Nothing in `_apply_scope` to unit-test (unchanged).
- **Drift-locks:** `potential_counts` is registered (role-gated); the brain spec contains
  the routing rule; the tool description mentions counts.
- **Opus wiring:** `qa_provider` builds the process manager with `model=opus`.
- **Budget:** a test asserting `potential_counts` output stays tiny (the whole point).

---

## 8. Out of scope (do NOT do here)
- `detailed_rows` rendering coverage — separate phase `report-coverage-hardening`.
- Обзвон report tool (`report_obzvon`) — MCP2; this design only makes the pattern
  scalable (per-tool description), it does not build MCP2.
- Any change to the .xlsx output or the existing `report_potential` file/data behaviour
  — `data` and `_apply_scope` are UNCHANGED this phase (manager resolution is brain-only).

---

## 9. Files affected (map)
- `potential/mcp_tools.py` (or new sibling) — register `potential_counts` + its `_run`.
- `potential/services/pipeline_report_service.py` — a `compact_counts(start, end)`
  method (period funnel + now snapshot, no chains; UNION all active managers + zero-fill;
  drop the redundant `'Менеджер'` key). `_apply_scope` / `data` UNCHANGED.
- `potential/services/report/girl_sort.py` (or a small helper) — add an explicit
  `rank → FunnelColumn` map (lifted from `_furthest_stage_rank`'s comments) for the `now`
  buckets; `_furthest_stage_rank` itself + the sort are UNCHANGED.
- A manager-roster reader (active managers) — reuse the existing one if present, else a
  tiny query — for the zero-fill / roster completeness.
- `qa/providers/qa_provider.py` — `model=MODEL_OPUS`.
- `docs/qa/system/assistant-claude.md` — thin routing + manager-resolution + labels.
- `docs/qa/report.md` + `docs/qa/system/report.md` — spec sync.
- Tests mirroring the above.

## 12. Non-regression + quality guarantees (owner asks 2026-06-16)

**Only adds — does not break existing behaviour.**
- `report_potential` (file/data), `_apply_scope`, the .xlsx output, `detailed_rows`,
  `summary_tables` — all CALLED, never modified. The **golden snapshot test must stay
  green** = machine proof the report FILE is byte-for-content unchanged.
- `girl_sort._furthest_stage_rank` and the sort are UNCHANGED — the Plan only ADDS a
  `rank → FunnelColumn` lookup beside it.
- **TRAP guarded:** the 💤-idle bucket needs a label, but it MUST be a standalone template
  string (e.g. `SummaryTemplates.idle_now_label()`), **NOT** a new `FunnelColumn` member —
  adding a member would inject a 💤 column into the Excel funnel sheet (regression). Only
  the existing `FunnelColumn` labels are reused (via `funnel_label`) for the stage/🆕
  buckets; 💤 is separate.
- The only intentional behaviour changes: assistant model Sonnet→**Opus** (owner choice)
  and the brain gets ADDITIVE routing rules (existing per-girl/file answers keep working).

**Duplication → extracted + reused, not copied.**
- Reuses `_pull`, `build_summary_tables` + `_summary_for_manager`, `_furthest_stage_rank`,
  `validate_window`, `SummaryTemplates`, the MCP `register()`/`ToolContext` pattern, and
  the tool error pattern — zero re-implementation.
- The one NEW thing (the rank→stage map) is the SINGLE source for that mapping, **co-located
  with `_furthest_stage_rank`** so the two never drift, **+ a drift-lock test** asserting
  the map covers exactly ranks 0–8.

**Built for scale / optimization / strict typing (project standards).**
- **Scale:** `<domain>_counts` naming + per-tool description → MCP2 adds `obzvon_counts`
  with zero brain bloat. The rank→FunnelColumn map + `compact_counts` are Потенциальные-
  local; the pattern (not the code) is what obzvon copies.
- **Optimization:** ONE DB pull (reuse `_pull`), fold each girl ONCE, count — no N+1, no
  second query; CPU-bound fold+count off the event loop via `asyncio.to_thread` (match the
  report build); output ~300 tokens. Roster zero-fill is an in-memory union, no extra pull
  beyond the (already-needed) active-manager list.
- **Strict typing:** the counts result is a TYPED shape (a frozen dataclass / `TypedDict`
  with `slots` per project style), NOT a bare `dict[str, Any]`; `compact_counts` returns it
  and the tool serialises at the boundary — mypy strict clean.
- **Feature reuse:** the `now` labels, the summary numbers, the fold, the window guard, the
  tool/registry/error scaffolding are all the EXISTING features — this phase is ~one new
  service method + one new tool + a label + brain text.

> Honesty: I covered every edge case I could identify (§11) and the break-risks above; the
> Plan step re-reviews ("what did we miss?") and the listed tests + golden lock them. I do
> not claim mathematical completeness — but current behaviour is protected by the golden
> snapshot + "only-additive" rule.

## 11. Edge cases (checked 2026-06-16)
- **Girl at multiple open stages** → counted ONCE at her furthest open stage (§2 strict
  order). No double-count.
- **Manager with 0 girls in window** → still in the roster, zero-filled (§2 roster
  completeness) → resolution never falsely fails.
- **Manager whose girls all exited** → her `now` is all-zero (exited excluded), `period`
  shows the exits; she still appears.
- **No managers / empty pipeline** → `{}` is a valid answer (§2 empty result).
- **Uzbek manager** → labels in UZ via `_lang_var` (same as the file caption path).
- **`rank 9` (nothing reached)** → impossible in `now` step 3 (those girls are NEW/IDLE,
  caught by steps 1–2).
- **🔖 label** → appears in `period`; renders fine in Telegram (the Excel-only tofu bug
  is fixed separately in `report-coverage-hardening` Part C — coordinate the label).
- **Aggregate across managers / "compare" / "total"** → the MODEL sums the per-manager
  numbers (a handful of values); NOT pre-computed (§2 no grand-total row).
- **Infra failure mid-build** → wrapped in `ReportBuildError`, logged, `is_error`
  returned (no silent failure); the model apologizes, does not hallucinate numbers.

## 10. Decisions log (from brainstorming)
- Metrics-layer pattern (compute in code, model reads). ✔
- Counts as a SEPARATE tool `potential_counts`, not a `mode=summary` on `report_potential`. ✔
- `now` snapshot semantics: return BOTH `now` (current) and `period` (funnel). ✔
- Mode/usage guidance distributed: tool description (scales) + thin brain rule +
  on-demand `qa-report` skill. ✔
- Switch assistant to Opus 4.8 this phase (budget accepted). ✔
- Manager resolution: roster-visibility + brain rule ONLY — NO code change to data /
  `_apply_scope` (owner: "не трогаем data"; casefold dropped). ✔
- `now` bucket = EXACTLY ONE per girl (NEW→🆕 / IDLE→💤 / else furthest open stage);
  labels reuse `FunnelColumn` + a new 💤. ✔ (edge-case review 2026-06-16)
- Roster = ALL active managers, zero-filled (so bug 2 holds for 0-girl managers). ✔
  (edge-case review 2026-06-16)
