# LAB2 — intake (photo/PDF) — SYSTEM spec

Technical twin of `docs/lab/intake.md`. The living reference for the post-arrival
file intake: the seam, the AI/code/vision split, pools, the typed snapshot, events,
the queue/retry, and the invariants. English-only; never shipped as a skill.

## 1. The seam

`lab/features/board/handlers.py::on_premature_file` (`F.photo | F.document | F.video`):
1. Resolve the lab by `chat.id`; ignore the board topic and the General topic.
2. `LabRepository.by_thread(message_thread_id)` → the live send.
3. Send not found / not `ARRIVED` → LAB1 `not_arrived_yet()` reply.
4. `video` → `send_photo_not_video()` reply (video is LAB2b).
5. photo/document + ARRIVED → resolve `LabIntakeService` LAZILY from the request
   container (`container.get(...)`, NOT a direct `FromDishka` param — the APP-scoped
   service fails loud on an empty bundle path, so a pre-arrival drop must not trigger
   its resolution) → `fire_and_forget_intake(...)` (module-level strong-ref `set`
   + `add_done_callback` discard + error log). The UI answers instantly.

## 2. AI / code / vision split (reuse §5 determinism)

- **AI — lab-operator (Opus, `Surface.LAB_OPERATOR`, memory-less):** name-match,
  is-form, analysis→panel-slot mapping, the UZ "what I saw" line, the final
  «collected» check. Its hands are the MCP tools `read_file` + `record_analysis`
  (+ `mark_collected`); `tools=""` (no SDK built-ins). STATE/HISTORY are rebuilt
  from the DB snapshot each call (no SDK resume — the $200/mo budget).
- **VISION — document-reader (Opus, `Surface.DOCUMENT_READER`, vision-on):** reads
  the file at a scratch path → structured facts as text. Never judges/slots.
- **CODE — `lab/services/slotting.py` (pure, no I/O):** freshness, duplicate/replace,
  the per-file `FileVerdict`, completeness. The determinism guarantee; property +
  mutation tested.

### Pools (locked — the deadlock fix)

`default` (Sem 2) · `LabPool` "lab" (Sem 2 — the `read_file`/document-reader spawns)
· `LabOperatorPool` "lab_operator" (Sem 2 — the operator). The operator pool ≠ the
reader pool: the operator holds an operator slot then acquires a *separate* reader
slot inside `read_file`; one shared semaphore deadlocks when both operator slots are
held. `ClaudePoolProvider` provides all three; `DocumentReaderProvider` injects
`LabPool`. `SurfaceConfig.model` (added LAB2) → `opus` for both the reader and the
operator (medical forms are hard vision + the operator's slot/name reasoning is
worth the flagship; revisit against the $200/mo Agent-SDK pool after deploy).

## 3. Orchestration — `lab/services/lab_intake_service.py`

`intake_file(*, send_id, file_id, file_kind, group_id, thread_id, operator_id,
reply_message_id=None, attempt=0) -> bool`:
1. `_ensure_reply` — post the placeholder reply (`uploading()`) in the topic, or edit
   the existing one (poller re-run); then `download` → edit to `recognizing()`.
2. `_ensure_header` — post the N/M header message once (persisted surgically via
   `jsonb_set` on `snapshot.header_message_id`, so a concurrent `record_analysis`
   write is never clobbered); start the best-effort walking-dots `HeaderAnimator`.
3. `_run_operator` — run the operator with `ToolContext(surface=LAB_OPERATOR,
   container=self._container = the APP parent)`; the prompt carries the STATE
   (passport name, today, filled/missing panel) and the INPUT (the scratch path +
   the telegram `file_id` to echo back to `record_analysis`). `contextlib.aclosing`
   on the stream.
4. After the operator run, read the snapshot and look for the file's `FileTrail`
   entry FIRST. If it exists the file IS slotted (even if a non-terminal `error`
   StreamEvent was seen) → edit the reply via `file_reply(verdict, seen_description)`,
   sync the header (topic message + board card caption), and if `is_complete` →
   `final_check`; return `True`.
