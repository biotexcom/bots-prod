# LAB2 — intake (photo/PDF) — SYSTEM spec

Technical twin of `ai/surfaces/qa-assistant/lab/skills/lab-intake/SKILL.md`. The living reference for the post-arrival
file intake: the seam, the AI/code/vision split, pools, the typed snapshot, events,
the queue/retry, and the invariants. English-only; never shipped as a skill.

## 1. The seam

`lab/features/board/handlers.py::on_premature_file` (`F.photo | F.document | F.video`):
1. Resolve the lab by `chat.id`; ignore the board/General thread (`GENERAL_THREAD_ID`).
2. `LabRepository.by_thread(message_thread_id)` → the live send.
3. Send not found / not `ARRIVED` → LAB1 `not_arrived_yet()` reply.
4. `_extract_file` returns `(file_id, "photo"|"document"|"video", mime)` (conduit-1a
   added `mime`: `image/jpeg` for photo, `message.{document,video}.mime_type` else) —
   `video` → `(message.video.file_id, "video", …)` (LAB2b; the refusal is gone).
   `None` is now dead (the `F.photo|F.document|F.video` filter guarantees one), kept
   as a defensive bare `return`. `mime` threads into capture / the Gemini read.
5. photo/document/video + ARRIVED → resolve `LabIntakeService` LAZILY from the request
   container (`container.get(...)`, NOT a direct `FromDishka` param — the APP-scoped
   service fails loud on an empty bundle path, so a pre-arrival drop must not trigger
   its resolution) → `board/intake_batch.submit_file(...)` (fix-2a item 12, owner
   2026-07-08). The handler answers instantly; the burst collector
   (`intake_batch.py`) buffers the send's drops until the pack is complete (quiet
   window `_QUIET_WINDOW_S` = `topic_turns.QUIET_WINDOW_S` = 3.0 s, restarted on every
   arrival — Telegram sends no "pack finished" signal; albums and ungrouped runs
   alike; the one debounce constant is now shared with the observer conductor), then
   under the per-send `asyncio.Lock` processes the files strictly SEQUENTIALLY in
   arrival order. **f8c LAB PARITY — silent intake (Task 2/3):** the ⏳-anchor ladder
   is GONE. The collector posts NO reply at arrival and threads NO `reply_message_id`
   through; each file is captured + read silently, and the service posts exactly ONE
   outcome reply at the end (`_post_outcome_reply`, §8), or stays silent when there is
   nothing to say (a known-file reuse, a glance fork). `source_message_id` (the
   dropped file's own message id) replaces the retired anchor as the reply target.
   Flushes run as supervised f&f tasks (`_BATCH_TASKS`, drained
   in the E2E harness). Durability (owner 2026-07-08, restart-loss fix): every
   drop is JOURNALED AT ARRIVAL — `submit_file` awaits
   `LabIntakeService.journal_drop` (a `lab_intake_queue` row born 'processing',
   due at the crash deadline) BEFORE buffering, so the in-memory pack is only
   UX state; a restart mid-window loses nothing (the poller reclaims the rows).
   At flush each row is CAS-claimed (`claim_buffered` →
   `refresh_processing_deadline`: re-arm the deadline iff still attempt-0
   'processing') — if the poller reclaimed a row meanwhile (a pack buffered past
   the deadline), the flush SKIPS that file, so the flush and the poller never
   both run one file. `intake_file` receives the arrival-time row as
   `queue_row_id` and reuses it (no second INSERT).

## 2. AI / code / vision split (reuse §5 determinism)

- **AI — lab-operator (Opus 5 — owner 2026-07-27, Opus 5 everywhere; `Surface.LAB_OPERATOR`, memory-less):** name-match,
  is-form, analysis→panel-slot mapping, the UZ "what I saw" line, the final
  «collected» check. Its hands are the MCP tools `read_file` + `record_analysis`
  (+ `mark_collected`); `tools=""` (no SDK built-ins). STATE/HISTORY are rebuilt
  from the DB snapshot each call (no SDK resume — the $200/mo budget).
  Since fix-6 post-Execute the lab DIALOG surface wears the SELF-REPORT belt —
  its first seatbelt (`apps/lab/providers/dialog.py` wires
  `SelfReportCheck(relay_by_confirm=True)`; duty text `ai/common/rules/
  self-report.md`; mechanics documented once in
  `docs/system/apps/doctor/observer.md` §Relay claim seatbelt).
- **VISION — `DocumentReaderService` behind a `VisionReader` port (conduit-1a):**
  `read_file` resolves the file from `ctx.file_id` (a `files`-row lookup, NOT a
  scratch path in the prompt) and reads it via a per-read route (fix-2b §4.2:
  mime → known label → surface): `GeminiVisionReader` (reads the `gs://` archive
  natively) OR `ClaudeVisionReader` (the Opus 5 document-reader manager — owner
  2026-07-27 — + the ffmpeg montage) — bulk lab forms / video read Gemini first, the other eye is the
  fallback on `unreadable`. Never judges/slots. For an
  ultrasound video it reports the **region(s)** shown (pelvis · abdomen · kidneys +
  bladder · thyroid · breast) or "ultrasound, region unclear" — informational only
  now (fix-3 F2-51/F2-56): the operator (denied `Read`) always fills the ONE
  mandatory `uzi_video` slot for a video, never a per-zone `us_*` slot regardless of
  which region(s) the reader names (LAB2d). Full technical detail:
  `docs/system/libs/vision/vision-capture.md`.
- **CODE — `lab/services/slotting.py` (pure, no I/O):** freshness, duplicate/replace,
  the per-file `FileVerdict`, completeness. The determinism guarantee; property +
  mutation tested.

### Pools (locked — the deadlock fix)

`default` (Sem 2) · `LabPool` "lab" (Sem 2 — the `read_file`/document-reader spawns)
· `LabOperatorPool` "lab_operator" (Sem 2 — the operator). The operator pool ≠ the
reader pool: the operator holds an operator slot then acquires a *separate* reader
slot inside `read_file`; one shared semaphore deadlocks when both operator slots are
held. `ClaudePoolProvider` provides all three; `DocumentReaderProvider` injects
`LabPool`. `SurfaceConfig.model` → `MODEL_OPUS` for both the reader and the
operator (owner 2026-07-27 — Opus 5 everywhere, superseding the fix-2b §4.1
Sonnet split; the model is one builder line per surface in
`libs/llm/engine/normalizer_surface.py`).

## 3. Orchestration — `lab/services/lab_intake_service.py`

`intake_file(*, send_id, file_id, file_kind, group_id, thread_id, operator_id,
mime="application/octet-stream", reply_message_id=None, source_message_id=None,
conductor=None, attempt=0) -> bool` (conduit-1a added `mime`; fix-2 added
`source_message_id`; f8c row 24 repurposes it to anchor the ONE outcome reply now
that the ladder is gone, and adds the `conductor` seam for the glance fork).
**fix-2 §4.11а/§4.11б — journal FIRST OF ALL:** the queue row is born before the
download, so EVERY later failure (now including the download) leaves a claimable
row. The order (f8c row 24 — silent intake: no per-stage reply edits; ONE outcome
reply at the end, or silence on a reuse/fork):
1. **Journal first-of-all (attempt 0 only):** `repo.enqueue(category="transient",
   next_attempt_at=now + PROCESSING_DEADLINE_S=900 s, status="processing")` — the
   row is born with `reply_message_id` NULL (no reply exists at journal time; the
   param is gone). Only Postgres can fail before it. Born `processing`, due
   at the crash deadline; a clean run marks it done long before then. One row per
   file, ever. `lab_intake_journaled` logs `queue_id`. (`JOURNAL_GRACE_S` retired.)
2. **No anchor (f8c row 24).** The collector posts nothing at arrival and the service
   threads no `reply_message_id`. Processing runs silent; the single outcome reply is
   posted only at the end (§8, `_post_outcome_reply` anchored on `source_message_id`),
   or not at all on a reuse/fork. `_ensure_reply` and the ⏳ ladder frames are
   RETIRED; `set_queue_reply` survives repurposed — it persists the POSTED outcome
   reply's id on the queue row so a poller retry never double-posts (§8).
3. **Download inside a stamina mini-retry** (`on=TelegramNetworkError, attempts=3,
   timeout=10 s`): `_download` splits the video (absolute on-disk `file_path` from
   the local Bot API server — empty path → `VideoExtractError`) vs photo/PDF
   (`bot.download` to the /tmp scratch; an absolute server copy is captured for
   `finally` cleanup). A hard failure → `_on_download_failure`: edit the ladder to
   `download_retrying()`, `redue` the row (queued, due at `retry_seconds`), return
   `False` (`lab_intake_download_failed` WARNING). conduit-1a: the video is NOT
   montaged at intake — Gemini reads the `gs://` object natively.
4. **Idempotent capture + glance (fix-2 §4.11а B2 + f8c row 27):** probe
   `files.by_telegram_file_id`; a row already exists → reuse its stored `category`
   (no re-capture; a NULL-`gs_uri` row is repaired by the hourly `gcs-reupload` job);
   else `FileCaptureService.capture_and_classify(...)` — one `files` row + one GCS
   blob AND the glance category in one call. fix-2b §4.3 ATTRIBUTION: capture carries
   the send's girl (`contact_id=send_row.contact_id` via one PK `self._repo.get(
   send_id)`; `None` only for a pre-1c send). The PROBE decides, not the attempt
   counter. The captured `FileRecord` is re-read (`by_telegram_file_id`) for its
   `content_hash` + row id (the reuse probe + the fork marker need them). See
   `docs/system/libs/vision/vision-capture.md`.
4b. **Glance fork (f8c row 27, `_fork_non_analysis`) — girl topic.** A file whose
   category is NOT in `_ANALYSIS_ARM` (`ANALYSIS_FORM` / `ULTRASOUND_VIDEO` /
   `UNCLASSIFIED` / `CONCLUSION` — fix-3 F2-51 added `CONCLUSION`: a УЗИ protocol
   the glance labels «заключение» IS a form for a slot, same as blood/urine, never
   the observer's job) — a selfie, a receipt, a passport page — never touches the
   paid operator. With a `conductor` wired it lands as a `[file f<id>] <category>` marker
   line in the girl-topic observer (`lab_glance_forked`, `mark_done`, silent — no
   reply) and the operator decides in-dialog whether it is for the manager. With no
   conductor it falls through to the analysis arm with a `lab_glance_no_conductor`
   WARNING (clarify 19 — the seam is optional).
4c. **Known-file reuse (f8c row 26, `_find_reusable_trail` → `_reuse_known_file`) —
   analysis arm only.** A byte-identical re-send (the captured row's `content_hash`
   matches an EXISTING `FileTrail` entry of HER snapshot) copies the stored outcome
   with NO paid vision (`lab_known_file_reused`, `mark_done`, silent). Foreign bytes
   never match her trail → they fall through to the operator, where the
   foreign-duplicate guard fires as today.
5. **Operator run — `on_stage=None` (f8c row 24).** `_run_operator(..., on_stage=None)`
   threads `ToolContext(surface=LAB_OPERATOR, container=<the APP parent>, file_kind=…,
   file_id=…, on_stage=None)`. The ⏳→👀→🧾 ladder edits (`_make_stage_hook`) are gone;
   the `on_stage` seam is kept for a future consumer.
6. After the run, read the snapshot, look for the file's `FileTrail` entry FIRST. If
   it exists the file IS slotted. **#11 — a recorded file is NEVER re-queued:** POST
   the single outcome reply (`_post_outcome_reply`, anchored on `source_message_id`),
   persist its message id (the poller's idempotency marker), then `_sync_card`
   repaints BOTH the pinned topic card and the board card — all in their OWN
   `try/except` (`lab_intake_render_failed` ERROR, never a park). OUTSIDE that guard, if
   `is_complete` → `fc_error = final_check(...)`. **fix-2 H1:** a RETURNED
   `final_check` error → `redue` the row (bounded by `MAX_ATTEMPTS`), `outcome=
   final_check_failed`, return `False`; else `mark_done(queue_id)`, return `True`.
7. No trail entry → the file was not recorded:
   - `error_text` non-empty (engine failure) → `_on_failure`: classify (`credit_limit`
     vs `transient`), on attempt 0 `redue` the SAME row + append `file_queued`,
     throttle the error topic (`SET lab:err_throttle:{category} NX EX 3600`), post the
     `queued_line()` outcome reply; return `False`.
   - clean turn, nothing recorded → `lab_intake_no_trail` WARNING, post the
     `could_not_process()` outcome reply, on attempt 0 `mark_done`, return `True` — NO
     paid re-run (#12E). `outcome=no_trail_fallback`.
9. `except Exception` (last resort) — `logger.exception` (→ error topic),
   `_park_unexpected(queue_id=queue_id)` (best-effort `redue` + `queued_line()`, each
   suppressed), return `False`. `intake_file` NEVER raises into its caller; the poller
   retries and dead-letters at `MAX_ATTEMPTS` (posting the resend outcome reply via
   `post_notice`, f8c T3).
10. `finally` — delete the scratch file AND the shared-volume
   video/photo copy (best-effort, `OSError` suppressed; conduit-1a: no montage is
   created at intake, so there is no montage JPEG to clean here). A
   `VideoExtractError` (or any error) falls through the existing `except Exception`
   catch-all → parked for retry (the video branch never raises into its caller).

**General-thread file (f8c row 30, `intake_general_file`).** A file dropped in the lab
General thread (no girl) never journals + never slots. `apps/lab/features/board/
handlers.py::on_premature_file` routes a `thread_id is None | GENERAL_THREAD_ID` drop
to a supervised fire-and-forget `intake_general_file(*, group_id, message_id, from_id,
file_id, file_kind, mime, caption, ts)` (`lab_general_file_received` at the handler,
then `lab_general_file_captured`): total-capture (never journaled — the UI never waits)
+ a `[file f<id>] <category>` marker line pushed into the General observer via the
`conductor`, so the operator reads it as part of a message (a capture failure degrades
to `[file] unclassified` with `lab_general_file_capture_failed`; no conductor →
`lab_general_file_no_conductor`; a task failure → `lab_general_file_task_failed`). The
`ts` is stamped by the handler with `now_tashkent()`
(business clock; the timezone registry row is the existing Tashkent business-logic row).

`record(*, send_id, inp: SlottingInput, operator_id, file_kind=None,
blood_type=None) -> dict` — the tool's CODE write-path (ф3 added the enum-validated
`blood_type`). BEFORE the locked mutate it runs the **cross-contact
duplicate guard** (fix-2b §4.3, `_foreign_duplicate(send, file_id)`): read-only —
looks up the file's `content_hash` (via `FilesRepository.by_telegram_file_id`) and
asks `LabRepository.foreign_slotted_contact(content_hash, exclude_contact_id=
send.contact_id)` whether byte-identical bytes are ALREADY `analysis_slotted` for a
DIFFERENT girl (authority = `lab_events`, NEVER `files.contact_id` — fork 2). A hit
→ `dataclasses.replace(inp, duplicate_of=ForeignDuplicate(contact_id, name))` +
`lab_duplicate_foreign_detected` INFO; a missing prerequisite (pre-1c send with
`contact_id=None`, or no files row = capture-bug signal) → `lab_duplicate_guard_
skipped` WARNING and intake proceeds (never blocked, no error-topic page — F4).
Next the **Uzbek Latin-script guard** (ф1а §4.23-H item 8, `libs/core/
uzbek_latin.py::guard_uzbek_latin`): the operator brain slips a Cyrillic character
into its Uzbek `seen_description` ≈1/3 of runs (measured live; prompt wording
cannot stop it), so `record()` deterministically transliterates the line before
the write — `dataclasses.replace(inp, seen_description=…)` + `uzbek_latin_guard_
fired` INFO with `original`/`latinized`. Character-level and total over all 507
Cyrillic codepoints — a mapped letter transliterates, an unmapped one is DROPPED
(the guard's one lossy path, so it also emits `uzbek_latin_guard_dropped_char` at
WARNING; no Uzbek or Russian letter is unmapped). It runs on EVERY verdict — a
rejected file keeps a trail row too — so zero Cyrillic is ever stored in the
trail or rendered on the board/reply. The lab Q&A dialog's free text
(`apps/lab/features/dialog/`, `output_language="uz"`) passes the SAME guard at
its own seam (`libs/flows/brain_dialog.py` — body + `[[TOAST:]]`; see
`docs/system/libs/llm/engine/surfaces.md`), so both places a person reads the
operator's Uzbek are code-backed. Pinned by `tests/libs/core/test_uzbek_latin.py` (unit +
property, oracle = `unicodedata`, independent of the guard's own range table) and
four `record()`-seam tests in `test_lab_intake_service.py` (accept · reject ·
event fields · silence on clean input).
Then `LabRepository.apply_to_snapshot` (ONE txn: `SELECT … FOR UPDATE` → read the
CURRENT snapshot under that lock → `apply_slotting` (guard is the FIRST gate →
`REJECTED_DUPLICATE_FOREIGN`, else `file_kind` forwarded into the УЗИ gate, §9b) →
UPDATE + append events: `analysis_slotted` per filled slot, else
`analysis_rejected` — whose payload gains `duplicate_of_contact_id` for the foreign
verdict) → `{verdict, filled, total}`. Reading under the same lock that gates the
write serializes concurrent file drops on one send — no fill is lost to a stale
read.
`mark_collected(send_id, *, operator_id)` — the same atomic mutate: verify
`is_complete`, write the `collected` event + flip the snapshot flag (idempotent;
returns `{ok, reason?}`). On success (or a `reason=already_collected` whose
`collected_reported` flag is still False — **fix-2 H2 replay**) `_report_collected`
calls the sink; an INFRA failure is swallowed (the flag stays False → replayed next
call), a BUG propagates; on success it persists `collected_reported` + the event.
`final_check` — a second operator turn that may call `mark_collected`; returns `""`
or the engine error (**H1**: routed to the error topic, the caller re-dues); the
green card renders on success.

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
  `Parameter{name, value, unit, reference, flag(normal|above|below),
  ref_version?, extraction_confidence?(high|medium|low), needs_review}` (1d
  §9А(в): `ref_version` = which reference edition the form printed;
  `extraction_confidence` is the reader's own certainty, `needs_review` derived
  in `mcp_tools._parameter` when confidence is low) · `Slot{…, lab_source}`
  (the lab's name, filled by `record()` via `dataclasses.replace` from the
  registry) · `Slot{…, conclusion?, recommendation?, has_finding}` (ф3 §4.1
  ultrasound storage: the «Заключение:»/«Рекомендовано:» text verbatim +
  the reader's has-pathology judgment; additive, old jsonb parses via the
  `None`/`False` defaults, database.md §20) ·
  `FileTrail{file_id, verdict, form_date, seen_description, processed_at,
  duplicate_of_contact_id?, duplicate_of_name?}` (fix-2b §4.3: the last two are
  set only for `REJECTED_DUPLICATE_FOREIGN`; additive — old jsonb parses via the
  `None` defaults, database.md §20 — and the poller repaint renders the named
  warning idempotently).
  Deviations are a DERIVED view over filled slots (`flag != normal`) — never stored.
  `finding_entries(snap)` (ф3 §4.4) is a second derived view: one `{kind:"finding",
  panel_item, label, finding_text}` dict per filled slot with `has_finding` — the RU
  `label` is read from `panels.py` on the LAB side and travels in the sink payload so
  `potential` never imports `panels.py` (boundary-safe).
  Seeded at `create_send` (program + passport_name + one empty `Slot` per panel item).
- **Panels** — `lab/features/board/panels.py`: `PanelItem{id, display, kind, label_ru,
  is_document}` (ф3 §4.6: `label_ru` = the RU medical term that rides the sink payload;
  `is_document` marks a paper document — the анкета — that has no freshness dedup);
  ultrasound split into specific sub-slots (surrogate 6, donor 3 — fix-3 F2-56 added
  ONE mandatory `uzi_video` slot to every program, beside the per-zone paper-form
  slots). `id` is the slot key; `display` the UZ label. Module constants
  `AFC_SLOT_ID`/`ANKETA_SLOT_ID`/`BLOOD_SLOT_ID`/`UZI_VIDEO_SLOT_ID` (ф3 §5.1, F2-56)
  centralize the special slot ids the seatbelt / анкета / blood hook / mandatory-video
  gate key on; a drift-lock (`test_panel_special_slots_drift.py`) pins which
  programs carry each. Counts: surrogate 35, surrogate+donor 37, donor 12 (ф3: анкета
  added to all; `fluorography` dropped from donor/surrogate+donor; the donor +
  surrogate+donor pelvic УЗИ is the antral-follicle-count variant `us_pelvis_afc`;
  fix-3 F2-56 added the mandatory `uzi_video` slot to every program, +1 each).
- **Freshness** — `MAX_AGE_DAYS=14` (fix-1 D4, owner: «2 weeks covers holidays»).
  ≤14d ACCEPTED · >14d REJECTED_OLD (undated forms stay accepted). The 8-60-day
  «accepted-stale» band is DEAD; `FileVerdict.ACCEPTED_STALE` + `Freshness` were
  reduced to FRESH/TOO_OLD — `ACCEPTED_STALE` is legacy-read only (no writer,
  drift-locked; LAB dev trails still carry it, prod has no lab rows).
- **Dup/replace** — strictly-newer `form_date` replaces; same-or-older = DUPLICATE;
  a missing date never replaces a dated fill.
- **Cross-contact anti-fraud** (fix-2b §4.3) — `FileVerdict.REJECTED_DUPLICATE_FOREIGN`:
  the FIRST gate in `apply_slotting` (byte-deterministic → not even `unreadable` may
  shadow it). Fires when `SlottingInput.duplicate_of` is set by `record()`'s guard
  (bytes already `analysis_slotted` for another girl). Authority is
  `lab_events(analysis_slotted)` → `lab_sends.contact_id`, via the partial expression
  index `idx_lab_events_slotted_file_id` on `(payload->>'file_id')` (mig `lab/007`);
  newest hit wins; same-girl re-sends and merely-captured (never-slotted) files never
  accuse. Value is a persisted analytics key — never rename after ship.

## 5а. Receive milestones + classification (1d)

- `LabIntakeService` takes optional `sink: CandidateLabSink` + `registry`
  kwargs: when the operator's FINAL `mark_collected` lands,
  `_report_collected` sends `analyses_collected` (deviations serialized WITH
  the §9А provenance fields) through the seam — the manager's card turns 🟢
  (`docs/system/apps/potential/lab-receive.md`). ф3 §4.4: the `deviations`
  list now also carries `finding_entries(snap)` — each УЗИ finding stamped
  `kind="finding"` with its RU `label` + verbatim `finding_text`; the potential
  parser renders it `⚠️ {label}: {finding_text}` inside the SAME deviations
  accordion under the 🟢 line.
- **Blood-group hook (ф3 §4.5).** After a `record()` that ACCEPTED a fill closing
  the `blood_group_rh` slot THIS call AND carried a valid `blood_type` (enum-
  validated in the tool layer, UNKNOWN excluded), `_report_blood` fires the sink's
  `blood_type_verified(contact_id, value, file_id)` — it overwrites
  `contacts.blood_type` (the lab is the authority, parent §4.6-8) and writes an
  idempotent `blood_type_verified` audit event (keyed on the value, so a poller
  replay of the same group is skipped). Post-commit + best-effort: an INFRA failure
  is `logger.exception("lab_blood_sink_failed")` + swallowed (the lab UI is never
  broken); a bug propagates. Logs `lab_blood_type_verified` (INFO) when fired.
- Every captured file is auto-classified at capture (`libs/files/capture.py`
  → `libs/vision/classifier.py::FileClassifier`, Gemini Flash): hash-dedup
  reuses an earlier verdict (`category_by_hash`), else a fire-and-forget task
  sets `files.category`; failures degrade to `unclassified`
  (`file_classify_failed` WARNING). Runs only when `gs_uri` is set.

## 6. Migration `db/migrations/lab/002_intake_queue.sql` (+ `005`, `006`, `009`)

`call_bot.lab_intake_queue{id, send_id FK→lab_sends ON DELETE CASCADE, file_id,
file_kind, thread_id, reply_message_id, source_message_id, attempts, next_attempt_at,
category, status (queued|processing|done|dead), created_at}`. **fix-2 (migration
`006_queue_processing_claim.sql`):** the partial claim index widens to
`(next_attempt_at) WHERE status IN ('queued','processing')` — an attempt-0 row is
now born `processing` (in-flight) and reclaimed only past its 900 s deadline (a
crash), so the poller never re-runs a live attempt. Bytes are never stored — only
`file_id`; the poller re-downloads on retry. `reply_message_id` is NULLABLE
(migration `005`). **f8c (migration `009_queue_source_message.sql`):** additive
`source_message_id bigint` — the dropped file's OWN message id, threaded
through `enqueue`/`claim_due` (`QueueRow.source_message_id`), so the single outcome
reply anchors on the file even though the ladder-anchor `reply_message_id` is no
longer pre-posted. `QueueStatus` / `QueueCategory` / `FileKind` are Literal-typed
through the whole write path (fix-2 H4).

## 7. Resilience — `lab/services/intake_queue_poller.py` (NO picker)

`run_intake_poller_once(app)` → `_poll_due(repo, registry, intake, now)`: claim due
rows (`FOR UPDATE SKIP LOCKED`; single uvicorn worker + APScheduler `max_instances=1`
make this belt-and-suspenders). **fix-1 #12C — trail repaint FIRST:** before any
re-run, `intake.repaint_from_trail(...)` (returns a `RepaintOutcome`); if the file
already has a trail (a crash/flood struck AFTER the paid operator recorded) the poller
repaints the reply + the card from the trail, `mark_done`s, logs `outcome=repainted`,
and NEVER re-runs the
operator (no double-read, no false «🔁 Dublikat»). Otherwise re-run
`intake_file(attempt=row.attempts+1)`. On
`True` → `mark_done`; on `False` with `attempts+1 >= MAX_ATTEMPTS (5)` → `mark_dead`
+ an ERROR line (error topic); else `bump_attempt(next_attempt_at = now +
interval(category))` — `RETRY_TRANSIENT_S=60`, `RETRY_CREDIT_S=3600`. Per-row
isolation (one row's failure never aborts the batch). Registered as
`ScheduledJob(id="lab-intake-poller", CronTrigger(minute="*"))`. Retry attribution =
`operator_id=0` (system; the dropper is not stored on the row).

## 8. Signalling

**f8c LAB PARITY — one silent-intake outcome reply (row 24).** The ⏳→👀→🧾 per-file
ladder is RETIRED (`ladder_stage` / `_LADDER_POOLS` / the rotating `seq` / `edit_reply`
are gone). Processing runs silent; the service posts exactly ONE reply at the end
(`_post_outcome_reply`, anchored on `source_message_id`, HTML since fix-3 F2-50)
carrying the final `file_reply(verdict, seen_description, duplicate_of_name)` — a
fixed code status line (bold, F2-50 — every one of the 12 `_STATUS_LINES` wraps in
`<b>`, `MISSING_FOLLICLE_COUNT`'s UZ variant excepted, summary clause only) + the
operator's UZ "what I saw" (HTML-escaped at the embedding boundary); for
`REJECTED_DUPLICATE_FOREIGN` the status line RU «<b>⛔ Файл другой девушки</b>» / UZ
«<b>⛔ Boshqa qizning fayli</b>» gains `: {other girl's name}` (also escaped) from the
trail field, so a poller repaint renders the same named warning (fix-2b §4.3).
A download failure / dead-letter / no-trail posts its own single reply
(`download_retrying()` / `queued_line()` / `could_not_process()`). A known-file reuse
or a glance fork posts NOTHING (silent). A poller repaint re-posts the same outcome
reply from the trail.
Aggregate = the ONE unified checklist card (`card_caption`), IDENTICAL on the board and
pinned in the girl's topic (fix-2 §4.11; layout shared via `libs/telegram/board_card.py`
since fix-3 F2-60): a bold `<b>Фамилия И.О. <date></b>` header (F2-34+доп: visit date
live, close date once `no_show`/`cancelled`), blank line, the state line (no date, the
header owns it) via `header_caption`: `⏳ Проверяю/Tekshiraman N/M` → `🟡 Собираю/
Yig'yapman N/M` → `🟢 Собрано/Yig'ildi M/M`. Expanded appends a blank line + 3
blank-line-separated checklist blocks (`checklist_blocks`: analyses / УЗИ incl. the
mandatory video slot / anketa) instead of one flat ✅/⬜ list; over the UTF-16 caption
budget it degrades deterministically to the header + `collected_short` + missing-⬜
lines (§4.11C) — never a silent edit failure. **NO walking-dots animation anywhere in
the group** — `HeaderAnimator` is DELETED (fix-2 §4.11); the DM `claude_runner` dots
(`with_dots`) are unaffected. All renders go through `force_uz()` (hard-UZ).

