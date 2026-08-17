# LAB2 — intake (photo/PDF) — SYSTEM spec

Technical twin of `ai/surfaces/qa-assistant/lab/skills/lab-intake/SKILL.md`. The living reference for the post-arrival
file intake: the seam, the AI/code/vision split, pools, the typed snapshot, events,
the queue/retry, and the invariants. English-only; never shipped as a skill.

## 1. The seam

`lab/features/board/handlers.py::on_premature_file` (`F.photo | F.document | F.video`):
1. Resolve the lab by `chat.id`; ignore the board/General thread (`GENERAL_THREAD_ID`).
2. `LabRepository.by_thread(message_thread_id)` → the live send.
3. Send not found → defensive return. **lab-one §4.5: arrival is NO LONGER a gate.**
   A file dropped BEFORE «Пришла» is accepted and processed exactly like one dropped
   after; `not_arrived_yet()` is deleted (grep empty). The lab's real order of work is
   «take the papers, then press the button», and a pre-arrival drop used to be refused
   and lost.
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

**lab-one §4.13 moved the whole slotting decision into CODE.** A clean file now
costs ZERO Claude turns: the eye reads it once (§2 VISION, usually already
prefetched), `apps/lab/services/slot_matcher.py::match_perception` routes the
reading to a slot, and `LabIntakeService.record` writes it. The conversational
operator is reached ONLY for the four exceptions the matcher declines
(`EscalationReason`: `UNREADABLE` · `UNKNOWN_WHOSE` · `DISPUTED_MATCH` ·
`NON_ANALYSIS`), for the ONE verdict whose sentence is Claude's
(`REJECTED_WRONG_DOB`, §11 — a STATEMENT, not a question: the code decided and
only the wording is the brain's), and for manager↔lab correspondence.
`DISPUTED_MATCH` has TWO sources since lab-dob-cross-check: the shipped
weak-name / two-slot ambiguity, and the arrived-sibling belt (rule 3b below),
which the intake service tells apart by the escalation detail substring
«also matches arrived sibling».

- **AI — lab-operator (Opus 5 — owner 2026-07-27, Opus 5 everywhere; `Surface.LAB_OPERATOR`,
  memory-less):** answers the declined files in its own words, and carries the
  correspondence both ways. It no longer name-matches, judges is-form, maps slots or
  runs the «collected» check — CODE does all four. Its ONE hand is `read_file`;
  `tools=""` (no SDK built-ins). `apps/lab/mcp_tools.py` (`record_analysis`,
  `mark_collected`) is DELETED (grep empty), so nothing on this surface writes the
  snapshot through a model argument. STATE/HISTORY are rebuilt from the DB snapshot
  each call (no SDK resume) and stay as READING context — that is what lets a sentence
  about an exception be specific.
  Since fix-6 post-Execute the lab DIALOG surface wears the SELF-REPORT belt —
  its ONLY seatbelt (`apps/lab/providers/dialog.py` wires
  `SelfReportCheck(relay_by_reply=True)`; duty text `ai/common/rules/
  self-report.md`; mechanics documented once in
  `docs/system/apps/doctor/observer.md` §Relay claim seatbelt). **T42 renamed the
  discharge mode**: the REPLY is the outgoing message on this surface now, so
  `travels_out` is discharged by SAYING something — anything that is not a silent
  pass — instead of by a `[[CONFIRM]]` marker the brain no longer emits. Reading
  `is_confirm` there would have blocked every correct reply. The relay-duty belt
  that used to stand beside it is DELETED (T42 unwired, T44 swept).
  **T41 — the SECOND LOOK is one call per file.** `read_file` refuses a second
  read of the same `file_id` in one turn (`ToolSignals.read_file_ids`), and the
  refusal is a SENTENCE to the model («the reading you have is the reading there
  is — ask the room instead»), not a silent no-op that would only teach it to try
  again. The cap is per FILE, so a turn carrying two documents reads both.
- **VISION — `DocumentReaderService` behind a `VisionReader` port (conduit-1a):**
  `read_file` resolves the file from `ctx.file_id` (a `files`-row lookup, NOT a
  scratch path in the prompt) and reads it via a per-read route (fix-2b §4.2:
  mime → known label → surface): `GeminiVisionReader` (reads the `gs://` archive
  natively) OR `ClaudeVisionReader` (the Opus 5 document-reader manager — owner
  2026-07-27 — + the ffmpeg montage) — bulk lab forms / video read Gemini first, the other eye is the
  fallback on `unreadable`. Never judges/slots. For an
  ultrasound video it reports the **organ(s)** shown (pelvis · abdomen · kidneys +
  bladder · thyroid · breast) or "ultrasound, region unclear" — and since F2-56
  evolved (owner 2026-08-09) the named organs ARE the routing input: CODE resolves
  each to the zone's per-organ VIDEO slot (`us_video_*`) plus the zone's conclusion
  slot (owner 2026-08-07 — a lab that ships only recordings still completes the
  zone). Full technical detail: `docs/system/libs/vision/vision-capture.md`.
- **CODE — two pure modules, no I/O.** `lab/services/slot_matcher.py::match_perception`
  (lab-one §4.12) turns ONE reading + her panel into either a `SlottingInput` or an
  `Escalation`; `lab/services/slotting.py::apply_slotting` (UNCHANGED) then owns
  freshness, duplicate/replace, the per-file `FileVerdict`, the УЗИ gate, the
  foreign-duplicate guard and completeness. The determinism guarantee; property +
  mutation tested.

### The matcher's rules (`slot_matcher.py`) — conservative by construction

The shaping constraint: **a false ACCEPT is the one unacceptable error.** Filing
another girl's analysis into this girl's panel is invisible and irreversible; an
unnecessary escalation costs one brain sentence and is visible to everyone. So every
rule escalates on ambiguity rather than guessing. Order is load-bearing —
`unreadable` first, because an unreadable file has no reliable name and no reliable
analysis list, so no later rule may fire on its empty fields (the same reason
`apply_slotting` checks its own unreadable flag first):
1. **Video** (`file_kind == "video"` with a usable read) → `_video_verdict`: each
   eye-named organ resolves (via the organ stems, then `VIDEO_TWIN_BY_US_SLOT`) to
   its per-organ video slot + its conclusion slot; a real УЗИ clip naming NO
   recognizable organ yields no decision → the brain-worded not-in-panel reply,
   never a guessed slot (§9b).
2. **Routing escalation** — unreadable / unparsed → `UNREADABLE`; a `doc_type` in
   `_NON_ANALYSIS` (passport · selfie · receipt · screenshot · document · other) →
   `NON_ANALYSIS`. A still typed `ULTRASOUND_VIDEO` is re-read as `CONCLUSION` — a
   picture is not a recording.
3. **Name** — the printed `patient_name` vs `snapshot.passport_name`, tokenized and
   Latinized (`libs/core/uzbek_latin.py::latinize_uzbek`, so a Cyrillic form and a
   Latin passport compare on one alphabet). A token counts as matched within
   `MAX_TOKEN_EDITS = 1` (absorbs one transliteration slip); fewer than
   `MIN_MATCHED_TOKENS = 2` matched tokens → `UNKNOWN_WHOSE`. Two is the
   surname+given-name pair; one match is a coincidence — half the region shares a
   surname — which is why one escalates rather than accepts.
3a. **Birthdate** (lab-dob-cross-check, `slot_matcher.py::_second_signature`) — read
   ONLY after the name gate passed, because «the name DID match and the birthdate did
   not» is the whole meaning of the refusal it can return. The field is
   `DOB_FIELD = "patient_date_of_birth"`, declared in the eye's response schema
   (`libs/vision/prompt.py::perception_schema_for`) and held to it by
   `tests/apps/lab/services/test_dob_field_sync.py` — a field asked for but not
   declared comes back empty and the whole belt silently would not exist. The
   reference date is her `contacts.date_of_birth`, read FRESH at match time via
   `LabRepository.contact_dob` and passed in as a parameter (this module reads no
   repo). Three branches:
   - printed == passport → hers; carry on, and SKIP rule 3b (the date already
     separated the twins).
   - printed != passport → a `DobMismatch` fact on the `SlottingInput` with EMPTY
     decisions; `apply_slotting` refuses with `REJECTED_WRONG_DOB` (§11). EXACT
     equality, no tolerance: linkage tools grade dates tolerantly because their job is
     to FIND the same person, and ours is the inverse.
   - either date absent or unparseable (`_parse_form_date` — ISO, `[:10]`; a year-only
     `"1996"` is «no date») → today's name-only rule, plus rule 3b.
   A VIDEO ignores both (a clip prints nothing). A matching birthdate NEVER rescues a
   failed name gate.
3b. **Arrived-sibling belt** (lab-dob-cross-check, `slot_matcher.py::_ambiguous_sibling`)
   — runs only where 3a could not decide. For each name in `arrived_sibling_names`
   (`LabRepository.arrived_sibling_names`: OTHER sends of the SAME lab whose status is
   `arrived`, ordered by send id) that is not already in `snapshot.mixup_cleared_names`,
   re-run `_name_escalation` — the very gate the file just passed, so the belt and the
   gate cannot disagree about what «matches» means. First hit →
   `Escalation(DISPUTED_MATCH, "printed_name=… also matches arrived sibling … (same
   lab, arrival pressed)")`. `disarm_sibling_belt=True` skips the belt and ONLY the
   belt — a disarmed run still honours 3a.
4. **Slots** — each read analysis name is matched exact-or-substring against the alias
   set of HER slots only (`panels.py::PanelItem.aliases`; `_panel_of` intersects
   `panel_items(program)` with the snapshot's slots, so a file naming an analysis
   that is not on her list can never match one). More than one hit →
   `DISPUTED_MATCH` (the code refuses to pick). No hit at all is NOT an escalation: the
   file IS an analysis, so `in_panel=False` returns the shipped, CERTAIN «not in her
   list» rejection (D10).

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
mime="application/octet-stream", source_message_id=None, attempt=0,
queue_row_id=None, disarm_sibling_belt=False) -> bool` (conduit-1a added `mime`;
fix-2 added `source_message_id`; f8c row 24 repurposes it to anchor the ONE outcome
reply now that the ladder is gone; `reply_message_id` is GONE with the ladder, and
the `conductor` is a constructor dep, not a per-call arg; lab-dob-cross-check added
`disarm_sibling_belt`, set ONLY by the disarmed re-run below).

**The mix-up answer round (lab-dob-cross-check §4.6a).** When rule 3b armed, the
file's fork stashes a `PendingGlanceFile` whose `sibling_names` is NON-EMPTY — the
discriminator that tells the belt's own entries from the other three escalation
reasons'. `_fork_exception` submits the question only for the FIRST such file of a
send; a later sibling-ambiguous file joins the stash silently
(`lab_sibling_question_deduplicated`) and STILL marks its queue row done, or the
poller would reclaim it and ask a second time. The worker's own-words answer reaches
CODE through `FateHookSeams.mixup_answer`
(`libs/flows/observer_proposals.py::build_reply_fate_hook`, wired in
`apps/lab/features/dialog/runner.py::_lab_observer_seam`), which calls
`LabIntakeService.resolve_mixup_answer` → `MixupOutcome`. «No mix-up» clears the
belt entries, unions the answered names onto `LabSnapshot.mixup_cleared_names`
(ROUND-scoped — reset by `carried_forward_snapshot`; each stashed belt entry
carries ONLY the sibling the belt actually flagged, `Escalation.sibling` — never
the whole `arrived_sibling_names` read — so the answer clears exactly the pairs
the worker was asked about and an unasked near-name pair keeps its belt) and
hands the files to
`apps/lab/features/board/intake_batch.py::resubmit_disarmed`, a SECOND entry into
the same per-send collector (same lock, same supervised task set, same E2E drain)
that re-runs each file through `intake_file(disarm_sibling_belt=True)` with
`MIME_BY_KIND[file_kind]`. «Mixed up» clears the entries and writes nothing. An
answer whose `file` token matches no stashed belt entry, or whose `mixed_up` is not
a real `bool`, is refused with `lab_mixup_answer_unmatched` (WARNING) — the
hallucination bound.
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
3. **Download inside a stamina mini-retry** (`on=TelegramNetworkError, attempts=3`,
   `timeout=DOWNLOAD_TIMEOUT_LONG_S=180 s` — lab-one §4.18: a 60 MB УЗИ over the
   local server needs minutes, and the old short timeout aborted it mid-stream):
   `_download` splits the video (absolute on-disk `file_path` from the local Bot API
   server — empty path → `VideoExtractError`) vs photo/PDF (`bot.download` to the
   /tmp scratch; an absolute server copy is captured for `finally` cleanup).
   - **Size pre-flight (lab-one §4.18).** A file larger than
     `CLOUD_FILE_SIZE_LIMIT_BYTES = 19 MiB` on the CLOUD transport raises
     `FileTooLargeForCloudError` — a CERTAIN rejection, not a failure: one honest
     line (`BoardTemplates.file_too_large_for_cloud()`), `mark_done`, return `True`.
     Retrying identical bytes on the same transport fails identically, so it must
     never park. On the local server there is no such limit and no pre-flight.
   - A hard failure → `_on_download_failure`: `redue` the row and return `False`,
     SILENTLY (lab-one §4.16 deleted the `download_retrying()` notice — a retry that
     will probably succeed is not an outcome; the poller's dead-letter line stays the
     single terminal notice). `lab_intake_download_failed` WARNING.
   - conduit-1a: the video is NOT montaged at intake — Gemini reads the `gs://`
     object natively.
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
   The glance label is stored on the `files` row for analytics; **lab-one §4.13 took
   it OUT of routing** — intake never reads it again (see 4b).