5. No trail entry → the file was not recorded (Claude down, or the operator ended
   without recording) → `_on_failure(error_text or "no_trail", enqueue=attempt==0)`:
   classify (`ClaudeBannerTemplates.classify_error` → `credit_limit` vs `transient`),
   on the first attempt `enqueue` + append the `file_queued` event (the poller owns
   the row on re-runs), throttle the error topic (`SET lab:err_throttle:{category} NX
   EX 3600`), edit the reply to `queued_line()`; return `False`. A missing trail is
   parked, never a silent loss.
6. `except Exception` (last resort) — an unexpected infra error/bug must never lose
   the file or freeze the reply: `logger.exception` (→ error topic with traceback),
   `_park_unexpected` (best-effort `enqueue(category=transient)` + `queued_line()`,
   each suppressed), return `False`. `intake_file` therefore NEVER raises into its
   supervising caller; the poller retries and dead-letters at `MAX_ATTEMPTS`.
7. `finally` — stop the animator; delete the scratch file.

`record(*, send_id, inp: SlottingInput, operator_id) -> dict` — the tool's CODE
write-path, run through `LabRepository.apply_to_snapshot` (ONE txn: `SELECT … FOR
UPDATE` → read the CURRENT snapshot under that lock → `apply_slotting` → UPDATE +
append events: `analysis_slotted` per filled slot, else `analysis_rejected`) →
`{verdict, filled, total}`. Reading under the same lock that gates the write
serializes concurrent file drops on one send — no fill is lost to a stale read.
`mark_collected(send_id, *, operator_id)` — the same atomic mutate: verify
`is_complete`, write the `collected` event + flip the snapshot flag (idempotent;
returns `{ok, reason?}`). `final_check` — a second operator turn that may call
`mark_collected`; green header on success.

## 4. MCP tools — `lab/mcp_tools.py` (surface-gated `{LAB_OPERATOR}`, roles=∅)

`record_analysis` (CODE authority) parses the operator's slotting JUDGMENT into a
`SlottingInput`, resolves `LabIntakeService` from `ctx.container` (the APP parent —
the MCP1 lesson; the service + its repo/operator/bot/redis are APP-scoped), returns
the per-file verdict + N/M. `mark_collected` records the final approval. Both
self-register on import; `lab/providers/intake.py` does the LIVE
`import lab.mcp_tools` + `import libs.mcp.tools.read_file` (MED0 leaves both
unregistered) and `register_surface(build_lab_operator_config(...))`.

## 5. Data

- **`lab/models/snapshot.py`** (frozen Pydantic → `lab_sends.snapshot jsonb`):
  `LabSnapshot{version, program, passport_name, slots[], trail[], collected,
  collected_by, collected_at, header_message_id}` · `Slot{panel_item, filled, stale,
  file_id, form_date, analysis_name, parameters[], filled_by, filled_at}` ·
  `Parameter{name, value, unit, reference, flag(normal|above|below)}` ·
  `FileTrail{file_id, verdict, form_date, seen_description, processed_at}`.
  Deviations are a DERIVED view over filled slots (`flag != normal`) — never stored.
  Seeded at `create_send` (program + passport_name + one empty `Slot` per panel item).
- **Panels** — `lab/features/board/panels.py`: `PanelItem{id, display, kind}`;
  ultrasound split into specific sub-slots (surrogate 5, donor 2). `id` is the slot
  key; `display` the label. Counts: surrogate 33, surrogate+donor 36, donor 11.
- **Freshness** — `FRESH_DAYS=7`, `STALE_DAYS=60`. ≤7d ACCEPTED · ≤60d ACCEPTED_STALE
  (slot `stale=True`) · >60d REJECTED_OLD.
- **Dup/replace** — strictly-newer `form_date` replaces; same-or-older = DUPLICATE;
  a missing date never replaces a dated fill.

## 6. Migration `db/migrations/lab/002_intake_queue.sql`

