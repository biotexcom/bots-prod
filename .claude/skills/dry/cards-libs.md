# dry cards — libs zone

## Contents
- `libs.core.uzbek_latin` — Uzbek-Latin output guard at human-visible seams
- `libs.telegram.group_sender` — the ONE flood-aware forum-group send/edit gateway
- `libs.vision.prompt` — shared JSON-extraction preamble for every vision eye
- `libs.llm.capture.model` — brain-dialog capture value types + vocabularies
- `libs.llm.capture.repo` — raw asyncpg layer under the dialog recorder
- `libs.llm.capture.recorder` — the ONE brain-conversation writer
- `libs.providers.dialog_capture` — DI wiring for the dialog recorder
- `libs.flows.topic_turns` — per-topic Redis line queue + debounce/FIFO conductor
- `libs.providers.topic_turns` — DI wiring for the per-topic queue + conductor
- `libs.telegram.direct_address` — «is the bot being addressed» predicate for group dialogs
- `libs.flows.observer_proposals` — observer proposal fate persistence + STATE lines
- `libs.providers.observer_proposals` — DI wiring for the proposal fate repo
- `libs.flows.delivered_refs` — deliveries map: (chat, message) → what the bot delivered
- `libs.providers.delivered_refs` — DI wiring for the deliveries-map repo

### libs.core.uzbek_latin
`libs/core/uzbek_latin.py`
**Card scope:** paths `libs/core/uzbek_latin.py` · verified `fcbcde3b`
- **Use when:** Uzbek text written by a BRAIN is about to be stored or shown to a
  person — call `guard_uzbek_latin(text, **log_fields)` at that seam. It returns
  Latin-only text, is silent on clean input, logs `uzbek_latin_guard_fired` (INFO)
  on a real correction and `uzbek_latin_guard_dropped_char` (WARNING) first if it
  had to DELETE an unmapped codepoint. Measured: the brain leaks Cyrillic into its
  Uzbek line ≈1/3 of runs and no prompt wording stops it, so a NEW Uzbek surface
  must guard at its seam — the brain rule alone is not a guarantee.
- **Extension points:** `latinize_uzbek` (pure, no logging) for a non-seam caller;
  `contains_cyrillic` / `unmapped_cyrillic` for a check without a rewrite. The
  `_CYRILLIC_RANGES` table covers all 507 Cyrillic codepoints (property-tested
  against a `unicodedata` oracle — never re-derive it from a single block).
- **NOT for / do not merge with:** machine payloads and Russian text. `[[FACTS:]]`
  JSON is DB-cross-checked and carries the girl's own Russian name; medical
  `Parameter` values are verbatim off a Russian form; a `ru` turn is legitimately
  Cyrillic. Guard the human-visible Uzbek halves ONLY — the caller decides by the
  turn's resolved OUTPUT-LANGUAGE, never by sniffing the text.
- **Example** (from `brain_dialog._guard_uz_output`):
  `guard_uzbek_latin(body, field="body", **log_extra)`

### libs.telegram.group_sender
`libs/telegram/group_sender.py`
**Card scope:** paths `libs/telegram/group_sender.py` · verified `a474e26a`
- **Use when:** ANY send/edit into a forum group — the ONE flood-aware gateway
  (per-chat FIFO paced at ~20 actions/min, RetryAfter pauses the whole queue,
  no-op edit suppression, same-message edit coalescing). Never call
  `bot.send_*`/`bot.edit_*` directly for group traffic.
- **Extension points:** `send_message/photo/document/video`,
  `send_media_group` (2–10 documents album, caption on the first item, one
  paced group action), `edit_message_text/caption/reply_markup` (native
  `reply_parameters` quoting on sends), `pin_chat_message`;
  `message_thread_id` accepts the General pseudo-id and translates it to the
  wire-correct `None` (`_general_to_none`, F-2A-1).
- **NOT for / do not merge with:** demote VETOED — owner 2026-07-08: the doctor
  project (conduit) becomes its 2nd consuming project soon, so `libs/` is
  the correct home per PLACE rule 2; the registry's machine ⬇️ candidate line
  for this module is expected and stays report-only — do NOT file a `### dry`
  backlog row for it.