4b. **Glance fork — RETIRED (lab-one §4.13).** `_fork_non_analysis` and `_ANALYSIS_ARM`
   are deleted (grep empty). The fork routed on the classifier's `FileCategory` while
   the matcher routes on the eye's `doc_type`; two vocabularies deciding one question
   is exactly the mis-route Clarify C5 warns of. The matcher's `NON_ANALYSIS`
   escalation owns that job now, and it reaches the SAME conductor seam (4d).
4c. **Known-file reuse (f8c row 26, `_try_shortcut` → `_find_reusable_trail` →
   `_reuse_known_file`) — the ONE remaining shortcut.** A byte-identical re-send (the
   captured row's `content_hash` matches an EXISTING `FileTrail` entry of HER snapshot)
   copies the stored outcome with NO paid vision (`lab_known_file_reused`, `mark_done`,
   silent). Foreign bytes never match her trail → they fall through to the matcher,
   where the foreign-duplicate guard fires as today.
5. **MATCH — `_match_and_record` (lab-one §4.13). ZERO Claude turns on a clean file:**
   - `_perceive` claims the PREFETCHED `DocumentFacts` (§4.11 — the read was started
     at capture) or reads live via the `VisionReader` with
     `perception_prompt_for(mime, surface=LAB_OPERATOR)`. A prefetch miss is only
     slower, never wrong.
   - `facts.infra_error` set → the eye itself is down / out of quota. The file was
     never really looked at, so it PARKS and the poller retries. (A
     business-`unreadable` file escalates instead: asking the girl for a clearer photo
     is the right answer, and retrying identical bytes would never change it.)
   - `match_perception(facts, snapshot, file_kind)` → an `Escalation` (log
     `lab_slot_escalated` with `reason` + `detail`) or a `SlottingInput` (log
     `lab_slot_matched` with `slots` + `in_panel`), which goes straight to `record()`.
4d. **Exception fork — `_fork_exception`.** The escalation lands as the SAME
   `file_marker_line(record_id, category)` marker in the girl-topic conductor, suffixed
   with the MACHINE reason (`[…detail]`) so the brain sees both what the file looks
   like and why code declined; the file is stashed in the topic FSM's `pending_files`
   (Redis, restart-safe) and the queue row is `mark_done`. `lab_glance_forked` logs the
   reason. **No conductor wired → the file PARKS and pages** (`lab_glance_no_conductor`
   WARNING + a queued row): marking it handled would drop it silently, which is the bug
   its own test pins.
6. Read the snapshot, look for the file's `FileTrail` entry FIRST. If it exists the
   file IS slotted. **#11 — a recorded file is NEVER re-queued:** `_finalize_recorded`
   posts the single outcome reply IF the verdict speaks (§8 — silent verdicts post
   nothing), persists its message id (the poller's idempotency marker), then `_sync_card`
   repaints BOTH the pinned topic card and the board card — all in their OWN
   `try/except` (`lab_intake_render_failed` ERROR, never a park). OUTSIDE that guard, if
   `is_complete` → `complete_collection(...)` (§4.14 — code closes the round; the
   retired `final_check` operator turn is gone).
7. No trail entry → the file was not recorded:
   - `error_text` non-empty (engine/vision-infra failure) → `_on_failure`: classify
     (`credit_limit` vs `transient`), on attempt 0 `redue` the SAME row + append
     `file_queued`, throttle the error topic (`SET lab:err_throttle:{category} NX EX
     3600`); SILENT in-topic (f8c clarify 5 — no queued line); return `False`.
   - **A clean run with no trail is now UNREACHABLE by construction:** the matcher
     either records (a trail exists) or forks (returned at 4d). Reaching here is a BUG,
     so it PARKS and pages rather than inventing a reply — `could_not_process()` is
     deleted (grep empty) along with the `no_trail_fallback` outcome.
9. `except Exception` (last resort) — `logger.exception` (→ error topic),
   `_park_unexpected(queue_id=queue_id)` (best-effort `redue`, suppressed), return
   `False`, SILENT in-topic. `intake_file` NEVER raises into its caller; the poller
   retries and dead-letters at `MAX_ATTEMPTS` (posting the resend outcome reply via
   `post_notice`, f8c T3).
10. `finally` — delete the scratch file AND the shared-volume
   video/photo copy (best-effort, `OSError` suppressed; conduit-1a: no montage is
   created at intake, so there is no montage JPEG to clean here). A
   `VideoExtractError` (or any error) falls through the existing `except Exception`
   catch-all → parked for retry (the video branch never raises into its caller).

**General-thread file — RETIRED (fix-3 §4.19, item t).** The General thread carries
board cards only: `TopicGroupGuard` deletes a file dropped there before any handler
sees it, and `on_premature_file` keeps only a defensive early return for
`thread_id is None | GENERAL_THREAD_ID`. `LabIntakeService.intake_general_file`, its
supervised spawner and the five `lab_general_file_*` events are deleted (grep empty).
Files are eaten in the GIRL'S topic, where the sorter lives.

`record(*, send_id, inp: SlottingInput, operator_id, file_kind=None,
blood_type=None) -> dict` — the CODE write-path (ф3 added the enum-validated
`blood_type`). Its caller is now `_match_and_record`, in-process — lab-one §4.13
retired the `record_analysis` tool that used to reach it, so every belt below now
guards a code path rather than a model argument. BEFORE the locked mutate it runs the
**cross-contact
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
uzbek_latin.py::guard_uzbek_latin`): a Cyrillic character used to reach the Uzbek
`seen_description` ≈1/3 of runs when the operator brain wrote that line (measured
live; prompt wording could not stop it). Since §4.13 the line is composed by CODE
from the eye's reading, but the guard STAYS — the eye transcribes what the FORM
prints, and Uzbek lab forms are printed in Cyrillic often enough that the same
mixed-script line arrives by a different road. `record()` deterministically
transliterates it before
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
UPDATE + append events: `analysis_slotted` per filled slot (its payload carries the
anketa page stamp — `page_kind` header|question|trailer + printed `page_no` — when
the eye returned one, owner 2026-08-17; the doctor-side `collected_set` reader sorts
the листы by it), else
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
`final_check` — **RETIRED (lab-one §4.14, grep empty).** The completeness turn was a
paid operator run whose only job was to notice the panel was full. Code notices that
in `_finalize_recorded` and calls `complete_collection` instead.

`complete_collection(send_id, *, group_id, operator_id) -> str | None` — the round
closes by CODE. Deviations or ultrasound findings exist → `mark_collected` DIRECTLY
(the accordion already carries the data; F2-59 demands no summary). ALL-NORMAL → the
ONE narrow brain duty (`_compose_collected_summary`): the code asks the operator for
the two texts, gets them back as a `[[FACTS:]]` line and passes them into
`mark_collected(composed_ru=…, composed_uz=…)`. Logs
`lab_collect_summary_started` / `lab_collect_summary_completed` (the pair the
`*_started`/`*_completed` guard requires; `lab_collect_summary_raised` on a failure).

## 4. MCP tools — `lab/mcp_tools.py` is DELETED (lab-one §4.13)

The lab surface has **no write tool**. `record_analysis` and `mark_collected` are gone
with the module (grep empty), so a model argument can no longer reach the snapshot;
`apps/lab/providers/intake.py` imports only `libs.llm.mcp.tools.read_file` and calls
`register_surface(build_lab_operator_config(...))`. The single remaining tool,
`read_file`, still resolves shared deps from `ctx.container` = the APP parent (the
MCP1 lesson; the service + its repo/bot/redis are APP-scoped). Two consequences worth
stating outright: the `dialog_id` two-way link no longer reaches lab events (nothing
passes it — `docs/system/libs/llm/capture.md`), and the `_RECORD_SCHEMA`'s
model-facing validation (`is_ultrasound`, `blood_type`, the confidence re-check) moved
into `slot_matcher.py`, where it validates the EYE's typed output instead.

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
  ultrasound split into specific sub-slots, each zone with a VIDEO twin (F2-56
  evolved, owner 2026-08-09: the single `uzi_video` slot became a `us_video_*`
  twin per ultrasound zone of the program's own panel — surrogate 5 zones + 5
  twins, donor 2 + 2). `id` is the slot key; `display` the UZ label. Module
  constants `AFC_SLOT_ID`/`ANKETA_SLOT_ID`/`BLOOD_SLOT_ID` plus
  `VIDEO_TWIN_BY_US_SLOT`/`UZI_VIDEO_SLOT_IDS` (ф3 §5.1, F2-56-evolved)
  centralize the special slot ids the seatbelt / анкета / blood hook / video
  routing key on; a drift-lock (`test_panel_special_slots_drift.py`) pins which
  programs carry each (every program carries exactly the twins of its own
  conclusion zones). Counts: surrogate 39, surrogate+donor 41, donor 13 (ф3:
  анкета added to all; `fluorography` dropped from donor/surrogate+donor; the
  donor + surrogate+donor pelvic УЗИ is the antral-follicle-count variant
  `us_pelvis_afc`, which carries the same pelvic organ stems since us_pelvis is
  absent from those panels).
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
  kwargs: when the round's `mark_collected` lands (CODE's, via
  `complete_collection` — lab-one §4.14 retired the operator's final approval),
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
already has a trail (a crash/flood struck AFTER the fill was recorded) the poller
repaints the reply + the card from the trail, `mark_done`s, logs `outcome=repainted`,
and NEVER re-reads the file (no double vision spend, no false «🔁 Dublikat»). The
repaint goes through the SAME `_post_trail_outcome` seam, so a silent verdict stays
silent on a repaint too. Otherwise re-run
`intake_file(attempt=row.attempts+1)`. On
`True` → `mark_done`; on `False` with `attempts+1 >= MAX_ATTEMPTS (5)` → `mark_dead`
+ an ERROR line (error topic); else `bump_attempt(next_attempt_at = now +
interval(category))` — `RETRY_TRANSIENT_S=60`, `RETRY_CREDIT_S=3600`. Per-row
isolation (one row's failure never aborts the batch). Registered as
`ScheduledJob(id="lab-intake-poller", CronTrigger(minute="*"))`. Retry attribution =
`operator_id=0` (system; the dropper is not stored on the row).

## 8. Signalling

**lab-one §4.15/§4.16 — at most ONE visible outcome per file, and a good file says
NOTHING.** One seam decides (`_post_trail_outcome`, owner 2026-08-03 «чтобы с одного
места» — three call paths used to build the reply themselves, so a rule written at the
call sites would have been the same defect in three copies; each caller now only
honours a `None` return and none re-tests the verdict):
- `trail.verdict in SILENT_VERDICTS` (`{ACCEPTED, ACCEPTED_STALE}`,
  `board/templates.py`) → **no reply at all.** The slot card is the whole
  confirmation; a «✅ принято» line under every good photo was noise on a 35-slot
  panel. `lab_intake_outcome_silent` records WHICH file and why, so the trail still
  answers «what happened to this one».
- Everything else → the ONE reply. The two positive status lines
  (`ACCEPTED` / `ACCEPTED_STALE`) are DELETED from `_STATUS_LINES` (grep empty), so a
  future caller cannot re-introduce the noise by reaching past the seam.
- A download failure and an internal park are also silent (§3 steps 3, 7, 9); the
  poller's dead-letter notice remains the single terminal line.

**f8c LAB PARITY — the reply itself (row 24).** The ⏳→👀→🧾 per-file
ladder is RETIRED (`ladder_stage` / `_LADDER_POOLS` / the rotating `seq` / `edit_reply`
are gone). Processing runs silent; when the verdict speaks, the service posts exactly
ONE reply at the end (`_post_outcome_reply`, anchored on `source_message_id`, HTML
since fix-3 F2-50) carrying `file_reply(verdict, seen_description, duplicate_of_name)` — a
fixed code status line (bold, F2-50 — every one of the 10 remaining `_STATUS_LINES`
wraps in `<b>`, `MISSING_FOLLICLE_COUNT`'s UZ variant excepted, summary clause only) +
the CODE-composed UZ "what I saw" (`slot_matcher._seen_description` — a fact summary
`doc_type · name · analyses`, HTML-escaped at the embedding boundary); for
`REJECTED_DUPLICATE_FOREIGN` the status line RU «<b>⛔ Файл другой девушки</b>» / UZ
«<b>⛔ Boshqa qizning fayli</b>» gains `: {other girl's name}` (also escaped) from the
trail field, so a poller repaint renders the same named warning (fix-2b §4.3).
A file too large for the cloud transport posts its own single line
(`file_too_large_for_cloud()`, §3 step 3); a dead-letter posts the resend notice via
`post_notice`. A known-file reuse, an exception fork, a download failure and an
internal park post NOTHING. A poller repaint re-posts the same outcome reply from the
trail — through the same seam, so a silent verdict stays silent.
Aggregate = the ONE unified checklist card (`rich_card.build_rich_card` since queue
№10; `intake_render.card_caption` before it), IDENTICAL on the board and pinned in the
girl's topic (fix-2 §4.11): the passport as the first block, then a header paragraph
(`intake_render.header_line` — F2-34+доп: visit date live, close date once
`no_show`/`cancelled`), then zone 2 (`intake_render.card_state_zone`) — what the card
asserts right now: a `progress_bar` + a BOLD `bar_counter` (RU «N из M» / UZ «N / M»)
above a dated state line (`waiting_line` → `came_line` → `collected_line`, or
`no_show_line` / `cancelled_line`). A TERMINAL state is one line and NO bar — a bar
frozen at 3/34 would only invite «is it still filling?». The checklist ALWAYS follows,
as three collapsed `InputRichBlockDetails` of native checkboxes
(`intake_render.checklist_groups`: analyses / УЗИ incl. the mandatory video slot /
anketa); the CLIENT expands them, so nothing is toggled or persisted bot-side, and the
UTF-16 caption budget with its deterministic degrade is gone with the caption. **NO
walking-dots animation anywhere in the group** — `HeaderAnimator` is DELETED (fix-2 §4.11); the DM `claude_runner` dots
(`with_dots`) are unaffected. All renders go through `force_uz()` (hard-UZ).

## 9. Access / video (LAB2b shipped)

`TopicGroupGuard` already gates the lab group (operator-or-owner). Intake rides the
existing handler — no new guard. **Video is now accepted** (the LAB2 refusal
`send_photo_not_video()` is removed): the video branch in `intake_file` acquires the
file via `bot.get_file` (on-disk path, local server) and **captures the RAW video**
(conduit-1a — Gemini reads the `gs://` object natively, no montage at intake), then
runs the operator/`read_file`/slotting pipeline. **F2-56 evolved (owner
2026-08-09):** a video routes by the EYE-named organs, in CODE — each organ
resolves through the conclusion-slot stems, then `VIDEO_TWIN_BY_US_SLOT`, to the
zone's own `us_video_*` slot AND its conclusion slot (owner 2026-08-07: a lab
that ships only recordings still completes the zone). Five separate clips fill
one twin each; one combined sweep fills every zone it names. The original F2-56
failure mode (a model mis-targeting a zone from an ambiguous prompt) stays
impossible: the routing is `slot_matcher._video_verdict` — a pure dictionary
walk, no prompt involved; a clip naming no recognizable organ yields NO decision
and comes back as the brain-worded not-in-panel reply, never a guess.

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

**Belt — `is_ultrasound` comes from the EYE, not a model argument (lab-one §4.13).**
`_RECORD_SCHEMA` died with `apps/lab/mcp_tools.py`. The flag is now derived in
`slot_matcher._video_verdict` as `doc_type is DocType.ULTRASOUND_VIDEO` — a typed
enum field of the perception schema (§4.23), so an omitted or garbage value is a
`None` `doc_type` and the video branch is not even entered.
**Suspenders — CODE-supplied `file_kind`.** `file_kind` ("video"/"photo"/"document")
is the Telegram message type known at the seam, NEVER a model arg. It is threaded
`on_premature_file → intake_file → _match_and_record → match_perception →
record() → apply_slotting` (the `ToolContext.file_kind` hop is gone with the operator
run; the field survives in shared `libs/mcp/registry.py` for other surfaces).
**The gate (`apply_slotting`) — VIDEO-ONLY, UNCHANGED.** Reject
`FileVerdict.NOT_AN_ULTRASOUND` when the file is a video AND `is_ultrasound is not
True` — a video must POSITIVELY be a УЗИ, so both an explicit `False` and a
still-omitted `None` reject. A non-video (photo/PDF) is NEVER УЗИ-gated: a blood-test
document MUST still slot normally, so the document path is untouched (design
pre-mortem). The not-an-ultrasound outcome emits the existing `analysis_rejected`
event, reply `⚠️ Bu UZI videosi emas`.
**`is_form` skipped for video.** For `file_kind == "video"` the `is_form` gate is
skipped (a clip is not a paper form); DOCUMENTS keep it (a PDF conclusion IS a form).
Since a non-video is never УЗИ-gated, the photo/document path is byte-for-byte
unchanged whatever the eye answers.
**Per-organ video twins (F2-56 evolved, owner 2026-08-09 — supersedes both the
original LAB2d region-routing design AND the single mandatory `uzi_video`
slot).** An accepted УЗИ video fills the `us_video_*` twin of each zone the EYE
names, plus that zone's conclusion slot (owner 2026-08-07). The routing stays
STRUCTURAL, not instructed: `_video_verdict` resolves organ words through the
conclusion-slot stems and `VIDEO_TWIN_BY_US_SLOT` (`panels.py`) — a pure
dictionary walk, no prompt wording, no model picking slots. "Ultrasound, region
unclear" now means NO fill → the brain-worded not-in-panel reply asks the lab
which organs the clip shows. The per-zone `us_*` slots
(pelvis/abdomen/kidneys+bladder/thyroid/breast) are filled ONLY by their own paper
form. This closes the reproduced live bug: 5 real УЗИ protocol files were
glance-classified `conclusion`, forked to the observer, and never slotted at all.
lab-one removed the whole glance-routing arm that made that possible (§3, 4b) — a
`conclusion`-typed file is an analysis to the matcher, by `_ANALYSIS_DOC_TYPES`.
**Freshness.** УЗИ videos rarely carry a printed date → `form_date=None` is normal; a
dateless first fill is ACCEPTED (the existing «missing date never replaces a dated fill»
rule applies). No new freshness logic.

### 9e. ф3 enrichment — УЗИ storage, donor AFC seatbelt, анкета multi-page, blood

**Where the ф3 fields come from now (lab-one §4.13/T15b).** The `record_analysis`
schema died with `apps/lab/mcp_tools.py`; the same facts are read off the FORM by the
eye and carried by `slot_matcher.match_perception`:

| ф3 field | Old source (model arg) | Now |
|---|---|---|
| `conclusion` / `recommendation` | `record_analysis` slot item | `conclusion_text` / `recommendation_text` of the reading |
| `has_finding` | `record_analysis` slot item | `names_pathology == "yes"` (the ONE reading-level judgment delegated to the eye, enum-constrained) |
| `afc_present` | `record_analysis` slot item | `_afc_present(facts)` ← `afc_counts_present`; **absent means present** — only a literal «no» disarms a fill, because the field is filled for pelvic forms only and a silent field must not reject the rest of the panel |
| `blood_type` | top-level `record_analysis` arg | `SlottingInput.blood_group` ← the printed group; `record()` still enum-validates it via `_valid_blood_type` against `BloodType` (UNKNOWN/garbage → `None`) before the sink sees it |

Both bottom rows were dropped by the first matcher and restored at T15b, each with a
test at the matcher AND one that enters at `intake_file` — the shipped seatbelt tests
call `record()` directly, below the seam, so they could not see the road being cut.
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
  `file_kind` via `MIME_BY_KIND`), `dead` at the cap. The intake catch-all still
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

A document's text is attacker-influenceable (a form could embed instructions). The
surface it can reach is now much smaller: **lab-one §4.13 left the lab surface with no
write tool at all**, so crafted text can no longer propose a slot, a name-match or an
is-form answer — those are code decisions over the eye's typed, enum-constrained
fields. Remaining mitigations, unchanged: the operator's `settings.json` denies
Edit/Write/Bash/NotebookEdit AND Read (it reads only via `read_file`); the CODE
authority owns every freshness/dedup/verdict decision; the tool surface is gated to
`{LAB_OPERATOR}`. Residual risk — a crafted form steering the CODE-composed "what I
saw" line, or an escalation's brain sentence — is accepted: the manager reviews
deviations in LAB3, and no irreversible action is taken in the lab.

## 11. Events

`lab_events` DB types: `analysis_slotted`, `analysis_rejected` (the not-an-ultrasound
outcome reuses `analysis_rejected` — no new DB type), `file_queued`, `collected`.

**Verdicts and who says them** (`apps/lab/models/enums.py::FileVerdict`, spoken by
the ONE seam `lab_intake_service.py::_post_trail_outcome`). Three classes, and the
rule lives in that one place:
- SILENT (`apps/lab/features/board/templates.py::SILENT_VERDICTS` = `accepted`,
  `accepted_stale`) — the slot card is the whole confirmation (lab-one §4.15).
- BRAIN-WORDED (`templates.py::BRAIN_WORDED_VERDICTS` = `rejected_wrong_dob`) — the
  FACT is code's, the SENTENCE is Claude's (queue §8). NO `_STATUS_LINES` entry
  exists and none may be added; a `KeyError` on `status_line` is the pinned
  behaviour. The seam calls `_fork_wrong_dob`, which submits ONE topic line
  `[file f<id>] analysis_form [wrong_dob: printed=<iso> passport=<iso>] <what the eye
  saw>` to `TopicTurnConductor` and posts no template reply. The passport side is
  read FRESH at fork time (`LabRepository.contact_dob`), so a birthdate corrected
  between the match and the fork is the one the room hears. With no conductor wired
  it logs `lab_wrong_dob_no_conductor` at WARNING and carries on — deliberately NOT
  `_fork_exception`'s park-and-page, which protects an UNDECIDED file; this one is
  already recorded and only the sentence is missing. The fork returns no message id,
  so `set_queue_reply` is skipped and a poller repaint may restate the fact once.
  A wrong-dob trail entry is also EXCLUDED from known-file reuse
  (`_find_reusable_trail`): the stored outcome can be stale after a passport fix, so
  a byte-identical re-send pays one read rather than copying a rejection forever.
- TEMPLATED — everything else, via `BoardTemplates.status_line`.

`analysis_rejected` payload keys: `dialog_id` · `file_id` · `verdict` ·
`duplicate_of_contact_id` (iff `rejected_duplicate_foreign`) · `printed_dob` /
`passport_dob` (ISO strings, iff `rejected_wrong_dob`).
`analysis_slotted` payload keys: `dialog_id` · `file_id` · `verdict` · `panel_item` ·
`sibling_belt_disarmed` (`true` only when the run followed a human's «no mix-up»
answer — the audit mark that a WORD, not a birthdate, separated the twins).
Structlog events + keys: see `docs/system/apps/lab/logging-events.md` (intake service /
poller / handler sections). conduit-1a: the montage events moved out of intake into
the Claude fallback reader as `vision_montage_started` / `vision_montage_completed`
(`libs/vision/claude_reader.py`; montage byte size only — NEVER raw frames/bytes);
the intake service adds the total-capture `file_captured` event. f8c (silent intake):
`lab_intake_outcome_posted`, `lab_known_file_reused`, `lab_glance_forked`,
`lab_glance_no_conductor`, `lab_glance_evaluated` — all in `logging-events.md`
(the five General-thread `lab_general_file_*` events retired with the path in
fix-3 §4.19). `lab_orphan_sweep_started`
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
`apps/potential/adapters/lab_sink.py`). A refusal is surfaced by
`lab_intake_service.py::complete_collection` — it logs `lab_collect_refused`
and returns the reason as an error text, so the caller re-dues the row (the
old `apps/lab/mcp_tools.py::_run_collected` relay died with the tool, lab-one
§4.13). A panel WITH deviations or ultrasound findings still
collects without a summary — the accordion shows the data itself.