## 9. Access / video (LAB2b shipped)

`TopicGroupGuard` already gates the lab group (operator-or-owner). Intake rides the
existing handler — no new guard. **Video is now accepted** (the LAB2 refusal
`send_photo_not_video()` is removed): the video branch in `intake_file` acquires the
file via `bot.get_file` (on-disk path, local server) and **captures the RAW video**
(conduit-1a — Gemini reads the `gs://` object natively, no montage at intake), then
runs the operator/`read_file`/slotting pipeline. **Fix-3 F2-56/F2-51 fixed a live bug
here:** the per-zone ultrasound sub-slots (surrogate 5, donor 2 — the paper-form
zones) are filled by their own PAPER FORM only; a video NEVER targets a per-zone slot
anymore (the old ambiguous "which region?" prompt let the model mis-target one — the
root cause of 5 lost УЗИ protocols). A video ALWAYS fills the separate mandatory
`uzi_video` slot (one per program) instead — `_build_prompt`'s video branch names
`uzi_video` explicitly, closing the ambiguity.

### 9a. Frame pipeline — `libs/vision/frames.py` (conduit-1a: the FALLBACK path only)

**conduit-1a moved the montage out of intake:** the Gemini primary reads video
natively, so `extract_montage` now runs ONLY inside the `ClaudeVisionReader`
fallback (`libs/vision/claude_reader.py`) when the primary returns `unreadable`.
The arg/timeout mechanics below are unchanged (a pure move — Task 5).