`call_bot.lab_intake_queue{id, send_id FK→lab_sends ON DELETE CASCADE, file_id,
file_kind, thread_id, reply_message_id, attempts, next_attempt_at, category, status
(queued|done|dead), created_at}`. Partial index `(next_attempt_at) WHERE
status='queued'` (the claim query) + `(send_id)`. Bytes are never stored — only
`file_id`; the poller re-downloads on retry.

## 7. Resilience — `lab/services/intake_queue_poller.py` (NO picker)

`run_intake_poller_once(app)` → `_poll_due(repo, registry, intake, now)`: claim due
rows (`FOR UPDATE SKIP LOCKED`; single uvicorn worker + APScheduler `max_instances=1`
make this belt-and-suspenders), re-run `intake_file(attempt=row.attempts+1)`. On
`True` → `mark_done`; on `False` with `attempts+1 >= MAX_ATTEMPTS (5)` → `mark_dead`
+ an ERROR line (error topic); else `bump_attempt(next_attempt_at = now +
interval(category))` — `RETRY_TRANSIENT_S=60`, `RETRY_CREDIT_S=3600`. Per-row
isolation (one row's failure never aborts the batch). Registered as
`ScheduledJob(id="lab-intake-poller", CronTrigger(minute="*"))`. Retry attribution =
`operator_id=0` (system; the dropper is not stored on the row).

## 8. Signalling

Per-file reply (one per file, edited through stages): `uploading()` → `recognizing()`
→ `file_reply(verdict, seen_description)` (a fixed code status line + the operator's
UZ "what I saw"). Aggregate header (topic message ↔ board card caption, single
contract via `header_caption`): `⏳ Checking N/M` → `🟡 Collecting N/M` → `🟢
Collected M/M`. The `HeaderAnimator` (reuses the `with_dots` walking-dots primitive)
runs only on the topic header, best-effort; the board mirrors on counter change. All
renders go through `force_uz()` (hard-UZ).

## 9. Access / video

`TopicGroupGuard` already gates the lab group (operator-or-owner). Intake rides the
existing handler — no new guard. Video > 20 MB is LAB2b (local Bot API + ffmpeg);
LAB2 refuses video with `send_photo_not_video()`. The ultrasound slots exist in LAB2
and are filled by photo/screenshot.

## 10. Prompt-injection accepted limit

The operator reads attacker-influenceable document text (a form could embed
instructions). Mitigations: the operator's `settings.json` denies Edit/Write/Bash/
NotebookEdit AND Read (it reads only via `read_file`); the CODE authority owns every
freshness/dedup/verdict decision (the model only proposes name-match/is-form/slot);
the tool surface is gated to `{LAB_OPERATOR}`. Residual risk (a crafted form steering
the "what I saw" line or a slot mapping) is accepted for LAB2 — the manager reviews
deviations in LAB3, and no irreversible action is taken in the lab.

## 11. Events

`lab_events` DB types: `analysis_slotted`, `analysis_rejected`, `file_queued`,
`collected`. Structlog events + keys: see `docs/lab/system/logging-events.md`
(intake service / poller / handler sections). Per-file flow carries `flow_run_id`;
behavioural capture is inherited from `BehaviourLogMiddleware`. Raw bytes are NEVER
logged (facts summary + parse flag only); PII (name) is logged in full per the
project exception.

## 12. Tests + budget

Default suite mocks `DocumentReaderService`; the real-Opus bank is opt-in
(`@pytest.mark.vision`, excluded via `-m 'not vision'`). `scripts/
probe_lab_document_reader.py` is the manual probe. LAB2 is the first lab phase to
spend the $200/mo Agent-SDK pool (one Opus vision read + one Opus operator turn per
file; bulk drops are the biggest draw) — check the Usage "Agent SDK" line after a probe
loop AND after deploy. **Do NOT deploy `master`→`main` this phase** (treatment.md /
analyses.md brains are changed-but-unwired, reuse §8).
