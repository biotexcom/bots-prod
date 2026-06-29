# Phase: report-polish (Потенциальные report — refactor + tests + owner behaviour fixes)

Date: 2026-06-15
Project: qa (the `report_potential` tool + the assistant) + potential (the report build) + call_bot (owner `/start`)
Status: DESIGN (Design step of the dev cycle)
Type: **TWO clearly-separated parts.** Part A (§1–§8) = a behaviour-PRESERVING
refactor of the report build (the generated .xlsx is byte-for-content identical,
locked by a golden snapshot). Part B (§11) = EIGHT explicitly-approved fixes found this
session (assistant/owner surface + three infra/resilience fixes, §11.6–§11.8). The two parts are independent and
ship together. **NONE of the Part B fixes change the .xlsx grid** — so the Part A
golden snapshot stays valid throughout (verified per-fix in §11).

---

## 0. One-line goal + how to read this doc (NEW SESSION START HERE)

Clean up the code WRITTEN IN THIS SESSION for the Потенциальные .xlsx report (the
`report_potential` MCP tool) — move strings to templates, kill duplication, add
enum/Literal typing, fold each girl once — **without changing the generated
report** (Part A, §1–§8) — AND ship EIGHT approved fixes found this session (Part B,
§11.1–§11.8: assistant/owner-surface behaviour + three infra/resilience fixes). Add
the tests the session's new behaviour is currently missing.

How a new session reads this:
1. Read §1 HARD CONTRACT — the Part A refactor must not change the .xlsx and must
   not touch the normalizer / shared fold / shared enums.
2. Read §13 CROSS-CUTTING MANDATORY — applies to EVERY task in BOTH parts (specs =
   code 100%, strict spec style, logging on every new path, DRY, edge cases).
3. Part A = §3–§8 (refactor). Part B = §11.1–§11.8 (fixes found this session), each
   self-contained with its own root cause + fix + tests + spec/brain updates.
4. §12 Definition of done is the final checklist for BOTH parts.

There is no "do NOT invent behaviour changes" rule any more — Part B IS the agreed
behaviour change. The boundary is: change ONLY what §11 lists; the Part A refactor
stays behaviour-preserving.

---

## 1. HARD CONTRACT (read first — the whole phase hinges on this)

1. **The generated report stays identical.** Same sheets, same columns, same
   girls, same sort, same rows, same styling (bold / fill / wrap / № column),
   same summary numbers, same RU and UZ text. A girl that appears today appears
   after; a number that reads 76 today reads 76 after.
2. **Locked by a golden-snapshot test** (see §7.1): a fixed in-test fixture →
   render → compare an extracted snapshot (per sheet: every cell value + the
   bold/fill/wrap flags) against a committed baseline. The baseline is captured
   from the CURRENT code BEFORE any refactor task. Any drift fails the suite.
3. **DO NOT TOUCH the normalizer, the card, or the list.** The report reuses the
   SHARED fold (`potential/services/track_state/fold.py::build_candidate_row`)
   and the SHARED project enums (`EventType`, `TrackBStageKind`, `CokeKind`,
   `PeriodKind`, `CardMode`, `PriorityGroup`, `ProgramType`). These are also used
   by the normalizer / card / list. This phase **must not modify any of them**.
   New enums/Literals introduced here are LOCAL to the report module only.
4. **Monorepo boundary holds.** The report's event/payload helpers operate on
   `potential.models.CandidateEvent` → they live in `potential/`, never `libs/`.
   Only genuinely cross-project code goes to `libs/` (the Excel scaffolding
   `libs/excel/workbook.py` and `libs/common/report_window.py` are ALREADY there
   and stay there — do not duplicate them).
5. **Approach = "clean inside the report" (chosen over "push to libs").** Pushing
   event helpers to libs was rejected: it breaks the monorepo boundary.

---

## 2. Scope

