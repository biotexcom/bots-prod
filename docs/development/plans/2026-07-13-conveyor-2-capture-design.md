# conveyor-2-capture (ф2) — design

> Phase spec of record: parent design `2026-07-09-conveyor-2-doctor-design.md` **§4.20**
> (schema + principles, owner-agreed 2026-07-11) + §4.23-A map row ф2 (budget ~7–9 tasks).
> This doc designs the SEAM: where capture happens, how metadata reaches it, who owns the
> dialog lifecycle. The two-table shape is LOCKED by §4.20 and is not re-litigated here.

## 1. Problem

**Context.** `candidate_events` keeps FACTS; nothing keeps HOW they were reached. Every brain
conversation of every surface (manager normalizer, lab operator, QA assistant, document reader,
future doctor) must be recorded from day one — the raw material for finding weak brain rules,
dropping never-edited confirmations, the «поручить всё мозгу» readiness evaluation, and
SELFOPT's nightly reading.

**Decision drivers (hard constraints):**
- D1 — ONE writer seam: the brain engine. A future surface is captured automatically; per-flow
  work is zero (LOCKED, hand-off).
- D2 — the write path must never block a trainee/manager reply (> 500 ms UI wait forbidden,
  CLAUDE.md); capture failure must never break the answer path.
- D3 — append-only, retention forever; turns written AS THEY HAPPEN (a dialog that dies mid-way
  keeps everything already said).
- D4 — a COLUMN only where SQL filters/joins; everything else JSONB additive keys; NO db enums;
  no FK on `contact_id` (LOCKED).
- D5 — big tool results by REFERENCE (file №, size), never by copy (§4.20).
- D6 — two-way link: every event a brain writes anywhere carries `dialog_id` as an additive
  JSONB key.
- D7 — a bot restart must not lose an in-progress dialog's capture (state rule, CLAUDE.md).

**Success criteria:**
- S1 — every `ClaudeProcessManager.send()` call in production leaves turns in
  `brain_dialog_turns`, with NO adapter code needed for QA and vision (the automint floor).
- S2 — E2E: one producer dialog (input → confirm → ✅) = ONE `brain_dialogs` row, ≥4 turns
  (message, brain_reply, message CONFIRMED, brain_reply), `outcome='confirmed'`, tool turns
  present when tools ran.
- S3 — an event written by a producer/lab tool during a captured dialog carries
  `payload.dialog_id`; the reverse hop (dialog → its turns → the event) works by id.
- S4 — a `uz` turn whose body the Latin guard rewrote stores BOTH: raw model text + `shown`.
- S5 — suite green; no measurable latency added to the reply path (enqueue is sync in-memory).

**Owner decisions locked in this design (chat, 2026-07-13):**
- O1 — turn payload stores the RAW model output always + a `shown` key ONLY when the
  human-visible version differs (Latin guard / marker stripping) — «вариант 2».
- O2 — QA assistant: one dialog = one question→answer pair; conversation continuity lives in
  `context` — «вариант 1».
- O3 — seam mechanics: DialogHandle + automint floor (option 1 below) + UNIQUE index on
  `flow_run_id` (deviation from §4.20's plain index — needed by find-or-create; owner delegated
  the pick, 2026-07-13).

**Out of scope:** see §7.

## 2. Decision

Three options were weighed for HOW dialog metadata reaches the engine and who owns the
`brain_dialogs` row lifecycle (no matrix — one dominant criterion pair: automatic floor +
correctness on nested sends):

1. **DialogRecorder + DialogHandle + automint floor — CHOSEN.** A shared APP-scope
   `DialogRecorder` opens a `DialogHandle` at the dialog frame; the handle rides into
   `send()` as an optional parameter; the engine records turns through it; the MCP `_handler`
   records tool turns; the frame closes the handle with the outcome. When `send()` runs with
   NO handle, the engine automints a self-contained one-shot dialog (it knows its `Surface`,
   the tid, and the stream outcome) and closes it itself. Explicit, testable, and no
   conversation is ever lost — even with zero work in a future surface.
2. **ContextVar propagation** — rejected: a nested `send()` (the `read_file` tool spawns the
   document reader INSIDE a lab turn) would inherit the outer dialog's context and record into
   the wrong dialog. Disqualifying.