`build_ffmpeg_args(in, out, *, frames=FRAME_COUNT, max_edge=MAX_FRAME_EDGE)` is a
PURE injection-safe arg LIST (no shell): `mpdecimate` (drop near-dupe frames — an
ultrasound sweep is continuous) + a ≥1 s `select` cadence + `scale` (long edge ≤
`MAX_FRAME_EDGE=1024`) + `tile=COLSxROWS` (6→3×2) + `-frames:v 1 -q:v 2` → ONE JPEG.
`extract_montage(in, *, frames, timeout_s)` runs it OFF the loop via
`asyncio.create_subprocess_exec` + `asyncio.timeout(FFMPEG_TIMEOUT_S=60)`; non-zero
exit / timeout / empty output → `VideoExtractError`. `FRAME_COUNT=6` is a default
constant, owner-tuned by probing real УЗИ clips at the acceptance test. ONE montage
(not N frame files) keeps the video «just an image» so the whole downstream pipeline
is reused unchanged and the draw on the $200/mo pool is one Opus 5 vision read.

### 9b. УЗИ gate (deterministic), file_kind threading, mandatory video slot (LAB2d, fix-3 F2-56)

**Belt — `is_ultrasound` REQUIRED.** `is_ultrasound: bool` is now a REQUIRED field of
`record_analysis` (`_RECORD_SCHEMA.required`): the operator answers it for EVERY file
(a УЗИ photo/PDF/video → true, a blood test / non-ultrasound video → false). The
`_run_record` parse still tolerates a missing key (→ `None`) so CODE stays the
authority.
**Suspenders — CODE-supplied `file_kind`.** `file_kind` ("video"/"photo"/"document")
is the Telegram message type known at the seam, NEVER a model arg. It is threaded
`on_premature_file → intake_file → _run_operator → ToolContext.file_kind →
_run_record → record() → apply_slotting`. `ToolContext.file_kind: str | None = None`
(additive in shared `libs/mcp/registry.py`; other surfaces leave it None).
**The gate (`apply_slotting`) — VIDEO-ONLY.** Reject `FileVerdict.NOT_AN_ULTRASOUND` when
the file is a video AND `is_ultrasound is not True` — a video must POSITIVELY be a УЗИ, so
both an explicit `is_ultrasound=False` and a still-omitted `None` reject, closing the
model-omission bypass (the model proposes, CODE decides). A non-video (photo/PDF) is NEVER
УЗИ-gated: a blood-test document answers `is_ultrasound=False` under the required-field
schema and MUST still slot normally — the document path stays unchanged (design pre-mortem:
required-for-all must not break the document path). The not-an-ultrasound outcome emits the
existing `analysis_rejected` event, reply `⚠️ Bu UZI videosi emas`.
**`is_form` skipped for video.** For `file_kind == "video"` the `is_form` gate is
skipped (a clip is not a paper form); DOCUMENTS keep it (a PDF conclusion IS a form).
Since a non-video is never УЗИ-gated, the photo/document path is byte-for-byte unchanged
regardless of the operator's `is_ultrasound` answer.
**Mandatory `uzi_video` slot, not per-zone routing (fix-3 F2-56/F2-51 — supersedes the
original LAB2d region-routing design).** An accepted УЗИ video ALWAYS fills the ONE
`UZI_VIDEO_SLOT_ID = "uzi_video"` slot (`panels.py`, present on every program beside
the per-zone paper-form slots) — it NEVER targets a specific `us_*` region slot,
regardless of which region(s) the clip shows. `_build_prompt`'s video branch
(`lab_intake_service.py`) names `uzi_video` explicitly in the operator instructions,
closing the original design's ambiguity: the vision brain (`read_file`/document-reader,
§2) may still report the region(s) shown or "ultrasound, region unclear", but that
report is now informational only — it is NEVER the input for picking a slot. The
per-zone `us_*` slots (pelvis/abdomen/kidneys+bladder/thyroid/breast) are filled ONLY
by their own paper form. This closes the reproduced live bug: 5 real УЗИ protocol
files were glance-classified `conclusion`, forked to the observer, and never slotted at
all (F2-51's `_ANALYSIS_ARM` fix is the companion half — a `conclusion`-labelled file
now takes the operator arm like any other analysis form).
**Freshness.** УЗИ videos rarely carry a printed date → `form_date=None` is normal; a
dateless first fill is ACCEPTED (the existing «missing date never replaces a dated fill»
rule applies). No new freshness logic.

