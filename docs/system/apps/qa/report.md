# System — Потенциальные report + MCP foundation (MCP1)

The technical twin of `ai/surfaces/qa-assistant/qa/skills/qa-report/SKILL.md`. Covers the MCP tool foundation, the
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
  (telegram_id, role, bot, container, **`signals: ToolSignals | None`**) +
  `ToolSignals` (a NON-frozen, mutable side-channel: `delivered_message_id: int |
  None`) + a module-level registry (`register_tool` / `all_tools` /
  `clear_registry`). Imports ONLY aiogram, dishka, `libs.models.enums` — NEVER a
  feature project (drift-locked in `tests/libs/mcp/test_no_project_import.py`).
  `ToolSignals` is the §11.2 reply-suppression primitive: the in-process SDK MCP
  server runs a tool in the SAME event loop as the calling handler and passes it
  the SAME `ToolContext` object, so a tool that already delivered a user-visible
  message records its id on `ctx.signals` and the handler reads it back after
  `run_once` returns (frozen `ToolContext` forbids reassigning the field, not
  mutating the referenced `ToolSignals`).
- `libs/mcp/server.py::build_assistant_server(ctx) -> (McpSdkServerConfig | None,
  list[str])` — filters tools by `ctx.role`, wraps each visible tool with the SDK
  `tool(...)` decorator (whose handler re-checks the role at call time = the
  SECOND lock), and returns the server + the `mcp__assistant__<name>` allowed-tool
  names. `None` when no tool is visible (caller then passes no mcp_servers).
- **Role gate is double-locked**: a tool the role can't use is not added to the
  server (invisible to Claude) AND the wrapped handler re-checks the role.

