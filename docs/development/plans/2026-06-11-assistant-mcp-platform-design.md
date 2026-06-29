# Assistant MCP tools platform — concept design (6 phases)

Date: 2026-06-11. Status: concept agreed with owner (brainstorming session). This document
is the umbrella concept for SIX phases. Each phase still runs the full cycle (Design →
Plan → Execute → Post-work); its per-phase design doc starts FROM the matching section
here and deepens it — nothing here is final code-level truth yet.

## Problem / goal
The QA assistant (❓ tab) can only answer questions from Skills. The owner wants it to
DO things: build reports (Потенциальные first, Обзвон later), show live demo cards,
answer owner-only questions from server logs, and later advise managers proactively.
Building the Потенциальные report by hand (LLM folding `candidate_events` in-context)
takes ~5 minutes and burns tokens; a deterministic Python builder does it in 1–2 s,
always identically, and almost token-free.

## Core architecture — "constructor" (fixed in phase 1, frozen after)
Three decoupled layers; every later phase only ADDS cartridges, never edits the core:

```
business services (PipelineReportService, LogService, …)   ← all logic; MCP-unaware
        ↑
thin tool wrappers (AssistantTool: name/description/roles/run)  ← 10–20 lines each
        ↑
transport: in-process SDK MCP server (create_sdk_mcp_server)    ← one assembly function
```

- **`libs/mcp/`** — the core: `registry.py` (AssistantTool Protocol + collection),
  `server.py` (filter by requester's role → `create_sdk_mcp_server` → wired into
  `ClaudeProcessManager._build_options` via `mcp_servers` + per-session `allowed_tools`).
  This is the NATIVE Agent SDK extension point (tool = name + description + input schema
  + handler; in-process server, no extra process/IPC) — our only additions are the
  `roles` field and auto-discover registration.
- **Tools live in their domain project** (`potential/`, `call_bot/`, `libs/` for
  cross-project ones), registered via Dishka providers / auto-discover — adding a tool =
  adding a file, zero edits in `libs/` or `main.py` (same pattern as routers, providers,
  assistant skills).
- **Role gate, double-locked**: a tool whose `roles` excludes the requester is NOT
  registered into that session (invisible to Claude), AND the tool re-checks
  `telegram_id` server-side at run time.
- **Button paths never touch Claude**: aiogram handler → service directly. MCP is only
  the second entry for free-text requests. Buttons keep working when the Claude budget
  ($200/mo Agent SDK pool) is exhausted.
- YAGNI guard: one Protocol, one registry, one assembly function. No pipeline engines,
  no inheritance trees.

## Roles
- New `role='owner'` value in `call_bot.managers` (column exists; no migration). Owner =
  clinic owner; added as a manager row → gets bot access incl. ❓ tab. Start simple:
  owner sees all tabs (his lists are just empty); tab-hiding can come later.
- Reports are identical for ALL roles (managers see each other — learning/transparency,
  owner decision 2026-06-11). Owner-ONLY capability: `query_logs` (phase 4).