### 9e. ф3 enrichment — УЗИ storage, donor AFC seatbelt, анкета multi-page, blood

**`record_analysis` schema (`lab/mcp_tools.py`).** Each slot item gains optional
`conclusion`/`recommendation` (strings), `has_finding` (bool), `afc_present` (bool,
defaults True when absent). A top-level optional `blood_type` (string) is enum-validated
by `_valid_blood_type` against `BloodType` (UNKNOWN/garbage → `None`, mirroring the
`_parameter` confidence re-validation) and threaded into `record(..., blood_type=…)`. The
schema `required` list is UNCHANGED — every new field is optional, so a blood-test document
slots exactly as before. `_decisions` threads the four УЗИ fields into `SlotDecision`.
**Donor-pelvic AFC seatbelt (`apply_slotting`, deterministic, code-only).** When a decision
targets `AFC_SLOT_ID` (`us_pelvis_afc`) and `afc_present is False`, `apply_slotting` returns
`FileVerdict.MISSING_FOLLICLE_COUNT` and the slot does NOT close (the file is kept in the
trail). Placed AFTER the name/form/panel/freshness gates so a foreign/stale file still
rejects first; fires only on a would-be-valid pelvic donor fill. The per-file reply is
RU «<b>⚠️ Нет подсчёта фолликулов</b>» / UZ «<b>⚠️ Follikulalar soni yo'q</b> — uzistdan
qo'shishni so'rang» (F2-50 — only the UZ summary clause before the em dash bolds; the
"ask" clause after it stays plain; RU has no ask clause so its whole line bolds).
`SURROGATE` (non-donor) keeps the plain `us_pelvis`.
**Анкета multi-page (`apply_slotting`).** A DOCUMENT slot (`is_document`, via the
`_document_slot_ids(snapshot)` helper) has no `form_date` and its pages legitimately repeat:
a fill targeting an already-filled document slot with a DIFFERENT `file_id` is ACCEPTED and
appended (the `_is_newer` date-replace branch is skipped for document slots); the J2 same-
`file_id` idempotency still no-ops. The УЗИ `conclusion`/`recommendation`/`has_finding` are
stored onto the filled slot at the existing `slot.model_copy(update=…)` site.