## Wiring into Claude (`libs/llm/engine/`)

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
  required), `mode` (`file` | `data`, default `data`), `period_label` (optional —
  the period in the manager's language for the §11.2 caption), and the `mode=data`
  scope filters `manager` / `name` / `only_overdue` / `only_donors`. `register()`
  is idempotent (provider discovery may import it more than once). The handler
  validates the window (`libs.common.report_window.validate_window`), resolves
  `PipelineReportService` from `ctx.container`, and:
  - `mode=file` → `build_file(start, end, kind="custom")`; `None` → "no girls in
    window" (signal left unset → Claude narrates it); else
    `bot.send_document(BufferedInputFile(...), caption=ReportCaptionTemplates.
    report_ready_caption(period_phrase))` where `period_phrase = period_label or
    "DD.MM–DD.MM"`, then records `ctx.signals.delivered_message_id = sent.message_id`
    (§11.2 — the file+caption IS the complete answer). The `except (ReportBuildError,
    TelegramAPIError, OSError)` apology branch returns `is_error` and leaves the
    signal unset (no silent owner). Caption template:
    `potential/services/report/templates/caption.py` (lives in `potential/` — the
    tool's project — never `qa`; UZ wording owner-pending).
  - `mode=data` → `compact_data(start, end, manager=…, name=…, only_overdue=…,
    only_donors=…)` as JSON (the file's FULL per-manager dataset — see below — NOT
    raw events; the scope filters bound the Agent SDK pool draw).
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
   `report/detailed_rows.py` builds each girl's chain rows. **Strings/typing/DRY
   layout (report-polish):** every RU/UZ string lives in the `report/templates/`
   package (`headers.py` `HeaderTemplates`, `detail.py` `DetailTemplates` + `DASH`,
   `summary.py` `SummaryTemplates` + the enum→label maps, `caption.py`
   `ReportCaptionTemplates`) — frozen-dataclass `@staticmethod` template classes;
   `report/display_tokens.py` is now a logic-free back-compat shim that re-exports
   those under their historical names. The event/payload predicates
   (`has`/`in_window`/`scheduled`/`cancelled`/`disposition`/`resolve_date`/
   `parse_date`, with `_DATE_KEYS`) live ONCE in `report/event_query.py`
   (`scheduled`/`cancelled` take `Literal` kinds/reasons); the summary counting is
   keyed by the report-LOCAL `report/enums.py` enums `FunnelColumn`/`FailureColumn`/
   `ExitColumn`/`ProgramColumn` (member order == column order; each enum's RU/UZ label
   has ONE source in `SummaryTemplates.funnel_label`/`failure_label`/`exit_label`/
   `program_label` — `left_col()` delegates to `exit_label(ExitColumn.LEFT)`;
   `_program_col` maps `ProgramType → ProgramColumn`). Per-row close glyphs are the
   `StatusGlyph` `StrEnum` (🟢 OK / ❌ FAIL / 🔴 REJECT / 🟡 DUE_OK / 🟠 OVERDUE) — a
   `StrEnum` so each cell value is still the exact string (byte-identical, golden-
   locked). These enum cleanups (report-fixes B3) changed ZERO output. `libs/excel/` renders the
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
5. Reuse, never re-derive: `track_state/fold.py::build_candidate_row` (via the
   single report entry `report/contact_fold.py::fold_report_contact`) +
   `ActionIcon` / `status_circle` / program labels — the 1:1 screen source.
   **Fold-once (report-polish):** `_render_workbook` folds each girl ONCE into a
   `folded_by_id` map and threads it through `sort_report_items` /
   `build_detail_rows` / `build_summary_tables` (each builder takes an OPTIONAL
   `folded` kwarg; reuses it when given, folds itself when not — so their direct
   unit tests stay green). The fold is deterministic and `CandidateRow` is a frozen
   read model → byte-identical output (locked by the per-language golden snapshot
   `tests/potential/services/report/test_report_golden.py`, captured pre-refactor).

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

`compact_data(start, end, *, manager=None, name=None, only_overdue=False,
only_donors=False)` (§11.3) returns the SAME content the .xlsx is built from, per
manager: `{manager: {"girls": [{name, source, entered, program, chain}], "summary":
{funnel, failures, exits, programs}}}`. The `chain` is `[dataclasses.asdict(r) for
r in build_detail_rows(...)]` (the detailed rows — REUSE, not a parallel extractor);
the `summary` is each table's row for that manager flattened to `{header: value}`
(`_summary_for_manager` / `_row_for` over `build_summary_tables`). Filters apply on
the grouped set (`_apply_scope`): `manager` keeps that key, `name` keeps girls whose
name contains it (casefold), `only_overdue` keeps `girl_sort.is_overdue(folded, end)`,
`only_donors` keeps DONOR / SURROGATE_DONOR. Fold-once is reused. Logs
`report_data_pulled` with the scope + manager/girl counts.

## The counts tool (`potential_counts`, report-fixes Part A)

A SECOND MCP tool registered alongside `report_potential` in `potential/mcp_tools.py`
(`register()` guards EACH tool with its own idempotent `if not any(...)` — the old
single early-return is removed so a re-import never skips one). Name + first word of
the description are domain-scoped to **Потенциальные** (MCP2 adds `obzvon_counts`);
`roles = frozenset(ManagerRole)`. Input schema: `start` / `end` ISO dates only — NO
scope filters (counts are always all-managers; the roster IS the point). Why a
separate tool, not a 3rd `mode`: an aggregate question makes `mode=data` return every
girl's full chain (~15 000 tokens / ~85 girls) and the model drowns + punts to the
file; `potential_counts` returns ready numbers (~300 tokens) so the model READS, never
recounts. `_run_counts` mirrors `_run`: validate window → resolve
`PipelineReportService` → `compact_counts(start, end)`; `except (ReportBuildError,
OSError)` logs `counts_tool_failed` + returns `is_error` (no silent failure, no
hallucinated number); success serialises `{name: dataclasses.asdict(ManagerCounts)}`
as JSON and logs `counts_tool_pulled`.

`PipelineReportService.compact_counts(start, end) -> dict[str, ManagerCounts]`
(`ManagerCounts` = frozen+slots+kw_only dataclass `now: dict[str, int]`,
`period: dict[str, object]` — TYPED, not `dict[str, Any]`). ONE `_pull` +
`get_active_manager_names()` (wrapped in `_BUILD_ERRORS → ReportBuildError`), then the
CPU work in `asyncio.to_thread(self._compute_counts, …)`; logs `report_counts_pulled`.
`_compute_counts` reuses `_group` + fold-once + `build_summary_tables`:
- **`now`** — each active girl in EXACTLY ONE current bucket via
  `report/girl_sort.py::now_bucket((contact, events), folded)`: reuses `_tier`
  (exited → `None`, excluded), `_FRESH` → `FunnelColumn.NEW`,
  `priority_group == IDLE` → `NowBucket.IDLE`, else
  `_RANK_TO_FUNNEL[_furthest_stage_rank(folded)]` (the explicit rank→column map
  co-located with `_furthest_stage_rank`; drift-locked to cover ranks 0–8 in
  `test_girl_sort.py`). Labels via `SummaryTemplates.funnel_label` (+ the standalone
  `idle_label()` for 💤). ⚠️ **`NowBucket.IDLE` is a SEPARATE `Enum`, NOT a
  `FunnelColumn` member** — a member would inject a 💤 column into the Excel funnel
  sheet (regression). `idle_label()` is emoji-only (RU == UZ == 💤).
- **`period`** — the manager's funnel row from `build_summary_tables`
  (`_funnel_row_for` → `_row_for`, with the «Менеджер» key popped).
- **Roster union + zero-fill** — `get_active_manager_names()`
  (`ReportContactsRepository`, `protocols.ReportContactsReader`) returns every active
  pipeline operator's pseudonym (`is_active AND role IN ('manager','trainee')`, owner/
  accountant excluded) via SQL on the shared `call_bot.managers` schema (NO call_bot
  import — monorepo boundary). `_compute_counts` iterates `sorted(set(roster) |
  set(grouped))` so a 0-girl manager appears zero-filled (`now = {}`, `period =
  zero_funnel` with Конв. = «—») → name-resolution never falsely fails; "0" is
  answerable. NO grand-total row — the model sums per-manager numbers itself.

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
payload-key catalog lives in `docs/system/apps/potential/events-catalog.md`.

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

**🔖 «tofu» (report-fixes B1) — NOT changed.** The 🔖 squares the owner saw on first
opening the .xlsx were a TRANSIENT Excel first-open font-load glitch (re-opening the
same file showed them correctly; the bytes — U+1F516 — were always right). There is no
code fix for a client render-cache glitch, so `summary.py` labels, the golden
snapshot, and the manager-spec "All strings" 🔖 entries are UNCHANGED — the golden
stays fully green, proving the file output did not move.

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
  bot, container, signals=ToolSignals())` (role from `data["trainee"]`, container
  = the APP/parent container, not the per-update REQUEST sub-container) and
  forwards it through `run_once` → the free-text path exposes BOTH `report_potential`
  and `potential_counts` to Claude. `qa/__init__.py` `allowed_roles` gains OWNER +
  MANAGER.
- **Model = the `opus` CLI alias** (report-fixes Part A, owner decision):
  `qa/providers/qa_provider.py` constructs `ClaudeProcessManager(..., model=MODEL_OPUS)`.
  The alias floats with CLI releases — Opus 4.8 at decision time, **Opus 5 since the
  2026-07-25 CLI update (owner accepted the float; same price, longer default answers)**;
  prod switches when its CLI updates. Budget: draws the shared Max 20x rate limit —
  see `.claude/rules/claude-budget.md` (the old "$200/mo Agent-SDK pool" story is
  obsolete, corrected 2026-07-22). The metrics tool (`potential_counts`, ~300 tokens)
  offsets part of the cost vs. dumping the full `mode=data` dataset.
- **Brain routing + manager resolution** (`ai/surfaces/qa-assistant/CLAUDE.md`, thin):
  an aggregate / "how many at stage X" / "compare" / "across how many managers"
  question routes to `potential_counts` (read the numbers, never recount chains,
  narrowest window; "now" → `now`, a past period → `period`; sum per-manager numbers
  for a cross-manager total). One girl / "why" → `report_potential mode=data` scoped;
  the file → `mode=file`. Manager resolution is BRAIN-ONLY (no code change to
  `_apply_scope`): `potential_counts` lists every active manager, so the model matches
  a typed name (even a different alphabet) to the closest pseudonym FIRST and never
  says "not found" without checking the roster; a 0-girl manager is a valid "0". The
  brain stays English/Cyrillic-free (drift-locked) — detailed per-tool guidance lives
  in each tool's `description`.
- `on_question_logic` §11.2 suppression: AFTER the `error_text` / empty-`final_text`
  guards (a real Claude error still surfaces) and BEFORE `send_llm_text(final_text)`,
  it reads `tool_context.signals.delivered_message_id`; if set, the tool already
  delivered the file+caption — track that id via `qa_session.add_msg_id` (for the
  §11.5 sweep), set `reply_sent`, log `qa_report_file_is_answer`, and RETURN without
  a second bubble. Unset → reply as usual (apology/empty still reach the owner).
- Logs: `report_requested` (start), `report_built` / `report_empty` /
  `report_failed` (terminal), `report_tool_file_sent` (msg_id), `report_data_pulled`
  (scope), `qa_report_file_is_answer`. `qa_answer_sent` covers the text path. The
  counts tool logs `report_counts_pulled` (service) + `counts_tool_pulled` /
  `counts_tool_failed` / `counts_tool_clarify` (tool).

## Owner surface (`call_bot/`)

- `start.py::handle_cmd_start` branches on `role`: a `role='owner'` row installs
  ONLY the qa Home (via `QATabHandler.enter`) as the main message — NO anchor tab
  row, NO obzvon/potential install — sets `active_tab="qa"`, logs `owner_started`.
  **§11.4:** after saving the Home id it `bot.pin_chat_message(chat_id, message_id,
  disable_notification=True)` (logs `owner_home_pinned`); a pin failure
  (`TelegramBadRequest` / `TelegramNotFound`, e.g. not enough rights / already
  pinned) is suppressed to a `owner_home_pin_failed` debug — never blanks the
  surface. The next /start deletes the old Home (clearing its pin) then pins the
  fresh one.
- **§11.5 idle owner-chat sweep** (`scheduled_jobs.py::_run_owner_chat_sweep_once`,
  registered as `owner-chat-sweep`, `CronTrigger(minute="*/15", TASHKENT)`): for
  every active OWNER whose qa chat has been idle ≥ 60 min (`_OWNER_IDLE`), delete
  every tracked qa message id EXCEPT the pinned Home (`trainee_session.
  get_main_msg_id`) via `delete_messages_chunked`, then `qa_session.clear` +
  `clear_activity`. Idle is measured from `RedisQASession`'s `last_activity` stamp
  (key `qa:<tid>:last_activity`, ISO, set in `add_msg_id` alongside the msg-id
  list; getter `get_last_activity`, clearer `clear_activity`). An active (<60 min)
  or empty chat is skipped; each owner is wrapped in try/except so one failure
  never aborts the batch. Emits `owner_chat_sweep_started` / `owner_chat_swept` /
  `owner_chat_sweep_completed` (+ `owner_chat_sweep_owner_failed` on a per-owner
  error).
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

## Cross-cutting infra (report-polish §11.7 / §11.8)

These two fixes live OUTSIDE the report/QA surfaces but were shipped in this phase:

- **§11.7 card-render retry** (`call_bot/features/trainee/render_card.py::render_card`):
  the `_edit_message` call is wrapped in `stamina.retry_context(on=
  TelegramNetworkError, attempts=3, wait_initial=0.5, wait_max=1.0)` — a transient
  Telegram network blip is retried (logs `background_render_retry` on attempt > 1)
  so the card self-heals; a non-network error is not in `on=` (propagates as
  before); a persistent network failure propagates after the retries to the
  fire-and-forget done-callback `_on_render_done` → `background_render_failed`
  ERROR (logged once).
- **§11.8 bot session timeout** (`libs/providers/infra.py::InfraProvider.bot`): the
  `Bot` is built with `AiohttpSession(timeout=28)` — a global Telegram request
  timeout strictly < the 60 s FSM `events_isolation` lock TTL, so any hung call
  (send/edit/delete, incl. the xlsx `send_document`) fails at ~28 s and the handler
  releases the lock while still owned → no `LockNotOwnedError`. Logs
  `bot_session_timeout_set`. Supersedes a per-call timeout (covers the card edit too).

## Tests

`tests/libs/mcp/` (registry, server, boundary drift-lock), `tests/libs/excel/`,
`tests/libs/common/test_report_window.py`, `tests/libs/templates/test_report_picker.py`,
`tests/potential/repositories/test_report_repo.py`,
`tests/potential/services/report/` (incl. `test_report_golden.py` snapshot,
`test_event_query.py`, `test_report_templates.py`, `test_fold_once.py`) +
`test_pipeline_report_service.py` (incl. `compact_data` shape + scope filters) +
`test_report_logging.py`, `tests/potential/test_report_tool_registration.py` +
`test_report_tool_caption.py`, `tests/qa/features/qa_assistant/` (report_view,
report_handler, templates, tool-context, `test_question_suppress.py`),
`tests/call_bot/features/trainee/` (owner_start incl. pin, tab_switch_owner_guard,
`test_render_card_retry.py`), `tests/qa/repositories/test_redis_qa_session_activity.py`,
`tests/test_owner_chat_sweep.py`, `tests/test_scheduled_jobs.py` (owner-chat-sweep),
`tests/libs/providers/test_bot_session_timeout.py`, `tests/libs/docs/`
(no-trainee + .dockerignore↔SKILL_PROJECTS drift-locks),
`tests/mock_server/tests/test_send_document_feature.py`,
`tests/qa/scenarios/test_owner_report_e2e.py` (happy / empty / build-failure).