- **Example** (from `card_ops.post_card_photo`):
  `await sender.send_photo(group_id, photo, message_thread_id=thread_id, caption=..., reply_markup=..., parse_mode="HTML")`

### libs.vision.prompt
`libs/vision/prompt.py`
**Card scope:** paths `libs/vision/prompt.py` · verified `be9f6869`
- **Use when:** any vision eye (Gemini / Claude / a future third) needs the
  JSON-extraction preamble — prepend `NEUTRAL_VISION_PROMPT` to the per-file
  prompt. One constant, every eye imports it (fix-4 grill §5.3b parity).
- **Extension points:** the doc_type vocabulary inside the constant —
  drift-locked by `tests/libs/vision/test_doc_type_vocabulary.py`.
- **NOT for / do not merge with:** per-surface BRAIN prompts (`ai/`), the
  per-file caller `prompt` argument.
- **Example** (from `gemini_reader.read`):
  `f"{NEUTRAL_VISION_PROMPT}\n\n{prompt}"`

### libs.llm.capture.model
`libs/llm/capture/model.py`
**Card scope:** paths `libs/llm/capture/model.py` · verified `5542e6e2`
- **Use when:** you need the brain-dialog capture vocabularies (`TurnKind`,
  `DialogOutcome`, `TurnActor`), the per-dialog `DialogMeta`, the `TurnRow`
  insert bundle, or `party_for_surface(surface)` — the conveyor-2 phase-2 append-only store's
  shared value types.
- **Extension points:** a new surface/party/outcome/kind is a NEW enum member
  (stored as text, no db enum); reserved §4.20 kinds join `TurnKind` additively.
  `registry_key` is the operator-scoped triple `(surface, dialog_key, initiator_id)`
  (phase-3 Variant A — two operators in one topic get distinct dialogs).
- **NOT for / do not merge with:** `libs.models.enums.Surface` (the brain axis,
  imported here); the LLM ACCOUNTING vocabulary (`libs.llm.usage` — per-call
  cost, a different concept).
- **Example:** `DialogMeta(surface=Surface.QA, party="manager", flow_run_id=fid,
  initiator_id=tid).registry_key`.

### libs.llm.capture.repo
`libs/llm/capture/repo.py`
**Card scope:** paths `libs/llm/capture/repo.py` · verified `17995685`
- **Use when:** you need raw asyncpg writes for `call_bot.brain_dialogs`
  (find-or-create, merge_context, idempotent close) + `brain_dialog_turns`
  (insert_turn, amend_turn_payload) — the SQL layer under the recorder.
- **Extension points:** `find_or_create` upserts on `flow_run_id`; `close` is
  first-wins (`outcome IS NULL` guard); `amend_turn_payload` is the ONE
  write-once payload merge (O1 `shown`).
- **NOT for / do not merge with:** `libs.files.repo` (the files table),
  `libs.llm.usage` (accounting). This repo RAISES; the recorder owns the
  drop-on-failure policy — do not add catches here.
- **Example:** `dialog_id, max_seq = await BrainDialogsRepo(pool).find_or_create(meta)`.

### libs.llm.capture.recorder
`libs/llm/capture/recorder.py`
**Card scope:** paths `libs/llm/capture/recorder.py` · verified `d35b2cb9`
- **Use when:** any surface must RECORD a brain conversation — `DialogRecorder`
  is the ONE writer. `open()` (find-or-create, awaited ≈1 ms) returns a
  `DialogHandle`; on the reply path use `try_open()` (degrades to None on a DB
  failure — capture never breaks the answer). `record_turn` assigns seq
  synchronously and enqueues; every DB write is fire-and-forget and DROPPED on
  failure. `close_for(surface, dialog_key, initiator_id, outcome)` /
  `close_meta(meta, outcome)` (single-source close from `meta.registry_key`) /
  `drain` end dialogs.
- **Extension points:** `open(register=False)` for self-owned handles (engine
  automint, lab-intake per-file); the registry keys on the operator-scoped triple
  `(surface, dialog_key, initiator_id)` (phase-3 Variant A).
- **NOT for / do not merge with:** `libs.llm.usage.LlmUsageRecorder` (accounting,
  not conversations — the swallow-failure PATTERN is shared, the home is not).