### 9c. Transport — the whole bot on a local Bot API server

To download >20 MB, the bot's whole transport moves onto a self-hosted
`telegram-bot-api --local` container (the keystone constraint: a bot must `logOut`
from the cloud first, then the SAME token works ONLY through the local server; no
MTProto, no second download-only token). `libs/providers/infra.py::bot` builds the
session with `TelegramAPIServer.from_base(settings.lab.bot_api_base_url, is_local=True)`
when the base url is set; empty → today's cloud session (dev — video refused
gracefully). The **public HTTPS webhook is UNCHANGED** — the local server POSTs
updates to the same `https://{domain}/webhook/telegram` URL the cloud did; no
`main.py` change. A **shared named volume** `tg-bot-api-data:/var/lib/telegram-bot-api`
is mounted on BOTH the `telegram-bot-api` and `api` containers at the same path so
the app reads the on-disk `file_path` directly; the server runs as `user 1001:1001`
(= the app uid, Option A) so the app both reads (ffmpeg) AND deletes the videos.
`api` gains `depends_on: telegram-bot-api: service_healthy`, mem 2048M→4096M (ffmpeg
+ local-server headroom; instance 4→8 GB owner action). Migration + rollback:
`scripts/migrate_to_local_bot_api.md` (owner-gated, AFTER post-work).

