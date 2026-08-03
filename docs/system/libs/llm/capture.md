# System — brain-dialog capture (conveyor-2 ф2)

Technical twin of the append-only store that records every brain conversation of every
surface. There is NO paired manager skill and NO AI brain: capture is invisible to both the
manager (no screen, no button) and the model (no tool, no prompt). Source of truth:
`libs/llm/capture/` code + `db/migrations/conduit/006_brain_dialogs.sql`.
Cross-links: `system/libs/llm/engine/surfaces.md`, `system/libs/llm/mcp/surface-gate.md`.

## What it is
One writer (`DialogRecorder`) records two append-only tables — `call_bot.brain_dialogs`
(one row per conversation) and `call_bot.brain_dialog_turns` (one row per turn). Its callers
are the three SHARED seams — the engine `ClaudeProcessManager.send`, the MCP
`server._handler`, and the `libs/flows/brain_dialog` frame — plus an AUTOMINT floor in the
engine, so a future surface is captured with zero per-flow work. Capture NEVER blocks or
breaks the answer path: the only awaited DB work is `open()` (one INSERT + one SELECT); every
other write is enqueued fire-and-forget and DROPPED on failure.

## Schema (migration `conduit/006_brain_dialogs.sql`)
`brain_dialogs`: `id`, `surface`, `party`, `contact_id` (NO FK — the archive outlives the
contact/trash), `initiator_id` (telegram id; 0 = code/conveyor), `flow_run_id`,
`conversation_id` (NULL until ф4+), `started_at`, `ended_at`, `outcome`, `context` jsonb.
- `UNIQUE (flow_run_id)` — `uq_brain_dialogs_flow_run` (O3 deviation from §4.20's plain index):
  the find-or-create anchor, so a restarted bot re-attaches instead of duplicating.
- Indexes: `(contact_id, started_at DESC) WHERE contact_id IS NOT NULL`,
  `(surface, started_at DESC)`, `(outcome)`.

`brain_dialog_turns`: `id`, `dialog_id` (FK → brain_dialogs ON DELETE CASCADE), `seq`, `at`,
`actor`, `actor_id`, `kind`, `payload` jsonb, `UNIQUE (dialog_id, seq)`.

No db enums (new surface/party/outcome/kind = new text); append-only; retention forever.

## Vocabularies (`libs/llm/capture/model.py`)
Stored as plain text; in code they are `StrEnum`s so a typo is a type error.
- `TurnKind`: `message`, `brain_reply`, `tool_call`, `tool_result`, `error`. RESERVED §4.20
  kinds NOT emitted in v1 (additive later): `button_tap`, `confirm_screen`, `edit`,
  `silent_pass`.
- `DialogOutcome`: `confirmed`, `cancelled`, `error`, `answered` (automint one-shots).
  `abandoned` is DERIVED (`outcome IS NULL AND ended_at IS NULL`) — never written, no sweep.
- `TurnActor`: `manager`, `lab`, `doctor`, `brain`, `code`.
- `party_for_surface(surface)` — the default party for an autominted dialog:
  manager_analyses/treatment/qa → `manager`, lab_operator → `lab`, doctor_operator →
  `doctor`, document_reader → `code`. A frame passes an explicit party instead (lab_1/lab_2
  arrive that way later).
- `DialogMeta` (frozen slots): `surface`, `party`, `flow_run_id`, `initiator_id`,
  `dialog_key`, `contact_id`, `context`. `registry_key` = `(surface.value, dialog_key if
  dialog_key is not None else initiator_id)` — `is not None`, so a valid falsy key (a
  negative `-lab_id`, or 0) never falls back to `initiator_id`.
- `TurnRow` (NamedTuple): the insert arg-bundle for `BrainDialogsRepo.insert_turn`.

## Components ↔ files
| Component | File · symbol |
|---|---|
| Vocabularies + `DialogMeta` + `TurnRow` | `libs/llm/capture/model.py` |
| SQL writes (find-or-create, insert, merge, close, amend) | `libs/llm/capture/repo.py::BrainDialogsRepo` |
| Handle (sync seq + enqueue) | `libs/llm/capture/recorder.py::DialogHandle` |
| The ONE writer (open / close_for / drain) | `libs/llm/capture/recorder.py::DialogRecorder` |
| APP-scope DI provider (manual, DI §6) | `libs/providers/dialog_capture.py::DialogCaptureProvider` |
| Engine seam + automint floor | `libs/llm/engine/claude_process_manager.py::ClaudeProcessManager.send` |
| MCP tool seam | `libs/llm/mcp/server.py::_handler` (+ `_result_payload`) |
| Frame seam | `libs/flows/brain_dialog.py` (`_open_capture` / `_close_capture` / `feed_input` / `_turn_task_body` / `_confirm_turn_body`) + `libs/llm/engine/claude_runner.py::run_once` / `leave_claude_surface` |
| Two-way link (event writers) | `apps/potential/mcp_producer_tools.py` (9 payload sites). The lab arm is GONE since lab-one §4.13 — `apps/lab/mcp_tools.py` is deleted, so nothing passes `dialog_id` into `lab_intake_service.py::record`/`mark_collected` even though both still accept it |

## Write path (D2 — no reply-path latency)
`record_turn` assigns `seq` SYNCHRONOUSLY (in-memory counter) and enqueues onto the handle's
FIFO `asyncio.Queue`; one consumer task per handle serializes insert → amend → merge → close
and drains it. Every repo call is wrapped narrow (`asyncpg.PostgresError`,
`asyncpg.InterfaceError`, `OSError`) → `logger.exception("dialog_capture_write_failed")` →
DROP (no retry — the `LlmUsageRecorder` contract). `open()` is the only awaited DB call on the
reply path (one INSERT + one SELECT `max(seq)`, ~1 ms local PG). Enqueue is `put_nowait` on an
unbounded queue — it never blocks.

## Seams
- **Engine** (`send`): a framed caller passes its `capture` handle; a caller without a frame
  AUTOMINTS a one-shot dialog (`open(register=False)` — engine-owned, so a nested `read_file`
  send never reuses it). The engine records the `message` turn ONCE before the resume-retry
  loop (a silent fresh retry must not duplicate it; a resumed-attempt failure records
  NOTHING). Terminal turns (enqueue-only, before each yield): `error` (actor code) on
  timeout / fresh ResultMessage error / fresh `ClaudeSDKError`; `brain_reply` (actor brain) on
  success / stdout-closed. It closes ONLY autominted dialogs — `answered` on success, `error`
  on error, `cancelled` in the `finally` on any early exit (GeneratorExit / cancel). Framed
  handles are NEVER closed by the engine. `merge_context_once` writes `{model, brain_version}`
  (`brain_version` = `sha256(system_prompt)[:12]` when a brain dir is set). Signals: when a
  handle is live it sets `tool_context.signals.dialog_id` + `.capture`.
- **MCP** (`_handler`): when `signals.capture` is set, records `tool_call` (actor brain,
  `{tool, args}`) before `_at.run` and `tool_result` (actor code) after — for BOTH the success
  return AND the crash-except return. A denied tool records nothing (it never ran). Result
  payload: `{tool, is_error, size}` + inline `text` when ≤ 8 000 chars, else `text_head`
  (500 chars) + `by_reference=True` (re-derivable by re-running the read — TOAST discipline).
- **Frame** (`brain_dialog`): `feed_input` opens (find-or-create) the handle via
  `deps.manager.recorder` + `deps.capture_meta` — a same-flow re-open returns the EXISTING
  handle (per-turn; a DB re-read of `max(seq)` would race the enqueued previous turn).
  `confirm_turn` reuses that handle and closes `confirmed` on `outcome_ok()`. A FATAL error
  (credit_limit / auth) closes `error`; a transient error leaves the dialog OPEN.
  `leave_claude_surface(capture_outcome="cancelled")` closes `(surface, tid)` per manager with
  a recorder (the lab confirm passes `"confirmed"`). Both capture paths double-guard on
  `recorder is not None` AND `capture_meta is not None`.

## O1 `shown` amend
The turn payload stores the RAW model output always. After `_guard_uz_output` (the Uzbek-Latin
guard) in `_turn_task_body`, if the human-visible body/toast differ from the RAW (post-marker-
strip) values, `capture.amend_last(BRAIN_REPLY, {shown, shown_toast})` merges the latinized
version into the SAME turn. Marker stripping alone never triggers `shown` (raw values are
captured post-strip). This is the ONE write-once payload amend (a small human-text row —
never a per-turn context UPDATE, TOAST cliff).

## Ownership + lifecycle invariants
- The engine closes ONLY autominted (engine-created, `register=False`) dialogs; the
  frame/adapters close framed ones.
- `close` is outcome-idempotent per handle (first terminal verdict wins; the repo's
  `outcome IS NULL` guard makes it first-wins in the DB too).
- `close_for` is a no-op for an absent key (over-callable, mirrors `leave_claude_surface`).
- Registry key is `(surface.value, dialog_key)` — the lab dialog is topic-keyed (send_id /
  -lab_id), NOT the operator tid, so lab dialogs stay closable. A same-key different-flow open
  displaces the stale handle (`dialog_capture_handle_overwritten`, closed `cancelled`).
- Restart (D7): the handle is memory-only; the next `open()` re-attaches by `flow_run_id`
  (UNIQUE) and continues from `max(seq)`.
- `recorder=None` on any manager/service is a clean no-op (bare test managers stay green).

## Two-way link (D6)
An event written by a tool DURING a captured dialog carries `payload.dialog_id`
(`ctx.signals.dialog_id`, injected by the engine). Producer write tools stamp it into 9
payload dicts. `LabIntakeService.record` / `.mark_collected` still take `dialog_id` and stamp
it into the ANALYSIS_SLOTTED / ANALYSIS_REJECTED / COLLECTED payloads, but since lab-one §4.13
NO lab tool passes it: `apps/lab/mcp_tools.py` is retired and code calls those write paths
in-process, so the lab's events carry `dialog_id=None` unless a future in-dialog caller supplies
one. Drift-lock: `tests/libs/llm/capture/test_dialog_id_drift.py` source-greps the REMAINING
write-tool modules (the producer's) for `signals.dialog_id`.

## Log events (this doc IS their registry — logging.md §8)
`dialog_capture_opened` (INFO: dialog_id, surface, flow_run_id, automint, registered),
`dialog_capture_closed` (INFO: dialog_id, outcome, turns),
`dialog_capture_write_failed` (ERROR → error topic; `TelegramErrorHandler` dedup absorbs a
DB-down storm), `dialog_capture_handle_overwritten` (WARNING),
`dialog_capture_amend_miss` (WARNING: amend_last found no turn of `kind`),
`dialog_capture_consumer_crashed` (ERROR: a consumer task died non-cancelled).
Existing contextvars add `manager_id`/`contact_id`/`flow_run_id` to each. Capture emits NO
`*_started`/`*_completed` pair — it is not a flow; the per-feature flow drift-locks do not
enumerate it.

## Failure policy
Capture cannot break the answer path. The one awaited call, `open()`, is reached on the reply
path only via `DialogRecorder.try_open()`, which DEGRADES to None on a DB failure
(`dialog_capture_open_failed` at ERROR) so the manager's reply still lands — a raised `open()`
would crash it. Enqueued writes drop-on-failure (narrow catch → `dialog_capture_write_failed` →
error topic); the repo raises, the consumer swallows. A seq collision after a crash-race fails
loud into `dialog_capture_write_failed` via `UniqueViolationError`. No user is ever waiting on
capture, so no bilingual banner is owed.

## Files
- `libs/llm/capture/__init__.py`, `model.py`, `repo.py`, `recorder.py`
- `libs/providers/dialog_capture.py`
- `db/migrations/conduit/006_brain_dialogs.sql`
- Seams: `libs/llm/engine/claude_process_manager.py`, `libs/llm/mcp/server.py`,
  `libs/flows/brain_dialog.py`, `libs/llm/engine/claude_runner.py`
- Two-way link: `apps/potential/mcp_producer_tools.py`, `apps/lab/mcp_tools.py`,
  `apps/lab/services/lab_intake_service.py`
- Adapters: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py`,
  `apps/lab/features/dialog/handlers.py`