- **Example:** `h = await recorder.open(meta); h.record_turn(TurnActor.BRAIN,
  TurnKind.BRAIN_REPLY, {"text": ans}); h.close(DialogOutcome.ANSWERED)`.

### libs.providers.dialog_capture
`libs/providers/dialog_capture.py`
**Card scope:** paths `libs/providers/dialog_capture.py` · verified `341d0e16`
- **Use when:** the DI wiring for the conveyor-2 phase-2 recorder — `DialogCaptureProvider`
  provides the APP-scope `DialogRecorder` and drains it on teardown. Manually
  listed in `get_libs_providers()` (DI §6 — libs providers are NOT
  auto-discovered).
- **Extension points:** none — one `@provide` with `yield` + `drain()`.
- **NOT for / do not merge with:** `libs.providers.llm_usage` (the accounting
  recorder provider — a distinct APP singleton).
- **Example:** `make_async_container(DialogCaptureProvider(),
  context={asyncpg.Pool: pool})`.

### libs.flows.topic_turns
`libs/flows/topic_turns.py`
**Card scope:** paths `libs/flows/topic_turns.py` · verified `284724ad`
- **Use when:** ANY group surface where MANY writers drive ONE brain dialog and
  their lines must be batched (debounce) + FIFO-ordered + restart-safe. Push each
  human line as a `TopicLine` via `conductor.submit(key, line, urgent=…)` (f7:
  a line may carry additive `file_id`/`file_kind` — captioned media; old queued
  lines still load, add-with-default); register ONE `TopicBatchRunner` per
  `Surface` with `register_runner`. The conductor debounces a burst into one
  runner call (`QUIET_WINDOW_S`/`MAX_BATCH_WAIT_S`/`MAX_BATCH_LINES`),
  serializes per topic, and re-runs uncommitted batches on restart via
  `flush_pending_on_startup`. The runner returns a `TurnOutcome`
  (`POSTED`/`SILENT`/`REBUILD`/`DROPPED`/`FAILED`); the self-documenting
  `TurnOutcome.commits_batch` decides the trim — `REBUILD` (newer lines landed)
  and `FAILED` (f8a §4.5 engine error, retry pending) KEEP the lines queued,
  every other outcome trims them (peek-then-commit — a crash never loses a human
  line).
- **Extension points:** `register_runner(surface, runner)` per surface;
  `run_exclusive(key, coro_factory)` spawns a supervised task that AWAITS the
  topic lock (f7 press path — never a try-acquire): an in-flight turn finishes
  first, then the press executes — a racing line neither blocks nor voids the
  press (the old `submit_exclusive`/`try_begin_exclusive`/`SYNTHETIC_CONFIRM_PRESS`
  trio died with it, f7 T4); `BatchInfo.force_post` caps the rebuild loop.
  Timers/locks/workers are process-local BY DESIGN (D2) — single process is
  architecture-LOCKED (`main.md`). f8a failure surface: a `FAILED` turn arms an
  escalating retry in the conductor and records the `observer:last_turn_done`
  heartbeat on success; `working_hours_elapsed(since, now)` (09:00–21:00 Tashkent,
  `WORKING_DAY`) is the watchman's staleness clock — a night stall does not age
  until the working day resumes.
- **NOT for / do not merge with:** `apps.lab.features.board.intake_batch` — a
  per-SEND *file-pack* UX collector with DB-journal durability and per-consumer
  anchor branching. Recorded wrong-abstraction verdict (design §2): different
  durability substrate (DB vs Redis LIST), different unit (send vs topic),
  per-consumer branching. Do NOT unify.
- **Example** (doctor dialog `setup`):
  `conductor.register_runner(Surface.DOCTOR_OPERATOR, build_doctor_batch_runner(container))`

### libs.providers.topic_turns
`libs/providers/topic_turns.py`
**Card scope:** paths `libs/providers/topic_turns.py` · verified `96825d54`
- **Use when:** the DI wiring for the conveyor-2 phase-5a per-topic engine —
  `TopicTurnsProvider` provides the APP-scope `TopicTurnQueue` +
  `TopicTurnConductor` and shuts the conductor down on teardown (queued lines
  survive in Redis, D2). Manually listed in `get_libs_providers()` (DI §6 — libs
  providers are NOT auto-discovered).