### 9d. Resilience — transport vs processing (reconciles design §3.10)

- **Transport down** (the local server itself) = the WHOLE bot is silent (it is the
  only transport now) — NOT a queue case; recovery is `restart: unless-stopped` +
  the container healthcheck. Nothing the app can do.
- **Processing failure** (get_file / vision) with transport UP → the EXISTING LAB2
  park/retry: an error falls to the `except Exception` catch-all → enqueued
  (`file_kind="video"`, `file_queued` event, `⏳ queued` line), the poller re-runs the
  video branch (re-`get_file` re-downloads; conduit-1a re-derives `mime` from
  `file_kind` via `_MIME_BY_KIND`), `dead` at the cap. The intake catch-all still
  guarantees «never lose the file, never freeze the reply». (conduit-1a: a GCS-upload
  failure inside capture does NOT park — the `files` row survives with `gs_uri=NULL`
  and the Claude fallback reads the local path.)
- **Disk hygiene (LAB2c — all file types):** the per-file `finally` deletes the
  shared-volume server copy of EVERY processed file (video, photo, PDF) best-effort
  (conduit-1a: no montage is created at intake to clean);
  `lab/services/lab_orphan_sweep.py::prune_orphan_files` (the
  `lab-orphan-sweep` ScheduledJob, every 30 min, skipped when no local server)
  prunes orphans of ANY type a crash or a dead-lettered row leaves behind so the
  volume never fills. The sweep root is configurable via `LAB__BOT_API_WORK_DIR`
  (`Settings.lab.bot_api_work_dir`, prod default `/var/lib/telegram-bot-api`, dev
  the home-dir bind path).

