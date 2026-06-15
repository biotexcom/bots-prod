# System — Потенциальные report + MCP foundation (MCP1)

The technical twin of `docs/qa/report.md`. Covers the MCP tool foundation, the
role gate, the report build pipeline, the owner surface, and every branch. All
English. Source of truth = the code; this file is the living map.

## MCP foundation (`libs/mcp/`)

Three frozen layers (umbrella design, frozen after MCP1 — later phases ADD a
tool file, never edit the core):

```
business service (PipelineReportService, …)   ← all logic; MCP-unaware
        ↑
AssistantTool (name/description/schema/roles/run)  ← thin wrapper, registry
        ↑
in-process SDK MCP server (create_sdk_mcp_server)  ← one assembly fn
```

- `libs/mcp/registry.py` — `AssistantTool` (frozen dataclass) + `ToolContext`
  (telegram_id, role, bot, container) + a module-level registry
  (`register_tool` / `all_tools` / `clear_registry`). Imports ONLY aiogram,
  dishka, `libs.models.enums` — NEVER a feature project (drift-locked in
  `tests/libs/mcp/test_no_project_import.py`).
- `libs/mcp/server.py::build_assistant_server(ctx) -> (McpSdkServerConfig | None,
  list[str])` — filters tools by `ctx.role`, wraps each visible tool with the SDK
  `tool(...)` decorator (whose handler re-checks the role at call time = the
  SECOND lock), and returns the server + the `mcp__assistant__<name>` allowed-tool
  names. `None` when no tool is visible (caller then passes no mcp_servers).
- **Role gate is double-locked**: a tool the role can't use is not added to the
  server (invisible to Claude) AND the wrapped handler re-checks the role.

## Wiring into Claude (`libs/services/`)

- `ClaudeProcessManager._build_options(resume, *, remember, tool_context=None)` —
  when `tool_context` is present, calls `build_assistant_server`; if a server
  comes back, sets `mcp_servers={"assistant": server}` + `allowed_tools=names`.
  `allowed_tools` is always a LIST (never `None` — the SDK transport does
  `list(allowed_tools)`); empty when no context, so the normalizer path is
  unchanged. The SDK auto-appends `Skill` to allowed_tools, so Skill access is
  preserved alongside the MCP tool.
- `ClaudeProcessManager.send(..., tool_context=None)` forwards it into
  `_build_options`. `claude_runner.run_once(..., tool_context=None)` forwards it
  into `send`.

## The report tool (`potential/`)

- `potential/mcp_tools.py` registers `report_potential` (roles = ALL — the report
  is identical for every role). Input schema: `start`, `end` (ISO dates,
  required), `mode` (`file` | `data`, default `data`). `register()` is idempotent
  (provider discovery may import it more than once). The handler validates the
  window (`libs.common.report_window.validate_window`), resolves
  `PipelineReportService` from `ctx.container`, and:
  - `mode=file` → `build_file(start, end, kind="custom")`; `None` → "no girls in
    window"; else `bot.send_document(BufferedInputFile(...))`.
  - `mode=data` → `compact_data(start, end)` as JSON (compact per-girl folded
    state — NOT the .xlsx, NOT raw events — to protect the Agent SDK pool).
- `potential/providers/pipeline_report.py` provides `PipelineReportService`
  (APP scope, pool only — reachable from BOTH the button handler and the tool)
  and imports `potential.mcp_tools` so registration runs at provider discovery.

## The build pipeline (`potential/services/`)

`PipelineReportService.build_file(start, end, *, kind) -> ReportFile | None`:

1. ONE DB pull: `ReportContactsRepository.get_report_contacts(start, end)` (every
   pipeline girl active OR exited-in-window — FIX #5) + ONE
   `get_batch_for_contacts` for all events (no N+1). The reader runs two fetches
   concatenated: (a) the main query over `contacts` — active (`status IN
   ('hot','warm')`) OR exited-in-window (an `exit_mgr` CTE, DISTINCT-ON the latest
   `_EXIT_TYPES` event; a returned girl with `assigned_to = NULL` is attributed to
   whoever returned her via `COALESCE(c.assigned_to, x.created_by)`); (b)
   `_archived_in_trash` — archived girls are GONE from `contacts` and live in
   `contacts_trash`, so they never reach the main query; this second fetch joins
   `contacts_trash` to the in-window `contact_archived` events (`candidate_events`
   has NO FK to `contacts`, so the chain + the `added_to_pipeline` date survive
   deletion), recovers name/source/entry-date/manager, sets `program_type = None`
   (lost in trash) and `status = 'archived'`.
2. `None` if 0 girls → `report_empty` log → caller sends a short text.
3. Group by `manager_name`; the CPU-bound fold + workbook render runs in
   `asyncio.to_thread` (the event loop never blocks).
4. `report/summary_tables.py` builds the 5 summary tables (each cell = DISTINCT
   girls with that event in the window); per manager, `report/girl_sort.py::
   sort_report_items` orders the girls (see «Girl order» below) before
   `report/detailed_rows.py` builds each girl's chain rows; `report/
   display_tokens.py` holds the bilingual tokens. `libs/excel/` renders the
   workbook (freeze header, autofilter, autosize ≥ header by DISPLAY width —
   emoji count as 2 + room for the filter ▼ arrow — wrap the Full-text column,
   strip emoji variation selectors so ↩️/✈️ never render as tofu, emoji icons
   in-cell). The per-manager sheet prepends a `№` column (girl number on the
   first row), bolds `№` + `Girl` (`bold_columns`), renders the `Full text`
   column's `**bold**` markers as real bold runs (`rich_text_columns` +
   `_markdown_richtext`, markers stripped). The redo/change emphasis on the
   `Action` column is carried by the same `**bold**` markers inside the cell text
   (a `↳` reschedule/extension word, or a repeat/supplement word placed on a NEW
   line under the step by `display_tokens.action_label`), rendered via
   `rich_text_columns` + `wrap_text_columns` on `action_col` — there is no
   separate `bold_cells` / `is_emphasis_action` path any more. `rows_to_cells`
   blanks every `—` filler. A
   medium `separator_rows` rule sits above each girl's first row, and
   `highlight_rows` fills light green every row whose `Created` or `Closed`
   equals the window's last day (the report computes the row/cell sets from the
   `RowOut` list, so the column-count lock on `RowOut` is untouched — the `№`
   column is prepended in the service, not in `RowOut`). The summary sheets bold
   the `Manager` column.
5. Reuse, never re-derive: `track_state/fold.py::build_candidate_row` +
   `ActionIcon` / `status_circle` / program labels — the 1:1 screen source.

**Girl order (`girl_sort.py`, owner decision 2026-06-15):** five tiers
`_FLOWN, _STAGED, _FRESH, _RETURNED, _ARCHIVED = range(5)` — ✈️🟢 flown
(`card_mode == IN_PROGRAM`) → STAGED (active AND idle, by FURTHEST reached stage:
flight → DIF → doctor-2 → doctor-1 → treatment → analyses → coke → period →
other) → 🆕 fresh (`PriorityGroup.NEW`) → ↩️ returned → 🗑 archived. Within one
STAGED stage the key is `(tier, furthest_stage, idle_flag, within, -added)`:
`idle_flag` puts active girls (any open due) above idle ones; `within = min((due
− now).days)` over the open dues replicates the Потенциальные list order (most
overdue first, then the soonest date — `_open_dues`); an idle girl (no open due)
gets `_NO_OPEN` so she falls to the bottom of HER stage, never the bottom of the
sheet. **The exit tiers `_RETURNED` / `_ARCHIVED` are ALSO ranked by
`_furthest_stage_rank` then `-added`** (`(tier, furthest_stage, 0, 0, -added)`) —
how far she got before leaving, newest exit breaking ties. A 🔄 reassigned girl
is NOT a bottom tier: she shows STAGED under her NEW `assigned_to`. Ranks by
furthest stage even when closed (reuses the fold; rows inside a girl stay
chronological). NO per-manager summary line and NO 🛠 broken-data tier (owner:
not needed). 💤 idle is a flag prepended to the name by `detailed_rows.py`,
suppressed for exited girls.

`compact_data` folds each girl to `now=end` and emits `{name, stage, status,
program, notes(≤3)}` per manager — small JSON.

## Language — bilingual per requester

The report renders in the requesting manager's language. Every label goes through
`_t(ru=…, uz=…)` (reads `_lang_var`); the note text picks `full_uz`/`full_ru`
(and `donor_full_*`). The language is set by `LangMiddleware` on the inbound
update and **propagates into `asyncio.to_thread`** (contextvars are copied into
the worker thread), so the threaded build renders Uzbek for an Uzbek manager and
Russian for a Russian one — filename stem, sheet titles, column headers, summary
tables and the inside text all match. Uzbek for medical/action terms is sourced
VERBATIM from the card/list `_t` pairs (Hayz, Koklar, Tahlillar, 1-shifokor,
Davolash, 2-shifokor, DIF, Parvoz, Boshqa, Donor, Mos emas, Davolanmadi …).

## Report shape — column → event source

The detailed table is one structured row per action. Per-column source:
`Action` = `ActionIcon` + bilingual word; `Created` = the scheduling event's
`created_at`; `Start`/`Day` = the folded `CokeState` (`coke_start`,
`coke_day`/total = `21×(1+ext)`); `Due` = the per-stage target via the FIX #2
date-key scan (`start_date · appointment_date · scheduled_date · expected_date ·
end_date · donor_expected_at · period_date · skip_date · not_flown_date ·
new_*_date · verdict_date · rejection_date · joined_date · result_date · date ·
submitted_at · cancel_date · stop_date · completion_date`, first present wins,
missing → `—` never `?`); `Moved` = the reschedule/extension count; `Closed` +
`Status` from the close event's reason (success reasons → 🟢, negatives → ❌,
doctor reject → 🔴; `stopped_coke` with `auto_trigger` → 🟢 progress, not a
stumble); `Full text` = `full_*` (donor reject `donor_full_*`). The full per-event
payload-key catalog lives in `docs/potential/system/events-catalog.md`.

The 💤 idle row, the furthest-stage girl sort (see «Girl order»), and the summary
state-at-window-end counts (🆕/🔖) all come from the folded `CandidateRow` — never
re-derived. Known MCP1 scope: a stage shows ONE block (current cycle); the live
status + close sit on the block's LAST row, earlier reschedule rows keep their
date with `Status = —`; per-reschedule intermediate dates are summarized via the
`Moved` count rather than separate dated rows.

**Read resilience:** `candidate_events_repo.py::_normalize_payload` coerces every
event payload to a dict at the single read boundary — six legacy
`contact_reassigned` rows hold a double-encoded JSON *string* (asyncpg decodes it
to `str`), which is recovered via `json.loads` so one bad row never crashes the
whole report. `ReportContactRow.program_type` is typed `ProgramType | None` (the
DB CHECK constraint guarantees the value, so Pydantic coercion is safe).

## The report-shape fixes

FIX #1 pure 🥚 Donor program; FIX #2 full date-key scan by priority (no `?`);
FIX #3 🛫 counts `flown` OR `contact_joined_program`; FIX #4 archive
`negative_event` exit row; FIX #5 exited-in-window predicate; FIX #6 donor reject
text `donor_full_*` on 🥼🥼 (not a global stop); FIX #7 COC `/42` only +
auto-criteria ≥ 2 cesareans. Plus the Source→conversion + Programs tables, the
per-manager summary line, the funnel/failure column reorder with flight LAST, and
the dropped "no-activity" token.

## QA surface (`qa/`)

- `report_view.py` — `ReportOpenCb` (prefix `repopen`) + `build_home_keyboard()`
  (one blue `📊` button below the Home text). `QATabService.enter` returns a
  `QaSurface(text, keyboard)` (libs/models) so the tab coordinator renders the
  Home with the report button.
- `handlers/report_handler.py` — `create_report_router()`:
  `ReportOpenCb` → edit working message to the picker; `ReportPeriodCb(back)` →
  edit back to Home; `ReportPeriodCb(window)` → edit to «⏳ Собираю отчёт…»,
  `report_window(kind)`, `build_file`. `None` → empty text + back to Home; else
  `send_document` (separate message) + back to Home. Wrapped in
  `try/except (ReportBuildError, asyncpg.PostgresError, asyncpg.InterfaceError,
  OSError)` → bilingual fallback + `logger.exception` (`report_failed`, no silent
  failure). Instant ACK via `CallbackAnswerMiddleware(pre=True)`.
- `handlers/handler.py::on_question` builds a `ToolContext(telegram_id, role,
  bot, container)` (role from `data["trainee"]`, container from
  `dishka_container`) and forwards it through `run_once` → the free-text path
  exposes `report_potential` to Claude. `qa/__init__.py` `allowed_roles` gains
  OWNER + MANAGER.
- Logs: `report_requested` (start), `report_built` / `report_empty` /
  `report_failed` (terminal). `qa_answer_sent` already covers the free-text path.

## Owner surface (`call_bot/`)

- `start.py::handle_cmd_start` branches on `role`: a `role='owner'` row installs
  ONLY the qa Home (via `QATabHandler.enter`) as the main message — NO anchor tab
  row, NO obzvon/potential install — sets `active_tab="qa"`, logs `owner_started`.
- `tab_switch_callback.py` rejects `obzvon`/`potential` for `role='owner'` with a
  bilingual toast (`owner_tab_switch_rejected`) — the defensive second lock.
- **Routing**: the feature routers are registered `ad → call → qa → potential`
  (main.py + the e2e harness). qa is BEFORE potential because the assistant is the
  UNIVERSAL surface (every role): the trainee-only potential router denies a
  non-trainee and SWALLOWS the update (its access middleware returns `None`,
  stopping propagation), so an owner's qa callbacks must reach qa first.

## Edge cases

Empty window → short text, no file. Unparseable free-text window → tool returns
`clarify:`. Budget exhausted → free-text shows the `credit_limit` banner; the
button path is token-free. Manual owner-role granting (SQL, no in-bot UI).
Grouping by assigned manager incl. deactivated (LEFT JOIN, no label). Double-tap
covered by ThrottleMiddleware. Mid-picker `◀ Back` / tab switch just returns Home
(no DB writes until a period is chosen). Report is READ-ONLY (writes no events).

## Tests

`tests/libs/mcp/` (registry, server, boundary drift-lock), `tests/libs/excel/`,
`tests/libs/common/test_report_window.py`, `tests/libs/templates/test_report_picker.py`,
`tests/potential/repositories/test_report_repo.py`,
`tests/potential/services/report/` + `test_pipeline_report_service.py` +
`test_report_logging.py`, `tests/potential/test_report_tool_registration.py`,
`tests/qa/features/qa_assistant/` (report_view, report_handler, templates,
tool-context), `tests/call_bot/features/trainee/` (owner_start, tab_switch_owner_guard),
`tests/mock_server/tests/test_send_document_feature.py`,
`tests/qa/scenarios/test_owner_report_e2e.py` (happy / empty / build-failure).