## Phase 1 — MCP foundation + Потенциальные report + owner role
- `libs/mcp/` core (registry + role gate + server assembly into qa-assistant options).
- `PipelineReportService` in `potential/`: window → SQL over `candidate_events` +
  `contacts` + `managers` → REUSE the fold code (`potential/services/track_state/*`,
  per spec's implementation note) → Excel via openpyxl per
  `manager-pipeline-report.md` (sheet «📊 Сводка» + one sheet per manager; window
  filters GIRLS never actions; statuses as of window end; sorting per spec).
- ❓ tab UI: `[📊 Отчёт по Потенциальным]` button on the (edited) main message →
  window picker (Сегодня / Вчера+сегодня / 7 дней / Этот месяц / Прошлый месяц + hint
  "другой период — словами") → ALWAYS the same fixed short text + the `.xlsx` document.
  No dynamic summary in chat (owner decision). 1–2 s, zero Claude tokens.
- Free-text path: tool `report_potential(window)` — Claude parses arbitrary windows
  («за два месяца», «с 1 по 15 мая») and answers follow-up questions about the report
  by calling the same tool (compact data mode, not the file).
- Edit `QATemplates.enter_prompt()`: keep Q&A intro, add the report capability + how to
  ask (button or words) + "you can ask questions about a generated report".
- Bilingual everywhere (`_t(ru, uz)`); spec pair under `docs/qa/` (manager + system) per
  spec-sync rules; `manager-pipeline-report.md` is the report-shape source of truth.

## Phase 2 — Обзвон report
- Second cartridge: `ObzvonReportService` in `call_bot/` + tool `report_obzvon(window)`
  + second button in the 📊 menu (menu lists report builders from a registry).
- NEEDS ITS OWN SPEC FIRST (like `manager-pipeline-report.md`): columns/rules for
  calls per manager — how many, when, durations, outcomes (reached / no answer / wrong
  number), buttons pressed. Sources: DB (statuses/dispositions), behaviour logs
  (`BehaviourLogMiddleware` — buttons + timings), Unitalk (durations).

## Phase 3 — Training: PDF guidebook + live demo cards (merged by owner decision)
- **PDF guidebook** ("карта"): flow diagram with pictures — how a girl moves through
  the funnel (entry → 🌙 → 💊 → 🧪 → 🥼 → 🤒 → 💉 → ✈️) incl. every branch (doctor
  reject, cancels, archive, return to обзвон); one page per screen: card image +
  callouts for each button and its popup. RU and UZ versions; strings VERBATIM from the
  same `_t` tables as the buttons. Rebuilt on deploy (like assistant skills) so it can't
  drift. Delivered by the assistant via a button or a question.
- **Live demo cards** ("тренажёр"): tool `show_demo_card(screen)` — assistant sends a
  REAL card rendered by the PRODUCTION templates/keyboards on a fake girl; buttons live
  in a separate `demo:` callback namespace (tapping never touches real data) and show
  the real popups / explanations. Note: Telegram has no colored inline buttons — "button
  colors" are our emoji circles (🟢🟡🟠), which the demo reproduces exactly.

## Phase 4 — Owner logs (owner-ONLY tool)
- Tool `query_logs(period, manager?, girl?, event kind?)` in `libs/` — answers "что
  Зайнаб делала сегодня утром?", "что спрашивали у помощника?" (`qa_answer_sent` already
  stores question + answer; behaviour log already binds `manager_id` + `contact_id`).
- **code→human dictionary is the heart**: the tool returns PRE-TRANSLATED human lines
  («10:15 — Зайнаб открыла карточку Камолы»), never raw JSON — Claude only narrates.
  Dictionary is BUILT from the existing registries (`docs/<proj>/logging-events.md` +
  the manager specs' "All strings" tables), never invented. Drift-lock test: a new log
  event without a dictionary entry fails the suite.
- Forbidden-list in the owner-assistant prompt: no event names, callback_data, ids,
  payload/Redis/webhook/table names; girls by name, managers by pseudonym, human time.
  Owner terminology = manager terminology (the words on the buttons) + counters.
- Double lock (registry exclusion + in-tool telegram_id re-check). Solve log retention
  vs window length (Docker rotation) in this phase's design.

## Phase 5 — Advisor rules + dynamic badge on the ❓ tab button
- Deterministic next-step rules over the existing fold (zero LLM): e.g. "COC day 7 and
  no analyses scheduled → suggest", "treatment ends in 2 days, no retake scheduled",
  "period expected tomorrow". RULES ARE COLLECTED FROM THE OWNER at design time, not
  invented.
- Badge: anchor-row tab label re-rendered with counts (`❓ Помощник · 2🟠 1🟡`); update
  on entry/actions + periodic sweep (careful with Telegram edit limits). Entering the
  tab shows the advice list.

## Phase 6 — Advisor quality (Claude critique, batched)
- LLM critique of note quality («слабая заметка — врач не поймёт») and action-sequence
  mistakes. Runs BATCHED (e.g. nightly digest per manager), never per-action — protects
  the $200/mo Agent SDK pool. Builds on phase 5's delivery surface.

## Key decisions log (owner, 2026-06-11)
1. Hybrid trigger: button (primary, token-free) + free text via Claude. Both enter the
   same service.
2. Result message: ALWAYS the same fixed text + xlsx file; no summary in chat; questions
   go to Claude directly. (Telegram can't render wide markdown tables in chat anyway.)
3. Everyone sees everyone's tables (managers learn; team of 3; filter can be added later).
4. Owner role = managers row with `role='owner'`, full bot access for now.
5. One MCP server, many tools; обзвон does NOT need a separate server.
6. Phases 5–7 of the discussion consolidated: training = PDF + demo cards in ONE phase;
   advisor split into rules (deterministic) vs quality (LLM, batched).
7. Phase order after 1 is owner's choice; cartridges are independent.