## Dev local-server parity (LAB2c)

Dev runs ONE `telegram-bot-api --local` container via `deployment/dev/compose.dev.yaml`
beside the host `uvicorn --reload`, so dev handles files exactly like prod. Env:
`TELEGRAM_API_ID`/`TELEGRAM_API_HASH` (my.telegram.org, owner) +
`LAB__BOT_API_BASE_URL=http://localhost:8081` + `LAB__BOT_API_WORK_DIR`. One-time
DEV-bot `logOut` from the cloud (separate dev token); the webhook keeps arriving
over the public sslip.io domain → Caddy → host uvicorn (unchanged). Path-sharing
crux: an identical-path folder-to-folder bind-mount (`${TG_BOT_API_DIR}` host ==
container) + `--dir`, run as the host uid so the app can read AND unlink. The
`video_enabled` flag no longer exists — dev video behaves like prod. Runbook:
`.claude/rules/dev-setup.md` (§"Local Bot API server (dev — optional)").

## 10. Prompt-injection accepted limit

The operator reads attacker-influenceable document text (a form could embed
instructions). Mitigations: the operator's `settings.json` denies Edit/Write/Bash/
NotebookEdit AND Read (it reads only via `read_file`); the CODE authority owns every
freshness/dedup/verdict decision (the model only proposes name-match/is-form/slot);
the tool surface is gated to `{LAB_OPERATOR}`. Residual risk (a crafted form steering
the "what I saw" line or a slot mapping) is accepted for LAB2 — the manager reviews
deviations in LAB3, and no irreversible action is taken in the lab.