3. **Extend `ToolContext` with capture fields** — rejected: vision/normalizer paths pass
   `tool_context=None`; `ToolContext` is the tool-gating abstraction, not the capture altitude;
   mixing responsibilities.

**Reuse verdict:** compose — extend the existing seams `libs.llm.engine.claude_process_manager`
(the one funnel all four surfaces share), `libs.llm.mcp` `server._handler` (the one choke point
above every tool) and `libs.flows.brain_dialog` (the one dialog frame both dialog consumers
share), plus build new `libs/llm/capture/` for the store itself — build new
(no catalog neighbour — the probe's nearest hits `libs.files.repo` and `libs.llm.usage` are
PRECEDENTS for the repo/never-break-the-hot-path patterns, not homes for conversation capture).
Package layout mirrors `libs/files/` (model + repo + service) exactly.

**External calibration (verified at source by the design author):**
- Postgres TOAST: values > ~2 KB trigger TOAST; UPDATEs of TOASTed values copy the WHOLE value
  (write amplification) — INSERTs are fine. Therefore: turns are write-once;
  `brain_dialogs.context` is written at open and updated at most twice (brain_version merge +
  close) — never mutated per turn. (pganalyze, "How Postgres stores large values: TOAST",
  https://pganalyze.com/blog/5mins-postgres-jsonb-toast — opened + confirmed 2026-07-13.)
- LangSmith run data format: `run_type` enum {llm, chain, tool, retriever, embedding, prompt,
  parser}; `status` {success, error, pending}; large payloads externalized
  (`inputs_s3_urls`/`outputs_s3_urls`, Attachments) — confirms our kind/outcome vocabulary and
  D5 by-reference rule. (https://docs.langchain.com/langsmith/run-data-format — opened +
  confirmed 2026-07-13.)
- Research agent (unverified-by-hand, directional only): raw model output vs post-processed
  output are modelled as SEPARATE records industry-wide; no vendor has a first-class
  `cancelled`/`abandoned` status — our O1 single-turn `shown` key and our richer outcome set
  are deliberate deviations, stated here, not backfilled from citations.

## New components/concepts

Probe run (`uv run python -m tooling.dry.probe.reuse_probe "brain dialog capture recorder,
dialog turns repository, append-only conversation store, capture context, dialog outcome
writer, record turn" --area libs`, 2026-07-13):

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==
  [symbols] `edit_message` — Edit an existing bot message. Log+return on recoverable errors. · libs/telegram/edit_message.py:24
  [symbols] `SaveContext` — Data passed to preconfirm SAVE handler (archive/return flows). · libs/flows/text_input_llm.py:60
  [symbols] `ContactByIdReader` — Dialog getters — fetch single contact by ID. · libs/repositories/protocols.py:50
  [symbols] `ContactReturnToQueueWriter` — ReturnToQueueService — reset contact ownership for callback flow. · libs/repositories/protocols.py:95
  [symbols] `ContactReturnToQueueWriter.return_to_queue_fields_on_conn` · libs/repositories/protocols.py:99
  [symbols] `FileCategory` — What a captured file IS. Stored as text in call_bot.files.category. · libs/models/enums.py:55
  [symbols] `Surface` — Which BRAIN is running. The MCP gate's second axis (design §5) · libs/models/enums.py:15
  showing 7 of 194 raw matches
== similar FEATURES ==
  [features] `terminal flows (archive, return-to-queue, flight finale)` · docs/system/apps/potential/terminal.md
  [features] `the buttonless brain-conducted 🧪 surface (1c)` · docs/system/apps/potential/producer-dialog.md
  [features] `vision + capture + storage (conduit-1a foundation)` · docs/system/libs/vision/vision-capture.md
== duplicate families in your area ==
families in your area: 0 (repo total: 34)
```

No existing component records conversations; nearest neighbours are pattern precedents only
(`libs.files.repo` asyncpg CRUD in libs; `libs.llm.usage` swallow-failure side writer;
`SurfaceConfig` registry). New public concepts introduced (named per the dry glossary —
record_* for the write verb): `DialogRecorder`, `DialogHandle`, `BrainDialogsRepo`,
`DialogMeta`, `record_turn`, `close_for`.

## 3. Changes — overview

| № | What changes | Files |
|---|---|---|
| 1 | Migration: `brain_dialogs` + `brain_dialog_turns` per §4.20, UNIQUE(`flow_run_id`), UNIQUE(`dialog_id`,`seq`), indexes | `db/migrations/conduit/006_brain_dialogs.sql` |
| 2 | New capture package: `DialogMeta` + vocabularies (`model.py`), `BrainDialogsRepo` (`repo.py`), `DialogRecorder`+`DialogHandle` (`recorder.py`) — find-or-create by `flow_run_id`, sync `seq`, serialized fire-and-forget writes, `close(outcome)`, `amend shown`, `drain()` | `libs/llm/capture/{__init__,model,repo,recorder}.py` |
| 3 | DI: APP-scope provider (`yield` recorder → `await drain()` on shutdown), MANUAL registration (DI rule 6) | `libs/providers/dialog_capture.py`, `libs/providers/__init__.py` |
| 4 | Engine seam: `ClaudeProcessManager` gains `recorder` + `surface` ctor kwargs (recorder without surface = ValueError); `send(capture=…)`; writes `message`/`brain_reply`/`error` turns; automint one-shot when no handle; injects `dialog_id` into `ToolContext.signals`; merges `brain_version` into context once | `libs/llm/engine/claude_process_manager.py`, `libs/llm/mcp/registry.py` (ToolSignals field) |
| 5 | MCP tool seam: `_handler` records `tool_call` + `tool_result` turns via `ctx.signals` (results by reference / size-capped) | `libs/llm/mcp/server.py` |
| 6 | Dialog frame: `brain_dialog` opens the handle in `feed_input` (via `BrainTurnDeps.recorder`), amends `shown` after the uz guard, closes `confirmed`; `leave_claude_surface` closes `cancelled` | `libs/flows/brain_dialog.py`, `libs/llm/engine/claude_runner.py` |
| 7 | Lab intake: a handle per file run (party + `send_id`/file № context) | `apps/lab/services/lab_intake_service.py` |
| 8 | Two-way link: write tools embed `signals.dialog_id` into event payloads | producer write tools (`apps/potential/**/mcp_producer_tools.py` family), lab record tools (`apps/lab/**`) — exact sites enumerated at Plan via grep |
| 9 | Provider wiring: pass `recorder` + `surface` to the four managers | `apps/potential/providers/normalizer.py`, `apps/lab/providers/*`, `apps/qa/providers/qa_provider.py`, `libs/providers/vision.py` |
| 10 | Tests: recorder/handle units · engine capture · E2E S2 · drift-locks (providers wire recorder; write tools reference `signals.dialog_id`) | `tests/libs/llm/capture/*`, `tests/libs/llm/engine/*`, `tests/mock_server/tests/*`, drift-lock files |
| 11 | Knowledge sync: system spec draft + dry card + logging events registry rows | `docs/system/libs/llm/capture.md` (new), `.claude/skills/dry/` card `libs.llm.capture` (Execute, same commit), `docs/potential/logging-events.md` n/a — events listed in the spec |

QA assistant and the vision document reader need ZERO adapter changes — the automint floor
covers them (O2: QA one dialog per question is exactly the automint shape).

## 4. Detail

### 4.1 Migration — `db/migrations/conduit/006_brain_dialogs.sql`

```sql
-- §4.20: every brain conversation, append-only, retention forever.
-- No FK on contact_id BY DESIGN: the archive outlives the contact (trash must
-- not touch history). No db enums: new surface/party/outcome/kind = new text.
CREATE TABLE IF NOT EXISTS call_bot.brain_dialogs (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  surface          text NOT NULL,
  party            text NOT NULL,
  contact_id       bigint,
  initiator_id     bigint NOT NULL,          -- telegram id; 0 = code/conveyor
  flow_run_id      text NOT NULL,
  conversation_id  bigint,                   -- §4.17 registry thread; NULL until ф4+
  started_at       timestamptz NOT NULL DEFAULT now(),
  ended_at         timestamptz,
  outcome          text,
  context          jsonb NOT NULL DEFAULT '{}'
);
-- UNIQUE (deviation from §4.20's plain index, O3): find-or-create anchor — a
-- restarted bot re-attaches to the same dialog instead of duplicating it.
CREATE UNIQUE INDEX IF NOT EXISTS uq_brain_dialogs_flow_run
  ON call_bot.brain_dialogs (flow_run_id);
CREATE INDEX IF NOT EXISTS idx_brain_dialogs_contact
  ON call_bot.brain_dialogs (contact_id, started_at DESC) WHERE contact_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_brain_dialogs_surface
  ON call_bot.brain_dialogs (surface, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_brain_dialogs_outcome ON call_bot.brain_dialogs (outcome);

CREATE TABLE IF NOT EXISTS call_bot.brain_dialog_turns (
  id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  dialog_id  bigint NOT NULL REFERENCES call_bot.brain_dialogs(id) ON DELETE CASCADE,
  seq        int NOT NULL,
  at         timestamptz NOT NULL DEFAULT now(),
  actor      text NOT NULL,
  actor_id   bigint,
  kind       text NOT NULL,
  payload    jsonb NOT NULL DEFAULT '{}',
  UNIQUE (dialog_id, seq)
);
```

`at`/`started_at` are DB-side `now()` = UTC `timestamptz` (timezone.md row "DB storage") —
no code clock involved; renders convert at display time (not in this phase).

### 4.2 `libs/llm/capture/model.py` — vocabularies + meta

All stored values are plain text in the DB (D4); in code they are `StrEnum`s so a typo is a
type error, extension = adding a member (mirrors `Surface`/`FileSource`):

- `TurnKind` v1 EMITTED: `message` (a prompt entering the model — human input or the synthetic
  `CONFIRMED`), `brain_reply`, `tool_call`, `tool_result`, `error`.
  The §4.20 catalogue values `button_tap` / `confirm_screen` / `edit` / `silent_pass` are
  RESERVED (documented in the spec), not emitted in v1: the ✅ press is visible as the
  `CONFIRMED` message turn + outcome; `BehaviourLogMiddleware` already raw-logs button taps.
  Adding them later is a new text value — zero migrations (D4).
- `DialogOutcome` v1: `confirmed`, `cancelled`, `error`, `answered` (automint one-shots).
  `abandoned` is DERIVED, not written: `outcome IS NULL AND ended_at IS NULL AND started_at`
  old — no sweep job (YAGNI; industry has no first-class abandoned either).
- `TurnActor`: `manager` | `lab` | `doctor` | `brain` | `code`.
- Party defaults per surface (used by automint; a frame passes an explicit party):
  `manager_analyses`/`treatment`/`qa` → `manager`; `lab_operator` → `lab`;
  `doctor_operator` → `doctor`; `document_reader` → `code`. §4.20's `lab_1`/`lab_2` split
  arrives when a frame passes it (context carries the send's lab today — additive).
- `DialogMeta` (frozen, slots): `surface: Surface`, `party: str`, `flow_run_id: str`,
  `initiator_id: int`, `dialog_key: int | None = None` (the frame's per-dialog process key —
  `None` → `initiator_id`; the lab dialog's key is its topic, not the operator tid, so the
  open-handle registry and `close_for` MUST key on it, not on the initiator),
  `contact_id: int | None = None`,
  `context: Mapping[str, Any] = {}` (case_id · send_id · вид действия · round_no · girl-less
  shelf … — additive keys; `expected` stays EMPTY until ф6).

### 4.3 `libs/llm/capture/repo.py` — `BrainDialogsRepo`

asyncpg, pool from DI, JSONB codec already registered (`libs/providers/infra.py`). Methods
(all narrow-catch-free — the RECORDER owns failure policy, repo raises):

- `find_or_create(meta) -> tuple[dialog_id, max_seq]`:
  `INSERT … ON CONFLICT (flow_run_id) DO UPDATE SET flow_run_id = EXCLUDED.flow_run_id
  RETURNING id` (the no-op update makes RETURNING work on conflict) + `SELECT max(seq)`.
  One round trip each; called once per dialog open (~1 ms local PG — inside the D2 budget;
  everything AFTER open is fire-and-forget).
- `insert_turn(dialog_id, seq, actor, actor_id, kind, payload)`.
- `merge_context(dialog_id, extra: dict)` — `context = context || $2::jsonb`; used at most
  once per dialog (brain_version) — TOAST-safe (§2 calibration).
- `close(dialog_id, outcome)` — `UPDATE … SET ended_at = now(), outcome = $2
  WHERE id = $1 AND outcome IS NULL` (idempotent: first terminal verdict wins — a cancel
  racing a confirm cannot overwrite it).
- `amend_turn_payload(dialog_id, seq, extra: dict)` — `payload = payload || $3::jsonb`;
  the ONE write-once exception (O1 `shown`), single small UPDATE, documented here and in
  the spec.

### 4.4 `libs/llm/capture/recorder.py` — `DialogRecorder` + `DialogHandle`

- `DialogRecorder(repo)` — APP scope. `open(meta) -> DialogHandle`: awaits
  `find_or_create`, builds the handle (seq counter = max_seq), registers it in
  `_open_by_key[meta.dialog_key or meta.initiator_id]` (one open framed dialog per dialog key —
  the busy-FSM invariant; on collision log `dialog_capture_handle_overwritten` warning, mirror
  of `claude_stream_overwritten`). `close_for(key, outcome)` — pops + closes, no-op when absent
  (safe to over-call, mirrors `leave_claude_surface` semantics). Automints are NOT registered
  (engine-owned, 4.5).
- `DialogHandle`: `record_turn(actor, kind, payload, *, actor_id=None) -> seq` — assigns
  `seq` SYNCHRONOUSLY (in-memory increment, so ordering can never race) and ENQUEUES the
  insert; `amend_last(kind, extra)` — enqueues an amend for the last recorded seq of `kind`;
  `close(outcome)` — enqueues the close; `dialog_id` property (int, ready after open).
- Write path (D2, error-handling.md §7): per-handle `asyncio.Queue` + one consumer task
  (strong ref on the recorder, done-callback logs). The consumer serializes writes in enqueue
  order (turn before amend before close — guaranteed). EVERY repo call is wrapped in
  `except (asyncpg.PostgresError, asyncpg.InterfaceError, OSError): logger.exception(
  "dialog_capture_write_failed", …)` and DROPPED — capture never retries and never breaks or
  delays the answer path (the `LlmUsageRecorder` contract). `TelegramErrorHandler`'s duplicate
  suppression absorbs a DB-down storm.
- `drain()` — awaits all queues empty + consumers idle; called by the provider's shutdown
  (`yield` teardown) so the last turns of an in-flight dialog land before the pool closes.
- Restart mid-dialog (D7): the handle is memory-only and dies with the process; the NEXT
  `feed_input` re-opens by `flow_run_id` → same row (UNIQUE), seq continues from `max(seq)`.
  Nothing is stored in Redis: the DB row itself is the durable state, keyed by the
  FSM-persisted `flow_run_id`.

### 4.5 Engine seam — `ClaudeProcessManager`

- Ctor: `recorder: DialogRecorder | None = None`, `surface: Surface | None = None`.
  Validation: `recorder is not None and surface is None` → `ValueError` at construction
  (fail loud at wiring time, not first send). `recorder=None` (tests/back-compat) = capture
  off; a one-line `logger.debug` at construction.
- `send(…, capture: DialogHandle | None = None)`:
  - resolve the handle: `capture` or — when recorder is wired — AUTOMINT:
    `recorder.open(DialogMeta(surface, party=default_party(surface), flow_run_id=uuid4(),
    initiator_id=telegram_id, context={"automint": True}))`. Autominted dialogs are
    self-owned: the engine closes them at stream end (`answered` on `end`, `error` on error);
    a framed handle is NEVER closed by the engine.
  - inject `handle.dialog_id` into `tool_context.signals.dialog_id` (new `ToolSignals` field,
    a PLAIN `int | None = None` — event writers need only the id) and the handle itself into
    `signals.capture` — before `query()`. Import-lock note: `registry.py` is drift-locked to
    import only aiogram/dishka/libs.models (`test_no_project_import.py`); the `capture` field
    is therefore typed under `TYPE_CHECKING` (string annotation, runtime default `None`) so no
    runtime `libs.llm.capture` import lands in the registry module — Plan verifies the lock's
    exact whitelist before choosing between that and an `Any`-typed field.
  - record turns: `message` (payload `{"prompt": full_prompt, "resumed": bool}`, actor =
    party's human actor, `actor_id=telegram_id`; actor `code`/`actor_id=None` when
    initiator is 0) at send start; `brain_reply` (payload `{"text": final}`, actor `brain`)
    on the `end` event; `error` (payload `{"error": text, "category_hint": …}`, actor `code`)
    on the `error` event. `retry`/`compacting` stream events are NOT turns (already logged).
  - once per dialog (first turn), enqueue `merge_context({"brain_version":
    sha256(system_prompt)[:12], "model": self._model})` — the §4.20 before/after-brain-edit
    comparison key, computed where the prompt lives.
- The `finally` block does NOT close framed dialogs — outcome is the frame's knowledge.

### 4.6 MCP tool seam — `server.py::_handler`

Around the existing `_at.run(args, _ctx)` call, when `_ctx.signals.capture` is present:
- `tool_call` turn: payload `{"tool": name, "args": args}` (args are small JSON by
  construction — tool schemas are scalar/id-bearing; the girl's data arrives by id, D5).
- `tool_result` turn: payload `{"tool": name, "is_error": bool, "size": len(text)}` +
  either `{"text": …}` when `len ≤ _RESULT_INLINE_CAP = 8_000` chars or
  `{"text_head": first 500, "by_reference": true}` — big results are re-derivable by
  re-running the read (§4.20 «восстановимы повторным чтением»); `read_file` results carry
  the file № in `args` already, which IS the reference.
- Recording failures cannot raise into the tool path (handle enqueue is sync + exception-free
  by construction; the queue consumer owns errors).

### 4.7 Dialog frame — `libs/flows/brain_dialog.py` + `claude_runner.py`

- `BrainTurnDeps` gains `recorder: DialogRecorder | None = None` and
  `capture_meta: DialogMeta | None = None` (adapter-built once per turn from what it already
  has: `log_extra`'s `flow_run_id`+`contact_id`, `dialog_key` as initiator, its party).
  Both dialog adapters (producer, lab dialog) add the two fields where they build deps —
  shared-frame work, not per-future-flow work.
- `feed_input`: when recorder+meta present → `handle = await recorder.open(meta)` (find-or-
  create; ~1 ms) BEFORE `fire_and_forget_stream`; the handle rides to `_turn_task` →
  `run_once(…, capture=handle)` → `send`.
- `run_once` gains a pass-through `capture: DialogHandle | None = None` parameter (QA calls it
  without one → automint floor).
- `_turn_task_body`: after `_guard_uz_output` — if the guarded body/toast differ from the raw
  split values → `handle.amend_last("brain_reply", {"shown": body, "shown_toast": toast})`
  (O1/S4). Marker stripping alone (confirm/toast/facts/photo lines) does NOT trigger `shown` —
  markers are structural, recoverable from the raw text; ONLY a guard rewrite does (the
  ≈1/3-of-uz-runs difference the hand-off names).
- `confirm_turn` success path (`outcome_ok()` true): `recorder.close_for(deps.dialog_key,
  "confirmed")` so the adapter needs nothing (the meta's `dialog_key` and `deps.dialog_key`
  are the same value by construction — the adapter builds both from one variable).
- `leave_claude_surface(tid, managers, *, recorder=None, dialog_key=None,
  outcome="cancelled")`: new optional params; when passed → `recorder.close_for(
  dialog_key or tid, outcome)`. The two dialog adapters pass the recorder at their
  cancel/leave call sites (enumerated at Plan). A dialog whose manager just walks away is
  never closed → derived `abandoned` (4.2).
- Terminal error inside the frame (banner path): `close_for(tid, "error")` only when the
  category is FATAL (`credit_limit`/`auth` — the Cancel-only banners); a retryable banner
  keeps the dialog open (the manager will retype).

### 4.8 Lab intake — `apps/lab/services/lab_intake_service.py`

`_run_operator` opens its own handle (`party="lab"`, `initiator_id=operator_id`,
`flow_run_id=uuid4()`, `context={"send_id": …, "file_kind": …, "file_id": …}`), passes it to
`self._operator.send(…, capture=handle)`, closes it after the loop (`answered` / `error` by
`error_text`). Richer than automint (send_id lands in context) at the cost of one seam touch.

### 4.9 Two-way link (D6/S3)

Write tools already receive `ToolContext`; they add `"dialog_id": ctx.signals.dialog_id` to
the event payloads they construct (additive JSONB key, database.md §20 — old readers ignore
it). Sites: the producer write tools (`mcp_producer_tools.py` family) + lab record tools —
the exact file:line list is a Plan task (grep `payload` construction under the tool modules).
Drift-lock: a source-grep test asserting every module registering a write tool references
`signals.dialog_id` (testing.md §27 style).

### 4.10 Provider wiring — change 9 + DI

- `libs/providers/dialog_capture.py`: `DialogCaptureProvider` — APP-scope
  `BrainDialogsRepo(pool)` + `DialogRecorder(repo)` via `yield recorder; await recorder.drain()`
  (DI rule 4). MANUALLY appended to `get_libs_providers()` (DI rule 6 — libs providers do NOT
  auto-register).
- The four surface providers resolve `DialogRecorder` and pass `recorder=` + `surface=` into
  their manager constructors. Drift-lock: a test resolving each prod manager from a container
  and asserting `_recorder is not None` (kills the "provider forgot the kwarg" silent hole).

### 4.11 Logging (logging.md)

New structlog events (INFO unless noted): `dialog_capture_opened` (dialog_id, surface,
flow_run_id, automint), `dialog_capture_closed` (dialog_id, outcome, turns),
`dialog_capture_write_failed` (ERROR — routes to the error topic, dedup-protected),
`dialog_capture_handle_overwritten` (WARNING). Existing `manager_id`/`contact_id` contextvars
attribute them automatically. The capture package emits no `*_started/*_completed` pair —
it is not a flow; the drift-lock's flow-module enumeration does not include it (verified at
Plan).

### 4.12 Tests (change 10)

- Unit `tests/libs/llm/capture/`: repo (real PG worker DB) — find-or-create idempotence,
  seq uniqueness, close idempotence (first outcome wins), merge/amend; recorder — sync seq
  under interleaved enqueues, drain, write-failure swallow (mock pool raising
  `asyncpg.PostgresError` → logged, no raise), handle re-attach continues seq.
- Engine: `send()` with a handle records message/brain_reply/error turns (mock SDK stream —
  existing engine-test harness); automint opens+closes; recorder-without-surface raises.
- MCP: `_handler` records tool_call/tool_result; cap/by-reference branch.
- E2E (mock_server): S2 scenario; QA question → automint dialog with outcome `answered`
  (S1, zero-adapter proof).
- Drift-locks: 4.9 + 4.10.

### 4.13 Knowledge sync (process gate)

- System spec DRAFT this phase: `docs/system/libs/llm/capture.md` — tables, vocabularies,
  seams, the `shown` rule, the automint floor, the reserved kinds, events. Finalized at
  Execute (dev-system-spec).
- dry card `libs.llm.capture` ships in the SAME Execute commit as the package (standing
  exception 3).
- Manager skill: none (nothing manager-facing). AI brain: none (no brain change — capture is
  invisible to the model; brains keep zero knowledge of it).

## 5. Grill results (pre-mortem, design-grill mode + red-team + inversion)

1. **«DB down killed the dialogs»** — capture writes stampede errors while Postgres restarts.
   Mitigated: narrow-catch + drop per write (never retry, never propagate), ERROR event is
   dedup-suppressed by `TelegramErrorHandler`; the answer path never awaits a capture write
   (D2). Accepted loss: turns during the outage are gone — an accounting log, not a ledger.
2. **«Bot restarted mid-dialog → duplicate dialog rows»** — mitigated by design: UNIQUE
   `flow_run_id` + `find_or_create` + seq re-read (O3). The FSM keeps `flow_run_id` in Redis
   (existing behaviour), so the re-opened frame finds the same row.
3. **«A new surface forgot the handle and nobody noticed»** — the automint floor captures
   every turn anyway, each as a one-shot dialog; `context.automint=true` makes the
   fragmentation VISIBLE (one SQL query finds autominted dialogs per surface). E2E S1 pins the
   intended automint users (QA, vision); a framed surface autominting shows up in that query.
4. **«Tool result blew up the row»** — a future tool returns a 500 KB text; TOASTed rows +
   the LangFuse 1 MB truncation incident class. Mitigated: `_RESULT_INLINE_CAP` (4.6),
   by-reference rule (D5), and turns are INSERT-only so the TOAST update cliff never applies;
   the one amend (shown) touches small human-text payloads.
5. **«Capture write ordering broke: close landed before the last turn»** — mitigated: one
   FIFO queue per handle; close enqueued last by the same code paths; consumer serializes.
6. **«seq collided after a crash»** — two handles for one flow_run_id (restart race): UNIQUE
   `(dialog_id, seq)` makes the second insert FAIL LOUD into `dialog_capture_write_failed`
   instead of silently reordering; the busy-FSM window makes concurrent same-dialog handles
   practically impossible.
7. **«The engine closed a framed dialog» / «the frame closed an automint»** — ownership rule
   (4.5): engine closes ONLY automints; `close_for` is a no-op for absent tids; `close` is
   outcome-idempotent (first wins, 4.3).
8. **Red-team — nested send:** the read_file-spawned document-reader send automints its OWN
   dialog; the parent dialog still holds the tool_call/tool_result pair. Accepted: no parent
   link in v1 (derivable via file № + time; additive `context.parent_dialog_id` later).
9. **Red-team — capture latency:** the only awaited DB work on the reply path is `open()`
   (one INSERT, local PG, ~1 ms, once per dialog + once per automint send). Within D2.
10. **Inversion check:** guaranteed-failure moves — synchronous per-turn writes (violates D2),
    per-flow capture calls (violates D1), db enums / FK on contact (violates D4/LOCKED),
    mutating context per turn (TOAST cliff) — the design does none of them.
11. **Prerequisite feasibility:** no external/owner-side setup — local Postgres, existing
    migration runner, existing DI. ✓

## 6. Self-review

Passed (2026-07-13, author, main context). TWO defects found and fixed inline: (1) the open-
handle registry was keyed by `initiator_id` while the frame closes by `dialog_key` — the lab
dialog (topic-keyed) would never close; fixed via `DialogMeta.dialog_key` (4.2/4.4/4.7).
(2) a typed `capture` field would violate `registry.py`'s import drift-lock; fixed via plain
`dialog_id: int` + TYPE_CHECKING-typed handle (4.5). Remaining checks: no duplication with
`llm_usage`/`files` (different
concerns, patterns reused deliberately); no section contradicts the LOCKED items (one writer
seam holds: the RECORDER is the single writer component, its callers are the three shared
seams + automint floor); scope fits ~7–9 Execute tasks (migration+package / DI+wiring /
engine / MCP / frame / lab / link / tests / spec); every outcome path (confirmed, cancelled,
error, answered, abandoned-derived, restart, DB-down) is covered in §4/§5; deviations from
§4.20 are explicit (UNIQUE flow_run_id — O3; `shown` amend as the one write-once exception —
O1; party v1 without lab_1/lab_2 split — 4.2). Non-English content: none (RU quotes are
citations of the parent design's terms).

## 7. Out of scope

- ANY doctor-conduit behaviour (ф4–ф9); the lab-enrich slice (ф3).
- `context.expected` / ОЖИДАЕТСЯ — ф6 (the key is documented, never written here).
- The §4.17 conversation registry (`conversation_id` stays NULL) — ф4+.
- Reserved turn kinds (`button_tap`, `confirm_screen`, `edit`, `silent_pass`) — additive later.
- Analytics/reading UI over the store, SELFOPT integration, retention tooling, partitioning.
- QA Uzbek guard seam (owner-open item — unrelated to capture).
- Cost/token accounting on the send path (`llm_usage` extension) — the cost-tracking phase.