PART A — IN scope (behaviour-preserving refactor of the session's own work):
- The report BUILD: `potential/services/report/*` + `potential/services/pipeline_report_service.py` + `potential/repositories/report_repo.py`.
- The report STRINGS currently living in service code (must move to templates).
- TESTS for the session's new behaviour that is currently under-tested:
  archived-from-trash visibility, exit-tier furthest-stage sort, idle suppression
  for exited girls, the owner-`/start` `waiting_question` fix.

PART B — IN scope (approved behaviour fixes, §11):
- The assistant brain (`docs/qa/system/assistant-claude.md` → `qa-assistant/CLAUDE.md`)
  + the generated-skill regeneration (§11.1).
- The `report_potential` tool + the assistant handler `on_question_logic` (§11.2, §11.3).
- `PipelineReportService.compact_data` — the data-mode JSON (§11.3). NOTE: this is
  the report's own summariser, NOT the LLM normalizer — they are different modules.
- The owner `/start` branch in `call_bot/.../start.py` (§11.4).
- A new scheduled job on `libs/scheduler/` (§11.5).

SPEC SYNC (both parts, FINAL task of Execute): `docs/qa/report.md` (manager) +
`docs/qa/system/report.md` (system) + the assistant brain — 100% to shipped code.

OUT of scope (explicit):
- The LLM normalizer (`potential/services/llm_normalizer.py`) — untouched. (§11.3
  touches `compact_data`, a DIFFERENT module — do not confuse them.)
- The shared fold `track_state/fold.py` and all shared project enums — untouched.
- The card / list / обзвон surfaces' BEHAVIOUR + the 📊 BUTTON report path —
  untouched (§11.2 is the TYPED path only; the button path stays as-is). EXCEPTION:
  §11.7 wraps the обзвон card RENDER in a retry and §11.8 sets the global bot session
  timeout — both are resilience fixes that change HOW a render is delivered, NEVER
  WHAT the card shows. No card content/layout changes.
- `libs/excel/workbook.py`, `libs/common/report_window.py` — used as-is, not changed.
- The "orphaned hot/warm girls without a manager" report-coverage gap found this
  session — NOT fixed here (it is a separate product decision; explicitly deferred).

---

## 3. Current state (what we are cleaning)

File inventory of the report build (line counts at design time):

| File | Lines | Role today | Problem |
|---|---|---|---|
| `potential/services/report/display_tokens.py` | 192 | **55** `_t(ru,uz)` pairs + token logic | strings live in a service, not a template |
| `potential/services/report/summary_tables.py` | 362 | summary build + **8** `_t()` + RU/UZ consts | strings inline; RU strings used as dict KEYS |
| `potential/services/report/detailed_rows.py` | 712 | per-girl detail rows; payload helpers | very large; `dict[str,Any]` payload helpers; dup helpers |
| `potential/services/report/girl_sort.py` | 134 | girl ordering | defines its OWN `_has()` (dup of summary's) |
| `potential/services/report/contact_fold.py` | 27 | fold entry `fold_report_contact` | fine; but a 2nd fold entry `_fold` exists in summary |
| `potential/services/report/__init__.py` | 0 | — | — |
| `potential/services/pipeline_report_service.py` | 198 | orchestration + workbook render | folds each girl again (3rd fold path) |
| `potential/repositories/report_repo.py` | 130 | the one DB pull (+ trash query) | fine; minor: per-row correlated subqueries |

Concrete smells found:
- `_has(events, etype)` defined TWICE — `girl_sort.py:39` and `summary_tables.py:122`.
- Event/payload helpers scattered: `_in_window`, `_scheduled`, `_cancelled`,
  `_disposition` (summary), `_resolve_date`, `_parse` (detailed_rows).
- TWO fold entry points: `contact_fold.fold_report_contact` AND `summary_tables._fold`.
- `_funnel_flags`/`_failure_flags` return `dict[str, bool]` **keyed by RU strings**
  (`FLEW_RU` etc.) — the exact "duplicated RU copy" drift risk the rules warn about.
- `_scheduled(events, kind: str)` / `_cancelled(events, reason: str)` — stringly typed.
- Each girl is folded **3×** per build (sort + detailed + summary). 85 girls = 255 folds.

---

## 4. Work area 1 — Strings → templates PACKAGE

Move EVERY RU/UZ report string out of service code into a templates package
(owner approved a folder, not one file):

```
potential/services/report/templates/
    __init__.py        # re-exports the public template callables
    detail.py          # detail-table strings: entry/program/source tokens,
                       #   action words, repeat/supplement, subrow reschedule/
                       #   extension, exit rows (archive / to-calling / reassigned),
                       #   re-entry tag, archive-reason label
    summary.py         # 5 summary tables: sheet titles + column headers +
                       #   funnel/failure/exit/program/source column labels,
                       #   Итого/Менеджер/Зашло/Ушло/Конв. etc.
    headers.py         # detailed-sheet column headers + COLUMN_COUNT + sheet titles
```

Rules (templates.md): each file = `@dataclass(frozen=True, slots=True)` class with
`@staticmethod` methods returning `_t(ru=…, uz=…)`; primitives in, `str` out; one
UZ-branch test per file (`_lang_var.set("uz")`). UZ text stays VERBATIM (do not
re-translate — copy the exact current `uz=` literal).

`display_tokens.py` becomes pure LOGIC (it KEEPS the token-assembly functions like
`action_label`, `_action_word`, `entry_token`, `program_token`, `source_token`):
each now CALLS the templates instead of holding its own `_t()`. `summary_tables.py`
keeps the build logic, pulls all labels from `templates/summary.py`.

Public import surface stays stable where cheap (re-export `column_headers`,
`COLUMN_COUNT` from `display_tokens` or `templates/headers` so callers/`pipeline_
report_service.py` change minimally). The golden test guarantees text is unchanged.

---

## 5. Work area 2 — Duplication → one event-query helper

New module `potential/services/report/event_query.py` — pure functions over
`list[CandidateEvent]` / payload, the single home for what is now scattered:

```
has(events, etype) -> bool
in_window(events, window) -> list[CandidateEvent]
scheduled(events, kind) -> bool
cancelled(events, reason) -> bool
disposition(events) -> str | None
resolve_date(payload) -> date | None
parse_date(value) -> date | None
```

- Delete the duplicate `_has` (one stays, in `event_query`). `girl_sort.py`,
  `summary_tables.py`, `detailed_rows.py` import from `event_query`.
- Collapse the fold to ONE entry: keep `contact_fold.fold_report_contact`, delete
  `summary_tables._fold` (it just wraps the same thing).
- `detailed_rows.py` (712 lines) MAY be split if it stays clearer (e.g. payload
  text builders → `detail_text.py`), but splitting is OPTIONAL and only if it
  reduces size without inventing indirection. The golden test covers any split.

These helpers stay in `potential/` (CandidateEvent is a potential model — libs
boundary). Nothing here is generic enough for `libs/`.

---

## 6. Work area 3 — Typing: enum + Literal (report-local only)

- Introduce report-LOCAL enums for the summary column keys, replacing RU-string
  dict keys:
  - `FunnelColumn(Enum)` — the funnel count columns (🆕/🔖/🌙/💊/🧪/🤒/🥼/🥼🥼/💉/✈️/🛫).
  - `FailureColumn(Enum)` — the step-failure columns.
  `_funnel_flags`/`_failure_flags` return `dict[FunnelColumn, bool]` /
  `dict[FailureColumn, bool]`. The RU/UZ DISPLAY label for each enum member comes
  from `templates/summary.py` keyed by the enum — ONE source, no RU-string-as-key.
- `scheduled(events, kind)` / `cancelled(events, reason)`: type `kind`/`reason` as
  a `Literal[...]` of the actual valid tokens (or an existing potential enum if one
  already covers them — check before inventing; do NOT modify a shared enum).
- These enums/Literals are DEFINED IN THE REPORT MODULE. Shared project enums are
  not touched (contract §1.3).

---

## 7. Work area 4 — Optimization: fold each girl ONCE

In `pipeline_report_service._render_workbook`: fold each girl a single time at
`now=end`, then pass the ready `CandidateRow` into `sort_report_items`,
`build_detail_rows`, and `build_summary_tables`. Those three functions gain an
optional pre-folded `CandidateRow` param (or accept a `folded` map) so they reuse
instead of re-folding. The fold is deterministic → identical output, ~3× less CPU.
All inside the existing `asyncio.to_thread` (the event loop never blocks).

Note: `compact_data` (the data-mode path) is a SEPARATE method, NOT part of the
.xlsx build (out of the golden contract). Part A only makes it reuse the single
fold + `event_query` (no behaviour change). Its CONTENT is reworked by **§11.3
(Part B)** — keep the two concerns separate: Part A = same data, cleaner code;
Part B = richer data.

---

## 7.1. Tests to ADD (the session's work is under-tested)

1. **Golden-snapshot regression (the contract guard)** —
   `tests/potential/services/report/test_report_golden.py`. A fixed fixture of
   contacts+events covering EVERY branch (active, idle, 🆕 fresh, ✈️ flown,
   returned-at-period vs returned-at-doctor, archived-from-trash with reason,
   reschedule `↳` subrow, repeat/supplement action, donor reject, multi-phone).
   Render → extract per sheet `{cell values + bold/fill/wrap flags}` → assert equals
   committed baseline. Baseline captured from CURRENT code at task 0, BEFORE refactor.
2. **Archived-from-trash end-to-end in the build** — a trash-only archived girl
   appears in her manager's sheet with her chain + 🗑 archive-reason row, AND the
   «Выход → 🗑 архив» summary cell counts her. (repo half already has 2 tests this
   session — add the BUILD/summary half.)
3. **Exit-tier furthest-stage sort** — `test_girl_sort.py`: a returned girl who
   reached the doctor sorts ABOVE a returned girl who only reached the period;
   same for archived; reassigned girl is NOT a bottom tier (stays STAGED under new
   manager). (Partly covered — make the exit-by-stage ordering explicit.)
4. **Idle suppression for exited** — already have `test_returned_girl_has_no_idle_
   flag`; add the archived-girl variant.
5. **Owner `/start` → `waiting_question`** — `test_owner_start.py` already asserts
   `state.set_state(QASg.waiting_question)` (added this session). Add a content-
   filter-level test that an owner text message is NOT blocked once the state is set
   (the actual symptom the owner hit).
6. **UZ-branch test per new templates file** (templates.md mandate).
7. Keep all existing report tests green (`test_display_tokens`, `test_detailed_rows`,
   `test_summary_tables`, `test_girl_sort`, `test_pipeline_report_service`,
   `test_report_repo`, `test_report_logging`, `test_report_handler`,
   `test_owner_report_e2e`).

---

## 8. Work area 5 — Spec sync for PART A (full sync incl. Part B is §13.1)

This section covers the PART A (refactor) spec impact only; the complete spec sync
(both parts, including the Part B behaviour changes) is mandated by §13.1 and is the
FINAL task of Execute.

- **Manager spec `docs/qa/report.md` (Part A side)** — the refactor changes NO
  behaviour, so re-verify every RU/UZ string STILL matches the MOVED template
  literals (the string move doubles as a drift-audit). Part A adds no new manager-
  facing strings. (Part B DOES add manager-facing changes — caption, data answers —
  handled in §11.2/§11.3 + §13.1.)
- **System spec `docs/qa/system/report.md` (Part A side)** — UPDATE the technical map
  to the new module layout: the `templates/` package, `event_query.py`, the single
  fold entry, the report-local `FunnelColumn`/`FailureColumn` enums, the fold-once
  optimization, the golden-snapshot test. (Part B adds the caption/suppress flow, the
  full data-mode shape + scope filters, the pin, the idle owner-chat sweep — also in the system
  spec, per §13.1.)
- Drift-lock suite `tests/libs/docs/` must stay green (Cyrillic only inside RU/UZ
  tables, STRICT-RULE banner present, no duplicated body strings).

---

## 9. File map (before → after)

```
potential/services/report/
  display_tokens.py        → keeps LOGIC only; strings come from templates/
  summary_tables.py        → keeps build logic; labels from templates/summary.py;
                             returns dict keyed by FunnelColumn/FailureColumn enums
  detailed_rows.py         → uses event_query + templates; MAY split (optional)
  girl_sort.py             → uses event_query.has; reuses pre-folded CandidateRow
  contact_fold.py          → unchanged (the ONE fold entry)
  event_query.py           → NEW: shared event/payload helpers
  enums.py                 → NEW: FunnelColumn, FailureColumn (report-local)
  templates/__init__.py    → NEW
  templates/detail.py      → NEW
  templates/summary.py     → NEW
  templates/headers.py     → NEW
potential/services/pipeline_report_service.py → fold-once; pass CandidateRow down
                                                 (+ §11.3: compact_data full record)
potential/repositories/report_repo.py         → unchanged by Part A
libs/excel/workbook.py, libs/common/report_window.py → UNCHANGED (already libs)
```

Part B touches additionally (behaviour fixes — see §11):
```
potential/mcp_tools.py                         → §11.2 caption + suppress marker;
                                                 §11.3 scope filters on the data tool
qa/features/qa_assistant/templates.py          → §11.2 report_ready_caption (typed)
qa/features/qa_assistant/handlers/handler.py   → §11.2 suppress Claude's 2nd message
call_bot/features/trainee/handlers/start.py    → §11.4 pin the owner Home
libs/scheduler/ (+ a new job module)           → §11.5 idle owner-chat sweep (1h)
docs/qa/system/assistant-claude.md             → §11.1/11.2/11.3 brain updates
tests/libs/docs/ (new drift-locks)             → §11.1 no "trainee" in skill sources;
                                                 §11.6 .dockerignore ↔ SKILL_PROJECTS
.dockerignore                                  → §11.6 re-include webapp/ad_telegram
                                                 (DONE 7f33be18) — guard in setup script
scripts/setup_qa_assistant.sh                  → §11.6 per-project "0 skills" build guard
call_bot/features/trainee/render_card.py (+ edit helper) → §11.7 retry on render
libs/providers/infra.py::InfraProvider.bot     → §11.8 AiohttpSession timeout ~25–30s
RedisQASession + the sweep job module          → §11.5 last_activity stamp + idle sweep
```

Files affected (for the Plan's skill-checklist audit) — covers BOTH parts:
- Pure Python service refactor + new modules (Part A) → `python-design-patterns`,
  `python-idioms`, `python-layered-architecture`, `python-performance` (fold-once).
- New tests + golden snapshot → `python-testing-strategies`, `test-quality`.
- Telegram surface (Part B): file caption + `send_document`, `pin_chat_message`,
  `delete_messages` → `telegram-features` (mock-server parity for any newly-used
  method — `pin_chat_message`/`send_document` caption already supported; verify).
- Scheduled job + fire-and-forget cleanup (§11.5) → `async-python-patterns`.
- Content-filter touched by the owner-`/start` test (§7.1.5) → `middleware`.
- Structured logging on every new path (§13.3) → `structured-logging`.
- DI for the new job (resolve from container) → `dependency-injection` rules.
- No DB schema / migration / SQL change → `postgres-patterns` SKIP.
- No new HTTP route → `fastapi` SKIP; `docker` SKIP.
- Redis used via existing sessions (no new structures) → `redis-patterns` light.

---

## 10. Pre-mortem / risks

- **R1 — a refactor silently changes the output.** Mitigation: the golden snapshot
  (§7.1.1) captured from current code BEFORE any change; run it after EVERY task.
- **R2 — touching the shared fold/enums ripples into the normalizer/card/list.**
  Mitigation: contract §1.3 forbids it; new enums are report-local; grep that
  `track_state/fold.py` and shared enums have ZERO diff at the end.
- **R3 — UZ text gets re-translated by accident during the string move.**
  Mitigation: copy `uz=` literals VERBATIM; the per-file UZ test + the golden text
  comparison + the docs drift-lock all catch a changed UZ string.
- **R4 — fold-once changes ordering because a function mutated the CandidateRow.**
  Mitigation: CandidateRow is a frozen/read model; pass by value; golden test guards.
- **R5 — import cycle from the new `templates/` package or `event_query`.**
  Mitigation: templates depend on nothing report-internal; `event_query` depends
  only on models + enums; lazy import only if a cycle appears (none expected).

Part B:
- **R6 (§11.3) — token blow-up burns the $200/mo pool.** Full per-girl data × 85 on
  every question is large. Mitigation: scope filters + brain instructed to pull the
  narrowest slice; window bounds the set; post-deploy Usage check; tighten if needed.
- **R7 (§11.2) — the suppress marker hides a FAILURE → silent owner.** Mitigation:
  suppress ONLY when a file was actually sent; failure/empty still replies (§11.2 edge
  + §13.5). A test asserts the failure path still answers.
- **R8 (§11.5) — the idle sweep deletes a report file the owner wanted to keep, or
  deletes the wrong message.** Accepted by design ("keep only the Home"); the owner
  can rebuild any report on demand. Guard: the main Home id is always excluded; a
  per-owner try/except so one failure never wipes the wrong chat or aborts the batch.
- **R9 (§11.3) — PII egress.** Does NOT widen: the `data` JSON carries exactly the
  .xlsx's content (pipeline chain + summary), which the manager already receives as
  the file; no anketa/phone/medical fields are added. Names + notes already go to the
  model today. No secrets ever.
- **R10 (§11.1) — the drift-lock false-positives on the code token `trainee`.**
  Mitigation: the grep scopes flat specs + brain ONLY (never `system/`, `docs/plans/`,
  or code), word-boundary, case-insensitive.

---

## 11. PART B — OWNER BEHAVIOUR FIXES (approved 2026-06-15)

> EIGHT approved fixes found this session — §11.1–§11.5 on the assistant/owner
> surface, §11.6–§11.8 infra/resilience (skill packaging, render retry, bot timeout).
> **Each one is verified NOT to change the .xlsx grid** (they touch captions / the
> data-mode JSON / the owner `/start` / a scheduled job / the assistant brain /
> packaging / the render+session timeout — never the workbook cells), so the Part A
> golden snapshot (§7.1 item 1) stays valid and is NOT re-captured.
> Each fix carries its own root cause, the exact fix, the spec/brain update, and the
> tests. They are independent of the Part A refactor and of each other.
>
> Index: 11.1 assistant says "менеджер" not "тренер" · 11.2 typed report = one
> message · 11.3 answer data questions in text · 11.4 pin Home on owner /start ·
> 11.5 auto-clean owner chat 1h after it goes idle (reset on activity) · 11.6 assistant must ship a skill for EVERY
> SKILL_PROJECTS project (webapp + ad_telegram were silently missing) · 11.7 bounded
> retry on the background card render (transient Telegram timeout self-heals) · 11.8
> bot Telegram timeout < FSM lock TTL (kills LockNotOwnedError; same root as 11.7).

### 11.1 — The assistant must NEVER say "тренер"/"trainee" — always "менеджер"/"manager"

The in-bot assistant addresses the user as the **manager** (RU «менеджер», UZ
«menejer»). It must NEVER call them "тренер" / "trainee" anywhere — answers,
clarifications, refusals. The role value in CODE stays `trainee`
(`ManagerRole.TRAINEE`) — that is INTERNAL only and is never surfaced to the user;
this fix is about the WORDING the assistant reads and emits, not the enum.

Why the assistant still says «тренер» right now: it serves STALE generated skills.
The skill SOURCES (flat specs) are already clean, but the live copies are old.

State at design time (verified 2026-06-15):
- Flat manager specs (`docs/call|potential|qa|ad_telegram|visa|webapp/*.md`) — the
  skill SOURCES — already contain **0** "trainee" (fixed earlier this session,
  commit c59b4c5e). ✓
- Assistant runtime brain (`docs/qa/system/assistant-claude.md` →
  `qa-assistant/CLAUDE.md`) — already says "manager/owner" only, **0** "trainee". ✓
- Generated skills on disk (`qa-assistant/.claude/skills/**`, gitignored) — **21
  files still contain "trainee"** because they were generated BEFORE the fix. They
  are rebuilt from the (clean) flat specs by `setup_qa_assistant.sh` on every
  deploy → regenerating produces clean skills. The live bot is serving the stale set.

Work for this fix:
1. **Regenerate the skills** — run `setup_qa_assistant.sh` and confirm
   `grep -ric trainee qa-assistant/.claude/skills/` returns 0 (and that it happens
   automatically on deploy). This is what makes the live assistant stop saying
   «тренер». No source edit needed — the sources are already clean.
2. **Add a durable drift-lock** in `tests/libs/docs/` that FAILS if ANY flat
   manager spec (the skill source, all `SKILL_PROJECTS`) OR the assistant brain
   (`docs/qa/system/assistant-claude.md`) contains the word "trainee" /
   "Trainee" / "тренер" (case-insensitive, word-boundary). This guarantees the
   wording can never regress into a skill the assistant loads. The CODE role token
   `trainee` is NOT in scope of this grep (it scopes docs/specs only).
3. **Re-verify** after regen: a spot answer from the assistant about "who opens the
   card" must read «менеджер», never «тренер».

Scope note: the `system/` specs and `docs/plans/**` design docs may still contain
"trainee" where it names the literal code role / path (`features/trainee/`,
`ManagerRole.TRAINEE`, `RedisTraineeSession`, historical plan text) — those are
NOT read by the assistant and are intentionally LEFT (the drift-lock scopes flat
specs + brain only, never `system/` or `docs/plans/`).

### 11.2 — Report via the assistant (MANUAL / typed request) must arrive as ONE message, not two

**Scope: the TYPED path ONLY** (the manager writes "за июнь сделай" and the
assistant calls the tool). The **📊 button path is already correct** (one message:
file + caption) and is **NOT touched by this fix** — its current caption and flow
stay exactly as they are.

**Symptom (screenshot 2026-06-15):** when the manager asks in words ("за июнь
сделай"), the assistant produces TWO messages:
1. the `.xlsx` document — sent by the `report_potential` tool **with NO caption**;
2. a separate text bubble from Claude: «📊 Отчёт за июнь готов — файл уже отправлен
   выше! Если нужен другой период или есть вопросы по данным — спрашивайте.»

**Wanted:** ONE message — the `.xlsx` document carrying the caption, and Claude adds
nothing. Caption text (RU):

> 📊 Отчёт за {period} готов! Если нужен другой период или есть вопросы по данным — спрашивайте.

UZ equivalent taken/authored to match (owner to confirm the UZ wording).

**Root cause (verified):** `potential/mcp_tools.py::_run`, `mode=="file"` branch
calls `ctx.bot.send_document(...)` WITHOUT a `caption=`, then returns
`_text("file sent")`. The assistant handler (`qa/.../handlers/handler.py`) then
ALWAYS sends Claude's `final_text` as a second message via `send_llm_text` (and if
Claude returned nothing it shows the `could_not_answer` banner — so Claude cannot
simply stay silent today). The button path
(`report_handler.build_and_send`) already does it right: file WITH
`caption=QATemplates.report_caption(...)`, no Claude text.

**Fix (behaviour change — the .xlsx is UNCHANGED, so the golden snapshot stays valid;
this changes only the Telegram message/caption):**
1. New caption template `QATemplates.report_ready_caption(period_phrase)` = the full
   two-sentence text above (RU + UZ via `_t`), used by the TYPED path only. The
   button path keeps its existing `report_caption` UNCHANGED (out of scope).
2. `report_potential` `mode=file` sends the document WITH that caption, and signals
   the handler that the answer is COMPLETE so Claude's text is NOT sent as a second
   message. Recommended mechanism (deterministic, no reliance on Claude staying
   silent): the tool result carries a marker (e.g. a `ToolResult` field
   `suppress_reply=True` / a sentinel) that `on_question_logic` checks — when set
   AND the tool already sent a user-visible message, the handler skips
   `send_llm_text(final_text)` and skips the `could_not_answer` fallback. (Plan
   decides the exact wiring; do NOT make it depend on Claude emitting empty text.)
   **EDGE — suppress ONLY on success.** The marker is set ONLY when a FILE was
   actually sent. On `mode=file` failure (`ReportBuildError` → the tool's
   `is_error` apology) OR the empty-window case ("no girls in window"), NO file is
   sent → the marker is NOT set → Claude's text (the apology / the "no girls"
   narration) MUST still reach the manager. Never leave the manager with silence
   (logging.md §5 / error-handling.md §3).
3. **Period phrase:** the custom window has no canned phrase (`kind="custom"`). The
   assistant knows the period in the manager's words ("за июнь"). Recommended: the
   tool gains an optional `period_label` arg that Claude fills IN THE MANAGER'S
   LANGUAGE; the caption uses it. Fallback if absent: derive a neutral phrase from
   the dates (e.g. `01.06–15.06`). (Plan picks one; keep the label language-correct.)
4. **Brain update** (`docs/qa/system/assistant-claude.md` → `qa-assistant/CLAUDE.md`):
   after a successful `report_potential mode=file`, the file message (with caption)
   IS the complete answer — Claude must not add another text message.

**Spec + tests touched by this fix (TYPED path only):**
- Manager spec `docs/qa/report.md` §3 ("The file is a separate message") + §4 —
  document that on the TYPED path the file arrives as ONE message with the caption
  and no extra text bubble (button path description stays as-is); add the typed-path
  caption to «All strings (RU / UZ)».
- System spec `docs/qa/system/report.md` — the tool's caption + reply-suppression flow.
- Tests: the `report_potential` tool / `on_question_logic` tests — assert the file
  is sent WITH the caption and NO second `send_llm_text` happens on the typed file
  path; caption UZ-branch test. Button-path tests (`test_report_handler`,
  `test_owner_report_e2e`) must stay GREEN unchanged (proof the button path is intact).

### 11.3 — The assistant must answer ANY Потенциальные question precisely in TEXT (from the full file-level data), file becomes an OFFER

**Symptom (screenshot 2026-06-15):** asked «расскажи сколько сегодня девушек с
обзвона попали в Потенциальные, причины и источник», the assistant replies it
CANNOT answer and tells the manager to build the Excel file. Wrong — it should
answer in text.

**Owner decision (2026-06-15): «только по файлу но точечно».** Plain meaning: the
assistant gets the SAME data that goes INTO the Excel file — no more, no less — and
just PRESENTS it pointwise in a normal chat message instead of telling the manager
to build the file. So the answer is bounded by what the file contains (the pipeline
view), but delivered precisely: one girl, a table re-sliced a different way, two/
several tables combined, or the numbers re-cut — **separately per each manager**.

This means NO new fields beyond the file: phone / age / city / BMI / blood type /
raw analysis values are NOT in the .xlsx, so they are NOT added here either (a
question needing them → answer what the file knows + OFFER the file/card). The PII
surface does NOT widen — it is exactly the file's content, which the manager already
receives as the .xlsx; names + notes already go to the model today.

**Why it can't today (verified):** `report_potential` `mode=data` →
`PipelineReportService.compact_data` → `_compact_girl` returns only
`{name, stage, status, program, notes}`. The model is not limited — the JSON is far
thinner than the file (no source, no entry date/reason, no per-step chain, no
summary tables). So it cannot re-present "what the file would show".

**Fix:** make `mode=data` return the SAME dataset the .xlsx is built from, grouped
PER MANAGER, so the assistant can re-present it pointwise:
- per girl, the file's detailed-row data: `name`, `source`, `entry`, `entered`
  (added date), `program`, `status`/`stage`, and the per-step CHAIN (each action:
  type, created/due/closed dates, status, note text) + exits (returned / archived +
  reason / reassigned / flown) with dates — i.e. the `RowOut` rows the detailed
  sheet renders, as JSON.
- per manager, the 5 SUMMARY tables' numbers (funnel / failures / exits / sources /
  programs) — the same cells the summary sheet shows.
REUSE the existing fold + §5 `event_query` + the detailed-rows builder + the summary
builder — do NOT re-derive. The .xlsx and the `data` JSON become two renderings of
ONE dataset. (This is the same content as the file — nothing the manager can't
already get from the .xlsx.)

**The ONE hard flag the Plan MUST resolve — Claude budget ($200/mo Agent SDK pool).**
The full per-manager chains + tables × up to ~85 girls is much larger than the old
lean summary → higher per-question token draw. Mitigation = SCOPE to the question:
the tool gains optional filters (`manager`, one-girl by `name`, `only_overdue`,
`only_donors`, a tighter window) and the brain passes the NARROWEST scope that
answers the question (one-girl question → one girl, one-manager question → that
manager, not all 85). The window already bounds the set. After deploy, CHECK the
"Agent SDK" Usage line (1-day ×30); tighten the default scope if it burns.

**Brain update** (`docs/qa/system/assistant-claude.md` → `qa-assistant/CLAUDE.md`):
`mode=data` carries the file's full dataset per manager (with scope filters) — ANSWER
the question directly and precisely in the manager's language, re-presenting/​
combining the data as asked, per manager; OFFER the file as an extra; NEVER refuse a
data question by punting to the file. For a field the file does not have, say what is
known and offer the card/file. Pass the narrowest scope (budget).

**Spec + tests:**
- System spec `docs/qa/system/report.md` — the `compact_data` shape == the file's
  dataset per manager + the scope filters; note it is the same content as the .xlsx.
- Manager spec `docs/qa/report.md` — (behaviour-facing) the assistant answers data
  questions precisely in chat (one girl, re-sliced/combined tables, per manager) and
  offers the file; no new on-screen strings (the JSON is internal; the assistant
  phrases answers itself in RU/UZ).
- Tests: `compact_data` carries the per-girl chain + per-manager summary numbers +
  honours each scope filter; one-girl scope returns one girl; only-overdue excludes
  non-overdue; per-manager grouping preserved; existing compact-data tests updated.
- Golden xlsx snapshot UNAFFECTED (this touches `mode=data`, not the .xlsx build).

### 11.4 — Pin the ❓ Помощник Home message on the owner's /start

**Wanted:** when the owner presses `/start`, the assistant Home message (❓ Помощник
— «Помогу разобраться в боте и соберу отчёт… 📞 Звонки / 💎 Потенциальные / 📣
Реклама / 📋 Анкета …») is PINNED in the chat, so it stays at the top.

**Current state (verified):** the owner `/start` branch
(`call_bot/features/trainee/handlers/start.py`, the `role is ManagerRole.OWNER`
block) sends the Home via `bot.send_message` and saves its id, but does **NOT** pin
it. The pin mechanism already exists for the обзвон anchor
(`call_bot/services/main_message_service.py:84`):
`bot.pin_chat_message(chat_id, message_id, disable_notification=False)` wrapped in
`try/except (TelegramBadRequest, TelegramNotFound)` + a debug log.

**Fix:** in the owner `/start` branch, after sending the Home and saving
`main_msg_id`, pin that message mirroring the existing pattern (same try/except +
log; `disable_notification=True` so it does not ping the owner). Notes:
- The Home message is EDITED in place when a report is built (Home → «⏳ Собираю…» →
  Home). Editing keeps the pin — no re-pin needed.
- The next `/start` deletes the old Home (cleanup) which clears its pin, then sends
  + pins a fresh Home — so only the current Home is ever pinned.

**Scope:** OWNER `/start` only (his resting surface IS the ❓ Home). Regular managers
are NOT affected — their `/start` shows обзвон, whose anchor is already pinned today;
their ❓ Home appears on tab-switch, not `/start` (out of scope for this fix).

**Tests:** `tests/call_bot/features/trainee/test_owner_start.py` — assert
`bot.pin_chat_message` is awaited with the Home `main.message_id` on owner `/start`;
the mock server already supports `pin_chat_message` (trainee anchor test uses it).
Golden xlsx UNAFFECTED.

### 11.5 — Auto-clean the owner's chat 1h AFTER the conversation goes idle (reset on new activity), keep only the Home

**Wanted (owner decision 2026-06-15):** clean the owner's assistant conversation
(his questions, the assistant's answers, the sent report files) **one hour after the
conversation stops** — i.e. one hour after his LAST message/reply, AND only if he has
not written anything since. Any new message RESETS the hour. Always keep ONLY the
pinned ❓ Помощник Home message. NOT a fixed wall-clock timer — it follows activity,
so a chat the owner is actively reading/working is NEVER wiped mid-use.

**All pieces already exist** (verified):
- Scheduler: `libs/scheduler/scheduler.py` (APScheduler; nightly + lock sweeps run on it).
- Per-owner tracked message ids: `RedisQASession` (`add_msg_id` is called on EVERY
  incoming question AND every answer/report-file the assistant sends) — so
  `get_msg_ids(tid)` is the full conversation set; `clear(tid)` empties it.
- The main Home id: `RedisTraineeSession.get_main_msg_id(tid)` (NOT in the QA set).
- Owner list: `manager_repo.get_active_by_role(ManagerRole.OWNER)`.
- Deletion: `delete_messages_chunked` (chunks of 100, suppresses
  `TelegramBadRequest`/`TelegramNotFound`).

**Fix — idle-based sweep (timestamp + frequent check; chosen over a fixed timer):**
1. **Track `last_activity`** per owner: stamp `now_tashkent()` into a Redis key
   (e.g. `qa:last_activity:<tid>`) on EVERY tracked message — piggyback on
   `RedisQASession.add_msg_id` (it already fires on both the inbound question and
   the outbound answer/file). "Conversation stopped" = no `add_msg_id` for 1h.
2. **A frequent sweep job (~every 15 min)** on the scheduler. For each active owner:
   - `ids = await qa_session.get_msg_ids(tid)`. If EMPTY → **no-op, skip** (nothing
     to clean; no `last_activity` needed).
   - read `last_activity`; if `now - last_activity < 60 min` → **skip** (still in the
     conversation — do NOT wipe what he is reading).
   - else (idle ≥ 60 min): drop `get_main_msg_id(tid)` from `ids`,
     `delete_messages_chunked(bot, tid, ids)` (best-effort; Telegram deletes only
     messages < 48h old), `await qa_session.clear(tid)`, and clear the
     `last_activity` key. The pinned Home is never in `ids` → it stays, still pinned.
3. **Reset semantics:** a new message updates `last_activity` → the 60-min idle window
   restarts → the next sweep that sees idle ≥ 60 min cleans. Effective cleanup lands
   ~60–75 min after the last message (within one sweep interval) — fine for "tidy up".

**Why timestamp + sweep, not a per-owner one-shot timer:** a one-shot rescheduled on
every message would be exact-to-the-minute but must be cancelled/rescheduled per
message and re-armed on restart. The Redis timestamp + a cheap 15-min sweep is
simpler, restart-safe (the timestamp survives), and reads only a handful of owner
keys per tick.

**Scope:** OWNER chats only (user request «у овнера»). Regular managers are NOT
touched — their обзвон surface has its own `/start` cleanup model.

**Edge cases / notes:**
- **No conversation** (owner never wrote, or already swept) → `get_msg_ids` empty →
  the sweep does NOTHING for him (clean no-op, no error).
- **Owner actively in the chat** when a tick fires (idle < 60 min) → SKIPPED, his
  conversation stays — the whole point of the idle model.
- Single-worker process (main.md) → one APScheduler instance; a missed tick after a
  restart is harmless (the next tick cleans; `last_activity` is in Redis).
- Per the persistent State rule, both the tracked ids and `last_activity` live in
  Redis; the job adds no new in-memory user state.

**Tests:** the cleanup function — (a) idle ≥ 60 min + N tracked ids + a main id →
`delete_messages_chunked` called with the N (NOT the main) + `clear` + `last_activity`
cleared; (b) idle < 60 min → NOTHING deleted (skip); (c) empty conversation → no-op;
(d) `add_msg_id` stamps `last_activity`; a wiring test that the ~15-min sweep job is
registered. Golden xlsx UNAFFECTED.

**Files-affected note (for the Plan skill-checklist):** new background job → read
`async-python-patterns` (fire-and-forget / scheduled work) + the scheduler wiring;
no DB schema change; no report-build change (this is independent of §1–§7 refactor,
but ships in the same phase).

### 11.6 — The assistant must ship a skill for EVERY SKILL_PROJECTS project (webapp + ad_telegram were silently dropped)

**Symptom (found on the 2026-06-16 deploy):** the live assistant had skills only for
call / potential / qa. **webapp** (the Mini App anketa form) and **ad_telegram** (the
ad-lead intake) had NO skills → the assistant could not answer questions about them.

**Root cause — two lists that must agree, with nothing enforcing it:**
- `scripts/setup_qa_assistant.sh` already loops over EVERY project in
  `SKILL_PROJECTS=(call potential qa webapp ad_telegram)` and reads
  `docs/<proj>/*.md`. The script is NOT wrong and does NOT need to read other
  folders — it already reads all of them.
- But `.dockerignore` excludes `docs/*` then re-includes ONLY `!docs/potential`,
  `!docs/call`, `!docs/qa`. `webapp` + `ad_telegram` were never added. So at the
  Docker build (`COPY . .` honours `.dockerignore`, then `RUN setup_qa_assistant.sh`)
  those flat specs were dropped from the build context → their `SKILL.md` were never
  generated.
- The script's only guard is "≥ 1 skill TOTAL" — call/potential/qa produced skills,
  so the guard passed and the missing two were **silent** (no build failure).

**Fix (3 parts):**
1. **`.dockerignore` — re-include every SKILL_PROJECTS project.** Added `!docs/webapp`
   + `!docs/ad_telegram` (+ a comment tying the allowlist to SKILL_PROJECTS).
   **DONE this session — commit `7f33be18`.** Takes effect on prod only after a
   rebuild/redeploy.
2. **`setup_qa_assistant.sh` — per-PROJECT guard.** After generating, FAIL the build
   if ANY project in `SKILL_PROJECTS` produced ZERO skills (not just "zero total").
   Turns a silent gap into a loud build error so the next missing project is caught
   at build time, not by eye on prod.
3. **Drift-lock test (`tests/libs/docs/`).** Assert that for EVERY project in
   `SKILL_PROJECTS` (parsed from the script) `.dockerignore` contains a matching
   `!docs/<proj>` line. This is the REAL root fix: the two lists can never diverge
   again. (Optionally also assert each SKILL_PROJECTS project has ≥1 flat
   `docs/<proj>/*.md` spec.)

**Tests:** the drift-lock (#3); a guard test that `setup_qa_assistant.sh` exits
non-zero when a SKILL_PROJECTS folder is empty/absent.

**Scope note:** infra/deploy fix, independent of the report refactor (Part A) and of
the other Part B fixes; ships in the same phase. Golden xlsx UNAFFECTED. Part 1 is
already on master and only needs the next deploy; parts 2–3 are new work for this
phase.

### 11.7 — Bounded retry on the background card render so a transient Telegram timeout self-heals (no topic noise, invisible to the manager)

**Symptom (prod, 2026-06-16):** `background_render_failed` ERROR forwarded to the
topic — `TelegramNetworkError: HTTP Client says - Request timeout error` raised by
`edit_message_text` inside the обзвон card render (`render_card.py`). The card did
not update that one time; the error spammed the error topic.

**Reality (measured):** ~3–6/day, also present BEFORE the 2026-06-16 deploy (first
today at 07:29, deploy was 09:17; 3× the day before) → a transient network timeout
between the EC2 host and `api.telegram.org`, NOT a regression and NOT deploy-caused.
The render is **fire-and-forget** (the manager already got an instant callback
answer), so it is OFF the manager's critical path — a card that misses an update
self-heals on the next action.

**Root cause:** the bot uses aiogram's DEFAULT `AiohttpSession` timeout (60s) — the
`socket_timeout=5` in `infra.py` is REDIS, not the bot. So a hung edit waits ~60s
then fails. Per `handlers.md §18` `TelegramNetworkError` is intentionally NOT caught
by `edit_message` (it propagates to the fire-and-forget callback, which logs). There
is NO retry — which violates `error-handling.md §4` ("retry with backoff for ALL
external I/O; external APIs → `@stamina.retry`"). Web/maintainer consensus (aiogram
docs + issue #1198) is the same: catch `TelegramNetworkError` and retry.

**Fix (surgical, manager-invisible):**
1. **Faster timeout on the card edit** — a hung edit must fail fast, not hang ~60s.
   **SUPERSEDED by §11.8:** instead of a per-call `request_timeout`, §11.8 sets a
   GLOBAL bot session timeout ≈ 25–30s (< the 60s FSM lock TTL), which covers the
   card edit AND fixes the LockNotOwnedError. Do NOT also add a per-call timeout here
   — the global one is enough. (Keep retry, below.)
2. **Bounded retry on the background render** — wrap the render in a `stamina` retry
   on `TelegramNetworkError` only (≈2 retries, ~0.5–1s backoff). The retry layer sits
   in the render path / fire-and-forget wrapper, so `edit_message` itself still
   "propagates" (handlers.md §18 stays literally true — the retry wraps AROUND it,
   it does not make `edit_message` swallow the error). A transient blip recovers in a
   couple of seconds and the card updates; only an all-attempts-failed render logs
   `background_render_failed` (ERROR) → topic noise drops to near-zero.

Do NOT just downgrade the log to WARNING — that hides it AND leaves the card stale;
the retry actually fixes the stale card.

**Scope:** the обзвон card render path only (`call_bot/features/trainee/render_card.py`
+ the edit helper). Invisible to the manager (fire-and-forget, off critical path).
Independent of the report refactor and the other Part B fixes; ships in the phase.
Golden xlsx UNAFFECTED.

**Tests:** render retries on `TelegramNetworkError` and succeeds on attempt 2 (no
ERROR logged); a persistent failure logs `background_render_failed` AFTER the retries
are exhausted. A non-network error (e.g. `TelegramBadRequest`) is NOT retried (handled
as today). (The faster-timeout half is owned by §11.8's global session config — assert
it there, not here.)

**Logging:** keep `background_render_failed` ERROR only on FINAL failure (after
retries); an intermediate retry may emit a single WARNING. No behavioural-capture
change (this is an outbound-render concern, not a manager action).

### 11.8 — `LockNotOwnedError` from a handler's bot-call hanging past the FSM lock TTL (same root as §11.7)

**Symptom (prod, 2026-06-16, 09:34 / 09:35):** `redis.exceptions.LockNotOwnedError:
Cannot release a lock that's no longer owned`, raised from aiogram's FSM
`events_isolation.lock(...)` release, masking the real error. Traces:
`ad_telegram/.../handlers.py on_start → bot.send_message` and
`call_bot/.../start.py:86 handle_cmd_start → bot.delete_message` — both a
SYNCHRONOUS Telegram call INSIDE the FSM-locked handler that hung ~60s on the same
transient network timeout (§11.7).

**Reality (measured):** today 4, yesterday 0 — a clustered network bad-patch, NOT a
regression and NOT the deploy (deploy 09:17, errors 09:34+). Harmless: the lock had
already auto-expired (no deadlock, no data loss); the only damage is topic noise +
the underlying `TelegramNetworkError` being masked by the release error.

**Exact root (measured):** the FSM `events_isolation` lock TTL =
`DEFAULT_REDIS_LOCK_KWARGS = {'timeout': 60}` (aiogram default) AND the bot's
Telegram request timeout = 60s (aiogram default `AiohttpSession`). They are EQUAL —
a race. A Telegram call inside a locked handler that hangs the full 60s expires the
lock at the same instant → the `async with redis.lock(...)` release finds the token
gone → `LockNotOwnedError`.

**Fix — one change that fixes BOTH §11.7 and §11.8:** give the bot a custom
`AiohttpSession` with a **global timeout ≈ 25–30s** (strictly < the 60s FSM lock
TTL), set in `libs/providers/infra.py::InfraProvider.bot`. Then ANY hung Telegram
call (send/edit/delete, in any handler) fails at ~25–30s — the handler unwinds and
releases the lock while it is still owned (well inside 60s) → `LockNotOwnedError`
cannot occur. This SUPERSEDES §11.7's per-call `request_timeout` (the global session
timeout covers the card edit too); §11.7's retry-on-render still applies on top.
Safe: no legitimate Telegram call (incl. the ~30 KB xlsx `send_document`) needs >25s.

**Scope:** one-line-ish session config in `infra.py` (+ keep the §11.7 retry). Fixes
every handler, not just the card. Invisible to the manager. Golden xlsx UNAFFECTED.

**Tests:** the bot is built with the custom session timeout (assert the configured
total timeout < 60); (the LockNotOwnedError path itself is aiogram-internal — the
guarantee is "Telegram timeout < lock TTL", asserted on the config, not by
simulating a 60s hang).

**Alternative considered + rejected:** raising the FSM lock TTL above the request
timeout (e.g. 90s) — rejected: it just lengthens how long a stuck handler blocks the
same FSM key, hurting the §15 serialization UX; capping the request timeout BELOW the
lock TTL is the correct direction.

---

## 12. Definition of done

Part A (refactor):
- All report strings live in `templates/`; zero `_t()` left in report service logic.
- No duplicated `_has`/fold; one `event_query` module; one fold entry.
- Summary columns keyed by `FunnelColumn`/`FailureColumn` enums; `kind`/`reason`
  are `Literal`. No shared enum touched.
- Each girl folded once per build.
- Golden snapshot + the §7.1 tests added and green.
- `track_state/fold.py` + shared enums + normalizer: `git diff` empty.

Part B (behaviour fixes):
- 11.1 — generated skills regenerated, 0 "trainee" in skill sources + brain; the
  drift-lock added and green.
- 11.2 — TYPED report = ONE message (file + caption); no second text on success;
  apology/empty still replies on failure; button path tests still green.
- 11.3 — `mode=data` carries the full per-girl record + scope filters; the assistant
  answers data questions in text (verified by a manual probe), never punts to file.
- 11.4 — owner `/start` pins the Home (test asserts `pin_chat_message`).
- 11.5 — the owner-chat sweep cleans 1h after the conversation goes idle (reset on
  new activity), keeps only the pinned Home, skips an active or empty chat; `add_msg_id`
  stamps `last_activity`; idle / not-idle / empty + job-registration tests green.
- 11.6 — `.dockerignore` re-includes every SKILL_PROJECTS project (DONE, `7f33be18`);
  `setup_qa_assistant.sh` fails the build if any SKILL_PROJECTS project yields 0
  skills; drift-lock test ties `.dockerignore` `!docs/<proj>` to SKILL_PROJECTS;
  prod assistant has `webapp-*` + `ad_telegram-*` skills after redeploy.
- 11.7 — the обзвон card render retries a transient `TelegramNetworkError` (≈2x,
  short backoff); the card self-heals, only a final all-attempts failure logs
  `background_render_failed`; non-network errors not retried; tests cover
  retry-then-success + retry-exhaustion.
- 11.8 — the bot uses a custom `AiohttpSession` timeout ≈25–30s (< the 60s FSM lock
  TTL); a hung Telegram call now fails before the lock expires → `LockNotOwnedError`
  eliminated; config test asserts the bot's total timeout < 60.

Cross-cutting (see §13): full default suite green; specs (manager + system + brain)
match shipped code 100%; every new code path logs; `tests/libs/docs/` green; no
duplication introduced.

---

## 13. CROSS-CUTTING MANDATORY (applies to EVERY task, BOTH parts)

These are NOT optional polish — a task that violates one is incomplete.

1. **Specs = code, 100%, and they EXPLAIN.** As the FINAL task of Execute, the
   manager spec `docs/qa/report.md` AND the system spec `docs/qa/system/report.md`
   AND the assistant brain `docs/qa/system/assistant-claude.md` are rewritten to
   match the SHIPPED code exactly — every new behaviour (one-message report, the
   data-mode coverage + scope filters, the pin, the idle owner-chat sweep, the «менеджер»
   wording) is described and EXPLAINED (the "why", not just the "what"). No drift,
   no stale claim, no unexplained branch.
2. **Strict spec style (drift-locked).** Manager spec = English prose + screen
   mock-ups, every RU/UZ on-screen string ONLY in the «All strings (RU / UZ)»
   table (UZ verbatim from the rendering code), STRICT-RULE banner present, ≤500
   lines. System spec = English technical reference. `tests/libs/docs/` must stay
   green (Cyrillic-outside-tables / missing-banner / duplicated-string all fail).
   The new typed-path caption (§11.2) is added to «All strings».
3. **Logging on EVERY new/changed path (logging.md).** Each new code path emits
   `structlog` events at INFO via `structlog.get_logger(__name__)`:
   - §11.2 — the file-sent-with-caption + the reply-suppressed decision.
   - §11.3 — the data-mode pull with its scope (which filter, how many girls) so the
     token draw is reconstructable.
   - §11.4 — `owner_home_pinned` (and the existing pin-failure debug).
   - §11.5 — the sweep job MUST emit a `*_started` AND a `*_completed` event (the
     flow drift-lock requires both) plus a per-owner `owner_chat_swept` with the
     deleted count. Behavioural capture stays central (`BehaviourLogMiddleware`);
     handlers emit business events only, never double-log buttons/messages.
   - §11.7 — an intermediate render retry emits ONE WARNING; the FINAL all-attempts
     failure keeps the existing `background_render_failed` ERROR (no double-logging).
   - §11.8 — `infra.py` logs the configured session timeout once at bot creation.
   - No secrets in logs; PII (name/phone) in log FIELDS is allowed per logging.md §2.
4. **No duplication (DRY, rule of three).** The refactor REMOVES duplication (one
   `_has`, one fold, one templates source); it must not ADD any. Reuse `event_query`
   + the fold + the detailed-rows builder for the §11.3 data JSON instead of writing
   a parallel extractor. Cross-project shared code → `libs/`; intra-potential shared
   → a common potential module; never copy-paste.
5. **Edge cases enumerated per fix (already in §11) — the Plan turns each into a
   test.** Non-exhaustive list to carry forward:
   - §11.2 — build failure / empty window must still reply (no silent owner).
   - §11.3 — a question needing a field genuinely absent from the record → answer
     what is known + OFFER the file, do NOT hallucinate; an empty/zero result is a
     valid answer ("сегодня никто не зашёл"), not a refusal.
   - §11.4 — pin fails (user blocked the bot / already pinned) → suppressed, no crash.
   - §11.5 — messages older than Telegram's 48h delete window → skipped silently;
     the main id missing/stale → still excluded, no crash; the sweep runs even if one
     owner errors (per-owner try/except, one bad owner never aborts the batch).
6. **Architecture / boundaries (CLAUDE.md).** Monorepo boundary (§1.4); thin
   handlers (the tool/handler stay thin, logic in services); DI via Dishka (the new
   job resolves deps from the container, no `container.get` in business code);
   bilingual via `_t` only; state in Redis. New feature surfaces inherit the
   feature-package checklist where they apply.
7. **No edits to `CLAUDE.md` / `.claude/**` during Execute.** (Phase rule.) The backlog
   row for this phase was ALREADY added to `.claude/rules/development-plan.md` at the
   owner's explicit request (commit `2d9918b2`); at phase completion its row is
   removed (the one allowed touch). Do NOT otherwise edit `.claude/**` or `CLAUDE.md`.