- **Extension points:** none — two `@provide`s (queue by-value, conductor with
  `yield` + `shutdown()`).
- **NOT for / do not merge with:** `libs.providers.dialog_capture` (the
  conveyor-2 phase-2 recorder provider — a distinct APP singleton).
- **Example:** `make_async_container(TopicTurnsProvider(), context={Redis: redis})`.

### libs.telegram.direct_address
`libs/telegram/direct_address.py`
**Card scope:** paths `libs/telegram/direct_address.py` · verified `177b5216`
- **Use when:** a group-dialog handler must decide «is this human line addressed
  to the BOT right now» — reply-to-bot, `@username`, or the bot's first-name
  token (§4.18-A2). Conductor consumers pass the result as `submit(urgent=…)`
  to flush the topic batch immediately instead of waiting out the debounce.
- **Extension points:** none on purpose — one async predicate
  `is_direct_address(msg: Message) -> bool`; a new address form (e.g. a slash
  command) extends THIS function so doctor + lab never drift.
- **NOT for / do not merge with:** DM surfaces (everything is addressed to the
  bot there); `ContentFilterMiddleware` (type gating, not addressing);
  aiogram's `F.reply_to_message` filters (those gate handlers — this feeds a
  batching decision inside an already-matched handler).
- **Example** (both dialog handlers):
  `await conductor.submit(key, line, urgent=await is_direct_address(msg))`.