## 11. Events

`lab_events` DB types: `analysis_slotted`, `analysis_rejected` (the not-an-ultrasound
outcome reuses `analysis_rejected` — no new DB type), `file_queued`, `collected`.
Structlog events + keys: see `docs/system/apps/lab/logging-events.md` (intake service /
poller / handler sections). conduit-1a: the montage events moved out of intake into
the Claude fallback reader as `vision_montage_started` / `vision_montage_completed`
(`libs/vision/claude_reader.py`; montage byte size only — NEVER raw frames/bytes);
the intake service adds the total-capture `file_captured` event. f8c (silent intake):
`lab_intake_outcome_posted`, `lab_known_file_reused`, `lab_glance_forked`,
`lab_glance_no_conductor`, `lab_glance_evaluated`, and the General-thread
`lab_general_file_received` / `lab_general_file_captured` /
`lab_general_file_capture_failed` / `lab_general_file_no_conductor` /
`lab_general_file_task_failed` — all in `logging-events.md`. `lab_orphan_sweep_started`
/ `lab_orphan_sweep_completed` (+ `lab_orphan_sweep_unlink_failed`). Per-file flow carries
`flow_run_id`; behavioural capture is inherited from `BehaviourLogMiddleware`. Raw
bytes are NEVER logged (facts summary + parse flag only); PII (name) is logged in
full per the project exception.

## 12. Tests + budget

Default suite mocks `DocumentReaderService` + `FileCaptureService` (conduit-1a:
`extract_montage` is no longer patched at the lab-intake seam — the montage moved to
the Claude fallback, tested in `tests/libs/vision/test_claude_reader.py`); the
real-Sonnet-5 bank is opt-in (`@pytest.mark.vision`) and the real-ffmpeg case is opt-in
(`@pytest.mark.video`) — both excluded via `-m 'not vision and not video'`. `scripts/
probe_lab_document_reader.py` is the manual probe. conduit-1a: the DOMINANT cost is
now a Gemini vision read (separate GCP bill, `call_bot.llm_usage`), with the Claude
fallback drawing the $200/mo Agent-SDK pool only when the primary is unreadable —
check the Usage "Agent SDK" line + `llm_usage` after the acceptance run AND deploy.
**Do NOT deploy `master`→`main` this phase** (treatment.md / analyses.md brains are
changed-but-unwired, reuse §8); the prod `logOut` transport migration is a separate,
owner-gated step AFTER post-work (`scripts/migrate_to_local_bot_api.md`).

## ф4 CollectedSetReader (doctor conduit)

`apps/lab/adapters/collected_set.py::SnapshotCollectedSetReader` implements the
`libs/lab_link.CollectedSetReader` read port (APP scope): it assembles one send's
`CollectedSet` (per-slot file selection C2 — analysis=current file, ultrasound=
current + journal videos, анкета=all journal pages). Carry-forward pins:
`_valid_blood_type` logs `lab_blood_type_rejected` on garbage; `finding_entries`
gates on PANEL kind `ultrasound` (a flagged analysis slot is not a УЗИ finding).
Consumer: `system/apps/doctor/core.md`.


## Composed-summary belt at collection (fix-1 F2-59)

`LabIntakeService.mark_collected(send_id, *, operator_id, dialog_id=None,
composed_ru=None, composed_uz=None)`: when the panel is ALL-NORMAL — `not
deviations(snap) and not finding_entries(snap)` — both texts are REQUIRED. The
check runs INSIDE the snapshot mutate, BEFORE `collected` is flipped, and
returns `{"ok": False, "reason": "composed_summary_required"}` with NO
`COLLECTED` event written. `composed_uz` passes
`guard_uzbek_latin(field="composed_uz")`.

On success both texts ride the `COLLECTED` lab_event payload AND
`CandidateLabSink.analyses_collected(..., composed_ru=…, composed_uz=…)` into
the girl's `analyses_collected` payload (additive keys —
`apps/potential/adapters/lab_sink.py`). The tool relay
(`apps/lab/mcp_tools.py::_run_collected`) turns the refusal into a directive
naming exactly what is missing. A panel WITH deviations or ultrasound findings still
collects without a summary — the accordion shows the data itself.