### libs.flows.observer_proposals
`libs/flows/observer_proposals.py`
**Card scope:** paths `libs/flows/observer_proposals.py` · verified `8576fadc`
- **Use when:** a group brain surface raises a PROPOSAL (decision / clarify /
  relay) and its fate must persist for analytics + the brain-improvement loop —
  `ObserverProposalsRepo` (insert-before-post `insert_raise`, first-terminal-wins
  `set_fate`, `mark_superseded`, relay sent/answered stamps, `bump_wrong_role`,
  pending/open/recent readers, sweep `expire_pending_for_topic`); plus the pure
  STATE composer `build_observer_state_lines` (the three English-labelled brain
  lines — labels are pinned interface tokens),
  `brain_version_at_boot` (git sha of `ai/`, fallback `unknown`), and
  `resolve_pending_row` (the ✅/◀ PRESS-side row resolve: FSM stash first, the
  topic's latest pending row as the fallback, None on a stale keyboard) — the
  doctor and lab dialog handlers each had a byte-identical private copy of this
  until the simplification pass unified them here (post-f7). f8a press protocol:
  `DesignatedPresser` (+ `PresserCriterion`) is the who-may-press snapshot stamped
  at raise (duty doctor for decisions, author for a `qa` relay — `PressClass`);
  `pending_by_msg_id` resolves the pressed row under the topic lock;
  `build_strip_keyboard_cb` strips a superseded proposal's keyboard;
  `write_confirmed_fate` is the shared CONFIRMED/EDITED_CONFIRMED write
  (post-work dedup — doctor fate, lab commit and RelayExecutor all ride it);
  `record_relay_event_id` makes the RelayExecutor resume idempotent;
  `FateHookSeams` bundles the hook's injectable side-effects. Owner revision
  2026-07-18: the press-error stash (`set_press_error`/`last_press_error`) is
  RETIRED — press failures page the error topic; screens are deleted AT the
  press by the HANDLERS (delete-at-press), never by this module. f8b typed
  boundary: `RelayOutPayload` / `DecisionPayload` / `ClarifyPayload` (frozen
  Pydantic, `extra="allow"` for jsonb evolution) + `parse_payload(kind, dict)`
  — an unknown recipient/shape is a LOUD `ValidationError`, never a silent
  route; `TriggerSpan` (frozen dataclass, `dump()`/`parse()`) replaces the
  2-key span dict; `insert_raise` takes the typed payload + span,
  `ProposalRow.payload` stays the raw jsonb dict (consumers parse).
- **Extension points:** new fate = new `ProposalFate` member + text value (no db
  enum); new proposal kind = `ObserverProposalKind` member; the analytics
  derivatives (inbox / scorecard / misses / latencies) stay SQL QUERIES over the
  table — never new code; `build_reply_fate_hook` (the runners' shared
  `on_reply_posted` impl, now `FateHookSeams`-parameterised) lands here in f7 Task 4.
- **NOT for / do not merge with:** `libs.llm.capture.*` (conversations, not
  proposals — capture records what was SAID, this records what was PROPOSED and
  what became of it); `libs.flows.preconfirm` (manager-side DM confirm flow).
  The repo RAISES; callers own the degrade policy (capture.repo pattern).
- **Example:** `pid = await repo.insert_raise(contact_id=…, surface="doctor_1st",
  chat_id=…, thread_id=…, kind=ObserverProposalKind.RELAY_OUT,
  confidence=ProposalConfidence.CONFIDENT, summary=…, payload=…,
  trigger_span=…, model=…)`.

### libs.providers.observer_proposals
`libs/providers/observer_proposals.py`
**Card scope:** paths `libs/providers/observer_proposals.py` · verified `16ef377e`
- **Use when:** the DI wiring for the f7 proposal fate repo —
  `ObserverProposalsProvider` provides the APP-scope `ObserverProposalsRepo`
  over the shared Pool, with `brain_version_at_boot(REPO_ROOT)` computed ONCE
  at boot (Clarify 7). Manually listed in `get_libs_providers()` (DI §6 — libs
  providers are NOT auto-discovered).
- **Extension points:** none — one `@provide` with `yield`.
- **NOT for / do not merge with:** `libs.providers.dialog_capture` (the
  capture recorder — a distinct APP singleton over the same Pool).
- **Example:** `make_async_container(ObserverProposalsProvider(),
  context={asyncpg.Pool: pool})`.

### libs.flows.delivered_refs
`libs/flows/delivered_refs.py`
**Card scope:** paths `libs/flows/delivered_refs.py` · verified f8b-T4
- **Use when:** a bot delivery (file / person-message) into a group topic or a
  manager DM must be findable LATER by its (chat_id, message_id) — the f8b
  deliveries map (`call_bot.delivered_refs`, mig conduit/010, design §4.8).
  `DeliveredRefsRepo`: UPSERT `record` (rebuilds re-write), batched `get_many`
  (`= ANY`, one round-trip), `recent_manager_senders` (the f8c asking-manager
  resolve — distinct newest-first `manager_msg` senders per thread). Pure
  helper `reply_ref_suffix(ref)` renders the INPUT-line suffix
  `(reply to: file {no} — {label})` for kind FILE, None otherwise. Delivery
  call sites NEVER call `repo.record` raw — they ride the degrading wrapper
  `record_delivered_ref(...)` (C15: narrow asyncpg catch →
  `delivered_ref_record_failed` WARNING; a lost row only costs the raw-quote
  fallback, never the delivery).
- **Extension points:** new delivered kind = `DeliveredKind` member + a ref-key
  contract line in the `DeliveredRef` docstring (jsonb-additive, database.md
  §20); `lab_answer` is reserved — its first writer is f8c General relays.
- **NOT for / do not merge with:** `libs.flows.observer_proposals` (what was
  PROPOSED and its fate — this maps what was DELIVERED); the FSM
  `dialog_msg_ids` (screen-cleanup tracking, ephemeral). General thread rows
  store `thread_id=NULL`.
- **Example:** `await record_delivered_ref(repo, chat_id=cfg.tg_group_id,
  message_id=mid, thread_id=case.topic_thread_id, kind=DeliveredKind.FILE,
  ref={"file_no": 1, "file_id": fid, "case_id": case_id}, case_id=case_id)`.

### libs.providers.delivered_refs
`libs/providers/delivered_refs.py`
**Card scope:** paths `libs/providers/delivered_refs.py` · verified f8b-T4
- **Use when:** the DI wiring for the deliveries-map repo —
  `DeliveredRefsProvider` provides the APP-scope `DeliveredRefsRepo` over the
  shared Pool. Manually listed in `get_libs_providers()` (DI §6).
- **Extension points:** none — one `@provide` with `yield`.
- **NOT for / do not merge with:** `libs.providers.observer_proposals` (the
  fate repo — a distinct APP singleton over the same Pool).
- **Example:** resolved via `get_libs_providers()`; consumers inject
  `DeliveredRefsRepo`.
